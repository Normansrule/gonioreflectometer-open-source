"""`opengonio twin ...`: the physics twin from the command line. SPDX-License-Identifier: GPL-3.0-or-later"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from .twin import AXES, Twin, compare_with_run, load_params, verdict


def _pose(items: list[str]) -> dict[str, float]:
    out = {}
    for it in items:
        k, _, v = it.partition("=")
        if k not in AXES or not v:
            raise SystemExit(f"expected axis=degrees with axis in {', '.join(AXES)}; got {it!r}")
        out[k] = float(v)
    return out


def _line(k: str, m: dict) -> str:
    return (f"  {k}: final error {m['final_error_deg']:+.4f} deg, peak lag {m['peak_lag_deg']:.4f} deg, "
            f"torque used {m['peak_torque_fraction']:.0%} of the motor's limit, settles {m['settle_after_move_s']:.2f} s after the move"
            + (f", LOST {m['lost_cycles']} step cycle(s)" if m["lost_cycles"] else ""))


def run(a, cfg) -> int:
    try:
        tw = Twin(cfg, payload_kg=a.payload_g / 1000.0)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 2
    assumed = [p for p in tw.parameters() if p["assumed"]]
    note = f"Simulation, not a measurement. {len(assumed)} of {len(tw.parameters())} model parameters are assumed (opengonio twin params)."
    if a.action == "params":
        for p in tw.parameters():
            print(f"{'ASSUMED ' if p['assumed'] else 'known   '} {p['name']:<34} {str(p['value']):<34} {p['source']}")
        for k, d in tw.drive.items():
            print(f"{k}: torque at the joint {d['joint_torque_Nm']:.3f} N m, inertia {d['inertia_kg_m2']:.5f} kg m2, natural frequency {d['natural_hz']:.0f} Hz")
        return 0
    if a.action == "move":
        if not a.target:
            raise SystemExit("opengonio twin move M4=200 [--from M4=20]")
        start, target = _pose(a.start), _pose(a.target)
        r = tw.simulate(start, target)
        m = r.metrics
        print(note)
        print(f"move {m['path_deg']:.1f} deg in {m['move_s']:.2f} s (cruise {m['cruise_deg_s']:.1f} deg/s, acceleration {m['accel_deg_s2']:.0f} deg/s2)")
        for k in target:
            print(_line(k, m["axes"][k]))
        if a.csv:
            with open(a.csv, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["t_s"] + [f"{k}_commanded_deg" for k in AXES] + [f"{k}_simulated_deg" for k in AXES])
                for i, t in enumerate(r.t):
                    w.writerow([f"{t:.4f}"] + [f"{r.commanded[k][i]:.5f}" for k in AXES] + [f"{r.actual[k][i]:.5f}" for k in AXES])
            print(f"wrote {a.csv}")
        return 1 if m["lost_steps"] else 0
    if a.action == "plan":
        from .plans import hemisphere, inplane
        poses = inplane.grid(cfg) if a.plan == "inplane" else hemisphere.isotropic(cfg)
        r = tw.run_plan(poses)
        s = r["summary"]
        v = verdict(s, cfg.repeatability_target_deg, load_params()["verdict"])
        print(note)
        print(f"{a.plan}: {s['moves']} moves, {s['motion_s'] / 60:.1f} min of motion, "
              f"peak torque {max(s['peak_torque_fraction'].values()):.0%} of a motor's limit, "
              f"largest lag {max(s['peak_lag_deg'].values()):.3f} deg, largest rest error {max(s['worst_final_error_deg'].values()):.3f} deg, "
              f"lost steps: {'YES' if s['lost_steps'] else 'none'}")
        print(f"Verdict: {v['level'].upper()}" + "".join(f"\n  - {x}" for x in v["reasons"]))
        return 1 if v["level"] == "fail" else 0
    if not a.target:
        raise SystemExit("opengonio twin compare RUN_FOLDER")
    manifest = json.loads((Path(a.target[0]) / "manifest.json").read_text(encoding="utf-8"))
    c = compare_with_run(tw, manifest)
    if not c["comparable"]:
        print("Not compared: " + c["reason"] + ".")
        return 1
    print(note)
    what = "command and polling overhead" if c["method"] == "move durations" else "capture overhead"
    print(f"{c['moves']} moves, from the {c['method']}: {what} {c['overhead_s']:.2f} s (median), "
          f"mismatch of the move times {c['rms_mismatch_s']:.2f} s RMS, worst {c['worst_mismatch_s']:.2f} s"
          + (f"; {c['skipped_after_rehome']} moves after a re-home left out" if c["skipped_after_rehome"] else ""))
    return 0
