"""Read a material of the RGL-EPFL material database [R16] (Dupuy and Jakob, 2018 [R15]): the `*_rgb.bsdf` files.

Layout, from the database authors' loader (github.com/rgl-epfl/brdf-loader, powitacq_rgb): a "tensor file" (header
`tensor_file`, version 1.0, then named arrays) holding

  theta_i, phi_i   the lamp angles the material was measured at (radians)
  ndf, sigma       the distribution of surface normals and the projected area, on a unit square
  vndf             per lamp angle, the density of visible normals: it defines a warp of the unit square
  rgb              per lamp angle and colour channel, the reflectance on that warped square

A value is read in three steps: turn the half-way direction into a point of the unit square (square-root spacing in
angle), undo the warp for this lamp angle, interpolate `rgb` there and multiply by ndf / (4 sigma). This module follows
that loader step for step in double precision; tests/test_published_rgl.py holds values from the loader itself.

Only the red-green-blue files are read. The spectral files (`*_spec.bsdf`) hold `spectra` instead of `rgb`.
The files are not part of this repository: download the material yourself and keep to the database's terms.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np

MAGIC = b"tensor_file\0"
DTYPES = {1: "u1", 2: "i1", 3: "<u2", 4: "<i2", 5: "<u4", 6: "<i4", 7: "<u8", 8: "<i8", 9: "<f2", 10: "<f4", 11: "<f8"}
EDGE = 1.0 - 0.99999994                       # the loader keeps samples this far from 0 and 1


def u2theta(u):
    return np.square(u) * (math.pi / 2)


def u2phi(u):
    return (2.0 * np.asarray(u) - 1.0) * math.pi


def theta2u(theta):
    return np.sqrt(np.asarray(theta) * (2.0 / math.pi))


def phi2u(phi):
    return (np.asarray(phi) + math.pi) / (2.0 * math.pi)


def is_tensor_file(path: str | Path) -> bool:
    with open(path, "rb") as fh:
        return fh.read(len(MAGIC)) == MAGIC


def read_tensor(path: str | Path) -> dict[str, np.ndarray]:
    raw = Path(path).read_bytes()
    name = Path(path).name
    if raw[:12] != MAGIC or len(raw) < 18:
        raise ValueError(f"{name}: not an RGL material file (no 'tensor_file' header)")
    if tuple(raw[12:14]) != (1, 0):
        raise ValueError(f"{name}: tensor file version {raw[12]}.{raw[13]}; this reader knows 1.0")
    (count,), at, out = struct.unpack_from("<I", raw, 14), 18, {}
    try:
        for _ in range(count):
            (n,) = struct.unpack_from("<H", raw, at)
            key = raw[at + 2: at + 2 + n].decode("utf-8")
            rank, kind, offset = struct.unpack_from("<HBQ", raw, at + 2 + n)
            shape = struct.unpack_from(f"<{rank}Q", raw, at + 2 + n + 11)
            at += 2 + n + 11 + 8 * rank
            if kind not in DTYPES:
                raise ValueError(f"{name}: field {key!r} has an unknown number type ({kind})")
            dt = np.dtype(DTYPES[kind])
            size = int(np.prod(shape, dtype=np.int64)) * dt.itemsize
            if offset + size > len(raw):
                raise ValueError(f"{name}: cut short: field {key!r} ends at byte {offset + size}, the file has {len(raw)}")
            out[key] = np.frombuffer(raw, dt, size // dt.itemsize, offset).reshape(shape)
    except (struct.error, UnicodeDecodeError) as exc:
        raise ValueError(f"{name}: cut short or damaged ({exc})") from None
    return out


class Warp:
    """A table on the unit square, linear between its nodes, that may depend on extra parameters (linear between
    their tabulated values too). cdf=True also builds the tables to use it as a map of the unit square onto itself
    (`sample`) and back (`invert`). The loader's Marginal2D, for many points at once."""

    def __init__(self, data: np.ndarray, params: tuple[np.ndarray, ...] = (), cdf: bool = False):
        data = np.asarray(data, float)
        if data.ndim != len(params) + 2 or data.shape[:-2] != tuple(len(p) for p in params):
            raise ValueError("table and parameter grids do not match")
        self.params = tuple(np.asarray(p, float) for p in params)
        self.h, self.w = data.shape[-2:]
        self.scale = 1.0
        if cdf:
            cond = np.zeros_like(data)
            cond[..., 1:] = np.cumsum(0.5 * (data[..., :-1] + data[..., 1:]), -1)
            marg = np.zeros(data.shape[:-1])
            marg[..., 1:] = np.cumsum(0.5 * (cond[..., :-1, -1] + cond[..., 1:, -1]), -1)
            norm = 1.0 / marg[..., -1]
            self.cond, self.marg, data = cond * norm[..., None, None], marg * norm[..., None], data * norm[..., None, None]
            self.scale = float((self.w - 1) * (self.h - 1))
        self.data = data

    def _corners(self, par) -> list[tuple[tuple[np.ndarray, ...], np.ndarray]]:
        """The tabulated parameter slices around each point, with their weights."""
        n = len(np.atleast_1d(par[0])) if par else 1
        corners = [((), np.ones(n))]
        for values, p in zip(self.params, par):
            p = np.atleast_1d(np.asarray(p, float))
            if len(values) == 1:
                corners = [(idx + (np.zeros(n, int),), w) for idx, w in corners]
                continue
            i = np.clip(np.searchsorted(values, p, side="right") - 1, 0, len(values) - 2)
            w1 = np.clip((p - values[i]) / (values[i + 1] - values[i]), 0.0, 1.0)
            corners = [(idx + (i + d,), w * (w1 if d else 1.0 - w1)) for idx, w in corners for d in (0, 1)]
        return corners

    @staticmethod
    def _get(table, corners, *at):
        """Parameter-interpolated table values; `at` indexes the trailing axes (arrays or slices)."""
        total = 0.0
        for idx, w in corners:
            v = table[idx + at] if idx else table[at]
            total = total + (w.reshape(-1, *([1] * (np.ndim(v) - 1))) if np.ndim(v) > 1 else w) * v
        return total

    def _cell(self, pos):
        p = np.asarray(pos, float) * [self.w - 1, self.h - 1]
        cell = np.minimum(np.maximum(p, 0).astype(int), [self.w - 2, self.h - 2])
        return cell[:, 0], cell[:, 1], p - cell

    def eval(self, pos, par=()) -> np.ndarray:
        c = self._corners(par) if self.params else [((), np.ones(len(pos)))]
        x, y, w1 = self._cell(pos)
        w0 = 1.0 - w1
        v00, v10 = self._get(self.data, c, y, x), self._get(self.data, c, y, x + 1)
        v01, v11 = self._get(self.data, c, y + 1, x), self._get(self.data, c, y + 1, x + 1)
        return (w0[:, 1] * (w0[:, 0] * v00 + w1[:, 0] * v10) + w1[:, 1] * (w0[:, 0] * v01 + w1[:, 0] * v11)) * self.scale

    def invert(self, pos, par=()) -> tuple[np.ndarray, np.ndarray]:
        """Where `sample` would have had to start to land on pos, and the density there."""
        c = self._corners(par)
        x, y, s = self._cell(pos)
        sx, sy = s[:, 0], s[:, 1]
        v00, v10 = self._get(self.data, c, y, x), self._get(self.data, c, y, x + 1)
        v01, v11 = self._get(self.data, c, y + 1, x), self._get(self.data, c, y + 1, x + 1)
        c0, c1 = (1 - sy) * v00 + sy * v01, (1 - sy) * v10 + sy * v11
        pdf = (1 - sx) * c0 + sx * c1
        sx = sx * (c0 + 0.5 * sx * (c1 - c0))
        sx = sx + (1 - sy) * self._get(self.cond, c, y, x) + sy * self._get(self.cond, c, y + 1, x)
        last = np.full_like(x, self.w - 1)
        r0, r1 = self._get(self.cond, c, y, last), self._get(self.cond, c, y + 1, last)
        sx = sx / ((1 - sy) * r0 + sy * r1)
        sy = sy * (r0 + 0.5 * sy * (r1 - r0)) + self._get(self.marg, c, y)
        return np.stack([sx, sy], -1), pdf * self.scale

    def sample(self, s, par=()) -> tuple[np.ndarray, np.ndarray]:
        """Map points of the unit square so that evenly spread points come out spread like the table."""
        c = self._corners(par)
        s = np.clip(np.asarray(s, float), EDGE, 1.0 - EDGE)
        sx, sy = s[:, 0].copy(), s[:, 1].copy()
        rows = np.arange(len(sx))
        marg = self._get(self.marg, c, slice(None))
        row = np.clip((marg < sy[:, None]).sum(1) - 1, 0, self.h - 2)
        sy = sy - marg[rows, row]
        line0, line1 = self._get(self.cond, c, row, slice(None)), self._get(self.cond, c, row + 1, slice(None))
        r0, r1 = line0[:, -1], line1[:, -1]
        sy = _solve(sy, r0, r1)
        sx = sx * ((1 - sy) * r0 + sy * r1)
        line = (1 - sy)[:, None] * line0 + sy[:, None] * line1
        col = np.clip((line < sx[:, None]).sum(1) - 1, 0, self.w - 2)
        sx = sx - line[rows, col]
        v00, v10 = self._get(self.data, c, row, col), self._get(self.data, c, row, col + 1)
        v01, v11 = self._get(self.data, c, row + 1, col), self._get(self.data, c, row + 1, col + 1)
        c0, c1 = (1 - sy) * v00 + sy * v01, (1 - sy) * v10 + sy * v11
        sx = _solve(sx, c0, c1)
        out = np.stack([(col + sx) / (self.w - 1), (row + sy) / (self.h - 1)], -1)
        return out, ((1 - sx) * c0 + sx * c1) * self.scale


