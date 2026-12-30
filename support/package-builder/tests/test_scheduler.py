"""Scheduler state, dependency ordering, priorities and concurrent workers."""

from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from constants import BuildMode, BuildStage, constants
from Scheduler import Scheduler
from SpecData import SPECS
from ThreadPool import ThreadPool


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.data = Mock()
        self.data.getBasePkg.side_effect = lambda package: package
        self.contexts = [
            patch.object(SPECS, "getData", return_value=self.data),
            patch.object(Scheduler, "_parseWeights"),
            patch.multiple(
                Scheduler,
                logger=Mock(),
                pkgWeights={},
                buildStage=BuildStage.PACKAGES,
                buildMode=BuildMode.STANDARD,
            ),
            patch.object(constants, "rpmCheck", False),
        ]
        for context in self.contexts:
            context.start()
            self.addCleanup(context.stop)
        self.threads = []
        self.addCleanup(self.cleanup_threads)
        ThreadPool.clear()
        Scheduler.setEvent(threading.Event())

    def cleanup_threads(self):
        with Scheduler.condition:
            Scheduler.stopScheduling = True
            Scheduler.condition.notify_all()
        for thread in self.threads + list(ThreadPool.mapWorkerThreads.values()):
            if thread.ident is not None:
                thread.join(timeout=3)
                self.assertFalse(thread.is_alive(), "test leaked a scheduler thread")
        ThreadPool.clear()
        with patch.object(constants, "rpmCheck", True):
            Scheduler.setParams([], [])
        Scheduler.setEvent(None)

    def configure(
        self,
        graph,
        completed=(),
        runtime=None,
        stage=BuildStage.PACKAGES,
        weights=None,
    ):
        self.data.getBuildRequiresTreeOfBasePkgsForPkg.side_effect = (
            lambda package: graph[package]
        )
        self.data.getBuildRequiresForPkg.side_effect = lambda package: graph[package]
        self.data.getRequiresAllForPkg.side_effect = lambda package: (
            runtime or {}
        ).get(package, [])
        Scheduler.pkgWeights = dict(weights or {})
        Scheduler.setBuildStage(stage)
        Scheduler.setParams(list(graph), completed)

    def next(self):
        return Scheduler.getNextPackageToBuild()[0]

    def wait_for_next(self):
        entered, finished = threading.Event(), threading.Event()
        result = []

        def run():
            entered.set()
            result.append(Scheduler.getNextPackageToBuild(wait=True)[0])
            finished.set()

        thread = threading.Thread(target=run, daemon=True)
        self.threads.append(thread)
        thread.start()
        self.assertTrue(entered.wait(1))
        self.assertFalse(
            finished.wait(0.05),
            "waiting worker returned while work was active",
        )
        return result, finished

    def test_dependency_completion_releases_parent_once(self):
        self.configure({"app-1": ["base-1"], "base-1": []})
        self.assertEqual(self.next(), "base-1")
        self.assertIsNone(self.next())
        Scheduler.notifyPackageBuildCompleted("base-1")
        Scheduler.notifyPackageBuildCompleted("base-1")
        self.assertEqual(self.next(), "app-1")
        self.assertEqual(Scheduler.remainingDependencies["app-1"], 0)
        self.assertFalse(Scheduler.event.is_set())
        Scheduler.notifyPackageBuildCompleted("app-1")
        self.assertTrue(Scheduler.event.is_set())
        self.assertTrue(Scheduler.isAllPackagesBuilt())

    def test_completed_packages_satisfy_dependencies_without_rebuilding(self):
        self.configure({"app-1": ["base-1"], "base-1": []}, ["base-1"])
        self.assertEqual(self.next(), "app-1")
        self.assertTrue(Scheduler.mapPackagesToGraphNodes["base-1"].built)

    def test_new_stage_discards_failed_active_queued_and_graph_state(self):
        self.configure({"old-1": []})
        self.assertEqual(self.next(), "old-1")
        Scheduler.notifyPackageBuildFailed("old-1")
        self.configure({"new-1": []})
        self.assertEqual(set(Scheduler.mapPackagesToGraphNodes), {"new-1"})
        self.assertFalse(Scheduler.listOfFailedPackages)
        self.assertFalse(Scheduler.listOfPackagesCurrentlyBuilding)
        self.assertFalse(Scheduler.stopScheduling)
        self.assertEqual(Scheduler.waitingParents, {})
        self.assertEqual(self.next(), "new-1")

    def test_duplicate_requests_are_scheduled_once(self):
        with patch.object(constants, "rpmCheck", True):
            Scheduler.setParams(["same-1", "same-1"], [])
            self.assertEqual(self.next(), "same-1")
            Scheduler.notifyPackageBuildCompleted("same-1")
            self.assertIsNone(self.next())
            self.assertEqual(Scheduler.getDoneList(), ["same-1"])

    def test_check_mode_ignores_build_dependency_cycles(self):
        self.data.getBuildRequiresTreeOfBasePkgsForPkg.side_effect = AssertionError(
            "graph should be skipped"
        )
        with patch.object(constants, "rpmCheck", True):
            Scheduler.setParams(["a-1", "b-1"], [])
            self.assertEqual({self.next(), self.next()}, {"a-1", "b-1"})
            self.data.getBuildRequiresTreeOfBasePkgsForPkg.assert_not_called()

    def test_higher_weight_ready_package_is_selected_first(self):
        self.configure({"short-1": [], "long-1": []}, weights={"short": 1, "long": 20})
        self.assertEqual(self.next(), "long-1")
        self.assertEqual(self.next(), "short-1")

    def test_dependency_critical_chain_outranks_unrelated_work(self):
        self.configure(
            {"root-1": ["base-1"], "base-1": [], "other-1": []},
            weights={"root": 20, "other": 2},
        )
        self.assertEqual(self.next(), "base-1")

    def test_waiting_worker_wakes_when_dependency_finishes(self):
        self.configure({"app-1": ["base-1"], "base-1": []})
        self.assertEqual(self.next(), "base-1")
        result, finished = self.wait_for_next()
        Scheduler.notifyPackageBuildCompleted("base-1")
        self.assertTrue(finished.wait(2))
        self.assertEqual(result, ["app-1"])

    def test_failure_wakes_idle_workers_and_stops_new_work(self):
        self.configure({"app-1": ["base-1"], "base-1": []})
        self.assertEqual(self.next(), "base-1")
        result, finished = self.wait_for_next()
        Scheduler.notifyPackageBuildFailed("base-1")
        self.assertTrue(finished.wait(2))
        self.assertEqual(result, [None])
        self.assertTrue(Scheduler.event.is_set())
        self.assertIsNone(self.next())
        self.assertEqual(Scheduler.listOfFailedPackages, ["base-1"])

    def test_nonblocking_poll_does_not_claim_active_build_is_done(self):
        self.configure({"base-1": []})
        self.assertEqual(self.next(), "base-1")
        self.assertIsNone(self.next())
        self.assertFalse(Scheduler.event.is_set())
        self.assertFalse(Scheduler.isAllPackagesBuilt())

    def test_stalled_queue_reports_pending_packages(self):
        self.configure({"pending-1": []})
        Scheduler.listOfPackagesNextToBuild.get_nowait()
        with self.assertRaisesRegex(RuntimeError, "blocked dependencies.*pending-1"):
            self.next()

    def test_empty_request_completes_without_workers_building_anything(self):
        self.configure({})
        self.assertIsNone(self.next())
        self.assertTrue(Scheduler.event.is_set())
        self.assertTrue(Scheduler.isAllPackagesBuilt())

    def test_done_list_is_a_snapshot_not_mutable_scheduler_state(self):
        self.configure({"done-1": []}, ["done-1"])
        done = Scheduler.getDoneList()
        done.append("not-built-1")
        self.assertEqual(Scheduler.getDoneList(), ["done-1"])

    def test_core_bootstrap_can_use_snapshot_runtime_dependencies(self):
        self.configure(
            {"a-1": [], "b-1": []},
            runtime={"a-1": ["b-1"], "b-1": ["a-1"]},
            stage=BuildStage.CORE_TOOLCHAIN,
        )
        first = self.next()
        self.assertIn(first, {"a-1", "b-1"})
        Scheduler.notifyPackageBuildCompleted(first)
        second = self.next()
        self.assertEqual({first, second}, {"a-1", "b-1"})

    def test_worker_pool_builds_parallel_leaves_before_parent(self):
        self.configure({"app-1": ["left-1", "right-1"], "left-1": [], "right-1": []})
        ThreadPool.logger, ThreadPool.statusEvent = Mock(), Scheduler.event
        ThreadPool.mapPackageToCycle, ThreadPool.pkgBuildType = {}, "chroot"
        barrier = threading.Barrier(2, timeout=2)
        completed, parent_inputs = set(), []
        completion_lock = threading.Lock()

        class FakeBuilder:
            def __init__(self, package, *args):
                self.package = package

            def build(self, done):
                if self.package in {"left-1", "right-1"}:
                    barrier.wait()
                else:
                    with completion_lock:
                        parent_inputs.append((set(completed), set(done)))
                with completion_lock:
                    completed.add(self.package)

        with patch("WorkerThread.PackageBuilder", FakeBuilder):
            for index in range(2):
                name = f"parallel-{index}"
                ThreadPool.addWorkerThread(name)
                ThreadPool.mapWorkerThreads[name].daemon = True
                ThreadPool.startWorkerThread(name)
            self.assertTrue(Scheduler.event.wait(3), "parallel build stalled")
            for worker in ThreadPool.mapWorkerThreads.values():
                worker.join(timeout=2)
                self.assertFalse(worker.is_alive())
        self.assertFalse(Scheduler.listOfFailedPackages)
        self.assertEqual(completed, {"left-1", "right-1", "app-1"})
        self.assertEqual(
            parent_inputs, [({"left-1", "right-1"}, {"left-1", "right-1"})]
        )
        self.assertFalse(ThreadPool.activeWorkerThreads)
        self.assertEqual(len(ThreadPool.inactiveWorkerThreads), 2)


if __name__ == "__main__":
    unittest.main()
