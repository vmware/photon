#!/usr/bin/env python3

import re

from functools import total_ordering


def split_evr(evr):
    """
    Splits EVR string into (epoch, version, release).
    """
    if ":" in evr:
        epoch, rest = evr.split(":", 1)
    else:
        epoch = "0"
        rest = evr
    if "-" in rest:
        version, release = rest.rsplit("-", 1)
    else:
        version, release = rest, ""
    return epoch, version, release


def rpmvercmp_part(a, b):
    """Compare RPM version/release parts, including tilde and caret ordering.

    RPM recognizes only ASCII letters and digits. Other separators are ignored,
    except ``~`` (prerelease) and ``^`` (snapshot after the base version).
    """
    if a == b:
        return 0

    pattern = r"[0-9]+|[A-Za-z]+|[~^]"
    left = iter(re.findall(pattern, a))
    right = iter(re.findall(pattern, b))
    x, y = next(left, ""), next(right, "")

    while x or y:
        if x == "~" or y == "~":
            if x != "~":
                return 1
            if y != "~":
                return -1
        elif x == "^" or y == "^":
            # A snapshot follows the base version but precedes its next segment.
            if not x:
                return -1
            if not y:
                return 1
            if x != "^":
                return 1
            if y != "^":
                return -1
        else:
            if not x or not y:
                return 1 if x else -1
            x_numeric = "0" <= x[0] <= "9"
            y_numeric = "0" <= y[0] <= "9"
            if x_numeric != y_numeric:
                return 1 if x_numeric else -1
            if x_numeric:
                # Avoid integer conversion limits for arbitrarily long versions.
                x, y = x.lstrip("0"), y.lstrip("0")
                if len(x) != len(y):
                    return 1 if len(x) > len(y) else -1
            if x != y:
                return 1 if x > y else -1

        x, y = next(left, ""), next(right, "")

    return 0


@total_ordering
class LooseVersion:
    """
    RPM-aware LooseVersion class that compares EVR (epoch:version-release).
    """

    def __init__(self, vstring):
        self.vstring = vstring
        self.epoch, self.version, self.release = split_evr(vstring)

    def __eq__(self, other):
        return (
            int(self.epoch) == int(other.epoch)
            and rpmvercmp_part(self.version, other.version) == 0
            and rpmvercmp_part(self.release, other.release) == 0
        )

    def __lt__(self, other):
        if int(self.epoch) != int(other.epoch):
            return int(self.epoch) < int(other.epoch)
        ver_cmp = rpmvercmp_part(self.version, other.version)
        if ver_cmp != 0:
            return ver_cmp < 0
        rel_cmp = rpmvercmp_part(self.release, other.release)
        return rel_cmp < 0

    def __repr__(self):
        return f"LooseVersion('{self.vstring}')"


if __name__ == "__main__":
    versions = [
        "1:1.2.3-1",
        "0:1.2.3-2",
        "1.2.3-1",
        "1:1.2.4-0",
        "2:1.0-1",
        "1.0-1",
        "1.0a-2",
        "1.10.a-2",
    ]
    sorted_versions = sorted(LooseVersion(v) for v in versions)
    for v in sorted_versions:
        print(v)

    x = "1.26.2-4.ph5"
    y = "1:1.26.2-4.ph5"
    assert not LooseVersion(x) > LooseVersion(y)
    assert not LooseVersion(x) == LooseVersion(y)
    assert LooseVersion(x) < LooseVersion(y)
