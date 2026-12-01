"""A run records when each shot was taken and how long its move took: what the physics twin is compared with."""
import json

from opengonio.cli import main


def test_run_record_carries_shot_times_move_durations_and_the_simulated_flag(tmp_path):
    out = tmp_path / "run"
    assert main(["--cal", str(tmp_path / "cal.yaml"), "--sim", "mirror", "capture", "mirror", "--theta", "30", "--out", str(out)]) == 0
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert man["simulated"] is True                               # the offline stand-in, not a controller
    shots = man["shots"]
    assert len(shots) == man["planned"]
    ts = [s["t"] for s in shots]
    assert all(isinstance(t, float) for t in ts) and ts == sorted(ts)
    assert all(isinstance(s["move_s"], float) and s["move_s"] >= 0 for s in shots)
    assert "t" in man["reference"]["start"] and "move_s" in man["reference"]["end"]
