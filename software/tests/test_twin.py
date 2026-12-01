"""Physics twin (opengonio/twin.py): rigid bodies from the CAD, stepper drives, the controller's motion profile.

Checked against closed forms, not against the machine: nothing here is a measurement. Skipped without MuJoCo.
"""
import math
import re
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("mujoco")

from opengonio.cli import main  # noqa: E402
from opengonio.twin import AXES, Twin, compare_with_run, load_bodies, load_params, profile, trapezoid  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def twin():
    return Twin()


def test_packaged_twin_data_is_the_repository_copy():
    for name in ("twin.yaml", "twin_bodies.json"):
        assert (ROOT / "software/config" / name).read_bytes() == (ROOT / "software/src/opengonio/data" / name).read_bytes(), "run `make build`"


def test_rates_accelerations_and_currents_are_the_firmware_settings():
    text = (ROOT / "firmware/grblhal/settings.txt").read_text(encoding="utf-8")
    val = lambda n: float(re.search(rf"^\${n}=([\d.]+)", text, re.M).group(1))
    for i, k in enumerate(("M4", "M3", "M2", "M1")):                    # X, Y, Z, A
        ax = load_params()["axes"][k]
        assert (ax["max_rate_deg_min"], ax["accel_deg_s2"], ax["run_mA"]) == (val(110 + i), val(120 + i), val(140 + i))


def test_trapezoid_profile_is_continuous_and_ends_on_the_distance():
    for d, v, a in ((180, 10, 30), (2, 10, 30), (0.4, 15, 40)):
        ta, tc, tt = trapezoid(d, v, a)
        assert tt == pytest.approx(d / v + v / a if d >= v * v / a else 2 * math.sqrt(d / a))
        ts = np.linspace(0, tt, 400)
        s = np.array([profile(t, d, v, a) for t in ts])
        assert s[0] == 0 and s[-1] == pytest.approx(d) and np.all(np.diff(s) >= -1e-12)
        assert np.max(np.diff(s) / np.diff(ts)) <= min(v, a * ta) * 1.01


def test_bodies_come_from_the_cad_and_the_model_keeps_their_mass(twin):
    b = load_bodies()
    assert set(b["bodies"]) == {"arm", "table", "tilt", "spin"} and b["zero_z_mm"] == 150.0
    assert float(twin.model.body_mass.sum()) == pytest.approx(sum(x["mass_kg"] for x in b["bodies"].values()), rel=1e-5)
    for body in b["bodies"].values():
        assert np.all(np.linalg.eigvalsh(np.array(body["inertia_kg_m2"])) > 0)


def test_free_tilt_axis_swings_at_the_compound_pendulum_frequency():
    """Motors off, no friction or damping: the tilt group must swing about its axis as a compound pendulum,
    f = sqrt(m g d / J) / (2 pi), with J the inertia about the axis including the reflected rotor."""
    p = load_params()
    p["drive"]["friction_Nm"]["value"] = 0.0
    p["drive"]["damping_ratio"]["value"] = 0.0
    tw = Twin(params=p)
    b = load_bodies()
    ax = b["axes"]["M2"]
    p0, u = np.array(ax["point_mm"]) / 1000, np.array(ax["dir"], float)
    m = sum(b["bodies"][g]["mass_kg"] for g in ax["moves"])
    com = sum(b["bodies"][g]["mass_kg"] * np.array(b["bodies"][g]["com_mm"]) / 1000 for g in ax["moves"]) / m
    r = (com - p0) - ((com - p0) @ u) * u
    d = float(np.linalg.norm(r))
    J = tw.drive["M2"]["inertia_kg_m2"]
    f_expected = math.sqrt(m * 9.81 * d / J) / (2 * math.pi)
    rest = 90.0 - math.degrees(math.atan2(r[0], -r[2])) * (1 if u[1] > 0 else -1)      # machine angle with the centre of mass below the axis
    res = tw.simulate({"M2": rest + 4.0}, {"M2": rest + 4.0}, motors=False, extra_s=6.0, record_every_s=0.002)
    x = res.actual["M2"] - np.mean(res.actual["M2"])
    up = np.nonzero((x[:-1] < 0) & (x[1:] >= 0))[0]
    assert len(up) >= 3
    f_sim = (len(up) - 1) / (res.t[up[-1]] - res.t[up[0]])
    assert f_sim == pytest.approx(f_expected, rel=0.02)


