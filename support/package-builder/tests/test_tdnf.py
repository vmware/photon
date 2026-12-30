"""TDNF refresh, repository configuration and cleanup without real installers."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from constants import SandboxType, constants
from TDNFSandbox import TDNF


class TDNFTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="builder-tdnf-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / "RPMS"
        self.repo.mkdir()
        context = patch.multiple(
            constants,
            create=True,
            stagePath=str(self.root),
            rpmPath=str(self.repo),
            sandboxType=SandboxType.CHROOT,
            releaseVersionToConsume="5.0",
            packageRepoPath="",
            packageRepoURL="https://packages.example.invalid",
            packageRepoSnapshotURL="",
            bootstrapRepoPath="",
        )
        context.start()
        self.addCleanup(context.stop)
        self.container = Mock()
        self.copied = []

        def copy_files(files, destination):
            self.copied.extend((Path(path), Path(path).read_text()) for path in files)

        self.container.putFiles.side_effect = copy_files
        for context in (
            patch("TDNFSandbox.Container", return_value=self.container),
            patch("TDNFSandbox.CommandUtils.runCmd", return_value=("", "", 0)),
            patch("TDNFSandbox.CommandUtils.umountWithRetry"),
        ):
            context.start()
            self.addCleanup(context.stop)

    def create(self):
        helper = TDNF(logger=Mock(), installRoot=str(self.root / "demo"))
        self.addCleanup(helper.clean)
        self.container.runCmd.side_effect = self.success
        return helper

    @staticmethod
    def success(command, **kwargs):
        kwargs["logfn"]("captured output")
        return "ignored stdout", "", 0

    def commands(self):
        return [call.args[0] for call in self.container.runCmd.call_args_list]

    def test_initialization_copies_configs_and_removes_temporary_sources(self):
        helper = self.create()
        self.assertEqual(len(self.copied), 2)
        self.assertTrue(all(not path.exists() for path, _ in self.copied))
        configs = "\n".join(content for _, content in self.copied)
        self.assertIn("[local]", configs)
        self.assertIn("[packages-snapshot]", configs)
        self.assertIn("https://packages.example.invalid", configs)
        self.assertTrue(helper._repoMounted)
        self.container.create.assert_called_once()

    def test_full_repository_config_created_once_on_demand(self):
        helper = self.create()
        helper.createPackagesRepoFile()
        helper.createPackagesRepoFile()
        self.assertEqual(len(self.copied), 3)
        self.assertIn("[packages]", self.copied[-1][1])
        self.assertIn("enabled=0", self.copied[-1][1])
        self.assertFalse(self.copied[-1][0].exists())

    def test_first_transaction_refreshes_only_local_then_reuses_metadata(self):
        helper = self.create()
        args = [
            "install",
            "pkg",
            "--disablerepo=*",
            "--enablerepo=local",
            "--enablerepo=packages-snapshot",
        ]
        original = list(args)
        self.assertEqual(helper.run(args), "captured output")
        helper.run(args)
        refresh, first, second = self.commands()
        self.assertEqual(
            refresh,
            [
                "tdnf",
                "makecache",
                "--refresh",
                "--disablerepo=*",
                "--enablerepo=local",
                "--installroot=/installRoot",
            ],
        )
        self.assertEqual(first, second)
        self.assertNotIn("--refresh", first)
        self.assertEqual(args, original)

    def test_metadata_change_refreshes_local_but_scope_change_does_not(self):
        helper = self.create()
        local = ["repoquery", "pkg", "--disablerepo=*", "--enablerepo=local"]
        fallback = local + [
            "--enablerepo=packages-snapshot",
            "--enablerepo=packages",
        ]
        helper.run(local)
        helper.run(fallback)
        self.assertEqual(sum("makecache" in cmd for cmd in self.commands()), 1)
        metadata = self.repo / "repodata" / "repomd.xml"
        metadata.parent.mkdir()
        metadata.write_text("generation one")
        helper.run(fallback)
        helper.run(local)
        self.assertEqual(sum("makecache" in cmd for cmd in self.commands()), 2)
        replacement = metadata.with_suffix(".new")
        replacement.write_text("generation two with different length")
        replacement.replace(metadata)
        helper.run(["repoquery", "pkg", "--disablerepo=*", "--enablerepo=packages"])
        self.assertEqual(sum("makecache" in cmd for cmd in self.commands()), 2)
        helper.run(local)
        self.assertEqual(sum("makecache" in cmd for cmd in self.commands()), 3)
        for command in self.commands():
            if "--refresh" in command:
                self.assertNotIn("--enablerepo=packages", command)
                self.assertNotIn("--enablerepo=packages-snapshot", command)

    def test_list_installed_does_not_mark_repositories_refreshed(self):
        helper = self.create()
        helper.run(["list", "--installed"])
        helper.run(["upgrade", "-y"])
        self.assertEqual(
            [cmd[1] for cmd in self.commands()],
            ["list", "makecache", "upgrade"],
        )

    def test_failed_refresh_is_retried_and_does_not_run_transaction(self):
        helper = self.create()
        self.container.runCmd.side_effect = None
        self.container.runCmd.return_value = ("", "bad metadata", 1)
        with self.assertRaisesRegex(Exception, "cannot install"):
            helper.run(["install", "pkg"], errMsg="cannot install")
        helper.run(["install", "pkg"], ignore_rc=True)
        self.assertTrue(all("makecache" in cmd for cmd in self.commands()))
        self.container.runCmd.side_effect = self.success
        helper.run(["install", "pkg"])
        self.assertEqual(
            [cmd[1] for cmd in self.commands()],
            ["makecache", "makecache", "makecache", "install"],
        )

    def test_failed_install_does_not_invalidate_successful_metadata_refresh(
        self,
    ):
        helper = self.create()

        def run(command, **kwargs):
            if "install" in command:
                return "", "package missing", 1
            return self.success(command, **kwargs)

        self.container.runCmd.side_effect = run
        with self.assertRaisesRegex(Exception, "cannot install"):
            helper.run(["install", "pkg"], errMsg="cannot install")
        self.container.runCmd.side_effect = self.success
        helper.run(["install", "pkg"])
        self.assertEqual(
            [cmd[1] for cmd in self.commands()],
            ["makecache", "install", "install"],
        )

    def test_local_refresh_preserves_explicit_releasever(self):
        helper = self.create()
        for release_args in (["--releasever=5.0"], ["--releasever", "5.0"]):
            with self.subTest(args=release_args):
                helper._localRepoGeneration = object()
                self.container.runCmd.reset_mock()
                helper.run(["repoquery", "pkg"] + release_args)
                refresh, query = self.commands()
                self.assertEqual(refresh[-len(release_args) :], release_args)
                for arg in release_args:
                    self.assertIn(arg, query)

    def test_remote_only_transactions_never_force_refresh(self):
        helper = self.create()
        for repo in ("packages", "packages-snapshot", "bootstrap"):
            helper.run(["install", "pkg", "--disablerepo=*", f"--enablerepo={repo}"])
        self.assertEqual(len(self.commands()), 3)
        self.assertTrue(all("--refresh" not in cmd for cmd in self.commands()))
        helper.run(["install", "pkg", "--disablerepo=*", "--enablerepo=local"])
        self.assertEqual(self.commands()[-2][1], "makecache")

    def test_repository_overrides_respect_order_globs_and_separate_arguments(
        self,
    ):
        for args, expected in (
            ([], True),
            (["--disablerepo=*"], False),
            (["--disablerepo=*", "--enablerepo=local"], True),
            (["--enablerepo=local", "--disablerepo=*"], False),
            (["--disablerepo=*", "--enablerepo=packages,loc*"], True),
            (["--disablerepo", "*", "--enablerepo", "local"], True),
            (["--disablerepo=local", "--enablerepo=packages"], False),
        ):
            with self.subTest(args=args):
                self.assertEqual(TDNF._localRepoEnabled(args), expected)

    def test_explicit_refresh_is_preserved_without_duplicate_flags(self):
        helper = self.create()
        helper.run(
            [
                "install",
                "pkg",
                "--disablerepo=*",
                "--enablerepo=packages",
                "--refresh",
            ]
        )
        self.assertEqual(len(self.commands()), 1)
        self.assertEqual(self.commands()[0].count("--refresh"), 1)

    def test_shared_repository_lock_allows_concurrent_transactions(self):
        helper = self.create()
        barrier = threading.Barrier(2, timeout=2)

        def run(command, **kwargs):
            barrier.wait()
            return self.success(command, **kwargs)

        self.container.runCmd.side_effect = run
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [
                pool.submit(helper.run, ["list", "--installed"]) for _ in range(2)
            ]
            self.assertEqual(
                [result.result(timeout=3) for result in results],
                ["captured output", "captured output"],
            )

    def test_cleanup_destroys_container_before_unmount_and_is_idempotent(self):
        helper = self.create()
        order = []
        self.container.destroy.side_effect = lambda: order.append("destroy")
        with patch.object(
            helper.cmdUtils,
            "umountWithRetry",
            side_effect=lambda path: order.append("unmount"),
        ):
            helper.clean()
            helper.clean()
        self.assertEqual(order, ["destroy", "unmount"])
        self.assertIsNone(helper.sandbox)
        self.assertFalse(helper._repoMounted)
        self.assertFalse(Path(helper.repoPath).exists())

    def test_container_cleanup_failure_still_unmounts_repository(self):
        helper = self.create()
        self.container.destroy.side_effect = RuntimeError("destroy failed")
        try:
            with patch.object(helper.cmdUtils, "umountWithRetry") as unmount:
                with self.assertRaisesRegex(RuntimeError, "destroy failed"):
                    helper.clean()
                unmount.assert_called_once_with(helper.repoPath)
            self.assertFalse(helper._repoMounted)
            self.assertFalse(Path(helper.repoPath).exists())
        finally:
            self.container.destroy.side_effect = None

    def test_failed_container_initialization_releases_repository_mount(self):
        self.container.create.side_effect = RuntimeError("create failed")
        with patch("TDNFSandbox.CommandUtils.umountWithRetry") as unmount:
            with self.assertRaisesRegex(RuntimeError, "create failed"):
                TDNF(logger=Mock(), installRoot=str(self.root / "demo"))
        unmount.assert_called_once()
        self.container.destroy.assert_called_once()
        self.assertFalse((self.root / "tdnf-repos/local-demo").exists())

    def test_failed_config_copy_cleans_temporary_file_and_container(self):
        paths = []

        def fail(files, destination):
            paths.extend(Path(path) for path in files)
            raise RuntimeError("copy failed")

        self.container.putFiles.side_effect = fail
        with self.assertRaisesRegex(RuntimeError, "copy failed"):
            TDNF(logger=Mock(), installRoot=str(self.root / "demo"))
        self.assertTrue(paths)
        self.assertTrue(all(not path.exists() for path in paths))
        self.container.destroy.assert_called_once()

    def test_failed_mount_does_not_attempt_unmount_or_create_container(self):
        with patch(
            "TDNFSandbox.CommandUtils.runCmd",
            side_effect=RuntimeError("mount failed"),
        ), patch("TDNFSandbox.CommandUtils.umountWithRetry") as unmount:
            with self.assertRaisesRegex(RuntimeError, "mount failed"):
                TDNF(logger=Mock(), installRoot=str(self.root / "demo"))
        unmount.assert_not_called()
        self.container.create.assert_not_called()
        self.assertFalse((self.root / "tdnf-repos/local-demo").exists())

    def test_installed_json_keeps_epoch_version_release_and_architecture(self):
        helper = self.create()
        self.assertEqual(
            helper.processInstalled(
                json.dumps(
                    [
                        {
                            "Name": "lib-demo",
                            "Evr": "2:1.5-3.ph5",
                            "Arch": "aarch64",
                        },
                        {"Name": "data", "Evr": "1-1.ph5", "Arch": "noarch"},
                    ]
                )
            ),
            ["lib-demo-2:1.5-3.ph5.aarch64", "data-1-1.ph5.noarch"],
        )
        self.assertEqual(helper.processInstalled("{}"), [])
        with self.assertRaises(json.JSONDecodeError):
            helper.processInstalled("not json")


if __name__ == "__main__":
    unittest.main()
