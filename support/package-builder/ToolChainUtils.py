#!/usr/bin/env python3

import RepoUtil

from constants import constants
from Logger import Logger
from SpecData import SPECS
from TDNFSandbox import TDNF


class ToolChainUtils(object):
    def __init__(
        self, buildStage, buildMode, logName=None, logPath=None, cmdlog=lambda cmd: None
    ):
        self.buildStage = buildStage
        self.buildMode = buildMode
        if not logName:
            logName = "ToolchainUtils"
        if not logPath:
            logPath = constants.logPath
        self.cmdlog = cmdlog
        self.logName = logName
        self.logPath = logPath
        self.logger = Logger.getLogger(logName, logPath, constants.logLevel)

    def getListDependentPackages(self, package, version):
        listBuildRequiresPkg = SPECS.getData(
            constants.buildArch
        ).getBuildRequiresForPackage(package, version)
        listBuildRequiresPkg.extend(
            SPECS.getData(constants.buildArch).getCheckBuildRequiresForPackage(
                package, version
            )
        )
        return listBuildRequiresPkg

    def installToolchainRPMS(
        self,
        chroot,
        packageName=None,
        packageVersion=None,
        tdnf=None,
    ):
        """Install toolchain inputs into a build root upgraded by the caller."""
        self.logger.debug("Installing toolchain RPMS ...")
        rpmFiles = []
        # Install the base toolchain by name. PackageBuilder reapplies versioned
        # ordinary BuildRequires via _enforceStrictDependencies() before building.
        packages = ["coreutils-selinux" if package == "coreutils" else package
                    for package in constants.listToolChainRPMsToInstall]
        packages.append("build-essential")

        repoArgs = RepoUtil.getRepoArgs(self.buildStage, self.buildMode)
        ownTDNF = tdnf is None
        if ownTDNF:
            tdnf = TDNF(installRoot=chroot.getRootPath(), logger=self.logger)
        try:
            subCmd = ["install", "-y", "--setopt=tsflags=nodocs"] + packages
            response = tdnf.run(
                args=subCmd + repoArgs,
                errMsg="Unable to install rpms",
            )
            self.logger.debug(
                f"Successfully installed default toolchain RPMS in sandbox {chroot.getRootPath()} {rpmFiles}"
            )
            if packageName:
                strictBRs = SPECS.getData(
                    constants.buildArch
                ).getStrictBRsForPkg(packageName, packageVersion)
                if strictBRs:
                    missingBRs = self._findMissingFromRepo(
                        tdnf, strictBRs, repoArgs
                    )
                    if missingBRs:
                        self._reinstallIfVersionMismatch(tdnf, missingBRs)
                self._installExtraToolchainRPMS(
                    tdnf, packageName, packageVersion
                )
                self._installExtraToolchainRPMS(
                    tdnf, packageName, packageVersion, sansSnapshot=True
                )

            if ownTDNF:
                response = tdnf.run(
                    args=["list", "--installed", "--disablerepo=*", "-j"],
                    errMsg="Listing installed RPMs",
                )
                rpmFiles = tdnf.processInstalled(response)
        except Exception as e:
            raise Exception(f"Failed installing/processing rpmFiles {e} while building {packageName}")
        finally:
            if ownTDNF:
                tdnf.clean()

        return rpmFiles

    def _installExtraToolchainRPMS(self, tdnf, packageName, packageVersion, sansSnapshot=False):
        if sansSnapshot:
            listOfToolChainPkgs = SPECS.getData(
                constants.buildArch
            ).getExtraBuildRequiresSansSnapshotForPackage(packageName, packageVersion)
            label = " (sans snapshot)"
            errMsg = "Extra BuildRequires (sans snapshot) RPM installation failed"
            repoName = "packages"
        else:
            listOfToolChainPkgs = SPECS.getData(
                constants.buildArch
            ).getExtraBuildRequiresForPackage(packageName, packageVersion)
            label = ""
            errMsg = "Extra BuildRequires RPM installation failed"
            repoName = "packages-snapshot"

        if not listOfToolChainPkgs:
            return []
        if sansSnapshot:
            tdnf.createPackagesRepoFile()

        self.logger.debug(
            f"Installing package specific toolchain RPMs{label} for {packageName}: "
            + str(listOfToolChainPkgs)
        )

        repoArgs = [
            f"--releasever={constants.releaseVersionToConsume}",
            "--disablerepo=*",
            f"--enablerepo={repoName}",
        ]

        if sansSnapshot:
            # A sans-snapshot BuildRequires names a package deliberately kept
            # outside the dependency graph: linux-fips-canister is a subpackage
            # of linux.spec (%package fips-canister), so a plain BuildRequires
            # would be a self-cycle. Resolving it from the live published repo
            # is what breaks that cycle, and for a kernel the published repo
            # covers, that is the whole answer.
            #
            # It is not the whole answer for a kernel it does NOT cover. No
            # canister is published at every kernel level, so a kernel newer
            # than the last published canister can only link a canister built
            # locally in an earlier phase. That canister lands in
            # stage/RPMS, which IS the "local" repo: a read-only bind mount at
            # priority 10. It was reachable all along; only --disablerepo=*
            # kept it out.
            #
            # Inert on a normal build: no locally built canister exists there,
            # so tdnf falls through to the published repo and nothing changes.
            repoArgs += [RepoUtil.REPO_LOCAL]

        subCmd = ["install", "-y", "--nogpgcheck", "--setopt=tsflags=nodocs"]

        if sansSnapshot:
            tdnf.run(args=subCmd + listOfToolChainPkgs + repoArgs, errMsg=errMsg)
        else:
            # Only install from snapshot what is actually there; fall back to packages for the rest
            missingFromSnapshot = self._findMissingFromRepo(tdnf, listOfToolChainPkgs, repoArgs)
            missingSet = set(missingFromSnapshot)
            pkgsInSnapshot = [p for p in listOfToolChainPkgs if p not in missingSet]
            if pkgsInSnapshot:
                tdnf.run(args=subCmd + pkgsInSnapshot + repoArgs, errMsg=errMsg)
            strictExtraBRs = SPECS.getData(
                constants.buildArch
            ).getStrictExtraBRsForPackage(packageName, packageVersion)
            # strict ExtraBRs installed from snapshot + packages missing from snapshot
            strictInSnapshot = [p for p in strictExtraBRs if p not in missingSet]
            toReinstall = missingFromSnapshot + strictInSnapshot
            if toReinstall:
                self._reinstallIfVersionMismatch(tdnf, toReinstall)

    def _findMissingFromRepo(self, tdnf, packages, repoArgs):
        missing = []
        for pkg in packages:
            try:
                out = tdnf.run(
                    args=["repoquery", pkg] + repoArgs,
                    errMsg=f"Checking availability of {pkg}",
                )
                if not out or pkg.split()[0] not in out:
                    missing.append(pkg)
            except Exception as e:
                self.logger.debug(
                    f"Package {pkg} not available locally, will try packages repo: {e}"
                )
                missing.append(pkg)
        return missing

    def _reinstallIfVersionMismatch(self, tdnf, packages):
        self.logger.debug(f"Reinstalling rpms: {packages}")
        subCmd = [
            "install", "-y", "--nogpgcheck", "--setopt=tsflags=nodocs",
            "--setopt=reposdir=/etc/yum.repos.d",
        ] + packages
        tdnf.createPackagesRepoFile()
        tdnf.run(
            args=subCmd + RepoUtil.getPackagesRepoArgs(),
            errMsg="Unable to install desired version of BRs/ExtraBRs",
        )
