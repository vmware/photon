#!/usr/bin/env python3

import os
import threading
from concurrent.futures import Future
import PullSources
import RepoUtil

from CommandUtils import CommandUtils
from constants import constants
from Logger import Logger
from SourceConfigData import SOURCES
from SpecData import SPECS
from TDNFSandbox import TDNF


class PackageUtils(object):
    def __init__(self, buildStage, buildMode):
        self.buildStage = buildStage
        self.buildMode = buildMode
        logName = "PackageUtils"
        logPath = constants.logPath
        self.scriptDir = os.path.dirname(__file__)
        self.logName = logName
        self.logPath = logPath
        self.logger = Logger.getLogger(logName, logPath, constants.logLevel)
        self.rpmBinary = "rpm"

        self.rpmbuildBinary = "rpmbuild"
        self.rpmbuildBuildallOptions = ["--clean"]

        if constants.buildSrcRpm:
            self.rpmbuildBuildallOptions = ["-ba"] + self.rpmbuildBuildallOptions
        else:
            self.rpmbuildBuildallOptions = ["-bb"] + self.rpmbuildBuildallOptions

        self.rpmbuildNocheckOptions = ["--nocheck"]
        self.rpmbuildCheckOptions = ["-bi", "--clean"]
        self.queryRpmPackageOptions = ["-qa"]
        self.forceRpmPackageOptions = ["--force"]
        self.replaceRpmPackageOptions = ["--replacepkgs"]
        self.packagesToInstallInAOneShot = []
        self.logfnvalue = None
        self.sourceConfigs = {}

    def prepRPMforInstall(self, package):
        if package.startswith("coreutils") and "selinux" not in package:
            package = "coreutils-selinux"
        self.packagesToInstallInAOneShot.append(package)

    def installRPMSInOneShot(self, sandbox, arch, tdnf=None):
        """Install prepared dependencies; the caller owns build-root upgrades."""
        repoArgs = RepoUtil.getRepoArgs(self.buildStage, self.buildMode)
        if len(self.packagesToInstallInAOneShot):
            self.logger.debug(f"Installing rpms: {self.packagesToInstallInAOneShot}")
            ownTDNF = tdnf is None
            if ownTDNF:
                tdnf = TDNF(installRoot=sandbox.getRootPath(), logger=self.logger)
            try:
                subCmd = ["install", "-y", "--setopt=tsflags=nodocs"] + self.packagesToInstallInAOneShot
                tdnf.run(
                    args=subCmd + repoArgs,
                    errMsg="Unable to install rpms",
                )
            except BaseException:
                if ownTDNF:
                    try:
                        tdnf.clean()
                    except BaseException:
                        # Preserve the transaction failure while reporting cleanup trouble.
                        self.logger.exception("TDNF cleanup failed after dependency transaction failed")
                raise
            else:
                if ownTDNF:
                    tdnf.clean()

    def buildRPMSForGivenPackage(self, sandbox, package, version, destLogPath):
        self.logger.info(f"Building package: {package}-{version}")

        listSourcesFiles = SPECS.getData().getSources(package, version)
        listPatchFiles = SPECS.getData().getPatches(package, version)
        specFile = SPECS.getData().getSpecFile(package, version)
        specName = os.path.basename(specFile)
        sourcePath = os.path.join(constants.topDirPath, "SOURCES")
        sandboxSpecPath = os.path.join(constants.topDirPath, "SPECS", specName)
        if (
            constants.rpmCheck
            and SPECS.getData().isCheckAvailable(package, version)
        ):
            logFilePath = os.path.join(destLogPath, f"{package}-test.log")
        else:
            logFilePath = os.path.join(destLogPath, f"{package}.log")
        sandbox.putFiles(specFile, sandboxSpecPath)

        sources_urls, macros = self._getAdditionalBuildOptions(package)
        self.logger.debug(f"Extra macros for {package}: {macros}")
        self.logger.debug(f"Extra source URLs for {package}: {sources_urls}")
        constants.setExtraSourcesURLs(package, sources_urls)

        self._copySources(sandbox, listSourcesFiles, package, version, sourcePath)
        self._copySources(sandbox, listPatchFiles, package, version, sourcePath)

        # Adding rpm macros
        listRPMMacros = constants.userDefinedMacros
        for macroName, value in listRPMMacros.items():
            macros.append(f"{macroName} {value}")

        listRPMFiles = []
        listSRPMFiles = []
        try:
            listRPMFiles, listSRPMFiles = self._buildRPM(
                sandbox,
                sandboxSpecPath,
                logFilePath,
                package,
                version,
                macros,
            )

            if constants.rpmCheck:
                return listRPMFiles, listSRPMFiles

            logmsg = ""
            RpmsToCheck = []
            self.logger.debug(f"Checking for debug symbols in built rpms of: {package}")
            for f in listRPMFiles:
                filename = os.path.basename(f)
                logmsg += f"{filename} "
                if "-debuginfo-" not in filename:
                    RpmsToCheck.append(f"{sandbox.getRootPath()}/{f.lstrip('/')}")

            if self.CheckForDbgSymbols(RpmsToCheck):
                raise Exception("Rpm sanity check error")

            self.logger.info(f"{package} build done - RPMs: [ {logmsg}]\n")
        except Exception as e:
            self.logger.error(f"Failed while building rpm: {package}-{version}")
            raise e

        self.logger.debug("RPM build is successful")

        return listRPMFiles, listSRPMFiles

    def CheckForDbgSymbols(self, RpmsToCheck):
        faulty_rpms = set()
        prohibited_files = []

        for rpm in RpmsToCheck:
            rpm_full_path = rpm
            cmd = [self.rpmBinary, "-qlp", rpm_full_path]
            out, _, _ = CommandUtils.runCmd(cmd, capture=True)
            for fn in CommandUtils.splitlines(out):
                if fn.startswith("/usr/lib/debug/.build-id"):
                    faulty_rpms.add(rpm_full_path)
                    prohibited_files.append(fn)

        if faulty_rpms:
            self.logger.error("Debug symbols found in following rpms:")
            self.logger.error("\n".join(faulty_rpms))
            self.logger.error("\n".join(prohibited_files))
            self.logger.error("Use 'rpm -qlp <rpm>' to know more on the issue\n")

        return bool(faulty_rpms)

    def findRPMFile(self, package, version="*", arch=None, throw=False):
        if not arch:
            arch = constants.buildArch

        if version == "*":
            version = SPECS.getData(arch).getHighestVersion(package)
        buildarch = SPECS.getData(arch).getBuildArch(package, version)
        filename = f"{package}-{version}.{buildarch}.rpm"

        fullpath = os.path.join(constants.rpmPath, buildarch, filename)
        if os.path.isfile(fullpath):
            return fullpath

        if throw:
            raise Exception(f"RPM {filename} not found")
        return None

    def findSourceRPMFile(self, package, version="*"):
        if version == "*":
            version = SPECS.getData().getHighestVersion(package)
        filename = f"{package}-{version}.src.rpm"

        fullpath = os.path.join(constants.sourceRpmPath, filename)
        if os.path.isfile(fullpath):
            return fullpath
        return None

    def findDebugRPMFile(self, package, version="*", arch=None):
        if not arch:
            arch = constants.buildArch

        if version == "*":
            version = SPECS.getData(arch).getHighestVersion(package)
        filename = f"{package}-debuginfo-{version}.{arch}.rpm"

        fullpath = os.path.join(constants.rpmPath, arch, filename)
        if os.path.isfile(fullpath):
            return fullpath
        return None

    def findInstalledRPMPackages(self, sandbox, arch):
        cmd = [self.rpmBinary] + self.queryRpmPackageOptions
        out, _, _ = sandbox.runCmd(cmd, capture=True)
        return CommandUtils.splitlines(out)

    def adjustGCCSpecs(self, sandbox, package, version):
        if constants.adjustGCCSpecScript is None:
            self.logger.warning("adjust-gcc-specs script not specified, skipping...")
            return
        opt = SPECS.getData().getSecurityHardeningOption(package, version)
        if not opt:
            opt = ""
        cmd = [constants.adjustGCCSpecScript, opt]
        try:
            sandbox.runCmd(cmd, logfn=self.logger.debug)
        except Exception as e:
            # in debugging ...
            sandbox.runCmd(
                ["ls", "-la", constants.adjustGCCSpecScript],
                logfn=self.logger.debug,
                ignore_rc=True,
            )
            sandbox.runCmd(
                ["lsof", constants.adjustGCCSpecScript],
                logfn=self.logger.debug,
                ignore_rc=True,
            )
            sandbox.runCmd(["ps", "ax"], logfn=self.logger.debug, ignore_rc=True)

            self.logger.error("Failed while adjusting gcc specs")
            self.logger.exception(e)
            raise

    def copyFileToSandbox(self, sandbox, src, dest):
        if not os.path.isfile(src):
            raise Exception(f"'{src}' is not present ...")

        if not os.path.isabs(src):
            src = os.path.join(constants.photonDir, src)

        self.logger.debug(f"Copying {src} to {dest} in sandbox {sandbox.name}")
        sandbox.putFiles(src, dest)

    def _verifyShaAndGetSourcePath(self, specDir, source, package, version):
        if specDir not in self.sourceConfigs:
            self.sourceConfigs[specDir] = SOURCES(specDir).getData()
        checksum = self.sourceConfigs[specDir].getChecksum(source)
        if checksum is not None:
            # PullSources returns the verified cache/download path directly.
            return [PullSources.get(
                package,
                source,
                checksum,
                constants.sourcePath,
                constants.getPullSourcesURLs(package),
                self.logger,
            )]

        sourcePath = CommandUtils.findFile(source, constants.sourcePath)
        if not sourcePath:
            sourcePath = CommandUtils.findFile(source, specDir)
            if not sourcePath:
                if checksum is None:
                    msg = f"No checksum found or missing source for {source}"
                else:
                    msg = f"Missing source: {source}. "
                    msg += f"Cannot find sources for package: {package}"
                self.logger.error(msg)
                raise Exception(msg)
        else:
            if checksum is None:
                msg = f"No checksum found for {source}"
                self.logger.error(msg)
                raise Exception(msg)
        if len(sourcePath) > 1:
            self.logger.error(
                f"Multiple sources found for source: {source}\n"
                + ",".join(sourcePath)
                + "\nUnable to determine one."
            )
            raise Exception("Multiple sources found")
        return sourcePath

    def _copySources(self, sandbox, listSourceFiles, package, version, destDir):
        files_to_copy = []

        specDir = os.path.dirname(SPECS.getData().getSpecFile(package, version))
        if not os.path.isdir(specDir):
            raise Exception(
                f"ERROR: {package}-{version}, '{specDir}' does not exist ..."
            )

        for source in listSourceFiles:
            sourcePath = self._verifyShaAndGetSourcePath(
                specDir, source, package, version
            )
            files_to_copy.extend(sourcePath)

        sandbox.putFiles(files_to_copy, destDir)

    def _getAdditionalBuildOptions(self, package):
        pullsources_urls = []
        macros = []
        if package in constants.buildOptions.keys():
            pkg = constants.buildOptions[package]
            pullsources_urls.extend(pkg["pullsources"])
            macros.extend(pkg["macros"])
        return pullsources_urls, macros

    def _buildRPM(self, sandbox, specFile, logFile, package, version, macros):
        make_check_na = False
        rpmBuildcmd = [self.rpmbuildBinary] + self.rpmbuildBuildallOptions

        if constants.resume_build:
            # Also skip RPM build-directory recreation to preserve the sources.
            rpmBuildcmd += ["--noprep"]

        if (
            not constants.buildDbgInfoRpm
            and package not in constants.buildDbgInfoRpmList
        ):
            rpmBuildcmd += ["-D", "debug_package %{nil}", "-D", "_enable_debug_packages 0"]

        if constants.rpmCheck:
            pr_pounds = "#" * (68 + 2 * len(package))
            self.logger.debug(pr_pounds)
            make_check_na = not SPECS.getData().isCheckAvailable(package, version)
            if make_check_na:
                self.logger.info(
                    f"\n####### {package} "
                    "MakeCheck is not available."
                    f"Skipping MakeCheck TEST for {package} #######\n"
                )
                rpmBuildcmd = [self.rpmbuildBinary, "--clean"]
            else:
                self.logger.info(
                    f"\n####### {package} "
                    "MakeCheck is available. "
                    f"Running MakeCheck TEST for {package} #######\n"
                )
                rpmBuildcmd = [self.rpmbuildBinary] + self.rpmbuildCheckOptions
            self.logger.debug(pr_pounds)
        else:
            rpmBuildcmd += self.rpmbuildNocheckOptions

        for macro in macros:
            rpmBuildcmd += ["-D", macro]

        rpmBuildcmd += [specFile]

        self.logger.debug(f"Building rpm....\n{rpmBuildcmd}")

        network_required = SPECS.getData().isNetworkRequired(package, version)
        if network_required:
            self.logger.debug(f"{package} requires network to build...")

        build_result = Future()

        def run_build():
            try:
                with open(logFile, "wb") as logfp:
                    _, _, rc = sandbox.runCmd(
                        rpmBuildcmd,
                        logfile=logfp,
                        ignore_rc=True,
                        network_required=network_required,
                    )
                if rc is None:
                    raise RuntimeError(f"No build exit status for {package}-{version}")
                build_result.set_result(rc)
            except BaseException as error:
                build_result.set_exception(error)

        build_thread = threading.Thread(target=run_build)
        build_thread.start()
        while build_thread.is_alive():
            build_thread.join(timeout=300)
            if build_thread.is_alive():
                self.logger.debug(
                    f"Build still in progress for {package}-{version}..."
                )
        build_thread.join()
        returnVal = build_result.result()

        if constants.rpmCheck:
            if make_check_na:
                constants.testLogger.info(f"\n#### {package}: N/A ####\n")
            elif not returnVal:
                constants.testLogger.info(f"\n#### {package}: PASS ####\n")
            else:
                constants.testLogger.info(f"\n#### {package}: FAIL ####\n")

        if constants.rpmCheck:
            if returnVal and constants.rpmCheckStopOnError:
                msg = f"RPM check is failed for {specFile}"
                self.logger.error(msg)
                raise Exception(msg)
            return [], []
        else:
            if returnVal:
                msg = f"Building rpm is failed {specFile}"
                self.logger.error(msg)
                raise Exception(msg)

        with open(logFile, encoding="utf-8", errors="replace") as buildLog:
            rpmsBuilt = [line[len("Wrote: "):].strip()
                         for line in buildLog if line.startswith("Wrote: ")]

        listRPMFiles = []
        listSRPMFiles = []
        for rpm in rpmsBuilt:
            if "/RPMS/" in rpm:
                listRPMFiles.append(rpm)
            elif "/SRPMS/" in rpm:
                listSRPMFiles.append(rpm)
        return listRPMFiles, listSRPMFiles
