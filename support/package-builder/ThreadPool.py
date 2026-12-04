#!/usr/bin/env python3

import WorkerThread
import threading


class ThreadPool(object):

    mapWorkerThreads = {}
    activeWorkerThreads = []
    inactiveWorkerThreads = []
    mapPackageToCycle = {}
    pkgBuildType = "chroot"
    logger = None
    statusEvent = None
    # Guards concurrent modifications to activeWorkerThreads and inactiveWorkerThreads.
    lock = threading.Lock()

    @staticmethod
    def clear():
        ThreadPool.mapWorkerThreads.clear()
        ThreadPool.activeWorkerThreads = []
        ThreadPool.inactiveWorkerThreads = []

    @staticmethod
    def addWorkerThread(workerThreadName):
        workerThread = WorkerThread.WorkerThread(
            ThreadPool.statusEvent,
            workerThreadName,
            ThreadPool.mapPackageToCycle,
            ThreadPool.logger,
            ThreadPool.pkgBuildType,
        )
        ThreadPool.mapWorkerThreads[workerThreadName] = workerThread

    @staticmethod
    def makeWorkerThreadActive(threadName):
        with ThreadPool.lock:
            if threadName in ThreadPool.inactiveWorkerThreads:
                ThreadPool.inactiveWorkerThreads.remove(threadName)
            if threadName not in ThreadPool.activeWorkerThreads:
                ThreadPool.activeWorkerThreads.append(threadName)

    @staticmethod
    def makeWorkerThreadInActive(threadName):
        with ThreadPool.lock:
            if threadName in ThreadPool.activeWorkerThreads:
                ThreadPool.activeWorkerThreads.remove(threadName)
            if threadName not in ThreadPool.inactiveWorkerThreads:
                ThreadPool.inactiveWorkerThreads.append(threadName)

    @staticmethod
    def startWorkerThread(threadName):
        ThreadPool.mapWorkerThreads[threadName].start()

    @staticmethod
    def join_all():
        for p in ThreadPool.mapWorkerThreads.values():
            p.join()
