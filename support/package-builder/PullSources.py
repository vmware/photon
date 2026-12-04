#!/usr/bin/env python3

import os
import hashlib
import requests
import tempfile
import fcntl

from CommandUtils import CommandUtils


"""
TODO: need to remove sha1sum support from here in future
All the spec files are using sha1sum currently
Eventually it will be replaced with sha512 because of enforcement
in spec-checker
"""


def isFileHashOkay(filepath, checksum):
    csum = hashlib.sha512()
    chash = checksum

    with open(filepath, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            csum.update(block)

    return csum.hexdigest() == chash


def get(package, source, checksum, sourcesPath, URLs, logger):
    os.makedirs(sourcesPath, exist_ok=True)
    destfile = os.path.join(sourcesPath, source)
    # Multiple worker threads building different packages may try to fetch the
    # same source concurrently. An exclusive per-file flock serialises the
    # check-and-replace so only one downloader runs; the rest reuse the
    # validated result. The lock file must remain at a stable inode.
    with open(f"{destfile}.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _getLocked(package, source, checksum, sourcesPath, URLs, logger)


def _getLocked(package, source, checksum, sourcesPath, URLs, logger):
    destfile = os.path.join(sourcesPath, source)
    sourcePath = ([destfile] if os.path.isfile(destfile)
                  else CommandUtils.findFile(source, sourcesPath))

    if sourcePath:
        if len(sourcePath) > 1:
            raise Exception(
                f"Multiple sources found for source: {source}\n"
                f"{','.join(sourcePath)}\nUnable to determine one."
            )
        if isFileHashOkay(sourcePath[0], checksum):
            # Use file from sourcesPath
            return sourcePath[0]
        logger.info(f"Checksum of {sourcePath[0]} does not match.")
        # Repair an existing nested cache entry in place as well.
        destfile = sourcePath[0]
    for baseurl in URLs:
        # From URL: https://packages.broadcom.com/photon/photon_sources/1.0/<filename>
        url = f"{baseurl}/{source}"
        logger.debug(f"Downloading: {url}")
        try:
            return downloadFile(url, destfile, checksum)
        except requests.exceptions.HTTPError as e:
            logger.exception(e)
            # on any HTTP errors - try next config
            continue
        except Exception as e:
            logger.exception(e)
    raise Exception(f"Missing source: {source}")


def downloadFile(url, destfile, checksum=None):
    # We need to provide atomicity for file downloads. That is,
    # the file should be visible in its canonical location only
    # when the download is complete. To achieve that, first
    # download to a temporary location (on the same filesystem)
    # and then rename it to the final destination filename.

    temp_file = None
    try:
        with requests.get(url, stream=True, timeout=(30, 120)) as response:
            response.raise_for_status()
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=os.path.dirname(destfile) or ".",
                prefix=".download-", delete=False,
            ) as handle:
                temp_file = handle.name
                digest = hashlib.sha512()
                for block in response.iter_content(1024 * 1024):
                    if block:
                        handle.write(block)
                        digest.update(block)
        if checksum is not None and digest.hexdigest() != checksum:
            raise ValueError(f"Invalid checksum for {url}")
        os.chmod(temp_file, 0o644)
        os.replace(temp_file, destfile)
        return destfile
    finally:
        if temp_file is not None and os.path.exists(temp_file):
            os.remove(temp_file)
