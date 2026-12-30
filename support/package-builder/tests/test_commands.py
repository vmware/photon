"""Command execution contracts using bounded, harmless subprocesses on the test host."""

import io
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from CommandUtils import CommandUtils


class CommandContracts(unittest.TestCase):
    def setUp(self):
        self.logger_patch = patch("CommandUtils.logger", Mock())
        self.logger_patch.start()
        self.addCleanup(self.logger_patch.stop)

    def python(self, code, **kwargs):
        return CommandUtils.runCmd([sys.executable, "-c", code], **kwargs)

    def test_capture_separates_stdout_stderr_and_exit_status(self):
        self.assertEqual(
            self.python(
                "import sys; print('output'); print('error', file=sys.stderr)",
                capture=True,
                timeout=5,
            ),
            ("output\n", "error\n", 0),
        )

    def test_nonzero_status_is_explicit_or_raises(self):
        code = "import sys; print('diagnostic'); sys.exit(7)"
        self.assertEqual(
            self.python(code, capture=True, ignore_rc=True, timeout=5),
            ("diagnostic\n", "", 7),
        )
        with patch("builtins.print"), self.assertRaisesRegex(
            Exception, "Error while running"
        ):
            self.python(code, capture=True, timeout=5)

    def test_log_callback_receives_stdout(self):
        callback = Mock()
        result = self.python("print('logged')", logfn=callback, timeout=5)
        callback.assert_called_once_with("logged\n")
        self.assertEqual(result, ("logged\n", "", 0))

    def test_binary_logfile_receives_both_streams(self):
        with tempfile.TemporaryFile() as output:
            result = self.python(
                "import os; os.write(1, b'out\\n'); os.write(2, b'err\\n')",
                logfile=output,
                timeout=5,
            )
            output.seek(0)
            self.assertEqual(output.read(), b"out\nerr\n")
        self.assertEqual(result, ("", "", 0))

    def test_conflicting_capture_and_file_rejected_before_execution(self):
        with patch("CommandUtils.subprocess.Popen") as popen:
            for options in ({"capture": True}, {"logfn": Mock()}):
                with self.subTest(options=options), self.assertRaisesRegex(
                    Exception, "Cannot specify both"
                ):
                    self.python("raise AssertionError", logfile=io.BytesIO(), **options)
            popen.assert_not_called()

    def test_working_directory_and_environment_isolation(self):
        with tempfile.TemporaryDirectory() as directory:
            inherited = {"BUILDER_TEST_PARENT": "visible"}
            with patch.dict(os.environ, inherited):
                for clean in (False, True):
                    with self.subTest(clean=clean):
                        output, _, rc = self.python(
                            "import os; print(os.getcwd()); print(os.getenv('BUILDER_TEST_PARENT', 'absent')); print(os.environ['BUILDER_TEST_CHILD'])",  # noqa: E501
                            cwd=directory,
                            env={"BUILDER_TEST_CHILD": "child"},
                            clean_env=clean,
                            capture=True,
                            timeout=5,
                        )
                        self.assertEqual(
                            output.splitlines(),
                            [
                                directory,
                                "absent" if clean else "visible",
                                "child",
                            ],
                        )
                        self.assertEqual(rc, 0)

    def test_timeout_kills_process_group_and_reaps_direct_child(self):
        real_popen = subprocess.Popen
        children = []

        def record(*args, **kwargs):
            process = real_popen(*args, **kwargs)
            children.append(process)
            return process

        with tempfile.TemporaryDirectory() as directory:
            pidfile = Path(directory, "child.pid")
            code = (
                "import pathlib, subprocess, sys, time; "
                "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); "  # noqa: E501
                f"pathlib.Path({str(pidfile)!r}).write_text(str(child.pid)); "
                "time.sleep(60)"
            )
            try:
                with patch("CommandUtils.subprocess.Popen", side_effect=record):
                    with self.assertRaises(subprocess.TimeoutExpired):
                        self.python(code, capture=True, timeout=1)
                self.assertEqual(len(children), 1)
                self.assertEqual(children[0].returncode, -signal.SIGKILL)
                with self.assertRaises(ChildProcessError):
                    os.waitpid(children[0].pid, os.WNOHANG)
                self.assertTrue(pidfile.exists(), "child must start before timeout")
                child_pid = int(pidfile.read_text())
                deadline = time.monotonic() + 3
                while time.monotonic() < deadline:
                    status = Path(f"/proc/{child_pid}/stat")
                    try:
                        state = status.read_text().split()[2]
                    except (FileNotFoundError, ProcessLookupError):
                        break
                    if state == "Z":
                        break
                    time.sleep(0.02)
                else:
                    self.fail("descendant survived command-group timeout")
            finally:
                for process in children:
                    if process.poll() is None:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait(timeout=5)
                if pidfile.exists():
                    try:
                        os.kill(int(pidfile.read_text()), signal.SIGKILL)
                    except ProcessLookupError:
                        pass

    def test_timeout_reaps_child_even_if_process_group_already_gone(self):
        process = Mock(pid=12345)
        process.communicate.side_effect = [
            subprocess.TimeoutExpired("test", 1),
            (b"", b""),
        ]
        with patch("CommandUtils.subprocess.Popen", return_value=process), patch(
            "CommandUtils.os.killpg", side_effect=ProcessLookupError
        ):
            with self.assertRaises(subprocess.TimeoutExpired):
                CommandUtils.runCmd(["mock-command"], timeout=1)
        self.assertEqual(process.communicate.call_count, 2)
        process.communicate.assert_called_with()

    def test_find_file_handles_spaces_symlinks_and_ignores_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            expected = root / "path with spaces" / "source.tar"
            expected.parent.mkdir()
            expected.write_text("source")
            (root / "source.tar").mkdir()
            (root / "link").symlink_to(expected.parent, target_is_directory=True)
            self.assertEqual(
                set(CommandUtils.findFile("source.tar", directory)),
                {str(expected), str(root / "link" / "source.tar")},
            )

    def test_find_preserves_partial_results_from_nonzero_find(self):
        result = subprocess.CompletedProcess(
            [], 1, b"/tmp/found\x00", b"transient disappearance"
        )
        with patch("CommandUtils.subprocess.run", return_value=result):
            self.assertEqual(CommandUtils.findFile("found", "/tmp"), ["/tmp/found"])

    def test_unmount_retries_busy_mount_without_real_mounts_or_sleeps(self):
        responses = [("", "", 0), ("", "busy", 1), ("", "", 0), ("", "", 0)]
        with patch.object(CommandUtils, "runCmd", side_effect=responses) as run, patch(
            "CommandUtils.time.sleep"
        ) as sleep, patch("builtins.print"):
            CommandUtils.umountWithRetry("/mock/root", retries=3)
        self.assertEqual(
            [call.args[0][0] for call in run.call_args_list],
            ["mountpoint", "umount", "mountpoint", "umount"],
        )
        sleep.assert_called_once_with(10)

    def test_unmounted_path_is_not_unmounted_again(self):
        with patch.object(
            CommandUtils, "runCmd", return_value=("", "", 1)
        ) as run, patch("CommandUtils.time.sleep") as sleep:
            CommandUtils.umountWithRetry("/mock/root")
        run.assert_called_once_with(
            ["mountpoint", "/mock/root"], ignore_rc=True, capture=True
        )
        sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
