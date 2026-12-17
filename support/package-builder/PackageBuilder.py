#!/usr/bin/env python3

import os
import shutil
import RepoUtil

from CommandUtils import CommandUtils
from constants import BuildStage, constants
from Logger import Logger
from PackageUtils import PackageUtils
from Sandbox import init_sandbox
from SourceConfigData import SOURCES
from SpecData import SPECS
from SRP import SRP
from StringUtils import StringUtils
from TDNFSandbox import TDNF
from ToolChainUtils import ToolChainUtils


class PackageBuilder(object):
    def __init__(self, pkg, mapPackageToCycles, sandboxType, buildStage, buildMode):
        # will be initialized in buildPackageFunction()
        self.package, self.version = StringUtils.splitPackageNameAndVersion(pkg)
        self.buildStage = buildStage
        self.buildMode = buildMode
        self.mapPackageToCycles = mapPackageToCycles
        self.logName = f"build-{pkg}"
        self.logPath = os.path.join(constants.logPath, pkg)

        shutil.rmtree(self.logPath, ignore_errors=True)
        os.makedirs(self.logPath, exist_ok=True)
        self.logger = Logger.getLogger(self.logName, self.logPath, constants.logLevel)
        self.srp = SRP(pkg, self.logger)

        self.sandbox = init_sandbox(
            name=pkg,
            sandboxType=sandboxType,
            optionalMounts={
                "bindsrw": [
                    [
                        f"{constants.logPath}/{pkg}",
                        f"{constants.topDirPath}/LOGS/{pkg}",
                    ]
                ],
            },
            logger=self.logger,
            cmdAudit=self.srpLogCommand,
        )

    def build(self, doneList):
        # do not build if RPM is already built
        if not constants.rpmCheck:
            if self._checkIfPackageIsAlreadyBuilt(self.package, self.version, doneList):
                return

        try:
            self._buildPackage(doneList)
        except Exception as e:
            # TODO: self.logger might be None
            self.logger.exception(e)
            raise e

    def _buildPackage(self, doneList):
        listRPMFiles = []
        listSRPMFiles = []
        try:
            self.srp.initialize()
            network_required = SPECS.getData().isNetworkRequired(self.package, self.version)
            self.sandbox.create(network_required=network_required)

            tUtils = ToolChainUtils(
                self.buildStage,
                self.buildMode,
                self.logName,
                self.logPath,
                self.srpLogCommand,
            )
            # Reuse one package-manager container for all installation steps.
            tdnf = TDNF(installRoot=self.sandbox.getRootPath(), logger=self.logger,
                        cmdlog=self.srpLogCommand)
            try:
                # Upgrade once before installing or pinning any build inputs.
                tdnf.run(
                    args=["upgrade", "-y", "--exclude=photon-release"]
                    + RepoUtil.getRepoArgs(self.buildStage, self.buildMode),
                    errMsg="Unable to upgrade build root",
                )
                tUtils.installToolchainRPMS(
                    self.sandbox, self.package, self.version, tdnf=tdnf,
                )
                if self.package not in constants.listCoreToolChainPackages:
                    self._installDependencies(constants.buildArch, tdnf=tdnf)
                else:
                    self._enforceStrictDependencies(constants.buildArch, tdnf=tdnf)
                response = tdnf.run(
                    args=["list", "--installed", "--disablerepo=*", "-j"],
                    errMsg="Listing final build inputs",
                )
                inputRPMS = tdnf.processInstalled(response)
            finally:
                tdnf.clean()

            pkgUtils = PackageUtils(self.buildStage, self.buildMode)
            for _, v in constants.CopyToSandboxDict.items():
                pkgUtils.copyFileToSandbox(self.sandbox, v["src"], v["dest"])
            pkgUtils.adjustGCCSpecs(self.sandbox, self.package, self.version)
            listRPMFiles, listSRPMFiles = pkgUtils.buildRPMSForGivenPackage(
                self.sandbox, self.package, self.version, self.logPath
            )

            # SRP: Remove the names of generated RPMs from the list of inputRPMs.
            # There are some RPMs in outputs which by current design
            # end up as inputs causing infinite loops during report generation.
            # listRPMFiles contains sandbox-relative paths; inputRPMS contains
            # just filenames. Plain set-subtraction would never match, so compare
            # by normalised basename with the .rpm suffix stripped.
            outputs = {os.path.basename(path).removesuffix(".rpm") for path in listRPMFiles}
            inputRPMS = [rpm for rpm in inputRPMS
                         if os.path.basename(rpm).removesuffix(".rpm") not in outputs]
            self.srp.addInputRPMS(inputRPMS)

            # SRP: Add input sources only after pkgUtils.buildRPMSForGivenPackage() as it
            # also fetches any missing ones.
            if self.srp.isEnabled():
                specDir = os.path.dirname(
                    SPECS.getData().getSpecFile(self.package, self.version)
                )
                if not os.path.isdir(specDir):
                    raise Exception(
                        f"ERROR: {self.package}-{self.version}, '{specDir}' does not exist ..."
                    )

                sourceData = SOURCES(specDir).getData()
                for source in SPECS.getData().getSources(self.package, self.version):
                    checksum = sourceData.getChecksum(source)
                    # If checksum present - report this source tarball.
                    if checksum:
                        self.srp.addInputSource(source, checksum)

            self.srp.addObservation(self.sandbox.getObservation())
            self.srp.addOutputRPMS(listRPMFiles + listSRPMFiles)
            # Finalize SRP before publishing or destroying the sandbox: at this
            # point all build inputs, sources, and observations are captured.
            # sandbox.destroy() must not append commands to the closed provenance
            # action, so cmdAudit is silenced below before calling it.
            self.srp.finalize()
            if not constants.rpmCheck:
                RepoUtil.signAndMoveRPMsToRepo(
                    self.sandbox.getRootPath(), listRPMFiles, listSRPMFiles,
                )
            # Once publication commits, cleanup must not turn a valid package
            # into a reported build failure with already-published artifacts.
            # The provenance action is closed; cleanup must not append commands
            # to that finalized action.
            self.sandbox.cmdAudit = lambda cmd, env: None
            try:
                self.sandbox.destroy()
            except Exception:
                self.logger.exception("Package published, but sandbox cleanup failed")
            self.logger.debug(
                f"Successfully built the package: {self.package}-{self.version}"
            )
        except Exception as e:
            self.logger.error(
                f"Failed while building package: {self.package}-{self.version}"
            )
            self.logger.error(
                f"Sandbox: {self.sandbox.name} not deleted for debugging."
            )
            logFileName = f"{self.logPath}/{self.package}.log"
            try:
                CommandUtils.runCmd(
                    ["tail", "-n", "100", logFileName],
                    ignore_rc=True,
                    logfn=self.logger.info,
                )
            except Exception:
                self.logger.exception("Unable to read the build log")
            self.logger.exception(e)
            raise

    def _installDependencies(self, arch, tdnf=None):
        listDependentPackages = self._findBuildTimeRequiredPackages(arch)
        if constants.rpmCheck:
            listDependentPackages = list(set(
                listDependentPackages + self._findBuildTimeCheckRequiredPackages()
            ))

        # PackageUtils should be initialized here - as per arch basis
        # Do not move it to __init__
        pkgUtils = PackageUtils(self.buildStage, self.buildMode)

        if listDependentPackages:
            self.logger.debug(
                f"Installing the build time dependent packages for {arch} {self.package} ..."
            )
            for pkg in listDependentPackages:
                pkgName, pkgVer = StringUtils.splitPackageNameAndVersion(pkg)
                if self.buildStage is not BuildStage.CORE_TOOLCHAIN:
                    pkgName = f"{pkgName}-{pkgVer}"
                pkgUtils.prepRPMforInstall(pkgName)

            pkgUtils.installRPMSInOneShot(self.sandbox, arch, tdnf=tdnf)

            self.logger.debug(f"Finished installing the build dependencies for {arch}")

        self._enforceStrictDependencies(arch, tdnf=tdnf)

    def _enforceStrictDependencies(self, arch, tdnf=None):
        """Enforce versioned BuildRequires after all ordinary installs.

        StrictBRs are ordinary BuildRequires with a comparison operator, not a
        separate spec tag. The first pass uses stage-specific repositories and
        locally resolved versions (names only during core-toolchain bootstrap).
        A pin such as ``python3-libs = 3.11.1-1.ph5`` may be available only in
        the full packages repository, which is enabled for this fallback pass.
        ExtraBuildRequiresSansSnapshot must use that repository without the
        snapshot. Combining these into the first transaction would change the
        repository policy for every dependency. Enforce them last so later
        ordinary installs cannot undo pins established during toolchain setup.
        """
        strictBuildDeps = self.getStrictBRs() + self.getStrictExtraBRs()
        if strictBuildDeps:
            self._reinstallIfVersionMismatch(strictBuildDeps, tdnf=tdnf)
        # Regular dependency installation may upgrade a package pinned by a
        # sans-snapshot requirement. Enforce those constraints last as well.
        sansSnapshot = SPECS.getData(arch).getExtraBuildRequiresSansSnapshotForPackage(
            self.package, self.version
        )
        if sansSnapshot:
            # As in _reinstallIfVersionMismatch(), borrow the caller's TDNF;
            # only the helper that creates an instance cleans it up.
            ownTDNF = tdnf is None
            if ownTDNF:
                tdnf = TDNF(installRoot=self.sandbox.getRootPath(), logger=self.logger)
            try:
                tUtils = ToolChainUtils(
                    self.buildStage, self.buildMode, self.logName, self.logPath,
                )
                tUtils._installExtraToolchainRPMS(
                    tdnf, self.package, self.version, sansSnapshot=True,
                )
            finally:
                if ownTDNF:
                    tdnf.clean()

    def getStrictBRs(self):
        arch = constants.buildArch
        listofBRPkgs = SPECS.getData(arch).getStrictBRsForPkg(self.package, self.version)
        if not listofBRPkgs:
            return []

        self.logger.debug(f"Package {self.package} has strict BuildRequires, checking further ...")
        return listofBRPkgs

    def getStrictExtraBRs(self):
        arch = constants.buildArch
        listOfExtraBRPkgs = SPECS.getData(
            arch
        ).getStrictExtraBRsForPackage(self.package, self.version)
        if not listOfExtraBRPkgs:
            return []

        self.logger.debug(f"Package {self.package} has ExtraBuildRequires, checking further ...")
        return listOfExtraBRPkgs

    def _reinstallIfVersionMismatch(self, packages, tdnf=None):
        tUtils = ToolChainUtils(self.buildStage, self.buildMode, self.logName, self.logPath)
        ownTDNF = tdnf is None
        if ownTDNF:
            tdnf = TDNF(installRoot=self.sandbox.getRootPath(), logger=self.logger)
        try:
            tUtils._reinstallIfVersionMismatch(tdnf, packages)
        finally:
            if ownTDNF:
                tdnf.clean()

    def srpLogCommand(self, cmd, env={}):
        self.srp.addCommand(cmd, env)

    def _checkIfPackageIsAlreadyBuilt(self, package, version, doneList):
        basePkg = SPECS.getData().getSpecNameForVersion(package, version) + f"-{version}"
        return basePkg in doneList

    def _findBuildTimeRequiredPackages(self, arch):
        deps = SPECS.getData(arch).getBuildRequiresForPackage(
            self.package, self.version
        )

        return deps

    def _findBuildTimeCheckRequiredPackages(self):
        return SPECS.getData().getCheckBuildRequiresForPackage(
            self.package, self.version
        )
