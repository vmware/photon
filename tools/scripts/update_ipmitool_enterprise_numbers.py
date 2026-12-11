#!/usr/bin/env python3
"""Update ipmitool's locally stored IANA enterprise-numbers file.

Downloads https://www.iana.org/assignments/enterprise-numbers.txt, replaces
enterprise-numbers in the given ipmitool spec directory, bumps the spec
Release and adds a %changelog entry. Commits locally only with --commit; never pushes.

Usage:
    update_ipmitool_enterprise_numbers.py <spec-dir> [--file LOCAL_FILE]
        [--name NAME] [--email EMAIL] [--commit] [--dry-run]
"""

import argparse
import datetime
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

IANA_URL = "https://www.iana.org/assignments/enterprise-numbers.txt"
LAST_UPDATED_RE = re.compile(r"\(last updated (\d{4}-\d{2}-\d{2})\)")


def last_updated(text):
    m = LAST_UPDATED_RE.search(text[:2000])
    return m.group(1) if m else None


def git_config(key):
    r = subprocess.run(["git", "config", key], capture_output=True, text=True)
    return r.stdout.strip()


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "photon-ipmitool-auto-updater"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read().decode("utf-8")


def commit(paths, date):
    """Commit only the given files; never pushes."""
    msg = (
        f"ipmitool: update enterprise-numbers (IANA {date})\n\n"
        "  Refresh the locally stored enterprise-numbers file from\n"
        f"  {IANA_URL}\n"
        f"  (last updated {date}).\n"
    )
    cwd = paths[0].parent
    names = [p.name for p in paths]
    subprocess.run(["git", "add", "--"] + names, cwd=cwd, check=True)
    subprocess.run(["git", "commit", "-m", msg, "--"] + names, cwd=cwd, check=True)


def update_spec(spec_path, date, name, email):
    text = spec_path.read_text()

    rel = re.search(r"^(Release:\s*)(\d+(?:\.\d+)*)(%\{\?dist\}.*)$", text, re.M)
    ver = re.search(r"^Version:\s*(\S+)", text, re.M)
    if not rel or not ver or "%changelog" not in text:
        sys.exit(f"ERROR: cannot parse Version/Release/%changelog in {spec_path}")

    # Only bump the last component: 8 -> 9, 8.1 -> 8.2, 3.1.1 -> 3.1.2 (subrelease microbranches)
    *head, last = rel.group(2).split(".")
    new_rel = ".".join(head + [str(int(last) + 1)])
    text = text[:rel.start()] + f"{rel.group(1)}{new_rel}{rel.group(3)}" + text[rel.end():]

    today = datetime.date.today().strftime("%a %b %d %Y")
    entry = (
        f"* {today} {name} <{email}> {ver.group(1)}-{new_rel}\n"
        f"- Update enterprise-numbers file for IANA to {date}\n"
    )
    text = text.replace("%changelog\n", "%changelog\n" + entry, 1)
    spec_path.write_text(text)
    return new_rel


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("spec_dir", type=Path,
                    help="ipmitool spec directory, e.g. SPECS/ipmitool or SPECS/91/ipmitool")
    ap.add_argument("--file", type=Path, help="use this local file instead of downloading")
    ap.add_argument("--name", default=git_config("user.name"), help="changelog author name")
    ap.add_argument("--email", default=git_config("user.email"), help="changelog author email")
    ap.add_argument("--commit", action="store_true",
                    help="git commit the changed files locally (never pushes)")
    ap.add_argument("--dry-run", action="store_true", help="report only, change nothing")
    args = ap.parse_args()

    pkg_dir = args.spec_dir
    pen_path = pkg_dir / "enterprise-numbers"
    spec_path = pkg_dir / "ipmitool.spec"
    if not pen_path.is_file() or not spec_path.is_file():
        sys.exit(f"ERROR: {pkg_dir} is missing enterprise-numbers or ipmitool.spec")
    if not (args.name and args.email):
        sys.exit("ERROR: changelog author unknown; pass --name and --email")

    new = args.file.read_text() if args.file else fetch(IANA_URL)
    new_date = last_updated(new)
    if not new_date or "PRIVATE ENTERPRISE NUMBERS" not in new[:200]:
        sys.exit("ERROR: downloaded data does not look like the IANA enterprise-numbers file")

    old = pen_path.read_text()
    old_date = last_updated(old)
    print(f"current: {old_date}  new: {new_date}")

    if new == old:
        print("enterprise-numbers is already up to date")
        return
    if old_date and new_date < old_date:
        sys.exit("ERROR: new file is older than the current one; refusing to downgrade")
    if args.dry_run:
        print("dry run: would update")
        return

    pen_path.write_text(new)
    print(f"updated {pen_path}")
    rel = update_spec(spec_path, new_date, args.name, args.email)
    print(f"bumped Release to {rel} and added changelog entry in {spec_path}")
    if args.commit:
        commit([pen_path, spec_path], new_date)


if __name__ == "__main__":
    main()
