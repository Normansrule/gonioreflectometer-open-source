"""Stage 2: where to measure next.

Candidates are direction pairs the machine can reach (the same test every plan uses). Each gets a score:

    score = spread of the five networks there  x  (1 + highlight weight near the mirror direction)
            - travel cost x how far the motors would have to turn from the last pose

The best one is taken, its neighbours are marked down (sixteen shots in one spot teach little), and so on until the
round is full. A round is measured, the networks are trained again on all rows, and the loop repeats until the
budget is spent or the spread falls under a threshold. That threshold is not chosen yet: it needs simulations on
published tables.
"""
from __future__ import annotations

import numpy as np

from .. import fit as _fit
from ..gantry.config import Machine
from ..plans import adaptive
from . import ensemble, features, halfdiff

Node = tuple[float, float, float]                 # theta_i, theta_r, delta_phi in degrees
SEED = {"specular": 12, "middle": 12, "grazing": 8}
HIGHLIGHT, HIGHLIGHT_DEG, TRAVEL, NEAR = 1.0, 15.0, 0.02, 0.5


def node_angles(nodes) -> np.ndarray:
    """(theta_in, phi_in, theta_out, phi_out) in radians for nodes; the lamp's turn is the zero of the turn."""
    n = np.radians(np.asarray(nodes, float).reshape(-1, 3))
    return np.stack([n[:, 0], np.zeros(len(n)), n[:, 1], n[:, 2]], 1)


def theta_h(nodes) -> np.ndarray:
    return np.degrees(halfdiff.encode(*node_angles(nodes).T)[0])


def candidates(cfg: Machine, step: float = 7.5) -> list[tuple[Node, dict[str, float]]]:
    return adaptive.poses_for(cfg, adaptive.grid(step))


def zone(node: Node) -> str:
    if theta_h([node])[0] < 10.0:
        return "specular"
    return "grazing" if max(node[0], node[1]) >= 67.5 else "middle"


def seed_plan(pool) -> list[tuple[Node, dict[str, float]]]:
    """The first 32 shots, before any network exists: 12 near the mirror direction, 12 in between, 8 near grazing."""
    out = []
    for kind, count in SEED.items():
        items = [it for it in pool if zone(it[0]) == kind]
        out += [items[int(round(k))] for k in np.linspace(0, len(items) - 1, count)]
    return out


def distance(a: dict[str, float], b: dict[str, float]) -> float:
    """Motor travel between two poses, in turns summed over the axes."""
    return sum(abs(a[k] - b[k]) for k in a) / 360.0


def next_directions(ens, pool, measured=(), count: int = 16, at: dict[str, float] | None = None,
                    travel: float = TRAVEL, highlight: float = HIGHLIGHT) -> list[tuple[Node, dict[str, float]]]:
    items = [it for it in pool if it[0] not in set(measured)]
    nodes = np.array([n for n, _ in items])
    spread = ens.predict(node_angles(nodes))[1].mean(1)
    score = spread * (1.0 + highlight * np.exp(-(theta_h(nodes) / HIGHLIGHT_DEG) ** 2))
    step = np.diff(np.unique(nodes[:, 1])).min() if len(nodes) > 1 else 7.5
    picks, free = [], np.ones(len(items), bool)
    for _ in range(min(count, len(items))):
        cost = np.array([distance(at, p) for _, p in items]) * travel if at is not None else 0.0
        k = int(np.argmax(np.where(free, score - cost, -np.inf)))
        picks.append(items[k])
        free[k] = False
        score = np.where(np.abs(nodes - nodes[k]).max(1) <= step + 1e-9, score * NEAR, score)
        at = items[k][1]
    return picks


def simulate(cfg: Machine, surface, budget: int = 256, per_round: int = 16, noise: float = 0.02, tau: float = 0.0,
             seed: int = 511, pool=None) -> dict:
    """The loop on a simulated surface (base, roughness, metal of the simulated machine's model), against a fixed plan
    of the same size. Scored on the standard grid against the surface itself."""
    pool = pool if pool is not None else candidates(cfg)
    rng = np.random.default_rng(seed)
    grid = features.canonical()
    ok = features.in_range(grid)
    truth = np.log1p(_fit.ggx(grid["wi"][ok], grid["wo"][ok], *surface))
    every = node_angles([n for n, _ in pool])

    def measure(nodes):
        a = node_angles(nodes)
        f = _fit.ggx(halfdiff.vectors(a[:, 0], a[:, 1]), halfdiff.vectors(a[:, 2], a[:, 3]), *surface)
        return a, (f * (1 + noise * rng.standard_normal(len(f))))[:, None]

    def score(ens, count):
        return {"samples": count, "r2_log": round(features.r2(truth, ens.predict(grid["angles"][ok])[0][:, 0]), 4),
                "mean_spread": round(float(ens.predict(every)[1].mean()), 4)}

    have = seed_plan(pool)
    active, fixed, stopped = [], [], "budget"
    while True:
        ens = ensemble.fit_ensemble(*measure([n for n, _ in have]))
        active.append(score(ens, len(have)))
        even = [pool[int(round(k))][0] for k in np.linspace(0, len(pool) - 1, len(have))]
        fixed.append(score(ensemble.fit_ensemble(*measure(even)), len(have)))
        if active[-1]["mean_spread"] < tau:
            stopped = "uncertainty"
            break
        if len(have) + per_round > budget:
            break
        have = have + next_directions(ens, pool, {n for n, _ in have}, per_round, have[-1][1])
    return {"surface": {"base": surface[0], "roughness": surface[1], "metal": surface[2]}, "active": active, "fixed": fixed,
            "stopped_by": stopped, "note": "simulated surface and simulated noise; no measurement. The spread threshold is not chosen yet"}
