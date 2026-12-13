"""The website's first page stays short enough to scan: long lists fold, the pinned animation can be skipped."""
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs"
HTML = (DOCS / "index.html").read_text(encoding="utf-8")
CSS = (DOCS / "og" / "site.css").read_text(encoding="utf-8")
JS = (DOCS / "og" / "site.js").read_text(encoding="utf-8")


def section(sid: str) -> str:
    return re.search(rf'<section[^>]*id="{sid}".*?</section>', HTML, re.S).group(0)


def test_questions_fold():
    q = section("questions")
    assert len(re.findall(r"<details\b[^>]*>\s*<summary>", q)) >= 6
    assert q.count("<details") == q.count("</details>") and "<dt>" not in q
    assert len(re.findall(r"<details[^>]*\bopen\b", q)) == 1          # the first answer shows what the others hold


def test_pinned_animation_can_be_skipped_and_is_shorter():
    s = section("machine")
    assert re.search(r'<a class="story-skip" href="#drive">[^<]+</a>', s)
    heights = [int(h) for h in re.findall(r"\.story \{[^}]*?height: (\d+)svh", CSS)]
    assert heights and max(heights) <= 480


def test_stage_list_opens_short():
    b = section("build")
    btn = re.search(r'<button[^>]*id="stages-more"[^>]*>', b).group(0)
    assert 'aria-expanded="false"' in btn and 'aria-controls="stage-list"' in btn and 'type="button"' in btn
    assert "stages-more" in JS and "STAGES_SHOWN" in JS


def test_script_and_stylesheet_agree_on_the_story_height():
    wide, narrow = re.search(r"innerWidth > 900 \? ([\d.]+) : ([\d.]+)", JS).groups()
    css = [int(h) for h in re.findall(r"\.story \{[^}]*?height: (\d+)svh", CSS)]
    assert sorted(css, reverse=True) == [round(float(wide) * 100), round(float(narrow) * 100)]


def test_phone_layout_keeps_the_page_short():
    """On a phone the six project panels show four lines each (the button opens the whole page),
    and the footer's site map keeps two columns down to 320 px."""
    phone = re.search(r"@media \(max-width: 600px\) \{[^@]*?\.panel h3 \+ p:not\(\.big\) \{([^}]*)\}", CSS)
    assert phone and "-webkit-line-clamp: 4" in phone.group(1) and "overflow: hidden" in phone.group(1)
    nav = (DOCS / "og" / "nav.css").read_text(encoding="utf-8")
    col = int(re.search(r"nav\.sitemap \{[^}]*minmax\((\d+)px, 1fr\)", nav).group(1))
    assert 2 * col + 16 <= 320 - 2 * 16


def test_the_part_count_shown_before_the_model_loads_is_the_models():
    """Audit R1: the page said 77 parts until the 3D model arrived, then 86."""
    import re
    root = Path(__file__).resolve().parents[2]
    page = (root / "docs" / "index.html").read_text(encoding="utf-8")
    model = (root / "docs" / "og" / "model" / "rig.js").read_text(encoding="utf-8")[:2000]
    shown = int(re.search(r'id="st-parts">(\d+)<', page).group(1))
    assert shown == int(re.search(r'"parts":(\d+)', model).group(1)), "update the number in docs/index.html after `make cad`"


def test_numbers_shown_before_the_script_runs_are_the_generated_ones():
    """The start page carries its numbers twice: as text for the moment before the script runs (or when it cannot),
    and in site-data.js. The text had drifted: 138 steps, 95 hours, $569 against 163, 219 and $504."""
    import json
    import re
    root = Path(__file__).resolve().parents[2]
    page = (root / "docs" / "index.html").read_text(encoding="utf-8")
    site = json.loads((root / "docs" / "site-data.js").read_text(encoding="utf-8").split("window.SITE = ", 1)[1].rstrip().rstrip(";"))
    want = {"n-parts": site["parts"], "n-steps": site["steps"], "n-hours": int(site["hours"] + 0.5), "n-cost": int(site["plan_usd"] + 0.5)}   # as Math.round in the page
    for ident, value in want.items():
        m = re.search(rf'id="{ident}" data-count="(\d+)"[^>]*>\$?(\d+)<', page)
        assert m and int(m.group(1)) == value == int(m.group(2)), f"{ident}: page {m and m.groups()}, generated {value} (run `make build`)"
    assert f"Planned cost: ${site['plan_usd']:,.2f}" in page and f"hard cap of ${site['cap_usd']:,.0f}" in page