def test_a_normal_move_arrives_on_time_without_losing_steps(twin):
    r = twin.simulate({"M4": 20}, {"M4": 200})
    m = r.metrics
    assert m["move_s"] == pytest.approx(180 / 10 + 10 / 30)                 # feed 600 deg/min, 30 deg/s2
    ax = m["axes"]["M4"]
    assert not m["lost_steps"] and abs(ax["final_error_deg"]) < 0.02 and ax["peak_torque_fraction"] < 0.5
    assert r.actual["M4"][-1] == pytest.approx(200, abs=0.02) and len(r.t) == len(r.commanded["M4"])
    assert np.max(np.abs(r.actual["M4"] - r.commanded["M4"])) < 0.05


def test_coordinated_move_is_paced_by_the_slowest_axis(twin):
    m = twin.simulate({"M4": 90, "M3": 0}, {"M4": 150, "M3": 60}).metrics   # both 60 deg: the 600 deg/min feed limits the path
    L = math.hypot(60, 60)
    assert m["path_deg"] == pytest.approx(L) and m["cruise_deg_s"] == pytest.approx(10.0)
    assert m["accel_deg_s2"] == pytest.approx(30 / (60 / L))                # M4's 30 deg/s2 along the path


def test_an_impossible_acceleration_loses_steps():
    p = load_params()
    p["axes"]["M4"]["accel_deg_s2"] = 60000
    p["axes"]["M4"]["max_rate_deg_min"] = 60000
    m = Twin(params=p).simulate({"M4": 20}, {"M4": 200}, feed_deg_min=60000).metrics
    assert m["lost_steps"] and m["axes"]["M4"]["lost_cycles"] >= 1 and m["axes"]["M4"]["peak_torque_fraction"] > 1


def test_gravity_sag_of_the_tilt_axis_equals_torque_over_stiffness():
    """At rest the stepper is a spring: sag = gravity torque / stiffness. A sample at the zero point sits on the tilt
    axis, so it adds no torque and must not change the sag."""
    p = load_params()
    p["drive"]["friction_Nm"]["value"] = 0.0                                # friction would hide the sag inside its band
    tw, b = Twin(params=p), load_bodies()
    ax = b["axes"]["M2"]
    p0, u = np.array(ax["point_mm"]) / 1000, np.array(ax["dir"], float)
    ang = tw.q("M2", 0.0)                                                   # joint angle of machine angle M2 = 0
    K = np.array([[0, -u[2], u[1]], [u[2], 0, -u[0]], [-u[1], u[0], 0]])
    R = np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K
    torque = 0.0
    for g in ax["moves"]:
        r = R @ (np.array(b["bodies"][g]["com_mm"]) / 1000 - p0)
        torque += float(u @ np.cross(r, [0, 0, -9.81 * b["bodies"][g]["mass_kg"]]))
    expected = math.degrees(abs(torque) / tw.drive["M2"]["stiffness"])
    sag = [abs(Twin(params=p, payload_kg=kg).simulate({"M2": 0}, {"M2": 0}, extra_s=1.5).metrics["axes"]["M2"]["final_error_deg"]) for kg in (0.0, 0.5)]
    assert sag[0] == pytest.approx(expected, rel=0.05) and 0 < sag[0] < 0.1
    assert sag[1] == pytest.approx(sag[0], rel=1e-3)


def test_assumed_parameters_are_listed(twin):
    rows = twin.parameters()
    names = [r["name"] for r in rows if r["assumed"]]
    assert "damping_ratio" in names and "friction_Nm" in names and any("rotor_inertia" in n for n in names)
    assert not next(r for r in rows if r["name"] == "nema17 holding_Nm")["assumed"]


