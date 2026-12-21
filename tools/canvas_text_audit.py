"""Words drawn on canvases, checked in a real browser: do two labels of one frame overlap, does one run off its
canvas, is one shown smaller than MIN_PX on the screen? The page's layout and axe cannot see canvas text.
Run by hand (needs Chrome and one package that is not part of the build):

    pip install playwright
    python tools/canvas_text_audit.py                       # the website's pages, at 393, 768 and 1280 px; exit 1 on a finding
                                                            # each canvas at rest, with every slider at its ends and middle, and with the pointer across it
    python tools/canvas_text_audit.py http://127.0.0.1:8080/   # also the control app, running, with a result on screen

Uninstall playwright afterwards if you build the exports on the same environment.
"""
from __future__ import annotations

import functools
import http.server
import shutil
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WIDTHS = (393, 768, 1280)
MIN_PX = 10.0          # smallest font size, as shown on the screen, that still counts as readable
PAGES = ("index.html", "lab.html", "light.html", "render.html", "guide.html", "build.html", "xr.html")

# Runs in the page before its own scripts: notes every fillText/strokeText with its box in canvas pixels. A frame
# ends when the canvas is cleared, filled whole or resized.
HOOK = """
(() => {
  const P = CanvasRenderingContext2D.prototype, seen = new Map();
  window.__labels = seen;
  const list = c => { if (!seen.has(c)) seen.set(c, []); return seen.get(c); };
  const whole = (ctx, x, y, w, h) => { const m = ctx.getTransform(), c = ctx.canvas;
    const p = [[x, y], [x + w, y + h]].map(([a, b]) => [m.a * a + m.c * b + m.e, m.b * a + m.d * b + m.f]);
    return Math.min(p[0][0], p[1][0]) <= 1 && Math.min(p[0][1], p[1][1]) <= 1 && Math.max(p[0][0], p[1][0]) >= c.width - 1 && Math.max(p[0][1], p[1][1]) >= c.height - 1; };
  for (const prop of ["width", "height"]) { const d = Object.getOwnPropertyDescriptor(HTMLCanvasElement.prototype, prop);
    Object.defineProperty(HTMLCanvasElement.prototype, prop, {get: d.get, set(v) { seen.set(this, []); return d.set.call(this, v); }, configurable: true}); }
  for (const name of ["clearRect", "fillRect"]) { const f = P[name];
    P[name] = function (x, y, w, h) { if (whole(this, x, y, w, h)) seen.set(this.canvas, []); return f.apply(this, arguments); }; }
  for (const name of ["fillText", "strokeText"]) { const f = P[name];
    P[name] = function (text, x, y) { const t = String(text);
      if (t.trim() && this.globalAlpha > 0.05) { const b = this.measureText(t), m = this.getTransform();
        const pts = [[x - b.actualBoundingBoxLeft, y - b.actualBoundingBoxAscent], [x + b.actualBoundingBoxRight, y + b.actualBoundingBoxDescent],
                     [x - b.actualBoundingBoxLeft, y + b.actualBoundingBoxDescent], [x + b.actualBoundingBoxRight, y - b.actualBoundingBoxAscent]]
          .map(([a, c]) => [m.a * a + m.c * c + m.e, m.b * a + m.d * c + m.f]);
        const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
        list(this.canvas).push({t, px: parseFloat(this.font.match(/([0-9.]+)px/)[1]) * Math.hypot(m.a, m.b), l: Math.min(...xs), r: Math.max(...xs), top: Math.min(...ys), b: Math.max(...ys)}); }
      return f.apply(this, arguments); }; }
})();
"""

STEP = True            # also judge every canvas with each slider at its ends and middle, and with the pointer across it
SLIDERS = """() => [...document.querySelectorAll('input[type=range]')].filter(e => e.id && e.getClientRects().length && !e.disabled).map(e => e.id)"""
SET = """([id, frac]) => { const e = document.getElementById(id); if (!e || e.disabled) return false;
  if (frac === null) { if (e.dataset.was !== undefined) e.value = e.dataset.was; }
  else { if (e.dataset.was === undefined) e.dataset.was = e.value; e.value = String(+e.min + (+e.max - +e.min) * frac); }
  e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true})); return true; }"""
READ = """() => [...window.__labels].filter(([c]) => c.isConnected && c.getClientRects().length)
  .map(([c, labels]) => ({id: c.id || c.className || "canvas", w: c.width, h: c.height, shown: c.clientWidth / c.width, labels}))"""


