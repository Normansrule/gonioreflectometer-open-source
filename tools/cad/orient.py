#!/usr/bin/env python3
"""How a printed part lies on the bed. A part is modelled as it sits in the machine, which is often not how it
prints. For the six axis directions this measures the downward-facing surface (steeper than 45 deg) that is not on
the bed (the slicer would have to support or bridge it) and the surface that is on the bed; lay() turns the part
the best way up and stands it on z = 0. tools/cad/parts.py lays every STL down after exporting it; STEP files stay
as modelled.

    python tools/cad/orient.py            # table of every STL: unsupported cm2 and bed cm2, as it lies

Needs numpy only (binary and ASCII STL are read and binary written here, with a fixed header: same bytes every run).
SPDX-License-Identifier: CERN-OHL-S-2.0
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
FOOT = 4.0                                   # cm2 on the bed that another way up must have (a 20 x 20 mm foot): less tips over
BRIDGE = 30.0                                # mm: a flat ceiling held at both ends prints without supports up to this span
LIP = 1.0                                    # mm: a flat ledge held on one side prints this far out
GAIN = 1.0                                   # cm2: another way up must save at least this much, or the part is left as modelled
WAYS = (("as modelled", (0, 0, 1)), ("turned over", (0, 0, -1)), ("on its +X side", (-1, 0, 0)), ("on its -X side", (1, 0, 0)),
        ("on its +Y side", (0, -1, 0)), ("on its -Y side", (0, 1, 0)))         # name, the model direction that points up when printing
TURN = {(0, 0, 1): np.eye(3), (0, 0, -1): np.diag([1.0, -1.0, -1.0]),         # rotations (determinant +1) taking that direction to +Z
        (1, 0, 0): np.array([[0.0, 0, -1], [0, 1, 0], [1, 0, 0]]), (-1, 0, 0): np.array([[0.0, 0, 1], [0, 1, 0], [-1, 0, 0]]),
        (0, 1, 0): np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]]), (0, -1, 0): np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]])}


def read(path: Path) -> np.ndarray:
    """Triangles of an STL file, shape (n, 3, 3), mm."""
    raw = Path(path).read_bytes()
    n = struct.unpack("<I", raw[80:84])[0] if len(raw) >= 84 else -1
    if len(raw) == 84 + 50 * n:
        rec = np.frombuffer(raw, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), offset=84, count=n)
        return rec["v"].astype(float)
    pts = [line.split()[1:4] for line in raw.decode("ascii", "replace").splitlines() if line.strip().startswith("vertex")]
    return np.array(pts, float).reshape(-1, 3, 3)


def write(path: Path, tri: np.ndarray) -> None:
    normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(tri), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    rec["n"], rec["v"] = normal, tri
    Path(path).write_bytes(b"OpenGonio printed part, as it lies on the bed".ljust(80, b" ") + struct.pack("<I", len(tri)) + rec.tobytes())


def score(tri: np.ndarray, up) -> tuple[float, float, float]:
    """(downward surface not on the bed, surface on the bed, height): cm2, cm2, mm, printing with `up` upward."""
    up = np.asarray(up, float)
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = np.linalg.norm(cross, axis=1) / 2
    facing = (cross @ up) / np.maximum(2 * area, 1e-12)
    h = tri @ up
    down = facing < -0.7072                                                    # steeper than 45 deg from upright
    on_bed = down & (h.max(axis=1) < h.min() + 0.01)
    return float(area[down & ~on_bed].sum() / 100), float(area[on_bed].sum() / 100), float(h.max() - h.min())


def hanging(tri: np.ndarray, cell: float = 0.5) -> dict:
    """Downward surface off the bed, split by whether it prints without supports (cm2), as the part lies.
    bridged: ceiling (flat, or flatter than 45 deg) held at both ends of a span of at most BRIDGE mm along x or y:
             a bridge or an arch, such as the top of a sideways hole; a slicer prints it without supports.
    ledge:   flat ceiling held on one side only, more than LIP mm out; needs supports.
    slope:   underside flatter than 45 deg that is held on one side only; needs supports.
    The part is cut into columns of `cell` mm; a ceiling is held where the column at its end is solid just below it."""
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = np.linalg.norm(cross, axis=1) / 2
    nz = cross[:, 2] / np.maximum(2 * area, 1e-12)
    z0 = tri[:, :, 2].min()
    down = (nz < -0.7072) & (tri[:, :, 2].max(axis=1) > z0 + 0.01)
    out = {"bridged": 0.0, "ledge": 0.0, "slope": 0.0, "needs": 0.0}
    if not down.any():
        return out
    lo = tri[:, :, :2].min(axis=(0, 1)) - cell
    nx, ny = (np.ceil((tri[:, :, :2].max(axis=(0, 1)) + cell - lo) / cell).astype(int) + 1)
    cx, cy = lo[0] + (np.arange(nx) + 0.5) * cell, lo[1] + (np.arange(ny) + 0.5) * cell

    def cover(t):
        """Cells whose centre lies under triangle t (its footprint), as index arrays, with the triangle's z there."""
        (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = t
        det = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
        if abs(det) < 1e-12:
            return None
        i0, i1 = np.searchsorted(cx, min(x1, x2, x3)), np.searchsorted(cx, max(x1, x2, x3))
        j0, j1 = np.searchsorted(cy, min(y1, y2, y3)), np.searchsorted(cy, max(y1, y2, y3))
        if i0 >= i1 or j0 >= j1:
            return None
        X, Y = np.meshgrid(cx[i0:i1], cy[j0:j1], indexing="ij")
        a = ((y2 - y3) * (X - x3) + (x3 - x2) * (Y - y3)) / det
        b = ((y3 - y1) * (X - x3) + (x1 - x3) * (Y - y3)) / det
        inside = (a >= 0) & (b >= 0) & (a + b <= 1)
        ii, jj = np.nonzero(inside)
        return ii + i0, jj + j0, (a * z1 + b * z2 + (1 - a - b) * z3)[inside]

    I, J, Z, S = [], [], [], []                                             # where a vertical line enters (+1) or leaves (-1) the part
    ci, cj, cz, cflat, cpiece = [], [], [], [], []                          # ceiling pieces: column, height, flat?, true area
    for t, facing, is_down in zip(tri, nz, down):
        if abs(facing) < 1e-6:
            continue
        got = cover(t)
        if got is None:
            continue
        n = len(got[0])
        I.append(got[0]); J.append(got[1]); Z.append(got[2]); S.append(np.full(n, 1 if facing < 0 else -1))
        if is_down:
            ci.append(got[0]); cj.append(got[1]); cz.append(got[2])
            cflat.append(np.full(n, facing < -0.999)); cpiece.append(np.full(n, cell * cell / -facing))
    if not ci:
        return out
    I, J, Z, S = (np.concatenate(v) for v in (I, J, Z, S))
    ci, cj, cz, cflat, cpiece = (np.concatenate(v) for v in (ci, cj, cz, cflat, cpiece))

    zmin, span = float(Z.min()) - 1.0, float(Z.max() - Z.min()) + 4.0      # every surface crossing, sorted by column then height
    order = np.argsort((I * ny + J) * span + (Z - zmin), kind="stable")
    keys = ((I * ny + J) * span + (Z - zmin))[order]
    summed = np.concatenate([[0], np.cumsum(S[order])])

    def held(i: np.ndarray, j: np.ndarray, z: np.ndarray) -> np.ndarray:
        """Is column (i, j) inside the part just under height z? (More surfaces entered than left, counted up to a
        level 0.02 to 0.12 mm under z: never z itself, where a ceiling would tie with its own height.)"""
        ok = (i >= 0) & (i < nx) & (j >= 0) & (j < ny)
        col = (np.where(ok, i, 0) * ny + np.where(ok, j, 0)) * span
        level = np.floor((z - 0.02) / 0.1) * 0.1 - zmin
        return ok & (summed[np.searchsorted(keys, col + level)] - summed[np.searchsorted(keys, col)] > 0)

    free = ~held(ci, cj, cz)                                                # a face that lies on material is no ceiling
    ci, cj, cz, cflat, cpiece = (v[free] for v in (ci, cj, cz, cflat, cpiece))
    if not len(ci):
        return out
    col = ci * ny + cj                                                      # the ceilings of each column, side by side
    by_col = np.argsort(col, kind="stable")
    first = np.searchsorted(col[by_col], col[by_col])
    deep = int((np.arange(len(col)) - first).max()) + 1
    sheet = np.full((nx + 2, ny + 2, deep), np.nan)                         # one cell of margin all round
    sheet[ci[by_col] + 1, cj[by_col] + 1, np.arange(len(col)) - first] = cz[by_col]

    lip, most, step = int(round(LIP / cell)), int(round(BRIDGE / cell)), 4 * cell

    def walk(di: int, dj: int) -> tuple[np.ndarray, np.ndarray]:
        """Follow every ceiling piece in one direction at once: (does it end on material?, cells walked)."""
        i, j, z = ci.copy(), cj.copy(), cz.copy()
        ends, steps = np.zeros(len(ci), bool), np.zeros(len(ci), int)
        going = np.arange(len(ci))
        for n in range(most + 1):
            if not len(going):
                break
            ni, nj = i[going] + di, j[going] + dj
            hit = held(ni, nj, z[going])                                    # the ceiling has reached material
            ends[going[hit]], steps[going[hit]] = True, n
            going, ni, nj = going[~hit], ni[~hit], nj[~hit]
            away = np.abs(sheet[np.clip(ni + 1, 0, nx + 1), np.clip(nj + 1, 0, ny + 1)] - z[going][:, None])
            away[np.isnan(away)] = np.inf
            pick = away.argmin(axis=1)
            on = away[np.arange(len(going)), pick] <= step
            steps[going[~on]] = n                                           # it ends in the air
            going, ni, nj, pick = going[on], ni[on], nj[on], pick[on]
            i[going], j[going] = ni, nj
            z[going] = sheet[ni + 1, nj + 1, pick]
        steps[going] = most + 1
        return ends, steps

    bridged = np.zeros(len(ci), bool)
    for di, dj in ((1, 0), (0, 1)):
        (end_a, n_a), (end_b, n_b) = walk(di, dj), walk(-di, -dj)
        bridged |= end_a & end_b & (n_a + n_b + 1 <= most)                  # held at both ends: a bridge or an arch
        bridged |= cflat & ((end_a & (n_a < lip)) | (end_b & (n_b < lip)))  # a short flat lip prints
    out["bridged"] = round(float(cpiece[bridged].sum()) / 100, 2)
    out["ledge"] = round(float(cpiece[~bridged & cflat].sum()) / 100, 2)
    out["slope"] = round(float(cpiece[~bridged & ~cflat].sum()) / 100, 2)
    out["needs"] = round(out["ledge"] + out["slope"], 2)
    return out


def lay(tri: np.ndarray) -> tuple[str, np.ndarray]:
    """(which way it was turned, the triangles lying that way on z = 0). Left as modelled unless another way saves GAIN."""
    scores = []
    for name, up in WAYS:
        over, bed, height = score(tri, up)
        if over >= GAIN:                                                     # worth the closer look: bridges and short lips do not count
            over = hanging(tri @ TURN[tuple(up)].T)["needs"]
        scores.append((name, up, (over, bed, height)))
    name, up, best = scores[0]
    for n, u, s in scores[1:]:
        if s[1] < FOOT:
            continue
        if s[0] < best[0] - GAIN or (name != "as modelled" and abs(s[0] - best[0]) < 1e-6 and s[1] > best[1] + 1e-6):
            name, up, best = n, u, s
    out = tri @ TURN[tuple(up)].T
    out = out - np.array([0.0, 0.0, out[:, :, 2].min()])
    return name, out


def lay_file(path: Path) -> str:
    name, tri = lay(read(path))
    write(path, tri)
    return name


if __name__ == "__main__":
    for f in sorted((ROOT / "phases").glob("*/3d/*.stl")):
        over, bed, height = score(read(f), (0, 0, 1))
        print(f"{f.stem:40s} unsupported {over:6.1f} cm2   on the bed {bed:6.1f} cm2   {height:5.0f} mm tall   {lay(read(f))[0]}")
    sys.exit(0)