def test_compare_uses_the_recorded_move_durations(twin):
    """Each shot's `move_s` is the measured time of its move; the constant command overhead is found and removed."""
    poses, at, shots = [{"M4": 60}, {"M4": 90}, {"M4": 150}, {"M4": 160}], {"M4": 20.0}, [{"pose": {"M4": 20.0}, "t": 100.0, "move_s": 0.0}]
    for pose in poses:
        shots.append({"pose": dict(pose), "t": shots[-1]["t"] + 9.0, "move_s": twin.simulate(at, pose).metrics["move_s"] + 0.2})
        at = pose
    c = compare_with_run(twin, {"shots": shots, "simulated": False})
    assert c["comparable"] and c["method"] == "move durations" and c["moves"] == 4
    assert c["overhead_s"] == pytest.approx(0.2, abs=1e-6) and c["rms_mismatch_s"] < 1e-6
    assert len(c["rows"]) == 4 and {"path_deg", "predicted_move_s", "measured_s"} <= set(c["rows"][0])


def test_compare_skips_moves_that_started_from_a_home_switch(twin):
    """An axis sent back to its switch before a shot does not start that move where the last shot ended."""
    m = twin.simulate({"M4": 20.0}, {"M4": 60.0}).metrics["move_s"]
    shots = [{"pose": {"M4": 20.0}, "t": 0.0, "move_s": 0.0}, {"pose": {"M4": 60.0}, "t": 5.0, "move_s": m},
             {"pose": {"M4": 100.0}, "t": 20.0, "move_s": 99.0, "rehomed_before": ["M4"]}, {"pose": {"M4": 60.0}, "t": 30.0, "move_s": m}]
    c = compare_with_run(twin, {"shots": shots})
    assert c["moves"] == 2 and c["skipped_after_rehome"] == 1 and c["worst_mismatch_s"] < 1e-6


def test_compare_falls_back_to_the_gaps_between_shots(twin):
    """Older station records carry only shot times: the gap is move + capture, so the capture time is the overhead."""
    poses = [{"M4": 60}, {"M4": 90}, {"M4": 150}, {"M4": 160}]
    t, shots, at = 100.0, [], {"M4": 20.0}
    for pose in poses:
        t += twin.simulate(at, pose).metrics["move_s"] + 1.25               # 1.25 s of capture after every move
        shots.append({"pose": dict(pose), "t": t})
        at = pose
    c = compare_with_run(twin, {"shots": [{"pose": {"M4": 20.0}, "t": 100.0}] + shots})
    assert c["comparable"] and c["method"] == "gaps between shots" and c["moves"] == 4
    assert c["overhead_s"] == pytest.approx(1.25, abs=1e-6) and c["rms_mismatch_s"] < 1e-6


def test_compare_refuses_a_simulated_run_and_a_run_without_timing(twin):
    shots = [{"pose": {"M4": 20.0}, "t": 1.0, "move_s": 0.0}, {"pose": {"M4": 60.0}, "t": 1.0, "move_s": 0.0}]
    sim = compare_with_run(twin, {"shots": shots, "simulated": True})
    assert sim["comparable"] is False and "simulated" in sim["reason"] and "rms_mismatch_s" not in sim
    old = compare_with_run(twin, {"shots": [{"pose": {"M4": 20.0}}, {"pose": {"M4": 60.0}}]})
    assert old["comparable"] is False and "no timing" in old["reason"]


def test_whole_plan_gives_metrics_keyframes_and_a_summary(twin):
    poses = [{"M4": 60.0, "M3": 30.0}, {"M4": 80.0, "M3": 40.0}, {"M4": 80.0, "M3": 20.0}]
    seen = []
    r = twin.run_plan(poses, keyframe_s=0.25, progress=lambda k, n: seen.append((k, n)))
    assert len(r["moves"]) == 3 and seen == [(1, 3), (2, 3), (3, 3)] and r["stopped"] is False
    t = np.array(r["t"])
    assert np.all(np.diff(t) > 0) and all(len(r["pose"][k]) == len(t) for k in AXES)
    assert r["pose"]["M4"][-1] == pytest.approx(80.0, abs=0.1) and r["pose"]["M3"][-1] == pytest.approx(20.0, abs=0.1)
    assert r["pose"]["M4"][0] == pytest.approx(twin.cfg.axes["M4"].home_deg, abs=0.1)            # starts at home
    s = r["summary"]
    assert s["moves"] == 3 and s["motion_s"] == pytest.approx(sum(m["move_s"] for m in r["moves"]))
    assert s["simulated_s"] == pytest.approx(t[-1], abs=0.3) and s["simulated_s"] > s["motion_s"]
    assert s["lost_steps"] is False and s["lost_moves"] == []
    assert 0 < s["peak_torque_fraction"]["M4"] < 1 and s["peak_lag_deg"]["M3"] > 0
    assert r["boundaries"][0] == 0.0 and len(r["boundaries"]) == 4                                 # where each move starts, and the end