def judge(labels: list[dict], width: float, height: float, shown: float) -> dict:
    """What is wrong with one canvas's last frame. labels: {t, l, r, top, b, px} in canvas pixels; shown: screen
    pixels per canvas pixel. Overlap: two boxes share more than 2 px both ways. Cut: a box passes an edge by over 1 px."""
    uniq: list[dict] = []
    for a in labels:
        if not any(u["t"] == a["t"] and abs(u["l"] - a["l"]) < 1 and abs(u["top"] - a["top"]) < 1 for u in uniq):
            uniq.append(a)
    overlap = [f"{a['t']}  ><  {b['t']}" for i, a in enumerate(uniq) for b in uniq[i + 1:]
               if min(a["r"], b["r"]) - max(a["l"], b["l"]) > 2 and min(a["b"], b["b"]) - max(a["top"], b["top"]) > 2]
    cut = [a["t"] for a in uniq if a["l"] < -1 or a["top"] < -1 or a["r"] > width + 1 or a["b"] > height + 1]
    small = [a["t"] for a in uniq if a["px"] * shown < MIN_PX]
    return {"labels": len(uniq), "overlap": overlap, "cut": cut, "small": small,
            "smallest_px": round(min((a["px"] * shown for a in uniq), default=0.0), 2)}


def main(argv: list[str]) -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("needs: pip install playwright")
        return 2
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(ROOT / "docs"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    urls = [f"http://127.0.0.1:{server.server_address[1]}/{p}" for p in PAGES] + argv
    total = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        for width in WIDTHS:
            for url in urls:
                ctx = browser.new_context(viewport={"width": width, "height": 900})
                ctx.add_init_script(HOOK)
                page = ctx.new_page()
                page.goto(url, wait_until="load")
                time.sleep(1.5)
                for y in range(0, page.evaluate("document.documentElement.scrollHeight"), 700):     # canvases that draw when seen
                    page.evaluate(f"scrollTo(0, {y})")
                    time.sleep(0.25)
                if url in argv:                                                                     # the app: close the tour, show the result
                    page.keyboard.press("Escape")
                    tab = page.query_selector('[data-tab="result"]')
                    if tab and tab.is_visible():
                        tab.click()
                time.sleep(1.0)
                name = url.rsplit("/", 1)[-1] or "app"
                worst: dict[str, dict] = {}                                                         # per canvas: what any pose showed

                def look(pose: str) -> None:
                    for c in page.evaluate(READ):
                        got = judge(c["labels"], c["w"], c["h"], c["shown"])
                        w = worst.setdefault(c["id"], {"labels": 0, "smallest": 1e9, "bad": {}, "poses": 0})
                        w["poses"] += 1
                        w["labels"] = max(w["labels"], got["labels"])
                        if got["labels"]:
                            w["smallest"] = min(w["smallest"], got["smallest_px"])
                        for b in got["overlap"] + ["cut: " + t for t in got["cut"]] + [f"small ({got['smallest_px']} px): " + t for t in got["small"]]:
                            w["bad"].setdefault(b, pose)

                look("at rest")
                if STEP:
                    for pose in page.evaluate(SLIDERS):                                              # every slider at its ends and middle
                        for frac in (0.0, 0.5, 1.0):
                            if page.evaluate(SET, [pose, frac]):
                                time.sleep(0.12)
                                look(f"{pose} at {frac:.0%}")
                        page.evaluate(SET, [pose, None])                                            # back where it was
                    for cid in list(worst):                                                         # the pointer across each canvas: hover tips
                        el = page.query_selector(f'canvas[id="{cid}"]')
                        if el and el.is_visible():
                            el.evaluate("e => e.scrollIntoView({block: 'center'})")
                            box = el.bounding_box()
                            for frac in (0.15, 0.5, 0.85, 0.97):
                                page.mouse.move(box["x"] + box["width"] * frac, box["y"] + box["height"] * 0.5)
                                time.sleep(0.12)
                                look(f"pointer at {frac:.0%} of #{cid}")
                            page.mouse.move(0, 0)
                for cid, w in worst.items():
                    total += len(w["bad"])
                    if w["labels"]:
                        print(f"{width:5d}  {name:12s} #{cid[:14]:14s} {w['labels']:3d} labels, {w['poses']:3d} poses, smallest {w['smallest']:.1f} px",
                              *[f"{b}  [{pose}]" for b, pose in list(w["bad"].items())[:4]], sep="  ")
                ctx.close()
        browser.close()
    server.shutdown()
    print("TOTAL", total, "finding(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
