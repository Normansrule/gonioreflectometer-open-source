"""Compare a run with a published measurement (step M48.1): `opengonio compare data/<run> <material file>`.

Two databases: a `.binary` file of the MERL BRDF database (below) or a `*_rgb.bsdf` file of the RGL-EPFL material
database [R16] (rgl.py). The file's first bytes say which.

MERL: a file of the MERL BRDF database [R13] (Matusik et al., 2003): three 32-bit integers (90, 90, 180), then the
red, green and blue tables as 64-bit floats over the half angle (square-root spacing), the difference angle and half
of the angle about the half-way direction; values below zero mark directions without data. Layout and channel scales
are those of the database's own reader (BRDFRead.cpp). The files are for research and academic use and are not part of
this repository: download the material yourself.

The file is read at the run's own direction pairs (MERL: nearest bin; RGL: interpolated as its loader does), fitted with the same model (`fit.fit`), and the two
roughness values are compared. A camera run is one grey channel, so the table's channels are averaged by default.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from . import fit as _fit

DIMS = (90, 90, 180)                                   # half angle, difference angle, half of the angle about the half-way direction
SCALE = (1.0 / 1500.0, 1.15 / 1500.0, 1.66 / 1500.0)   # red, green, blue, as BRDFRead.cpp
CHANNELS = {"mean": "mean of red, green, blue", "r": "red", "g": "green", "b": "blue"}
WITHIN = 0.20                                          # step M48.1's criterion on the roughness ratio


def read_merl(path: str | Path) -> np.ndarray:
    """-> array (3, 90, 90, 180) in 1/sr; entries below zero mean no data."""
    raw = Path(path).read_bytes()
    n = int(np.prod(DIMS))
    if len(raw) != 12 + 3 * n * 8 or tuple(np.frombuffer(raw, "<i4", 3)) != DIMS:
        raise ValueError(f"{Path(path).name}: not a MERL BRDF file (expected 90 x 90 x 180 tables, {12 + 3 * n * 8} bytes)")
    t = np.frombuffer(raw, "<f8", 3 * n, 12).reshape(3, *DIMS)
    return t * np.asarray(SCALE)[:, None, None, None]


def _ry(v: np.ndarray, a) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    return np.stack([c * v[..., 0] + s * v[..., 2], v[..., 1], -s * v[..., 0] + c * v[..., 2]], -1)


def bin_directions() -> tuple[np.ndarray, np.ndarray]:
    """Lamp and view directions (normal +Z) at the centre of every bin: two arrays (90, 90, 180, 3)."""
    th = ((np.arange(DIMS[0]) + 0.5) / DIMS[0]) ** 2 * (math.pi / 2)
    td = (np.arange(DIMS[1]) + 0.5) / DIMS[1] * (math.pi / 2)
    pd = (np.arange(DIMS[2]) + 0.5) / DIMS[2] * math.pi
    TH, TD, PD = np.meshgrid(th, td, pd, indexing="ij")
    d = np.stack([np.sin(TD) * np.cos(PD), np.sin(TD) * np.sin(PD), np.cos(TD)], -1)
    wi = _ry(d, TH)
    h = np.stack([np.sin(TH), np.zeros_like(TH), np.cos(TH)], -1)
    wo = 2 * (wi * h).sum(-1, keepdims=True) * h - wi
    return wi, wo


def _index(wi: np.ndarray, wo: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    h = wi + wo
    h = h / np.maximum(np.linalg.norm(h, axis=-1, keepdims=True), 1e-12)
    th, ph = np.arccos(np.clip(h[..., 2], -1, 1)), np.arctan2(h[..., 1], h[..., 0])
    c, s = np.cos(-ph), np.sin(-ph)
    t = np.stack([c * wi[..., 0] - s * wi[..., 1], s * wi[..., 0] + c * wi[..., 1], wi[..., 2]], -1)
    d = _ry(t, -th)
    td, pd = np.arccos(np.clip(d[..., 2], -1, 1)), np.arctan2(d[..., 1], d[..., 0])
    pd = np.where(pd < 0, pd + math.pi, pd)                              # the table holds half of it: reciprocity
    i = np.clip((np.sqrt(th / (math.pi / 2)) * DIMS[0]).astype(int), 0, DIMS[0] - 1)
    j = np.clip((td / (math.pi / 2) * DIMS[1]).astype(int), 0, DIMS[1] - 1)
    k = np.clip((pd / math.pi * DIMS[2]).astype(int), 0, DIMS[2] - 1)
    return i, j, k


def lookup(table: np.ndarray, wi: np.ndarray, wo: np.ndarray, channel: str = "mean") -> np.ndarray:
    """The table's value at each direction pair (nearest bin), 1/sr; NaN where the table has no data."""
    i, j, k = _index(np.asarray(wi, float), np.asarray(wo, float))
    v = table[:, i, j, k]
    bad = (v < 0).any(0)
    out = v.mean(0) if channel == "mean" else v["rgb".index(channel)]
    return np.where(bad, np.nan, out)


