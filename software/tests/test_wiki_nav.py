"""The wiki sidebar uses the website's four groups and links every page, so no page is an orphan."""
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "wiki" / "src"
SIDE = (SRC / "_Sidebar.md").read_text(encoding="utf-8")


def test_sidebar_groups_match_the_website_menu():
    assert re.findall(r"^\*\*(\w+)\*\*$", SIDE, re.M) == ["Learn", "Build", "Use", "Project"]


def test_every_page_is_in_the_sidebar_once():
    linked = re.findall(r"\(([\w-]+)\.md\)", SIDE)
    pages = sorted(p.stem for p in SRC.glob("*.md") if not p.stem.startswith("_"))
    assert sorted(x for x in linked if not x.startswith(("Appendix", "Bibliography"))) == pages


def test_glossary_writes_out_the_terms_a_newcomer_meets():
    g = (SRC / "Glossary.md").read_text(encoding="utf-8")
    for term in ("BRDF", "Gonioreflectometer", "GGX", "Homing", "PTFE", "Visual hull", "glTF", "Simulated", "Modeled", "Measured"):
        assert re.search(rf"^\| \*\*{term}\b", g, re.M), term
