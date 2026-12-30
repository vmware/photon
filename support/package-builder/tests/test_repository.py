#!/usr/bin/env python3
"""Repository publication uses real temporary files; package commands are mocked."""

from concurrent.futures import ThreadPoolExecutor
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import RepoUtil
import signing
from constants import BuildMode, BuildStage, constants


def files_under(root):
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


class PublicationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.sandbox = self.root / "sandbox"
        self.repo = self.root / "repo"
        self.srpms = self.root / "srpms"
        self.stage = self.root / "stage"
        for path in (self.sandbox, self.repo, self.srpms, self.stage):
            path.mkdir()
        for name, value in (
            ("rpmPath", self.repo),
            ("sourceRpmPath", self.srpms),
            ("stagePath", self.stage),
        ):
            patcher = patch.object(constants, name, str(value))
            patcher.start()
            self.addCleanup(patcher.stop)
        self.rpms = [
            "/build/RPMS/x86_64/demo-1-1.x86_64.rpm",
            "/build/RPMS/noarch/data-1-1.noarch.rpm",
        ]
        self.sources = ["/build/SRPMS/demo-1-1.src.rpm"]
        for index, path in enumerate(self.rpms + self.sources):
            original = self.sandbox / path.lstrip("/")
            original.parent.mkdir(parents=True, exist_ok=True)
            original.write_bytes(f"original-{index}".encode())
        self.originals = files_under(self.sandbox)
        signer = patch.object(RepoUtil, "signFile", side_effect=self.sign)
        self.signer = signer.start()
        self.addCleanup(signer.stop)
        updater = patch.object(
            RepoUtil, "updateRepoData", side_effect=self.update_metadata
        )
        self.updater = updater.start()
        self.addCleanup(updater.stop)

    @staticmethod
    def sign(path):
        staged = Path(path)
        staged.write_bytes(staged.read_bytes() + b"|signed")

    def update_metadata(self, rebuild=False):
        metadata = self.repo / "repodata"
        metadata.mkdir(exist_ok=True)
        (metadata / "repomd.xml").write_bytes(b"new metadata")
        (metadata / "primary.xml.gz").write_bytes(b"new primary")

    def destination(self, path, source=False):
        filename = Path(path).name
        return (
            self.srpms if source else self.repo / filename.rsplit(".", 2)[-2]
        ) / filename

    def publish(self, rpms=None, sources=None):
        RepoUtil.signAndMoveRPMsToRepo(
            str(self.sandbox),
            self.rpms if rpms is None else rpms,
            self.sources if sources is None else sources,
        )

    def seed_existing_repository(self):
        for path in self.rpms:
            destination = self.destination(path)
            destination.parent.mkdir(exist_ok=True)
            destination.write_bytes(b"old binary")
        self.destination(self.sources[0], source=True).write_bytes(b"old source")
        metadata = self.repo / "repodata"
        (metadata / "nested").mkdir(parents=True)
        (metadata / "repomd.xml").write_bytes(b"old metadata")
        (metadata / "nested" / "primary.xml.gz").write_bytes(b"old primary")
        (self.repo / "unrelated.txt").write_bytes(b"untouched")

    def snapshot(self):
        return files_under(self.repo), files_under(self.srpms)

    def assert_clean_staging_and_preserved_originals(self):
        self.assertEqual(files_under(self.sandbox), self.originals)
        for prefix in (".publish-*", ".metadata-*"):
            self.assertEqual(list(self.root.rglob(prefix)), [])

    def test_binary_architecture_and_source_destinations_preserve_originals(
        self,
    ):
        self.publish()
        for index, path in enumerate(self.rpms + self.sources):
            destination = self.destination(path, source=path in self.sources)
            self.assertEqual(
                destination.read_bytes(), f"original-{index}|signed".encode()
            )
        self.updater.assert_called_once_with(rebuild=False)
        self.assert_clean_staging_and_preserved_originals()

    def test_all_artifacts_are_staged_and_signed_before_any_become_visible(
        self,
    ):
        signed = []

        def signer(path):
            self.assertEqual(list(self.repo.rglob("*.rpm")), [])
            self.assertEqual(list(self.srpms.rglob("*.rpm")), [])
            self.assertFalse(Path(path).name.endswith(".rpm"))
            signed.append(path)
            self.sign(path)

        self.signer.side_effect = signer
        self.publish()
        self.assertEqual(len(signed), len(self.rpms + self.sources))
        self.assert_clean_staging_and_preserved_originals()

    def test_existing_destinations_are_replaced_and_force_metadata_rebuild(
        self,
    ):
        self.seed_existing_repository()
        self.publish()
        self.assertEqual(
            self.destination(self.rpms[0]).read_bytes(), b"original-0|signed"
        )
        self.assertEqual(
            self.destination(self.sources[0], source=True).read_bytes(),
            b"original-2|signed",
        )
        self.updater.assert_called_once_with(rebuild=True)
        self.assert_clean_staging_and_preserved_originals()

    def test_duplicate_input_destination_is_safe(self):
        self.publish(rpms=[self.rpms[0], self.rpms[0]], sources=[])
        self.assertEqual(
            self.destination(self.rpms[0]).read_bytes(), b"original-0|signed"
        )
        self.assert_clean_staging_and_preserved_originals()

    def test_source_only_publication_does_not_regenerate_binary_metadata(self):
        self.publish(rpms=[])
        self.updater.assert_not_called()
        self.assertFalse((self.repo / "repodata").exists())
        self.assertEqual(
            self.destination(self.sources[0], source=True).read_bytes(),
            b"original-2|signed",
        )
        self.assert_clean_staging_and_preserved_originals()

    def test_signing_failure_leaves_repository_and_originals_unchanged(self):
        self.seed_existing_repository()
        before = self.snapshot()
        self.signer.side_effect = [None, RuntimeError("signing failed")]
        with self.assertRaisesRegex(RuntimeError, "signing failed"):
            self.publish()
        self.assertEqual(self.snapshot(), before)
        self.updater.assert_not_called()
        self.assert_clean_staging_and_preserved_originals()

    def test_missing_sandbox_artifact_aborts_before_publication(self):
        self.seed_existing_repository()
        before = self.snapshot()
        with self.assertRaises(FileNotFoundError):
            self.publish(rpms=[self.rpms[0], "/build/missing-1-1.noarch.rpm"])
        self.assertEqual(self.snapshot(), before)
        self.updater.assert_not_called()
        self.assert_clean_staging_and_preserved_originals()

    def test_commit_rename_failure_restores_binary_source_and_metadata(self):
        self.seed_existing_repository()
        before = self.snapshot()
        replace = os.replace
        for failed_target in [self.destination(path) for path in self.rpms] + [
            self.destination(self.sources[0], True)
        ]:
            with self.subTest(destination=failed_target.name):

                def fail_one_rename(source, destination):
                    if (
                        Path(source).name == "artifact"
                        and Path(destination) == failed_target
                    ):
                        raise OSError("commit rename failed")
                    return replace(source, destination)

                with patch.object(RepoUtil.os, "replace", side_effect=fail_one_rename):
                    with self.assertRaisesRegex(OSError, "commit rename failed"):
                        self.publish()
                self.assertEqual(self.snapshot(), before)
                self.assert_clean_staging_and_preserved_originals()
        self.updater.assert_not_called()

    def test_failed_metadata_generation_restores_previous_generation(self):
        self.seed_existing_repository()
        before = self.snapshot()

        def corrupt_then_fail(**_):
            shutil.rmtree(self.repo / "repodata")
            self.update_metadata()
            raise RuntimeError("createrepo failed")

        self.updater.side_effect = corrupt_then_fail
        with self.assertRaisesRegex(RuntimeError, "createrepo failed"):
            self.publish()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.updater.call_count, 1)
        self.assert_clean_staging_and_preserved_originals()

    def test_metadata_backup_uses_hard_links_without_copying_contents(self):
        self.seed_existing_repository()
        original = self.repo / "repodata" / "repomd.xml"
        original_inode = original.stat().st_ino

        def update(**_):
            backups = list(self.repo.glob(".metadata-*/repodata/repomd.xml"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].stat().st_ino, original_inode)
            self.assertEqual(backups[0].read_bytes(), b"old metadata")
            # Model createrepo's directory replacement, never in-place writes.
            shutil.rmtree(self.repo / "repodata")
            self.update_metadata()
            self.assertEqual(backups[0].read_bytes(), b"old metadata")

        self.updater.side_effect = update
        self.publish()
        self.assertEqual(original.read_bytes(), b"new metadata")
        self.assert_clean_staging_and_preserved_originals()

    def test_failed_metadata_final_rename_restores_missing_generation(self):
        self.seed_existing_repository()
        before = self.snapshot()

        def fail(**_):
            (self.repo / "repodata").rename(self.repo / "repodata.old")
            raise OSError("final metadata rename failed")

        self.updater.side_effect = fail
        with self.assertRaisesRegex(OSError, "final metadata rename failed"):
            self.publish()
        shutil.rmtree(self.repo / "repodata.old")
        self.assertEqual(self.snapshot(), before)
        self.assert_clean_staging_and_preserved_originals()

    def test_metadata_link_failure_aborts_before_publishing(self):
        self.seed_existing_repository()
        before = self.snapshot()
        with patch.object(RepoUtil.os, "link", side_effect=OSError("link failed")):
            with self.assertRaises(shutil.Error):
                self.publish()
        self.assertEqual(self.snapshot(), before)
        self.updater.assert_not_called()
        self.assert_clean_staging_and_preserved_originals()

    def test_failed_first_generation_removes_new_rpms_srpms_and_partial_metadata(
        self,
    ):
        before = self.snapshot()

        def fail(**_):
            self.update_metadata()
            raise RuntimeError("first metadata failed")

        self.updater.side_effect = fail
        with self.assertRaisesRegex(RuntimeError, "first metadata failed"):
            self.publish()
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.repo / "repodata").exists())
        self.assert_clean_staging_and_preserved_originals()

    def test_timeout_and_interrupt_restore_existing_publication(self):
        self.seed_existing_repository()
        before = self.snapshot()
        for error in (
            subprocess.TimeoutExpired("createrepo_c", 600),
            KeyboardInterrupt("interrupted"),
        ):
            with self.subTest(error=type(error).__name__):
                self.updater.side_effect = error
                with self.assertRaises(type(error)):
                    self.publish()
                self.assertEqual(self.snapshot(), before)
                self.assert_clean_staging_and_preserved_originals()

    def test_duplicate_destination_rolls_back_to_original_on_metadata_failure(
        self,
    ):
        self.seed_existing_repository()
        before = self.snapshot()
        self.updater.side_effect = RuntimeError("metadata failed")
        with self.assertRaisesRegex(RuntimeError, "metadata failed"):
            self.publish(rpms=[self.rpms[0], self.rpms[0]])
        self.assertEqual(self.snapshot(), before)
        self.assert_clean_staging_and_preserved_originals()


class RepositoryLockTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = temp.name

    def test_shared_readers_overlap_and_exclude_writer_until_both_release(
        self,
    ):
        reader1_ready, reader2_ready = threading.Event(), threading.Event()
        release1, release2 = threading.Event(), threading.Event()
        writer_attempted, writer_acquired = (
            threading.Event(),
            threading.Event(),
        )

        def reader(ready, release):
            with RepoUtil.RepoLock(self.directory, shared=True):
                ready.set()
                if not release.wait(timeout=4):
                    raise AssertionError("reader release timed out")

        def writer():
            writer_attempted.set()
            with RepoUtil.RepoLock(self.directory):
                writer_acquired.set()

        with ThreadPoolExecutor(3) as pool:
            first = pool.submit(reader, reader1_ready, release1)
            second = pool.submit(reader, reader2_ready, release2)
            try:
                self.assertTrue(reader1_ready.wait(timeout=2))
                self.assertTrue(reader2_ready.wait(timeout=2))
                writing = pool.submit(writer)
                self.assertTrue(writer_attempted.wait(timeout=2))
                self.assertFalse(writer_acquired.wait(timeout=0.1))
                release1.set()
                first.result(timeout=2)
                self.assertFalse(writer_acquired.wait(timeout=0.1))
                release2.set()
                self.assertTrue(writer_acquired.wait(timeout=2))
                second.result(timeout=2)
                writing.result(timeout=2)
            finally:
                release1.set()
                release2.set()

    def test_context_exception_releases_lock_and_logs_wait(self):
        logger = Mock()
        lock = RepoUtil.RepoLock(self.directory, logger=logger)
        with self.assertRaisesRegex(RuntimeError, "body failed"):
            with lock:
                raise RuntimeError("body failed")
        self.assertIsNone(lock.lock_fd)
        logger.debug.assert_called_once()
        self.assertIn("Repository lock wait:", logger.debug.call_args.args[0])
        with RepoUtil.RepoLock(self.directory):
            pass
        lock.release()  # Releasing an already released lock is harmless.

    def test_failed_acquisition_closes_descriptor(self):
        lock = RepoUtil.RepoLock(self.directory)
        descriptor = []

        def fail(handle, _):
            descriptor.append(handle.fileno())
            raise OSError("flock failed")

        with patch.object(RepoUtil.fcntl, "flock", side_effect=fail):
            with self.assertRaisesRegex(OSError, "flock failed"):
                lock.acquire()
        self.assertIsNone(lock.lock_fd)
        with self.assertRaises(OSError):
            os.fstat(descriptor[0])


