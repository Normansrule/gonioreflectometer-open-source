"""The measuring loop on the machine: `opengonio capture active`. The five networks choose each round's shots.
Simulated machine only; nothing here is a measurement."""
import csv
import json
import re
from pathlib import Path

import numpy as np
import pytest

from opengonio.cli import main
from opengonio.passport import passport, planner
from opengonio.plans import active


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    """A calibrated simulated machine with all four axes and one active run of 'plastic' (64 shots at most)."""
    d = tmp_path_factory.mktemp("active")
    src = (Path(__file__).resolve().parents[1] / "config" / "machine.yaml").read_text(encoding="utf-8")
    cfgfile = d / "machine.yaml"
    cfgfile.write_text(re.sub(r"installed_phase: \d+", "installed_phase: 9", src, count=1), encoding="utf-8")
    c = ["--config", str(cfgfile), "--cal", str(d / "calibration.yaml")]
    for what in ("dark", "linearity", "white"):
        assert main(c + ["--sim", "ptfe", "capture", what, "--out", str(d / what)]) == 0
        assert main(c + ["calibrate", what, str(d / what)]) == 0
    assert main(c + ["--sim", "plastic", "capture", "active", "--budget", "64", "--out", str(d / "run")]) == 0
    return d, c


def test_the_loop_measures_a_seed_round_then_rounds_of_sixteen(sim):
    d, _ = sim
    info = json.loads((d / "run" / "active.json").read_text(encoding="utf-8"))
    assert info["plan"] == "active" and info["status"] == "finished" and info["simulated"] is True
    assert [p["shots"] for p in info["passes"]] == [32, 16, 16] and [p["round"] for p in info["passes"]] == [0, 1, 2]
    assert info["shots"] == 64 and info["budget"] == 64 and info["stopped_by"] == "budget"
    assert all(set(p) >= {"round", "shots", "folder", "mean_spread"} for p in info["passes"])
    for p in info["passes"]:
        man = json.loads((d / "run" / p["folder"] / "manifest.json").read_text(encoding="utf-8"))
        assert man["status"] == "finished" and len(man["shots"]) == p["shots"]       # each round is an ordinary, verified run
    rows = list(csv.DictReader((d / "run" / "curve.csv").open(encoding="utf-8")))
    assert len(rows) == 64 and [int(r["i"]) for r in rows] == list(range(64))
    pairs = {(r["theta_i"], r["theta_r"], r["delta_phi"]) for r in rows}
    assert len(pairs) == 64                                                           # no direction measured twice


def test_later_rounds_go_where_the_networks_were_unsure(sim):
    d, _ = sim
    info = json.loads((d / "run" / "active.json").read_text(encoding="utf-8"))
    assert info["passes"][-1]["mean_spread"] < info["passes"][0]["mean_spread"]      # the picture got firmer
    assert info["note"].startswith("simulated machine")


def test_an_active_run_becomes_a_passport(sim):
    d, _ = sim
    p = passport.make(d / "run")
    assert p["scan"]["samples"] >= 60 and p["scan"]["near_mirror"] >= 8 and p["scan"]["relative"] is False
    assert p["finish"]["class"] and p["pbr"]["roughness"] > 0


def test_the_loop_stops_early_when_told_and_records_it(sim, tmp_path):
    from opengonio.gantry.config import load_config
    d, c = sim
    cfg = load_config(c[1])
    calls = []

    def measure(items):
        calls.append(len(items))
        if len(calls) == 2:
            raise RuntimeError("camera unplugged")
        return [0.2 + 0.01 * k for k in range(len(items))]
    with pytest.raises(RuntimeError):
        active.run(cfg, measure, budget=96)
    assert calls == [32, 16]
    out = active.run(cfg, lambda items: [0.2 + 0.001 * k for k in range(len(items))], budget=48, tau=10.0)
    assert out["stopped_by"] == "uncertainty" and out["shots"] == 32                  # a threshold already met after the seed round


def test_active_needs_the_tilt_axis_and_a_sane_budget(tmp_path, capsys):
    with pytest.raises(SystemExit) as stop:
        main(["--sim", "plastic", "capture", "active", "--out", str(tmp_path / "x")])
    assert stop.value.code == 2 and "tilt axis" in capsys.readouterr().err
    with pytest.raises(ValueError, match="at least 48"):
        active.run(None, lambda items: [], budget=20)


def test_the_simulated_machine_can_be_given_every_axis_from_the_command_line(tmp_path, capsys):
    """machine.yaml says what is built (stage 6: no tilt axis), and the command line's simulator followed it: the
    plans that need the tilt axis could be tried in the app, whose simulator has every axis, but not here."""
    out = tmp_path / "run"
    assert main(["--cal", str(tmp_path / "c.yaml"), "--sim", "plastic", "--all-axes", "capture", "active", "--budget", "48", "--out", str(out)]) == 0
    info = json.loads((out / "active.json").read_text(encoding="utf-8"))
    assert info["simulated"] is True and info["shots"] == 48
    capsys.readouterr()
    with pytest.raises(SystemExit) as stop:                                        # a real machine has the axes it has
        main(["--dry-run", "--all-axes", "capture", "active", "--out", str(tmp_path / "y")])
    assert stop.value.code == 2 and "--sim" in capsys.readouterr().err
    with pytest.raises(SystemExit):                                                # without the flag: refused, and told how
        main(["--sim", "plastic", "capture", "active", "--out", str(tmp_path / "z")])
    assert "--all-axes" in capsys.readouterr().err
