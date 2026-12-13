"""Sight lines for scan poses, from the machine's CAD model.

A highlight is measured only where the scan camera and the lamp both have a free line to the surface. This module
loads the model the control app shows (app/static/og/model/rig.js, written by tools/cad), puts its moving groups in a
pose and casts straight lines from camera and lamp to points on a sphere the size of the largest object.

It answers "is a printed or bought part in the way?". It does not know cables, the object's own shape or anything
missing from the model, so the first photos of a new ring are still the final check.
"""
from __future__ import annotations

import base64
import json
import zlib
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources

import numpy as np

from ..gantry.config import Machine
from .geometry import world_to_camera
from .plan import PlanError, ScanPose

MIN_CLEAR = 0.9                 # share of sample points that must be reachable, per ring: camera view and highlight patch
CONE_DEG = (10.0, 20.0)         # the highlight patch: surface directions this far around the half-way direction
SPINS = 4                       # spin angles checked per ring (the platter and what it carries are nearly round)
FACING = 0.2                    # a point counts when its surface faces the camera / lamp by more than this cosine
CAMERA_PARTS = ("SCN-03d_scan_camera_plate", "CAM-04_camera_scan", "CAM-05_lens_scan")      # a ray starts inside these
LAMP_PARTS = ("LSR-01_cob", "LSR-02_led_driver", "LSR-03_heatsink", "LSR-05a_lamp", "LSR-05b_lamp_cap", "LSR-06_holder",
              "LAR-08e_cross_clamp", "LAR-08g_arm_bar")
MODEL = "app/static/og/model/rig.js"


@dataclass(frozen=True)
class Rig:
    meta: dict
    pos: np.ndarray             # (V, 3) mm, rig frame, as drawn (meta["shown"])
    group: np.ndarray           # (V,) index into meta["groups"]
    tri: np.ndarray             # (T, 3) vertex indices
    tri_part: np.ndarray        # (T,) index into names
    names: tuple[str, ...]

    @property
    def zero(self) -> np.ndarray:
        """The software's origin (where the axes cross) in the rig frame."""
        return np.array([0.0, 0.0, float(self.meta["zero_z"])])

    def part_centre(self, name: str) -> np.ndarray:
        k = self.names.index(name)
        return self.pos[np.unique(self.tri[self.tri_part == k])].mean(0)

    def matrices(self, pose: dict[str, float]) -> list[np.ndarray]:
        """One 4x4 per group: the same rule the app's 3D view uses (xr.js groupMatrices)."""
        sh = self.meta["shown"]
        ang = {"M1": pose["M1"] - sh["M1"], "M2": sh["M2"] - pose["M2"], "M3": pose["M3"] - sh["M3"], "M4": pose["M4"] - sh["M4"]}
        out = []
        for g in self.meta["groups"]:
            m = np.eye(4)
            for k in self.meta["order"]:
                ax = self.meta["axes"][k]
                if g in ax["moves"] and abs(ang[k]) > 1e-9:
                    m = _about(ax["point"], ax["dir"], ang[k]) @ m
            out.append(m)
        return out

    def posed(self, pose: dict[str, float]) -> tuple[np.ndarray, list[np.ndarray]]:
        ms = self.matrices(pose)
        p = np.empty_like(self.pos)
        for gi, m in enumerate(ms):
            sel = self.group == gi
            p[sel] = self.pos[sel] @ m[:3, :3].T + m[:3, 3]
        return p, ms

    def lamp(self, pose: dict[str, float]) -> np.ndarray:
        m = self.matrices(pose)[self.meta["groups"].index("arm")]
        return m[:3, :3] @ np.asarray(self.meta["lamp"], float) + m[:3, 3]


def _about(point, direction, deg: float) -> np.ndarray:
    a, d = np.radians(deg), np.asarray(direction, float)
    d = d / np.linalg.norm(d)
    k = np.array([[0, -d[2], d[1]], [d[2], 0, -d[0]], [-d[1], d[0], 0]])
    r = np.eye(3) * np.cos(a) + np.sin(a) * k + (1 - np.cos(a)) * np.outer(d, d)
    m = np.eye(4)
    m[:3, :3] = r
    m[:3, 3] = np.asarray(point, float) - r @ np.asarray(point, float)
    return m


