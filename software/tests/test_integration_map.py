"""A feature is part of the project when every front door leads to it (December audit, C4: the material passport
had a command and a wiki page, and nothing else pointed at it). Front doors: the README, the start page, the website
menu, the project map with its tour, the wiki's sidebar, the stage list, the command line's help, the control app."""
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_the_readme_points_at_the_passport_and_at_the_network_page():
    text = read("README.md")
    assert "(wiki/Material-passport.md)" in text and "/network.html)" in text
    assert "M56 Material passport" in text                                 # the build table lists its milestone
    status = text[text.index("## Status"):text.index("## Cost")]
    row = next((line for line in status.splitlines() if line.startswith("| Material passport")), "")
    assert "simulated" in row and "not trained" in row                     # the status table says what it rests on


def test_the_start_page_has_a_panel_for_the_passport_that_says_what_it_rests_on():
    page = read("docs/index.html")
    whole = page[page.index('id="whole"'):page.index('id="evidence"')]
    m = re.search(r'<article class="panel[^"]*"[^>]*>\s*<h3>A material passport</h3>(.*?)</article>', whole, re.S)
    assert m, "a panel under 'Every part of the project'"
    body = m.group(1)
    assert 'href="network.html"' in body and 'href="app/"' in body
    assert re.search(r'<p class="tag">[^<]*Simulated[^<]*not trained', body)   # the same honesty line as its neighbours
    assert "material passport" in whole[:whole.index('<div class="panels">')]  # and the lead sentence counts it in


def test_the_website_menu_and_the_wiki_sidebar_list_it():
    import site_nav
    pages = [page for group in site_nav.GROUPS for page in group[1]] if isinstance(site_nav.GROUPS[0], (tuple, list)) else site_nav.GROUPS
    assert "network.html" in json.dumps(pages) and "network.html" in json.dumps(site_nav.PATH)
    assert "Material-passport" in read("wiki/src/_Sidebar.md")


def test_the_project_map_has_the_idea_its_files_and_a_tour_step():
    import explore_graph as eg
    assert "passport" in eg.IDEAS and len(eg.IDEA_LINKS["passport"]) >= 4
    graph = json.loads(read("docs/explore/knowledge-graph.json"))
    ids = {n["id"] for n in graph["nodes"]}
    assert "concept:passport" in ids and set(eg.IDEA_LINKS["passport"]) <= ids
    linked = {e["target"] for e in graph["edges"] if e["source"] == "concept:passport"}
    assert {"file:software/src/opengonio/passport/passport.py", "file:software/src/opengonio/plans/active.py"} <= linked
    steps = [s for s in graph["tour"] if "concept:passport" in s["nodeIds"]]
    assert len(steps) == 1 and "simulated" in steps[0]["description"].lower()
    assert f"({len(graph['tour'])}-step tour)" in read("README.md")           # the README's count is the map's


def test_the_stage_list_has_its_steps_and_the_command_line_lists_it():
    phases = yaml.safe_load(read(".github/phases.yml"))
    m = next(m for m in phases["milestones"] if m["title"] == "Material passport")
    assert m["stage"] == "17-upgrades" and [s["title"] for s in m["steps"]] == ["Passport of a run", "Active capture", "Change between two dates"]
    assert all(s["verify"] and s["fail"] and s["record"] for s in m["steps"])
    assert any("Not yet measured on a machine" in v or "Not run on a machine" in v for s in m["steps"] for v in s["verify"])
    from opengonio import cli
    src = Path(cli.__file__).read_text(encoding="utf-8")
    assert re.search(r'\("Measure", \[[^\]]*"passport"', src) and '"active"' in src and "--all-axes" in src


def test_the_control_app_and_its_web_demo_carry_the_card():
    for page in ("software/src/opengonio/app/static/index.html", "docs/app/index.html"):
        html = read(page)
        assert 'id="run-pass"' in html and 'data-tab="result"' in html, page
    assert read("software/src/opengonio/app/static/app.js") == read("docs/app/app.js")
    assert read("software/src/opengonio/app/static/app.css") == read("docs/app/app.css")


def test_the_readme_picture_of_the_app_is_taken_with_a_result_and_a_passport_on_screen():
    """The README showed the app as it was in early November: three plans, no step guide, the curve in a column.
    The picture's recipe and its description are kept in step here; the picture itself is retaken by hand."""
    tool = read("tools/readme_screens.py")
    app = tool[tool.index("def app("):tool.index("def main(")]
    assert '[data-plan="active"]' in app and "#pass-make" in app and "#pass-body:not([hidden])" in app
    assert "#spec-read" not in app                                         # that button is inside a closed fold
    assert "--app" in tool and "google-chrome" in tool                     # only the app's pictures; the installed browser if there is one
    alt = re.search(r'<img src="docs/assets/screens/app-dark\.jpg"[^>]*alt="([^"]+)"', read("README.md")).group(1)
    for word in ("step guide", "active", "passport", "simulated"):
        assert word in alt.lower(), word
    inside = re.search(r'<img src="assets/screens/app-light\.jpg" alt="([^"]+)"', read("docs/inside.html")).group(1)
    assert "step guide" in inside and "mirror sweep curve" not in inside   # what the first screen shows now
