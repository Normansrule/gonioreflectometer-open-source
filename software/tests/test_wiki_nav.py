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


def test_no_wiki_page_has_exploded():
    """A scripted edit once replaced an empty string and repeated a paragraph 11,623 times; every test still passed.
    Pages are a few thousand words: a page ten times its usual size, or one line many times over, is damage."""
    from collections import Counter
    for page in sorted(SRC.glob("*.md")) + sorted(SRC.parent.glob("*.md")):
        text = page.read_text(encoding="utf-8")
        assert len(text) < 400_000, f"{page.name}: {len(text)} characters"
        line, count = Counter(ln for ln in text.splitlines() if len(ln) > 60).most_common(1)[0] if text.strip() else ("", 0)
        assert count <= 6, f"{page.name}: a line appears {count} times: {line[:70]}"
