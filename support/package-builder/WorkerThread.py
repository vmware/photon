#!/usr/bin/env python3

import threading
import time

import Scheduler
import ThreadPool
from PackageBuilder import PackageBuilder


class WorkerThread(threading.Thread):
    def __init__(self, event, name, mapPackageToCycle, logger, pkgBuildType):
        threading.Thread.__init__(self)
        self.statusEvent = event
        self.name = name
        self.mapPackageToCycle = mapPackageToCycle
        self.logger = logger
        self.pkgBuildType = pkgBuildType

    def run(self):
        ThreadPool.ThreadPool.makeWorkerThreadActive(self.name)
        self.logger.debug(f"Thread {self.name} is starting now")
        pkg = None
        try:
            while True:
                pkg = None
                pkg, buildStage, buildMode = Scheduler.Scheduler.getNextPackageToBuild(wait=True)
                if not pkg:
                    break
                doneList = Scheduler.Scheduler.getDoneList()
                pkgBuilder = PackageBuilder(
                    pkg, self.mapPackageToCycle, self.pkgBuildType, buildStage, buildMode
                )
                start = time.monotonic()
                pkgBuilder.build(doneList)
                elapsed = time.monotonic() - start
                Scheduler.Scheduler.notifyPackageBuildCompleted(pkg, elapsed)
        except BaseException as e:
            self.logger.exception(e)
            Scheduler.Scheduler.notifyWorkerFailed(self.name, pkg)
        finally:
            ThreadPool.ThreadPool.makeWorkerThreadInActive(self.name)
            self.logger.debug(f"Thread {self.name} is going to rest")
