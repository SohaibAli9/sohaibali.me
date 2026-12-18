# sohaibali-site harness

## Routing
- Edit bio, links, projects, research, shortlinks -> `data/profile.yaml`
- Add a shareable note -> `content/notes/<slug>.md` (YAML frontmatter: `title`, `date`, `slug`, `tags`, `summary`)
- Page markup -> `scripts/build.py` (Site class); styles and behavior -> `public/styles.css`, `public/app.js`
- Wave fallback and favicon -> `scripts/visuals.py` (wave math mirrors `waveY()` in `public/app.js`; change both)
- Selected work -> `exhibits:` in `data/profile.yaml`. Add a 960x600 screenshot or paper crop at `public/img/exhibits/<slug>.png`. Cards use `exhibit_title` when present, otherwise `title`, and the project's `blurb`.
- Social card -> `python3 scripts/make_og.py` (headless Chromium) writes `public/img/og.png`; rerun when name/tagline change
- Verify a build -> `python3 scripts/check_dist.py` (structure, meta, JSON-LD, internal links, en/em dashes)
- Build static site + GitHub README -> `python3 scripts/build.py`
- Sync GitHub profile README -> `python3 scripts/sync_github.py --apply`

## Deploy target
- Domain: `https://sohaibali.me` (Cloudflare Registrar + Cloudflare Pages)
- Redirects: `dist/_redirects` generated from `shortlinks:` in `data/profile.yaml`

## Current state
- Initial scaffold created 2026-12-18.
- 2026-12-18: V2 uses local Geist and JetBrains Mono fonts, a masked canvas ribbon and six product and manuscript images. `build.py` also fails on any en/em dash.
- PyYAML optional: `scripts/yamlite.py` fallback produces a byte-identical `dist/` (`SITE_NO_PYYAML=1` to test).
- GitHub README not yet pushed; live README uses hello@olympuslabs.ink and has a Stack section the generator does not emit.
- Domain purchase (`sohaibali.me`) pending confirmation in Cloudflare Dashboard.
