"""Dependency installation contracts; all external build operations are mocked."""

from collections import defaultdict
from itertools import product
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from constants import BuildMode, BuildStage, constants
from PackageBuilder import PackageBuilder
from PackageUtils import PackageUtils
from SpecData import SPECS, SpecData
from ToolChainUtils import ToolChainUtils


def dependency(name, operator, version):
    return SimpleNamespace(package=name, compare=operator, version=version)


class DependencyInstallationContracts(unittest.TestCase):
    def setUp(self):
        self.tdnf = MagicMock()
        self.tdnf.run.side_effect = lambda args, **kwargs: (
            args[1] if args[0] == "repoquery" else ""
        )
        self.tdnf.processInstalled.return_value = []
        self.sandbox = MagicMock()
        self.sandbox.getRootPath.return_value = "/mock/installroot"
        self.data = SpecData.__new__(SpecData)
        dependencies = SimpleNamespace(
            buildRequires=[
                dependency("gcc", "=", "12"),
                dependency("make", ">=", "4"),
            ],
            extraBuildRequires=[
                dependency("binutils", "=", "2.4"),
                dependency("cmake", ">=", "3"),
            ],
            extraBuildRequiresSansSnapshot=[
                dependency("rust", "=", "1.8"),
                dependency("cargo", ">=", "1.8"),
            ],
        )
        self.data._getSpecObjField = lambda package, version, field: field(dependencies)
        self.data.getBuildRequiresForPackage = MagicMock(
            return_value=["gcc-12", "make-4"]
        )
        self.data.isNetworkRequired = MagicMock(return_value=False)
        for context in (
            patch("Logger.Logger.getLogger", return_value=MagicMock()),
            patch.object(SPECS, "getData", return_value=self.data),
            patch.multiple(
                constants,
                create=True,
                rpmCheck=False,
                listCoreToolChainPackages=[],
                listToolChainRPMsToInstall=["gcc", "make"],
                listOptionalToolChainRPMsToInstall=[],
                CopyToSandboxDict={},
                releaseVersionToConsume="5.0",
            ),
        ):
            context.start()
            self.addCleanup(context.stop)

    def commands(self):
        return [call.kwargs["args"] for call in self.tdnf.run.call_args_list]

    def builder(self):
        builder = PackageBuilder.__new__(PackageBuilder)
        builder.package, builder.version = "example", "1"
        builder.buildStage, builder.buildMode = (
            BuildStage.PACKAGES,
            BuildMode.STANDARD,
        )
        builder.logName, builder.logPath = "mock-build", "/mock/logs"
        builder.logger, builder.sandbox = MagicMock(), self.sandbox
        builder.srp = MagicMock()
        builder.srp.isEnabled.return_value = False
        return builder

    def test_shared_build_upgrades_once_and_enforces_final_constraints(self):
        stages = (
            BuildStage.CORE_TOOLCHAIN,
            BuildStage.TOOLCHAIN,
            BuildStage.PACKAGES,
        )
        for stage, mode, core, resolved in product(
            stages, BuildMode, (False, True), (False, True)
        ):
            with self.subTest(
                stage=stage, mode=mode, core_toolchain=core, resolved=resolved
            ):
                self.tdnf.reset_mock()
                self.data.getBuildRequiresForPackage.reset_mock()
                # Strict dependencies can exist even without a matching local spec.
                self.data.getBuildRequiresForPackage.return_value = (
                    ["gcc-12", "make-4"] if resolved else []
                )
                builder = self.builder()
                builder.buildStage, builder.buildMode = stage, mode

                def build_after_constraints(*args, **kwargs):
                    # Check at the build boundary: later installs must not undo pins.
                    commands = self.commands()
                    self.assertEqual(
                        commands[-1],
                        ["list", "--installed", "--disablerepo=*", "-j"],
                    )
                    installs = [
                        command for command in commands if command[0] == "install"
                    ]
                    for requirement in (
                        "gcc-12",
                        "make >= 4",
                        "binutils-2.4",
                        "cmake >= 3",
                    ):
                        self.assertIn(requirement, installs[-2])
                    for requirement in (
                        "rust-1.8",
                        "cargo >= 1.8",
                        "--enablerepo=packages",
                    ):
                        self.assertIn(requirement, installs[-1])
                    self.assertNotIn("--enablerepo=packages-snapshot", installs[-1])
                    self.tdnf.clean.assert_called_once_with()
                    return [], []

                with (
                    patch.object(
                        constants,
                        "listCoreToolChainPackages",
                        ["example"] if core else [],
                    ),
                    patch("PackageBuilder.TDNF", return_value=self.tdnf),
                    patch("ToolChainUtils.TDNF") as toolchain_factory,
                    patch("PackageUtils.TDNF") as dependencies_factory,
                    patch.object(PackageUtils, "adjustGCCSpecs"),
                    patch.object(
                        PackageUtils,
                        "buildRPMSForGivenPackage",
                        side_effect=build_after_constraints,
                    ) as build,
                    patch("RepoUtil.signAndMoveRPMsToRepo"),
                ):
                    builder._buildPackage([])
                build.assert_called_once()
                commands = self.commands()
                upgrades = [command for command in commands if command[0] == "upgrade"]
                self.assertEqual(len(upgrades), 1)
                self.assertEqual(commands[0], upgrades[0])
                self.assertIn("--exclude=photon-release", upgrades[0])
                installs = [command for command in commands if command[0] == "install"]
                self.assertEqual(installs[0][3:6], ["gcc", "make", "build-essential"])
                # Only the default toolchain and ordinary BR transactions lack nogpgcheck.  # noqa: E501
                ordinary = [
                    command for command in installs[1:] if "--nogpgcheck" not in command
                ]
                self.assertEqual(len(ordinary), int(resolved and not core))
                if ordinary:
                    suffixes = (
                        ("", "")
                        if stage is BuildStage.CORE_TOOLCHAIN
                        else ("-12", "-4")
                    )
                    self.assertIn("gcc" + suffixes[0], ordinary[0])
                    self.assertIn("make" + suffixes[1], ordinary[0])
                    self.assertLess(
                        commands.index(ordinary[0]),
                        commands.index(installs[-2]),
                    )
                toolchain_factory.assert_not_called()
                dependencies_factory.assert_not_called()
                self.tdnf.clean.assert_called_once_with()

    def test_regular_buildrequires_pins_reach_normal_and_core_builds(self):
        with (
            tempfile.TemporaryDirectory(prefix="builder-regular-br-") as temporary,
            patch.multiple(
                constants,
                userDefinedMacros={},
                buildOptions={},
                stagePath="",
                providedBy=defaultdict(list),
                providedByUserOverride={},
                listToolChainRPMsToInstall=["gcc", "binutils", "make", "sed"],
            ),
        ):
            directory = Path(temporary)

            def write_spec(name, version, release="1.ph5", requirements=""):
                (directory / f"{name}-{version}-{release}.spec").write_text(
                    f"Name: {name}\nVersion: {version}\nRelease: {release}\n"
                    "Summary: Regression fixture\nLicense: MIT\n"
                    + requirements
                    + "\n%description\nFixture package.\n%files\n/usr/share/fixture\n"
                )

            write_spec("gcc", "12.2.0", "6.ph5")
            write_spec("gcc", "13.2.0")
            for version in ("2.40", "2.42"):
                write_spec("binutils", version)
            for version in ("4.3", "4.4"):
                write_spec("make", version)
            write_spec("sed", "4.9")
            write_spec(
                "example",
                "1",
                requirements=(
                    "BuildRequires: gcc = 12.2.0-6.ph5\n"
                    "BuildRequires: binutils < 2.42\n"
                    "BuildRequires: make >= 4.3\n"
                    "BuildRequires: sed\n"
                ),
            )
            data = SpecData(constants.buildArch, temporary, [temporary])
            expected = ["gcc-12.2.0-6.ph5", "binutils < 2.42", "make >= 4.3"]
            self.assertCountEqual(
                data.getStrictBRsForPkg("example", "1-1.ph5"), expected
            )
            self.assertCountEqual(
                data.getBuildRequiresForPackage("example", "1-1.ph5"),
                [
                    "gcc-12.2.0-6.ph5",
                    "binutils-2.40-1.ph5",
                    "make-4.4-1.ph5",
                    "sed-4.9-1.ph5",
                ],
            )

            for core, unavailable in product((False, True), repeat=2):
                with self.subTest(core=core, constraint_unavailable=unavailable):
                    self.tdnf.reset_mock()
                    builder = self.builder()
                    builder.version = "1-1.ph5"
                    builder.buildStage = (
                        BuildStage.CORE_TOOLCHAIN if core else BuildStage.PACKAGES
                    )

                    def run(args, **kwargs):
                        if unavailable and "--setopt=reposdir=/etc/yum.repos.d" in args:
                            raise RuntimeError(
                                "regular BuildRequires constraint unavailable"
                            )
                        return args[1] if args[0] == "repoquery" else ""

                    def build_after_pins(*args, **kwargs):
                        installs = [
                            command
                            for command in self.commands()
                            if command[0] == "install"
                        ]
                        for requirement in expected:
                            self.assertIn(requirement, installs[-1])
                        self.assertNotIn("sed", installs[-1])
                        return [], []

                    self.tdnf.run.side_effect = run
                    with (
                        patch.object(SPECS, "getData", return_value=data),
                        patch.object(
                            constants,
                            "listCoreToolChainPackages",
                            ["example"] if core else [],
                        ),
                        patch("PackageBuilder.TDNF", return_value=self.tdnf),
                        patch.object(PackageUtils, "adjustGCCSpecs"),
                        patch.object(
                            PackageUtils,
                            "buildRPMSForGivenPackage",
                            side_effect=build_after_pins,
                        ) as build,
                        patch(
                            "PackageBuilder.CommandUtils.runCmd",
                            return_value=("", "", 0),
                        ),
                        patch("RepoUtil.signAndMoveRPMsToRepo") as publish,
                    ):
                        if unavailable:
                            with self.assertRaisesRegex(
                                RuntimeError, "constraint unavailable"
                            ):
                                builder._buildPackage([])
                            build.assert_not_called()
                            publish.assert_not_called()
                        else:
                            builder._buildPackage([])
                            build.assert_called_once()
                    self.tdnf.clean.assert_called_once_with()

    def test_dependency_helper_owned_and_borrowed_lifetimes(self):
        for owned in (False, True):
            for fails in (False, True):
                with self.subTest(owned=owned, install_fails=fails):
                    self.tdnf.reset_mock()

                    def run(args, **kwargs):
                        if fails and args[0] == "install":
                            raise RuntimeError("installation failed")
                        return ""

                    self.tdnf.run.side_effect = run
                    utility = PackageUtils(BuildStage.PACKAGES, BuildMode.STANDARD)
                    utility.prepRPMforInstall("gcc-12")
                    with patch("PackageUtils.TDNF", return_value=self.tdnf) as factory:
                        if fails:
                            with self.assertRaisesRegex(
                                RuntimeError, "installation failed"
                            ):
                                utility.installRPMSInOneShot(
                                    self.sandbox,
                                    constants.buildArch,
                                    tdnf=None if owned else self.tdnf,
                                )
                        else:
                            utility.installRPMSInOneShot(
                                self.sandbox,
                                constants.buildArch,
                                tdnf=None if owned else self.tdnf,
                            )
                    actions = [command[0] for command in self.commands()]
                    self.assertEqual(actions, ["install"])
                    self.assertIn("gcc-12", self.commands()[-1])
                    self.assertEqual(factory.call_count, int(owned))
                    self.assertEqual(self.tdnf.clean.call_count, int(owned))

    def test_toolchain_helper_owned_and_borrowed_cleanup_on_failure(self):
        for owned in (False, True):
            with self.subTest(owned=owned):
                self.tdnf.reset_mock()
                self.tdnf.run.side_effect = RuntimeError("install failed")
                utility = ToolChainUtils(BuildStage.PACKAGES, BuildMode.STANDARD)
                with patch("ToolChainUtils.TDNF", return_value=self.tdnf) as factory:
                    with self.assertRaisesRegex(Exception, "install failed"):
                        utility.installToolchainRPMS(
                            self.sandbox,
                            tdnf=None if owned else self.tdnf,
                        )
                self.assertEqual(factory.call_count, int(owned))
                self.assertEqual(self.tdnf.clean.call_count, int(owned))

    def test_repository_probe_preserves_ranges_and_treats_query_errors_as_missing(
        self,
    ):
        utility = ToolChainUtils(BuildStage.PACKAGES, BuildMode.STANDARD)

        def query(args, **kwargs):
            if args[1] == "missing >= 2":
                raise RuntimeError("repository unavailable")
            return "make-4.4-1.ph5.x86_64"

        self.tdnf.run.side_effect = query
        self.assertEqual(
            utility._findMissingFromRepo(
                self.tdnf,
                ["make >= 4", "missing >= 2"],
                ["--enablerepo=local"],
            ),
            ["missing >= 2"],
        )
        self.assertEqual(
            self.commands()[0],
            ["repoquery", "make >= 4", "--enablerepo=local"],
        )

    def test_missing_extra_dependency_falls_back_with_original_constraints(
        self,
    ):
        utility = ToolChainUtils(BuildStage.PACKAGES, BuildMode.STANDARD)

        def run(args, **kwargs):
            if args[0] == "repoquery":
                return "cmake-3.5-1.ph5" if args[1].startswith("cmake") else ""
            return ""

        self.tdnf.run.side_effect = run
        utility._installExtraToolchainRPMS(self.tdnf, "example", "1")
        installs = [command for command in self.commands() if command[0] == "install"]
        self.assertEqual(len(installs), 2)
        self.assertIn("cmake >= 3", installs[0])
        self.assertNotIn("binutils-2.4", installs[0])
        self.assertIn("--enablerepo=packages-snapshot", installs[0])
        self.assertIn("binutils-2.4", installs[1])
        self.assertIn("cmake >= 3", installs[1])
        self.assertIn("--enablerepo=packages", installs[1])

    def test_empty_sans_snapshot_dependencies_do_not_create_repository(self):
        utility = ToolChainUtils(BuildStage.PACKAGES, BuildMode.STANDARD)
        with patch.object(
            self.data,
            "getExtraBuildRequiresSansSnapshotForPackage",
            return_value=[],
        ):
            self.assertEqual(
                utility._installExtraToolchainRPMS(
                    self.tdnf,
                    "example",
                    "1",
                    sansSnapshot=True,
                ),
                [],
            )
        self.tdnf.run.assert_not_called()
        self.tdnf.createPackagesRepoFile.assert_not_called()

    def test_cleanup_failure_does_not_mask_original_installation_error(self):
        for error_type in (RuntimeError, KeyboardInterrupt):
            action = "install"
            with self.subTest(action=action, error_type=error_type.__name__):
                self.tdnf.reset_mock()
                utility = PackageUtils(BuildStage.PACKAGES, BuildMode.STANDARD)
                utility.prepRPMforInstall("gcc-12")
                original = error_type(f"{action} failed")

                def run(args, **kwargs):
                    if args[0] == action:
                        raise original
                    return ""

                self.tdnf.run.side_effect = run
                self.tdnf.clean.side_effect = RuntimeError("cleanup failed")
                with patch("PackageUtils.TDNF", return_value=self.tdnf):
                    with self.assertRaises(error_type) as raised:
                        utility.installRPMSInOneShot(self.sandbox, constants.buildArch)
                self.assertIs(raised.exception, original)
                self.tdnf.clean.assert_called_once_with()
                utility.logger.exception.assert_called()
                self.assertEqual(
                    [command[0] for command in self.commands()], ["install"]
                )

    def test_cleanup_failure_after_successful_installation_is_reported(self):
        utility = PackageUtils(BuildStage.PACKAGES, BuildMode.STANDARD)
        utility.prepRPMforInstall("gcc-12")
        cleanup_error = RuntimeError("cleanup failed")
        self.tdnf.clean.side_effect = cleanup_error
        with patch("PackageUtils.TDNF", return_value=self.tdnf):
            with self.assertRaises(RuntimeError) as raised:
                utility.installRPMSInOneShot(self.sandbox, constants.buildArch)
        self.assertIs(raised.exception, cleanup_error)
        self.assertEqual([command[0] for command in self.commands()], ["install"])
        self.tdnf.clean.assert_called_once_with()

    def test_borrowed_helper_is_never_cleaned_even_when_cleanup_would_fail(
        self,
    ):
        self.tdnf.clean.side_effect = RuntimeError("cleanup must belong to caller")
        utility = PackageUtils(BuildStage.PACKAGES, BuildMode.STANDARD)
        utility.prepRPMforInstall("gcc-12")
        with patch("PackageUtils.TDNF") as factory:
            utility.installRPMSInOneShot(
                self.sandbox, constants.buildArch, tdnf=self.tdnf
            )
            original = RuntimeError("install failed")
            self.tdnf.run.side_effect = original
            with self.assertRaises(RuntimeError) as raised:
                utility.installRPMSInOneShot(
                    self.sandbox, constants.buildArch, tdnf=self.tdnf
                )
        self.assertIs(raised.exception, original)
        self.tdnf.clean.assert_not_called()
        factory.assert_not_called()

    def test_strict_helpers_only_clean_instances_they_own(self):
        for owned in (False, True):
            with self.subTest(owned=owned):
                self.tdnf.reset_mock()
                builder = self.builder()
                with patch("PackageBuilder.TDNF", return_value=self.tdnf) as factory:
                    builder._enforceStrictDependencies(
                        constants.buildArch,
                        tdnf=None if owned else self.tdnf,
                    )
                # Owned strict and sans-snapshot paths each acquire their own helper.
                self.assertEqual(factory.call_count, 2 if owned else 0)
                self.assertEqual(self.tdnf.clean.call_count, 2 if owned else 0)
                installs = self.commands()
                self.assertIn("gcc-12", installs[0])
                self.assertIn("cargo >= 1.8", installs[-1])


if __name__ == "__main__":
    unittest.main()
