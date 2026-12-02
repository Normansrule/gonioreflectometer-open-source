"""Silhouette carving (visual hull) with known poses - fast preview and photogrammetry check.

A voxel survives if every view that sees it projects it inside the object silhouette
(visual hull, Laurentini 1994 [S5]; octree/voxel carving, Szeliski 1993 [S6]; space carving
generalises it with photo-consistency, Kutulakos & Seitz 2000 [S7]).
Silhouettes come from the black backdrop: mask = pixel brighter than a threshold.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .geometry import project


@dataclass
class VoxelGrid:
    occ: np.ndarray            # bool (n, n, n)
    origin: np.ndarray         # corner (mm, object frame)
    voxel_mm: float

    def centers(self) -> np.ndarray:
        idx = np.argwhere(self.occ)
        return self.origin + (idx + 0.5) * self.voxel_mm

    @property
    def volume_mm3(self) -> float:
        return float(self.occ.sum()) * self.voxel_mm ** 3

    def surface_mask(self) -> np.ndarray:
        """Kept voxels with an empty neighbour on one of their six faces."""
        o = self.occ
        pad = np.pad(o, 1)
        inner = pad[2:, 1:-1, 1:-1] & pad[:-2, 1:-1, 1:-1] & pad[1:-1, 2:, 1:-1] & \
            pad[1:-1, :-2, 1:-1] & pad[1:-1, 1:-1, 2:] & pad[1:-1, 1:-1, :-2]
        return o & ~inner

    def surface_points(self) -> np.ndarray:
        return self.origin + (np.argwhere(self.surface_mask()) + 0.5) * self.voxel_mm


def carve(masks: list[np.ndarray], views: list[tuple[np.ndarray, np.ndarray]], K: np.ndarray,
          half_size_mm: float, n: int = 64, center: np.ndarray | None = None,
          clip_below_z: float | None = None, dist=None, max_voxels: int = 20_000_000) -> VoxelGrid:
    """masks: bool images (H, W); views: (R_oc, t_oc) per mask; cube of side 2*half_size around center.
    clip_below_z: drop voxels below the support plane (nest, riser and platter are not the object).
    dist: lens distortion (k1 k2 p1 p2) of the calibrated camera. Memory grows as n^3 (~25 bytes per voxel):
    grids over max_voxels are refused (choose a coarser --voxel)."""
    if n ** 3 > max_voxels:
        raise MemoryError(f"{n}^3 = {n ** 3:,} voxels (~{n ** 3 * 25 / 1e9:.1f} GB) exceeds {max_voxels:,}: use a coarser voxel")
    c = np.zeros(3) if center is None else np.asarray(center, float)
    vox = 2.0 * half_size_mm / n
    origin = c - half_size_mm
    g = (np.arange(n) + 0.5) * vox
    X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
    pts = np.column_stack([X.ravel(), Y.ravel(), Z.ravel()]) + origin
    keep = np.ones(len(pts), bool)
    if clip_below_z is not None:
        keep &= pts[:, 2] >= clip_below_z
    for mask, (R, t) in zip(masks, views):
        h, w = mask.shape
        uv, z = project(pts[keep], K, R, t, dist)
        u = np.floor(np.nan_to_num(uv[:, 0], nan=-1.0)).astype(int)
        v = np.floor(np.nan_to_num(uv[:, 1], nan=-1.0)).astype(int)
        inside = (z > 0) & (u >= 0) & (u < w) & (v >= 0) & (v < h)
        ok = np.ones(len(u), bool)                       # outside the image: no evidence, keep
        ok[inside] = mask[v[inside], u[inside]]
        idx = np.flatnonzero(keep)
        keep[idx[~ok]] = False
    return VoxelGrid(keep.reshape(n, n, n), origin, vox)


def sphere_mask(center: np.ndarray, radius: float, K: np.ndarray, R: np.ndarray, t: np.ndarray,
                width: int, height: int) -> np.ndarray:
    """Exact silhouette of a sphere (ray-sphere test per pixel) - synthetic test data."""
    u, v = np.meshgrid(np.arange(width) + 0.5, np.arange(height) + 0.5)
    rays_c = np.stack([u, v, np.ones_like(u)], -1) @ np.linalg.inv(K).T
    d = rays_c @ R                                       # R^T applied row-wise: camera -> object
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    o = -R.T @ t                                         # camera centre in object frame
    oc = o - center
    b = d @ oc
    disc = b * b - (oc @ oc - radius * radius)
    return (disc >= 0) & (b < 0)                         # hit in front of the camera


def silhouette_from_background(img: np.ndarray, background: np.ndarray, threshold: float = 12.0) -> np.ndarray:
    """Object mask by background differencing: the empty-platter pass (scan run --background)
    is captured at the same poses, so dark object parts (tyres) still differ from the backdrop."""
    d = np.abs(img.astype(np.float32) - background.astype(np.float32))
    if d.ndim == 3:
        d = d.max(axis=2)
    return d > threshold


def enclosed(mask: np.ndarray) -> np.ndarray:
    """Background pixels the outline surrounds: not reachable from the picture's border through background
    (4-connected). On a solid object these are shadows or dark marks taken for background, not openings."""
    mask = np.asarray(mask, bool)
    bg = ~mask
    h, w = mask.shape
    out = np.zeros_like(bg)
    out[0], out[-1] = bg[0], bg[-1]
    out[:, 0] |= bg[:, 0]
    out[:, -1] |= bg[:, -1]
    idx = [np.arange(h)[:, None], np.arange(w)[None, :]]
    wall = []                                            # per axis: last object pixel before, next object pixel after
    for ax, n in ((0, h), (1, w)):
        before = np.maximum.accumulate(np.where(mask, idx[ax], -1), axis=ax)
        after = np.flip(np.minimum.accumulate(np.flip(np.where(mask, idx[ax], n), ax), axis=ax), ax)
        wall.append((before, after, n))
    while True:
        count = int(out.sum())
        for ax in (1, 0):                                # outside spreads along a row or column until an object pixel
            before, after, n = wall[ax]
            out |= bg & (np.maximum.accumulate(np.where(out, idx[ax], -1), axis=ax) > before)
            out |= bg & (np.flip(np.minimum.accumulate(np.flip(np.where(out, idx[ax], n), ax), axis=ax), ax) < after)
        if int(out.sum()) == count:
            return bg & ~out


def write_ply(path: str | Path, points: np.ndarray, normals: np.ndarray | None = None) -> Path:
    """ASCII PLY point cloud - opens in Blender [S16], MeshLab, CloudCompare."""
    p = Path(path)
    hdr = ["ply", "format ascii 1.0", f"element vertex {len(points)}",
           "property float x", "property float y", "property float z"]
    if normals is not None:
        hdr += ["property float nx", "property float ny", "property float nz"]
    hdr.append("end_header")
    rows = points if normals is None else np.hstack([points, normals])
    body = "\n".join(" ".join(f"{x:.4f}" for x in r) for r in rows)
    p.write_text("\n".join(hdr) + "\n" + body + "\n", encoding="utf-8")
    return p


def _outward(occ: np.ndarray) -> np.ndarray:
    """Outward direction at every voxel: downhill on the blurred occupancy (unit length where it is defined)."""
    f = occ.astype(np.float32)
    for _ in range(2):
        for ax in range(3):
            p = np.pad(f, [(1, 1) if a == ax else (0, 0) for a in range(3)], mode="edge")
            lo, mid, hi = (np.take(p, range(k, k + f.shape[ax]), axis=ax) for k in (0, 1, 2))
            f = (lo + mid + hi) / 3
    g = -np.stack(np.gradient(f), -1)
    return g / np.clip(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9, None)


def refine(grid: VoxelGrid, views, images, K: np.ndarray, max_depth_mm: float = 20.0, patch_mm: float | None = None,
           step_mm: float | None = None, min_views: int = 5, min_score: float = 0.3, margin: float = 0.15,
           max_angle_deg: float = 60.0, min_contrast: float = 0.03, dist=None, debug: bool = False) -> tuple[VoxelGrid, dict]:
    """Hollows the silhouettes cannot show, from the pattern on the surface (photo-consistency [S7], as a depth search).

    For every surface voxel of the hull: a small square of points lying on the surface is pushed inward step by step.
    At each depth the square is looked up in every photo that faces it; brightness and contrast are taken out, and the
    photos are compared (mean correlation between views). On the real surface they show the same piece of pattern; in
    the air above a hollow, or inside the material, they do not. The depth with the best agreement wins if it is clearly
    better than staying on the hull; the depths are then smoothed over neighbours (median) and the hull is cut down to
    them. Without a visible pattern nothing agrees anywhere and the hull is returned as it was (a square counts only
    where at least half of the photos facing it, and at least min_views, show a pattern).

    images: linear grey pictures (H, W) or functions returning one; K: the camera matrix for those pictures.
    """
    from .texture import _nearest_depth
    vox = float(grid.voxel_mm)
    step = float(step_mm or vox / 2)
    centre = grid.origin + 0.5 * vox * np.array(grid.occ.shape)
    foot0 = min(float(np.linalg.norm(-R.T @ t - centre)) for R, t in views) / float(K[0, 0])     # mm per pixel at the object
    patch = max(float(patch_mm or max(2 * vox, 3.0)), 6.0 * foot0)     # the 5 x 5 points at least 1.5 pixels apart: fewer
    #                                                                  pixels than points would compare blur with blur
    surf = grid.surface_mask()
    idx = np.argwhere(surf)
    P0 = grid.origin + (idx + 0.5) * vox
    N = _outward(grid.occ)[surf]
    ref = np.where(np.abs(N[:, :1]) > 0.9, [[0.0, 1.0, 0.0]], [[1.0, 0.0, 0.0]])
    U = np.cross(N, ref)
    U /= np.clip(np.linalg.norm(U, axis=1, keepdims=True), 1e-9, None)      # no direction (a lone voxel): faces no camera below
    W = np.cross(N, U)
    depths = np.arange(0.0, max_depth_mm + 1e-9, step)
    k = 5
    a, b = (x.ravel() for x in np.meshgrid(np.linspace(-patch / 2, patch / 2, k), np.linspace(-patch / 2, patch / 2, k)))
    n_pts, n_d, n_s = len(P0), len(depths), k * k
    A = np.stack([np.ones(n_s), a, b], 1)
    flat = (np.eye(n_s) - A @ np.linalg.solve(A.T @ A, A.T)).astype(np.float32)   # takes mean and slope out of a square:
    #                                                                 smooth shading is not a pattern, and must not match
    acc = np.zeros((n_pts, n_d, n_s), np.float32)                    # sum over views of the normalised squares
    seen = np.zeros((n_pts, n_d), np.int32)
    faced = np.zeros(n_pts, np.int32)                                # photos that look at the point at all
    cos_max = float(np.cos(np.radians(max_angle_deg)))
    for (R, t), img in zip(views, images):
        img = np.asarray(img() if callable(img) else img, np.float32)
        img = img.mean(axis=2) if img.ndim == 3 else img
        h, w = img.shape
        cam = -R.T @ t
        V = cam - P0
        V /= np.linalg.norm(V, axis=1, keepdims=True)
        facing = (N * V).sum(1) > cos_max
        uv0, z0 = project(P0, K, R, t, dist)
        fin = np.isfinite(uv0).all(1) & (z0 > 0)
        foot = float(np.median(z0[fin])) / K[0, 0] if fin.any() else 1.0            # mm per pixel at the object
        near = _nearest_depth(uv0, z0, h, w, int(np.clip(np.ceil(vox / foot), 1, 8)))
        px, py = np.round(np.nan_to_num(uv0[:, 0])).astype(int), np.round(np.nan_to_num(uv0[:, 1])).astype(int)
        ins = fin & (px >= 0) & (px < w) & (py >= 0) & (py < h)
        vis = np.zeros(n_pts, bool)
        vis[ins] = z0[ins] <= near[py[ins], px[ins]] + 1.5 * vox                    # not behind another part of the hull
        C = np.flatnonzero(facing & vis)
        faced[C] += 1
        for lo in range(0, len(C), 4000):                                           # in blocks: memory stays bounded
            c = C[lo:lo + 4000]
            pts = (P0[c, None, None, :] - depths[None, :, None, None] * N[c, None, None, :]
                   + a[None, None, :, None] * U[c, None, None, :] + b[None, None, :, None] * W[c, None, None, :])
            uv, z = project(pts.reshape(-1, 3), K, R, t, dist)
            ok = np.isfinite(uv).all(1) & (z > 0)
            x, y = np.where(ok, uv[:, 0], 0.0), np.where(ok, uv[:, 1], 0.0)
            ok &= (x >= 0) & (x <= w - 1.001) & (y >= 0) & (y <= h - 1.001)
            x0, y0 = np.clip(np.floor(x).astype(int), 0, w - 2), np.clip(np.floor(y).astype(int), 0, h - 2)
            fx, fy = (x - x0).astype(np.float32), (y - y0).astype(np.float32)
            val = ((img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx) * (1 - fy)
                   + (img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx) * fy).reshape(len(c), n_d, n_s)
            good = ok.reshape(len(c), n_d, n_s).all(2)
            mean = val.mean(2, keepdims=True)
            dev = val @ flat
            norm = np.sqrt((dev ** 2).sum(2))
            good &= norm > min_contrast * np.sqrt(n_s) * np.abs(mean[..., 0])       # a pattern is visible (not shadow, not plain)
            z_n = np.where(good[..., None], dev / np.clip(norm, 1e-9, None)[..., None], 0.0)
            acc[c] += z_n
            seen[c] += good
    enough = seen >= np.maximum(min_views, 0.5 * faced)[:, None]    # a pattern in most photos that look there: a shadow's edge
    #                                                                 crossing the square in a few of them is not a pattern
    v = np.clip(seen, 2, None).astype(np.float32)
    score = np.where(enough, ((acc ** 2).sum(2) / v - 1.0) / (v - 1.0), -1.0)       # mean correlation between views
    best = score.argmax(1)
    top = score[np.arange(n_pts), best]
    usual, rows = np.zeros(n_pts, np.float32), enough.any(1)
    usual[rows] = np.nanmedian(np.where(enough[rows], score[rows], np.nan), axis=1)   # the score at the other depths
    move = ((best > 0) & (top >= min_score) & (top - np.clip(score[:, 0], 0, None) >= margin)
            & (top - np.clip(usual, 0, None) >= margin))            # a peak, clearly above the other depths
    depth = np.where(move, depths[best], 0.0).astype(np.float32)
    raw = depth.copy()
    # smooth over the neighbours on the surface: the median of the depths within two voxels
    n = grid.occ.shape[0]
    where = np.full(grid.occ.shape, -1, np.int32)
    where[surf] = np.arange(n_pts)
    stack = []
    for off in np.argwhere(np.ones((5, 5, 5), bool)) - 2:
        q = idx + off
        inb = ((q >= 0) & (q < n)).all(1)
        j = np.where(inb, where[tuple(np.clip(q, 0, n - 1).T)], -1)
        stack.append(np.where(j >= 0, depth[np.clip(j, 0, None)], np.nan))
    depth = np.nanmedian(np.stack(stack, 1), axis=1)
    occ = grid.occ.copy()
    cut = np.flatnonzero(depth > 0)
    if len(cut):
        s = np.arange(0.0, float(depth.max()) + vox / 2, vox / 2)
        pts = P0[cut, None, :] - s[None, :, None] * N[cut, None, :]
        keep = s[None, :] <= depth[cut, None] + 1e-6
        q = np.floor((pts - grid.origin) / vox).astype(int)
        keep &= ((q >= 0) & (q < n)).all(2)
        q = q[keep]
        occ[q[:, 0], q[:, 1], q[:, 2]] = False
        for _ in range(3):                                                           # slivers left between two cuts
            pad = np.pad(occ, 1)
            nb = (pad[2:, 1:-1, 1:-1].astype(np.int8) + pad[:-2, 1:-1, 1:-1] + pad[1:-1, 2:, 1:-1] + pad[1:-1, :-2, 1:-1]
                  + pad[1:-1, 1:-1, 2:] + pad[1:-1, 1:-1, :-2])
            occ &= nb >= 2
    removed = grid.occ & ~occ
    plain = ~(enough.any(1))
    info = {"points": int(n_pts), "points_moved": int(len(cut)), "points_without_pattern": int(plain.sum()),
            "removed_cm3": round(float(removed.sum()) * vox ** 3 / 1000, 2), "deepest_mm": round(float(depth.max()) if n_pts else 0.0, 1),
            "depth_step_mm": step, "patch_mm": round(patch, 2), "photo_mm_per_px": round(foot0, 3), "min_views": min_views,
            "min_score": min_score,
            "method": "depth search along the inward normal by agreement of the surface pattern between photos; median over neighbours"}
    if debug:
        info["_debug"] = {"points": P0, "normals": N, "score": score, "seen": seen, "depth_raw": raw, "depth": depth, "depths": depths}
    return VoxelGrid(occ, grid.origin, grid.voxel_mm), info

