Read harness/README.md before doing anything in this repo.

# sohaibali-site (sohaibali.me)

Personal website and GitHub profile sync repo for Sohaib Ali.

## Architecture laws
- **Single source of truth:** `data/profile.yaml` and `content/notes/*.md` drive both the static site (`dist/`) and the generated GitHub profile README (`dist/GITHUB_README.md` -> synced to `SohaibAli9/SohaibAli9/README.md`).
- **Zero-framework static output:** `python3 scripts/build.py` outputs plain static HTML/CSS/JS + `_redirects` to `dist/` ready for Cloudflare Pages (or any static host). No heavy runtime or bundler required.
- **No em dashes or en dashes:** Use plain punctuation (commas, colons, hyphens, periods) in all copy.
- **Keep private repos private:** Never expose unapproved private client repos or private local experiments unless explicitly listed in `data/profile.yaml`.

## How to run
```bash
python3 scripts/build.py             # Build static site in dist/ and dist/GITHUB_README.md
python3 scripts/check_dist.py        # Verify dist/ (HTML structure, meta, links, no en/em dashes)
python3 scripts/sync_github.py       # Preview diff for SohaibAli9/SohaibAli9/README.md (--apply to push)
python3 -m http.server -d dist 8765  # Local preview
```

## Snapshot
Current status and TODOs live in `harness/README.md`.
