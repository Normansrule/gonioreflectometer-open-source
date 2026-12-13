"""Audit C3: on a phone the wiring page opened 70 px down, its title under the header. `scrollIntoView` on the
current step's chip also scrolls the page. The step pages now move only the chip row, sideways."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parents[2] / "docs"
OGJS = (DOCS / "og" / "og.js").read_text(encoding="utf-8")
node = shutil.which("node")


def test_no_step_page_scrolls_the_page_to_show_a_chip():
    for name in ("wiring-page.js", "build-page.js", "walk.js", "light.js", "nn-page.js"):
        text = (DOCS / "og" / name).read_text(encoding="utf-8")
        calls = re.findall(r"(\w+(?:\[[^\]]+\])?)\.scrollIntoView\(", text)
        assert not [c for c in calls if "chip" in c.lower()], f"{name}: {calls}"
    assert "OG.rowReveal(chip)" in (DOCS / "og" / "wiring-page.js").read_text(encoding="utf-8")
    assert "OG.rowReveal(chips[j])" in (DOCS / "og" / "build-page.js").read_text(encoding="utf-8")


@pytest.mark.skipif(node is None, reason="Node.js not installed")
def test_row_reveal_moves_the_row_sideways_only():
    body = re.search(r"function rowReveal\(chip\) \{.*?\n  \}", OGJS, re.S).group(0)
    code = body + """
const box = (left, width, scrollLeft) => ({scrollLeft, getBoundingClientRect: () => ({left, right: left + width})});
const chip = (left, width, parent) => ({parentElement: parent, getBoundingClientRect: () => ({left, right: left + width})});
const out = [];
let b = box(0, 300, 100); rowReveal(chip(350, 60, b)); out.push(b.scrollLeft);      // off the right edge
b = box(0, 300, 100); rowReveal(chip(-40, 60, b)); out.push(b.scrollLeft);          // off the left edge
b = box(0, 300, 100); rowReveal(chip(120, 60, b)); out.push(b.scrollLeft);          // already in view
rowReveal({parentElement: null, getBoundingClientRect: () => ({left: 0, right: 1})}); // no row: nothing to do
console.log(JSON.stringify(out));"""
    out = subprocess.run([node, "-"], input=code, capture_output=True, text=True, timeout=30, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-400:]
    right, left, same = json.loads(out.stdout)
    assert right == 100 + (410 - 300) + 8 and left == 100 - 40 - 8 and same == 100
    assert "scrollIntoView" not in body and "scrollTop" not in body and "window.scroll" not in body
