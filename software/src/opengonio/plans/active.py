"""Active sampling: five small networks choose the next shots (material passport, stage 2).

    round 0   32 fixed directions: 12 near the mirror direction, 12 in between, 8 near grazing
    then      train the five networks on everything measured so far; where they disagree most, the run has not
              pinned the surface down: the next 16 shots go there (passport/planner.py)
    stop      when the budget is spent, or the mean disagreement falls under `tau` (0 = never; no value chosen yet)

    opengonio capture active --budget 128 --out data/plastic_active     rounds in pass0/, pass1/ ...; one curve.csv
    opengonio passport make data/plastic_active

Tried on the simulated machine only. On a machine the rounds are ordinary runs, so every safety check, reference
shot and `verify` applies to each of them.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from ..gantry.config import Machine
from ..passport import ensemble, planner
from .adaptive import capture_passes

MIN_BUDGET = 48                                   # the seed round and one chosen round


def run(cfg: Machine, measure, budget: int = 256, per_round: int = 16, tau: float = 0.0, pool=None) -> dict:
    """measure([(node, pose), ...]) -> one value per item (None: no usable value). Returns the rounds, the nodes
    with a value, their values and why the loop ended."""
    if budget < MIN_BUDGET:
        raise ValueError(f"budget {budget}: the loop needs at least {MIN_BUDGET} shots (32 to start, 16 chosen)")
    pool = pool if pool is not None else planner.candidates(cfg)
    every = planner.node_angles([n for n, _ in pool])
    todo = planner.seed_plan(pool)
    nodes, values, tried, rounds, why = [], [], set(), [], "budget"
    while True:
        for (node, _), v in zip(todo, measure(todo)):
            tried.add(node)
            if v is not None and np.isfinite(v):
                nodes.append(node)
                values.append(float(v))
        if len(values) < 16:
            rounds.append({"shots": len(todo), "mean_spread": None})
            why = "too few values"
            break
        ens = ensemble.fit_ensemble(planner.node_angles(nodes), np.array(values)[:, None], scale=ensemble.working_scale(values))
        spread = float(ens.predict(every)[1].mean())
        rounds.append({"shots": len(todo), "mean_spread": round(spread, 4)})
        if spread < tau:
            why = "uncertainty"
            break
        if len(tried) + per_round > budget:
            break
        todo = planner.next_directions(ens, pool, tried, per_round, todo[-1][1])
        if not todo:
            why = "no candidates left"
            break
    return {"rounds": rounds, "shots": sum(r["shots"] for r in rounds), "nodes": nodes, "values": values,
            "no_value": len(tried) - len(nodes), "stopped_by": why}


def capture(cfg: Machine, g, cam, out: Path, save, cal, budget: int = 256, per_round: int = 16, tau: float = 0.0,
            spectral=None, warmup_s: float | None = None, exposure_ms: float | None = None, overwrite: bool = False,
            simulated: bool = False, sleep=None, stopped=None, on_pass=None) -> dict:
    """The loop on the machine (adaptive.capture_passes); out/active.json records what was done.
    on_pass(index, round, shots) is called before each round."""
    from ..runrecord import write_json_atomic
    out = Path(out)
    base = {"plan": "active", "budget": budget, "per_round": per_round, "tau": tau, "simulated": simulated}
    res, folders, _ = capture_passes(cfg, g, cam, out, save, cal, lambda measure: run(cfg, measure, budget, per_round, tau),
                                     "active", base, lambda k: {"round": k}, spectral=spectral, warmup_s=warmup_s,
                                     exposure_ms=exposure_ms, overwrite=overwrite, sleep=sleep, stopped=stopped, on_pass=on_pass)
    info = {**base, "status": "finished",
            "passes": [{"round": k, "shots": r["shots"], "folder": f, "mean_spread": r["mean_spread"]}
                       for k, (r, f) in enumerate(zip(res["rounds"], folders))],
            "shots": res["shots"], "no_value": res["no_value"], "stopped_by": res["stopped_by"],
            "note": ("simulated machine: no measurement. " if simulated else "")
                    + "mean_spread: how far the five networks disagree over all reachable directions (log of reflectance)"}
    write_json_atomic(out / "active.json", info)
    return info