@lru_cache(maxsize=1)
def load_rig() -> Rig:
    text = resources.files("opengonio").joinpath(MODEL).read_text(encoding="utf-8")
    meta = json.loads(text[text.index("window.RIG = ") + 13: text.index("window.RIG.data")].rstrip().rstrip(";"))
    raw = zlib.decompress(base64.b64decode(text[text.index("window.RIG.data"):].split('"')[1]))
    nv, nt = int(meta["vertices"]), int(meta["triangles"])
    v = np.frombuffer(raw, np.uint8, nv * 16).reshape(nv, 16)
    pos = v[:, :6].copy().view("<i2").reshape(nv, 3) * float(meta["scale"])
    tri = np.frombuffer(raw, "<u4", nt * 3, nv * 16).reshape(nt, 3).astype(np.int64)
    part = np.zeros(nv, np.int64)
    for k, (v0, n, _i0, _ni) in enumerate(meta["spans"]):
        part[v0:v0 + n] = k
    return Rig(meta, pos.astype(float), v[:, 9].view(np.int8).astype(np.int64), tri, part[tri[:, 0]], tuple(meta["names"]))


def _directions(rings: int = 6) -> np.ndarray:
    """Unit vectors over the upper half of a sphere (the platter hides the lower half)."""
    out = [[0.0, 0.0, 1.0]]
    for i in range(1, rings + 1):
        polar = np.radians(90.0 * i / rings)
        n = max(6, int(round(2 * np.pi * np.sin(polar) * rings / (np.pi / 2) / 2)))
        for j in range(n):
            az = 2 * np.pi * (j + 0.5 * (i % 2)) / n
            out.append([np.sin(polar) * np.cos(az), np.sin(polar) * np.sin(az), np.cos(polar)])
    return np.asarray(out)


def _cone(axis: np.ndarray) -> np.ndarray:
    """Unit vectors on and around an axis (the highlight patch)."""
    axis = axis / np.linalg.norm(axis)
    side = np.cross(axis, [0.0, 0.0, 1.0] if abs(axis[2]) < 0.9 else [1.0, 0.0, 0.0])
    side /= np.linalg.norm(side)
    up = np.cross(axis, side)
    out = [axis]
    for i, deg in enumerate(CONE_DEG, 1):
        a = np.radians(deg)
        for j in range(6 * i):
            az = 2 * np.pi * j / (6 * i)
            out.append(np.cos(a) * axis + np.sin(a) * (np.cos(az) * side + np.sin(az) * up))
    return np.asarray(out)


def _cast(p: np.ndarray, rig: Rig, origin: np.ndarray, targets: np.ndarray, own: tuple[str, ...]) -> tuple[np.ndarray, dict[str, int]]:
    """Which segments origin -> target are cut by a triangle, and by which parts (Moeller-Trumbore)."""
    if not len(targets):
        return np.zeros(0, bool), {}
    lo = np.minimum(origin, targets.min(0)) - 1.0
    hi = np.maximum(origin, targets.max(0)) + 1.0
    a, b, c = p[rig.tri[:, 0]], p[rig.tri[:, 1]], p[rig.tri[:, 2]]
    near = np.all(np.maximum(np.maximum(a, b), c) >= lo, axis=1) & np.all(np.minimum(np.minimum(a, b), c) <= hi, axis=1)
    near &= ~np.isin(rig.tri_part, [rig.names.index(n) for n in own])
    a, e1, e2, part = a[near], (b - a)[near], (c - a)[near], rig.tri_part[near]
    cut, who = np.zeros(len(targets), bool), {}
    for i, t in enumerate(targets):
        d = t - origin
        length = float(np.linalg.norm(d))
        d = d / length
        h = np.cross(d, e2)
        det = (e1 * h).sum(1)
        ok = np.abs(det) > 1e-9
        f = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        s = origin - a
        u = f * (s * h).sum(1)
        q = np.cross(s, e1)
        w = f * (q @ d)
        along = f * (e2 * q).sum(1)
        hit = ok & (u >= 0) & (w >= 0) & (u + w <= 1) & (along > 1e-6) & (along < length - 1.0)
        if hit.any():
            cut[i] = True
            for k in set(part[hit].tolist()):
                who[rig.names[k]] = who.get(rig.names[k], 0) + 1
    return cut, who


