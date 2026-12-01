"""Accessibility audit with a real browser: axe-core, WCAG 2.2 level A and AA rules, every website page and the
control app, light and dark. Run by hand (needs Chrome and two packages that are not part of the build):

    pip install playwright axe-core-python
    python tools/a11y_audit.py            # exit 1 on any violation not in KNOWN_FALSE

Uninstall playwright afterwards if you build the exports on the same environment (it changes the build-book step).
"""
from __future__ import annotations

import functools
import http.server
import json
import shutil
import sys
import threading
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
# (page, rule, selector fragment): checked by hand and wrong. Keep this list short and explain each line.
KNOWN_FALSE = [
    # axe reads the page's ink colour as the background of notes inside collapsed <details>; the computed
    # background is --ground-3 and the real ratio is 8.4:1 (checked 2026-11-29 with getComputedStyle).
    ("inside.html", "color-contrast", ".in-note"),
]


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
    for path, body in (("/api/connect", {"mode": "sim", "material": "ptfe"}), ("/api/home", {})):
        urllib.request.urlopen(urllib.request.Request(app_url + path, data=json.dumps(body).encode(),
                                                      headers={"Content-Type": "application/json"}), timeout=30).read()
    targets = [(p.name, f"http://127.0.0.1:{site.server_address[1]}/{p.name}") for p in sorted((ROOT / "docs").glob("*.html"))]
    targets.append(("app", app_url + "/"))
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    bad = 0
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=chrome, args=["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader",
                                                             "--enable-unsafe-swiftshader"])
        for scheme in ("light", "dark"):
            for name, url in targets:
                page = b.new_page(viewport={"width": 1280, "height": 900}, color_scheme=scheme)
                errors = []
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                page.goto(url, timeout=30000)
                page.wait_for_timeout(1500)
                if name == "app":                                  # audit the physics twin's plan playback too, when it can run
                    try:
                        page.click("#twin-plan-run")
                        page.wait_for_selector("#twin-plan-out:not([hidden])", timeout=60000)
                        page.wait_for_timeout(1500)
                    except Exception:                              # noqa: BLE001 - no MuJoCo here: the rest is still audited
                        print("  app: plan playback not audited (the physics twin did not run)")
                res = Axe().run(page, options={"runOnly": {"type": "tag", "values": TAGS}})
                n = 0
                for v in res["violations"]:
                    for node in v["nodes"]:
                        sel = " ".join(str(t) for t in node["target"])
                        if any(name == k[0] and v["id"] == k[1] and k[2] in sel for k in KNOWN_FALSE):
                            continue
                        n += 1
                        print(f"  {name} [{scheme}] {v['id']} ({v['impact']}): {sel[:90]}")
                csp = [e for e in errors if "Content Security Policy" in e]
                for e in csp:
                    print(f"  {name} [{scheme}] blocked by the security policy: {e[:140]}")
                print(f"{name:18s} {scheme:5s} violations {n}, rules passed {len(res['passes'])}, policy blocks {len(csp)}")
                bad += n + len(csp)
                page.close()
        b.close()
    srv.shutdown(); site.shutdown(); app.disconnect()
    print("TOTAL", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
