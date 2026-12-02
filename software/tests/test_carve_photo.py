"""Photo-consistency refinement of the visual hull (stage 17, M47.1): a hollow that no silhouette shows.

Simulation only: a 60 mm ball with a bowl cut into its top (12 mm deep), a speckle pattern painted on it, photographed
by the scan's own view plan with the lamp where the scan has it, shading and the bowl's own shadow included. No camera,
no machine; a real object needs a matte surface with a visible pattern for this to work at all.
"""
import numpy as np
import pytest

from opengonio.gantry.config import load_config
from opengonio.scan import carve
from opengonio.scan.geometry import intrinsics, light_in_object, object_to_camera
from opengonio.scan.plan import rings_plan

CFG = load_config().with_phase(9)
SCFG = CFG.for_scan()
R_MM, ZC, RC = 30.0, 38.0, 20.0                    # ball radius; bowl = a sphere of radius RC centred ZC up the axis
BOTTOM = ZC - RC                                   # 18 mm: the bowl's lowest point, 12 mm under the ball's top
_rng = np.random.default_rng(7)
_K = _rng.normal(size=(8, 3))
_K = _K / np.linalg.norm(_K, axis=1, keepdims=True) * (2 * np.pi / _rng.uniform(4.0, 8.0, (8, 1)))   # speckle: waves 4 to 8 mm long
_PH = _rng.uniform(0, 2 * np.pi, 8)


def speckle(P, plain=False):
    if plain:
        return np.full(len(P), 0.6)
    return 0.55 + 0.35 * np.clip(np.sin(P @ _K.T + _PH).sum(1) / 2.5, -1, 1)


def render(K, R, t, light, plain=False):
    """One photo: (picture, silhouette). Lambert shading from the lamp, the bowl's wall shadowing its own floor."""
    v, u = np.mgrid[0:K.height, 0:K.width]
    d = np.stack([(u - K.cx) / K.fx, (v - K.cy) / K.fy, np.ones_like(u, float)], -1).reshape(-1, 3) @ R
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    o, c = -R.T @ t, np.array([0.0, 0.0, ZC])
    b = d @ o
    disc = b * b - (o @ o - R_MM ** 2)
    hit = disc > 0
    sq = np.sqrt(np.clip(disc, 0, None))
    a0, a1 = -b - sq, -b + sq
    bc = d @ (o - c)
    dc = bc * bc - ((o - c) @ (o - c) - RC ** 2)
    sc = np.sqrt(np.clip(dc, 0, None))
    c0, c1 = -bc - sc, -bc + sc
    in_bowl = hit & (dc > 0) & (a0 > c0) & (a0 < c1)             # the ray enters the ball where the bowl was cut away
    ok = hit & (~in_bowl | (c1 < a1))
    P = o + np.where(in_bowl, c1, a0)[:, None] * d
    n = np.where(in_bowl[:, None], (c - P) / RC, P / R_MM)
    lam = np.clip(n @ light, 0, 1)
    out = P + (-2 * ((P - c) @ light))[:, None] * light          # where the ray to the lamp leaves the bowl's sphere
    lam = np.where(in_bowl & (np.linalg.norm(out, axis=1) < R_MM), 0.0, lam)     # ... through the wall: in shadow
    img = np.where(ok, speckle(P, plain) * (0.08 + 0.92 * lam), 0.0)
    return img.reshape(K.height, K.width).astype(np.float32), ok.reshape(K.height, K.width)


@pytest.fixture(scope="module")
def scene():
    K = intrinsics(SCFG, CFG.scan["camera_distance_mm"]).scaled(0.16)
    poses = [sp.pose for sp in rings_plan(CFG)][::2]
    views = [object_to_camera(SCFG, p) for p in poses]
    lights = [light_in_object(CFG, p, p["M4"], "white") for p in poses]
    shots = [render(K, R, t, l) for (R, t), l in zip(views, lights)]
    grid = carve.carve([m for _, m in shots], views, K.K, half_size_mm=40.0, n=40)          # 2 mm voxels
    return K, views, lights, [i for i, _ in shots], grid, [m for _, m in shots]


