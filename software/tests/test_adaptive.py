"""Adaptive sampling (stage 17, M46): measure a coarse grid of angles, then only where neighbours differ."""
import json
import math

import pytest

from opengonio.gantry.config import load_config
from opengonio.plans import adaptive
from opengonio.plans.hemisphere import isotropic, reachable

CFG = load_config().with_phase(9)                      # tilt and spin built: out-of-plane poses exist


def lobe(width=8.0):
    """A stand-in material: flat 0.1 everywhere plus a mirror-direction highlight `width` degrees wide."""
    def f(node):
        ti, tr, dp = node
        off = math.hypot(tr - ti, (180.0 - dp) * math.sin(math.radians(max(ti, 1.0))))
        return 0.1 + 5.0 * math.exp(-(off / width) ** 2)
    return f


def measure_with(f, asked=None):
    def measure(items):
        if asked is not None:
            asked.append([n for n, _ in items])
        return [f(n) for n, _ in items]
    return measure


def test_the_first_pass_is_the_coarse_grid():
    asked = []
    adaptive.run(CFG, measure_with(lambda n: 1.0, asked), start=30.0, finest=7.5)
    assert len(asked) == 1                                        # a surface that looks the same everywhere: one pass
    assert len(asked[0]) == len(isotropic(CFG, 30.0))             # the same poses as `capture isotropic --step 30`


def test_extra_poses_go_where_the_value_changes():
    res = adaptive.run(CFG, measure_with(lobe()), start=30.0, finest=7.5, ratio=0.2)
    coarse = set(res["passes"][0]["nodes"])
    added = [n for n in res["values"] if n not in coarse]
    assert added
    near = [n for n in added if abs(n[1] - n[0]) <= 30 and n[2] >= 120]       # around the mirror direction
    assert len(near) >= 0.8 * len(added), (len(near), len(added))
    assert not [n for n in added if n[2] <= 60 and n[1] - n[0] >= 30]         # nothing far from the highlight


def test_refinement_stops_at_the_finest_spacing_and_never_repeats_a_pose():
    res = adaptive.run(CFG, measure_with(lobe(3.0)), start=30.0, finest=7.5, ratio=0.2)
    nodes = list(res["values"])
    assert len(nodes) == len(set(nodes))
    assert [p["step"] for p in res["passes"]] == [30.0, 15.0, 7.5][:len(res["passes"])]
    assert all(abs(c / 7.5 - round(c / 7.5)) < 1e-9 for n in nodes for c in n)   # every angle on the 7.5 degree lattice
    assert res["shots"] == len(nodes) == sum(p["shots"] for p in res["passes"])


def test_every_pose_is_one_the_machine_can_reach():
    seen = []
    adaptive.run(CFG, lambda items: (seen.extend(items), [lobe()(n) for n, _ in items])[1], start=30.0, finest=7.5)
    assert seen and all(reachable(CFG, pose) for _, pose in seen)
    assert all(n[0] <= n[1] for n, _ in seen)                     # reciprocity: theta_i <= theta_r only


def test_a_pose_that_gave_no_value_is_left_out_of_the_comparison():
    """Clipped or masked shots come back as None: no refinement is built on them, and they are not asked again."""
    asked = []

    def measure(items):
        asked.extend(n for n, _ in items)
        return [None if n == (30.0, 30.0, 180.0) else lobe()(n) for n, _ in items]
    res = adaptive.run(CFG, measure, start=30.0, finest=15.0)
    assert asked.count((30.0, 30.0, 180.0)) == 1
    assert (30.0, 30.0, 180.0) not in res["values"] and res["no_value"] == [(30.0, 30.0, 180.0)]


def test_refine_compares_neighbours_one_step_apart_only():
    v = {(30.0, 30.0, 180.0): 5.0, (30.0, 60.0, 180.0): 0.1, (30.0, 60.0, 150.0): 0.1, (60.0, 60.0, 180.0): 4.0}
    mids = set(adaptive.refine(v, 30.0, 0.2))
    assert (30.0, 45.0, 180.0) in mids and (45.0, 60.0, 180.0) in mids       # big steps along theta_r and theta_i
    assert (30.0, 60.0, 165.0) not in mids                                   # 0.1 next to 0.1: nothing to resolve
    assert adaptive.refine(v, 30.0, 60.0) == []                              # a huge threshold: nothing differs enough


