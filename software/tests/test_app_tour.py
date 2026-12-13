"""First-run tour of the control app: seven short steps that name each panel. Offered once, never forced, usable from
the keyboard and with a screen reader, remembered once seen. Structure is tested here; the flow was walked in Chrome
and WebKit by hand."""
import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[2] / "software/src/opengonio/app/static"
HTML = (STATIC / "index.html").read_text(encoding="utf-8")
JS = (STATIC / "app.js").read_text(encoding="utf-8")
CSS = (STATIC / "app.css").read_text(encoding="utf-8")


def steps():
    block = JS[JS.index("const TOUR = ["):]
    block = block[:block.index("\n  ];")]
    return re.findall(r'\{ target: "([\w-]+)", tab: (null|"\w+"), title: "([^"]+)",\s*text: "([^"]+)" \}', block)


def test_every_step_points_at_a_panel_that_exists_and_says_little():
    s = steps()
    assert 5 <= len(s) <= 7
    for target, tab, title, text in s:
        assert f'id="{target}"' in HTML, target
        assert tab in ("null", '"move"', '"view"', '"capture"', '"result"', '"more"')
        assert 3 <= len(title) <= 30 and 40 <= len(text) <= 260, title       # a tour, not a manual
    assert {t for t, *_ in s} >= {"devices", "guide", "controls", "exhibit", "runs", "results", "sensors"}
    assert f"{len(s)} short steps".capitalize() in HTML.replace("Seven", "7").replace("Six", "6")   # the offer says how many
    assert any("Esc" in text and "Stop" in text for *_, text in s)            # the one thing to know before anything moves


def test_dialog_is_a_real_dialog_with_named_controls():
    d = re.search(r'<dialog class="tour" id="tour" aria-labelledby="tour-h" aria-describedby="tour-text">.*?</dialog>', HTML, re.S).group(0)
    assert re.search(r'<h2 id="tour-h" tabindex="-1">', d)                    # focus lands here on every step, so it is read out
    assert 'id="tour-n"' in d and 'id="tour-text"' in d
    for i, label in (("tour-back", "Back"), ("tour-next", "Next"), ("tour-close", "Skip the tour")):
        assert re.search(rf'<button[^>]*type="button"[^>]*id="{i}"[^>]*>{label}</button>', d), i
    assert "showModal()" in JS and '$("tour").addEventListener("close"' in JS  # Esc closes a modal dialog by itself; closing is remembered


def test_offered_once_and_never_forced():
    assert re.search(r'<p class="tour-offer" id="tour-offer" hidden>', HTML)
    assert 'id="tour-start"' in HTML and 'id="tour-dismiss"' in HTML and 'id="tour-open"' in HTML
    assert JS.count('"opengonio-tour"') >= 2                                  # read and written
    start = JS[JS.index("function tourOffer("):][:700]
    assert "showModal" not in start                                           # the first visit shows an offer, not the dialog


def test_the_panel_in_question_is_shown_marked_and_scrolled_without_forced_motion():
    show = JS[JS.index("function tourShow("):][:1400]
    assert "showTab(" in show and "tourMark(" in show and "scrollIntoView" in show and 'classList.add("tour-on")' in JS
    assert "prefers-reduced-motion" in show
    assert re.search(r"\.tour-on \{[^}]*outline:", CSS) and "dialog.tour" in CSS
    assert re.search(r"dialog\.tour::backdrop \{[^}]*background:", CSS)


def test_closing_the_tour_leaves_the_page_as_it_was():
    close = JS[JS.index('$("tour").addEventListener("close"'):][:600]
    assert "tourWas.more" in close and "showTab(tourWas.tab)" in close
