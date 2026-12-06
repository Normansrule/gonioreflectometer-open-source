"""Texture from the scan photos (stage 13, M36): one colour per texel of the scanned mesh.

    opengonio scan texture --out scan_car                  -> albedo.png, textured.obj + .mtl, textured.glb, texture.json
    opengonio scan texture --out scan_car --mesh my.obj    (a mesh with its own UVs, in the scan's frame)

For every texel: its point and normal on the mesh; every photo in which that point faces the camera, lies inside the
picture and is not hidden behind another part of the mesh; the photo's linear value there, weighted by how squarely
the camera sees it. The texel is the weighted mean.

What it is and is not:
- Values are the camera's linear signal (0 to 1), lighting included: the object as photographed, not absolute
  reflectance. `--unshade` divides the white lamp's Lambert term out (matte surfaces only; highlights stay in).
  A material fit is `opengonio fit`, on a flat sample.
- A mesh without UVs (hull_mesh.ply) is unwrapped here: one right-angled patch per triangle, two to a square cell.
  Wasteful of texture area, but needs no other program and cannot be exported in the wrong frame.
- Hidden surfaces: a depth picture per view from points on the triangles, at most about 2 camera pixels apart, spread
  to close the gaps. A strip a few pixels wide beside an occluding edge is left unpainted rather than painted wrongly.
- Parts no photo shows (the underside on the riser, deep hollows) get the average colour; `coverage` says how much.
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..gantry.config import Machine
from .geometry import Intrinsics, light_in_object, object_to_camera, project

__all__ = ["UVMesh", "Baked", "load_obj", "read_mesh", "atlas", "auto_size", "texel_points", "bake", "predict_error", "fill",
           "frame_check", "bake_scan", "project"]

MIN_CELL = 8             # px: smallest atlas cell that still leaves a triangle a 4 px leg
PAD_PX = 1.5             # texels this close to a patch are painted with the patch's nearest point (a renderer blends 2 x 2 texels)
MAX_DEPTH_SAMPLES = 2_000_000
MAX_AUTO_SIZE = 4096     # px: the bake keeps about 90 bytes per texel (1.5 GB at 4096, 6 GB at 8192)


@dataclass
class UVMesh:
    pos: np.ndarray        # (N, 3) mm
    uv: np.ndarray         # (M, 2), origin bottom-left as in OBJ
    tri: np.ndarray        # (T, 3) indices into pos
    tri_uv: np.ndarray     # (T, 3) indices into uv
    nrm: np.ndarray        # (K, 3) shading normals: the file's `vn`, else smooth normals worked out from the faces
    tri_n: np.ndarray      # (T, 3) indices into nrm
    cell_px: int | None = None      # set by atlas(): the cell each pair of triangles got


@dataclass
class Baked:
    value: np.ndarray      # (S, S) or (S, S, 3) linear; 0 where no view saw the texel
    weight: np.ndarray     # (S, S) sum of weights; 0 = not seen
    views: np.ndarray      # (S, S) how many views contributed
    owner: np.ndarray      # (S, S) triangle behind each texel, -1 outside every patch (and its painted ring)


def _smooth_normals(P: np.ndarray, T: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Area-weighted mean of the faces around each point; points at the same place share one (no seam shows)."""
    _, same = np.unique(np.round(P, 6), axis=0, return_inverse=True)
    same = same.reshape(-1)
    face = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])              # length = twice the area
    N = np.zeros((same.max() + 1, 3))
    for k in range(3):
        np.add.at(N, same[T[:, k]], face)
    return N / np.clip(np.linalg.norm(N, axis=1, keepdims=True), 1e-12, None), same[T]


def _parse_obj(path: str | Path):
    """v / vt / vn and faces as triangle fans. A corner without vt or vn gets index -1."""
    pos, uv, vn, tri, tri_uv, tri_n = [], [], [], [], [], []
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "v":
            pos.append([float(x) for x in parts[1:4]])
        elif parts[0] == "vt":
            uv.append([float(x) for x in parts[1:3]])
        elif parts[0] == "vn":
            vn.append([float(x) for x in parts[1:4]])
        elif parts[0] == "f":
            corners = []
            for c in parts[1:]:
                f = c.split("/")
                idx = [int(x) if x else 0 for x in f] + [0, 0]
                at = lambda i, n: i - 1 if i > 0 else n + i if i < 0 else -1                     # noqa: E731
                corners.append((at(idx[0], len(pos)), at(idx[1], len(uv)), at(idx[2], len(vn))))
            for k in range(1, len(corners) - 1):
                a, b, c = corners[0], corners[k], corners[k + 1]
                tri.append([a[0], b[0], c[0]])
                tri_uv.append([a[1], b[1], c[1]])
                tri_n.append([a[2], b[2], c[2]])
    if not tri:
        raise ValueError(f"{path}: no faces")
    return (np.array(pos, float), np.array(uv, float).reshape(-1, 2), np.array(vn, float).reshape(-1, 3),
            np.array(tri, int), np.array(tri_uv, int), np.array(tri_n, int))


