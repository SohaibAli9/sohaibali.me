# sohaibali-site harness

## Routing
- Curation judgment ("eye on the ball" for site + GitHub) -> `harness/rules/curation.md`
- Edit opening thesis, sidenotes, plates, projects, research, shortlinks -> `data/profile.yaml`
- Add a shareable note -> `content/notes/<slug>.md` (frontmatter: `title`, `date`, `slug`, `tags`, `summary`)
- Regenerate PDF or live-app plate images -> `python3 scripts/prepare_plates.py [slug]`
- Regenerate social preview card -> `bash scripts/make_og.sh`
- Build & validate -> `python3 scripts/build.py && python3 scripts/check_dist.py`
- Browser interaction check -> `uv run --no-project --with playwright python3 scripts/interact_check.py`
- Publish site + sync GitHub README -> `python3 scripts/publish.py "Commit message"`

## Deploy target
- Domain: `https://sohaibali.me` (Cloudflare DNS zone `bd421de9ca80c4d41295c68fe78a9d26` -> GitHub Pages via `.github/workflows/deploy.yml`)
- GitHub profile sync: `SohaibAli9/SohaibAli9/README.md` via `scripts/sync_github.py --apply`

## Current state
- Editorial Monograph design (warm archival paper `#F6F3EC`, Newsreader + Geist + JetBrains Mono, interactive margin sidenotes, real plates, `Cmd+K` palette, RSS `feed.xml`).
- Fully data-driven from `data/profile.yaml` and `content/notes/*.md`.
