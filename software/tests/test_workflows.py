"""The GitHub workflows: guards for faults that only show on GitHub."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"


def steps(name):
    doc = yaml.safe_load((WF / name).read_text(encoding="utf-8"))
    return [s for job in doc["jobs"].values() for s in job["steps"]], doc


def test_pages_deploy_survives_a_late_artifact_listing():
    """2026-11-30, runs 46377237107 and the 9abf2d7 push: the artifact was uploaded, and half a second later the deploy
    step listed 0 artifacts and failed. The first attempt may fail; a second one, after a wait, decides the job."""
    st, doc = steps("pages.yml")
    deploys = [s for s in st if str(s.get("uses", "")).startswith("actions/deploy-pages@")]
    assert len(deploys) == 2
    first, second = deploys
    assert first.get("continue-on-error") is True and first["id"] == "deploy"
    assert "steps.deploy.outcome == 'failure'" in second["if"] and second.get("continue-on-error") is not True
    waits = [s for s in st if "sleep" in str(s.get("run", ""))]
    assert len(waits) == 1 and "steps.deploy.outcome == 'failure'" in waits[0]["if"]       # no wait on the normal path
    assert st.index(first) < st.index(waits[0]) < st.index(second)
    url = doc["jobs"]["deploy"]["environment"]["url"]
    assert "steps.deploy.outputs.page_url" in url and f"steps.{second['id']}.outputs.page_url" in url


def test_the_tests_also_run_on_windows_and_macos():
    """ci.yml runs the suite on Linux only. A second workflow runs it where builders use the software."""
    st, doc = steps("platforms.yml")
    job = doc["jobs"]["tests"]
    legs = {(m["os"], m["python"]) for m in job["strategy"]["matrix"]["include"]}
    assert {("windows-latest", "3.12"), ("macos-latest", "3.12")} <= legs
    oldest = re.search(r'requires-python = ">=(\d+\.\d+)"', (ROOT / "software/pyproject.toml").read_text(encoding="utf-8")).group(1)
    assert ("ubuntu-24.04", oldest) in legs                                 # the oldest Python the package says it takes
    assert any("matrix.python" in str(s.get("with", {})) for s in st)
    assert job["strategy"]["fail-fast"] is False                           # one system failing must not hide the other
    assert job.get("continue-on-error") is not True                        # a failure there shows as a failure
    runs = " ".join(str(s.get("run", "")) for s in st)
    assert "pytest" in runs and "mujoco" in runs                           # the same suite, twin included
    assert "opengonio controller flash" in runs and "opengonio --sim mirror" in runs   # and the commands, on that console


def test_packed_app_start_and_physics_twin_are_required_on_all_three_systems():
    """Proven on GitHub on 2026-12-01 (commit 0fabc8b): the packed app answered and simulated one move with the
    physics twin on Windows, macOS and Linux. From then on a failure of either stops the build."""
    st, _ = steps("desktop.yml")
    smoke = [s for s in st if "/api/state" in str(s.get("run", ""))]
    assert len(smoke) == 1 and "if" not in smoke[0] and smoke[0].get("continue-on-error") is not True
    run = smoke[0]["run"]
    assert "OpenGonio.app/Contents/MacOS/OpenGonio" in run and "OpenGonio.exe" in run       # one step, three layouts
    assert "/api/twin" in run and "assert t.get('available')" in run and "::warning::" not in run
