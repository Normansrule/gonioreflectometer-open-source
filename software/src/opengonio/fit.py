"""Fit a game-engine material to a measured curve: `opengonio fit data/<run>` -> fit.json + fit.svg (stage 07, M24).

Model: Lambert diffuse + GGX specular, metallic-roughness parameters (the glTF / Unreal / Unity / Blender
convention) [R6][R2]. Grey (one channel): base colour is a single value 0–1.
Search: coarse grid over (base colour, roughness, metallic), then three finer grids around the best point;
the error is the RMS of f_r - model over all rows, reported as % of the measured peak.
Validation: the same fit on 4 of every 5 rows, scored on the 5th (holdout RMS); a holdout RMS far above the fit RMS
means the model or the sampling does not support the parameters. fit.json records what was fitted (curve file and
calibration id, quantity, model) - a material fitted to relative values is labelled so.
Correction: learn_correction() regresses log(measured / model) on two angles and keeps the result only when it lowers
the error on the held-out rows; fit.json -> "correction". The three engine numbers stay as fitted.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np


def _vec(theta, phi) -> np.ndarray:
    t, p = np.radians(theta), np.radians(phi)
    return np.stack([np.sin(t) * np.cos(p), np.sin(t) * np.sin(p), np.cos(t)], axis=-1)


def ggx(wi: np.ndarray, wo: np.ndarray, base: float, rough: float, metal: float, f0_d: float = 0.04) -> np.ndarray:
    """Vectorised twin of brdf.models.ggx_brdf (same formula, arrays of unit vectors, normal = +Z)."""
    ci, co = wi[..., 2], wo[..., 2]
    h = wi + wo
    h = h / np.linalg.norm(h, axis=-1, keepdims=True)
    a = max(rough * rough, 1e-4)
    a2 = a * a
    ch = h[..., 2]
    d = a2 / (math.pi * (ch * ch * (a2 - 1) + 1) ** 2)
    g = 2 * ci * co / (co * np.sqrt(ci * ci * (1 - a2) + a2) + ci * np.sqrt(co * co * (1 - a2) + a2))
    f0 = f0_d * (1 - metal) + base * metal
    f = f0 + (1 - f0) * (1 - np.clip((wi * h).sum(-1), 0, 1)) ** 5
    out = d * g * f / (4 * ci * co) + (1 - metal) * (1 - f) * base / math.pi
    return np.where((ci > 0) & (co > 0), out, 0.0)


def load_curve(run: str | Path) -> dict[str, np.ndarray]:
    rows = [r for r in csv.DictReader((Path(run) / "curve.csv").open(encoding="utf-8")) if r.get("brdf_per_sr")]
    if not rows:
        raise ValueError("curve.csv has no brdf_per_sr values: run `opengonio calibrate dark` and `calibrate white` first")
    col = lambda k: np.array([float(r[k]) for r in rows])  # noqa: E731
    return {"theta_i": col("theta_i"), "phi_i": col("phi_i"), "theta_r": col("theta_r"), "phi_r": col("phi_r"),
            "f": col("brdf_per_sr")}


def fit(data: dict[str, np.ndarray]) -> dict:
    wi, wo, f = _vec(data["theta_i"], data["phi_i"]), _vec(data["theta_r"], data["phi_r"]), data["f"]
    err = lambda p: float(np.sqrt(np.mean((ggx(wi, wo, *p) - f) ** 2)))  # noqa: E731
    grids = [np.linspace(0, 1, 21), np.linspace(0.05, 1, 20), np.linspace(0, 1, 11)]
    best = min(((b, r, m) for b in grids[0] for r in grids[1] for m in grids[2]), key=err)
    span = [0.05, 0.05, 0.1]
    for _ in range(3):
        cand = [np.clip(np.linspace(best[k] - span[k], best[k] + span[k], 9), lo, 1.0)
                for k, lo in enumerate((0.0, 0.03, 0.0))]
        best = min(((b, r, m) for b in cand[0] for r in cand[1] for m in cand[2]), key=err)
        span = [s / 4 for s in span]
    b, r, m = (round(float(v), 3) for v in best)
    rms = err(best)
    peak = float(f.max())
    return {"base_color": b, "roughness": r, "metallic": m, "rms_per_sr": round(rms, 5),
            "rms_pct_of_peak": round(100 * rms / peak, 2), "rows": int(len(f)),
            "engines": {"glTF / Blender Principled BSDF": {"Base Color": [b, b, b], "Roughness": r, "Metallic": m},
                        "Unreal": {"BaseColor": [b, b, b], "Roughness": r, "Metallic": m, "Specular": 0.5},
                        "Unity (URP Lit, metallic)": {"Base Map": [b, b, b], "Smoothness": round(1 - r, 3), "Metallic": m}}}


def holdout(data: dict[str, np.ndarray], every: int = 5) -> dict | None:
    """Fit on all rows except every `every`-th, score on those. None when there are too few rows to hold any out."""
    n = len(data["f"])
    test = np.arange(n) % every == every - 1
    if test.sum() < 2 or (~test).sum() < 6:
        return None
    train = fit({k: v[~test] for k, v in data.items()})
    wi, wo = _vec(data["theta_i"][test], data["phi_i"][test]), _vec(data["theta_r"][test], data["phi_r"][test])
    pred = ggx(wi, wo, train["base_color"], train["roughness"], train["metallic"])
    rms = float(np.sqrt(np.mean((pred - data["f"][test]) ** 2)))
    return {"rows_held_out": int(test.sum()), "rule": f"every {every}th row", "rms_per_sr": round(rms, 5),
            "rms_pct_of_peak": round(100 * rms / float(data["f"].max()), 2),
            "params_from_training_rows": {k: train[k] for k in ("base_color", "roughness", "metallic")}}


# ---- learned correction -------------------------------------------------------------------------------------------
# measured ~ model * exp(c . basis(half angle, difference angle)): a factor, so the result stays positive. Isotropic:
# the angle about the normal is not a term. The engines' three numbers cannot hold it; the software renderer and
# fit.json do.
CORR_MIN_ROWS = 40           # training rows below which nothing is learned
CORR_KEEP = 0.8              # kept only if the held-out error falls to this share of the model's, or lower
CORR_CLAMP = (0.25, 4.0)     # the factor's bounds
CORR_RIDGE = (1e-2, 1e-1, 1.0, 10.0)     # stiffness candidates; one is chosen by cross-validation on the training rows


def _angles(wi: np.ndarray, wo: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Half angle (normal to half-way direction) and difference angle (lamp to half-way direction), radians."""
    h = wi + wo
    h = h / np.maximum(np.linalg.norm(h, axis=-1, keepdims=True), 1e-12)
    return np.arccos(np.clip(h[..., 2], -1, 1)), np.arccos(np.clip((wi * h).sum(-1), -1, 1))


