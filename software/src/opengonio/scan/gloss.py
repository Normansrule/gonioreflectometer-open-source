"""Gloss that varies over a scanned surface: one roughness per texel, where the scan's photos caught its highlight.

During a turntable scan each point of the object is photographed under many angles between its normal and the
half-way direction of lamp and camera. For every texel and every roughness on a grid, the bake keeps the sums needed
to fit

    signal = A * cos(lamp angle) + B * lobe(roughness)          A, B >= 0

by least squares (A: the matte part, B: the strength of the highlight, both in the camera's units, so no absolute
calibration is needed: only the highlight's shape decides the roughness). The roughness with the smallest error wins.

A texel gets a value only where the photos carry evidence: enough photos, the half-way direction came within
NEAR_DEG of its normal, the highlight explains the signal far better than a matte surface would, and it stands out of
the matte level. Everything else is left unmeasured and takes a fallback (the machine's fit, or the median of the
measured texels).

Limits: with photos every 5 degrees the half-way direction moves about 4 degrees per photo, so a highlight narrower
than that is not resolved: the grid starts at roughness ALPHAS[0], and a texel that lands there is "that or
glossier". Faint highlights of rough non-metals do not stand out of the matte level and stay unmeasured. Shadows and
light bounced from other parts of the object are not modelled. Checked on simulated signals only.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

ALPHAS = np.round(np.arange(0.30, 1.0001, 0.05), 2)       # glTF roughness (the GGX width is its square)
MIN_VIEWS = 12                                             # photos of a texel before it is judged at all
NEAR_DEG = 10.0                                            # the half-way direction must have come this close to the normal
GAIN = 4.0                                                 # the highlight must cut the squared error at least this many times
STANDS_OUT = 0.10                                          # its peak, as a share of the matte level


def lobe(N: np.ndarray, V: np.ndarray, L: np.ndarray, roughness) -> np.ndarray:
    """Shape of the GGX highlight per unit lamp irradiance: D * G / (4 cos(view)). Fresnel is left to the strength B."""
    L = np.broadcast_to(np.asarray(L, float), N.shape)
    H = V + L
    H = H / np.maximum(np.linalg.norm(H, axis=1, keepdims=True), 1e-12)
    ci, co, ch = np.clip((N * L).sum(1), 0, 1), np.clip((N * V).sum(1), 1e-3, 1), np.clip((N * H).sum(1), 0, 1)
    a2 = np.maximum(np.asarray(roughness, float) ** 2, 1e-4) ** 2
    D = a2 / (np.pi * (ch * ch * (a2 - 1) + 1) ** 2)
    G = 2 * ci * co / (co * np.sqrt(ci * ci * (1 - a2) + a2) + ci * np.sqrt(co * co * (1 - a2) + a2) + 1e-12)
    return np.where(ci > 0, D * G / (4 * co), 0.0)


@dataclass
class Result:
    roughness: np.ndarray        # per texel; NaN where there is no evidence
    evidence: np.ndarray         # bool per texel
    strength: np.ndarray         # B: the highlight's strength in camera units (0 without evidence)
    views: np.ndarray            # photos that saw the texel lit
    matte: np.ndarray | None = None        # A: signal per unit cos(lamp angle), next to the highlight (or alone, without evidence)
    matte_only: np.ndarray | None = None   # A of a surface with no highlight at all: the comparison


class Accum:
    """Running sums per texel, so that no photo has to be kept. Memory: 4 * len(ALPHAS) + 6 numbers per texel."""

    def __init__(self, n: int, alphas: np.ndarray = ALPHAS):
        self.alphas = np.asarray(alphas, float)
        k = len(self.alphas)
        f = np.float64
        self.n = np.zeros(n, np.int32)
        self.sxx, self.sxv, self.svv, self.near = np.zeros(n, f), np.zeros(n, f), np.zeros(n, f), np.zeros(n, f)
        self.sxs, self.sss, self.svs = np.zeros((n, k), f), np.zeros((n, k), f), np.zeros((n, k), f)
        self.smax, self.ssum = np.zeros((n, k), f), np.zeros((n, k), f)
        self.xsum = np.zeros(n, f)

    def add(self, idx: np.ndarray, value: np.ndarray, N: np.ndarray, V: np.ndarray, L) -> None:
        """One photo: texels `idx` with their signal, normals, unit directions to the camera, and the lamp direction."""
        if not len(idx):
            return
        L = np.broadcast_to(np.asarray(L, float), N.shape)
        x, v = np.clip((N * L).sum(1), 0, 1), np.asarray(value, float)
        H = V + L
        H = H / np.maximum(np.linalg.norm(H, axis=1, keepdims=True), 1e-12)
        self.n[idx] += 1
        self.sxx[idx] += x * x
        self.sxv[idx] += x * v
        self.svv[idx] += v * v
        self.xsum[idx] += x
        self.near[idx] = np.maximum(self.near[idx], (N * H).sum(1))
        for k, a in enumerate(self.alphas):
            s = lobe(N, V, L, a)
            self.sxs[idx, k] += x * s
            self.sss[idx, k] += s * s
            self.svs[idx, k] += v * s
            self.ssum[idx, k] += s
            self.smax[idx, k] = np.maximum(self.smax[idx, k], s)

    def solve(self) -> Result:
        n = len(self.n)
        sxx, sxv, svv = self.sxx[:, None], self.sxv[:, None], self.svv[:, None]
        det = sxx * self.sss - self.sxs ** 2
        ok = det > 1e-12 * np.maximum(sxx * self.sss, 1e-300)
        A = np.where(ok, (sxv * self.sss - self.svs * self.sxs) / np.where(ok, det, 1), 0.0)
        B = np.where(ok, (self.svs * sxx - sxv * self.sxs) / np.where(ok, det, 1), 0.0)
        matte = np.where(sxx > 0, sxv / np.maximum(sxx, 1e-300), 0.0)                 # A when there is no highlight
        bad = ~ok | (B <= 0) | (A < 0)
        A, B = np.where(bad, matte, A), np.where(bad, 0.0, B)
        sse = svv - 2 * A * sxv - 2 * B * self.svs + A * A * sxx + 2 * A * B * self.sxs + B * B * self.sss
        sse = np.maximum(sse, 0.0)
        best = np.argmin(np.where(bad, np.inf, sse), axis=1)
        row = np.arange(n)
        a, b, e = A[row, best], B[row, best], sse[row, best]
        e0 = np.maximum(self.svv - self.sxv ** 2 / np.maximum(self.sxx, 1e-300), 0.0)   # error of a matte surface
        peak = b * (self.smax[row, best] - self.ssum[row, best] / np.maximum(self.n, 1))
        level = a * self.xsum / np.maximum(self.n, 1)
        evidence = ((self.n >= MIN_VIEWS) & ~bad[row, best] & (self.near >= np.cos(np.radians(NEAR_DEG)))
                    & (e0 >= GAIN * np.maximum(e, 1e-12 * self.svv)) & (peak >= STANDS_OUT * np.maximum(level, 1e-300)))
        alone = matte[:, 0]
        return Result(np.where(evidence, self.alphas[best], np.nan), evidence, np.where(evidence, b, 0.0), self.n.copy(),
                      np.where(evidence, a, alone), alone)


def predict(res: Result, N: np.ndarray, V: np.ndarray, L, highlights: bool = True) -> np.ndarray:
    """The signal the fitted texels would give in a photo with this lamp and camera. highlights False: the matte
    surface that fits the same photos best (what a texture without gloss can show)."""
    x = np.clip((N * np.broadcast_to(np.asarray(L, float), N.shape)).sum(1), 0, 1)
    if not highlights:
        return res.matte_only * x
    return res.matte * x + res.strength * lobe(N, V, L, np.where(res.evidence, res.roughness, 1.0))


def picture(res: Result, paint: np.ndarray, fallback: float | None = None) -> tuple[np.ndarray, dict]:
    """The roughness map as glTF reads it (green: roughness, blue: metallic factor passes through), plus red: 255 where
    the value was measured, 0 where it is the fallback. paint: the texels the result is about, in the picture's shape.
    fallback None: the median of the measured texels (0.5 if there are none)."""
    got = res.roughness[res.evidence]
    fb = float(fallback) if fallback is not None else (float(np.median(got)) if len(got) else 0.5)
    pic = np.zeros(paint.shape + (3,), np.uint8)
    pic[..., 1], pic[..., 2] = round(fb * 255), 255
    flat = np.where(res.evidence, res.roughness, fb)
    pic[paint, 0] = np.where(res.evidence, 255, 0)
    pic[paint, 1] = np.round(np.clip(flat, 0, 1) * 255).astype(np.uint8)
    info = {"measured_pct": round(100 * float(res.evidence.mean()), 1) if len(res.evidence) else 0.0, "fallback": fb,
            "median": float(np.median(got)) if len(got) else None, "low": float(got.min()) if len(got) else None,
            "high": float(got.max()) if len(got) else None, "resolution_limit": float(ALPHAS[0])}
    return pic, info