class RepositoryCommandTests(unittest.TestCase):
    def test_metadata_command_flags_rebuild_and_timeout(self):
        with patch.object(constants, "rpmPath", "/test/repository"), patch.object(
            RepoUtil.cmdUtils, "runCmd", return_value=("", "", 0)
        ) as run:
            for rebuild in (False, True):
                with self.subTest(rebuild=rebuild):
                    RepoUtil.updateRepoData(rebuild=rebuild)
                    command = run.call_args.args[0]
                    self.assertEqual(command[0], "createrepo_c")
                    self.assertEqual(command[-1], "/test/repository")
                    self.assertEqual("--skip-stat" in command, not rebuild)
                    self.assertEqual(
                        run.call_args.kwargs,
                        {"capture": True, "timeout": 600, "ignore_rc": True},
                    )

    def test_metadata_command_nonzero_exit_is_an_explicit_error(self):
        with patch.object(
            RepoUtil.cmdUtils, "runCmd", return_value=("stdout", "stderr", 7)
        ), patch("sys.stderr", new_callable=io.StringIO) as output:
            with self.assertRaisesRegex(
                RuntimeError, "createrepo_c failed with exit status 7"
            ):
                RepoUtil.updateRepoData()
            self.assertIn("stdout", output.getvalue())
            self.assertIn("stderr", output.getvalue())

    def test_metadata_command_timeout_propagates(self):
        error = subprocess.TimeoutExpired("createrepo_c", 600)
        with patch.object(RepoUtil.cmdUtils, "runCmd", side_effect=error):
            with self.assertRaises(subprocess.TimeoutExpired):
                RepoUtil.updateRepoData()

    def test_repository_selection_for_stages_modes_and_check_builds(self):
        with patch.object(constants, "rpmCheck", False):
            for stage, enabled in RepoUtil.STAGE_REPOS.items():
                self.assertEqual(
                    RepoUtil.getRepoArgs(stage, BuildMode.STANDARD),
                    ["--disablerepo=*", *enabled],
                )
                self.assertEqual(
                    RepoUtil.getRepoArgs(stage, BuildMode.BOOTSTRAP),
                    ["--disablerepo=*", *enabled, RepoUtil.REPO_BOOTSTRAP],
                )
            with self.assertRaisesRegex(Exception, "invalid build stage"):
                RepoUtil.getRepoArgs(BuildStage.NONE, BuildMode.STANDARD)
        with patch.object(constants, "rpmCheck", True):
            self.assertEqual(
                RepoUtil.getRepoArgs(BuildStage.NONE, BuildMode.STANDARD),
                [
                    "--disablerepo=*",
                    RepoUtil.REPO_LOCAL,
                    RepoUtil.REPO_PACKAGES,
                ],
            )

    def test_repository_baseurl_uses_mount_when_local_path_exists(self):
        with patch.object(constants, "packageRepoPath", "/host/packages"):
            self.assertEqual(RepoUtil.getPackageRepoBaseurl(), "file:///packages")
        with patch.object(constants, "packageRepoPath", None), patch.object(
            constants, "packageRepoURL", "https://packages.example"
        ):
            self.assertEqual(
                RepoUtil.getPackageRepoBaseurl(), "https://packages.example"
            )


