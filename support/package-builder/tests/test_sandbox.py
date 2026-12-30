"""Sandbox contracts; mount, chroot, nspawn and Docker execution are mocked."""

import io
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from constants import constants, SandboxType
import Sandbox as module
from Sandbox import BuildContainer, Chroot, Container, SystemdNspawn


class SandboxContracts(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.logger = Mock()
        settings = patch.multiple(
            constants,
            create=True,
            buildRootPath=str(self.root),
            releaseVersionToConsume="5.0",
            bootstrapRepoPath="",
            SandboxEnv={"BUILDER_ENV": "default"},
            resume_build=False,
        )
        settings.start()
        self.addCleanup(settings.stop)
        self.mounts = {
            "binds": [["/source/ro", "/ro"]],
            "bindsrw": [["/source/rw", "/rw"]],
        }

    def sandbox(self, cls=Chroot):
        return cls("package", self.mounts, self.logger)

    def test_backend_registry_uses_host_visible_build_container(self):
        self.assertIs(module.SB_TYPES[SandboxType.CONTAINER], BuildContainer)
        sandbox = module.init_sandbox(
            SandboxType.CONTAINER, "package", self.mounts, self.logger, Mock()
        )
        self.assertEqual(sandbox.getRootPath(), str(self.root / "package"))
        self.assertFalse(sandbox.hasToolchain())

    def test_chroot_mounts_keep_read_only_and_writable_sources_separate(self):
        sandbox = self.sandbox()
        with patch.object(sandbox, "_mountOne") as mount:
            sandbox._prepare_mounts()
        self.assertEqual(
            mount.call_args_list,
            [
                call("/source/ro", str(self.root / "package/ro"), True),
                call("/source/rw", str(self.root / "package/rw"), False),
            ],
        )

    def test_chroot_mount_command_and_destination_creation(self):
        sandbox = self.sandbox()
        for readonly in (False, True):
            with self.subTest(readonly=readonly):
                destination = self.root / str(readonly)
                with patch.object(sandbox, "_cmd") as command:
                    sandbox._mountOne("/mock/source", str(destination), readonly)
                expected = ["mount", "--bind"] + (["--read-only"] if readonly else [])
                command.assert_called_once_with(
                    expected + ["/mock/source", str(destination)]
                )
                self.assertTrue(destination.is_dir())

    def test_chroot_commands_preserve_arguments_user_and_environment(self):
        sandbox = self.sandbox()
        with patch.object(sandbox, "_cmd", return_value=("done", "", 0)) as command:
            result = sandbox.runCmd(
                ["printf", "%s", "a b"],
                sandbox_user="builder",
                env={"BUILDER_ENV": "override"},
                capture=True,
            )
        self.assertEqual(result, ("done", "", 0))
        self.assertEqual(
            command.call_args.args[0],
            [
                "chroot",
                "--userspec",
                "builder",
                sandbox.getRootPath(),
                "printf",
                "%s",
                "a b",
            ],
        )
        self.assertEqual(command.call_args.kwargs["env"]["BUILDER_ENV"], "override")
        self.assertTrue(command.call_args.kwargs["clean_env"])

    def test_host_backends_copy_string_as_renamed_file_and_list_as_directory(
        self,
    ):
        source = self.root / "source with spaces"
        source.write_bytes(b"source contents")
        for cls in (Chroot, SystemdNspawn, BuildContainer):
            with self.subTest(backend=cls.__name__):
                sandbox = cls(cls.__name__, {}, self.logger)
                sandbox.putFiles(str(source), "/SOURCES/renamed")
                sandbox.putFiles([str(source)], "/SOURCES/list")
                hostroot = Path(sandbox.getRootPath())
                self.assertEqual(
                    (hostroot / "SOURCES/renamed").read_bytes(),
                    b"source contents",
                )
                self.assertEqual(
                    (hostroot / "SOURCES/list" / source.name).read_bytes(),
                    b"source contents",
                )
                with self.assertRaisesRegex(Exception, "not an absolute path"):
                    sandbox.putFiles(str(source), "relative")

    def test_chroot_resume_does_not_recreate_existing_root(self):
        sandbox = self.sandbox()
        Path(sandbox.getRootPath()).mkdir()
        with patch.object(constants, "resume_build", True), patch(
            "Sandbox.os.geteuid", return_value=0
        ), patch.object(sandbox, "mountSandboxBase") as mount, patch.object(
            sandbox, "destroy"
        ) as destroy:
            sandbox.create()
        mount.assert_not_called()
        destroy.assert_not_called()

    def test_nonroot_chroot_rejected_before_mount(self):
        sandbox = self.sandbox()
        with patch("Sandbox.os.geteuid", return_value=1000), patch.object(
            sandbox, "mountSandboxBase"
        ) as mount:
            with self.assertRaisesRegex(Exception, "non-root"):
                sandbox.create()
        mount.assert_not_called()

    def test_nspawn_bind_modes_and_network_isolation(self):
        sandbox = self.sandbox(SystemdNspawn)
        self.assertEqual(
            sandbox._prepare_mount_arguments(),
            ["--bind-ro", "/source/ro:/ro", "--bind", "/source/rw:/rw"],
        )
        with patch.object(sandbox, "_cmd", return_value=("", "", 0)) as command:
            sandbox.runCmd(["true"], env={"TEST_VALUE": "a b"})
        args = command.call_args.args[0]
        self.assertIn("--private-network", args)
        self.assertIn("TEST_VALUE=a b", args)
        self.assertEqual(args[-1], "true")
        self.assertEqual(
            command.call_args.kwargs["env"], {"SYSTEMD_NSPAWN_TMPFS_TMP": "0"}
        )

    def test_build_container_lifecycle_root_mount_and_network_modes(self):
        for network in (False, True):
            with self.subTest(network=network):
                sandbox = self.sandbox(BuildContainer)
                runtime = Mock()
                with patch.object(Chroot, "create") as prepare, patch(
                    "Sandbox.Container", return_value=runtime
                ) as factory:
                    sandbox.create(network_required=network)
                prepare.assert_called_once_with(network_required=network)
                self.assertEqual(
                    factory.call_args.kwargs["networkMode"],
                    "host" if network else "none",
                )
                self.assertEqual(
                    factory.call_args.kwargs["baseImagePath"], "photon:5.0"
                )
                self.assertEqual(
                    factory.call_args.kwargs["optionalMounts"],
                    {"bindsrw": [[sandbox.getRootPath(), "/buildroot"]]},
                )
                runtime.create.assert_called_once_with(network_required=network)

    def test_build_container_exec_chroots_and_uses_requested_user(self):
        sandbox = self.sandbox(BuildContainer)
        sandbox.runtime = Mock()
        for user in (None, "builder"):
            with self.subTest(user=user):
                sandbox.runtime.reset_mock()
                sandbox.runCmd(
                    ["rpmbuild", "-ba", "a spec"],
                    sandbox_user=user,
                    env={"EXAMPLE": "value"},
                    capture=True,
                )
                prefix = ["chroot"] + (["--userspec", user] if user else [])
                sandbox.runtime.runCmd.assert_called_once_with(
                    prefix + ["/buildroot", "rpmbuild", "-ba", "a spec"],
                    env={"EXAMPLE": "value"},
                    capture=True,
                )

    def test_build_container_releases_host_root_even_if_runtime_destroy_fails(
        self,
    ):
        sandbox = self.sandbox(BuildContainer)
        events = []
        sandbox.runtime = Mock()

        def fail():
            events.append("runtime")
            raise RuntimeError("remove failed")

        sandbox.runtime.destroy.side_effect = fail
        with patch.object(Chroot, "destroy", side_effect=lambda: events.append("host")):
            with self.assertRaisesRegex(RuntimeError, "remove failed"):
                sandbox.destroy()
        self.assertEqual(events, ["runtime", "host"])
        self.assertIsNone(sandbox.runtime)

    def test_shell_execution_is_rejected(self):
        for cls in (Chroot, SystemdNspawn, BuildContainer):
            with self.subTest(backend=cls.__name__):
                with self.assertRaisesRegex(Exception, "shell=True"):
                    self.sandbox(cls).runCmd(["true"], shell=True)


class DockerHelperContracts(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.container = Mock(id="container-id")
        self.client.containers.run.return_value = self.container
        factory = patch("docker.from_env", return_value=self.client)
        factory.start()
        self.addCleanup(factory.stop)
        settings = patch.multiple(
            constants,
            bootstrapRepoPath="",
            SandboxEnv={},
            tmpDirPath="/mock/tmp",
            dockerUnixSocket="/mock/docker.sock",
        )
        settings.start()
        self.addCleanup(settings.stop)
        self.audit = Mock()
        self.sandbox = Container(
            "pkg+debug",
            "photon:5.0",
            {"binds": [["/ro", "/input"]], "bindsrw": [["/rw", "/output"]]},
            Mock(),
            cmdAudit=self.audit,
            networkMode="none",
        )
        self.sandbox.container = self.container
        self.client.api.exec_create.return_value = {"Id": "exec-id"}
        self.client.api.exec_start.return_value = (b"stdout", b"stderr")
        self.client.api.exec_inspect.return_value = {"ExitCode": 0}

    def test_container_creation_maps_mount_modes_and_replaces_existing(self):
        self.sandbox.create()
        self.client.containers.get.assert_called_once_with("photon-sandbox-pkgpdebug")
        self.client.containers.get.return_value.remove.assert_called_once_with(
            force=True
        )
        options = self.client.containers.run.call_args.kwargs
        self.assertEqual(options["network_mode"], "none")
        self.assertEqual(options["volumes"]["/ro"], {"bind": "/input", "mode": "ro"})
        self.assertEqual(options["volumes"]["/rw"], {"bind": "/output", "mode": "rw"})
        self.assertFalse(options["privileged"])

    def test_command_output_user_environment_and_audit(self):
        self.assertEqual(
            self.sandbox.runCmd(
                ["echo", "a b"],
                sandbox_user="builder",
                env={"VALUE": "content"},
            ),
            ("stdout", "stderr", 0),
        )
        options = self.client.api.exec_create.call_args.kwargs
        self.assertEqual(options["cmd"], ["echo", "a b"])
        self.assertEqual(options["user"], "builder")
        self.assertEqual(options["environment"]["VALUE"], "content")
        self.assertEqual(
            self.audit.call_args.args[0],
            ["docker", "exec", "photon-sandbox-pkgpdebug", "echo", "a b"],
        )

    def test_binary_and_text_log_streams(self):
        for stream in (io.BytesIO(), io.StringIO()):
            with self.subTest(stream=type(stream).__name__):
                self.client.api.exec_start.return_value = iter(
                    [b"first\n", b"second\xff"]
                )
                self.assertEqual(
                    self.sandbox.runCmd(["command"], logfile=stream),
                    ("", "", 0),
                )
                expected = (
                    b"first\nsecond\xff"
                    if isinstance(stream, io.BytesIO)
                    else "first\nsecond\ufffd"
                )
                self.assertEqual(stream.getvalue(), expected)
                self.client.api.exec_start.assert_called_with(
                    "exec-id", stream=True, demux=False
                )

    def test_log_callback_keeps_stdout_and_stderr_return_values(self):
        log = Mock()
        self.assertEqual(
            self.sandbox.runCmd(["command"], logfn=log),
            ("stdout", "stderr", 0),
        )
        log.assert_called_once_with("stdout")
        self.client.api.exec_create.assert_called_once()
        self.assertEqual(self.client.api.exec_create.call_args.kwargs["user"], "root")

    def test_nonzero_and_missing_exit_status_are_not_success(self):
        self.client.api.exec_inspect.return_value = {"ExitCode": 9}
        self.assertEqual(
            self.sandbox.runCmd(["command"], ignore_rc=True),
            ("stdout", "stderr", 9),
        )
        with self.assertRaisesRegex(Exception, "failed 9 stdout stderr"):
            self.sandbox.runCmd(["command"])
        self.client.api.exec_inspect.return_value = {"ExitCode": None}
        with self.assertRaisesRegex(RuntimeError, "no exit status"):
            self.sandbox.runCmd(["command"], ignore_rc=True)

    def test_invalid_output_options_rejected_before_docker_exec(self):
        for options in (
            {"logfile": io.BytesIO(), "capture": True},
            {"shell": True},
        ):
            with self.subTest(options=options), self.assertRaises(Exception):
                self.sandbox.runCmd(["command"], **options)
        self.client.api.exec_create.assert_not_called()

    def test_string_and_list_file_copy_tar_names_and_contents(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory, "source with spaces")
            source.write_bytes(b"file payload")
            archives = []

            def receive(destination, data):
                with tarfile.open(fileobj=data, mode="r:") as archive:
                    archives.append(
                        (
                            destination,
                            archive.getnames(),
                            archive.extractfile(archive.getnames()[0]).read(),
                        )
                    )
                return True

            self.container.put_archive.side_effect = receive
            self.sandbox.putFiles(str(source), "/etc/renamed.conf")
            self.sandbox.putFiles([str(source)], "/sources")
            self.assertEqual(
                archives,
                [
                    ("/etc", ["renamed.conf"], b"file payload"),
                    ("/sources", [source.name], b"file payload"),
                ],
            )
            self.container.put_archive.side_effect = None
            self.container.put_archive.return_value = False
            with self.assertRaisesRegex(Exception, "failed to copy"):
                self.sandbox.putFiles(str(source), "/etc/failure")
            with self.assertRaisesRegex(Exception, "not an absolute path"):
                self.sandbox.putFiles(str(source), "relative")

    def test_destroy_closes_client_and_is_idempotent(self):
        self.sandbox.destroy()
        self.sandbox.destroy()
        self.container.remove.assert_called_once_with(force=True)
        self.client.close.assert_called_once_with()
        self.assertIsNone(self.sandbox.container)
        self.assertIsNone(self.sandbox.dockerClient)


if __name__ == "__main__":
    unittest.main()
