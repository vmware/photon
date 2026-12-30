"""Provenance contents and lifecycle with the srpcli boundary mocked."""

import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from constants import constants
from SRP import SRP


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="builder-provenance-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.data = Mock()
        self.data.getLicense.return_value = "MIT"
        self.data.getURL.return_value = "https://example.invalid"
        self.data.getSummary.return_value = "Summary"
        self.data.getDescription.return_value = "Binary package"
        self.data.isNetworkRequired.return_value = False
        for context in (
            patch("SRP.SPECS.getData", return_value=self.data),
            patch.multiple(
                constants,
                create=True,
                srpcli="/mock/srpcli",
                stagePath=str(self.root),
                gitSourcePaths={
                    "common": "/mock/common",
                    "release": "/mock/release",
                },
                extraPackagesList=[],
                buildArch="x86_64",
                observationIgnHostPatterns=[],
            ),
            patch.object(SRP, "msg_printed", False),
        ):
            context.start()
            self.addCleanup(context.stop)
        self.srp = SRP("demo-1-1.ph5", Mock())
        self.srp.srpcli_run = Mock()
        Path(self.srp.srp_workdir).mkdir(parents=True)

    def test_disabled_provenance_is_noop_and_closes_observation(self):
        with patch.object(constants, "srpcli", None):
            disabled = SRP("demo-1-1.ph5", Mock())
        stream = io.StringIO("unused")
        self.assertFalse(disabled.isEnabled())
        disabled.initialize()
        disabled.addInputSource("source.tar.gz", "digest")
        disabled.addInputRPMS(["demo-1-1.ph5.x86_64.rpm"])
        disabled.addOutputRPMS([])
        disabled.addCommand(["true"], {})
        disabled.addObservation(stream)
        disabled.finalize()
        self.assertTrue(stream.closed)

    def test_source_and_rpm_inputs_are_deduplicated_by_identity(self):
        self.srp.addInputSource("/first/source.tar.gz", "digest")
        self.srp.addInputSource("/second/source.tar.gz", "digest")
        self.srp.addInputRPMS(["tool-1-1.ph5.x86_64.rpm"] * 2)
        templates = self.srp.schematic["input_templates"]
        self.assertEqual(len(templates["source-comps"]), 1)
        self.assertEqual(len(templates["rpm-comps"]), 1)
        source = next(iter(templates["source-comps"].values()))
        self.assertTrue(source["is_components_source"])
        self.assertIn("building", source["usages"])

    def test_output_descriptions_do_not_mutate_shared_spdx_template(self):
        self.srp.addOutputRPMS(
            [
                "demo-1-1.ph5.x86_64.rpm",
                "demo-debuginfo-1-1.ph5.x86_64.rpm",
                "demo-1-1.ph5.src.rpm",
            ]
        )
        descriptions = {
            output["spdx_info"]["package"]["detailed_description"]
            for output in self.srp.schematic["outputs"].values()
        }
        self.assertEqual(
            descriptions,
            {"Binary package", "Debuginfo for demo", "Source RPM for demo"},
        )
        self.assertNotIn(
            "detailed_description", self.srp.spdx_package_common["package"]
        )
        self.assertTrue(
            all(
                "source-comps" in output["merge_input_templates"]
                for output in self.srp.schematic["outputs"].values()
            )
        )

    def test_repository_uids_distinguish_binary_debug_source_and_extras(self):
        for filename, repository in (
            ("demo-1-1.ph5.x86_64.rpm", "photon_5.0_x86_64"),
            (
                "demo-debuginfo-1-1.ph5.x86_64.rpm",
                "photon_debuginfo_5.0_x86_64",
            ),
            ("demo-1-1.ph5.src.rpm", "photon_srpms_5.0_x86_64"),
        ):
            with self.subTest(filename=filename):
                self.assertIn(repository, self.srp.rpmFileNameToUid(filename))
        with patch.object(constants, "extraPackagesList", ["extra"]):
            self.assertIn(
                "photon_extras_5.0_x86_64",
                self.srp.rpmFileNameToUid("extra-1-1.ph5.noarch.rpm"),
            )
        with self.assertRaisesRegex(Exception, "dist tag"):
            self.srp.rpmFileNameToUid("demo-1-1.other.x86_64.rpm")

    def test_required_observation_cannot_be_omitted(self):
        self.data.isNetworkRequired.return_value = True
        with self.assertRaisesRegex(Exception, "Observation file is required"):
            self.srp.addObservation(None)
        self.srp.srpcli_run.assert_not_called()

    def test_observation_import_closes_stream_and_removes_temporary_file(self):
        stream = io.StringIO(json.dumps({"items": []}))
        copied = []

        def run(command):
            path = Path(command[-1])
            copied.append((path, json.loads(path.read_text())))

        self.srp.srpcli_run.side_effect = run
        self.srp.addObservation(stream)
        self.assertTrue(stream.closed)
        self.assertEqual(copied[0][1], {"items": []})
        self.assertFalse(copied[0][0].exists())

    def test_finalize_writes_schematic_then_stops_action_and_compiles(self):
        commands, schematics = [], []

        def run(command):
            commands.append(command)
            if command[1] == "schematic":
                schematics.append(json.loads(Path(command[-1]).read_text()))

        self.srp.srpcli_run.side_effect = run
        self.srp.finalize()
        self.assertEqual(commands[0], ["provenance", "action", "stop"])
        self.assertEqual(
            [command[1] for command in commands],
            ["action", "schematic", "compile"],
        )
        self.assertEqual(schematics, [self.srp.schematic])
        self.assertFalse(
            (Path(self.srp.srp_workdir) / "package.schematic.json").exists()
        )

    def test_observation_import_failure_still_closes_input_stream(self):
        stream = io.StringIO(json.dumps({"items": []}))
        self.addCleanup(stream.close)
        imported_paths = []
        original = RuntimeError("import failed")

        def fail_import(command):
            imported_paths.append(Path(command[-1]))
            self.assertTrue(imported_paths[-1].is_file())
            raise original

        self.srp.srpcli_run.side_effect = fail_import
        with self.assertRaises(RuntimeError) as raised:
            self.srp.addObservation(stream)
        self.assertIs(raised.exception, original)
        self.assertTrue(stream.closed)
        self.assertEqual(len(imported_paths), 1)
        self.assertFalse(imported_paths[0].exists())

    def test_invalid_observation_data_closes_stream_before_import(self):
        for content, error in (
            ("not JSON", json.JSONDecodeError),
            (json.dumps({"items": [{}]}), KeyError),
        ):
            with self.subTest(content=content):
                stream = io.StringIO(content)
                self.addCleanup(stream.close)
                with self.assertRaises(error):
                    self.srp.addObservation(stream)
                self.assertTrue(stream.closed)
        self.srp.srpcli_run.assert_not_called()

    def test_observation_metadata_lookup_failure_closes_stream(self):
        stream = io.StringIO(json.dumps({"items": []}))
        self.addCleanup(stream.close)
        original = RuntimeError("metadata unavailable")
        self.data.isNetworkRequired.side_effect = original
        with self.assertRaises(RuntimeError) as raised:
            self.srp.addObservation(stream)
        self.assertIs(raised.exception, original)
        self.assertTrue(stream.closed)
        self.srp.srpcli_run.assert_not_called()

    def test_optional_missing_observation_is_noop(self):
        self.srp.addObservation(None)
        self.srp.srpcli_run.assert_not_called()

    def test_disabled_observation_needs_neither_input_nor_metadata(self):
        with patch.object(constants, "srpcli", None):
            disabled = SRP("demo-1-1.ph5", Mock())
        self.data.isNetworkRequired.side_effect = AssertionError(
            "disabled metadata query"
        )
        disabled.addObservation(None)
        self.data.isNetworkRequired.assert_not_called()


if __name__ == "__main__":
    unittest.main()