def top_of(grid, x, y):
    """Height of the highest kept voxel centre in the column at (x, y), or None."""
    i, j = (int((v - o) // grid.voxel_mm) for v, o in ((x, grid.origin[0]), (y, grid.origin[1])))
    col = np.flatnonzero(grid.occ[i, j])
    return None if not len(col) else float(grid.origin[2] + (col.max() + 0.5) * grid.voxel_mm)


def test_silhouettes_alone_leave_the_bowl_filled(scene):
    _, _, _, _, grid, _ = scene
    assert top_of(grid, 1.0, 1.0) > BOTTOM + 9          # the hull's lid sits about where the ball's top would be


def test_the_bowls_depth_is_recovered_within_2_mm(scene):
    K, views, lights, images, grid, _ = scene
    out, info = carve.refine(grid, views, images, K.K, max_depth_mm=20.0)
    assert abs(top_of(out, 1.0, 1.0) - BOTTOM) <= 2.0, top_of(out, 1.0, 1.0)             # M47.1: within 2 mm on the axis
    errs = []
    for x in np.arange(-9, 10, 4.0):
        for y in np.arange(-9, 10, 4.0):
            errs.append(abs(top_of(out, x, y) - (ZC - np.sqrt(RC ** 2 - x * x - y * y))))
    assert np.median(errs) <= 2.0 and max(errs) <= 4.0, (np.median(errs), max(errs))    # and across the bowl's floor
    assert info["removed_cm3"] > 1.0 and info["deepest_mm"] >= 10.0 and info["points_moved"] > 20
    # the ball itself is not eaten: nothing is taken from more than 2 mm inside the real solid
    gone = grid.occ & ~out.occ
    C = grid.origin + (np.argwhere(gone) + 0.5) * grid.voxel_mm
    inside = (np.linalg.norm(C, axis=1) < R_MM - 2.0) & (np.linalg.norm(C - [0, 0, ZC], axis=1) > RC + 2.0)
    assert inside.sum() <= 0.01 * len(C), f"{int(inside.sum())} of {len(C)} removed voxels lay inside the solid"


def test_a_surface_without_a_pattern_is_left_alone(scene):
    """No texture, no evidence: the hull must come back as it was, and the record must say why."""
    K, views, lights, _, grid, _ = scene
    plain = [render(K, R, t, l, plain=True)[0] for (R, t), l in zip(views, lights)]
    out, info = carve.refine(grid, views, plain, K.K, max_depth_mm=20.0)
    assert (grid.occ & ~out.occ).sum() <= 0.002 * grid.occ.sum()
    assert info["points_without_pattern"] > 0.5 * info["points"]


def test_scan_hull_refine_goes_through_the_scan_folder(scene, tmp_path):
    """What `opengonio scan hull --refine` runs: photos and empty-platter photos on disk, 8-bit, read back one at a
    time. (downscale 1: these test photos are already small; the command's 4 is for the 12-megapixel camera.)"""
    import json

    from opengonio.imageio import write_png
    from opengonio.render.mesh import read_ply_mesh
    from opengonio.scan.process import hull
    from opengonio.scan.run import scan_meta
    K, views, lights, images, _, masks = scene
    poses = [sp.pose for sp in rings_plan(CFG)][::2]
    scan = tmp_path / "scan_bowl"
    for sub in ("images", "background"):
        (scan / sub).mkdir(parents=True)
    meta = scan_meta(CFG, poses, image_ext=".png")
    meta["intrinsics"] = K.__dict__
    (scan / "scan.json").write_text(json.dumps(meta), encoding="utf-8")
    for i, (img, mask) in enumerate(zip(images, masks)):
        # the silhouette step calls anything within 12 counts of the empty platter "background": a shadow that dark
        # inside the bowl would be cut out of the hull. Real shadows get light from the walls around them; here the
        # object is kept at 16 counts or more.
        img = np.where(mask, np.maximum(img, 16 / 255), 0.0)
        write_png(scan / "images" / f"img_{i:04d}.png", np.round(255 * np.clip(img, 0, 1)).astype(np.uint8))
        write_png(scan / "background" / f"img_{i:04d}.png", np.zeros(img.shape, np.uint8))
    rec = hull(CFG, scan, voxel_mm=2.0, downscale=1, refine=True)
    assert rec["refine"]["deepest_mm"] >= 9 and rec["refine"]["removed_cm3"] > 1 and "hollows cut" in rec["output"]
    m = read_ply_mesh(scan / "hull_mesh.ply")
    near_axis = np.hypot(m.positions[:, 0], m.positions[:, 1]) < 3.0
    top = m.positions[near_axis & (m.positions[:, 2] > 0), 2].max()
    assert abs(top - BOTTOM) <= 3.0, top                              # the mesh the next steps use has the bowl in it


def test_coarser_photos_cost_accuracy_not_material(scene):
    """Every 4th pixel only (1.5 mm per pixel, the speckle barely resolved): the squares compared grow with the pixel
    size, the bowl is found less exactly, and still nothing is taken out of the solid."""
    K, views, _, images, _, masks = scene
    Kd = K.scaled(0.25)
    grid = carve.carve([m[::4, ::4] for m in masks], views, Kd.K, half_size_mm=40.0, n=40)
    out, info = carve.refine(grid, views, [i[::4, ::4] for i in images], Kd.K)
    assert info["patch_mm"] >= 6 * info["photo_mm_per_px"] > 8
    gone = grid.occ & ~out.occ
    C = grid.origin + (np.argwhere(gone) + 0.5) * grid.voxel_mm
    inside = (np.linalg.norm(C, axis=1) < R_MM - 2.0) & (np.linalg.norm(C - [0, 0, ZC], axis=1) > RC + 2.0)
    assert inside.sum() <= 0.01 * max(len(C), 1)
    assert len(C) == 0 or abs(top_of(out, 1.0, 1.0) - BOTTOM) <= 4.0


def test_refine_is_an_option_of_the_hull_command():
    from opengonio.cli import build_parser
    a = build_parser().parse_args(["scan", "hull", "--out", "scan_bowl", "--voxel", "1", "--refine", "--max-depth", "15"])
    assert a.refine and a.max_depth == 15.0


def test_enclosed_finds_background_that_the_outline_surrounds():
    m = np.zeros((40, 50), bool)
    m[5:30, 5:35] = True
    m[10:20, 10:20] = False                        # a hole
    m[22:26, 25:35] = False                        # a notch that opens to the right edge of the block: not a hole
    m[23, 12] = False                              # a speck
    holes = carve.enclosed(m)
    assert holes[10:20, 10:20].all() and holes[23, 12] and holes.sum() == 101
    assert not holes[22:26, 25:35].any() and not holes[0, 0]
    spiral = np.zeros((9, 9), bool)                # a background passage that winds in from the border: still outside
    spiral[1, 1:8] = spiral[1:8, 7] = spiral[7, 1:8] = spiral[3:8, 1] = spiral[3, 1:6] = spiral[3:6, 5] = True
    assert not carve.enclosed(spiral).any()
    assert not carve.enclosed(np.zeros((6, 6), bool)).any() and not carve.enclosed(np.ones((6, 6), bool)).any()


def test_a_shadow_taken_for_background_is_reported_and_can_be_filled(scene, tmp_path):
    """The bowl's floor in its own shadow is darker than the silhouette step's threshold: without help the hull gets a
    pit drilled through it. The record must say so, and --fill-holes must repair it."""
    import json

    from opengonio.imageio import write_png
    from opengonio.render.mesh import read_ply_mesh
    from opengonio.scan.process import hull
    from opengonio.scan.run import scan_meta
    K, views, lights, images, _, masks = scene
    poses = [sp.pose for sp in rings_plan(CFG)][::2]
    scan = tmp_path / "scan_dark"
    for sub in ("images", "background"):
        (scan / sub).mkdir(parents=True)
    meta = scan_meta(CFG, poses, image_ext=".png")
    meta["intrinsics"] = K.__dict__
    (scan / "scan.json").write_text(json.dumps(meta), encoding="utf-8")
    for i, (img, mask) in enumerate(zip(images, masks)):
        dark = mask & (img < 0.075)
        shadow = carve.enclosed(mask & ~dark) & dark                    # dark, and surrounded by the lit object: the bowl's shadow
        img = np.where(shadow, 0.0, np.where(mask, np.maximum(img, 16 / 255), 0.0))   # ... as black as the empty platter
        write_png(scan / "images" / f"img_{i:04d}.png", np.round(255 * np.clip(img, 0, 1)).astype(np.uint8))
        write_png(scan / "background" / f"img_{i:04d}.png", np.zeros(img.shape, np.uint8))

    rec = hull(CFG, scan, voxel_mm=2.0, downscale=1)
    assert rec["silhouette_holes"]["views"] >= 5 and rec["silhouette_holes"]["largest_pct"] > 1 and not rec["silhouette_holes"]["filled"]
    assert "--fill-holes" in rec["output"]
    eaten = rec["volume_cm3"]
    rec = hull(CFG, scan, voxel_mm=2.0, downscale=1, fill_holes=True)
    assert rec["silhouette_holes"]["filled"] and "--fill-holes" not in rec["output"]
    clean = scene[4].volume_mm3 / 1000                                  # the hull from the true outlines
    assert rec["volume_cm3"] == pytest.approx(clean, rel=0.03)          # filled: the hull the outlines give
    assert eaten < rec["volume_cm3"] - 1.0, (eaten, rec["volume_cm3"])  # not filled: more than 1 cm3 carved away through the shadows


def test_fill_holes_is_an_option_of_the_hull_command():
    from opengonio.cli import build_parser
    assert build_parser().parse_args(["scan", "hull", "--out", "scan_bowl", "--fill-holes"]).fill_holes