def _basis(th: np.ndarray, td: np.ndarray, rng: dict) -> np.ndarray:
    """12 smooth terms. Angles are held at the measured range's edges, so nothing is extrapolated."""
    (h0, h1), (d0, d1) = (np.radians(rng["half_angle"]), np.radians(rng["difference_angle"]))
    u = np.sqrt(np.clip(th, h0, h1) / (math.pi / 2))          # square root: more resolution near the highlight
    v = np.clip(td, d0, d1) / (math.pi / 2)
    return np.stack([u ** i * v ** j for i in range(4) for j in range(3)], axis=-1)


def _ridge(X: np.ndarray, y: np.ndarray, lam: float) -> np.ndarray:
    return np.linalg.solve(X.T @ X + lam * np.eye(X.shape[1]), X.T @ y)


def _learn(wi, wo, f, model, floor: float) -> dict:
    """Coefficients from these rows only. The ridge strength is chosen by leaving out every 4th of them in turn."""
    th, td = _angles(wi, wo)
    rng = {"half_angle": [round(float(np.degrees(th.min())), 2), round(float(np.degrees(th.max())), 2)],
           "difference_angle": [round(float(np.degrees(td.min())), 2), round(float(np.degrees(td.max())), 2)]}
    X, y = _basis(th, td, rng), np.log((f + floor) / (model + floor))
    fold = np.arange(len(y)) % 4

    def cv(lam):                                               # scored as the result is judged: in reflectance, not in its logarithm
        return sum(float(np.sum((model[fold == k] * np.clip(np.exp(X[fold == k] @ _ridge(X[fold != k], y[fold != k], lam)), *CORR_CLAMP)
                                 - f[fold == k]) ** 2)) for k in range(4))
    lam = min(CORR_RIDGE, key=cv)
    return {"range_deg": rng, "ridge": lam, "floor_per_sr": floor, "coef": [round(float(c), 6) for c in _ridge(X, y, lam)]}


def correction_factor(corr: dict | None, wi: np.ndarray, wo: np.ndarray) -> np.ndarray:
    """What to multiply the model by, per direction pair (normal = +Z). 1 when there is no kept correction."""
    if not corr or not corr.get("used"):
        return np.ones(np.broadcast_shapes(wi.shape[:-1], wo.shape[:-1]))
    th, td = _angles(wi, wo)
    return np.clip(np.exp(_basis(th, td, corr["range_deg"]) @ np.asarray(corr["coef"])), *corr["clamp"])


