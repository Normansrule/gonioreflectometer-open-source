"""Website navigation: one definition (tools/site_nav.py) written into every page by `make build`.

Before: three different headers; four pages (lab, light, render, AR and VR) had no link to any other page except the
logo, and light.html was in no menu at all.
"""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import site_nav  # noqa: E402

PAGES = sorted((ROOT / "docs").glob("*.html"))


def block(text: str, name: str) -> str:
    return text.split(f"<!-- {name} -->", 1)[1].split(f"<!-- /{name} -->", 1)[0]


def test_every_page_is_in_the_menu_once_and_every_menu_entry_exists():
    local = [href for _, items in site_nav.GROUPS for href, _ in items if not href.startswith("http")]
    assert len(local) == len(set(local))
    assert {p.name for p in PAGES} == {("index.html" if h == "./" else h) for h in local if h.endswith(".html") or h == "./"}
    for h in local:
        assert (ROOT / "docs" / (h if h != "./" else "index.html")).exists() or (ROOT / "docs" / h / "index.html").exists(), h
    assert [g for g, _ in site_nav.GROUPS] == ["Learn", "Build", "Use", "Project"]          # four words fit a phone


@pytest.mark.parametrize("path", PAGES, ids=lambda p: p.name)
def test_page_carries_the_generated_menu_and_marks_where_you_are(path):
    text = path.read_text(encoding="utf-8")
    assert site_nav.apply(text, path.name) == text, "run `make build` (tools/site_nav.py)"
    head = block(text, "sitenav")
    here = re.findall(r'<a href="([^"]+)" aria-current="page"', head)
    assert here == ["./" if path.name == "index.html" else path.name]
    assert head.count("<summary aria-current=\"true\"") == 1 and head.count("<details name=\"sn\"") == 4
    assert 'aria-label="Site"' in head and "data-theme-toggle" in head
    labels = re.findall(r'<nav[^>]*aria-label="([^"]+)"', text)
    assert len(labels) == len(set(labels)), f"two navigation landmarks with one name: {labels}"
    assert "og/nav.css" in text and "og/nav.js" in text


def test_next_links_walk_the_whole_site_in_one_pass():
    """From the first page, 'Next' reaches every page once and ends at the project map."""
    seen, name = [], "index.html"
    while True:
        seen.append(name)
        m = re.search(r'<a class="next-page" href="([^"]+)"', block((ROOT / "docs" / name).read_text(encoding="utf-8"), "sitefoot"))
        if not m or not m.group(1).endswith(".html"):
            last = m.group(1) if m else None
            break
        name = m.group(1)
        assert name not in seen, "a loop"
    assert sorted(seen) == sorted(p.name for p in PAGES)
    assert seen[:3] == ["index.html", "light.html", "lab.html"] and last == "app/"          # then the app, which is not a page here


def test_sections_of_a_page_keep_their_own_row():
    for name, first in (("lab.html", "#machine"), ("xr.html", "#trainer"), ("render.html", "#path"), ("light.html", "#slow")):
        text = (ROOT / "docs" / name).read_text(encoding="utf-8")
        m = re.search(r'<nav class="onpage" aria-label="On this page">(.*?)</nav>', text, re.S)
        assert m and m.group(1).lstrip().startswith(f'<a href="{first}"'), name
        assert text.index("<!-- /sitenav -->") < m.start() < text.index("<main")


def test_menu_targets_are_big_enough_and_the_menu_works_without_script():
    css = " ".join((ROOT / "docs/og/nav.css").read_text(encoding="utf-8").split())
    rule = lambda sel: css[css.index(sel + " {"):css.index("}", css.index(sel + " {"))]   # noqa: E731
    assert "min-height: 44px" in rule(".sn .menu a") and "min-height: 44px" in rule(".sn summary")
    assert "overflow: visible" in rule(".bar nav.sn, .top nav.sn")                     # the page bars clip their nav: the menus must not be clipped
    js = (ROOT / "docs/og/nav.js").read_text(encoding="utf-8")
    assert "Escape" in js and "<details" not in js                          # script only closes menus; opening is plain HTML


def test_the_first_page_offers_three_ways_in_and_one_of_them_is_the_main_one():
    text = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    acts = re.search(r'<div class="acts">(.*?)</div>', text, re.S).group(1)
    assert re.findall(r'href="([^"]+)"', acts) == ["app/", "build.html", "light.html"]            # try it, build it, understand it
    assert acts.count("btn-light") == 1 and acts.index("btn-light") < acts.index("build.html")    # one amber button: the first
    paths = re.search(r'<section class="paths"[^>]*>(.*?)</section>', text, re.S)
    assert paths and re.findall(r'<a class="path" href="([^"]+)"', paths.group(1)) == ["app/", "build.html", "light.html"]
    assert text.index('class="hero"') < paths.start() < text.index('id="story"' if 'id="story"' in text else "<footer")
    assert all((ROOT / "docs" / h).exists() for h in ("app/index.html", "build.html", "light.html"))


def test_project_map_has_a_way_back_to_the_site():
    """The map is a third-party page without the site header: one fixed link leads home."""
    html = (ROOT / "docs" / "explore" / "index.html").read_text(encoding="utf-8") if "ROOT" in globals() else \
        (__import__("pathlib").Path(__file__).resolve().parents[2] / "docs" / "explore" / "index.html").read_text(encoding="utf-8")
    assert '<a class="og-back" href="../">' in html and "OpenGonio" in html.split('class="og-back"')[1][:80]


def test_project_map_keeps_readable_sizes_and_its_way_home_through_a_rebuild():
    """Audit R9: the map is a third-party dashboard with 10 px text and 19 px buttons. The page adds a few rules, and
    the script that rebuilds the dashboard writes the same block, so a rebuild does not lose them or the link home."""
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    html = (root / "docs" / "explore" / "index.html").read_text(encoding="utf-8")
    script = (root / "scripts" / "explore_dashboard.sh").read_text(encoding="utf-8")
    block = html[html.index("<!-- opengonio additions -->"):html.index("<!-- /opengonio additions -->")]
    assert 'class="og-back"' in block and "font-size: 12px !important" in block and "min-height: 24px" in block
    assert 'text-[10px]' in block and 'text-[11px]' in block
    for line in block.splitlines():
        assert line.strip() in script, f"scripts/explore_dashboard.sh would drop: {line.strip()[:70]}"