class SigningTests(unittest.TestCase):
    def setUp(self):
        for name, value in (
            ("signingOptsHost", {}),
            ("signingOptsSandbox", {}),
            ("rpmSigningCmd", []),
        ):
            patcher = patch.object(signing, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_disabled_signing_never_runs_external_command(self):
        with patch.object(signing.CommandUtils, "runCmd") as run:
            signing.signFile("artifact.rpm")
            signing.signFile("another.rpm")
        run.assert_not_called()

    def test_configured_signing_preserves_paths_as_arguments_and_cached_command(
        self,
    ):
        for key, path in (
            ("srp-signing-script", "/scripts/sign rpm"),
            ("srp-signing-params", "/config/parameters"),
            ("srp-signing-auth", "/config/auth"),
        ):
            signing.setScriptToCopy(
                key,
                {"src": path, "dest": "/sandbox/" + path.rsplit("/", 1)[-1]},
            )
        command = list(signing.getSigningCmd())
        with patch.object(signing.CommandUtils, "runCmd") as run:
            signing.signFile("artifact one.rpm")
            signing.signFile("artifact two.rpm")
        self.assertEqual(run.call_args_list[0].args[0], command + ["artifact one.rpm"])
        self.assertEqual(run.call_args_list[1].args[0], command + ["artifact two.rpm"])
        self.assertEqual(signing.getSigningCmd(), command)

    def test_signing_command_failure_propagates(self):
        with patch.object(
            signing, "getSigningCmd", return_value=["sign", "--artifact"]
        ), patch.object(
            signing.CommandUtils,
            "runCmd",
            side_effect=RuntimeError("signing failed"),
        ):
            with self.assertRaisesRegex(RuntimeError, "signing failed"):
                signing.signFile("artifact.rpm")


if __name__ == "__main__":
    unittest.main()
