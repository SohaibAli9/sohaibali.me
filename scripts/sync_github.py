#!/usr/bin/env python3
"""Compare dist/GITHUB_README.md with the live profile README and optionally push it.

Dry run (default): fetch <owner>/<owner>/README.md via `gh api` and print a unified diff.
--apply: commit the generated README to that repo through the GitHub contents API.
Run `python3 scripts/build.py` first.
"""

import argparse
import base64
import difflib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GENERATED = os.path.join(ROOT, "dist", "GITHUB_README.md")


def gh(*args, payload=None):
    proc = subprocess.run(["gh", "api", *args], input=json.dumps(payload) if payload is not None else None,
                          capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def fetch(repo, path):
    """Return (text, sha) of the file, or ("", None) when it does not exist yet."""
    code, out, err = gh("repos/%s/contents/%s" % (repo, path))
    if code != 0:
        if "404" in err or "Not Found" in err:
            return "", None
        raise SystemExit("gh api failed: %s" % err.strip())
    data = json.loads(out)
    return base64.b64decode(data["content"]).decode("utf-8"), data["sha"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default="SohaibAli9/SohaibAli9", help="profile repo (default: %(default)s)")
    parser.add_argument("--path", default="README.md")
    parser.add_argument("--apply", action="store_true", help="push the generated README (otherwise dry run)")
    parser.add_argument("--message", default="Update profile README from sohaibali.me profile.yaml")
    args = parser.parse_args()

    if not os.path.exists(GENERATED):
        raise SystemExit("missing %s; run python3 scripts/build.py first" % os.path.relpath(GENERATED, ROOT))
    with open(GENERATED, encoding="utf-8") as fh:
        new = fh.read()

    current, sha = fetch(args.repo, args.path)
    if current == new:
        print("%s/%s is already up to date." % (args.repo, args.path))
        return

    diff = difflib.unified_diff(current.splitlines(keepends=True), new.splitlines(keepends=True),
                                fromfile="%s:%s (live)" % (args.repo, args.path),
                                tofile="dist/GITHUB_README.md (generated)")
    sys.stdout.writelines(diff)
    print()

    if not args.apply:
        print("Dry run: nothing pushed. Re-run with --apply to update %s/%s." % (args.repo, args.path))
        return

    payload = {"message": args.message, "content": base64.b64encode(new.encode("utf-8")).decode("ascii")}
    if sha:
        payload["sha"] = sha
    code, out, err = gh("-X", "PUT", "repos/%s/contents/%s" % (args.repo, args.path), "--input", "-",
                        payload=payload)
    if code != 0:
        raise SystemExit("push failed: %s" % err.strip())
    commit = json.loads(out).get("commit", {})
    print("Pushed %s/%s at %s" % (args.repo, args.path, commit.get("html_url", commit.get("sha", "?"))))


if __name__ == "__main__":
    main()
