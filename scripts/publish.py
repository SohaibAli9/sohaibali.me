#!/usr/bin/env python3
"""One-command publisher: build, validate, push sohaibali.me, and sync GitHub README.

Usage:
  python3 scripts/publish.py "Add note on ..."
  python3 scripts/publish.py --no-push           # build, check, and dry-run README diff
"""

import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(cmd, check=True):
    print("+", " ".join(cmd))
    return subprocess.run(cmd, cwd=ROOT, check=check)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("message", nargs="?", default="Update sohaibali.me content", help="git commit message")
    parser.add_argument("--no-push", action="store_true", help="skip git push and GitHub README write")
    args = parser.parse_args()

    run([sys.executable, "scripts/build.py"])
    run([sys.executable, "scripts/check_dist.py"])

    status = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    if status.strip() and not args.no_push:
        # Stage modified/new files explicitly; skip already-staged deletions ('D ')
        to_add, to_rm = [], []
        for line in status.splitlines():
            xy, p = line[:2], line[3:].strip()
            if " -> " in p:
                p = p.split(" -> ", 1)[1]
            if p.startswith(("dist/", ".claude/", "__pycache__/")):
                continue
            if xy == "D ":
                continue
            if xy[1] == "D":
                to_rm.append(p)
            else:
                to_add.append(p)
        if to_add:
            run(["git", "add", "--", *to_add])
        if to_rm:
            run(["git", "rm", "--", *to_rm])
        run(["git", "commit", "-m", args.message])
        run(["git", "push", "origin", "main"])
    elif not args.no_push:
        # Push any unpushed commits
        ahead = subprocess.run(["git", "rev-list", "--count", "@{u}..HEAD"], cwd=ROOT, capture_output=True, text=True)
        if ahead.returncode == 0 and ahead.stdout.strip() != "0":
            run(["git", "push", "origin", "main"])

    sync_cmd = [sys.executable, "scripts/sync_github.py"]
    if not args.no_push:
        sync_cmd.append("--apply")
    run(sync_cmd)


if __name__ == "__main__":
    main()
