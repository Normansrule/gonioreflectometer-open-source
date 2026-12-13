#!/usr/bin/env bash
# Rebuild the map viewer in docs/explore/ from Understand-Anything (MIT, https://github.com/Egonex-AI/Understand-Anything).
# The graph it shows is docs/explore/knowledge-graph.json, made by tools/explore_graph.py (`make build`); this script
# only rebuilds the viewer itself, which rarely changes.
#   bash scripts/explore_dashboard.sh /path/to/Understand-Anything     (a clone or an unzipped download)
# Needs Node 20+ and pnpm. SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
SRC="${1:?path to an Understand-Anything checkout}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$(mktemp -d)"
cp -r "$SRC/understand-anything-plugin" "$WORK/plugin"
cd "$WORK/plugin"
pnpm install --frozen-lockfile --ignore-scripts
(cd packages/core && pnpm run build)
cd packages/dashboard
npx tsc -b
npx vite build --config vite.config.demo.ts --base ./ --outDir "$WORK/dist"
OUT="$ROOT/docs/explore"
find "$OUT" -mindepth 1 ! -name '*.json' -delete
cp -r "$WORK/dist/assets" "$WORK/dist/favicon.svg" "$OUT/"
cp "$SRC/LICENSE" "$OUT/LICENSE-understand-anything.txt"
# no third-party font requests: the site keeps its fonts local, so drop the Google Fonts links
python3 - "$WORK/dist/index.html" "$OUT/index.html" <<'PY'
import re, sys
s = open(sys.argv[1], encoding="utf-8").read()
s = re.sub(r'\s*<link rel="preconnect"[^>]*/>', "", s)
s = re.sub(r'\s*<link\s+href="https://fonts\.googleapis\.com[^>]*/>', "", s, flags=re.S)
s = s.replace("<title>Understand Anything</title>", "<title>OpenGonio project map</title>\n    <meta name=\"description\" "
              "content=\"The OpenGonio project as a clickable map: big ideas, build stages, firmware, software, tools and "
              "docs, with a guided tour in plain words. Drawn with Understand-Anything (MIT).\">")
ADD = """<!-- opengonio additions -->
    <a class="og-back" href="../">&larr; OpenGonio site</a>
    <style>
      .og-back { position: fixed; left: 50%; bottom: 10px; transform: translateX(-50%); z-index: 2147483000; padding: 8px 14px; min-height: 24px;
                 font: 13px/1.2 system-ui, sans-serif; color: #f2efe8; background: #1c1b19; border: 1px solid #5a554c; border-radius: 4px; text-decoration: none; }
      @media (max-width: 760px) { .og-back { left: auto; right: 12px; bottom: auto; top: 66px; transform: none; } }
      .og-back:hover { border-color: #d4a574; }
      .og-back:focus-visible { outline: 2px solid #d4a574; outline-offset: 2px; }
      /* readable sizes: the dashboard's smallest text is 10 px and some of its buttons are 19 px high */
      [class*="text-[10px]"], [class*="text-[11px]"] { font-size: 12px !important; }
      button, [role="button"] { min-height: 24px; min-width: 24px; }
    </style>
    <!-- /opengonio additions -->"""
s = s.replace("  </body>", "    " + ADD + "\n  </body>")          # the way home and readable sizes: kept through a rebuild
open(sys.argv[2], "w", encoding="utf-8").write(s)
PY
rm -rf "$WORK"
echo "docs/explore/ rebuilt; run make build to refresh knowledge-graph.json"
