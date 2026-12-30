#!/usr/bin/env python3
"""Regression tests for dependency ordering and scheduler failure contracts."""

import copy
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PackageBuildDataGenerator import PackageBuildDataGenerator
from PackageManager import PackageManager
from Scheduler import Scheduler
from ThreadPool import ThreadPool
from SpecData import SPECS
from constants import BuildStage, constants


class DependencyOrderTests(unittest.TestCase):
    def setUp(self):
        # Include a diamond, a disconnected component, and dependents before leaves.
        self.graph = {
            "app": {"left", "right"},
            "left": {"base"},
            "right": {"base"},
            "other": {"leaf"},
            "base": set(),
            "leaf": set(),
        }

    def generator(self, graph):
        generator = object.__new__(PackageBuildDataGenerator)
        generator.logger = Mock()
        generator._PackageBuildDataGenerator__buildDependencyGraph = graph
        generator._PackageBuildDataGenerator__runTimeDependencyGraph = {}
        generator._PackageBuildDataGenerator__sortedBuildDependencyGraph = {}
        return generator

    def test_global_order_contains_all_nodes_after_their_dependencies(self):
        original = copy.deepcopy(self.graph)
        ordered, cycles = PackageBuildDataGenerator._topologicalSortPackages(self.graph)
        self.assertFalse(cycles)
        self.assertCountEqual(ordered, self.graph)
        positions = {package: index for index, package in enumerate(ordered)}
        for package, dependencies in self.graph.items():
            for dependency in dependencies:
                self.assertLess(positions[dependency], positions[package])
        self.assertEqual(self.graph, original)

    def test_closures_chain_in_global_order_without_duplicates(self):
        generator = self.generator(self.graph)
        generator._readDependencyGraphAndCyclesForGivenPackages([])
        closures = generator._PackageBuildDataGenerator__sortedBuildDependencyGraph
        self.assertEqual(closures["app"], ["base", "left", "right", "app"])
        self.assertEqual(closures["other"], ["leaf", "other"])
        self.assertEqual(closures["base"], ["base"])
        self.assertCountEqual(closures, self.graph)

    def test_build_cycle_is_rejected_before_closures_are_computed(self):
        generator = self.generator({"a": {"b"}, "b": {"a"}})
        with self.assertRaisesRegex(Exception, "Build Time Circular Dependency"):
            generator._readDependencyGraphAndCyclesForGivenPackages([])
        self.assertFalse(
            generator._PackageBuildDataGenerator__sortedBuildDependencyGraph
        )


