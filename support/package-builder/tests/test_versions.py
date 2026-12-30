"""Version ordering and RPM name parsing used for dependency selection."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rpmversion import LooseVersion, rpmvercmp_part, split_evr
from StringUtils import StringUtils


class VersionTests(unittest.TestCase):
    def test_equal_numeric_segments_continue_comparison(self):
        for left, right in (
            ("1.01.2", "1.1.99"),
            ("001.2", "1.10"),
            ("1-01.ph5", "1-1.ph6"),
        ):
            with self.subTest(left=left, right=right):
                self.assertLess(LooseVersion(left), LooseVersion(right))
                self.assertNotEqual(LooseVersion(left), LooseVersion(right))
                self.assertGreater(LooseVersion(right), LooseVersion(left))

    def test_numeric_segments_compare_numerically_and_ignore_leading_zeroes(
        self,
    ):
        self.assertLess(LooseVersion("1.9"), LooseVersion("1.10"))
        self.assertEqual(LooseVersion("001.02-003.ph5"), LooseVersion("1.2-3.ph5"))

    def test_epoch_takes_precedence_over_version_and_release(self):
        self.assertLess(LooseVersion("999-99.ph5"), LooseVersion("1:1-1.ph5"))
        self.assertEqual(LooseVersion("0:1-1.ph5"), LooseVersion("1-1.ph5"))

    def test_release_breaks_equal_version_ties(self):
        self.assertLess(LooseVersion("1.2-9.ph5"), LooseVersion("1.2-10.ph5"))
        self.assertLess(LooseVersion("1.2-10.ph5"), LooseVersion("1.3-1.ph5"))

    def test_order_is_transitive_and_sortable(self):
        values = ["1:1.0-1", "1.10-1", "1.2-10", "1.2-2", "1.01-1"]
        ordered = [
            version.vstring
            for version in sorted(LooseVersion(value) for value in values)
        ]
        self.assertEqual(ordered, list(reversed(values)))

    def test_evr_split_preserves_version_and_release_components(self):
        for value, expected in (
            ("2:1.2-3.ph5", ("2", "1.2", "3.ph5")),
            ("1.2-3.ph5", ("0", "1.2", "3.ph5")),
            ("1.2", ("0", "1.2", "")),
        ):
            with self.subTest(value=value):
                self.assertEqual(split_evr(value), expected)

    def test_identical_and_empty_parts_compare_equal(self):
        for value in ("", "1.2", "ph5", "0001"):
            self.assertEqual(rpmvercmp_part(value, value), 0)

    def test_tilde_prerelease_sorts_before_final_release(self):
        self.assertLess(LooseVersion("1.0~rc1"), LooseVersion("1.0"))

    def test_caret_snapshot_sorts_between_base_and_next_release(self):
        self.assertLess(LooseVersion("1.0"), LooseVersion("1.0^git1"))
        self.assertLess(LooseVersion("1.0^git1"), LooseVersion("1.0.1"))

    def test_rpm_ignores_non_special_separators(self):
        self.assertEqual(LooseVersion("1.0"), LooseVersion("1+0"))

    def assert_part_order(self, left, right, expected):
        self.assertEqual(rpmvercmp_part(left, right), expected)
        self.assertEqual(rpmvercmp_part(right, left), -expected)

    def test_tilde_and_caret_boundaries_follow_rpm_order(self):
        for left, right in (
            ("~", ""),
            ("1~~", "1~"),
            ("1~rc1", "1~rc2"),
            ("1~rc1", "1^git1"),
            ("1", "1^"),
            ("1^", "1^^"),
            ("1^", "1a"),
            ("1^git9", "1^git10"),
            ("1^git10", "1.1"),
            ("1^git1~rc1", "1^git1"),
            ("1^git1", "1^git1^next"),
            ("1^git1^next", "1^git1.1"),
        ):
            with self.subTest(left=left, right=right):
                self.assert_part_order(left, right, -1)

    def test_separators_are_ignored_but_preserve_segment_boundaries(self):
        for left, right, expected in (
            ("", ".+_", 0),
            (".1.0+", "1_0", 0),
            ("1...0", "1+0", 0),
            ("1.0", "10", -1),
            ("1a", "1.a", 0),
            ("1ab", "1a.b", 1),
            ("1.+~rc1", "1~rc1", 0),
            ("1+^git1", "1^git1", 0),
            ("1é0", "1.0", 0),
            ("1²0", "1.0", 0),
            ("é", "", 0),
            ("١", "", 0),
        ):
            with self.subTest(left=left, right=right):
                self.assert_part_order(left, right, expected)

    def test_numeric_and_ascii_alpha_segment_boundaries(self):
        for left, right, expected in (
            ("1a", "1.1", -1),
            ("1a", "1A", 1),
            ("1a", "1", 1),
            ("1.0", "1", 1),
            ("1.000", "1.0", 0),
            ("1.000.2", "1.0.3", -1),
            ("1.000a", "1.0b", -1),
        ):
            with self.subTest(left=left, right=right):
                self.assert_part_order(left, right, expected)

    def test_numeric_parts_have_no_python_integer_digit_limit(self):
        self.assert_part_order("9" * 5000, "1" + "0" * 5000, -1)
        self.assert_part_order("0" * 5000 + "1.2", "1.2", 0)
        self.assert_part_order("0" * 5000 + ".2", "0.3", -1)

    def test_special_markers_work_in_release_and_preserve_epoch_precedence(
        self,
    ):
        for left, right in (
            ("1:2-3~rc1", "1:2-3"),
            ("1:2-3", "1:2-3^git1"),
            ("1:2-3^git1", "1:2-3.1"),
            ("0:999-99^git1", "1:1~rc1-1"),
        ):
            with self.subTest(left=left, right=right):
                self.assertLess(LooseVersion(left), LooseVersion(right))
                self.assertGreater(LooseVersion(right), LooseVersion(left))


class PackageNameTests(unittest.TestCase):
    def test_hyphenated_package_names_keep_full_version_release(self):
        for package, expected in (
            ("openssl-libs-3.0.8-2.ph5", ("openssl-libs", "3.0.8-2.ph5")),
            (
                "linux-fips-canister-6.12.60-18.2.ph5",
                ("linux-fips-canister", "6.12.60-18.2.ph5"),
            ),
        ):
            with self.subTest(package=package):
                self.assertEqual(
                    StringUtils.splitPackageNameAndVersion(package), expected
                )

    def test_rpm_filename_extracts_architecture_and_distribution(self):
        for arch in ("x86_64", "aarch64", "noarch", "src"):
            with self.subTest(arch=arch):
                self.assertEqual(
                    StringUtils.splitRPMFilename(
                        f"linux-tools-6.12-6.acvp.ph5.{arch}.rpm"
                    ),
                    {
                        "name": "linux-tools",
                        "version": "6.12",
                        "release": "6.acvp",
                        "tag": "ph5",
                        "arch": arch,
                    },
                )

    def test_package_name_without_rpm_suffix_has_no_architecture(self):
        self.assertEqual(
            StringUtils.splitRPMFilename("openssl-libs-3.0.8-2.ph5"),
            {
                "name": "openssl-libs",
                "version": "3.0.8",
                "release": "2",
                "tag": "ph5",
                "arch": "",
            },
        )


if __name__ == "__main__":
    unittest.main()