def test_whole_plan_can_be_stopped(twin):
    calls = []

    def stop():
        calls.append(1)
        return len(calls) > 2
    r = twin.run_plan([{"M4": 30.0 + 5 * i} for i in range(6)], stop=stop)
    assert r["stopped"] is True and len(r["moves"]) == 2 and r["summary"]["moves"] == 2


def test_verdict_names_what_is_wrong(twin):
    from opengonio.twin import verdict
    m = load_params()["verdict"]
    assert 0 < m["torque_warn"] < m["torque_fail"] <= 1.0
    good = {"lost_steps": False, "lost_moves": [], "peak_torque_fraction": {"M4": 0.14, "M3": 0.1}, "worst_final_error_deg": {"M4": 0.002, "M3": 0.0}}
    assert verdict(good, 0.1, m)["level"] == "ok"
    hot = {**good, "peak_torque_fraction": {"M4": m["torque_warn"] + 0.01, "M3": 0.1}}
    v = verdict(hot, 0.1, m)
    assert v["level"] == "warn" and "M4" in v["reasons"][0] and "torque" in v["reasons"][0]
    assert verdict({**good, "peak_torque_fraction": {"M4": m["torque_fail"] + 0.01}}, 0.1, m)["level"] == "fail"
    lost = verdict({**good, "lost_steps": True, "lost_moves": [3]}, 0.1, m)
    assert lost["level"] == "fail" and "lost steps" in lost["reasons"][0]
    sag = verdict({**good, "worst_final_error_deg": {"M2": 0.06}}, 0.1, m)
    assert sag["level"] == "warn" and "M2" in sag["reasons"][0]                                  # above half the repeatability target
    assert verdict({**good, "worst_final_error_deg": {"M2": 0.12}}, 0.1, m)["level"] == "fail"


def test_command_line(capsys, tmp_path):
    assert main(["twin", "params"]) == 0
    assert "ASSUMED" in capsys.readouterr().out
    out = tmp_path / "m.csv"
    assert main(["twin", "move", "M4=80", "--from", "M4=20", "--csv", str(out)]) == 0
    text = capsys.readouterr().out
    assert "Simulation, not a measurement" in text and "final error" in text
    assert out.read_text(encoding="utf-8").splitlines()[0].startswith("t_s,M4_commanded_deg")


def test_array_profile_equals_the_scalar_profile():
    from opengonio.twin import profile, profile_array
    for d, v, a in ((180.0, 10.0, 30.0), (2.0, 10.0, 30.0), (0.0, 10.0, 30.0)):          # trapezoid, triangle, no move
        ts = np.linspace(-0.5, 20.0, 411)
        assert np.allclose(profile_array(ts, d, v, a), [profile(t, d, v, a) for t in ts], atol=1e-12)


def test_command_line_refuses_to_compare_with_a_simulated_run(capsys, tmp_path):
    run = tmp_path / "run"
    assert main(["--cal", str(tmp_path / "cal.yaml"), "--sim", "mirror", "capture", "mirror", "--theta", "30", "--out", str(run)]) == 0
    capsys.readouterr()
    assert main(["twin", "compare", str(run)]) == 1
    assert "simulated machine" in capsys.readouterr().out


def test_command_line_plan_prints_a_verdict(capsys):
    assert main(["twin", "plan", "--plan", "inplane"]) == 0
    out = capsys.readouterr().out
    assert "Verdict: OK" in out and "moves" in out and "Simulation, not a measurement" in out