class SchedulerContractTests(unittest.TestCase):
    def setUp(self):
        for patcher in (
            patch.object(constants, "rpmCheck", True),
            patch.object(constants, "startSchedulerServer", False),
            patch.object(Scheduler, "setLog"),
            patch.object(Scheduler, "logger", Mock()),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(self.release_workers)
        Scheduler.setParams([], [])
        Scheduler.setEvent(None)
        ThreadPool.clear()
        self.manager = object.__new__(PackageManager)
        self.manager.logger = Mock()
        self.manager.logName = "scheduler-contract-test"
        self.manager.logPath = "/tmp"
        self.manager.logLevel = "debug"
        self.manager.mapPackageToCycle = {}
        self.manager.pkgBuildType = "chroot"
        self.manager.sortedPackageList = ["demo-1"]
        self.manager.listOfPackagesAlreadyBuilt = []

    @staticmethod
    def release_workers():
        # Keep failed assertions bounded even if a future regression misses a wakeup.
        with Scheduler.condition:
            Scheduler.stopScheduling = True
            if Scheduler.event is not None:
                Scheduler.event.set()
            Scheduler.condition.notify_all()
        for worker in list(ThreadPool.mapWorkerThreads.values()):
            if worker.ident is not None:
                worker.join(timeout=2)
        ThreadPool.clear()
        Scheduler.setParams([], [])
        Scheduler.setEvent(None)

    def test_completion_requires_no_pending_active_or_failed_packages(self):
        self.assertTrue(Scheduler.isAllPackagesBuilt())
        for attribute, value in (
            ("listOfPackagesToBuild", {"demo-1"}),
            ("listOfPackagesCurrentlyBuilding", {"demo-1"}),
            ("listOfFailedPackages", ["demo-1"]),
        ):
            with self.subTest(attribute=attribute), patch.object(
                Scheduler, attribute, value
            ):
                self.assertFalse(Scheduler.isAllPackagesBuilt())

    def run_failing_worker(self):
        event = threading.Event()
        self.manager._initializeScheduler(event)
        self.manager._initializeThreadPool(event)
        self.assertIs(Scheduler.event, ThreadPool.statusEvent)
        ThreadPool.addWorkerThread("contract-worker")
        worker = ThreadPool.mapWorkerThreads["contract-worker"]
        self.assertIs(worker.statusEvent, event)
        worker.daemon = True
        ThreadPool.startWorkerThread(worker.name)
        self.assertTrue(
            event.wait(timeout=2), "worker failure did not wake the manager"
        )
        worker.join(timeout=2)
        self.assertFalse(worker.is_alive())
        self.assertNotIn(worker.name, ThreadPool.activeWorkerThreads)
        self.assertIn(worker.name, ThreadPool.inactiveWorkerThreads)
        self.assertTrue(Scheduler.isAnyPackagesFailedToBuild())
        self.assertFalse(Scheduler.isAllPackagesBuilt())
        return worker

    def test_constructor_failure_sets_shared_event(self):
        with patch(
            "WorkerThread.PackageBuilder",
            side_effect=RuntimeError("constructor"),
        ):
            self.run_failing_worker()
        self.assertEqual(Scheduler.listOfFailedPackages, ["demo-1"])

    def test_build_failure_sets_shared_event(self):
        with patch("WorkerThread.PackageBuilder") as builder:
            builder.return_value.build.side_effect = RuntimeError("build")
            self.run_failing_worker()
        self.assertEqual(Scheduler.listOfFailedPackages, ["demo-1"])

    def test_scheduling_failure_sets_shared_event_without_a_current_package(
        self,
    ):
        with patch.object(
            Scheduler,
            "getNextPackageToBuild",
            side_effect=RuntimeError("schedule"),
        ):
            worker = self.run_failing_worker()
        self.assertEqual(Scheduler.listOfFailedPackages, [f"Worker {worker.name}"])

    def test_manager_reports_failure_when_last_active_package_fails(self):
        errors = []
        finished = threading.Event()

        def run_manager():
            try:
                self.manager._buildPackages(1)
            except BaseException as error:
                errors.append(error)
            finally:
                finished.set()

        with patch(
            "WorkerThread.PackageBuilder",
            side_effect=RuntimeError("constructor"),
        ):
            manager_thread = threading.Thread(target=run_manager, daemon=True)
            manager_thread.start()
            try:
                self.assertTrue(
                    finished.wait(timeout=3),
                    "manager did not return after failure",
                )
                self.assertEqual(len(errors), 1)
                self.assertRegex(str(errors[0]), "Failed during building package")
                self.assertFalse(Scheduler.listOfPackagesToBuild)
                self.assertFalse(Scheduler.listOfPackagesCurrentlyBuilding)
            finally:
                self.release_workers()
                manager_thread.join(timeout=2)
            self.assertFalse(manager_thread.is_alive())

    def test_manager_joins_worker_before_reading_delayed_failure_record(self):
        signaled, record_failure = threading.Event(), threading.Event()
        joining, finished = threading.Event(), threading.Event()
        errors = []
        notify_failure = Scheduler.notifyPackageBuildFailed
        join_workers = ThreadPool.join_all

        def delay_failure_record(package):
            notify_failure(package)
            signaled.set()
            if not record_failure.wait(timeout=4):
                raise AssertionError("test did not release failure recording")

        def record_join():
            joining.set()
            join_workers()

        def run_manager():
            try:
                self.manager._buildPackages(1)
            except BaseException as error:
                errors.append(error)
            finally:
                finished.set()

        with patch.object(
            Scheduler,
            "getNextPackageToBuild",
            side_effect=RuntimeError("schedule"),
        ), patch.object(
            Scheduler,
            "notifyPackageBuildFailed",
            side_effect=delay_failure_record,
        ), patch.object(
            ThreadPool, "join_all", side_effect=record_join
        ):
            manager_thread = threading.Thread(target=run_manager, daemon=True)
            manager_thread.start()
            try:
                self.assertTrue(
                    signaled.wait(timeout=2),
                    "failure did not signal the event",
                )
                self.assertTrue(
                    joining.wait(timeout=2),
                    "manager did not begin joining workers",
                )
                self.assertTrue(Scheduler.event.is_set())
                self.assertEqual(Scheduler.listOfFailedPackages, [])
                self.assertFalse(
                    finished.is_set(),
                    "manager returned before failure was recorded",
                )
                record_failure.set()
                self.assertTrue(finished.wait(timeout=2))
                self.assertEqual(
                    Scheduler.listOfFailedPackages, ["Worker WorkerThread0"]
                )
                self.assertEqual(len(errors), 1)
                self.assertRegex(str(errors[0]), "Failed during building package")
            finally:
                record_failure.set()
                manager_thread.join(timeout=2)
                self.release_workers()
                manager_thread.join(timeout=2)
            self.assertFalse(manager_thread.is_alive())

    def test_manager_failure_wakes_idle_worker_and_joins_running_build(self):
        graph = {
            "dependent-1": ["failed-1", "running-1"],
            "failed-1": [],
            "running-1": [],
        }
        self.manager.sortedPackageList = list(graph)
        data = Mock()
        data.getBuildRequiresTreeOfBasePkgsForPkg.side_effect = lambda package: graph[
            package
        ]
        running, fail_build, finish_build = (
            threading.Event(),
            threading.Event(),
            threading.Event(),
        )
        waiting, idle_exited = threading.Event(), threading.Event()
        joining, finished = threading.Event(), threading.Event()
        errors, built, idle_names = [], [], []
        records_lock = threading.Lock()
        condition_wait = Scheduler.condition.wait
        mark_inactive = ThreadPool.makeWorkerThreadInActive
        join_workers = ThreadPool.join_all

        class Builder:
            def __init__(self, package, *args):
                self.package = package

            def build(self, done):
                with records_lock:
                    built.append(self.package)
                if self.package == "failed-1":
                    if not fail_build.wait(timeout=4):
                        raise AssertionError("test did not release failing build")
                    raise RuntimeError("leaf build failed")
                if self.package == "running-1":
                    running.set()
                    if not finish_build.wait(timeout=4):
                        raise AssertionError("test did not release running build")

        def record_wait(timeout=None):
            idle_names.append(threading.current_thread().name)
            waiting.set()
            return condition_wait(timeout)

        def record_inactive(name):
            mark_inactive(name)
            if name in idle_names:
                idle_exited.set()

        def record_join():
            joining.set()
            join_workers()

        def run_manager():
            try:
                self.manager._buildPackages(3)
            except BaseException as error:
                errors.append(error)
            finally:
                finished.set()

        with patch.object(constants, "rpmCheck", False), patch.object(
            Scheduler, "buildStage", BuildStage.PACKAGES
        ), patch.object(Scheduler, "pkgWeights", {}), patch.object(
            Scheduler, "_parseWeights"
        ), patch.object(
            SPECS, "getData", return_value=data
        ), patch(
            "WorkerThread.PackageBuilder", Builder
        ), patch.object(
            Scheduler.condition, "wait", side_effect=record_wait
        ), patch.object(
            ThreadPool, "makeWorkerThreadInActive", side_effect=record_inactive
        ), patch.object(
            ThreadPool, "join_all", side_effect=record_join
        ):
            manager_thread = threading.Thread(target=run_manager, daemon=True)
            manager_thread.start()
            try:
                self.assertTrue(running.wait(timeout=2), "second leaf did not start")
                self.assertTrue(
                    waiting.wait(timeout=2),
                    "third worker did not wait for dependencies",
                )
                fail_build.set()
                self.assertTrue(
                    joining.wait(timeout=2),
                    "manager did not react to the failure",
                )
                self.assertTrue(
                    idle_exited.wait(timeout=2),
                    "failure did not wake the idle worker",
                )
                self.assertFalse(
                    finished.is_set(),
                    "manager returned while a build remained active",
                )
                self.assertEqual(
                    Scheduler.listOfPackagesCurrentlyBuilding, {"running-1"}
                )
                self.assertEqual(Scheduler.listOfPackagesToBuild, {"dependent-1"})
                self.assertNotIn("dependent-1", built)
                finish_build.set()
                self.assertTrue(finished.wait(timeout=2))
                self.assertEqual(len(errors), 1)
                self.assertRegex(str(errors[0]), "Failed during building package")
                self.assertEqual(Scheduler.listOfFailedPackages, ["failed-1"])
                self.assertEqual(Scheduler.getDoneList(), ["running-1"])
                self.assertFalse(Scheduler.listOfPackagesCurrentlyBuilding)
                self.assertFalse(ThreadPool.activeWorkerThreads)
                self.assertCountEqual(built, ["failed-1", "running-1"])
            finally:
                fail_build.set()
                finish_build.set()
                manager_thread.join(timeout=2)
                with patch.object(constants, "rpmCheck", True):
                    self.release_workers()
                manager_thread.join(timeout=2)
            self.assertFalse(manager_thread.is_alive())


if __name__ == "__main__":
    unittest.main()
