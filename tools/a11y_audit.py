"""Accessibility audit with a real browser: axe-core, WCAG 2.2 level A and AA rules, every website page and the
control app (with a result on screen; wide and at a phone's size), light and dark. Run by hand (needs Chrome and two packages that are not part of the build):

    pip install playwright axe-core-python
    python tools/a11y_audit.py            # exit 1 on any violation (a contrast finding is first checked against the page's own colours)

Uninstall playwright afterwards if you build the exports on the same environment (it changes the build-book step).
"""
from __future__ import annotations

import functools
import http.server
import json
import shutil
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
# (page, rule, selector fragment): checked by hand and wrong. Empty: contrast findings get a second opinion instead.
KNOWN_FALSE: list[tuple[str, str, str]] = []
SIZES = {"wide": (1280, 900), "phone": (393, 852)}      # the app is read at both; the website pages at the wide one
DRAWN = {"derivation.html": "#summary", "pipeline.html": "#p-passport", "guide.html": "#gd-maths h3"}    # pages that write their content after loading: wait for this
PHONE_TOO = ("network.html", "derivation.html", "pipeline.html", "guide.html")           # pages whose wide equations scroll on a phone

# The colours an element really has: its text colour, every opacity on the way up, and the first solid background
# behind it. "sure" is false when a picture, a gradient or a see-through layer lies behind: then axe's word stands.
COLOURS_JS = """sel => { const e = document.querySelector(sel); if (!e) return null;
  const parse = c => { const m = (c.match(/[\\d.]+/g) || []).map(Number); return {rgb: m.slice(0, 3), a: m.length > 3 ? m[3] : 1}; };
  const own = getComputedStyle(e), fg = parse(own.color); let alpha = fg.a, bg = null, sure = true;
  for (let n = e; n; n = n.parentElement) { const s = getComputedStyle(n); alpha *= parseFloat(s.opacity);
    if (!bg) { const c = parse(s.backgroundColor); if (s.backgroundImage !== 'none') sure = false;
      if (c.a > 0.99) bg = c.rgb; else if (c.a > 0.01) sure = false; } }
  return {fg: fg.rgb, alpha, bg: bg || [255, 255, 255], size: parseFloat(own.fontSize), weight: +own.fontWeight || 400, sure}; }"""


def contrast(a, b) -> float:
    """WCAG contrast ratio of two sRGB colours (0..255)."""
    def lum(c):
        v = [x / 255 for x in c]
        r, g, bl = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v)
        return 0.2126 * r + 0.7152 * g + 0.0722 * bl
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def real_contrast(c: dict) -> tuple[float, float]:
    """(ratio of the text as shown against its background, ratio WCAG AA asks for at this size)."""
    shown = [c["alpha"] * f + (1 - c["alpha"]) * b for f, b in zip(c["fg"], c["bg"])]
    large = c["size"] >= 24 or (c["size"] >= 18.66 and c["weight"] >= 700)
    return contrast(shown, c["bg"]), 3.0 if large else 4.5


def misread(c: dict | None) -> bool:
    """True when axe's contrast failure is contradicted by the element's own colours."""
    if not c or not c["sure"]:
        return False
    ratio, need = real_contrast(c)
    return ratio >= need


def main() -> int:
    from axe_core_python.sync_playwright import Axe
    from playwright.sync_api import sync_playwright
    sys.path.insert(0, str(ROOT / "software/src"))
    from opengonio.app.server import App, serve
    from opengonio.gantry.config import load_config
    import tempfile

    site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(
        type("Q", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=str(ROOT / "docs")))
    threading.Thread(target=site.serve_forever, daemon=True).start()
    tmp = Path(tempfile.mkdtemp())
    app = App(load_config(), tmp / "runs", str(tmp / "calibration.yaml"))
    srv = serve(app, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    app_url = f"http://127.0.0.1:{srv.server_address[1]}"
    def post(path, body):
        return json.loads(urllib.request.urlopen(urllib.request.Request(
            app_url + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}), timeout=120).read())
    post("/api/connect", {"mode": "sim", "material": "ptfe"})
    post("/api/home", {})
    run = post("/api/run", {"plan": "active", "budget": 48})["job"]["name"]      # a result to show: curve, material, passport
    while app.job.status == "running":
        time.sleep(0.2)
    post("/api/passport", {"run": run})
    targets = [(p.name, f"http://127.0.0.1:{site.server_address[1]}/{p.name}", "wide") for p in sorted((ROOT / "docs").glob("*.html"))]
    for name in PHONE_TOO:
        targets.append((f"{name} (phone)", f"http://127.0.0.1:{site.server_address[1]}/{name}", "phone"))
    targets += [("app", app_url + "/", "wide"), ("app (phone)", app_url + "/", "phone")]
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    bad = 0
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=chrome, args=["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader",
                                                             "--enable-unsafe-swiftshader"])
        for scheme in ("light", "dark"):
            for name, url, size in targets:
                page = b.new_page(viewport=dict(zip(("width", "height"), SIZES[size])), color_scheme=scheme)
                errors = []
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                page.goto(url, timeout=30000)
                if DRAWN.get(name.split(" ")[0]):
                    page.wait_for_selector(DRAWN[name.split(" ")[0]], state="attached", timeout=90000)
                page.wait_for_timeout(1500)
                if name.startswith("app"):                         # the result cards are part of the page: wait for them
                    page.wait_for_selector("#pass-body:not([hidden])", state="attached", timeout=30000)   # a phone shows it on its own tab
                if name == "app (phone)":                          # one section at a time: the result band is the fullest
                    page.click('[data-tab="result"]')
                    page.wait_for_timeout(500)
                if name.startswith("app"):
                    page.evaluate("document.getElementById('more').open = true")      # folded at first: read what is inside too
                if name == "app":                                  # audit the physics twin's plan playback too, when it can run
                    try:
                        page.click("#twin-plan-run")
                        page.wait_for_selector("#twin-plan-out:not([hidden])", timeout=60000)
                        page.wait_for_timeout(1500)
                    except Exception:                              # noqa: BLE001 - no MuJoCo here: the rest is still audited
                        print("  app: plan playback not audited (the physics twin did not run)")
                res = Axe().run(page, options={"runOnly": {"type": "tag", "values": TAGS}})
                n = wrong = 0
                for v in res["violations"]:
                    for node in v["nodes"]:
                        sel = " ".join(str(t) for t in node["target"])
                        if any(name == k[0] and v["id"] == k[1] and k[2] in sel for k in KNOWN_FALSE):
                            continue
                        if v["id"] == "color-contrast":                # axe misreads text that shares its place with closed <details>
                            seen = page.evaluate(COLOURS_JS, str(node["target"][0]))
                            if misread(seen):
                                wrong += 1
                                continue
                        n += 1
                        print(f"  {name} [{scheme}] {v['id']} ({v['impact']}): {sel[:90]}")
                csp = [e for e in errors if "Content Security Policy" in e]
                for e in csp:
                    print(f"  {name} [{scheme}] blocked by the security policy: {e[:140]}")
                print(f"{name:18s} {scheme:5s} violations {n}, rules passed {len(res['passes'])}, policy blocks {len(csp)}"
                      + (f", {wrong} contrast findings of axe contradicted by the page's own colours" if wrong else ""))
                bad += n + len(csp)
                page.close()
        b.close()
    srv.shutdown(); site.shutdown(); app.disconnect()
    print("TOTAL", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