def ring_sight(cfg: Machine, pose: dict[str, float], radius_mm: float | None = None, spins: int = SPINS) -> dict:
    """What camera and lamp can reach on a sphere the size of the largest object, in this ring (worst spin angle).

    camera_clear, lamp_clear: share of the upper half (above the platter) that faces the camera / the lamp and is
    reachable. highlight_clear: on a ball of half that size resting on the platter, the share of the patch around the
    half-way direction that both reach; that patch is where this ring's highlight sits."""
    rig = load_rig()
    r = float(radius_mm if radius_mm is not None else cfg.scan["object_max_radius_mm"])
    _, centre = world_to_camera(cfg.for_scan())
    cam, zero, dirs = centre + rig.zero, rig.zero, _directions()
    a1 = cfg.axes["M1"]
    worst = {"camera": 1.0, "lamp": 1.0, "highlight": 1.0}
    who: dict[str, dict[str, int]] = {"camera": {}, "lamp": {}, "highlight": {}}

    def note(what, share, by):
        worst[what] = min(worst[what], share)
        for name, n in by.items():
            who[what][name] = who[what].get(name, 0) + n

    for k in range(spins):
        at = {**pose, "M1": a1.min_deg + k * 360.0 / spins}
        p, ms = rig.posed(at)
        m = ms[rig.meta["groups"].index("spin")]
        normals = dirs @ m[:3, :3].T
        points = zero + r * normals
        lamp = rig.lamp(at)
        for what, origin, own in (("camera", cam, CAMERA_PARTS), ("lamp", lamp, LAMP_PARTS)):
            away = origin - zero
            faces = points[normals @ away > FACING * np.linalg.norm(away)]
            cut, by = _cast(p, rig, origin, faces, own)
            note(what, 1.0 - float(cut.mean()) if len(faces) else 0.0, by)
        top = m[:3, 2]
        ball = zero + 0.5 * r * top                          # a ball of half the largest size, resting on the platter
        v, l = (cam - ball) / np.linalg.norm(cam - ball), (lamp - ball) / np.linalg.norm(lamp - ball)
        patch = ball + 0.5 * r * _cone(v + l)
        c1, by1 = _cast(p, rig, cam, patch, CAMERA_PARTS)
        c2, by2 = _cast(p, rig, lamp, patch, LAMP_PARTS)
        note("highlight", 1.0 - float((c1 | c2).mean()), {n: by1.get(n, 0) + by2.get(n, 0) for n in {*by1, *by2}})
    h = (v + l) / np.linalg.norm(v + l)
    return {"M4": pose["M4"], "M3": pose["M3"], "M2": pose["M2"],
            "highlight_from_top_deg": round(float(np.degrees(np.arccos(np.clip(h @ top, -1, 1)))), 1),
            **{f"{w}_clear": round(worst[w], 2) for w in worst},
            **{f"{w}_blocked_by": sorted(who[w], key=lambda n: -who[w][n]) for w in who}}


def plan_sight(cfg: Machine, plan: list[ScanPose]) -> list[dict]:
    """One row per ring of a scan plan."""
    first: dict[int, dict[str, float]] = {}
    for sp in plan:
        first.setdefault(sp.ring, sp.pose)
    return [{"ring": ring, **ring_sight(cfg, pose)} for ring, pose in sorted(first.items())]


def check_plan(cfg: Machine, plan: list[ScanPose]) -> list[dict]:
    rows = plan_sight(cfg, plan)
    for row in rows:
        for what, where in (("camera", "of the object's near side"), ("highlight", "of the patch that carries the highlight")):
            if row[f"{what}_clear"] < MIN_CLEAR:
                raise PlanError(f"ring {row['ring']} (M3 {row['M3']}, M2 {row['M2']}): only {row[f'{what}_clear']:.0%} {where} "
                                f"is reachable; in the way: {', '.join(row[f'{what}_blocked_by'][:3])}")
    return rows
