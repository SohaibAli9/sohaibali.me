#!/usr/bin/env python3
"""Public-only change radar for sohaibali.me and github.com/SohaibAli9.

Scans ONLY public non-fork GitHub repos (never private client repos), local PDF plate
timestamps, and live URL health in data/profile.yaml, then prints a concise report of
anything that may deserve an editorial curation pass.

Exit codes:
  0 -> clean output (see `has_changes` in JSON or summary line)
"""

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import yamlite  # noqa: E402

try:
    import yaml

    load_yaml = yaml.safe_load
except ImportError:
    load_yaml = yamlite.load

IGNORE_REPOS = {
    "SohaibAli9",
    "sohaibali.me",
    # Older student / learning repos intentionally excluded from current frontier
    "SDBS-School-DataBase-System",
    "Eruditus",
    "StudentAnalysis",
    "DS_CrowdS_Source_01",
    "Ghost-FYP",
    "Ghost-Driver-Monitoring",
    "PyTorch",
    "Chatbot-From-Scratch",
    "MoodMelody",
    "Langchain",
    "Workflow-Project",
    "Workflow-Project01",
    "Whatsapp_Business_Dashboard",
    "tradestation-backtest-toolkit",
    "LLM-OCR-Derek-Project",
}


def load_profile():
    with open(os.path.join(ROOT, "data", "profile.yaml"), encoding="utf-8") as fh:
        return load_yaml(fh.read())


def last_site_commit_iso():
    r = subprocess.run(
        ["git", "-C", ROOT, "log", "-1", "--format=%cI"],
        capture_output=True, text=True, check=False,
    )
    return r.stdout.strip() or "1970-01-01T00:00:00Z"


def fetch_public_repos():
    r = subprocess.run(
        [
            "gh", "repo", "list", "SohaibAli9",
            "--visibility", "public", "--source", "--limit", "100",
            "--json", "name,description,url,pushedAt,stargazerCount,isArchived",
        ],
        capture_output=True, text=True, check=True,
    )
    return [x for x in json.loads(r.stdout) if not x.get("isArchived")]


def parse_iso(ts):
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))


def check_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": "sohaibali-radar/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception as e:
        return str(e)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    parser.add_argument("--skip-urls", action="store_true", help="skip live HTTP health checks")
    args = parser.parse_args()

    profile = load_profile()
    since = parse_iso(last_site_commit_iso())

    # Collect all repo names already referenced anywhere in profile.yaml
    tracked_repos = set()
    live_urls = []
    for item in profile.get("engineering", []) + profile.get("research", []):
        for key in ("url", "repo", "mcp_repo"):
            val = item.get(key) or ""
            if "github.com/SohaibAli9/" in val:
                tracked_repos.add(val.rstrip("/").split("/")[-1])
        u = item.get("url") or ""
        if u.startswith("https://") and "github.com" not in u:
            live_urls.append((item["slug"], u))

    repos = fetch_public_repos()
    new_repos = []
    updated_repos = []
    for repo in repos:
        name = repo["name"]
        if name in IGNORE_REPOS:
            continue
        pushed = parse_iso(repo["pushedAt"])
        if name not in tracked_repos:
            new_repos.append({
                "name": name,
                "pushedAt": repo["pushedAt"],
                "description": repo.get("description") or "",
                "url": repo["url"],
            })
        elif pushed > since:
            updated_repos.append({
                "name": name,
                "pushedAt": repo["pushedAt"],
                "description": repo.get("description") or "",
                "url": repo["url"],
            })

    stale_plates = []
    for pl in profile.get("plates", []):
        slug = pl["slug"]
        webp = os.path.join(ROOT, "public", "img", "plates", slug + ".webp")
        if not os.path.exists(webp):
            stale_plates.append({"slug": slug, "reason": "missing webp"})
            continue
        pdf = pl.get("source_pdf")
        if pdf and os.path.exists(pdf) and os.path.getmtime(pdf) > os.path.getmtime(webp):
            stale_plates.append({"slug": slug, "reason": "source_pdf newer than plate webp", "pdf": pdf})

    broken_urls = []
    if not args.skip_urls:
        for slug, u in live_urls:
            code = check_url(u)
            if code != 200:
                broken_urls.append({"slug": slug, "url": u, "status": code})

    report = {
        "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "since_last_site_commit": since.isoformat(),
        "has_changes": bool(new_repos or updated_repos or stale_plates or broken_urls),
        "new_public_repos": new_repos,
        "updated_tracked_repos": updated_repos,
        "stale_plates": stale_plates,
        "broken_urls": broken_urls,
    }

    if args.json:
        print(json.dumps(report, indent=2))
        return

    print("Radar check since %s" % report["since_last_site_commit"])
    if not report["has_changes"]:
        print("No new public repos, updated tracked repos, stale plates, or broken URLs.")
        return
    if new_repos:
        print("\nNew public repos not yet in profile.yaml:")
        for r in new_repos:
            print("  - %s (%s): %s" % (r["name"], r["pushedAt"][:10], r["description"]))
    if updated_repos:
        print("\nTracked public repos pushed since last site publish:")
        for r in updated_repos:
            print("  - %s (%s): %s" % (r["name"], r["pushedAt"][:10], r["description"]))
    if stale_plates:
        print("\nPlates needing refresh:")
        for p in stale_plates:
            print("  - %s: %s" % (p["slug"], p["reason"]))
    if broken_urls:
        print("\nLive URLs not returning 200:")
        for b in broken_urls:
            print("  - %s (%s): %s" % (b["slug"], b["url"], b["status"]))


if __name__ == "__main__":
    main()
