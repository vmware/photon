"""Build-root installation contracts independent of RPM publication changes."""

from itertools import product
from unittest.mock import MagicMock, patch

from test_build_lifecycle import BuildFixture
from PackageBuilder import PackageBuilder
from constants import BuildMode, BuildStage, constants


class DependencyBuildLifecycleTests(BuildFixture):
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
        self.tdnf.processInstalled.return_value = ["gcc-12-1.ph5.x86_64"]
        self.events = []
        self.toolchain.installToolchainRPMS.side_effect = self.install_toolchain
        self.builder._installDependencies = MagicMock(
            side_effect=lambda *a, **k: self.events.append("dependencies"),
        )
        self.builder._enforceStrictDependencies = MagicMock(
            side_effect=lambda *a, **k: self.events.append("strict"),
        )
        self.tdnf.run.side_effect = self.run_tdnf
        self.tdnf.clean.side_effect = lambda: self.events.append("clean")
        self.utility.buildRPMSForGivenPackage.side_effect = self.build_rpms
        for target, replacement in (
            ("PackageBuilder.TDNF", self.tdnf),
            ("PackageBuilder.ToolChainUtils", self.toolchain),
            ("PackageBuilder.PackageUtils", self.utility),
        ):
            context = patch(target, return_value=replacement)
            context.start()
            self.addCleanup(context.stop)
        self.stack.enter_context(patch("PackageBuilder.CommandUtils.runCmd"))
        self.stack.enter_context(patch("PackageBuilder.RepoUtil.signAndMoveRPMsToRepo"))

    def install_toolchain(self, *args, **kwargs):
        self.events.append("toolchain")
        return ["bootstrap-only-1-1.ph5.x86_64"]

    def run_tdnf(self, args, **kwargs):
        self.events.append("upgrade" if args[0] == "upgrade" else "query")
        return "installed inputs"

    def build_rpms(self, *args, **kwargs):
        self.events.append("build")
        return [], []

    def test_upgrade_once_before_installs_and_capture_inputs_after_all_installs(
        self,
    ):
        stages = (
            BuildStage.CORE_TOOLCHAIN,
            BuildStage.TOOLCHAIN,
            BuildStage.PACKAGES,
        )
        for stage, mode, core in product(stages, BuildMode, (False, True)):
            with self.subTest(stage=stage, mode=mode, core=core):
                self.events.clear()
                for mock in (
                    self.tdnf,
                    self.toolchain,
                    self.builder.srp,
                    self.builder._installDependencies,
                    self.builder._enforceStrictDependencies,
                ):
                    mock.reset_mock()
                self.builder.buildStage, self.builder.buildMode = stage, mode
                with patch.object(
                    constants,
                    "listCoreToolChainPackages",
                    ["demo"] if core else [],
                ):
                    self.builder._buildPackage([])
                self.assertEqual(
                    self.events,
                    [
                        "upgrade",
                        "toolchain",
                        "strict" if core else "dependencies",
                        "query",
                        "clean",
                        "build",
                    ],
                )
                commands = [
                    call.kwargs["args"] for call in self.tdnf.run.call_args_list
                ]
                self.assertEqual(
                    commands[0][:3],
                    ["upgrade", "-y", "--exclude=photon-release"],
                )
                self.assertEqual(
                    commands[-1],
                    ["list", "--installed", "--disablerepo=*", "-j"],
                )
                self.toolchain.installToolchainRPMS.assert_called_once_with(
                    self.sandbox,
                    "demo",
                    "1-1.ph5",
                    tdnf=self.tdnf,
                )
                helper = (
                    self.builder._enforceStrictDependencies
                    if core
                    else self.builder._installDependencies
                )
                helper.assert_called_once_with(constants.buildArch, tdnf=self.tdnf)
                self.tdnf.clean.assert_called_once_with()
                self.builder.srp.addInputRPMS.assert_called_once_with(
                    ["gcc-12-1.ph5.x86_64"],
                )

    def test_upgrade_failure_stops_before_installs_and_cleans_shared_helper(
        self,
    ):
        error = RuntimeError("upgrade failed")
        self.tdnf.run.side_effect = error
        with self.assertRaises(RuntimeError) as raised:
            self.builder._buildPackage([])
        self.assertIs(raised.exception, error)
        self.toolchain.installToolchainRPMS.assert_not_called()
        self.builder._installDependencies.assert_not_called()
        self.utility.buildRPMSForGivenPackage.assert_not_called()
        self.tdnf.clean.assert_called_once_with()

    def test_input_query_failure_prevents_build_and_cleans_shared_helper(self):
        def run(args, **kwargs):
            if args[0] == "list":
                raise RuntimeError("query failed")
            return self.run_tdnf(args, **kwargs)

        self.tdnf.run.side_effect = run
        with self.assertRaisesRegex(RuntimeError, "query failed"):
            self.builder._buildPackage([])
        self.utility.buildRPMSForGivenPackage.assert_not_called()
        self.tdnf.clean.assert_called_once_with()

    def test_cleanup_failure_before_build_is_reported(self):
        self.tdnf.clean.side_effect = RuntimeError("cleanup failed")
        with self.assertRaisesRegex(RuntimeError, "cleanup failed"):
            self.builder._buildPackage([])
        self.utility.buildRPMSForGivenPackage.assert_not_called()
