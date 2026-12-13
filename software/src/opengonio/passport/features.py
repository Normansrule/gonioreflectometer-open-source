"""Fixed formulas on a standard grid of directions: the numbers a finish, a description and a comparison are made of.

A run can hold 100 rows or 2000, in any directions. Stage 1 turns it into a model that can be asked anywhere, so
every material is read on the same 32 x 32 x 32 grid of (theta_h, theta_d, phi_d): theta_h on a square-root scale
(dense near the mirror direction, as the MERL tables are), the other two evenly. Directions that would put the lamp
or the camera below the surface are left out, and so are those past RANGE_DEG from the normal: the machine does not
go there, and a network asked there would be guessing.

The finish bounds were written for tables that cover the whole hemisphere, where most of a glossy surface's light
sits at grazing angles. Within RANGE_DEG the same surfaces give smaller shares, so the bounds are converted with the
simulated machine's surface model: the roughness at which the full-hemisphere share crosses a bound, and that
roughness's share within RANGE_DEG (test_passport.py recomputes this). Design values still; not tuned on data.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from . import halfdiff

LEVELS = ("flat", "eggshell", "satin", "semi-gloss", "gloss", "mirror")
RANGE_DEG = 75.0                               # the plans' largest angle from the normal
FULL_BOUNDS = (0.10, 0.25, 0.50, 0.85, 0.97)   # top-1 % share at which the next level starts, whole hemisphere (the design's values)
BOUNDS = (0.014, 0.026, 0.11, 0.374, 0.575)    # the same bounds within RANGE_DEG
CUTS_DEG = (15.0, 30.0, 45.0)                  # difference angles at which the highlight is cut (lamp to camera: twice these)
NEAR_BOUND = 0.2                               # a share within this fraction of a bound: another fit of the same run can land on the other side
STANDS_OUT = 1.25                              # a highlight: at least this many times the cut's floor at the mirror direction
NEAR_DEG, NEAR_ROWS = 5.0, 8                   # a width is called resolved only with this many shots this near the mirror direction

def r2(truth, guess) -> float:
    truth, guess = np.asarray(truth, float), np.asarray(guess, float)
    return float(1 - ((truth - guess) ** 2).sum() / max(((truth - truth.mean()) ** 2).sum(), 1e-12))


@lru_cache(maxsize=4)
def canonical(n: int = 32) -> dict:
    i = (np.arange(n) + 0.5) / n
    th, td, pd = np.meshgrid(i * i * (np.pi / 2), i * (np.pi / 2), i * np.pi, indexing="ij")
    th, td, pd = th.ravel(), td.ravel(), pd.ravel()
    wi, wo = halfdiff.decode(th, td, pd)
    ai, ao = halfdiff.angles(wi), halfdiff.angles(wo)
    return {"angles": np.stack([ai[0], ai[1], ao[0], ao[1]], 1), "theta_h": th, "theta_d": td, "phi_d": pd,
            "valid": (wi[:, 2] > 0.02) & (wo[:, 2] > 0.02), "wi": wi, "wo": wo}


def in_range(g: dict) -> np.ndarray:
    return g["valid"] & (g["angles"][:, 0] <= np.radians(RANGE_DEG)) & (g["angles"][:, 2] <= np.radians(RANGE_DEG))


def top1_share(values) -> float:
    """Share of all reflected light that sits in the brightest 1 % of directions: near 0 for chalk, near 1 for a mirror."""
    v = np.sort(np.asarray(values, float).ravel())
    k = max(1, len(v) // 100)
    return float(v[-k:].sum() / max(v.sum(), 1e-12))


def finish(share: float) -> dict:
    level = int(np.searchsorted(BOUNDS, share, side="right"))
    gaps = [abs(share / b - 1.0) for b in BOUNDS]
    k = int(np.argmin(gaps))                                     # the closest bound: between LEVELS[k] and LEVELS[k + 1]
    near = LEVELS[k + 1 if level == k else k] if gaps[k] <= NEAR_BOUND and level in (k, k + 1) else None
    return {"class": LEVELS[level], "level": level, "near": near, "scale": list(LEVELS),
            "from": "rule on the top-1 % share within 75 degrees (bounds are design values, not yet tuned on data; "
                    "reads low when the run has few shots near the mirror direction)"}


def half_width(reflect) -> float | None:
    """How wide the highlight is: the half angle, in degrees, at which it falls to half its height above the floor.
    Cut in the plane of incidence at three lamp-to-camera angles, each as far from the mirror direction as the
    machine's range allows; the floor is the lowest value on the cut; the answer is the median of the three.
    reflect(angles) gives the brightness for rows of (theta_in, phi_in, theta_out, phi_out) in radians.
    None when no highlight stands out (under STANDS_OUT times the floor at the mirror direction)."""
    got = []
    for cut in CUTS_DEG:
        th, td = np.radians(np.arange(0.0, RANGE_DEG - cut + 0.05, 0.1)), np.radians(cut)
        wi, wo = halfdiff.decode(th, np.full(len(th), td), np.full(len(th), np.pi / 2))
        ai, ao = halfdiff.angles(wi), halfdiff.angles(wo)
        v = np.asarray(reflect(np.stack([ai[0], ai[1], ao[0], ao[1]], 1)), float).reshape(len(th), -1).mean(1)
        floor = float(v.min())
        if v[0] < STANDS_OUT * floor:
            continue
        half = floor + (v[0] - floor) / 2
        k = int(np.nonzero(v <= half)[0][0])                         # v[0] is above half and the floor is below it: 1 <= k
        got.append(th[k - 1] + (v[k - 1] - half) / max(v[k - 1] - v[k], 1e-12) * (th[k] - th[k - 1]))
    return round(float(np.degrees(np.median(got))), 2) if got else None


def resolved(width: float | None, angles) -> tuple[bool | None, str | None]:
    """Whether the run's own shots can carry a highlight this narrow, and the sentence that says why not.

    The networks draw a smooth curve through the shots. With no shot on the flank of a narrow highlight the curve
    there is a guess: every eighth reachable direction read a 2.3 degree highlight as 7 degrees, and an active run
    of 96 shots read a 3.3 degree one as 0.3 (test_passport.py). So a width counts as resolved only when the run has NEAR_ROWS shots within NEAR_DEG of the mirror direction and one
    of them, off the mirror direction itself, inside half the width. None when there is no width or no rows."""
    if width is None or angles is None:
        return None, None
    th = np.degrees(halfdiff.encode(*np.asarray(angles, float).T)[0])
    near, off = int((th < NEAR_DEG).sum()), th[th > 0.25]
    first = float(off.min()) if len(off) else None
    if near >= NEAR_ROWS and first is not None and first <= width / 2:
        return True, None
    where = "none is off the mirror direction" if first is None else f"the nearest one off it is at {first:.2f} degrees"
    return False, (f"not resolved: the run has {near} shots within {NEAR_DEG:g} degrees of the mirror direction and {where}; "
                   "these shots cannot tell how wide the highlight is")


def summary(ens, angles=None) -> dict:
    """angles: the run's rows (radians), to say whether they can carry the highlight's width; without them nothing is claimed."""
    g = canonical()
    ok = in_range(g)
    mean, spread = ens.predict(g["angles"][ok])
    refl = np.maximum(np.expm1(mean), 0.0) / ens.scale          # back in the run's own units
    v = refl.mean(1)                                             # one brightness per direction
    p90, p99 = np.percentile(v, [90, 99])
    diffuse, specular = v < p90, v >= p99                        # lobe labels: below the 90th percentile, the top 1 %, between
    td = g["theta_d"][ok]
    width = half_width(lambda a: ens.reflectance(a).mean(1))
    seen, why = resolved(width, angles)
    total = max(v.sum(), 1e-12)
    low, high = diffuse & (td < np.radians(30)), diffuse & (td > np.radians(70))
    share = top1_share(v)
    return {"top1_share": round(share, 4), "peak_per_sr": round(float(v.max()), 4),
            "highlight_width_deg": width if seen else None,      # given only when the run's shots can carry it
            "highlight_width_raw_deg": width, "highlight_resolved": seen, "highlight_note": why,
            "base_per_sr": [round(float(x), 5) for x in refl[diffuse].mean(0)],
            "highlight_per_sr": [round(float(x), 4) for x in refl[specular].mean(0)],
            "grazing_rise": round(float(v[high].mean() / max(v[low].mean(), 1e-9)), 3) if high.any() and low.any() else None,
            "lobes": {"diffuse": float(v[diffuse].sum() / total), "transition": float(v[~diffuse & ~specular].sum() / total),
                      "specular": float(v[specular].sum() / total)},
            "mean_spread": round(float(spread.mean()), 4), "finish": finish(share)}
