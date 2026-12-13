"""Audit C1 (docs/audit/2026-12-full-audit.md): a scripted edit once repeated one paragraph 11,623 times in a wiki
page and nothing noticed. Every text source is checked here for the two marks that damage leaves: a file far
larger than its kind ever is, and one long line many times over."""
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KINDS = {".md", ".py", ".yml", ".yaml", ".html", ".css", ".tex", ".js", ".csv", ".sh", ".toml", ".txt", ".bib"}
SKIP = ("exports/", "docs/vendor/", "docs/explore/assets/", "data/", ".git/", ".venv/", "cad/", "node_modules/", "paper/build/",
        "software/build/", "software/dist/", "dist/")
WRITTEN_BY_HAND = {".md", ".py", ".yml", ".yaml", ".html", ".css", ".tex", ".sh", ".toml"}
LIMIT_HAND, LIMIT_ANY = 500_000, 2_000_000        # largest today: phases.yml 190 kB; the CAD model for the browser 0.97 MB
REPEATS = 6                                       # a line over 100 characters appears at most twice today


def sources():
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT).as_posix()
        if path.is_file() and path.suffix in KINDS and not rel.startswith(SKIP) and "/__pycache__/" not in rel and ".egg-info/" not in rel:
            yield rel, path


def test_no_text_source_is_far_larger_than_its_kind():
    for rel, path in sources():
        limit = LIMIT_HAND if path.suffix in WRITTEN_BY_HAND else LIMIT_ANY
        assert path.stat().st_size <= limit, f"{rel}: {path.stat().st_size} bytes (limit {limit}); damaged by an edit?"


def test_no_long_line_is_repeated_many_times():
    seen = 0
    for rel, path in sources():
        if path.stat().st_size > LIMIT_ANY:
            continue
        lines = Counter(ln.strip() for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if len(ln.strip()) > 100)
        if lines:
            line, count = lines.most_common(1)[0]
            assert count <= REPEATS, f"{rel}: one line appears {count} times: {line[:80]}"
        seen += 1
    assert seen > 400                              # the walk really covers the repository


def test_the_check_catches_the_damage_it_was_written_for(tmp_path):
    para = ("Sight lines, from the computer-aided design (CAD) model: geometry only, not a measurement, and well over a hundred characters.\n"
            "- The command fails when the camera or the highlight column of a ring is under 90 %, and names the parts that are in the way.\n\n")
    page = tmp_path / "page.md"
    page.write_text("".join(para + c for c in "A short original page."), encoding="utf-8")       # what str.replace("", para) does
    lines = Counter(ln.strip() for ln in page.read_text(encoding="utf-8").splitlines() if len(ln.strip()) > 100)
    assert lines.most_common(1)[0][1] > REPEATS
