# Eye-on-the-Ball Curation Rule (sohaibali.me + github.com/SohaibAli9)

Both `sohaibali.me` and `github.com/SohaibAli9` are living proof surfaces, not append-only logs.
Never blindly append new projects or obey stale lists mechanically. Use editorial judgment every time.

## The core test before publishing any update
Ask: **If a founder, researcher, or hiring/grant reviewer opens `sohaibali.me` or `github.com/SohaibAli9` for 15 seconds today, does it show Sohaib's strongest current frontier?**

## Homepage & Monograph (`sohaibali.me`)
1. **Opening statement + 3 sidenotes (`opening:` in `data/profile.yaml`):**
   - Must reflect the 3 strongest verifiable proof pillars right now (e.g. code-verified AI systems, live MCP/open-data products, formal Lean 4 / quantum bounds).
   - When a stronger milestone lands, swap out an older citation inside the 3 sidenotes rather than adding a 4th or 5th footnote.
2. **Selected plates (`plates:` in `data/profile.yaml`):**
   - Keep homepage plates tight (**4 or 6 plates max**). Only promote work that has a genuinely compelling visual artifact (live web app or real LaTeX manuscript page).
   - Pure code/CLI/library repos without a strong visual artifact belong as crisp typographic rows in `/research/` or `/engineering/`, never as fake diagrams.
   - When promoting a new flagship plate, demote the weakest older plate to keep the monograph spread balanced.
3. **Notes (`content/notes/*.md`):**
   - Homepage shows the latest 4 notes; `/notes/` and `/feed.xml` hold the full archive.
   - Use short, concrete, verification-first write-ups that are easy to drop into a chat, email, or grant/client thread.
4. **Shortlinks (`shortlinks:` in `data/profile.yaml`):**
   - Add memorable slugs (`/qaoa`, `/lean`, `/fundtax`, `/sba`, etc.) for anything Sohaib shares repeatedly. Keep them silent (no footer dump).

## GitHub (`github.com/SohaibAli9`)
1. **Profile README (`SohaibAli9/SohaibAli9/README.md`):**
   - Generated from `data/profile.yaml` (`github_readme: true` items) and pushed via `scripts/publish.py` / `scripts/sync_github.py --apply`.
   - Keep it readable in 10 seconds: 2-line bio, link row, 4 focus bullets, and **6 to 9 highest-signal projects** across Engineering and Research. When adding a major new repo, retire an older/weaker one from `github_readme: true` so the README stays sharp.
2. **Pinned repos (`pinned_repos:` in `data/profile.yaml`, 6 max):**
   - Keep `pinned_repos:` aligned with Sohaib's top 6 public repos right now (typically a balanced 3 Research + 3 Engineering split, or shifting toward whatever he is actively pushing).
   - GitHub has no public API for pins. When `pinned_repos:` changes, update them directly in `vps-chrome` via the `vps-browser` skill (`autofill` MCP) if GitHub is signed in there (fallback: `use-mac` on Sohaib's MacBook Air, or note the exact 6 pins in the run summary if login/2FA is required).
3. **Bio & Website:**
   - Sidebar website stays `https://sohaibali.me`; keep `person.github_bio` crisp and current.

## Hard craft invariants
- **Zero em dashes (U+2014) or en dashes (U+2013)** anywhere (enforced by `build.py` and `check_dist.py`).
- **Sentence case** on labels and headings (except proper nouns and acronyms).
- **Never expose private client repos or confidential work** without explicit approval.
- **Visual check on structural/plate changes:** Run `python3 scripts/check_dist.py` and `uv run --no-project --with playwright python3 scripts/interact_check.py`, and inspect a `1440x900` screenshot whenever layout or plates change.