def sample(table: np.ndarray, angles: dict[str, np.ndarray], channel: str = "mean") -> dict[str, np.ndarray]:
    """The table read at a run's angles, as `fit.fit` takes it. Rows without data are left out."""
    f = lookup(table, _fit._vec(angles["theta_i"], angles["phi_i"]), _fit._vec(angles["theta_r"], angles["phi_r"]), channel)
    ok = np.isfinite(f)
    return {**{k: np.asarray(angles[k])[ok] for k in ("theta_i", "phi_i", "theta_r", "phi_r")}, "f": f[ok]}


def open_published(path: str | Path):
    """-> (read(wi, wo, channel), facts for published.json, how the file was read)."""
    from . import rgl
    path = Path(path)
    if rgl.is_tensor_file(path):
        mat = rgl.read_rgl(path)
        facts = {"source": "RGL-EPFL material database (Dupuy and Jakob, 2018); see the database's terms of use",
                 "description": mat.description, "isotropic": mat.isotropic}
        how = "the file is read at the run's own direction pairs (interpolated as the database's own loader does)"
        if not mat.isotropic:
            how += "; the material is not isotropic and the sample's turn on the table is not matched to the file's"
        return mat.lookup, facts, how
    if path.stat().st_size != 12 + 3 * int(np.prod(DIMS)) * 8 and path.suffix.lower() != ".binary":
        raise ValueError(f"{path.name}: neither a MERL BRDF file (.binary) nor an RGL material file (*_rgb.bsdf)")
    table = read_merl(path)
    return (lambda wi, wo, channel: lookup(table, wi, wo, channel),
            {"source": "MERL BRDF database (Matusik et al., 2003); research and academic use"},
            "the table is read at the run's own direction pairs (nearest bin, 1 degree)")


def compare(run: str | Path, merl: str | Path, channel: str = "mean") -> dict:
    """Both fits and the verdict -> <run>/published.json and published.svg. `merl`: a file of either database."""
    from .plot import line_chart
    run, merl = Path(run), Path(merl)
    read, facts, how = open_published(merl)
    data = _fit.load_curve(run)
    pub_all = read(_fit._vec(data["theta_i"], data["phi_i"]), _fit._vec(data["theta_r"], data["phi_r"]), channel)
    ok = np.isfinite(pub_all)
    if ok.sum() < 20:
        raise ValueError(f"only {int(ok.sum())} of the run's {len(ok)} rows have data in {merl.name}: too few to compare")
    meas = {k: v[ok] for k, v in data.items()}
    pub = {**meas, "f": pub_all[ok]}
    a, b = _fit.fit(meas), _fit.fit(pub)
    ratio = a["roughness"] / b["roughness"]
    k = float((meas["f"] * pub["f"]).sum() / (meas["f"] ** 2).sum())     # one free scale: a run may hold relative values
    rms = float(np.sqrt(np.mean((k * meas["f"] - pub["f"]) ** 2)) / pub["f"].max() * 100)
    keep = ("base_color", "roughness", "metallic", "rms_pct_of_peak")
    left = int((~ok).sum())
    res = {"criterion": "fitted roughness within 20 % of the published fit (step M48.1)",
           "agree": bool(abs(ratio - 1) <= WITHIN), "roughness_ratio": round(float(ratio), 3),
           "measured": {**{q: a[q] for q in keep}, "run": run.name},
           "published": {**{q: b[q] for q in keep}, "file": merl.name, "sha256": hashlib.sha256(merl.read_bytes()).hexdigest(), **facts},
           "rows": int(ok.sum()), "rows_measured": int(len(ok)), "channel": CHANNELS[channel],
           "scale_measured_to_published": round(k, 4), "curve_rms_pct_after_scaling": round(rms, 2),
           "note": how + " and fitted with the same model; base colour is compared only when the run is absolute"
                   + (f"; {left} rows the file has no data for are left out of both fits" if left else ""),
           "limits": ["another piece of the same material: paint batch, finish and wear differ",
                      "one grey camera channel against an average of three colour channels",
                      "the three-number model is fitted to both; it may fit neither well (see each rms_pct_of_peak)"]}
    (run / "published.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    inplane = np.abs(np.abs(((meas["phi_r"] - meas["phi_i"] + 180) % 360) - 180) - 180) < 1.0
    series = []
    tis = sorted(set(np.round(meas["theta_i"][inplane]).tolist()))
    for ti in [t for t in tis if t > 0][:: max(1, len(tis) // 4)][:4]:
        sel = inplane & (np.round(meas["theta_i"]) == ti)
        order = np.argsort(meas["theta_r"][sel])
        tr = meas["theta_r"][sel][order]
        series.append({"label": f"θi {ti:g}°", "points": list(zip(tr, (k * meas["f"][sel])[order])),
                       "line": list(zip(tr, pub["f"][sel][order]))})
    (run / "published.svg").write_text(line_chart(
        series, f"{run.name}: measured (points, × {k:.3g}) against published {merl.name} (lines)",
        "θr (deg, in the plane of incidence)", "BRDF (1/sr)",
        f"roughness measured {a['roughness']} / published {b['roughness']} = {ratio:.2f}; "
        f"{'within' if res['agree'] else 'outside'} 20 %"), encoding="utf-8")
    return res
