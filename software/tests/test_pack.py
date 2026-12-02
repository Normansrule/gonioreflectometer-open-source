"""Hand-over zips and `scripts/update.sh`: a zip carries the time it was built, and one older than what the
repository already holds is recognised before it replaces anything (it would undo newer work without a word)."""
import importlib.util
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def tool():
    spec = importlib.util.spec_from_file_location("pack", ROOT / "tools" / "pack.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a_zip_older_than_the_repository_is_recognised(tmp_path):
    pack = tool()
    repo, new, old, plain = (tmp_path / n for n in ("repo", "new", "old", "plain"))
    for d in (repo, new, old, plain):
        d.mkdir()
    pack.write_stamp(repo, when="2026-12-01T10:00:00Z", note="round 5")
    pack.write_stamp(new, when="2026-12-02T09:30:00Z")
    pack.write_stamp(old, when="2026-11-30T09:00:00Z")
    assert pack.compare(new, repo)[0] == "newer" and pack.compare(old, repo)[0] == "older"
    assert pack.compare(repo, repo)[0] == "same"
    assert pack.compare(plain, repo)[0] == "unstamped"          # a zip from before stamps existed: cannot tell
    assert pack.compare(new, plain)[0] == "newer"               # first stamped zip into an unstamped repository
    verdict, theirs, ours = pack.compare(old, repo)
    assert theirs == "2026-11-30T09:00:00Z" and ours == "2026-12-01T10:00:00Z"
    assert pack.read_stamp(repo)["note"] == "round 5"


def test_compare_on_the_command_line_prints_the_verdict_and_both_times(tmp_path):
    import sys
    pack = tool()
    (tmp_path / "a").mkdir(), (tmp_path / "b").mkdir()
    pack.write_stamp(tmp_path / "a", when="2026-11-30T09:00:00Z")
    pack.write_stamp(tmp_path / "b", when="2026-12-01T10:00:00Z")
    out = subprocess.run([sys.executable, str(ROOT / "tools" / "pack.py"), "compare", str(tmp_path / "a"), str(tmp_path / "b")],
                         capture_output=True, text=True, encoding="utf-8")
    assert out.returncode == 0 and out.stdout.split() == ["older", "2026-11-30T09:00:00Z", "2026-12-01T10:00:00Z"]


def test_pack_takes_tracked_and_new_files_and_leaves_out_data_and_ignored_ones(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("git not installed")
    pack = tool()
    repo = tmp_path / "repo"
    (repo / "data" / "run1").mkdir(parents=True)
    (repo / "src").mkdir()
    (repo / ".github").mkdir()
    for name, text in ((".gitignore", "*.log\n"), ("src/a.py", "print(1)\n"), ("src/new.py", "print(2)\n"), ("debug.log", "x\n"),
                       ("data/run1/img.png", "x")):
        (repo / name).write_text(text, encoding="utf-8")
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)      # noqa: E731
    git("init", "-q")
    git("add", ".gitignore", "src/a.py")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "first")
    (repo / "src" / "a.py").unlink()                                   # tracked, deleted since: must not be in the zip
    (repo / "src" / "b.py").write_text("print(3)\n", encoding="utf-8")
    out = pack.pack(repo, tmp_path / "out.zip", note="test", when="2026-12-02T00:00:00Z")
    names = sorted(zipfile.ZipFile(out).namelist())
    top = "Gonioreflectometer-Open-Source/"
    assert names == [top + ".github/build-stamp", top + ".gitignore", top + "src/b.py", top + "src/new.py"]
    assert pack.read_stamp(repo)["time"] == "2026-12-02T00:00:00Z"     # the working tree carries the same stamp as its zip


def test_update_script_checks_the_stamp_before_it_removes_anything():
    text = (ROOT / "scripts" / "update.sh").read_text(encoding="utf-8")
    assert "tools/pack.py" in text and "FORCE" in text
    assert text.index("tools/pack.py") < text.index("git ls-files -z | xargs -0 rm -f")


def test_the_gate_stops_an_older_zip_and_says_how_to_find_the_newest(tmp_path):
    pack = tool()
    repo, zipped = tmp_path / "repo", tmp_path / "zip"
    repo.mkdir(), zipped.mkdir()
    pack.write_stamp(repo, when="2026-12-01T10:00:00Z")
    name = "/mnt/c/Users/a b/Downloads/Gonioreflectometer-Open-Source.zip"
    pack.write_stamp(zipped, when="2026-11-30T09:00:00Z")
    go, lines = pack.gate(zipped, repo, name, "my message")
    text = "\n".join(lines)
    assert not go and "STOP" in text and "2026-11-30T09:00:00Z" in text and "2026-12-01T10:00:00Z" in text
    assert "ls -lt" in text and "FORCE=1" in text and "my message" in text
    assert pack.gate(zipped, repo, name, "m", force=True)[0]                       # the owner can insist
    pack.write_stamp(zipped, when="2026-12-01T10:00:00Z")
    go, lines = pack.gate(zipped, repo, name, "m")
    assert go and "already applied" in lines[0]                                    # same build again: harmless, but say so
    pack.write_stamp(zipped, when="2026-12-02T10:00:00Z")
    go, lines = pack.gate(zipped, repo, name, "m")
    assert go and "2026-12-02T10:00:00Z" in lines[0]
    (zipped / ".github" / "build-stamp").unlink()
    assert pack.gate(zipped, repo, name, "m") == (True, [])                         # no stamp in the zip: nothing to compare
