"""Adaptive isotropic sampling (stage 17, M46): the same picture of a material from fewer photos [R15].

A regular grid spends most of its shots where the material does nothing. Here the machine first measures a coarse
grid of BRDF angles (theta_i <= theta_r, delta_phi 0..180, every `start` degrees), then only between neighbours whose
values differ by more than `ratio`, at half the spacing, and again until nothing differs that much or the spacing
would fall below `finest`:

    pass 0   every 30 deg                         the same poses as `capture isotropic --step 30`
    pass 1   midpoints (15 deg) between neighbours 30 deg apart that differ
    pass 2   midpoints (7.5 deg) between neighbours 15 deg apart that differ

Neighbours are one step apart along theta_i, theta_r or delta_phi, or along the mirror ridge (theta_i and theta_r
together). A pose that gave no value (clipped, masked) is not built on and not asked for again.

    opengonio capture adaptive --out data/plastic_adaptive      passes in pass0/, pass1/ ...; one curve.csv for `fit`
"""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path
from typing import Callable

from ..gantry.config import Machine
from .hemisphere import complete, pose_for_angles, reachable

Node = tuple[float, float, float]                      # (theta_i, theta_r, delta_phi) in degrees


def canon(ti: float, tr: float, dp: float) -> Node:
    """One name per direction pair: delta_phi means nothing when light or camera is on the normal."""
    if ti < 1e-9 or tr < 1e-9:
        dp = 0.0
    return (round(ti, 4), round(tr, 4), round(dp, 4))


def grid(step: float, max_theta: float = 75.0) -> list[Node]:
    """The nodes of `hemisphere.isotropic`: theta_i <= theta_r up to max_theta, delta_phi 0..180."""
    n = int(max_theta / step)
    out = []
    for i in range(n + 1):
        for j in range(i, n + 1):
            ti, tr = i * step, j * step
            for dp in ([0.0] if ti == 0 or tr == 0 else [k * step for k in range(int(180 / step) + 1)]):
                out.append(canon(ti, tr, dp))
    return out


def poses_for(cfg: Machine, nodes: list[Node], band: float = 15.0) -> list[tuple[Node, dict[str, float]]]:
    """(node, axis angles) for the nodes the machine can reach, in an order that keeps the moves short."""
    out, seen = [], set()
    for n in nodes:
        p = pose_for_angles(cfg, *n)
        if reachable(cfg, p):
            q = complete(cfg, p)
            key = tuple(round(v, 2) for v in q.values())
            if key not in seen:
                seen.add(key)
                out.append((n, q))
    out.sort(key=lambda it: (round(it[1]["M4"] / band), it[1]["M3"] if round(it[1]["M4"] / band) % 2 == 0 else -it[1]["M3"]))
    return out


def _neighbours(n: Node, step: float, have: dict[Node, float]) -> list[Node]:
    """Measured nodes one `step` further along theta_r, theta_i, delta_phi or the mirror ridge."""
    ti, tr, dp = n
    cand = [canon(ti, tr + step, dp), canon(ti + step, tr + step, dp)]
    if ti + step <= tr + 1e-9:
        if ti < 1e-9:                                  # from the normal, every delta_phi at theta_i = step is a neighbour
            cand += [m for m in have if abs(m[0] - step) < 1e-6 and abs(m[1] - tr) < 1e-6]
        else:
            cand.append(canon(ti + step, tr, dp))
    if ti > 1e-9 and tr > 1e-9 and dp + step <= 180.0 + 1e-9:
        cand.append(canon(ti, tr, dp + step))
    return [m for m in dict.fromkeys(cand) if m in have and m != n]


