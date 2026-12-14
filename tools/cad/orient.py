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


def lay(tri: np.ndarray) -> tuple[str, np.ndarray]:
    """(which way it was turned, the triangles lying that way on z = 0). Left as modelled unless another way saves GAIN."""
    scores = [(name, up, score(tri, up)) for name, up in WAYS]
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
