"""tools/a11y_audit.py: when axe reports a contrast failure, the tool asks the browser for the colours the element
really has. axe misreads text that shares a place on the page with the content of a closed <details> (audit C6)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import a11y_audit as tool  # noqa: E402


def test_contrast_ratio_follows_the_wcag_formula():
    assert abs(tool.contrast((0, 0, 0), (255, 255, 255)) - 21.0) < 0.01
    assert abs(tool.contrast((255, 255, 255), (255, 255, 255)) - 1.0) < 1e-9
    assert abs(tool.contrast((119, 119, 119), (255, 255, 255)) - 4.48) < 0.01          # the well-known just-failing grey


def test_see_through_text_is_mixed_with_what_is_behind_it():
    footer = {"fg": [230, 229, 226], "alpha": 0.7, "bg": [20, 19, 17], "size": 14, "weight": 700, "sure": True}
    ratio, need = tool.real_contrast(footer)
    assert 7.0 < ratio < 8.5 and need == 4.5
    assert tool.misread(footer) is True                                                # axe said 1.2:1; the page shows 7.7:1


def test_a_real_failure_and_an_unsure_case_still_fail():
    grey = {"fg": [150, 150, 150], "alpha": 1.0, "bg": [255, 255, 255], "size": 14, "weight": 400, "sure": True}
    assert tool.misread(grey) is False
    big = {**grey, "size": 24}
    assert tool.real_contrast(big)[1] == 3.0 and tool.misread({**big, "fg": [140, 140, 140]}) is True   # large text needs 3:1
    assert tool.misread({**grey, "fg": [0, 0, 0], "sure": False}) is False             # a picture or a see-through layer behind: not ours to wave through
    assert tool.misread(None) is False
    assert tool.KNOWN_FALSE == [] and "getComputedStyle" in tool.COLOURS_JS


def test_the_app_is_audited_with_a_result_on_screen_and_at_a_phone_size():
    """The result cards (curve, material, passport) are hidden until a run is shown, and a phone shows one section
    at a time. An audit of the app right after connecting looked at neither."""
    src = (ROOT / "tools" / "a11y_audit.py").read_text(encoding="utf-8")
    assert '"plan": "active"' in src and '"/api/passport"' in src            # a run and its passport exist before the page is read
    assert "#pass-body:not([hidden])" in src                                 # and the card is on screen when axe looks
    assert tool.SIZES == {"wide": (1280, 900), "phone": (393, 852)}
    assert '[data-tab="result"]' in src                                      # the phone's Result tab is opened for its own pass


def test_the_folded_tools_are_opened_before_they_are_read():
    """More tools is folded when the page loads. The tool clicked a button inside the fold, the click timed out, and
    the physics twin's playback was reported as "not audited" on a machine where it runs."""
    src = (ROOT / "tools" / "a11y_audit.py").read_text(encoding="utf-8")
    assert src.index("""getElementById('more').open = true""") < src.index('page.click("#twin-plan-run")')


def test_pages_that_draw_themselves_are_audited_once_drawn_and_at_a_phones_width():
    """The two calculation pages write their content after loading (one trains networks first), and on a phone their
    long lines become scroll areas: an audit of the empty page at desktop width missed a list given the role group."""
    assert tool.DRAWN == {"derivation.html": "#summary", "pipeline.html": "#p-passport", "guide.html": "#gd-maths h3"}
    assert set(tool.PHONE_TOO) == {"network.html", "derivation.html", "pipeline.html", "guide.html"}
    src = (ROOT / "tools" / "a11y_audit.py").read_text(encoding="utf-8")
    assert "DRAWN.get(" in src and "wait_for_selector(" in src and "for name in PHONE_TOO" in src
    for script in ("nn-derive.js", "nn-pipeline.js"):                       # a scrolling list keeps its list role
        js = (ROOT / "docs" / "og" / script).read_text(encoding="utf-8")
        assert 'setAttribute("role", "group")' not in js or 'tagName !== "OL"' in js, script
