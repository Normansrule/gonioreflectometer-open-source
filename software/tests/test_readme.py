"""The README stays a short first page: what it is, where to click, status, cost, build table, quick commands.
The long generated tables live one click away in BOM.md and WIRING.md."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text(encoding="utf-8")


def test_readme_is_short():
    assert len(README.splitlines()) <= 150


def test_long_tables_live_in_their_own_files():
    for mark in ("bom-electronics", "bom-mechanical", "bom-printed", "bom-tools", "wiring"):
        assert f"<!-- {mark}:start -->" not in README
    bom = (ROOT / "BOM.md").read_text(encoding="utf-8")
    for mark in ("bom-electronics", "bom-mechanical", "bom-printed", "bom-tools"):
        a, b = bom.index(f"<!-- {mark}:start -->"), bom.index(f"<!-- {mark}:end -->")
        assert bom[a:b].count("\n|") > 3, mark
    wiring = (ROOT / "WIRING.md").read_text(encoding="utf-8")
    assert wiring.index("<!-- wiring:start -->") < wiring.index("<!-- wiring:end -->")
    assert "SKR Pico port map" in wiring


def test_readme_keeps_what_a_builder_needs_first():
    for mark in ("budget", "next", "phases"):
        assert f"<!-- {mark}:start -->" in README
    for link in ("BOM.md", "WIRING.md", "PARTS.md", "wiki/Home.md", "DESIGN.md", "SECURITY.md"):
        assert f"]({link}" in README, link
    assert "make sim" in README and "## Status" in README


def test_readme_links_resolve():
    for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", README) + re.findall(r'src="([^"]+)"', README):
        if not target.startswith(("http", "mailto:")):
            assert (ROOT / target.split("?")[0]).exists(), target
