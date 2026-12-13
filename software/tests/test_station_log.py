"""The standalone station has no screen but a 4-line OLED. What it does must also reach its log (journalctl on the
Pi), in full, so a failed build step can be diagnosed; and the steps must say what to do when they fail."""
import re
from pathlib import Path

import yaml

from test_machine import _station, cfg  # noqa: F401  (the fixture)

ROOT = Path(__file__).resolve().parents[2]


def test_job_start_finish_and_stop_reach_the_log(tmp_path, cfg, capsys):
    st, hub, saved, json = _station(tmp_path, cfg)
    st.handle("BTN", "START")
    for _ in range(100):
        st.tick()
    out = capsys.readouterr().out
    assert re.search(r"station: start Mirror check 30: \d+ poses -> .*Mirror_check_30", out)
    assert re.search(r"station: finished Mirror check 30: \d+ shots", out)
    st.handle("BTN", "START")
    for _ in range(20):
        st.tick()
    st.handle("BTN", "STOP")
    out = capsys.readouterr().out
    assert "station: aborted Mirror check 30: stopped" in out and str(st.run_dir) in out


def test_an_error_reaches_the_log_uncut(tmp_path, cfg, capsys):
    """The OLED shows 21 characters of it; the log must carry the whole message."""
    st, hub, saved, json = _station(tmp_path, cfg)
    long = "camera frame could not be saved: no space left on device (/home/pi/opengonio-data)"

    def broken(pose, name):
        raise OSError(long)
    st.handle("BTN", "START")
    st.shoot = broken
    for _ in range(40):
        st.tick()
    out = capsys.readouterr().out
    assert f"station: error Mirror check 30: OSError: {long}" in out
    assert long[:60] not in hub.sent[-1]                                  # the screen had no room for it


def test_service_does_not_hold_the_log_back():
    """Python buffers its output when it is not a terminal: without this the 'station ready' line of step M41.3
    would not show in journalctl until the buffer filled."""
    unit = (ROOT / "scripts" / "station.sh").read_text(encoding="utf-8")
    assert "'Environment=PYTHONUNBUFFERED=1'" in unit
    assert 'print("station ready: NEXT chooses a job, START runs it", flush=True)' in (ROOT / "software/src/opengonio/cli.py").read_text(encoding="utf-8")


def test_station_steps_say_what_to_do_when_they_fail():
    y = yaml.safe_load((ROOT / ".github" / "phases.yml").read_text(encoding="utf-8"))
    steps = {}

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("id"), str) and re.fullmatch(r"M4[123]\.\d", o["id"]):
                steps[o["id"]] = o
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(y)
    assert sorted(steps) == ["M41.1", "M41.2", "M41.3", "M42.1", "M42.2", "M43.1"]
    for i, s in steps.items():
        assert len(s.get("fail") or []) >= 2, i
