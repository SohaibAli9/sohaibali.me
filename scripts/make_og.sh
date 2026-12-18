#!/usr/bin/env bash
# Render public/img/og.png (1200x630) from assets-src/og.html with the site's own fonts. Run after build.py.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cp "$ROOT/assets-src/og.html" "$ROOT/dist/og-render.html"
python3 -m http.server -d "$ROOT/dist" 8812 >/dev/null 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null || true; rm -f "$ROOT/dist/og-render.html"' EXIT
for _ in $(seq 50); do curl -sf -o /dev/null http://127.0.0.1:8812/ && break; sleep 0.1; done
/usr/bin/chromium --headless=new --no-sandbox --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --virtual-time-budget=5000 --window-size=1200,630 --screenshot="$ROOT/public/img/og.png" \
  http://127.0.0.1:8812/og-render.html >/dev/null 2>&1
echo "wrote public/img/og.png"