def _solve(area, a, b):
    """How far along a segment whose height goes linearly from a to b the area under it reaches `area`."""
    flat = np.abs(a - b) < 1e-4 * (a + b)
    root = a - np.sqrt(np.maximum(a * a - 2.0 * area * (a - b), 0.0))
    return np.where(flat, 2.0 * area / np.where(flat, a + b, 1.0), root / np.where(flat, 1.0, a - b))


@dataclass(frozen=True)
class Material:
    theta_i: np.ndarray
    phi_i: np.ndarray
    ndf: Warp
    sigma: Warp
    vndf: Warp
    rgb: tuple[Warp, Warp, Warp]
    isotropic: bool
    description: str

    def eval(self, wi, wo) -> np.ndarray:
        """Red, green, blue reflectance (1/sr) for lamp and view directions (normal +Z); 0 below the surface."""
        wi, wo = np.atleast_2d(np.asarray(wi, float)), np.atleast_2d(np.asarray(wo, float))
        up = (wi[:, 2] > 0) & (wo[:, 2] > 0)
        wi_, wo_ = np.where(up[:, None], wi, [0.0, 0.0, 1.0]), np.where(up[:, None], wo, [0.0, 0.0, 1.0])
        wm = wi_ + wo_
        wm = wm / np.linalg.norm(wm, axis=1, keepdims=True)
        polar = lambda d: 2.0 * np.arcsin(np.clip(0.5 * np.sqrt(d[:, 0] ** 2 + d[:, 1] ** 2 + (d[:, 2] - 1.0) ** 2), 0, 1))  # noqa: E731
        ti, pi_ = polar(wi_), np.arctan2(wi_[:, 1], wi_[:, 0])
        tm, pm = polar(wm), np.arctan2(wm[:, 1], wm[:, 0])
        u_wi = np.stack([theta2u(ti), phi2u(pi_)], -1)
        v = phi2u(pm - pi_ if self.isotropic else pm)
        u_wm = np.stack([theta2u(tm), v - np.floor(v)], -1)
        par = (pi_, ti)
        s, _ = self.vndf.invert(u_wm, par)
        scale = self.ndf.eval(u_wm) / (4.0 * self.sigma.eval(u_wi))
        out = np.stack([ch.eval(s, par) for ch in self.rgb], -1) * scale[:, None]
        return np.where(up[:, None], out, 0.0)

    def lookup(self, wi, wo, channel: str = "mean") -> np.ndarray:
        """One number per direction pair, as published.lookup: NaN where the file holds nothing (below the surface)."""
        wi, wo = np.atleast_2d(np.asarray(wi, float)), np.atleast_2d(np.asarray(wo, float))
        f = self.eval(wi, wo)
        out = f.mean(1) if channel == "mean" else f[:, "rgb".index(channel)]
        return np.where((wi[:, 2] > 0) & (wo[:, 2] > 0), out, np.nan)


