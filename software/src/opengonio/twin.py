"""Physics twin: the four axes as rigid bodies driven by stepper motors, simulated with MuJoCo.

What it is for: predict how the machine moves (duration, following error, ringing after a move, how close a motor is
to losing steps) before the hardware exists, then compare the same quantities with the built machine.

Model (derivations: wiki -> Derivations -> Physics twin):
  bodies   mass, centre of mass and inertia of each moving group from the CAD (twin_bodies.json, tools/twin_model.py);
           tree world -> table (M3) -> tilt (M2) -> spin (M1), and world -> arm (M4); gravity on.
  drive    motor angle = gear ratio x joint angle. Stepper torque T = T_max sin(N_r (theta_cmd - theta)) on the rotor,
           T_max = T_hold I_rms / I_rated; the rotor's inertia reflected by the square of the gear ratio.
  command  the controller's trapezoid (acceleration, rate limit) for a straight move in joint space, in microsteps.
Not modelled: belt stretch, backlash, torque drop with speed, resonance of the printed structure.

Honesty: bought-part masses, rotor inertia, damping, friction and belt efficiency are ASSUMED until measured
(`opengonio twin params`). Nothing here has been compared with the machine yet.
Needs MuJoCo: pip install "opengonio[twin]".
SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

import numpy as np
import yaml

from .gantry.config import Machine, load_config

AXES = ("M4", "M3", "M2", "M1")
BODY = {"M4": "arm", "M3": "table", "M2": "tilt", "M1": "spin"}        # the body each joint carries directly
G_ACC = 9.81


def _data(name: str) -> str:
    return resources.files("opengonio").joinpath("data", name).read_text(encoding="utf-8")


def load_params(path: str | Path | None = None) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8") if path else _data("twin.yaml"))


def load_bodies(path: str | Path | None = None) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8") if path else _data("twin_bodies.json"))


def _val(x):
    return x["value"] if isinstance(x, dict) else x


def trapezoid(distance: float, v_max: float, a: float) -> tuple[float, float, float]:
    """(t_accel, t_cruise, t_total) of a move of `distance` with rate limit v_max and acceleration a (same units)."""
    d = abs(distance)
    if d == 0:
        return 0.0, 0.0, 0.0
    if d < v_max * v_max / a:                                   # never reaches v_max: a triangle
        ta = math.sqrt(d / a)
        return ta, 0.0, 2 * ta
    ta = v_max / a
    return ta, d / v_max - ta, d / v_max + ta


def profile_array(t: np.ndarray, distance: float, v_max: float, a: float) -> np.ndarray:
    """profile() for an array of times (the twin computes a whole move's commands at once)."""
    d = abs(distance)
    ta, tc, tt = trapezoid(d, v_max, a)
    if d == 0:
        return np.zeros_like(t, dtype=float)
    td = np.clip(tt - t, 0.0, None)
    out = np.where(t < ta, 0.5 * a * t * t, np.where(t < ta + tc, 0.5 * a * ta * ta + a * ta * (t - ta), d - 0.5 * a * td * td))
    return np.where(t <= 0, 0.0, np.where(t >= tt, d, out))


def profile(t: float, distance: float, v_max: float, a: float) -> float:
    """Path position at time t along that trapezoid, 0 .. |distance|."""
    d = abs(distance)
    ta, tc, tt = trapezoid(d, v_max, a)
    if t <= 0:
        return 0.0
    if t >= tt:
        return d
    vp = a * ta
    if t < ta:
        return 0.5 * a * t * t
    if t < ta + tc:
        return 0.5 * a * ta * ta + vp * (t - ta)
    td = tt - t
    return d - 0.5 * a * td * td


@dataclass
class MoveResult:
    t: np.ndarray                                               # s, every 5 ms
    commanded: dict[str, np.ndarray]                            # deg, machine angles
    actual: dict[str, np.ndarray]
    metrics: dict = field(default_factory=dict)


class Twin:
    def __init__(self, cfg: Machine | None = None, params: dict | None = None, bodies: dict | None = None, payload_kg: float = 0.0):
        try:
            import mujoco
        except ImportError as e:                                # pragma: no cover
            raise RuntimeError('the physics twin needs MuJoCo: pip install "opengonio[twin]"') from e
        self.mj = mujoco
        self.cfg = cfg or load_config()
        self.p = params or load_params()
        self.b = bodies or load_bodies()
        self.payload_kg = float(payload_kg)
        self.Nr = float(self.p["stepper"]["rotor_teeth"])
        self.dt = float(self.p["simulation"]["timestep_s"])
        self.eta = float(_val(self.p["drive"]["efficiency"]))
        self.sign = {k: (-1.0 if k == "M2" else 1.0) for k in AXES}            # tools/cad/poses.py: M2 turns the other way
        self.shown = self.b["shown"]
        self.drive = {k: self._drive(k) for k in AXES}
        self.model = mujoco.MjModel.from_xml_string(self.xml())
        self.adr = {k: int(self.model.joint(k).qposadr[0]) for k in AXES}
        self.dof = {k: int(self.model.joint(k).dofadr[0]) for k in AXES}
        self.act = {k: int(self.model.actuator(k).id) for k in AXES}

    # ---- parameters
    def _drive(self, k: str) -> dict:
        ax, cfg = self.p["axes"][k], self.cfg.axes[k]
        m = self.p["stepper"]["motors"][ax["motor"]]
        G = float(cfg.gear_ratio)
        t_max = _val(m["holding_Nm"]) * (ax["run_mA"] / 1000.0) / _val(m["rated_A"])    # peak torque at the run current
        J = self.axis_inertia(k) + _val(m["rotor_inertia_kg_m2"]) * G * G
        stiff = self.eta * G * G * t_max * self.Nr                                       # N m / rad at the joint, small error
        return {"gear": G, "t_max_Nm": t_max, "joint_torque_Nm": self.eta * G * t_max, "inertia_kg_m2": J, "stiffness": stiff,
                "natural_hz": math.sqrt(stiff / J) / (2 * math.pi),
                "damping": 2 * _val(self.p["drive"]["damping_ratio"]) * math.sqrt(stiff * J),
                "armature": _val(m["rotor_inertia_kg_m2"]) * G * G, "steps_per_deg": cfg.steps_per_deg,
                "v_max": ax["max_rate_deg_min"] / 60.0, "accel": float(ax["accel_deg_s2"])}

    def axis_inertia(self, k: str) -> float:
        """Inertia of everything joint k moves, about its axis, in the shown pose (kg m2), without the rotor."""
        ax = self.b["axes"][k]
        p0, u = np.array(ax["point_mm"]) / 1000.0, np.array(ax["dir"], float)
        total = 0.0
        for g in ax["moves"]:
            body = self.b["bodies"][g]
            c, I, m = np.array(body["com_mm"]) / 1000.0, np.array(body["inertia_kg_m2"]), body["mass_kg"]
            r = (c - p0) - ((c - p0) @ u) * u
            total += float(u @ I @ u) + m * float(r @ r)
        if self.payload_kg and "spin" in ax["moves"]:
            r = np.array([0.0, 0.0, self.b["zero_z_mm"] / 1000.0]) - p0
            r = r - (r @ u) * u
            total += self.payload_kg * float(r @ r)
        return total

    def parameters(self) -> list[dict]:
        """Every number the model rests on, with its source and whether it is assumed."""
        rows = []
        for name, m in self.p["stepper"]["motors"].items():
            for key in ("holding_Nm", "rated_A", "rotor_inertia_kg_m2"):
                rows.append({"name": f"{name} {key}", "value": _val(m[key]), "source": m[key]["source"], "assumed": bool(m[key]["assumed"])})
        for key, v in self.p["drive"].items():
            rows.append({"name": key, "value": _val(v), "source": v["source"], "assumed": bool(v["assumed"])})
        for g, body in self.b["bodies"].items():
            share = body["assumed_kg"] / body["mass_kg"] if body["mass_kg"] else 0.0
            rows.append({"name": f"mass of the {g} group (kg)", "value": body["mass_kg"], "assumed": share > 0.05,
                         "source": f"CAD: printed parts by volume; {share:.0%} is bought parts at an assumed density"})
        for k in AXES:
            ax = self.p["axes"][k]
            rows.append({"name": f"{k} rate / acceleration / current", "assumed": False, "source": "firmware/grblhal/settings.txt",
                         "value": f"{ax['max_rate_deg_min']} deg/min, {ax['accel_deg_s2']} deg/s2, {ax['run_mA']} mA"})
        return rows

    # ---- model
    def xml(self) -> str:
        fr = float(_val(self.p["drive"]["friction_Nm"]))

        def inertial(g: str) -> str:
            b = self.b["bodies"][g]
            c, I, m = np.array(b["com_mm"]) / 1000.0, np.array(b["inertia_kg_m2"]), b["mass_kg"]
            if g == "spin" and self.payload_kg:                 # a sample as a point mass at the zero point
                z = np.array([0.0, 0.0, self.b["zero_z_mm"] / 1000.0])
                c2 = (m * c + self.payload_kg * z) / (m + self.payload_kg)
                for mass, at in ((m, c), (self.payload_kg, z)):     # parallel axes: both masses to the new centre
                    d = at - c2
                    I = I + mass * (d @ d * np.eye(3) - np.outer(d, d))
                c, m = c2, m + self.payload_kg
            return (f'<inertial pos="{c[0]:.6f} {c[1]:.6f} {c[2]:.6f}" mass="{m:.6f}" '
                    f'fullinertia="{I[0, 0]:.9f} {I[1, 1]:.9f} {I[2, 2]:.9f} {I[0, 1]:.9f} {I[0, 2]:.9f} {I[1, 2]:.9f}"/>')

        def joint(k: str) -> str:
            ax, d = self.b["axes"][k], self.drive[k]
            p, u = np.array(ax["point_mm"]) / 1000.0, ax["dir"]
            return (f'<joint name="{k}" type="hinge" pos="{p[0]:.6f} {p[1]:.6f} {p[2]:.6f}" axis="{u[0]} {u[1]} {u[2]}" '
                    f'armature="{d["armature"]:.9f}" damping="{d["damping"]:.9f}" frictionloss="{fr:.6f}"/>')

        return f"""<mujoco model="opengonio-twin">
 <compiler angle="radian" inertiafromgeom="false"/>
 <option timestep="{self.dt}" gravity="0 0 -{G_ACC}" integrator="implicitfast"/>
 <worldbody>
  <body name="arm">{inertial("arm")}{joint("M4")}</body>
  <body name="table">{inertial("table")}{joint("M3")}
   <body name="tilt">{inertial("tilt")}{joint("M2")}
    <body name="spin">{inertial("spin")}{joint("M1")}</body>
   </body>
  </body>
 </worldbody>
 <actuator>{"".join(f'<motor name="{k}" joint="{k}"/>' for k in AXES)}</actuator>
</mujoco>"""

    def q(self, k: str, angle_deg: float) -> float:
        """Joint coordinate (rad, zero in the CAD's shown pose) of a machine angle."""
        return self.sign[k] * math.radians(angle_deg - self.shown[k])

    # ---- simulation
    def pace(self, start: dict[str, float], target: dict[str, float], feed_deg_min: float | None = None):
        """How the controller plans one straight move: (start, target, path length, direction, rate, acceleration, time).
        Closed form: no physics. The slowest axis sets the pace of the whole line."""
        s0 = {k: float(start.get(k, self.cfg.axes[k].home_deg)) for k in AXES}
        s1 = {k: float(target.get(k, s0[k])) for k in AXES}
        dist = np.array([s1[k] - s0[k] for k in AXES])
        L = float(np.linalg.norm(dist))
        u = dist / L if L > 0 else np.zeros(4)
        feed = (feed_deg_min if feed_deg_min is not None else self.cfg.controller.get("feed_deg_per_min", 600)) / 60.0
        with np.errstate(divide="ignore"):
            v = min([feed] + [self.drive[k]["v_max"] / abs(u[i]) for i, k in enumerate(AXES) if u[i] != 0])
            a = min([self.drive[k]["accel"] / abs(u[i]) for i, k in enumerate(AXES) if u[i] != 0] or [1.0])
        return s0, s1, L, u, v, a, trapezoid(L, v, a)[2]

    def simulate(self, start: dict[str, float], target: dict[str, float], feed_deg_min: float | None = None,
                 motors: bool = True, record_every_s: float = 0.005, extra_s: float | None = None) -> MoveResult:
        """One straight move in joint space, as the controller plans it, then `settle_s` of rest."""
        mj = self.mj
        data = mj.MjData(self.model)
        s0, s1, L, u, v, a, t_move = self.pace(start, target, feed_deg_min)
        t_end = t_move + (self.p["simulation"]["settle_s"] if extra_s is None else extra_s)
        for k in AXES:
            data.qpos[self.adr[k]] = self.q(k, s0[k])
        mj.mj_forward(self.model, data)
        n, every = int(round(t_end / self.dt)), max(1, int(round(record_every_s / self.dt)))
        # Everything that does not depend on the simulation state is computed for the whole move at once: the path
        # position (trapezoid), each axis's commanded angle in whole microsteps, and its joint coordinate.
        ts = np.arange(n + 1) * self.dt
        s = profile_array(ts, L, v, a)
        spd = np.array([self.drive[k]["steps_per_deg"] for k in AXES])
        base, shown, sign = np.array([s0[k] for k in AXES]), np.array([self.shown[k] for k in AXES]), np.array([self.sign[k] for k in AXES])
        c_deg = np.round((base + np.outer(s, u)) * spd) / spd                                    # (steps, 4) degrees
        c_q = sign * np.radians(c_deg - shown)                                                    # joint coordinates, rad
        gear = np.array([self.drive[k]["gear"] for k in AXES])
        gain = np.array([self.eta * self.drive[k]["gear"] * self.drive[k]["t_max_Nm"] for k in AXES]) if motors else np.zeros(4)
        adr, act, Nr = np.array([self.adr[k] for k in AXES]), np.array([self.act[k] for k in AXES]), self.Nr
        qpos, ctrl, step_fn, model = data.qpos, data.ctrl, mj.mj_step, self.model
        q_log = np.empty((n + 1, 4))
        for i in range(n + 1):                                                                    # the only state-dependent part
            q = qpos[adr]
            q_log[i] = q
            ctrl[act] = gain * np.sin(Nr * gear * (c_q[i] - q))
            step_fn(model, data)
        rotor = np.abs(Nr * gear * (c_q - q_log))                                                 # electrical angle error, rad
        rec = slice(0, n + 1, every)
        act_deg = shown + sign * np.degrees(q_log[rec])
        T = ts[rec]
        cmd = {k: c_deg[rec, j] for j, k in enumerate(AXES)}
        actual = {k: act_deg[:, j] for j, k in enumerate(AXES)}
        peak = {k: float(rotor[:, j].max() / (math.pi / 2)) for j, k in enumerate(AXES)}
        lag = {k: float(np.abs(c_deg[rec, j] - act_deg[:, j]).max()) for j, k in enumerate(AXES)}
        T = np.array(T)
        res = MoveResult(T, {k: np.array(x) for k, x in cmd.items()}, {k: np.array(x) for k, x in actual.items()})
        tol = float(self.p["simulation"]["settle_tol_deg"])
        axes = {}
        for k in AXES:
            e = res.actual[k] - s1[k]
            out = np.nonzero(np.abs(e) > tol)[0]
            settled = float(T[out[-1] + 1]) if len(out) and out[-1] + 1 < len(T) else (0.0 if not len(out) else float("nan"))
            cycle = 360.0 / self.Nr / self.drive[k]["gear"]                                       # 4 full steps, at the joint
            axes[k] = {"final_error_deg": float(e[-1]), "peak_lag_deg": lag[k], "peak_torque_fraction": min(peak[k], 9.99),
                       "lost_cycles": int(round(abs(e[-1]) / cycle)), "settled_at_s": settled,
                       "settle_after_move_s": max(0.0, settled - t_move) if settled == settled else float("nan")}
        res.metrics = {"move_s": t_move, "path_deg": L, "cruise_deg_s": v, "accel_deg_s2": a, "axes": axes,
                       "lost_steps": any(x["lost_cycles"] for x in axes.values()),
                       "settle_after_move_s": max((x["settle_after_move_s"] for x in axes.values()), default=0.0)}
        return res

    def run_plan(self, poses: list[dict[str, float]], feed_deg_min: float | None = None, keyframe_s: float = 0.25,
                 progress=None, stop=None, start: dict[str, float] | None = None) -> dict:
        """A whole pose list from the home pose: per-move metrics, the simulated pose over time (one keyframe every
        `keyframe_s`, for playback) and a summary. progress(done, total) after every move; stop() -> True ends early.
        Each move starts at rest at its commanded start (the rest error of the move before is not carried over).
        start: the pose before the first move (default: every axis on its home switch)."""
        at = {k: self.cfg.axes[k].home_deg for k in AXES}
        at.update({k: float(v) for k, v in (start or {}).items() if k in AXES})
        moves, T, P, bounds, t0, stopped = [], [], {k: [] for k in AXES}, [0.0], 0.0, False
        for i, pose in enumerate(poses):
            if stop is not None and stop():
                stopped = True
                break
            nxt = {**at, **{k: float(v) for k, v in pose.items() if k in AXES}}
            r = self.simulate(at, nxt, feed_deg_min)
            moves.append({"from": dict(at), "to": dict(nxt), **r.metrics})
            every = max(1, int(round(keyframe_s / (r.t[1] - r.t[0])))) if len(r.t) > 1 else 1
            idx = list(range(0, len(r.t), every))
            if idx[-1] != len(r.t) - 1:
                idx.append(len(r.t) - 1)
            if i:                                            # the first sample repeats the end of the move before
                idx = idx[1:]
            T += [t0 + float(r.t[j]) for j in idx]
            for k in AXES:
                P[k] += [float(r.actual[k][j]) for j in idx]
            t0 += float(r.t[-1])
            bounds.append(t0)
            at = nxt
            if progress is not None:
                progress(i + 1, len(poses))
        worst = lambda key: {k: max((abs(m["axes"][k][key]) for m in moves), default=0.0) for k in AXES}   # noqa: E731
        summary = {"moves": len(moves), "motion_s": float(sum(m["move_s"] for m in moves)), "simulated_s": t0,
                   "peak_lag_deg": worst("peak_lag_deg"), "peak_torque_fraction": worst("peak_torque_fraction"),
                   "worst_final_error_deg": worst("final_error_deg"),
                   "lost_steps": any(m["lost_steps"] for m in moves), "lost_moves": [i for i, m in enumerate(moves) if m["lost_steps"]]}
        return {"moves": moves, "t": T, "pose": P, "boundaries": bounds, "summary": summary, "stopped": stopped}

    def plan(self, poses: list[dict[str, float]], feed_deg_min: float | None = None) -> list[dict]:
        """Metrics of each move of a pose list, starting from the home pose."""
        at = {k: self.cfg.axes[k].home_deg for k in AXES}
        out = []
        for pose in poses:
            nxt = {**at, **{k: float(v) for k, v in pose.items() if k in AXES}}
            out.append({"from": dict(at), "to": dict(nxt), **self.simulate(at, nxt, feed_deg_min).metrics})
            at = nxt
        return out


LEVELS = {"ok": 0, "warn": 1, "fail": 2}


def verdict(summary: dict, repeatability_target_deg: float, margins: dict) -> dict:
    """ok / warn / fail for a simulated plan, with the reasons (worst first). The margins are design choices
    (twin.yaml `verdict`), not measurements; the rest error is judged against machine.repeatability_target_deg."""
    found: list[tuple[str, str]] = []
    if summary.get("lost_steps"):
        n = summary.get("lost_moves") or []
        found.append(("fail", f"lost steps in move{'s' if len(n) != 1 else ''} {', '.join(str(i + 1) for i in n[:8])}"
                              f"{' …' if len(n) > 8 else ''}: an axis fell behind by whole motor cycles"))
    for k, f in summary.get("peak_torque_fraction", {}).items():
        if f >= margins["torque_fail"]:
            found.append(("fail", f"{k} uses {f:.0%} of the torque at which its motor slips (limit {margins['torque_fail']:.0%})"))
        elif f >= margins["torque_warn"]:
            found.append(("warn", f"{k} uses {f:.0%} of the torque at which its motor slips (margin {margins['torque_warn']:.0%})"))
    for k, e in summary.get("worst_final_error_deg", {}).items():
        if e > repeatability_target_deg:
            found.append(("fail", f"{k} rests {e:.3f}° off target, more than the repeatability target {repeatability_target_deg:g}°"))
        elif e > repeatability_target_deg * margins["rest_error_warn_fraction"]:
            found.append(("warn", f"{k} rests {e:.3f}° off target, over {margins['rest_error_warn_fraction']:.0%} of the "
                                  f"repeatability target {repeatability_target_deg:g}°"))
    found.sort(key=lambda x: -LEVELS[x[0]])
    return {"level": found[0][0] if found else "ok", "reasons": [r for _, r in found]}


def compare_with_run(twin: Twin, manifest: dict) -> dict:
    """Predicted move times against a run's record (manifest.json).

    Two kinds of record:
      move durations   each shot's `move_s`: how long its move took, measured around the move command
      gaps between shots   only shot times `t` (older station records): gap = move + capture
    Either way a constant overhead remains (command latency and status polling, or the capture). It is estimated as
    the median of (measured - predicted) and removed: the comparison is of how the times vary with the move.
    Refused for a simulated run (its timing is not a measurement) and for a record without timing."""
    if manifest.get("simulated"):
        return {"comparable": False, "moves": 0, "reason": "this run was made on the simulated machine: its timing is not a measurement"}
    shots = [s for s in manifest.get("shots", []) if "pose" in s]
    direct = len(shots) > 1 and all("move_s" in s for s in shots[1:])
    if not direct and not (len(shots) > 1 and all("t" in s for s in shots)):
        return {"comparable": False, "moves": 0,
                "reason": "no timing in this run's record: it was recorded before shots carried `t` and `move_s`; capture it again"}
    rows, skipped = [], 0
    for a, b in zip(shots, shots[1:]):
        if b.get("rehomed_before"):                      # that move started at a home switch, not at the last pose
            skipped += 1
            continue
        start = {k: a["pose"].get(k, twin.cfg.axes[k].home_deg) for k in AXES}
        target = {k: b["pose"].get(k, start[k]) for k in AXES}
        _, _, L, _, _, _, t_move = twin.pace(start, target)
        if L == 0:
            continue
        rows.append({"path_deg": L, "predicted_move_s": t_move, "measured_s": float(b["move_s"]) if direct else float(b["t"]) - float(a["t"])})
    if not rows:
        return {"comparable": False, "moves": 0, "reason": "no move between two shots in this run"}
    resid = np.array([r["measured_s"] - r["predicted_move_s"] for r in rows])
    overhead = float(np.median(resid))
    return {"comparable": True, "moves": len(rows), "method": "move durations" if direct else "gaps between shots",
            "overhead_s": overhead, "rms_mismatch_s": float(np.sqrt(np.mean((resid - overhead) ** 2))),
            "worst_mismatch_s": float(np.max(np.abs(resid - overhead))), "skipped_after_rehome": skipped, "rows": rows}
