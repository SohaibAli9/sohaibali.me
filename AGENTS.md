Read harness/README.md and harness/rules/curation.md before doing anything in this repo.

# sohaibali-site (sohaibali.me)

Editorial monograph personal website and GitHub profile sync repo for Sohaib Ali.

## Architecture laws
- **100% single source of truth:** `data/profile.yaml` (including `opening`, `plates`, `engineering`, `research`, `production_highlights`, `pinned_repos`, `shortlinks`) and `content/notes/*.md` drive both the static site (`dist/`) and `dist/GITHUB_README.md` (synced to `SohaibAli9/SohaibAli9/README.md`).
- **Eye-on-the-ball curation:** Follow `harness/rules/curation.md`. Keep the homepage and GitHub README curated for Sohaib's strongest current work rather than mechanically appending stale items.
- **Zero-dependency static build:** `python3 scripts/build.py` runs with plain Python 3 (built-in `yamlite.py` fallback) and outputs `dist/` for GitHub Pages (`CNAME` = `sohaibali.me`, deployed via `.github/workflows/deploy.yml`).
- **No em dashes or en dashes:** Enforced by `scripts/build.py` and `scripts/check_dist.py`.
- **Keep private repos private:** Never expose unapproved private client repos or private local experiments unless explicitly listed in `data/profile.yaml`.

## How to run
```bash
python3 scripts/build.py                         # Build dist/ (HTML, feed.xml, shortlinks, GITHUB_README.md)
python3 scripts/check_dist.py                    # Validate links, fragments, XML, and zero en/em dashes
python3 scripts/prepare_plates.py [slug]         # Regenerate plate WebPs from live URLs or PDFs
python3 scripts/publish.py "Update message"      # Build, validate, commit/push sohaibali.me, sync GitHub README
python3 -m http.server -d dist 8765              # Local preview
```

## Snapshot
Current status and routing live in `harness/README.md`.
