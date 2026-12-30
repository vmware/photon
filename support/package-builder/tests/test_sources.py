#!/usr/bin/env python3
"""Source-cache and download contracts; network responses are always simulated."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
from pathlib import Path
import stat
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import PullSources
import requests
from constants import constants
from PackageUtils import PackageUtils


def digest(data):
    return hashlib.sha512(data).hexdigest()


class Response:
    def __init__(self, chunks=(), error=None):
        self.chunks = chunks
        self.error = error
        self.closed = False
        self.chunk_size = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.closed = True

    def raise_for_status(self):
        if self.error:
            raise self.error

    def iter_content(self, chunk_size):
        self.chunk_size = chunk_size
        yield from self.chunks


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.target = self.root / "source.tar.xz"
        self.content = b"verified source contents"
        self.checksum = digest(self.content)
        self.logger = Mock()
        network = patch.object(
            PullSources.requests,
            "get",
            side_effect=AssertionError("unexpected network"),
        )
        self.request = network.start()
        self.addCleanup(network.stop)

    def response(self, response):
        self.request.side_effect = None
        self.request.return_value = response
        return response

    def get(self, urls=("https://mirror.example",)):
        return PullSources.get(
            "example",
            self.target.name,
            self.checksum,
            str(self.root),
            urls,
            self.logger,
        )

    def assert_no_partial_downloads(self):
        self.assertEqual(list(self.root.rglob(".download-*")), [])

    def test_hash_reads_bounded_chunks_and_closes_file(self):
        payload = b"a" * (2 * 1024 * 1024 + 7)
        sizes = []

        class BoundedReader(io.BytesIO):
            def read(self, size=-1):
                sizes.append(size)
                if size < 0 or size > 1024 * 1024:
                    raise AssertionError("unbounded hashing read")
                return super().read(size)

        reader = BoundedReader(payload)
        with patch.object(PullSources, "open", return_value=reader, create=True):
            self.assertTrue(PullSources.isFileHashOkay("unused", digest(payload)))
        self.assertTrue(reader.closed)
        self.assertGreaterEqual(len(sizes), 4)

    def test_hash_mismatch_and_empty_file(self):
        self.target.write_bytes(b"")
        self.assertTrue(PullSources.isFileHashOkay(self.target, digest(b"")))
        self.assertFalse(PullSources.isFileHashOkay(self.target, self.checksum))

    def test_valid_direct_cache_avoids_recursive_scan_and_network(self):
        self.target.write_bytes(self.content)
        with patch.object(
            PullSources.CommandUtils,
            "findFile",
            side_effect=AssertionError("scan"),
        ):
            self.assertEqual(self.get(), str(self.target))
        self.request.assert_not_called()
        self.assertTrue(Path(f"{self.target}.lock").is_file())

    def test_valid_nested_cache_is_reused(self):
        nested = self.root / "nested" / self.target.name
        nested.parent.mkdir()
        nested.write_bytes(self.content)
        self.assertEqual(self.get(), str(nested))
        self.request.assert_not_called()

    def test_package_utils_uses_verified_download_path_without_rescanning(
        self,
    ):
        utility = PackageUtils.__new__(PackageUtils)
        utility.logger = self.logger
        spec_dir = str(self.root / "SPECS")
        config = Mock()
        config.getChecksum.return_value = self.checksum
        utility.sourceConfigs = {spec_dir: config}
        self.response(Response([self.content]))
        with patch.object(constants, "sourcePath", str(self.root)), patch.object(
            constants,
            "getPullSourcesURLs",
            return_value=["https://mirror.example"],
        ), patch.object(PullSources.CommandUtils, "findFile", return_value=[]) as scan:
            result = utility._verifyShaAndGetSourcePath(
                spec_dir,
                self.target.name,
                "example",
                "1",
            )
        self.assertEqual(result, [str(self.target)])
        self.assertEqual(self.target.read_bytes(), self.content)
        scan.assert_called_once_with(self.target.name, str(self.root))

    def test_package_utils_uses_verified_nested_cache_path_without_second_scan(
        self,
    ):
        nested = self.root / "nested" / self.target.name
        nested.parent.mkdir()
        nested.write_bytes(self.content)
        utility = PackageUtils.__new__(PackageUtils)
        utility.logger = self.logger
        spec_dir = str(self.root / "SPECS")
        config = Mock()
        config.getChecksum.return_value = self.checksum
        utility.sourceConfigs = {spec_dir: config}
        with patch.object(constants, "sourcePath", str(self.root)), patch.object(
            constants,
            "getPullSourcesURLs",
            return_value=[],
        ), patch.object(
            PullSources.CommandUtils, "findFile", return_value=[str(nested)]
        ) as scan:
            result = utility._verifyShaAndGetSourcePath(
                spec_dir,
                self.target.name,
                "example",
                "1",
            )
        self.assertEqual(result, [str(nested)])
        scan.assert_called_once_with(self.target.name, str(self.root))
        self.request.assert_not_called()

    def test_ambiguous_nested_cache_is_rejected_without_network(self):
        for directory in ("one", "two"):
            parent = self.root / directory
            parent.mkdir()
            (parent / self.target.name).write_bytes(self.content)
        with self.assertRaisesRegex(Exception, "Multiple sources found"):
            self.get()
        self.request.assert_not_called()

    def test_corrupt_direct_and_nested_caches_are_repaired_in_place(self):
        for nested in (False, True):
            with self.subTest(nested=nested):
                destination = (
                    self.root / "nested" / self.target.name if nested else self.target
                )
                destination.parent.mkdir(exist_ok=True)
                destination.write_bytes(b"corrupt")
                self.response(Response([self.content]))
                self.assertEqual(self.get(), str(destination))
                self.assertEqual(destination.read_bytes(), self.content)
                self.assert_no_partial_downloads()
                destination.unlink()

    def test_invalid_mirror_and_http_failure_fall_back_to_verified_mirror(
        self,
    ):
        responses = [
            Response([b"incorrect"]),
            Response(error=requests.HTTPError("404")),
            Response([self.content]),
        ]
        self.request.side_effect = responses
        self.assertEqual(
            self.get(("https://bad", "https://missing", "https://good")),
            str(self.target),
        )
        self.assertEqual(self.target.read_bytes(), self.content)
        self.assertEqual(
            [call.args[0] for call in self.request.call_args_list],
            [
                f"https://{host}/{self.target.name}"
                for host in ("bad", "missing", "good")
            ],
        )
        self.assertTrue(all(response.closed for response in responses))
        self.assert_no_partial_downloads()

    def test_exhausted_mirrors_preserve_old_cache_and_report_missing_source(
        self,
    ):
        self.target.write_bytes(b"old corrupt content")
        self.response(Response([b"another invalid version"]))
        with self.assertRaisesRegex(Exception, "Missing source: source.tar.xz"):
            self.get()
        self.assertEqual(self.target.read_bytes(), b"old corrupt content")
        self.assert_no_partial_downloads()

    def test_streamed_download_ignores_empty_chunks_and_publishes_atomically(
        self,
    ):
        self.target.write_bytes(b"previous version")

        def chunks():
            for block in (self.content[:5], b"", self.content[5:]):
                self.assertEqual(self.target.read_bytes(), b"previous version")
                yield block

        response = self.response(Response(chunks()))
        self.assertEqual(
            PullSources.downloadFile(
                "https://mirror/source", str(self.target), self.checksum
            ),
            str(self.target),
        )
        self.assertEqual(self.target.read_bytes(), self.content)
        self.assertEqual(stat.S_IMODE(self.target.stat().st_mode), 0o644)
        self.assertEqual(response.chunk_size, 1024 * 1024)
        self.assertTrue(response.closed)
        self.request.assert_called_once_with(
            "https://mirror/source", stream=True, timeout=(30, 120)
        )
        self.assert_no_partial_downloads()

    def test_partial_stream_failure_cleans_temporary_file(self):
        self.target.write_bytes(b"old")

        def chunks():
            yield b"partial"
            raise requests.ConnectionError("connection interrupted")

        response = self.response(Response(chunks()))
        with self.assertRaisesRegex(requests.ConnectionError, "interrupted"):
            PullSources.downloadFile(
                "https://mirror/source", str(self.target), self.checksum
            )
        self.assertEqual(self.target.read_bytes(), b"old")
        self.assertTrue(response.closed)
        self.assert_no_partial_downloads()

    def test_bad_checksum_never_publishes_a_new_file(self):
        self.response(Response([b"bad"]))
        with self.assertRaisesRegex(ValueError, "Invalid checksum"):
            PullSources.downloadFile(
                "https://mirror/source", str(self.target), self.checksum
            )
        self.assertFalse(self.target.exists())
        self.assert_no_partial_downloads()

    def test_failed_atomic_replace_keeps_existing_cache_and_cleans_staging(
        self,
    ):
        self.target.write_bytes(b"old")
        self.response(Response([self.content]))
        with patch.object(
            PullSources.os, "replace", side_effect=OSError("rename failed")
        ):
            with self.assertRaisesRegex(OSError, "rename failed"):
                PullSources.downloadFile(
                    "https://mirror/source", str(self.target), self.checksum
                )
        self.assertEqual(self.target.read_bytes(), b"old")
        self.assert_no_partial_downloads()

    def test_unchecked_download_is_supported_for_existing_callers(self):
        self.response(Response([self.content]))
        self.assertEqual(
            PullSources.downloadFile("https://mirror/source", str(self.target)),
            str(self.target),
        )
        self.assertEqual(self.target.read_bytes(), self.content)

    def test_concurrent_cache_users_download_once_under_real_file_lock(self):
        downloading = threading.Event()
        release_download = threading.Event()
        second_at_lock = threading.Event()
        actual_flock = PullSources.fcntl.flock
        first_thread = []

        def chunks():
            first_thread.append(threading.get_ident())
            downloading.set()
            if not release_download.wait(timeout=3):
                raise AssertionError("test failed to release download")
            yield self.content

        def flock(fd, operation):
            if first_thread and threading.get_ident() != first_thread[0]:
                second_at_lock.set()
            return actual_flock(fd, operation)

        self.response(Response(chunks()))
        with patch.object(
            PullSources.fcntl, "flock", side_effect=flock
        ), ThreadPoolExecutor(2) as pool:
            first = pool.submit(self.get)
            try:
                self.assertTrue(downloading.wait(timeout=2))
                second = pool.submit(self.get)
                self.assertTrue(second_at_lock.wait(timeout=2))
                self.assertFalse(second.done())
                self.assertEqual(self.request.call_count, 1)
            finally:
                release_download.set()
            self.assertEqual(first.result(timeout=3), str(self.target))
            self.assertEqual(second.result(timeout=3), str(self.target))
        self.assertEqual(self.request.call_count, 1)
        self.assertEqual(self.target.read_bytes(), self.content)
        self.assert_no_partial_downloads()


if __name__ == "__main__":
    unittest.main()
