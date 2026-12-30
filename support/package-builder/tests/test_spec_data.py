"""Parse real miniature specs and verify dependency/provider resolution."""

from collections import defaultdict
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from constants import BuildStage, constants
from PackageBuildDataGenerator import PackageBuildDataGenerator
from Scheduler import Scheduler
from SpecData import SPECS, SpecData
from SpecParser import SpecParser


class SpecDataTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="builder-specs-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        for context in (
            patch("Logger.Logger.getLogger", return_value=Mock()),
            patch.multiple(
                constants,
                userDefinedMacros={
                    "dist": ".ph5",
                    "photon_subrelease": "92",
                    "with_check": "0",
                },
                providedBy=defaultdict(list),
                providedByUserOverride={},
                buildOptions={},
                stagePath="",
                subreleaseVersion="92",
            ),
        ):
            context.start()
            self.addCleanup(context.stop)

    def spec(
        self,
        name,
        headers="",
        version="1",
        release="1.ph5",
        suffix="",
        body="",
    ):
        path = self.root / f"{name}{suffix}.spec"
        path.write_text(
            f"Name: {name}\nVersion: {version}\nRelease: {release}\n"
            "Summary: Fixture\nLicense: MIT\nURL: https://example.invalid\n"
            + headers
            + "\n%description\nFixture package.\n%files\n/usr/share/fixture\n"
            + body
        )
        return path

    def data(self, arch="x86_64"):
        return SpecData(arch, str(self.root), [str(self.root)])

    def test_architecture_branches_and_included_headers(self):
        (self.root / "deps.inc").write_text("BuildRequires: shared >= 2\n")
        path = self.spec(
            "demo",
            "%include deps.inc\n%ifarch x86_64\nBuildRequires: x86\n%else\nBuildRequires: arm\n%endif",  # noqa: E501
        )
        for arch, expected in (("x86_64", "x86"), ("aarch64", "arm")):
            with self.subTest(arch=arch):
                obj = SpecParser(str(path), arch).createSpecObject()
                self.assertEqual(
                    {dep.package for dep in obj.buildRequires},
                    {"shared", expected},
                )

    def test_build_if_selects_subrelease_and_skips_ineligible_specs(self):
        self.spec("current", "%global build_if %{photon_subrelease} >= 92")
        self.spec("legacy", "%global build_if %{photon_subrelease} < 92")
        data = self.data()
        self.assertEqual(data.getListPackages(), ["current"])
        self.assertEqual(data.skippedSpecs, {"legacy.spec"})

    def test_noarch_is_available_but_foreign_buildarch_is_skipped(self):
        self.spec("portable", "BuildArch: noarch")
        self.spec("foreign", "BuildArch: aarch64")
        self.assertEqual(self.data().getListPackages(), ["portable"])

    def test_source_macros_and_optional_user_macros_expand(self):
        path = self.spec(
            "demo",
            "%define archive %{name}-%{version}.tar.gz\n"
            "Source0: https://example.invalid/%{archive}\n"
            "Patch0: fix-%{_arch}.patch",
            release="2%{?dist}",
        )
        obj = SpecParser(str(path), "x86_64").createSpecObject()
        self.assertEqual(obj.version, "1-2.ph5")
        self.assertEqual(obj.listSources, ["demo-1.tar.gz"])
        self.assertEqual(obj.listPatches, ["fix-x86_64.patch"])

    def test_extra_constraints_are_not_required_as_local_specs(self):
        path = self.spec(
            "demo",
            "%define ExtraBuildRequires external >= 3\n"
            "%define ExtraBuildRequiresSansSnapshot live = 7\n"
            "BuildRequires: external >= 3, live = 7",
        )
        obj = SpecParser(str(path), "x86_64").createSpecObject()
        self.assertEqual(obj.buildRequires, [])
        self.assertEqual(
            [(dep.package, dep.compare, dep.version) for dep in obj.extraBuildRequires],
            [("external", ">=", "3")],
        )
        self.assertEqual(
            [
                (dep.package, dep.compare, dep.version)
                for dep in obj.extraBuildRequiresSansSnapshot
            ],
            [("live", "=", "7")],
        )

    def test_subpackage_metadata_and_base_resolution(self):
        self.spec(
            "libdemo",
            body="\n%package devel\nSummary: Headers\nRequires: libdemo = %{version}-%{release}\n"  # noqa: E501
            "%description devel\nHeader package.\n%files devel\n/usr/include/demo.h\n",
        )
        data = self.data()
        self.assertEqual(
            set(data.getRPMPackages("libdemo", "1-1.ph5")),
            {"libdemo", "libdemo-devel"},
        )
        self.assertEqual(data.getBasePkg("libdemo-devel-1-1.ph5"), "libdemo-1-1.ph5")
        self.assertEqual(
            data.getRequiresForPkg("libdemo-devel-1-1.ph5"),
            ["libdemo-1-1.ph5"],
        )

    def test_version_ranges_select_highest_satisfying_spec(self):
        for version in ("1", "2", "10"):
            self.spec("tool", version=version, suffix=version)
        self.spec("app", "BuildRequires: tool < 10")
        data = self.data()
        self.assertEqual(data.getVersions("tool"), ["10-1.ph5", "2-1.ph5", "1-1.ph5"])
        self.assertEqual(data.getBuildRequiresForPkg("app-1-1.ph5"), ["tool-2-1.ph5"])

    def test_unavailable_build_requirement_is_preserved_for_external_fallback(
        self,
    ):
        self.spec("tool")
        self.spec("app", "BuildRequires: tool >= 9")
        data = self.data()
        self.assertEqual(data.getBuildRequiresForPkg("app-1-1.ph5"), [])
        self.assertEqual(data.getStrictBRsForPkg("app", "1-1.ph5"), ["tool >= 9"])

    def test_unsatisfied_runtime_requirement_is_reported(self):
        self.spec("tool")
        self.spec("app", "Requires: tool >= 9")
        with self.assertRaisesRegex(Exception, "proper version"):
            self.data().getRequiresForPkg("app-1-1.ph5")

    def test_filename_capability_resolves_to_provider(self):
        self.spec("shell", "Provides: /bin/sh")
        self.spec("app", "BuildRequires: /bin/sh")
        self.assertEqual(
            self.data().getBuildRequiresForPkg("app-1-1.ph5"),
            ["shell-1-1.ph5"],
        )

    def test_missing_filename_provider_is_reported(self):
        self.spec("app", "BuildRequires: /bin/missing")
        with self.assertRaisesRegex(Exception, "What package provides /bin/missing"):
            self.data()

    def test_real_package_takes_precedence_over_virtual_provider(self):
        self.spec("tool")
        self.spec("replacement", "Provides: tool")
        self.spec("app", "BuildRequires: tool")
        self.assertEqual(
            self.data().getBuildRequiresForPkg("app-1-1.ph5"), ["tool-1-1.ph5"]
        )

    def test_build_input_runtime_closure_handles_cycles_and_excludes_own_runtime(
        self,
    ):
        self.spec("a", "Requires: b")
        self.spec("b", "Requires: a")
        self.spec("own-runtime")
        self.spec("app", "BuildRequires: a\nRequires: own-runtime")
        data = self.data()
        with patch.object(SPECS, "getData", return_value=data):
            self.assertEqual(
                data.getBuildRequiresTreeOfBasePkgsForPkg("app-1-1.ph5"),
                ["a-1-1.ph5", "b-1-1.ph5"],
            )
            self.assertEqual(data.getBuildRequiresTreeOfBasePkgsForPkg("a-1-1.ph5"), [])

    def test_parsed_specs_flow_through_dependency_generator_and_scheduler(
        self,
    ):
        self.spec("a", "Requires: b")
        self.spec("b", "Requires: a")
        self.spec("app", "BuildRequires: a")
        data = self.data()
        with (
            patch.object(SPECS, "getData", return_value=data),
            patch.object(constants, "rpmCheck", False),
            patch.object(Scheduler, "_parseWeights"),
            patch.multiple(
                Scheduler,
                logger=Mock(),
                pkgWeights={},
                event=None,
                buildStage=BuildStage.PACKAGES,
            ),
        ):
            try:
                (
                    cycles,
                    membership,
                    order,
                ) = PackageBuildDataGenerator().getPackageBuildData(["app-1-1.ph5"])
                self.assertEqual(set(membership), {"a-1-1.ph5", "b-1-1.ph5"})
                self.assertEqual(len(cycles), 1)
                Scheduler.setParams(order, [])
                built = []
                for _ in range(3):
                    package = Scheduler.getNextPackageToBuild()[0]
                    self.assertIsNotNone(package)
                    built.append(package)
                    Scheduler.notifyPackageBuildCompleted(package)
                self.assertEqual(set(built), {"a-1-1.ph5", "b-1-1.ph5", "app-1-1.ph5"})
                self.assertEqual(built[-1], "app-1-1.ph5")
                self.assertTrue(Scheduler.isAllPackagesBuilt())
            finally:
                with patch.object(constants, "rpmCheck", True):
                    Scheduler.setParams([], [])

    def test_exact_release_requirement_does_not_select_another_release(self):
        self.spec("tool", release="1.ph5", suffix="old")
        self.spec("tool", release="2.ph5", suffix="new")
        self.spec("app", "BuildRequires: tool = 1-1.ph5")
        self.assertEqual(
            self.data().getBuildRequiresForPkg("app-1-1.ph5"), ["tool-1-1.ph5"]
        )

    def test_undefined_negative_optional_macro_expands_default(self):
        path = self.spec("demo")
        parser = SpecParser(str(path), "x86_64")
        self.assertEqual(parser._replaceMacros("%{!?missing:default}"), "default")

    def test_check_only_dependencies_are_separate_from_build_dependencies(
        self,
    ):
        path = self.spec("demo", "%if %{with_check}\nBuildRequires: checker\n%endif")
        with patch.dict(constants.userDefinedMacros, {"with_check": "1"}):
            obj = SpecParser(str(path), "x86_64").createSpecObject()
        self.assertEqual([dep.package for dep in obj.checkBuildRequires], ["checker"])
        self.assertEqual(obj.buildRequires, [])

    def test_version_only_exact_requirement_selects_latest_release(self):
        self.spec("tool", release="1.ph5", suffix="old")
        self.spec("tool", release="2.ph5", suffix="new")
        self.spec("app", "BuildRequires: tool = 1")
        self.assertEqual(
            self.data().getBuildRequiresForPkg("app-1-1.ph5"), ["tool-1-2.ph5"]
        )

    def test_missing_exact_release_is_not_satisfied_by_version_only_match(
        self,
    ):
        self.spec("tool", release="2.ph5")
        self.spec("app", "BuildRequires: tool = 1-1.ph5")
        data = self.data()
        self.assertEqual(data.getBuildRequiresForPkg("app-1-1.ph5"), [])
        self.assertEqual(data.getStrictBRsForPkg("app", "1-1.ph5"), ["tool-1-1.ph5"])

    def test_exact_version_fallback_preserves_epoch(self):
        self.spec("tool", "Epoch: 2", release="1.ph5", suffix="old")
        self.spec("tool", "Epoch: 2", release="2.ph5", suffix="new")
        self.spec("latest", "BuildRequires: tool = 2:1")
        self.spec("older", "BuildRequires: tool = 2:1-1.ph5")
        self.spec("wrong-epoch", "BuildRequires: tool = 1:1")
        data = self.data()
        self.assertEqual(
            data.getBuildRequiresForPkg("latest-1-1.ph5"), ["tool-1-2.ph5"]
        )
        self.assertEqual(data.getBuildRequiresForPkg("older-1-1.ph5"), ["tool-1-1.ph5"])
        self.assertEqual(data.getBuildRequiresForPkg("wrong-epoch-1-1.ph5"), [])

    def test_optional_macros_preserve_fallback_text_and_expand_nested_content(
        self,
    ):
        parser = SpecParser(str(self.spec("demo")), "x86_64")
        parser.defs.update({"defined": "yes", "zero": "0", "empty": ""})
        cases = {
            "%{!?missing:default}": "default",
            "%{!?defined:default}": "",
            "%{!?zero:default}": "",
            "%{!?empty:default}": "",
            "%{?defined:custom value}": "custom value",
            "%{?missing:custom value}": "",
            "%{?defined}": "yes",
            "%{?missing}": "",
            "%{!?missing:https://example.invalid:8443/path}": "https://example.invalid:8443/path",  # noqa: E501
            "%{!?missing:%{name}-%{version} fallback}": "demo-1 fallback",
            "%{?defined:%{!?missing:%{name}}}": "demo",
            "%{!?defined:%{unknown}}": "",
            "%{unknown}": "%{unknown}",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(parser._replaceMacros(value), expected)

    def test_macro_cycles_terminate_and_bare_macro_names_do_not_match_prefixes(
        self,
    ):
        parser = SpecParser(str(self.spec("demo")), "x86_64")
        parser.defs.update(
            {"loop": "%{loop}", "first": "%{second}", "second": "%{first}"}
        )
        self.assertEqual(parser._replaceMacros("%{loop}"), "%{loop}")
        self.assertEqual(parser._replaceMacros("%{first}"), "%{first}")
        self.assertEqual(
            parser._replaceMacros("%name %name_suffix"), "demo %name_suffix"
        )

    def test_optional_default_macro_is_used_in_spec_headers(self):
        path = self.spec(
            "demo",
            "Source0: %{!?missing:https://example.invalid/%{name}.tar.gz}",
        )
        self.assertEqual(
            SpecParser(str(path), "x86_64").createSpecObject().listSources,
            ["demo.tar.gz"],
        )

    def test_check_dependency_scope_handles_nested_architecture_and_includes(
        self,
    ):
        (self.root / "check.inc").write_text(
            "BuildRequires: included\n%ifarch x86_64\nBuildRequires: included-x86\n%endif\n"  # noqa: E501
        )
        path = self.spec(
            "demo",
            (
                "BuildRequires: ordinary-before\n"
                "%if 0%{?with_check}\n"
                "%ifarch x86_64\nBuildRequires: checker-x86\n"
                "%else\nBuildRequires: checker-arm\n%endif\n"
                "%include check.inc\nBuildRequires: checker-after-nested\n"
                "%else\nBuildRequires: ordinary-disabled\n%endif\n"
                "BuildRequires: ordinary-after\n"
            ),
        )
        for check, arch in (
            ("0", "x86_64"),
            ("1", "x86_64"),
            ("1", "aarch64"),
        ):
            with self.subTest(check=check, arch=arch), patch.dict(
                constants.userDefinedMacros,
                {"with_check": check},
            ):
                obj = SpecParser(str(path), arch).createSpecObject()
                ordinary = {"ordinary-before", "ordinary-after"}
                expected_check = set()
                if check == "0":
                    ordinary.add("ordinary-disabled")
                else:
                    expected_check = {
                        "included",
                        "checker-after-nested",
                        "checker-x86" if arch == "x86_64" else "checker-arm",
                    }
                    if arch == "x86_64":
                        expected_check.add("included-x86")
                self.assertEqual({dep.package for dep in obj.buildRequires}, ordinary)
                self.assertEqual(
                    {dep.package for dep in obj.checkBuildRequires},
                    expected_check,
                )

    def test_check_comparisons_else_and_elif_route_only_check_specific_dependencies(
        self,
    ):
        path = self.spec(
            "demo",
            (
                "%if 0%{?with_check} == 0\nBuildRequires: disabled\n"
                "%elif 0%{?with_check} == 1\nBuildRequires: enabled\n"
                "%else\nBuildRequires: other\n%endif\n"
                "%if 0\nBuildRequires: never\n"
                "%elif 0%{?with_check}\nBuildRequires: elif-check\n"
                "%else\nBuildRequires: elif-disabled\n%endif\n"
                "%if 0%{?with_check} == 0\nBuildRequires: default\n"
                "%else\nBuildRequires: check-in-else\n%endif\n"
                "%if 0%{?with_check} || 1\nBuildRequires: unconditional\n%endif\n"
                "BuildRequires: after\n"
            ),
        )
        for check in ("0", "1"):
            with self.subTest(check=check), patch.dict(
                constants.userDefinedMacros, {"with_check": check}
            ):
                obj = SpecParser(str(path), "x86_64").createSpecObject()
                self.assertEqual(
                    {dep.package for dep in obj.buildRequires},
                    (
                        {"unconditional", "after"}
                        if check == "1"
                        else {
                            "disabled",
                            "elif-disabled",
                            "default",
                            "unconditional",
                            "after",
                        }
                    ),
                )
                self.assertEqual(
                    {dep.package for dep in obj.checkBuildRequires},
                    (
                        {"enabled", "elif-check", "check-in-else"}
                        if check == "1"
                        else set()
                    ),
                )

    def test_inactive_nested_conditions_do_not_evaluate_undefined_macros(self):
        path = self.spec(
            "demo",
            (
                "%if 0\n%if %{undefined}\nBuildRequires: never\n%endif\n"
                "%elif 1\nBuildRequires: selected\n%else\nBuildRequires: never-else\n%endif"  # noqa: E501
            ),
        )
        obj = SpecParser(str(path), "x86_64").createSpecObject()
        self.assertEqual([dep.package for dep in obj.buildRequires], ["selected"])

    def test_conditional_sections_preserve_check_availability_and_scope(self):
        path = self.spec(
            "demo",
            body=(
                "\n%if 0%{?with_check}\n%check\nrun-tests\n"
                "%else\n%prep\nprepare-build\n%endif\n"
            ),
        )
        for check in ("0", "1"):
            with self.subTest(check=check), patch.dict(
                constants.userDefinedMacros, {"with_check": check}
            ):
                parser = SpecParser(str(path), "x86_64")
                self.assertEqual(
                    parser.createSpecObject().isCheckAvailable, check == "1"
                )
                self.assertFalse(parser.conditionalCheckMacroEnabled)

    def test_description_terminator_restores_dependency_scope(self):
        path = self.spec(
            "demo",
            body=(
                "\n%if 0%{?with_check}\n%package checked\nSummary: Checked\n"
                "BuildRequires: checker\n%description checked\nChecked package.\n%endif\n"  # noqa: E501
                "%package ordinary\nSummary: Ordinary\nBuildRequires: builder\n"
                "%description ordinary\nOrdinary package.\n"
            ),
        )
        with patch.dict(constants.userDefinedMacros, {"with_check": "1"}):
            obj = SpecParser(str(path), "x86_64").createSpecObject()
        self.assertEqual(obj.descriptions["demo-checked"], "Checked package.")
        self.assertEqual([dep.package for dep in obj.buildRequires], ["builder"])
        self.assertEqual([dep.package for dep in obj.checkBuildRequires], ["checker"])


if __name__ == "__main__":
    unittest.main()
