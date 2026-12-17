#!/usr/bin/env python3

# This utility helps manage packages in a chroot dir using another sandbox
# Lets say linux-x.y.z is the sandbox into which we want to install BuildRequires packages
# We can use nspawn -D <photon 5 base image extract> --bind <chroot-linux-x.y.z>:/mnt/baseroot tdnf install -y <packages> --installroot=/mnt/baseroot

import os
import time
import shutil
import tempfile
import fcntl
import sys
from contextlib import ExitStack

from CommandUtils import CommandUtils
from constants import BuildMode, BuildStage, constants
from signing import signFile

cmdUtils = CommandUtils()


cpu_count = os.cpu_count() or 1
ncpus = max(1, cpu_count // 2)


class RepoLock:
    def __init__(self, lockFileDir, shared=False, logger=None):
        self.lockFileDir = lockFileDir
        self.lock_path = os.path.join(lockFileDir, ".createrepo.lock")
        self.lock_fd = None
        self.shared = shared
        self.logger = logger

    def acquire(self):
        fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT, 0o644)
        self.lock_fd = None
        try:
            self.lock_fd = os.fdopen(fd, "r+")
            started = time.monotonic()
            fcntl.flock(self.lock_fd, fcntl.LOCK_SH if self.shared else fcntl.LOCK_EX)
            if self.logger:
                self.logger.debug(f"Repository lock wait: {time.monotonic() - started:.3f}s")
        except Exception:
            if self.lock_fd is not None:
                try:
                    self.lock_fd.close()
                except OSError:
                    pass
                self.lock_fd = None
            else:
                try:
                    os.close(fd)
                except OSError:
                    pass
            raise

    def release(self):
        if self.lock_fd:
            fcntl.flock(self.lock_fd, fcntl.LOCK_UN)
            self.lock_fd.close()
            self.lock_fd = None

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.release()


# This function should be called holding repo lock
def updateRepoData(rebuild=False):
    repoPath = constants.rpmPath
    cmd = [
        "createrepo_c",
        "--update",
        f"--workers={ncpus}",
        "--skip-stat",
        "--no-database",
        "--general-compress-type=gz",
        repoPath,
    ]

    if rebuild:
        cmd.remove("--skip-stat")

    out, err, rc = cmdUtils.runCmd(cmd, capture=True, timeout=600, ignore_rc=True)
    if rc:
        print(out, file=sys.stderr)
        print(err, file=sys.stderr)
        raise RuntimeError(f"createrepo_c failed with exit status {rc}")


def signAndMoveRPMsToRepo(sandboxPath, listRPMFiles, listSRPMFiles):
    # Keep originals in the sandbox until commit. Temporary files and backups
    # live on each destination filesystem so rename remains atomic. They do not
    # end in .rpm, so concurrent metadata generation cannot discover them.
    with ExitStack() as stack:
        artifacts = []
        for paths, sourceRPM in ((listRPMFiles, False), (listSRPMFiles, True)):
            for path in paths:
                filename = os.path.basename(path)
                arch = filename.rsplit(".", 2)[-2]
                targetDir = (constants.sourceRpmPath if sourceRPM else
                             os.path.join(constants.rpmPath, arch))
                os.makedirs(targetDir, exist_ok=True)
                staging = stack.enter_context(tempfile.TemporaryDirectory(
                    prefix=".publish-", dir=targetDir,
                ))
                staged = os.path.join(staging, "artifact")
                shutil.copy2(os.path.join(sandboxPath, path.lstrip("/")), staged)
                signFile(staged)
                artifacts.append((staged, os.path.join(targetDir, filename),
                                  os.path.join(staging, "backup")))

        with RepoLock(constants.stagePath):
            metadataPath = os.path.join(constants.rpmPath, "repodata")
            metadataBackup = None
            if listRPMFiles and os.path.isdir(metadataPath):
                backupDir = stack.enter_context(tempfile.TemporaryDirectory(
                    prefix=".metadata-", dir=constants.rpmPath,
                ))
                metadataBackup = os.path.join(backupDir, "repodata")
                # createrepo replaces metadata rather than modifying it in
                # place. Hard links retain rollback data without copying its
                # contents under the lock. Keep this snapshot: a failed final
                # rename or a timeout can leave repodata missing or replaced.
                shutil.copytree(metadataPath, metadataBackup, copy_function=os.link)
            committed = []
            try:
                for staged, destination, backup in artifacts:
                    existed = os.path.exists(destination)
                    if existed:
                        os.replace(destination, backup)
                    committed.append((destination, backup, existed))
                    os.replace(staged, destination)
                if listRPMFiles:
                    updateRepoData(rebuild=any(existed for _, _, existed in committed))
            except BaseException:
                for destination, backup, existed in reversed(committed):
                    if existed:
                        os.replace(backup, destination)
                    elif os.path.exists(destination):
                        os.remove(destination)
                if listRPMFiles:
                    # Restore the previous generation even when createrepo
                    # itself is unavailable or repeatedly fails.
                    if os.path.isdir(metadataPath):
                        shutil.rmtree(metadataPath)
                    if metadataBackup is not None:
                        os.replace(metadataBackup, metadataPath)
                raise


REPO_LOCAL = "--enablerepo=local"
REPO_PACKAGES = "--enablerepo=packages-snapshot"
REPO_BOOTSTRAP = "--enablerepo=bootstrap"

# Using packages repo is allowed only during toolchain builds
STAGE_REPOS = {
    BuildStage.PACKAGES: [REPO_LOCAL],
    BuildStage.CORE_TOOLCHAIN: [REPO_PACKAGES, REPO_LOCAL],
    BuildStage.TOOLCHAIN: [REPO_LOCAL, REPO_PACKAGES],
}


def getPackageRepoBaseurl():
    return "file:///packages" if constants.packageRepoPath else constants.packageRepoURL


def getRepoArgs(buildStage, buildMode):
    repoArgs = ["--disablerepo=*"]

    if constants.rpmCheck:
        repoArgs += [REPO_LOCAL, REPO_PACKAGES]
        return repoArgs

    repos = STAGE_REPOS.get(buildStage)
    if not repos:
        raise Exception(f"ERROR: invalid build stage {buildStage.value}")

    repoArgs += repos

    if buildMode == BuildMode.BOOTSTRAP:
        repoArgs += [REPO_BOOTSTRAP]

    return repoArgs


# Keep all repos enabled here and try to resolve
# Priority of packages is the following order:
# local, packages-snapshot, packages
def getPackagesRepoArgs():
    repoArgs = ["--disablerepo=*", REPO_LOCAL, REPO_PACKAGES]
    repoArgs += ["--enablerepo=packages"]
    return repoArgs