def learn_correction(data: dict[str, np.ndarray], every: int = 5) -> dict:
    """The correction and the verdict on it. Trained on the rows `holdout` trains on, scored on the rows it holds
    out; kept (used: true, refitted on every row) only if the held-out error drops to CORR_KEEP of the model's."""
    n = len(data["f"])
    test = np.arange(n) % every == every - 1
    out = {"used": False, "model": "exp(ridge regression on 12 terms of half angle and difference angle) x Lambert + GGX",
           "rule": f"kept if the error on every {every}th row, never used in training, is at most {CORR_KEEP} of the model's"}
    if (~test).sum() < CORR_MIN_ROWS or test.sum() < 8:
        return {**out, "reason": f"{int((~test).sum())} training rows: fewer than {CORR_MIN_ROWS}, nothing learned"}
    peak = float(data["f"].max())                                      # for the percentages only
    sub = lambda m: {k: v[m] for k, v in data.items()}                 # noqa: E731
    vec = lambda d: (_vec(d["theta_i"], d["phi_i"]), _vec(d["theta_r"], d["phi_r"]))   # noqa: E731
    tr, te = sub(~test), sub(test)
    floor = round(0.01 * float(tr["f"].max()), 6)                      # keeps dark rows from ruling the logarithm; training rows only
    p = fit(tr)
    par = (p["base_color"], p["roughness"], p["metallic"])
    gate = {**_learn(*vec(tr), tr["f"], ggx(*vec(tr), *par), floor), "used": True, "clamp": list(CORR_CLAMP)}
    model = ggx(*vec(te), *par)
    rms = lambda y: float(np.sqrt(np.mean((y - te["f"]) ** 2)))        # noqa: E731
    plain, fixed = rms(model), rms(model * correction_factor(gate, *vec(te)))
    out.update(rows_held_out=int(test.sum()), gate_coef=gate["coef"],
               holdout_rms_pct={"model": round(100 * plain / peak, 2), "corrected": round(100 * fixed / peak, 2)})
    if fixed > CORR_KEEP * plain:
        return {**out, "reason": "did not lower the held-out error enough: the three-number material is used as it is"}
    full = fit(data)
    kept = _learn(*vec(data), data["f"], ggx(*vec(data), full["base_color"], full["roughness"], full["metallic"]),
                  round(0.01 * peak, 6))
    return {**out, **kept, "used": True, "clamp": list(CORR_CLAMP),
            "note": "the held-out numbers are from the training-rows-only version; these coefficients use every row. "
                    "Outside range_deg the edge value is held. Game engines cannot load it: they draw the three numbers."}


def fit_run(run: str | Path) -> dict:
    from . import __version__
    from .plot import line_chart
    d = Path(run)
    data = load_curve(d)
    res = fit(data)
    meta = d / "curve.json"
    cprov = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {}
    res["holdout"] = holdout(data)
    res["correction"] = learn_correction(data)
    res["provenance"] = {"curve": "curve.csv", "calibration": cprov.get("calibration"),
                         "relative_only": cprov.get("relative_only"), "software": f"opengonio {__version__}",
                         "quantity": "grey BRDF of the signal plane mean(R,G,B) (one channel: no colour)",
                         "model": "Lambert + GGX, metallic-roughness, F0 dielectric 0.04",
                         "note": "an engine material approximates the measured curve; check holdout before use"}
    (d / "fit.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    inplane = np.abs(np.abs(((data["phi_r"] - data["phi_i"] + 180) % 360) - 180) - 180) < 1.0
    inplane |= (data["theta_i"] < 0.5) | (data["theta_r"] < 0.5)
    series = []
    tis = sorted(set(np.round(data["theta_i"][inplane]).tolist()))
    for ti in [t for t in tis if t > 0][:: max(1, len(tis) // 4)][:4]:
        sel = inplane & (np.round(data["theta_i"]) == ti)
        tr = np.linspace(0, max(data["theta_r"][sel].max(), 1), 60)
        wi = _vec(np.full_like(tr, ti), np.zeros_like(tr))
        wo = _vec(tr, np.full_like(tr, 180.0))
        model = ggx(wi, wo, res["base_color"], res["roughness"], res["metallic"])
        series.append({"label": f"θi {ti:g}°", "points": list(zip(data["theta_r"][sel], data["f"][sel])),
                       "line": list(zip(tr, model))})
    (d / "fit.svg").write_text(line_chart(
        series, f"Fit: base {res['base_color']}, roughness {res['roughness']}, metallic {res['metallic']}",
        "θr (deg, in the plane of incidence)", "BRDF (1/sr)",
        f"RMS {res['rms_pct_of_peak']} % of peak over {res['rows']} rows"), encoding="utf-8")
    return res
