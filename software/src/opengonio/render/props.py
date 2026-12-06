"""Models to dress with the gallery materials (AR / VR trainer, lesson 7): a car and a robot character.

Both are original, built here from rounded blocks, spheres and rings: no downloaded or licensed asset. They are
stand-ins for a game asset, not game assets: enough parts to show what a material assignment does (paint, trim,
rims, tyres ...), nothing more. Windows are opaque: the model the machine fits has no transparency.

Millimetres, +z up, +x forward, origin on the ground under the middle of the model.
docs/og/props.js (tools/make_assets.py) carries them to the page; `opengonio xr export` writes each as a .glb
with one material slot per part.
"""
from __future__ import annotations

import base64
import math

import numpy as np

from .mesh import Mesh, merge


def _pw(t: np.ndarray, e: float) -> np.ndarray:
    return np.sign(t) * np.abs(t) ** e


def block(rx: float, ry: float, rz: float, center=(0.0, 0.0, 0.0), e1: float = 1.0, e2: float = 1.0, nu: int = 28, nv: int = 14,
          name: str = "block") -> Mesh:
    """Superellipsoid: e = 1 an ellipsoid, e -> 0 a box with rounded edges (e1 top to bottom, e2 around). Exact normals."""
    v = np.linspace(-math.pi / 2, math.pi / 2, nv + 1)
    u = np.linspace(-math.pi, math.pi, nu + 1)
    V, U = np.meshgrid(v, u, indexing="ij")
    cv, sv, cu, su = np.cos(V), np.sin(V), np.cos(U), np.sin(U)
    pos = np.stack([rx * _pw(cv, e1) * _pw(cu, e2), ry * _pw(cv, e1) * _pw(su, e2), rz * _pw(sv, e1)], -1).reshape(-1, 3)
    nrm = np.stack([_pw(cv, 2 - e1) * _pw(cu, 2 - e2) / rx, _pw(cv, 2 - e1) * _pw(su, 2 - e2) / ry, _pw(sv, 2 - e1) / rz], -1).reshape(-1, 3)
    ln = np.linalg.norm(nrm, axis=1, keepdims=True)
    nrm = np.where(ln > 1e-12, nrm / np.maximum(ln, 1e-12), np.array([0.0, 0.0, 1.0]) * np.sign(pos[:, 2:3] + 1e-12))
    idx = []
    for i in range(nv):
        for j in range(nu):
            a, b = i * (nu + 1) + j, i * (nu + 1) + j + 1
            c, d = a + nu + 1, b + nu + 1
            idx += [[a, b, c], [b, d, c]]
    return Mesh(pos + np.asarray(center, float), nrm, np.array(idx, dtype=np.int64), name=name)


def ring(major: float, minor: float, center=(0.0, 0.0, 0.0), nu: int = 24, nv: int = 8, name: str = "ring") -> Mesh:
    """Torus around the y axis (a tyre): `major` to the middle of the tube, `minor` the tube's radius."""
    u = np.linspace(0, 2 * math.pi, nu + 1)
    v = np.linspace(0, 2 * math.pi, nv + 1)
    U, V = np.meshgrid(u, v, indexing="ij")
    r = major + minor * np.cos(V)
    pos = np.stack([r * np.cos(U), minor * np.sin(V), r * np.sin(U)], -1).reshape(-1, 3)
    nrm = np.stack([np.cos(V) * np.cos(U), np.sin(V), np.cos(V) * np.sin(U)], -1).reshape(-1, 3)
    idx = []
    for i in range(nu):
        for j in range(nv):
            a, b = i * (nv + 1) + j, i * (nv + 1) + j + 1
            c, d = a + nv + 1, b + nv + 1
            idx += [[a, b, c], [b, d, c]]
    return Mesh(pos + np.asarray(center, float), nrm, np.array(idx, dtype=np.int64), name=name)


def hub(radius: float, half_width: float, center=(0.0, 0.0, 0.0), name: str = "hub") -> Mesh:
    """A flat disc around the y axis with rounded rims (a wheel rim): a block lying on its side."""
    m = block(radius, radius, half_width, e1=0.25, e2=1.0, nu=20, nv=6)
    swap = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], -1)                # noqa: E731  z -> -y, y -> z (a rotation)
    return Mesh(swap(m.positions) + np.asarray(center, float), swap(m.normals), m.indices, name=name)


WHEELS = [(130.0, 88.0, 46.0), (130.0, -88.0, 46.0), (-130.0, 88.0, 46.0), (-130.0, -88.0, 46.0)]

