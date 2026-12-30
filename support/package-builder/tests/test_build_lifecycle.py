"""Build lifecycle regressions without invoking RPM, Docker, or package installers."""

from contextlib import ExitStack
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
import warnings
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from constants import BuildMode, BuildStage, constants
from PackageBuilder import PackageBuilder
from PackageManager import PackageManager
from PackageUtils import PackageUtils
from SpecData import SPECS


class BuildFixture(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        temporary = tempfile.TemporaryDirectory(prefix="builder-lifecycle-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.logger = MagicMock()
        self.data = MagicMock()
        self.data.isNetworkRequired.return_value = False
        self.data.isCheckAvailable.return_value = True
        self.data.getSources.return_value = []
        self.data.getPatches.return_value = []
        self.data.getSpecFile.return_value = str(self.root / "demo.spec")
        for context in (
            patch("Logger.Logger.getLogger", return_value=self.logger),
            patch.object(SPECS, "getData", return_value=self.data),
            patch.multiple(
                constants,
                create=True,
                rpmCheck=False,
                rpmCheckStopOnError=True,
                resume_build=False,
                buildDbgInfoRpm=False,
                buildDbgInfoRpmList=[],
                buildSrcRpm=True,
                userDefinedMacros={},
                buildOptions={},
                extrasourcesURLs={},
                topDirPath="/usr/src/photon",
                CopyToSandboxDict={},
                listCoreToolChainPackages=[],
                testLogger=MagicMock(),
            ),
        ):
            context.start()
            self.addCleanup(context.stop)
        self.sandbox = MagicMock()
        self.sandbox.name = "demo-sandbox"
        self.sandbox.getRootPath.return_value = str(self.root / "sandbox")


class RPMExecutionTests(BuildFixture):
    def setUp(self):
        super().setUp()
        self.utility = PackageUtils(BuildStage.PACKAGES, BuildMode.STANDARD)
        self.log = self.root / "build.log"
        self.sandbox.runCmd.return_value = ("", "", 0)

    def build(self, macros=None):
        return self.utility._buildRPM(
            self.sandbox,
            "/SPECS/demo.spec",
            str(self.log),
            "demo",
            "1",
            [] if macros is None else macros,
        )

    def test_worker_exceptions_and_missing_status_reach_caller(self):
        for error in (
            RuntimeError("sandbox died"),
            KeyboardInterrupt("cancelled"),
        ):
            with self.subTest(error=type(error).__name__):
                self.sandbox.runCmd.side_effect = error
                with self.assertRaises(type(error)) as raised:
                    self.build()
                self.assertIs(raised.exception, error)
        self.sandbox.runCmd.side_effect = None
        self.sandbox.runCmd.return_value = ("", "", None)
        with self.assertRaisesRegex(RuntimeError, "No build exit status"):
            self.build()

    def test_log_open_failure_reaches_caller_without_running_sandbox(self):
        self.log = self.root / "missing" / "build.log"
        with self.assertRaises(FileNotFoundError):
            self.build()
        self.sandbox.runCmd.assert_not_called()

    def test_nonzero_build_status_is_not_a_success(self):
        for status in (1, 127, -9):
            with self.subTest(status=status):
                self.sandbox.runCmd.return_value = ("", "", status)
                with self.assertRaisesRegex(Exception, "Building rpm is failed"):
                    self.build()

    def test_success_reads_binary_log_and_separates_rpm_and_srpm_paths(self):
        def run(command, *, logfile, **kwargs):
            logfile.write(
                b"compiler warning: \xff\n"
                b"Wrote: /usr/src/photon/RPMS/x86_64/demo-1-1.ph5.x86_64.rpm\n"
                b"Wrote: /usr/src/photon/SRPMS/demo-1-1.ph5.src.rpm\n"
                b"prefix Wrote: /RPMS/not-an-output.rpm\n"
                b"Wrote: /some/other/file\n"
            )
            self.assertTrue(kwargs["ignore_rc"])
            return "", "", 0

        self.sandbox.runCmd.side_effect = run
        self.assertEqual(
            self.build(),
            (
                ["/usr/src/photon/RPMS/x86_64/demo-1-1.ph5.x86_64.rpm"],
                ["/usr/src/photon/SRPMS/demo-1-1.ph5.src.rpm"],
            ),
        )
        command = self.sandbox.runCmd.call_args.args[0]
        self.assertIn("-ba", command)
        self.assertIn("--nocheck", command)

    def test_build_options_and_network_requirement_reach_sandbox(self):
        self.data.isNetworkRequired.return_value = True
        with patch.object(constants, "resume_build", True):
            self.build(["feature 1", "path /some directory"])
        args, kwargs = self.sandbox.runCmd.call_args
        command = args[0]
        for value in ("--noprep", "feature 1", "path /some directory"):
            self.assertIn(value, command)
        self.assertTrue(kwargs["network_required"])

    def test_debug_package_toggle_preserves_explicit_debug_builds(self):
        for enabled, allowlist, suppressed in (
            (False, [], True),
            (True, [], False),
            (False, ["demo"], False),
        ):
            with self.subTest(enabled=enabled, allowlist=allowlist), patch.multiple(
                constants,
                buildDbgInfoRpm=enabled,
                buildDbgInfoRpmList=allowlist,
            ):
                self.build()
                self.assertEqual(
                    "debug_package %{nil}" in self.sandbox.runCmd.call_args.args[0],
                    suppressed,
                )

    def test_check_mode_reports_pass_fail_and_missing_check(self):
        for available, status, stop, label, raises in (
            (True, 0, True, "PASS", False),
            (True, 1, False, "FAIL", False),
            (True, 1, True, "FAIL", True),
            (False, 0, True, "N/A", False),
        ):
            with self.subTest(
                available=available, status=status, stop=stop
            ), patch.multiple(
                constants,
                rpmCheck=True,
                rpmCheckStopOnError=stop,
            ):
                constants.testLogger.reset_mock()
                self.data.isCheckAvailable.return_value = available
                self.sandbox.runCmd.return_value = ("", "", status)
                if raises:
                    with self.assertRaisesRegex(Exception, "RPM check is failed"):
                        self.build()
                else:
                    self.assertEqual(self.build(), ([], []))
                constants.testLogger.info.assert_called_once_with(
                    f"\n#### demo: {label} ####\n"
                )
                command = self.sandbox.runCmd.call_args.args[0]
                self.assertIn("-bi" if available else "--clean", command)
                self.assertNotIn("--nocheck", command)

    def test_check_worker_failure_never_reports_pass(self):
        with patch.object(constants, "rpmCheck", True):
            for outcome in ("exception", "missing_status"):
                with self.subTest(outcome=outcome):
                    constants.testLogger.reset_mock()
                    self.sandbox.runCmd.side_effect = (
                        RuntimeError("sandbox died") if outcome == "exception" else None
                    )
                    self.sandbox.runCmd.return_value = ("", "", None)
                    with self.assertRaises(RuntimeError):
                        self.build()
                    constants.testLogger.info.assert_not_called()


class RPMValidationTests(BuildFixture):
    def setUp(self):
        super().setUp()
        self.utility = PackageUtils(BuildStage.PACKAGES, BuildMode.STANDARD)
        self.rpm = "/usr/src/photon/RPMS/x86_64/demo-1-1.ph5.x86_64.rpm"
        self.debug = "/usr/src/photon/RPMS/x86_64/demo-debuginfo-1-1.ph5.x86_64.rpm"
        self.srpm = "/usr/src/photon/SRPMS/demo-1-1.ph5.src.rpm"
        for context in (
            patch.object(self.utility, "_copySources"),
            patch.object(
                self.utility,
                "_buildRPM",
                return_value=([self.rpm, self.debug], [self.srpm]),
            ),
        ):
            context.start()
            self.addCleanup(context.stop)

    def build(self):
        return self.utility.buildRPMSForGivenPackage(
            self.sandbox,
            "demo",
            "1",
            str(self.root),
        )

    def test_debug_validation_reads_sandbox_outputs_and_excludes_debuginfo(
        self,
    ):
        with patch.object(
            self.utility, "CheckForDbgSymbols", return_value=False
        ) as check:
            result = self.build()
        check.assert_called_once_with([str(self.root / "sandbox") + self.rpm])
        self.assertEqual(result, ([self.rpm, self.debug], [self.srpm]))

    def test_prohibited_debug_symbols_fail_validation(self):
        with patch(
            "PackageUtils.CommandUtils.runCmd",
            return_value=("/usr/lib/debug/.build-id/ab/cd.debug\n", "", 0),
        ) as run:
            with self.assertRaisesRegex(Exception, "Rpm sanity check error"):
                self.build()
        self.assertEqual(
            run.call_args.args[0],
            ["rpm", "-qlp", str(self.root / "sandbox") + self.rpm],
        )

    def test_valid_file_list_passes_and_rpm_query_failure_propagates(self):
        with patch(
            "PackageUtils.CommandUtils.runCmd",
            return_value=("/usr/bin/demo\n/usr/share/doc/demo\n", "", 0),
        ):
            self.assertFalse(self.utility.CheckForDbgSymbols(["/mock/demo.rpm"]))
        with patch(
            "PackageUtils.CommandUtils.runCmd",
            side_effect=RuntimeError("query failed"),
        ):
            with self.assertRaisesRegex(RuntimeError, "query failed"):
                self.utility.CheckForDbgSymbols(["/mock/demo.rpm"])

    def test_check_mode_skips_package_validation_and_selects_test_log(self):
        with patch.object(constants, "rpmCheck", True), patch.object(
            self.utility,
            "CheckForDbgSymbols",
        ) as check:
            self.build()
        check.assert_not_called()
        self.assertEqual(
            self.utility._buildRPM.call_args.args[2],
            str(self.root / "demo-test.log"),
        )

    def test_configured_and_user_macros_reach_build_without_mutating_inputs(
        self,
    ):
        build_options = {
            "demo": {
                "pullsources": ["https://example.test"],
                "macros": ["feature 1"],
            }
        }
        with patch.multiple(
            constants,
            buildOptions=build_options,
            userDefinedMacros={"build_clang": "1"},
        ), patch.object(
            self.utility,
            "CheckForDbgSymbols",
            return_value=False,
        ):
            self.build()
        self.assertEqual(
            self.utility._buildRPM.call_args.args[-1],
            ["feature 1", "build_clang 1"],
        )
        self.assertEqual(build_options["demo"]["macros"], ["feature 1"])


class PackageLifecycleTests(BuildFixture):
    def setUp(self):
        super().setUp()
        self.builder = PackageBuilder.__new__(PackageBuilder)
        self.builder.package, self.builder.version = "demo", "1-1.ph5"
        self.builder.buildStage = BuildStage.PACKAGES
        self.builder.buildMode = BuildMode.STANDARD
        self.builder.logName, self.builder.logPath = "mock-build", str(self.root)
        self.builder.logger, self.builder.sandbox = self.logger, self.sandbox
        self.builder.srp = MagicMock()
        self.builder.srp.isEnabled.return_value = False
        self.tdnf, self.toolchain, self.utility = (
            MagicMock(),
            MagicMock(),
            MagicMock(),
        )
        self.rpm = "/usr/src/photon/RPMS/x86_64/demo-1-1.ph5.x86_64.rpm"
        self.srpm = "/usr/src/photon/SRPMS/demo-1-1.ph5.src.rpm"
        self.utility.buildRPMSForGivenPackage.return_value = (
            [self.rpm],
            [self.srpm],
        )
        self.tdnf.processInstalled.return_value = ["gcc-12-1.ph5.x86_64"]
        self.events = []

        def install_toolchain(*args, **kwargs):
            self.events.append("toolchain")
            return self.tdnf.processInstalled.return_value

        self.toolchain.installToolchainRPMS.side_effect = install_toolchain
        self.builder._installDependencies = MagicMock(
            side_effect=lambda *a, **k: self.events.append("dependencies")
        )
        self.tdnf.run.side_effect = lambda *a, **k: self.events.append(
            "installed-query"
        )
        self.builder.srp.finalize.side_effect = lambda: self.events.append("finalize")
        self.sandbox.destroy.side_effect = lambda: self.events.append("destroy")
        for target, replacement in (
            ("PackageBuilder.TDNF", self.tdnf),
            ("PackageBuilder.ToolChainUtils", self.toolchain),
            ("PackageBuilder.PackageUtils", self.utility),
        ):
            context = patch(target, return_value=replacement)
            context.start()
            self.addCleanup(context.stop)
        self.publish = self.stack.enter_context(
            patch(
                "PackageBuilder.RepoUtil.signAndMoveRPMsToRepo",
                side_effect=lambda *a, **k: self.events.append("publish"),
            )
        )
        self.tail = self.stack.enter_context(
            patch("PackageBuilder.CommandUtils.runCmd")
        )

    def test_final_installed_inputs_and_outputs_precede_publication(self):
        self.tdnf.processInstalled.return_value = [
            "gcc-12-1.ph5.x86_64",
            "demo-1-1.ph5.x86_64",
            "/cached/demo-1-1.ph5.x86_64.rpm",
            "demo-1:1-1.ph5.x86_64",
        ]
        self.builder._buildPackage([])
        self.assertEqual(
            [event for event in self.events if event != "installed-query"],
            ["toolchain", "dependencies", "finalize", "publish", "destroy"],
        )
        self.builder.srp.addInputRPMS.assert_called_once_with(
            ["gcc-12-1.ph5.x86_64", "demo-1:1-1.ph5.x86_64"]
        )
        self.builder.srp.addOutputRPMS.assert_called_once_with([self.rpm, self.srpm])
        self.publish.assert_called_once_with(
            str(self.root / "sandbox"), [self.rpm], [self.srpm]
        )
        # TDNF ownership is covered by the dependency-installation tests.

    def test_closed_provenance_action_is_not_audited_during_cleanup(self):
        def destroy():
            self.sandbox.cmdAudit(["umount", "/buildroot"], {})

        self.sandbox.destroy.side_effect = destroy
        self.sandbox.cmdAudit = self.builder.srpLogCommand
        self.builder._buildPackage([])
        self.builder.srp.addCommand.assert_not_called()
        self.builder.srp.finalize.assert_called_once_with()

    def test_cleanup_failure_after_publication_keeps_build_successful(self):
        self.sandbox.destroy.side_effect = RuntimeError("cleanup failed")
        self.builder._buildPackage([])
        self.publish.assert_called_once()
        self.logger.exception.assert_called_with(
            "Package published, but sandbox cleanup failed"
        )

    def test_failure_before_publication_retains_sandbox_and_never_publishes(
        self,
    ):
        for operation in (
            self.builder.srp.initialize,
            self.sandbox.create,
            self.toolchain.installToolchainRPMS,
            self.builder._installDependencies,
            self.utility.buildRPMSForGivenPackage,
            self.builder.srp.addObservation,
            self.builder.srp.addOutputRPMS,
            self.builder.srp.finalize,
        ):
            with self.subTest(operation=operation._mock_name):
                error = RuntimeError("injected failure")
                previous = operation.side_effect
                operation.side_effect = error
                try:
                    with self.assertRaises(RuntimeError) as raised:
                        self.builder._buildPackage([])
                    self.assertIs(raised.exception, error)
                    self.publish.assert_not_called()
                    self.sandbox.destroy.assert_not_called()
                finally:
                    operation.side_effect = previous

    def test_publication_failure_retains_sandbox_and_propagates(self):
        self.publish.side_effect = RuntimeError("publication failed")
        with self.assertRaisesRegex(RuntimeError, "publication failed"):
            self.builder._buildPackage([])
        self.sandbox.destroy.assert_not_called()
        self.builder.srp.finalize.assert_called_once_with()

    def test_log_tail_failure_does_not_replace_build_failure(self):
        error = RuntimeError("build failed")
        self.utility.buildRPMSForGivenPackage.side_effect = error
        self.tail.side_effect = RuntimeError("tail failed")
        with self.assertRaises(RuntimeError) as raised:
            self.builder._buildPackage([])
        self.assertIs(raised.exception, error)

    def test_check_mode_does_not_publish(self):
        with patch.object(constants, "rpmCheck", True):
            self.builder._buildPackage([])
        self.publish.assert_not_called()
        self.sandbox.destroy.assert_called_once()

    def test_sources_config_is_loaded_once_and_only_checksums_are_recorded(
        self,
    ):
        self.builder.srp.isEnabled.return_value = True
        self.data.getSources.return_value = [
            "source.tar.gz",
            "patch.diff",
            "other.tar.gz",
        ]
        source_data = MagicMock()
        source_data.getChecksum.side_effect = ["abc", None, "def"]
        with patch("PackageBuilder.SOURCES") as sources:
            sources.return_value.getData.return_value = source_data
            self.builder._buildPackage([])
        sources.assert_called_once_with(str(self.root))
        self.assertEqual(
            [call.args for call in self.builder.srp.addInputSource.call_args_list],
            [("source.tar.gz", "abc"), ("other.tar.gz", "def")],
        )

    def test_already_built_package_is_skipped_unless_check_mode(self):
        self.data.getSpecNameForVersion.return_value = "demo"
        with patch.object(self.builder, "_buildPackage") as build:
            self.builder.build(["demo-1-1.ph5"])
            build.assert_not_called()
            with patch.object(constants, "rpmCheck", True):
                self.builder.build(["demo-1-1.ph5"])
            build.assert_called_once()

    def test_nonpositive_worker_count_is_rejected_before_initialization(self):
        manager = PackageManager.__new__(PackageManager)
        with patch.object(manager, "_initializeScheduler") as initialize:
            for count in (0, -1):
                with self.subTest(count=count), self.assertRaisesRegex(
                    ValueError, "worker"
                ):
                    manager._buildPackages(count)
            initialize.assert_not_called()


class SandboxBaseCreationTests(BuildFixture):
    def setUp(self):
        super().setUp()
        # Capture file lifetime warnings so explicit closure remains covered.
        self.resource_warnings = self.stack.enter_context(
            warnings.catch_warnings(record=True)
        )
        warnings.simplefilter("always", ResourceWarning)
        self.manager = PackageManager.__new__(PackageManager)
        self.manager.logger = self.logger
        self.manager.installRootPath = str(self.root / "base")
        self.manager.buildStageMarkerFile = str(self.root / "build.stage")
        self.manager.cmdUtils = MagicMock()
        self.tdnf = MagicMock()
        self.factory = self.stack.enter_context(
            patch("PackageManager.TDNF", return_value=self.tdnf)
        )
        self.stack.enter_context(patch("PackageManager.RepoUtil.updateRepoData"))
        scheduler = self.stack.enter_context(patch("PackageManager.Scheduler"))
        scheduler.buildStage, scheduler.buildMode = (
            BuildStage.CORE_TOOLCHAIN,
            BuildMode.STANDARD,
        )
        self.stack.enter_context(
            patch.multiple(
                constants,
                create=True,
                buildImagesPath=str(self.root / "images"),
                toolchainBootstrap=False,
                releaseVersionToConsume="5.0",
            )
        )

    def commands(self):
        return [call.kwargs["args"] for call in self.tdnf.run.call_args_list]

    def test_base_creation_installs_removes_and_records_successful_stage(self):
        self.manager._createSandboxBase(
            releaseVer="5.0",
            packagesToRemove=["old"],
            packagesToInstall=["new"],
            preSteps=[["prepare", "base"]],
            postSteps=[["finish", "base"]],
        )
        commands = self.commands()
        self.assertEqual(len(commands), 4)
        self.assertTrue(all("--releasever=5.0" in command for command in commands))
        for command, suffix in zip(
            commands,
            (
                ["makecache", "--refresh"],
                ["upgrade", "-y"],
                ["remove", "-y", "old"],
                ["install", "-y", "--setopt=tsflags=nodocs", "new"],
            ),
        ):
            self.assertEqual(command[-len(suffix) :], suffix)
        self.assertEqual(
            Path(self.manager.buildStageMarkerFile).read_text(),
            "core_toolchain",
        )
        self.assertEqual(
            [call.args[0] for call in self.manager.cmdUtils.runCmd.call_args_list],
            [["prepare", "base"], ["finish", "base"]],
        )
        self.tdnf.clean.assert_called_once_with()

    def test_bootstrap_uses_consumed_release_and_existing_base_is_reused(self):
        with patch.object(constants, "toolchainBootstrap", True):
            self.manager._createSandboxBase()
        self.assertTrue(
            all("--releasever=5.0" in command for command in self.commands())
        )
        self.factory.reset_mock()
        self.manager._createSandboxBase()
        self.factory.assert_not_called()

    def test_overwrite_removes_existing_base_before_recreating_it(self):
        Path(self.manager.installRootPath).mkdir()
        self.manager._createSandboxBase(overwrite=True)
        self.manager.cmdUtils.runCmd.assert_called_once_with(
            ["rm", "-rf", "--one-file-system", self.manager.installRootPath]
        )
        self.factory.assert_called_once()

    def test_transaction_failure_cleans_helper_and_requests_base_removal(self):
        failure = RuntimeError("install failed")
        self.tdnf.run.side_effect = failure
        with self.assertRaises(RuntimeError) as raised:
            self.manager._createSandboxBase()
        self.assertIs(raised.exception, failure)
        self.tdnf.clean.assert_called_once_with()
        self.manager.cmdUtils.runCmd.assert_called_once_with(
            ["rm", "-rf", self.manager.installRootPath]
        )

    def test_stage_marker_file_is_closed_explicitly(self):
        self.manager._createSandboxBase()
        self.assertFalse(
            [
                item
                for item in self.resource_warnings
                if issubclass(item.category, ResourceWarning)
            ]
        )

    def test_base_archive_has_separate_tar_destination_option(self):
        self.manager._createSandboxBase(baseImage="base.tar.gz")
        self.manager.cmdUtils.runCmd.assert_called_once_with(
            [
                "tar",
                "--same-owner",
                "-pxf",
                str(self.root / "images" / "base.tar.gz"),
                "-C",
                self.manager.installRootPath,
            ]
        )

    def test_upgrade_exclusions_belong_to_upgrade_transaction(self):
        self.manager._createSandboxBase(packagesToExcludeForUpgrade=["photon-release"])
        commands = self.commands()
        upgrades = [command for command in commands if "upgrade" in command]
        self.assertEqual(len(upgrades), 1)
        self.assertIn("--exclude", upgrades[0])
        self.assertIn("photon-release", upgrades[0])
        self.assertEqual(len(commands), 2)

    def test_base_archive_extracts_into_target_directory(self):
        images = self.root / "images"
        images.mkdir()
        payload = self.root / "payload"
        payload.write_text("sandbox archive content")
        with tarfile.open(images / "base.tar.gz", "w:gz") as archive:
            archive.add(payload, arcname="marker")

        def extract(command):
            self.assertEqual(command[0], "tar")
            return subprocess.run(command, check=True, capture_output=True, timeout=5)

        self.manager.cmdUtils.runCmd.side_effect = extract
        self.manager._createSandboxBase(baseImage="base.tar.gz")
        self.assertEqual(
            (Path(self.manager.installRootPath) / "marker").read_text(),
            "sandbox archive content",
        )

    def test_upgrade_excludes_each_package_without_affecting_other_transactions(
        self,
    ):
        exclusions = ["photon-release", "linux*"]
        self.manager._createSandboxBase(
            packagesToExcludeForUpgrade=exclusions, packagesToInstall=["new"]
        )
        commands = self.commands()
        self.assertEqual(len(commands), 3)
        upgrade = next(command for command in commands if "upgrade" in command)
        self.assertEqual(
            upgrade[upgrade.index("upgrade") :],
            [
                "upgrade",
                "-y",
                "--exclude",
                "photon-release",
                "--exclude",
                "linux*",
            ],
        )
        self.assertTrue(
            all(
                "--exclude" not in command
                for command in commands
                if "upgrade" not in command
            )
        )
        self.assertEqual(exclusions, ["photon-release", "linux*"])

    def test_empty_upgrade_exclusions_do_not_add_an_option_or_transaction(
        self,
    ):
        self.manager._createSandboxBase(packagesToExcludeForUpgrade=[])
        commands = self.commands()
        self.assertEqual(len(commands), 2)
        self.assertTrue(all("--exclude" not in command for command in commands))


if __name__ == "__main__":
    unittest.main()
