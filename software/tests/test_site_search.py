"""Search on the website: one box in the header of every page finds pages and their sections by words. The list it
searches (docs/og/site-index.js) is written by tools/site_nav.py from the menus and each page's own section links;
the matching (docs/og/search.js) runs here in Node."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import site_nav  # noqa: E402

node = shutil.which("node")
needs_node = pytest.mark.skipif(node is None, reason="Node.js not installed")


def index() -> list[dict]:
    text = (ROOT / "docs" / "og" / "site-index.js").read_text(encoding="utf-8")
    return json.loads(text[text.index("["):text.rindex("]") + 1])


def find(query: str) -> list[dict]:
    src = "globalThis.window = globalThis;\n" + (ROOT / "docs" / "og" / "site-index.js").read_text(encoding="utf-8") + (ROOT / "docs" / "og" / "search.js").read_text(encoding="utf-8")
    out = subprocess.run([node, "-"], input=src + f"\nconsole.log(JSON.stringify(OGSEARCH.find(OG_INDEX, {json.dumps(query)})));", capture_output=True, text=True, timeout=60, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-400:]
    return json.loads(out.stdout)


def test_the_list_has_every_page_and_its_sections_and_every_link_exists():
    rows = index()
    pages = [r for r in rows if r["k"] == "page"]
    assert sorted(r["u"] for r in pages) == sorted(h for _, items in site_nav.GROUPS for h, _ in items)
    assert site_nav.index() == rows                                         # the file is what the generator writes now
    sections = [r for r in rows if r["k"] == "section"]
    assert len(sections) >= 40 and all(r["p"] and r["g"] and "#" in r["u"] for r in sections)
    for r in sections:
        page, anchor = r["u"].split("#")
        html = (ROOT / "docs" / ("index.html" if page in ("./", "") else page)).read_text(encoding="utf-8")
        drawn = "og/nn-derive.js" in html or "og/nn-pipeline.js" in html or anchor.startswith("step-")   # these pages write their sections when they open
        assert f'id="{anchor}"' in html or drawn, r["u"]
    book = (ROOT / "docs" / "build-book.js").read_text(encoding="utf-8")
    steps = [r for r in sections if r["u"].startswith("build.html#step-")]
    assert len(steps) == book.count('"refTitle":') > 20                     # one entry per step of the build book
    assert any(r["u"] == "derivation.html#round-1" for r in sections) and any(r["u"] == "pipeline.html#p-encode" for r in sections)
    assert not any("<" in r["t"] or "&amp;" in r["t"] for r in rows)        # plain text, ready to show


@needs_node
def test_words_find_pages_and_sections_pages_first():
    got = find("wiring")
    assert got and got[0]["u"] == "wiring.html" and got[0]["k"] == "page"
    assert any(r["u"].startswith("pipeline.html#") for r in find("encode"))
    both = find("passport every step")                                       # every word must be there, in any order
    assert both and both[0]["u"] == "pipeline.html"
    assert find("  ") == [] and find("zzzqqq") == [] and len(find("a")) <= 12
    assert find("WIRING")[0]["u"] == "wiring.html"                          # capitals do not matter
    bearing = find("bearing")                                               # a word from a build step's text finds the step
    assert bearing and all(r["u"].startswith("build.html#step-") for r in bearing[:1]) or any(r["u"].startswith("build.html#step-") for r in bearing)
    assert find("camera") and all("x" not in r or isinstance(r["x"], str) for r in find("camera"))
    assert all(set(r) >= {"t", "u", "g", "k"} for r in got)


def test_every_page_has_the_search_button_the_dialog_and_the_scripts():
    for page in sorted((ROOT / "docs").glob("*.html")):
        html = page.read_text(encoding="utf-8")
        head = html[html.index("<!-- sitenav -->"):html.index("<!-- /sitenav -->")]
        assert 'data-search' in head and 'id="sn-search"' in head and 'role="combobox"' in head and 'role="listbox"' in head, page.name
        assert html.index("og/site-index.js") < html.index("og/search.js"), page.name
        assert head.count("<dialog") == 1 and 'for="sn-q"' in head, page.name
    css = (ROOT / "docs" / "og" / "nav.css").read_text(encoding="utf-8")
    assert ".sn-dialog" in css and "::backdrop" in css and "prefers-reduced-motion" in css
    js = (ROOT / "docs" / "og" / "search.js").read_text(encoding="utf-8")
    assert '"/"' in js and "aria-activedescendant" in js and "showModal" in js
