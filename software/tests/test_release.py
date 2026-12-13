"""Release steps M45.2 and M45.3: the release script refuses early and cleans up, and the steps say what the
open-hardware certification commits the owner to and what to do when a step fails."""
import re
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SH = (ROOT / "scripts" / "release.sh").read_text(encoding="utf-8")


def step(i):
    found = []

    def walk(o):
        if isinstance(o, dict):
            if o.get("id") == i:
                found.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(yaml.safe_load((ROOT / ".github" / "phases.yml").read_text(encoding="utf-8")))
    return found[0]


def test_script_is_valid_shell_and_checks_before_the_long_build():
    assert subprocess.run(["bash", "-n", str(ROOT / "scripts" / "release.sh")], capture_output=True).returncode == 0
    build = SH.index("make -s all")
    assert SH.index("already exists") < build                    # an existing tag is refused before 5 minutes of building
    assert SH.index("uncommitted changes") < build and SH.count("git status --porcelain") == 2   # before, and again after the build
    assert re.search(r"trap 'rm -f \"\$ZIP\"' EXIT", SH)          # the zip never stays behind, whatever fails
    assert "git ls-remote --exit-code --tags origin" in SH       # a tag that exists only on GitHub counts too


def test_a_stage_without_a_folder_is_refused_at_once(tmp_path):
    out = subprocess.run(["bash", str(ROOT / "scripts" / "release.sh"), "99"], capture_output=True, text=True, cwd=tmp_path)
    assert out.returncode == 1 and "no folder phases/99-" in out.stdout + out.stderr


def test_certification_step_states_the_commitments_and_marks_what_is_unknown():
    s = step("M45.2")
    text = " ".join(s["do"] + s["verify"] + s["fail"])
    for word in ("third-party", "yearly", "BOM.md", "M45.3", "self-certif"):
        assert word in text, word
    assert "[TBD]" in text + str(s.get("wait", ""))               # review time and form fields were not found: said, not guessed
    assert len(s["fail"]) >= 2 and len(s["do"]) >= 4


def test_tag_step_names_what_appears_and_what_can_go_wrong():
    s = step("M45.3")
    text = " ".join(s["do"] + s["verify"] + s["fail"])
    assert "opengonio-v0.16-3d.zip" in text and "desktop" in text and "git checkout v0.16" in text
    assert len(s["fail"]) >= 3
