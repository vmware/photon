"""Source configuration and generated package metadata using real small files."""

import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from constants import constants
from PackageInfo import PackageInfo
from SourceConfigData import SOURCES


class SourceConfigurationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="builder-metadata-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "SPECS"
        self.root.mkdir()

    def write(self, name, text):
        path = self.root / name / "config.yaml"
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        return path

    def test_missing_config_has_no_checksums(self):
        data = SOURCES(str(self.root)).getData()
        self.assertIsNone(data.getChecksum("source.tar.gz"))

    def test_local_checksum_overrides_shared_source_metadata(self):
        self.write(
            "shared",
            "sources:\n- archive: demo.tar.gz\n  archive_sha512sum: old\n",
        )
        local = self.write(
            "local",
            "shared_sources: [shared/config.yaml]\nsources:\n"
            "- archive: demo.tar.gz\n  archive_sha512sum: new\n  version: '2'\n",
        )
        data = SOURCES(str(local.parent)).getData()
        self.assertEqual(data.getChecksum("demo.tar.gz"), "new")
        self.assertEqual(data.mapSourceObjects["demo.tar.gz"].name, "demo.tar.gz")
        self.assertEqual(data.mapSourceObjects["demo.tar.gz"].version, "2")

    def test_shared_only_config_loads_checksums(self):
        self.write(
            "shared",
            "sources:\n- archive: shared.tar.gz\n  archive_sha512sum: digest\n",
        )
        local = self.write("local", "shared_sources: [shared/config.yaml]\n")
        self.assertEqual(
            SOURCES(str(local.parent)).getData().getChecksum("shared.tar.gz"),
            "digest",
        )

    def test_duplicate_normalized_shared_path_is_rejected(self):
        self.write("shared", "sources: [{archive: source.tar.gz}]\n")
        local = self.write(
            "local",
            "shared_sources: [shared/config.yaml, shared/../shared/config.yaml]\n",
        )
        with self.assertRaisesRegex(Exception, "Duplicate entry"):
            SOURCES(str(local.parent))

    def test_missing_shared_file_and_missing_sources_are_reported(self):
        for text, message in (
            ("shared_sources: [absent/config.yaml]\n", "file not found"),
            ("sources: []\n", "Missing sources"),
        ):
            with self.subTest(text=text):
                local = self.write("local", text)
                with self.assertRaisesRegex(Exception, message):
                    SOURCES(str(local.parent))

    def test_entry_without_archive_is_ignored_and_missing_checksum_is_none(
        self,
    ):
        local = self.write(
            "local", "sources:\n- name: ignored\n- archive: source.tar.gz\n"
        )
        data = SOURCES(str(local.parent)).getData()
        self.assertEqual(list(data.mapSourceObjects), ["source.tar.gz"])
        self.assertIsNone(data.getChecksum("source.tar.gz"))


class PackageMetadataTests(unittest.TestCase):
    def test_snapshot_preserves_versions_epoch_and_missing_binary_entries(
        self,
    ):
        data = Mock()
        data.getListPackages.return_value = ["zeta", "alpha"]
        data.mapSpecObjects = {
            "alpha": [
                SimpleNamespace(
                    version="1-1.ph5",
                    epoch=2,
                    listRPMPackages=["alpha", "alpha-devel"],
                )
            ],
            "zeta": [
                SimpleNamespace(version="2-1.ph5", epoch=0, listRPMPackages=["zeta"])
            ],
        }
        utility = Mock()
        utility.findRPMFile.side_effect = lambda package, version: (
            None if package == "alpha-devel" else package + ".rpm"
        )
        utility.findSourceRPMFile.return_value = "source.src.rpm"
        utility.findDebugRPMFile.return_value = "debug.rpm"
        with patch("PackageInfo.Logger.getLogger", return_value=Mock()), patch(
            "PackageInfo.SPECS.getData", return_value=data
        ), patch("PackageInfo.PackageUtils", return_value=utility):
            info = PackageInfo()
            info.loadPackagesData()
        self.assertEqual(
            info.pkgList,
            ["alpha=2:1-1.ph5", "alpha-devel=2:1-1.ph5", "zeta=2-1.ph5"],
        )
        self.assertEqual(set(info.pkgInfo), {"alpha-1-1.ph5", "zeta-2-1.ph5"})
        self.assertEqual(
            info.pkgInfo["alpha-1-1.ph5"],
            {
                "rpm": "alpha.rpm",
                "sourcerpm": "source.src.rpm",
                "debugrpm": "debug.rpm",
            },
        )
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "output"
            info.writePkgInfoToFile(str(target / "packages.json"))
            info.writePkgListToFile(str(target / "snapshot.txt"))
            self.assertEqual(
                json.loads((target / "packages.json").read_text()),
                info.pkgInfo,
            )
            self.assertEqual(
                (target / "snapshot.txt").read_text().splitlines(),
                info.pkgList,
            )

    def test_package_specific_sources_and_macro_values_do_not_leak(self):
        with patch.multiple(
            constants,
            pullsourcesURL="https://base.invalid",
            extrasourcesURLs={},
            buildOptions={"demo": {"macros": ["flag 1", "path value with spaces"]}},
        ):
            constants.setExtraSourcesURLs("demo", ["https://mirror.invalid"])
            self.assertEqual(
                constants.getPullSourcesURLs("demo"),
                ["https://base.invalid", "https://mirror.invalid"],
            )
            self.assertEqual(
                constants.getPullSourcesURLs("other"), ["https://base.invalid"]
            )
            self.assertEqual(
                constants.getAdditionalMacros("demo"),
                {"flag": "1", "path": "value with spaces"},
            )
            self.assertEqual(constants.getAdditionalMacros("other"), {})


if __name__ == "__main__":
    unittest.main()