PROPS: list[dict] = [
    {"id": "car", "name": "Car", "about": "A toy-size car, 420 mm long. Paint, windows, trim, rims, tyres and lights take a material each.",
     "parts": [
         {"id": "paint", "name": "Body paint", "default": "plastic",
          "shapes": [("block", (210, 85, 42), (0, 0, 66), 0.35, 0.5), ("block", (95, 66, 9), (-15, 0, 150), 0.5, 0.5)]},
         {"id": "windows", "name": "Windows (opaque)", "default": "chromium", "shapes": [("block", (115, 72, 40), (-15, 0, 114), 0.6, 0.6)]},
         {"id": "trim", "name": "Bumpers", "default": "iron",
          "shapes": [("block", (14, 80, 14), (206, 0, 44), 0.3, 0.3), ("block", (14, 80, 14), (-206, 0, 44), 0.3, 0.3)]},
         {"id": "rims", "name": "Wheel rims", "default": "aluminium", "shapes": [("hub", (28, 15), w) for w in WHEELS]},
         {"id": "tyres", "name": "Tyres", "default": "charcoal", "shapes": [("ring", (33, 13), w) for w in WHEELS]},
         {"id": "lights", "name": "Headlights", "default": "paper",
          "shapes": [("block", (8, 15, 11), (204, 52, 74), 1.0, 1.0), ("block", (8, 15, 11), (204, -52, 74), 1.0, 1.0)]},
     ]},
    {"id": "robot", "name": "Robot character", "about": "A 310 mm robot figure. Shell, limbs, joints, visor and feet take a material each.",
     "parts": [
         {"id": "shell", "name": "Body shell", "default": "plastic",
          "shapes": [("block", (45, 60, 65), (0, 0, 168), 0.5, 0.5), ("block", (42, 48, 38), (0, 0, 272), 0.6, 0.6)]},
         {"id": "limbs", "name": "Arms and legs", "default": "aluminium",
          "shapes": [("block", (14, 14, 55), (0, 80, 160), 0.7, 1.0), ("block", (14, 14, 55), (0, -80, 160), 0.7, 1.0),
                     ("block", (18, 18, 48), (0, 28, 62), 0.7, 1.0), ("block", (18, 18, 48), (0, -28, 62), 0.7, 1.0)]},
         {"id": "joints", "name": "Joints and hands", "default": "iron",
          "shapes": [("block", (20, 20, 20), (0, 72, 218), 1.0, 1.0), ("block", (20, 20, 20), (0, -72, 218), 1.0, 1.0),
                     ("block", (16, 16, 16), (0, 0, 232), 1.0, 1.0), ("block", (16, 16, 16), (0, 80, 98), 1.0, 1.0), ("block", (16, 16, 16), (0, -80, 98), 1.0, 1.0)]},
         {"id": "visor", "name": "Visor", "default": "gold", "shapes": [("block", (12, 36, 14), (36, 0, 276), 0.6, 0.6)]},
         {"id": "feet", "name": "Feet", "default": "charcoal",
          "shapes": [("block", (38, 22, 10), (12, 28, 10), 0.4, 0.4), ("block", (38, 22, 10), (12, -28, 10), 0.4, 0.4)]},
     ]},
]


def _shape(s) -> Mesh:
    kind = s[0]
    if kind == "block":
        big = max(s[1]) > 60                                    # small shapes need fewer triangles
        return block(*s[1], center=s[2], e1=s[3], e2=s[4], nu=28 if big else 16, nv=14 if big else 8)
    if kind == "ring":
        return ring(*s[1], center=s[2])
    return hub(*s[1], center=s[2])


def build(prop_id: str) -> list[dict]:
    """[{id, mesh, centres}] for one prop: one merged mesh per part; `centres` are the middles of its shapes."""
    p = next(q for q in PROPS if q["id"] == prop_id)
    return [{"id": q["id"], "mesh": merge(*[_shape(s) for s in q["shapes"]], name=q["id"]), "centres": [list(map(float, s[2])) for s in q["shapes"]]}
            for q in p["parts"]]


def page_data() -> list[dict]:
    """docs/og/props.js: positions as 16-bit integers in 0.1 mm, normals as signed bytes, indices 16-bit, base64."""
    out = []
    for p in PROPS:
        parts, pos, nrm, idx, meta, first = build(p["id"]), [], [], [], [], 0
        base = 0
        for q, spec in zip(parts, p["parts"]):
            m = q["mesh"]
            pos.append(m.positions)
            nrm.append(m.normals)
            idx.append(m.indices.ravel() + base)
            meta.append({"id": q["id"], "name": spec["name"], "default": spec["default"], "centres": q["centres"], "first": first, "count": int(m.indices.size)})
            base += len(m.positions)
            first += int(m.indices.size)
        P = np.concatenate(pos)
        out.append({"id": p["id"], "name": p["name"], "about": p["about"], "parts": meta, "vertices": int(len(P)),
                    "half": [round(float(v), 1) for v in np.abs(P[:, :2]).max(0)], "height": round(float(P[:, 2].max()), 1),
                    "pos": base64.b64encode(np.round(P * 10).astype("<i2").tobytes()).decode("ascii"),
                    "nrm": base64.b64encode(np.round(np.concatenate(nrm) * 127).astype("i1").tobytes()).decode("ascii"),
                    "idx": base64.b64encode(np.concatenate(idx).astype("<u2").tobytes()).decode("ascii")})
    return out
