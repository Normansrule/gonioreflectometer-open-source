"""Stage 1: five small networks learn one run. Their mean is the reflectance model, their spread the uncertainty.

Each network [3, 8, 6, outputs] sees the half and difference angles (halfdiff.py), standardised, and predicts
log(1 + reflectance): reflectance spans several powers of ten between a matte direction and a highlight, and the
logarithm keeps both in reach of one network. Each one trains on its own bootstrap resample of the rows (rows drawn
with replacement); the rows it did not draw are its validation rows for early stopping. Where the five agree the
run pins the answer down; where they disagree it does not, and stage 2 measures there next.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import halfdiff
from .network import Network
from .train import train

SEEDS = (511, 512, 513, 514, 515)
HIDDEN = (8, 6)
RATE, EPOCHS, PATIENCE, BATCH = 0.05, 400, 40, 8     # for runs of a few hundred rows: about 40 weight updates per epoch


MIN_ROWS = 16                                # five networks, each holding some rows back, need at least this many


class TooFewRows(ValueError):
    """The run has fewer usable rows than a passport needs; `rows` is how many it has."""

    def __init__(self, message: str, rows: int):
        super().__init__(message)
        self.rows = rows


def read_rows(run) -> tuple[np.ndarray, np.ndarray, int, bool]:
    """(angles in radians: theta_in, phi_in, theta_out, phi_out; reflectance in 1/sr, one column per channel; rows left
    out; relative). relative: the run has no white reference, so the values are the camera's linear signal on an unknown
    scale: shapes and ratios keep their meaning, absolute levels do not.

    measurements.csv (radians; red, green, blue) if the folder has one, else the run's curve.csv (degrees, one channel).
    A row without a finite number in every cell is left out and counted: one `nan` must not become a finish."""
    run = Path(run)
    if not run.is_dir():
        raise ValueError(f"{run} is not a folder; give a run folder such as data/plastic")
    relative = False
    if (run / "measurements.csv").exists():
        rows = list(csv.DictReader((run / "measurements.csv").open(encoding="utf-8")))
        keys, values, scale = ("theta_in", "phi_in", "theta_out", "phi_out"), ("red", "green", "blue"), 1.0
    elif (run / "curve.csv").exists():
        rows = list(csv.DictReader((run / "curve.csv").open(encoding="utf-8")))
        relative = not any(r.get("brdf_per_sr") for r in rows)          # an empty cell (clipped, masked) counts as left out
        keys, values, scale = ("theta_i", "phi_i", "theta_r", "phi_r"), ("linear_mean" if relative else "brdf_per_sr",), np.pi / 180
    else:
        raise ValueError(f"{run} has no curve.csv or measurements.csv; capture a run first (`opengonio capture ...`), "
                         f"make its curve.csv (`opengonio curve {run}`; adaptive and active runs write it themselves) and give that folder")

    def number(text):
        try:
            return float(text)
        except (TypeError, ValueError):
            return float("nan")
    a = np.array([[number(r.get(k)) for k in keys] for r in rows]).reshape(-1, 4) * scale
    f = np.array([[number(r.get(k)) for k in values] for r in rows]).reshape(len(a), -1)
    ok = np.isfinite(a).all(1) & np.isfinite(f).all(1)
    if ok.sum() < MIN_ROWS:
        raise TooFewRows(f"{run.name}: {int(ok.sum())} rows with a finite reflectance value; a passport needs at least {MIN_ROWS}", int(ok.sum()))
    return a[ok], np.maximum(f[ok], 0.0), int((~ok).sum()), relative


def working_scale(values) -> float:
    """The factor that brings a run's middle value to 0.2, the level of an ordinary matte surface. The networks then
    work in the same range whether the run is calibrated (1/sr) or raw camera signal, so a ratio such as the gloss
    share comes out the same for both."""
    v = np.asarray(values, float).reshape(len(values), -1).mean(1)
    v = v[v > 0]
    return float(0.2 / np.median(v)) if len(v) else 1.0


@dataclass
class Ensemble:
    nets: list[Network]
    logs: list[dict] = field(default_factory=list)
    r2_log: float | None = None             # on rows each network did not train on
    rows: int = 0
    scale: float = 1.0                      # the values were multiplied by this before training (working_scale)

    def _inputs(self, net: Network, angles) -> np.ndarray:
        return (np.stack(halfdiff.encode(*np.asarray(angles, float).T), 1) - net.input_mean) / net.input_std

    def predict(self, angles) -> tuple[np.ndarray, np.ndarray]:
        """(mean, spread) of log(1 + reflectance), each (rows, channels)."""
        out = np.stack([n.forward(self._inputs(n, angles)) * n.target_std + n.target_mean for n in self.nets])
        return out.mean(0), out.std(0)

    def reflectance(self, angles) -> np.ndarray:
        """In the run's own units (1/sr for a calibrated run)."""
        return np.maximum(np.expm1(self.predict(angles)[0]), 0.0) / self.scale

    def save(self, folder) -> None:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        for n in self.nets:
            n.save(folder / f"net-{n.seed}.txt")

    @classmethod
    def load(cls, folder) -> "Ensemble":
        nets = [Network.load(p) for p in sorted(Path(folder).glob("net-*.txt"))]
        return cls(nets, scale=nets[0].target_scale if nets else 1.0)


def fit_ensemble(angles, values, seeds=SEEDS, hidden=HIDDEN, rate: float = RATE, epochs: int = EPOCHS, patience: int = PATIENCE,
                 batch: int | None = None, scale: float = 1.0) -> Ensemble:
    """scale: multiply the values by this before the logarithm (working_scale); predict() then speaks in that range,
    reflectance() in the run's own units."""
    angles, values = np.asarray(angles, float), np.asarray(values, float).reshape(len(angles), -1)
    x, t = np.stack(halfdiff.encode(*angles.T), 1), np.log1p(np.maximum(values, 0.0) * scale)
    n = len(x)
    batch = batch or BATCH
    nets, logs, held, seen = [], [], np.zeros_like(t), np.zeros(n)
    for seed in seeds:
        draw = np.random.default_rng(seed).integers(0, n, n)
        out = np.setdiff1d(np.arange(n), draw)
        if len(out) < 4:
            out = draw
        net = Network([3, *hidden, t.shape[1]], "tanh", seed)
        net.target, net.target_scale = "log1p", float(scale)
        net.input_mean, net.input_std = x[draw].mean(0), np.maximum(x[draw].std(0), 1e-6)     # statistics of its training rows only
        net.target_mean, net.target_std = t[draw].mean(0), np.maximum(t[draw].std(0), 1e-6)       # targets too: a run of a few hundred
        z, u = (x - net.input_mean) / net.input_std, (t - net.target_mean) / net.target_std       # rows gives too few steps to learn a scale
        logs.append(train(net, z[draw], u[draw], z[out], u[out], rate, batch, epochs, patience, seed))
        held[out] += net.forward(z[out]) * net.target_std + net.target_mean
        seen[out] += 1
        nets.append(net)
    ok = seen > 0
    r2 = None
    if ok.sum() >= 4:
        resid, truth = held[ok] / seen[ok, None] - t[ok], t[ok]
        r2 = float(1 - (resid ** 2).sum() / max(((truth - truth.mean(0)) ** 2).sum(), 1e-12))
    return Ensemble(nets, logs, r2, n, float(scale))