def refine(values: dict[Node, float], step: float, ratio: float = 0.2) -> list[Node]:
    """Midpoints between measured neighbours `step` apart whose values differ by more than `ratio` of the larger."""
    mids: dict[Node, None] = {}
    for a, va in values.items():
        for b in _neighbours(a, step, values):
            vb = values[b]
            if abs(va - vb) > ratio * max(abs(va), abs(vb)):
                dp = b[2] if a[0] < 1e-9 else (a[2] + b[2]) / 2          # leaving the normal: the neighbour's delta_phi
                mid = canon((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, dp)
                if mid not in values:
                    mids[mid] = None
    return list(mids)


def run(cfg: Machine, measure: Callable[[list[tuple[Node, dict[str, float]]]], list[float | None]],
        start: float = 30.0, finest: float = 7.5, ratio: float = 0.2, max_theta: float = 75.0) -> dict:
    """measure([(node, pose), ...]) -> one value per item (None: no usable value). Returns values, poses, the passes
    ({step, shots, nodes}), the nodes without a value and the number of shots."""
    values: dict[Node, float] = {}
    poses: dict[Node, dict[str, float]] = {}
    tried: set[Node] = set()
    no_value: list[Node] = []
    passes = []
    step, todo = float(start), grid(start, max_theta)
    while True:
        items = poses_for(cfg, [n for n in todo if n not in tried], band=min(step, 15.0))
        if not items:
            break
        got = measure(items)
        for (n, pose), v in zip(items, got):
            tried.add(n)
            poses[n] = pose
            if v is None:
                no_value.append(n)
            else:
                values[n] = float(v)
        passes.append({"step": step, "shots": len(items), "nodes": [n for n, _ in items]})
        if step / 2 < finest - 1e-9:
            break
        todo = refine(values, step, ratio)
        step /= 2
    return {"values": values, "poses": poses, "passes": passes, "no_value": no_value, "shots": sum(p["shots"] for p in passes)}


def capture_passes(cfg: Machine, g, cam, out: Path, save, cal, drive, plan: str, base: dict, label,
                   spectral=None, warmup_s: float | None = None, exposure_ms: float | None = None, overwrite: bool = False,
                   sleep=None, stopped=None, on_pass=None) -> tuple[dict, list[str], list[dict]]:
    """A plan that decides its shots as it goes (adaptive.py, active.py), run on the machine.

    drive(measure) is the plan's own loop; measure(items) runs one pass and returns one value per (node, pose) item.
    Each pass is an ordinary run (out/pass0, out/pass1 ...: its own lamp warm-up, reference shots and `verify`);
    out/curve.csv holds every pass for `opengonio fit`. The value is the BRDF in 1/sr, or the linear signal when
    there is no white reference. label(k) names pass k in the record (a spacing, a round). A run that ends early
    gets out/<plan>.json (status aborted or error, the passes started), then the error is raised again.
    Returns (what drive returned, the pass folders, what was started)."""
    from ..runrecord import make_run_dir, write_json_atomic
    from ..station import run_plan
    from ..verify import curve
    out = make_run_dir(out, overwrite=overwrite)
    folders, head, merged, started = [], None, [], []
    extra = {k: v for k, v in (("sleep", sleep), ("stopped", stopped)) if v is not None}

    def measure(items):
        nonlocal head
        name = f"pass{len(folders)}"
        tag = label(len(folders))
        started.append({**tag, "shots": len(items), "folder": name})
        if on_pass:
            on_pass(len(folders), next(iter(tag.values())), len(items))
        d = run_plan(g, cam, [pose for _, pose in items], out / name, save, f"{plan}_{name}", spectral=spectral,
                     light="white", cal=cal, reference=True, warmup_s=warmup_s, exposure_ms=exposure_ms, **extra)
        curve(d, cfg, cal=cal)
        folders.append(name)
        with open(d / "curve.csv", newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        head = head or rows[0]
        col = {k: i for i, k in enumerate(rows[0])}
        by_shot = {int(r[col["i"]]): r for r in rows[1:]}
        got = []
        for i in range(len(items)):
            r = by_shot.get(i)
            text = r and (r[col["brdf_per_sr"]] or r[col["linear_mean"]])
            got.append(float(text) if text else None)
            if r:
                merged.append(r)
        return got
    try:
        res = drive(measure)
    except BaseException as exc:
        from ..gantry.hub import SafetyInterrupt
        halted = isinstance(exc, (SafetyInterrupt, KeyboardInterrupt)) or bool(stopped and stopped())   # STOP can land mid-move
        write_json_atomic(out / f"{plan}.json", {**base, "status": "aborted" if halted else "error",
                                                 "error": str(exc), "passes": started, "shots": len(merged)})
        raise
    with open(out / "curve.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        i = head.index("i")
        for n, r in enumerate(merged):
            w.writerow([*r[:i], n, *r[i + 1:]])
    if (out / folders[0] / "curve.json").is_file():                      # provenance of the values: the first pass's
        shutil.copyfile(out / folders[0] / "curve.json", out / "curve.json")
    return res, folders, started


def capture(cfg: Machine, g, cam, out: Path, save, cal, start: float = 30.0, finest: float = 7.5, ratio: float = 0.2,
            spectral=None, warmup_s: float | None = None, exposure_ms: float | None = None, overwrite: bool = False,
            simulated: bool = False, max_theta: float = 75.0, sleep=None, stopped=None, on_pass=None) -> dict:
    """Run the adaptive passes on the machine (capture_passes above); out/adaptive.json records what was done.
    `sleep` and `stopped` go to every pass (station.run_plan); on_pass(index, step, shots) is called before each pass."""
    from ..runrecord import write_json_atomic
    from .hemisphere import isotropic
    out = Path(out)
    base = {"plan": "adaptive", "start": start, "finest": finest, "ratio": ratio, "simulated": simulated}
    res, folders, _ = capture_passes(cfg, g, cam, out, save, cal, lambda measure: run(cfg, measure, start=start, finest=finest, ratio=ratio, max_theta=max_theta),
                                     "adaptive", base, lambda k: {"step": start / 2 ** k}, spectral=spectral, warmup_s=warmup_s,
                                     exposure_ms=exposure_ms, overwrite=overwrite, sleep=sleep, stopped=stopped, on_pass=on_pass)
    info = {**base, "status": "finished",
            "passes": [{"step": p["step"], "shots": p["shots"], "folder": f} for p, f in zip(res["passes"], folders)],
            "shots": res["shots"], "no_value": len(res["no_value"]),
            "full_grid_step": finest, "full_grid_shots": len(isotropic(cfg, finest, max_theta)),   # a regular grid that fine
            "nodes": [list(n) for n in res["values"]]}
    write_json_atomic(out / "adaptive.json", info)
    return info
