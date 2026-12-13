"""Found by the axe-core pass (WCAG 2.1.1 Keyboard): tables, equations and the app's device strip scroll sideways on
a phone but held nothing a keyboard could focus, so a keyboard user could not scroll them. Both scripts now make such
a box focusable while it overflows. The app's step guide also sits in a named region (landmark rule)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NAV = (ROOT / "docs/og/nav.js").read_text(encoding="utf-8")
APP = (ROOT / "software/src/opengonio/app/static/app.js").read_text(encoding="utf-8")
node = shutil.which("node")


def helper(src):
    m = re.search(r"function scrollFocus\(.*?\n  \}\n", src, re.S)
    assert m, "scrollFocus() not found"
    return m.group(0)


@pytest.mark.skipif(node is None, reason="Node.js not installed")
@pytest.mark.parametrize("name", ["nav", "app"])
def test_overflowing_box_without_focusable_content_becomes_focusable(name):
    fn = helper(NAV if name == "nav" else APP)
    code = fn + """
const box = (sw, cw, focusable, had) => { const a = {}; if (had != null) a.tabindex = had; return { scrollWidth: sw, clientWidth: cw, scrollHeight: 10, clientHeight: 10,
  querySelector: () => focusable ? {} : null, hasAttribute: k => k in a, getAttribute: k => a[k], setAttribute: (k, v) => { a[k] = String(v); }, removeAttribute: k => { delete a[k]; }, dataset: {}, a }; };
const wide = box(900, 300, false), fits = box(300, 300, false), links = box(900, 300, true), own = box(900, 300, false, "-1");
scrollFocus([wide, fits, links, own]);
const first = [wide.a.tabindex, fits.a.tabindex, links.a.tabindex, own.a.tabindex];
wide.scrollWidth = 300; scrollFocus([wide]);                       // the window got wider: no longer scrolls
console.log(JSON.stringify({ first, after: wide.a.tabindex === undefined }));
"""
    out = subprocess.run([node, "-"], input=code, capture_output=True, text=True, timeout=30, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-400:]
    got = json.loads(out.stdout)
    assert got["first"] == ["0", None, None, "-1"]       # only the box that scrolls and has nothing to focus; an author's own tabindex is kept
    assert got["after"] is True                          # and it is taken back when the box fits again


def test_both_scripts_run_it_on_load_and_on_resize():
    for src in (NAV, APP):
        assert src.count("scrollFocus(") >= 2 and "resize" in src
    for sel in (".scrollx", ".eq", "pre", ".dv-table", ".in-table-wrap", ".sheet-scroll", ".xr-log"):
        assert sel in NAV, sel
    assert ".devices" in helper(APP) or ".devices" in APP[APP.index("function scrollFocus"):][:1500]


def test_app_step_guide_is_a_named_region():
    html = (ROOT / "software/src/opengonio/app/static/index.html").read_text(encoding="utf-8")
    assert re.search(r'<section class="guide" id="guide" aria-label="What to do next" hidden>', html)
    assert html.count('id="guide"') == 1


def test_the_app_rescans_when_its_content_changed_not_on_a_timer():
    """Audit R10: the app looked at its scrolling boxes every two seconds for as long as it was open."""
    assert "setInterval(scanScroll" not in APP
    assert re.search(r"if \(sig !== scrollSig\) \{ scrollSig = sig; scanScroll\(\); \}", APP)         # after a state change that can change what overflows
    assert re.search(r"function log\(.*?scanScroll\(\);", APP, re.S)                                 # and when the session log grows