def load_obj(path: str | Path) -> UVMesh:
    """Positions, UVs, normals and faces of a Wavefront OBJ. Polygons become triangle fans. Every face needs UVs.
    Without `vn` lines the shading normals are smooth normals worked out from the faces."""
    P, UV, VN, T, TUV, TN = _parse_obj(path)
    if (TUV < 0).any():
        raise ValueError(f"{path}: a face has no UV coordinates. Leave --mesh out to have the scan's hull unwrapped here, "
                         "or unwrap in Blender (UV → Smart UV Project) and export OBJ with UVs")
    if len(VN) and (TN >= 0).all():
        N = VN / np.clip(np.linalg.norm(VN, axis=1, keepdims=True), 1e-12, None)
    else:
        N, TN = _smooth_normals(P, T)
    return UVMesh(P, UV, T, TUV, N, TN)


def atlas(pos, tri, size: int) -> UVMesh:
    """UVs for a mesh that has none: every triangle gets its own right-angled patch, two to a square cell, the longest
    edge on the diagonal. Patches keep 2 px apart, so the painted ring of one never reaches the next."""
    P, T = np.asarray(pos, float), np.asarray(tri, int)
    n = len(T)
    cols = max(math.ceil(math.sqrt(math.ceil(n / 2))), 1)
    cell = size // cols
    if cell < MIN_CELL:
        need = 1 << math.ceil(math.log2(cols * MIN_CELL))
        raise ValueError(f"{n} triangles do not fit a {size} px texture (cells of {cell} px): use --size {need} or more, "
                         "or a coarser mesh (`opengonio scan hull --voxel` larger)")
    e = P[T]
    opp = np.stack([np.linalg.norm(e[:, 1] - e[:, 2], axis=1), np.linalg.norm(e[:, 2] - e[:, 0], axis=1),
                    np.linalg.norm(e[:, 0] - e[:, 1], axis=1)], 1)
    first = opp.argmax(1)                                               # the corner facing the longest edge: the right angle
    T = np.take_along_axis(T, (first[:, None] + np.arange(3)) % 3, 1)
    i = np.arange(n)
    origin = np.stack([(i // 2) % cols, (i // 2) // cols], 1) * cell    # px, x right, y up from the bottom
    lower = np.array([[1, 1], [cell - 3, 1], [1, cell - 3]], float)
    upper = np.array([[cell - 1, cell - 1], [3, cell - 1], [cell - 1, 3]], float)
    px = origin[:, None, :] + np.where((i % 2 == 0)[:, None, None], lower, upper)
    N, TN = _smooth_normals(P, T)
    return UVMesh(P, (px / size).reshape(-1, 2), T, np.arange(3 * n).reshape(n, 3), N, TN, cell)


def auto_size(triangles: int) -> int:
    """Texture size for an automatic unwrap: the smallest power of two that gives every pair of triangles a 10 px cell."""
    cols = max(math.ceil(math.sqrt(math.ceil(triangles / 2))), 1)
    size = max(1 << math.ceil(math.log2(cols * 10)), 256)
    if size <= MAX_AUTO_SIZE or cols * MIN_CELL <= MAX_AUTO_SIZE:
        return min(size, MAX_AUTO_SIZE)
    raise ValueError(f"{triangles} triangles need a texture larger than {MAX_AUTO_SIZE} px, and several GB of memory to bake. "
                     "Reduce the mesh first (Blender: Decimate modifier; for a hull: `opengonio scan hull --voxel` larger), "
                     "or force it with --size 8192")


def read_mesh(path: str | Path, size: int | None = None) -> tuple[UVMesh, int, bool]:
    """A mesh file -> (mesh with UVs, texture size, unwrapped here?). OBJ with UVs is used as it is (size 1024 unless
    given); PLY, or OBJ without UVs, is unwrapped with atlas(), at auto_size() unless a size is given."""
    path = Path(path)
    if path.suffix.lower() == ".ply":
        from ..render.mesh import read_ply_mesh
        m = read_ply_mesh(path)
        P, T = m.positions, m.indices
    else:
        P, UV, VN, T, TUV, TN = _parse_obj(path)
        if (TUV >= 0).all():
            return load_obj(path), size or 1024, False
    size = size or auto_size(len(T))
    return atlas(P, T, size), size, True


def _raster(mesh: UVMesh, size: int, pad: float = PAD_PX):
    """Per texel: point on the mesh, face normal, shading normal, the triangle that owns it (-1: none), and whether
    its centre is inside that triangle. Texels up to `pad` px outside a patch take the patch's nearest point."""
    pts, nrm, shd = np.zeros((size, size, 3)), np.zeros((size, size, 3)), np.zeros((size, size, 3))
    owner = np.full((size, size), -1, int)
    best = np.full((size, size), np.inf)                                 # px outside the owning triangle (0 = inside)
    grow = int(math.ceil(pad))
    for k, (tv, tu, tn) in enumerate(zip(mesh.tri, mesh.tri_uv, mesh.tri_n)):
        p, uv = mesh.pos[tv], mesh.uv[tu]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        ln = np.linalg.norm(n)
        q = np.stack([uv[:, 0] * size, (1 - uv[:, 1]) * size], 1)       # px: x right, y down, texel centres at +0.5
        den = (q[1, 1] - q[2, 1]) * (q[0, 0] - q[2, 0]) + (q[2, 0] - q[1, 0]) * (q[0, 1] - q[2, 1])
        if ln < 1e-12 or abs(den) < 1e-9:
            continue                                                     # a triangle without area in space or in the UVs
        c0, c1 = max(int(np.floor(q[:, 0].min())) - grow, 0), min(int(np.ceil(q[:, 0].max())) + grow, size)
        r0, r1 = max(int(np.floor(q[:, 1].min())) - grow, 0), min(int(np.ceil(q[:, 1].max())) + grow, size)
        if c1 <= c0 or r1 <= r0:
            continue
        rr, cc = np.mgrid[r0:r1, c0:c1]
        x, y = cc + 0.5, rr + 0.5
        w0 = ((q[1, 1] - q[2, 1]) * (x - q[2, 0]) + (q[2, 0] - q[1, 0]) * (y - q[2, 1])) / den
        w1 = ((q[2, 1] - q[0, 1]) * (x - q[2, 0]) + (q[0, 0] - q[2, 0]) * (y - q[2, 1])) / den
        w = np.stack([w0, w1, 1 - w0 - w1], -1)
        edge = np.array([np.linalg.norm(q[1] - q[2]), np.linalg.norm(q[2] - q[0]), np.linalg.norm(q[0] - q[1])])
        out = np.clip(-(w * (abs(den) / np.clip(edge, 1e-12, None))).min(-1), 0, None)     # px outside the nearest edge
        take = (out <= pad) & (out < best[rr, cc] - 1e-9)
        if not take.any():
            continue
        r, c = rr[take], cc[take]
        wc = np.clip(w[take], 0, None)
        wc /= wc.sum(1, keepdims=True)                                   # outside the triangle: its nearest point
        pts[r, c] = wc @ p
        nrm[r, c] = n / ln
        s = wc @ mesh.nrm[tn]
        shd[r, c] = s / np.clip(np.linalg.norm(s, axis=1, keepdims=True), 1e-12, None)
        owner[r, c], best[r, c] = k, out[take]
    return pts, nrm, shd, owner, best <= 1e-7


def texel_points(mesh: UVMesh, size: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For a size x size texture: the mesh point (mm) and face normal behind each texel, and which texel centres lie
    inside a triangle. Row 0 is the top of the picture (v = 1)."""
    pts, nrm, _, _, inside = _raster(mesh, size)
    return pts, nrm, inside


def _depth_samples(mesh: UVMesh, spacing: float) -> tuple[np.ndarray, float]:
    """Points on every triangle, neighbours at most `spacing` mm apart (wider if that would be too many)."""
    p = mesh.pos[mesh.tri]
    longest = np.max([np.linalg.norm(p[:, a] - p[:, b], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], axis=0)
    while True:
        n = np.clip(np.ceil(longest / spacing).astype(int), 1, None)
        if ((n + 1) * (n + 2) // 2).sum() <= MAX_DEPTH_SAMPLES:
            break
        spacing *= 1.3
    out = []
    for m in np.unique(n):
        i, j = np.meshgrid(np.arange(m + 1), np.arange(m + 1), indexing="ij")
        keep = i + j <= m
        a, b = i[keep] / m, j[keep] / m
        out.append(np.einsum("gk,tkd->tgd", np.stack([1 - a - b, a, b], 1), p[n == m]).reshape(-1, 3))
    return np.vstack(out), spacing


def _nearest_depth(uv: np.ndarray, z: np.ndarray, h: int, w: int, spread: int) -> np.ndarray:
    """Depth of the nearest surface sample per pixel, spread over (2 spread + 1)^2 pixels to close the gaps between samples."""
    zbuf = np.full((h, w), np.inf)
    ok = np.isfinite(uv).all(1) & (z > 0)
    px, py = np.round(uv[ok, 0]).astype(int), np.round(uv[ok, 1]).astype(int)
    ins = (px >= 0) & (px < w) & (py >= 0) & (py < h)
    np.minimum.at(zbuf, (py[ins], px[ins]), z[ok][ins])
    for axis, n in ((0, h), (1, w)):                                     # a square minimum = one pass along each axis
        src, out = zbuf, zbuf.copy()
        for d in range(1, spread + 1):
            a, b = [slice(None)] * 2, [slice(None)] * 2
            a[axis], b[axis] = slice(d, n), slice(0, n - d)
            np.minimum(out[tuple(a)], src[tuple(b)], out=out[tuple(a)])
            np.minimum(out[tuple(b)], src[tuple(a)], out=out[tuple(b)])
        zbuf = out
    return zbuf


def _sample(img: np.ndarray, uv: np.ndarray) -> np.ndarray:
    """Bilinear sample of img (H, W, C) at pixel coordinates uv (N, 2), all inside the picture."""
    h, w = img.shape[:2]
    x0 = np.clip(np.floor(uv[:, 0]).astype(int), 0, w - 2)
    y0 = np.clip(np.floor(uv[:, 1]).astype(int), 0, h - 2)
    fx, fy = (uv[:, 0] - x0)[:, None], (uv[:, 1] - y0)[:, None]
    return (img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx) * (1 - fy) + (img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx) * fy


def _prepare(mesh: UVMesh, size: int, views, K: np.ndarray) -> dict:
    """What does not change from view to view: the texels' points, and the depth samples."""
    pts, nrm, shd, owner, inside = _raster(mesh, size)
    nearest = min(max(float((mesh.pos @ R[2] + t[2]).min()), 1e-6) for R, t in views)   # mm, the mesh's nearest point to any camera
    samples, spacing = _depth_samples(mesh, 2.0 * nearest / K[0, 0])                    # 2 px there, less everywhere else
    return {"pts": pts, "nrm": nrm, "shd": shd, "owner": owner, "inside": inside, "samples": samples, "spacing": spacing,
            "span": float(np.linalg.norm(mesh.pos.max(0) - mesh.pos.min(0)))}


def bake(mesh: UVMesh, views, images, K: np.ndarray, size: int = 1024, lights=None, min_cos: float = 0.2,
         min_shade: float = 0.2, dist=None, prep: dict | None = None, gloss=None, lamps=None) -> Baked:
    """views: (R, t) object-to-camera per image; images: linear arrays (H, W) or (H, W, 3), or functions that return
    one (so that only one photo is in memory at a time); lights: per view, the unit direction to the lamp in the object
    frame, to divide the Lambert term out (None: keep the lighting). gloss: a scan.gloss.Accum over the painted texels,
    fed with every photo's signal and the lamp direction in `lamps` (per view), for a roughness per texel."""
    prep = prep or _prepare(mesh, size, views, K)
    paint = prep["owner"] >= 0
    P, N, S = prep["pts"][paint], prep["nrm"][paint], prep["shd"][paint]            # N: the face (what is visible); S: for shading
    acc, wsum, count = None, np.zeros(len(P)), np.zeros(len(P), int)
    for i, ((R, t), img) in enumerate(zip(views, images)):
        img = np.asarray(img() if callable(img) else img)
        img = img[..., None] if img.ndim == 2 else img
        if acc is None:
            acc = np.zeros((len(P), img.shape[2]))
        h, w = img.shape[:2]
        V = -R.T @ t - P
        V /= np.linalg.norm(V, axis=1, keepdims=True)
        cosv = (N * V).sum(1)
        uv, z = project(P, K, R, t, dist)
        fin = np.isfinite(uv).all(1)
        ok = fin & (cosv > min_cos)
        ok[fin] &= (uv[fin, 0] >= 0) & (uv[fin, 0] <= w - 1) & (uv[fin, 1] >= 0) & (uv[fin, 1] <= h - 1)
        if not ok.any():
            continue
        suv, sz = project(prep["samples"], K, R, t, dist)
        front = sz[np.isfinite(sz) & (sz > 0)]
        foot = (float(front.min()) if len(front) else 1.0) / K[0, 0]                    # mm per pixel at the nearest sample
        # a covered pixel is within 0.58 x the sample spacing (centre of a grid triangle) + 0.71 px (rounding) of a sample
        spread = int(np.clip(math.ceil(0.58 * prep["spacing"] / foot + 0.71), 1, 8))
        near = _nearest_depth(suv, sz, h, w, spread)
        slope = np.sqrt(np.clip(1 - cosv ** 2, 0, 1)) / np.clip(cosv, min_cos, 1)
        tol = 0.005 * prep["span"] + (spread + 1) * (z / K[0, 0]) * slope               # a tilted surface changes depth across the spread
        idx = np.flatnonzero(ok)
        px, py = np.round(uv[idx, 0]).astype(int), np.round(uv[idx, 1]).astype(int)
        idx = idx[z[idx] <= near[py, px] + tol[idx]]
        if not len(idx):
            continue
        val, wgt = _sample(img, uv[idx]), cosv[idx]
        if gloss is not None and lamps is not None and lamps[i] is not None:
            gloss.add(idx, val.mean(1), S[idx], V[idx], lamps[i])
        if lights is not None and lights[i] is not None:
            shade = S[idx] @ np.asarray(lights[i], float)
            lit = shade > min_shade
            idx, val, wgt, shade = idx[lit], val[lit], wgt[lit], shade[lit]
            val, wgt = val / shade[:, None], wgt * shade                # well-lit views count more: less noise after the division
        acc[idx] += wgt[:, None] * val
        wsum[idx] += wgt
        count[idx] += 1
    channels = 1 if acc is None else acc.shape[1]
    acc = np.zeros((len(P), 1)) if acc is None else acc
    value = np.zeros((size, size, channels))
    weight, nviews = np.zeros((size, size)), np.zeros((size, size), int)
    seen = wsum > 0
    flat = np.zeros((len(P), channels))
    flat[seen] = acc[seen] / wsum[seen, None]
    value[paint], weight[paint], nviews[paint] = flat, wsum, count
    return Baked(value[..., 0] if channels == 1 else value, weight, nviews, prep["owner"])


def predict_error(mesh: UVMesh, tex: Baked, views, images, K: np.ndarray, lights=None, dist=None, prep: dict | None = None) -> float | None:
    """How well the texture predicts photos it was not baked from: mean |photo - prediction| over the texels each of
    those views sees, divided by the mean photo value there. None when no texel is seen."""
    size = tex.weight.shape[0]
    prep = prep or _prepare(mesh, size, views, K)
    diff = total = 0.0
    for i, ((R, t), img) in enumerate(zip(views, images)):
        one = bake(mesh, [(R, t)], [img], K, size=size, dist=dist, prep=prep)      # this view alone: the photo, per texel
        both = (one.weight > 0) & (tex.weight > 0) & prep["inside"]
        if not both.any():
            continue
        pred = tex.value[both]
        if lights is not None and lights[i] is not None:                 # the texture holds lamp-free values: shade it again
            shade = np.clip(prep["shd"][both] @ np.asarray(lights[i], float), 0, None)
            pred = pred * (shade if pred.ndim == 1 else shade[:, None])
        diff += float(np.abs(one.value[both] - pred).sum())
        total += float(np.abs(one.value[both]).sum())
    return diff / total if total > 0 else None


def predict_error_gloss(mesh: UVMesh, res, views, images, K: np.ndarray, lamps, size: int, dist=None, prep: dict | None = None) -> dict | None:
    """predict_error for the per-texel gloss fit (scan/gloss.py), on brightness: the photos kept out of the bake against
    (a) the fit with its highlights and (b) the best matte surface. Same measure: mean |photo - prediction| / mean photo."""
    from . import gloss as gl
    prep = prep or _prepare(mesh, size, views, K)
    paint = prep["owner"] >= 0
    slot = np.full(paint.shape, -1)
    slot[paint] = np.arange(int(paint.sum()))
    d_with = d_matte = total = 0.0
    for (R, t), img, lamp in zip(views, images, lamps):
        if lamp is None:
            continue
        one = bake(mesh, [(R, t)], [img], K, size=size, dist=dist, prep=prep)
        both = (one.weight > 0) & paint & prep["inside"]
        k = slot[both]
        k = k[res.views[k] > 0]
        if not len(k):
            continue
        photo = one.value[paint] if one.value.ndim == 2 else one.value[paint].mean(1)
        P, N = prep["pts"][paint][k], prep["shd"][paint][k]
        V = -R.T @ t - P
        V /= np.linalg.norm(V, axis=1, keepdims=True)
        part = gl.Result(res.roughness[k], res.evidence[k], res.strength[k], res.views[k], res.matte[k], res.matte_only[k])
        d_with += float(np.abs(photo[k] - gl.predict(part, N, V, lamp)).sum())
        d_matte += float(np.abs(photo[k] - gl.predict(part, N, V, lamp, highlights=False)).sum())
        total += float(np.abs(photo[k]).sum())
    return {"with_highlights": round(d_with / total, 4), "matte_only": round(d_matte / total, 4)} if total > 0 else None


def fill(value: np.ndarray, weight: np.ndarray, owner: np.ndarray | None = None, rounds: int = 4) -> np.ndarray:
    """A picture without holes: unpainted texels take the colour of painted neighbours (with `owner`: only neighbours
    on the same triangle), and whatever is still unpainted takes the average colour (parts no photo shows)."""
    val = np.array(value, float)
    val = val[..., None] if val.ndim == 2 else val
    done = weight > 0
    for _ in range(rounds):
        s, n = np.zeros_like(val), np.zeros(done.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sv, sd = np.roll(val, (dy, dx), (0, 1)), np.roll(done, (dy, dx), (0, 1))
            if owner is not None:
                sd = sd & (np.roll(owner, (dy, dx), (0, 1)) == owner)
            s += sv * sd[..., None]
            n += sd
        grow = ~done & (n > 0)
        if not grow.any():
            break
        val[grow] = s[grow] / n[grow, None]
        done = done | grow
    if (weight > 0).any():
        val[~done] = val[weight > 0].mean(0)
    return val[..., 0] if np.ndim(value) == 2 else val


def frame_check(mesh: UVMesh, folder: Path) -> str:
    """Compare the mesh's bounding box with the scan's own hull (hull_mesh.ply), when there is one."""
    hull = Path(folder) / "hull_mesh.ply"
    if not hull.is_file():
        return "not checked: no hull_mesh.ply in the scan folder (run `opengonio scan hull` first)"
    from ..render.mesh import read_ply_mesh
    lo, hi = read_ply_mesh(hull).bounds()
    mlo, mhi = mesh.pos.min(0), mesh.pos.max(0)
    size = float(np.linalg.norm(hi - lo))
    off = max(float(np.abs(mlo - lo).max()), float(np.abs(mhi - hi).max()))
    if off <= 0.15 * size:
        return f"ok: the mesh's bounding box is within {off:.1f} mm of the hull's"
    return (f"MISMATCH: the mesh's bounding box is {np.round(mhi - mlo, 1).tolist()} mm, the hull's {np.round(hi - lo, 1).tolist()} mm "
            f"(corners up to {off:.1f} mm apart). Export the OBJ in millimetres with Forward = Y and Up = Z, "
            "from the hull's own position (no move, no rotation, no scale)")


def _corners(mesh: UVMesh):
    """One vertex per triangle corner (what a file with a UV per corner needs): positions, shading normals, UVs."""
    return mesh.pos[mesh.tri].reshape(-1, 3), mesh.nrm[mesh.tri_n].reshape(-1, 3), mesh.uv[mesh.tri_uv].reshape(-1, 2)


def write_obj(path: str | Path, mesh: UVMesh, picture: str = "albedo.png") -> Path:
    """Textured Wavefront OBJ + .mtl beside it (millimetres, Z up, as the scan)."""
    path = Path(path)
    f = "\n".join("f " + " ".join(f"{a + 1}/{b + 1}/{c + 1}" for a, b, c in zip(tv, tu, tn))
                  for tv, tu, tn in zip(mesh.tri, mesh.tri_uv, mesh.tri_n))
    path.write_text("\n".join([
        "# opengonio scan texture (mm, Z up). In Blender: File > Import > Wavefront (.obj), Forward Axis Y, Up Axis Z",
        f"mtllib {path.stem}.mtl", "usemtl scan",
        "\n".join("v " + " ".join(f"{x:.4f}" for x in r) for r in mesh.pos),
        "\n".join("vt " + " ".join(f"{x:.6f}" for x in r) for r in mesh.uv),
        "\n".join("vn " + " ".join(f"{x:.4f}" for x in r) for r in mesh.nrm), f]) + "\n", encoding="utf-8")
    path.with_suffix(".mtl").write_text(f"newmtl scan\nKd 1 1 1\nKs 0 0 0\nmap_Kd {picture}\n", encoding="utf-8")
    return path


def bake_scan(cfg: Machine, mesh_path: str | Path | None, folder: str | Path, size: int | None = None, gamma: float = 1.0,
              unshade: bool = False, read=None, holdout: int = 0, fit: str | Path | None = None, gloss: bool = False) -> dict:
    """Texture the mesh from the photos of a scan folder (scan.json + images/). mesh_path None: the scan's hull.
    gamma: the camera's response exponent (linear = value ** gamma, from calibration). holdout N: every N-th photo is
    kept out of the bake and used to measure how well the texture predicts it. fit: a run folder with fit.json, for the
    .glb's roughness and metallic. gloss: also measure a roughness per texel from the highlights (scan/gloss.py) and
    write it as roughness.png into the .glb; texels without evidence take the fit's roughness, or the measured median."""
    from ..imageio import default_reader, write_png
    from ..render.gltf import write_glb
    from ..render.material import Material
    from ..render.mesh import Mesh
    from ..render.raster import to_srgb8
    from ..runrecord import write_json_atomic
    from .process import _calib, _meta
    folder = Path(folder)
    meta, read = _meta(folder), read or default_reader()
    mesh_path = Path(mesh_path) if mesh_path else folder / "hull_mesh.ply"
    if not mesh_path.is_file():
        raise FileNotFoundError(f"no mesh at {mesh_path}: run `opengonio scan hull --out {folder}` first, or pass --mesh")
    mat = Material("scan texture", (1.0, 1.0, 1.0), 0.5, 0.0, "scan texture")          # before the minutes of baking: a wrong --fit stops here
    material = "base colour from the photos; roughness 0.5 and metallic 0 are placeholders (pass --fit <run> for a measured fit)"
    if fit:
        fit = Path(fit) / "fit.json" if Path(fit).is_dir() or not Path(fit).suffix else Path(fit)
        if not fit.is_file():
            raise FileNotFoundError(f"no fit at {fit}: run `opengonio fit` on that run folder first (it writes fit.json)")
        mat = dataclasses.replace(Material.from_fit(fit), base_color=(1.0, 1.0, 1.0))
        material = f"base colour from the photos; roughness {mat.roughness:.2f} and metallic {mat.metallic:.2f} from {mat.source}"
    mesh, size, unwrapped = read_mesh(mesh_path, size)
    K = Intrinsics(**meta["intrinsics"])
    scfg, calib = cfg.for_scan(), _calib(cfg, meta, folder)
    dist = calib.dist if calib is not None else meta.get("distortion")
    views, images, lights, lamps, missing = [], [], [], [], []

    def linear(f):                                                       # read when its turn comes: one photo in memory, not all
        img = read(f)
        if img is None:
            raise ValueError(f"{f} cannot be read as a picture")
        a = np.asarray(img, np.float32) / np.float32(255.0)
        return a if gamma == 1.0 else a ** np.float32(gamma)

    for i, pose in enumerate(meta["plan"]):
        f = next((folder / "images" / f"img_{i:04d}{e}" for e in (".jpg", ".png") if (folder / "images" / f"img_{i:04d}{e}").exists()), None)
        if f is None:
            missing.append(f"img_{i:04d}")
            continue
        images.append(lambda f=f: linear(f))
        views.append(object_to_camera(scfg, pose, float(meta.get("platter_offset_mm", 0.0)), calib))
        lamp = light_in_object(cfg, pose, float(pose.get("M4", cfg.scan["lamp_m4_deg"])), "white") if (unshade or gloss) else None
        lights.append(lamp if unshade else None)
        lamps.append(lamp)
    if not images:
        raise FileNotFoundError(f"no photos in {folder / 'images'}: run `opengonio scan run` first")
    held = [i for i in range(len(images)) if holdout and i % holdout == 0]
    use = [i for i in range(len(images)) if i not in set(held)]
    pick = lambda seq, idx: [seq[i] for i in idx]                                           # noqa: E731
    prep = _prepare(mesh, size, views, K.K)
    acc = None
    if gloss:
        from . import gloss as gl
        acc = gl.Accum(int((prep["owner"] >= 0).sum()))
    tex = bake(mesh, pick(views, use), pick(images, use), K.K, size=size, lights=pick(lights, use) if unshade else None, dist=dist, prep=prep,
               gloss=acc, lamps=pick(lamps, use) if gloss else None)
    held_error = predict_error(mesh, tex, pick(views, held), pick(images, held), K.K,
                               lights=pick(lights, held) if unshade else None, dist=dist, prep=prep) if held else None
    inside, seen = prep["inside"], tex.weight > 0
    pic = to_srgb8(np.clip(fill(tex.value, tex.weight, tex.owner), 0, 1))
    pic = np.repeat(pic[..., None], 3, 2) if pic.ndim == 2 else pic                         # RGB: every viewer reads that
    write_png(folder / "albedo.png", pic)
    files = ["albedo.png", "texture.json", "textured.glb"]
    mr_png, gloss_rec = None, None
    if acc is not None:
        solved = acc.solve()
        gpic, gloss_rec = gl.picture(solved, prep["owner"] >= 0, fallback=mat.roughness if fit else None)
        if held:                                             # the same photos that check the colour check the highlights
            gloss_rec["held_out_error"] = predict_error_gloss(mesh, solved, pick(views, held), pick(images, held), K.K, pick(lamps, held), size, dist=dist, prep=prep)
        write_png(folder / "roughness.png", gpic)
        mr_png = (folder / "roughness.png").read_bytes()
        files.insert(1, "roughness.png")
        gloss_rec["fallback_from"] = mat.source if fit else ("the median of the measured texels" if gloss_rec["median"] is not None else "0.5, a placeholder")
        gloss_rec["note"] = ("roughness per texel where the photos caught its highlight (red channel 255); elsewhere the fallback. "
                             "Simulation-checked only; highlights narrower than the photo spacing read as the lowest value"
                             if gloss_rec["median"] is not None else
                             "no highlight was found on any texel: the surface is matte, the highlights are too faint, or the lamp "
                             "and camera never lined up with it. The map holds the fallback everywhere")
    if unwrapped:
        write_obj(folder / "textured.obj", mesh)
        files += ["textured.obj", "textured.mtl"]
    cp, cn, cuv = _corners(mesh)
    write_glb(folder / "textured.glb", Mesh(cp, cn, np.arange(len(cp)).reshape(-1, 3), "textured"), mat,
              extras={"source": "opengonio scan texture", "units": "relative camera signal, not absolute reflectance"},
              uv=np.stack([cuv[:, 0], 1 - cuv[:, 1]], 1), png=(folder / "albedo.png").read_bytes(), mr_png=mr_png)
    rec = {"mesh": str(mesh_path), "triangles": int(len(mesh.tri)), "size": size,
           "unwrap": f"automatic: one patch per triangle, two to a {mesh.cell_px} px cell" if unwrapped else "the mesh's own UVs",
           "cell_px": mesh.cell_px, "views_used": len(use), "views_missing": missing,
           "held_out": held, "held_out_error": None if held_error is None else round(held_error, 4),
           "frame_check": frame_check(mesh, folder),
           "coverage": round(float((seen & inside).sum() / max(int(inside.sum()), 1)), 4),
           "texels_in_patches": int(inside.sum()),
           "median_views_per_texel": int(np.median(tex.views[seen])) if seen.any() else 0,
           "lighting": "Lambert term of the white lamp divided out" if unshade else "kept (average of what the cameras saw)",
           "gamma": gamma, "encoding": "sRGB", "material": material, "files": files,
           "note": "weighted mean over the photos that see each texel, in the camera's linear signal (not absolute reflectance, "
                   "not a material fit); parts no photo shows have the average colour"}
    if gloss_rec is not None:
        rec["gloss"] = gloss_rec
    write_json_atomic(folder / "texture.json", rec)
    return rec