# --- on the simulated machine, through the command line ------------------------------------------------------------

@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    """A calibrated simulated machine with the tilt axis, one adaptive run and one full 15 degree grid of 'plastic'."""
    import re
    from pathlib import Path

    from opengonio.cli import main
    d = tmp_path_factory.mktemp("adaptive")
    src = (Path(__file__).resolve().parents[1] / "config" / "machine.yaml").read_text(encoding="utf-8")
    cfgfile = d / "machine.yaml"
    cfgfile.write_text(re.sub(r"installed_phase: \d+", "installed_phase: 9", src, count=1), encoding="utf-8")
    c = ["--config", str(cfgfile), "--cal", str(d / "calibration.yaml")]
    for what in ("dark", "linearity", "white"):
        assert main(c + ["--sim", "ptfe", "capture", what, "--out", str(d / what)]) == 0
        assert main(c + ["calibrate", what, str(d / what)]) == 0
    assert main(c + ["--sim", "plastic", "capture", "adaptive", "--finest", "15", "--out", str(d / "adaptive")]) == 0
    assert main(c + ["--sim", "plastic", "capture", "isotropic", "--step", "15", "--out", str(d / "full")]) == 0
    assert main(c + ["curve", str(d / "full")]) == 0
    return d, c


def test_capture_adaptive_writes_its_passes_and_one_curve(sim):
    import csv
    d, _ = sim
    info = json.loads((d / "adaptive" / "adaptive.json").read_text(encoding="utf-8"))
    assert [p["step"] for p in info["passes"]] == [30.0, 15.0]
    assert info["passes"][0]["shots"] == 20 and info["shots"] == sum(p["shots"] for p in info["passes"])
    for p in info["passes"]:
        man = json.loads((d / "adaptive" / p["folder"] / "manifest.json").read_text(encoding="utf-8"))
        assert man["status"] == "finished" and len(man["shots"]) == p["shots"]
    rows = list(csv.DictReader((d / "adaptive" / "curve.csv").open(encoding="utf-8")))
    assert len(rows) == info["shots"] and [int(r["i"]) for r in rows] == list(range(len(rows)))
    without = [r for r in rows if not r["brdf_per_sr"]]                        # absolute values: the fit can use them;
    assert len(without) == info["no_value"] <= 2                               # a clipped highlight shot is counted
    assert all(r["valid"] == "clipped" for r in without)
    assert info["full_grid_step"] == 15.0 and info["full_grid_shots"] == 176 and info["simulated"] is True


def test_adaptive_run_fits_like_the_full_grid_with_a_third_of_the_shots_on_the_simulator(sim):
    """The design target of M46.1, on the simulated 'plastic' only: nothing here was measured on a machine."""
    from opengonio.fit import fit_run
    d, _ = sim
    info = json.loads((d / "adaptive" / "adaptive.json").read_text(encoding="utf-8"))
    few, full = fit_run(d / "adaptive"), fit_run(d / "full")
    assert info["shots"] * 3 <= info["full_grid_shots"], info["shots"]
    for k in ("base_color", "roughness", "metallic"):
        assert few[k] == pytest.approx(full[k], abs=0.02), (k, few[k], full[k])


def test_a_matte_surface_ends_after_the_coarse_pass_and_the_cost_of_a_regular_grid_is_still_reported(sim):
    """Nothing differs by 20 % on a matte surface: 20 shots. The comparison stays the regular grid at `finest`."""
    from opengonio.cli import main
    d, c = sim
    assert main(c + ["--sim", "matte", "capture", "adaptive", "--out", str(d / "matte")]) == 0
    info = json.loads((d / "matte" / "adaptive.json").read_text(encoding="utf-8"))
    assert [p["shots"] for p in info["passes"]] == [20]
    assert info["full_grid_step"] == 7.5 and info["full_grid_shots"] == 1223


def test_adaptive_needs_the_tilt_axis(tmp_path, capsys):
    from opengonio.cli import main
    with pytest.raises(SystemExit):
        main(["--cal", str(tmp_path / "c.yaml"), "--sim", "plastic", "capture", "adaptive", "--out", str(tmp_path / "a")])
    assert "tilt axis" in capsys.readouterr().err