def read_rgl(path: str | Path) -> Material:
    t, name = read_tensor(path), Path(path).name
    if "rgb" not in t:
        what = "a spectral file (it holds 'spectra')" if "spectra" in t else "no 'rgb' field"
        raise ValueError(f"{name}: {what}; this reader takes the database's *_rgb.bsdf files")
    missing = [k for k in ("theta_i", "phi_i", "ndf", "sigma", "vndf") if k not in t]
    if missing:
        raise ValueError(f"{name}: not an RGL material file (missing {', '.join(missing)})")
    th, ph, rgb, vndf = t["theta_i"], t["phi_i"], t["rgb"], t["vndf"]
    grid = (len(ph), len(th))
    if (th.ndim != 1 or ph.ndim != 1 or t["ndf"].ndim != 2 or t["sigma"].ndim != 2 or vndf.ndim != 4 or vndf.shape[:2] != grid
            or rgb.ndim != 5 or rgb.shape[:3] != (*grid, 3)):
        raise ValueError(f"{name}: not an RGL material file (array shapes {({k: v.shape for k, v in t.items()})})")
    isotropic = len(ph) <= 2
    if not isotropic and round(2 * math.pi / float(ph[-1] - ph[0])) != 1:
        raise ValueError(f"{name}: the lamp's turn covers only part of a circle; the database's loader does not read that either")
    par = (ph.astype(float), th.astype(float))
    return Material(par[1], par[0], Warp(t["ndf"]), Warp(t["sigma"]), Warp(vndf, par, cdf=True),
                    tuple(Warp(rgb[:, :, c], par) for c in range(3)), isotropic,
                    bytes(t["description"]).decode("utf-8", "replace").strip("\0 \n") if "description" in t else "")
