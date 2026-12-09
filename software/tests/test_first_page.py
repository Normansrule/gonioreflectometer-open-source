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
