"""Texture from the scan photos (stage 13, M36): colour per texel of a UV-unwrapped mesh, from every view that sees it.
Checked on a synthetic sphere with a known pattern, as the manual asks; nothing here used a real scan."""
import json
import math

import numpy as np
import pytest

from opengonio.gantry.config import load_config
from opengonio.scan import texture
from opengonio.scan.geometry import intrinsics, light_in_object, object_to_camera
from opengonio.scan.plan import rings_plan

CFG = load_config().with_phase(9)                 # tilt and spin built: a scan plan exists
SCFG = CFG.for_scan()
R_MM = 30.0


def pattern(p):
    """A smooth known reflectance on the sphere, 0.2 to 0.8, from the direction of the surface point."""
    d = p / np.linalg.norm(p, axis=-1, keepdims=True)
    return 0.5 + 0.3 * np.sin(3 * np.arctan2(d[..., 1], d[..., 0])) * np.cos(2 * np.arccos(np.clip(d[..., 2], -1, 1)))


def sphere_obj(path, n_lat=24, n_lon=48):
    """A UV sphere as an OBJ file: longitude along u, latitude along v, the seam doubled so the UVs are continuous."""
    lines = []
    for i in range(n_lat + 1):
        th = math.pi * i / n_lat
        for j in range(n_lon + 1):
            ph = 2 * math.pi * j / n_lon
            lines.append(f"v {R_MM * math.sin(th) * math.cos(ph):.6f} {R_MM * math.sin(th) * math.sin(ph):.6f} {R_MM * math.cos(th):.6f}")
    for i in range(n_lat + 1):
        for j in range(n_lon + 1):
            lines.append(f"vt {j / n_lon:.6f} {1 - i / n_lat:.6f}")
    for i in range(n_lat):
        for j in range(n_lon):
            a, b = i * (n_lon + 1) + j + 1, i * (n_lon + 1) + j + 2
            c, d = a + n_lon + 1, b + n_lon + 1
            lines.append(f"f {a}/{a} {c}/{c} {d}/{d} {b}/{b}")                  # a quad: the loader must split it
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def views_and_camera(scale=0.08, every=2):
    K = intrinsics(SCFG, CFG.scan["camera_distance_mm"]).scaled(scale)
    poses = [sp.pose for sp in rings_plan(CFG)][::every]
    return K, poses, [object_to_camera(SCFG, pose) for pose in poses]


def render(K, R, t, light=None):
    """What a camera sees of the sphere: its pattern, unlit, or times the Lambert term of one distant light."""
    v, u = np.mgrid[0:K.height, 0:K.width]
    rays = np.stack([u + 0.0, v + 0.0, np.ones_like(u, float)], -1) @ np.linalg.inv(K.K).T @ R       # object frame
    c = -R.T @ t
    a, b, cc = (rays * rays).sum(-1), 2 * (rays @ c), c @ c - R_MM ** 2
    disc = b * b - 4 * a * cc
    hit = disc > 0
    s = (-b - np.sqrt(np.where(hit, disc, 0))) / (2 * a)
    p = c + s[..., None] * rays
    img = np.where(hit, pattern(p), 0.0)
    if light is not None:
        img = img * np.clip((p / R_MM) @ light, 0, None)
    return img


def srgb_to_linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def sphere_ply(path, n_lat=16, n_lon=32, shuffle=None):
    """The scan's own kind of mesh (hull_mesh.ply): points and triangles, no UVs."""
    from opengonio.render.mesh import Mesh, uv_sphere, write_ply_mesh
    m = uv_sphere(R_MM, n_lat, n_lon)
    idx = m.indices if shuffle is None else m.indices[np.random.default_rng(shuffle).permutation(len(m.indices))]
    write_ply_mesh(path, Mesh(m.positions, m.normals, idx, "sphere"))
    return path


def sample(pic, uv):
    """The way a renderer reads a texture: bilinear between texel centres, u to the right, v up."""
    s = pic.shape[0]
    x, y = uv[:, 0] * s - 0.5, (1 - uv[:, 1]) * s - 0.5
    x0, y0 = np.clip(np.floor(x).astype(int), 0, s - 2), np.clip(np.floor(y).astype(int), 0, s - 2)
    fx, fy = x - x0, y - y0
    return (pic[y0, x0] * (1 - fx) + pic[y0, x0 + 1] * fx) * (1 - fy) + (pic[y0 + 1, x0] * (1 - fx) + pic[y0 + 1, x0 + 1] * fx) * fy


def test_obj_is_read_with_its_uvs_and_quads_become_triangles(tmp_path):
    m = texture.load_obj(sphere_obj(tmp_path / "s.obj", 4, 8))
    assert m.pos.shape == (45, 3) and m.uv.shape == (45, 2)
    assert m.tri.shape == (64, 3) and m.tri_uv.shape == (64, 3)                      # 32 quads, two triangles each
    assert np.allclose(np.linalg.norm(m.pos, axis=1), R_MM, atol=1e-4)
    away = np.abs(m.pos[m.tri].mean(1)[:, 2]) < 0.9 * R_MM                           # not the pole caps
    assert np.allclose((m.nrm[m.tri_n[away, 0]] * m.pos[m.tri[away, 0]]).sum(1) / R_MM, 1.0, atol=0.02)   # smooth: along the radius
    with pytest.raises(ValueError, match="no UV"):
        (tmp_path / "bare.obj").write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="utf-8")
        texture.load_obj(tmp_path / "bare.obj")


def test_each_texel_knows_its_point_on_the_surface(tmp_path):
    (tmp_path / "t.obj").write_text("v 0 0 0\nv 10 0 0\nv 0 10 0\nvt 0 0\nvt 1 0\nvt 0 1\nf 1/1 2/2 3/3\n", encoding="utf-8")
    pts, nrm, inside = texture.texel_points(texture.load_obj(tmp_path / "t.obj"), 8)
    assert inside.sum() >= 24 and not inside[0, 7]                                 # the lower-left half of the square
    row, col = 6, 1                                                                 # texel centre u = 1.5/8, v = 1.5/8
    assert inside[row, col] and np.allclose(pts[row, col], [10 * 1.5 / 8, 10 * 1.5 / 8, 0.0], atol=1e-9)
    assert np.allclose(nrm[inside], [0, 0, 1])


def test_a_known_pattern_on_a_sphere_comes_back_within_5_percent(tmp_path):
    mesh = texture.load_obj(sphere_obj(tmp_path / "s.obj"))
    K, _, views = views_and_camera()
    tex = texture.bake(mesh, views, [render(K, R, t) for R, t in views], K.K, size=96)
    pts, _, inside = texture.texel_points(mesh, 96)
    seen = inside & (tex.weight > 0)
    assert seen.sum() > 0.6 * inside.sum()                                          # the underside faces the platter
    err = np.abs(tex.value[seen] - pattern(pts[seen])) / pattern(pts[seen])
    assert np.median(err) < 0.01 and np.percentile(err, 95) < 0.05, (np.median(err), np.percentile(err, 95))


def test_the_lamp_is_divided_out_when_its_direction_is_given(tmp_path):
    """Photos are reflectance times shading. With the lamp's direction per view the Lambert term is divided out, so a
    matte surface gives reflectance; without it the texture holds what the cameras saw, lighting included."""
    mesh = texture.load_obj(sphere_obj(tmp_path / "s.obj"))
    K, poses, views = views_and_camera()
    lights = [light_in_object(CFG, pose, pose["M4"], "white") for pose in poses]     # the white lamp, as the object sees it
    imgs = [render(K, R, t, l) for (R, t), l in zip(views, lights)]
    pts, _, inside = texture.texel_points(mesh, 96)
    lit = texture.bake(mesh, views, imgs, K.K, size=96, lights=lights)
    seen = inside & (lit.weight > 0)
    err = np.abs(lit.value[seen] - pattern(pts[seen])) / pattern(pts[seen])
    assert np.percentile(err, 95) < 0.05, np.percentile(err, 95)
    raw = texture.bake(mesh, views, imgs, K.K, size=96)
    both = seen & (raw.weight > 0)
    assert np.median(raw.value[both] / pattern(pts[both])) < 0.9                    # darker: the shading is still in it


def test_a_surface_behind_another_is_not_painted_with_the_front_one(tmp_path):
    """Two squares facing the camera, the small one 20 mm in front: the part of the back square it hides must stay
    unpainted from this view, not take the front square's colour."""
    quad = lambda z, h, k: [f"v {-h} {-h} {z}", f"v {h} {-h} {z}", f"v {h} {h} {z}", f"v {-h} {h} {z}"]
    obj = quad(0, 20, 0) + quad(20, 8, 4) + ["vt 0 0", "vt 0.5 0", "vt 0.5 1", "vt 0 1", "vt 0.5 0", "vt 1 0", "vt 1 1", "vt 0.5 1",
                                              "f 1/1 2/2 3/3 4/4", "f 5/5 6/6 7/7 8/8"]
    (tmp_path / "two.obj").write_text("\n".join(obj) + "\n", encoding="utf-8")
    mesh = texture.load_obj(tmp_path / "two.obj")
    K = np.array([[400.0, 0, 100], [0, 400.0, 100], [0, 0, 1]])
    R, t = np.diag([1.0, -1.0, -1.0]), np.array([0.0, 0.0, 200.0])                 # a camera on +z looking down at both
    img = np.full((200, 200), 0.2)
    uv, _ = texture.project(np.array([[-8.0, -8, 20], [8.0, 8, 20]]), K, R, t)
    x0, x1, y0, y1 = int(uv[:, 0].min()), int(uv[:, 0].max()), int(uv[:, 1].min()), int(uv[:, 1].max())
    img[y0:y1 + 1, x0:x1 + 1] = 0.9                                                 # the front square is bright
    tex = texture.bake(mesh, [(R, t)], [img], K, size=64)
    pts, _, inside = texture.texel_points(mesh, 64)
    back = inside & (np.abs(pts[..., 2]) < 1e-6)
    hidden = back & (np.abs(pts[..., 0]) < 5) & (np.abs(pts[..., 1]) < 5)           # well inside the shadow of the front square
    open_ = back & ((np.abs(pts[..., 0]) > 12) | (np.abs(pts[..., 1]) > 12))
    assert hidden.sum() > 5 and (tex.weight[hidden] == 0).all()
    assert (tex.weight[open_] > 0).all() and np.allclose(tex.value[open_], 0.2, atol=0.02)
    front = inside & (pts[..., 2] > 19) & (np.abs(pts[..., 0]) < 6) & (np.abs(pts[..., 1]) < 6)   # away from its edge,
    assert front.sum() > 50 and np.allclose(tex.value[front], 0.9, atol=0.02)                    # where pixels mix


def test_scan_texture_command_writes_the_picture_and_a_record(tmp_path):
    """`opengonio scan texture`: a scan folder (scan.json + images) and an OBJ in, albedo.png and texture.json out."""
    from opengonio.cli import main
    from opengonio.imageio import read_png, write_png
    from opengonio.scan.run import scan_meta
    K, poses, views = views_and_camera(scale=0.08, every=2)
    scan = tmp_path / "scan"
    (scan / "images").mkdir(parents=True)
    meta = scan_meta(CFG, poses, image_ext=".png")
    meta["intrinsics"] = K.__dict__
    (scan / "scan.json").write_text(json.dumps(meta), encoding="utf-8")
    for i, (R, t) in enumerate(views):
        write_png(scan / "images" / f"img_{i:04d}.png", np.round(255 * render(K, R, t)).astype(np.uint8))
    obj = sphere_obj(tmp_path / "s.obj")
    assert main(["scan", "texture", "--mesh", str(obj), "--size", "96", "--out", str(scan)]) == 0
    rec = json.loads((scan / "texture.json").read_text(encoding="utf-8"))
    assert rec["views_used"] == len(views) and rec["size"] == 96 and 0.6 < rec["coverage"] <= 1.0
    assert rec["lighting"] == "kept (average of what the cameras saw)"
    assert rec["encoding"] == "sRGB"                                                # what Blender, glTF and game engines expect of a colour texture
    png = read_png(scan / "albedo.png")
    assert png.shape[:2] == (96, 96)
    pts, _, inside = texture.texel_points(texture.load_obj(obj), 96)
    grey = png.mean(axis=2) if png.ndim == 3 else png
    back = srgb_to_linear(grey[inside] / 255.0)
    err = np.abs(back - pattern(pts[inside])) / pattern(pts[inside])
    assert np.median(err) < 0.03


def scan_folder(tmp_path, K, poses, views, images):
    from opengonio.imageio import write_png
    from opengonio.scan.run import scan_meta
    scan = tmp_path / "scan"
    (scan / "images").mkdir(parents=True)
    meta = scan_meta(CFG, poses, image_ext=".png")
    meta["intrinsics"] = K.__dict__
    (scan / "scan.json").write_text(json.dumps(meta), encoding="utf-8")
    for i, img in enumerate(images):
        write_png(scan / "images" / f"img_{i:04d}.png", np.round(255 * np.clip(img, 0, 1)).astype(np.uint8))
    return scan


def test_held_out_photos_measure_how_well_the_texture_predicts_a_new_view(tmp_path):
    """M36.2's check: bake without every 10th photo, then compare what the texture predicts for those views with
    the photos themselves."""
    K, poses, views = views_and_camera()
    obj = sphere_obj(tmp_path / "s.obj")
    scan = scan_folder(tmp_path, K, poses, views, [render(K, R, t) for R, t in views])
    rec = texture.bake_scan(CFG, obj, scan, size=96, holdout=10)
    assert rec["views_used"] == len(views) - len(rec["held_out"]) and len(rec["held_out"]) == math.ceil(len(views) / 10)
    assert rec["held_out_error"] < 0.02                                             # consistent photos: about 1 %
    wrong = [render(K, R, t) if i % 10 else 0.5 * render(K, R, t) for i, (R, t) in enumerate(views)]
    scan2 = scan_folder(tmp_path / "b", K, poses, views, wrong)                     # the held-out photos are half as bright
    # the texture predicts twice what those photos show: the difference equals the photo, so the measure is 1 (100 %)
    assert 0.9 < texture.bake_scan(CFG, obj, scan2, size=96, holdout=10)["held_out_error"] < 1.1


def test_a_mesh_in_another_frame_or_unit_is_reported_not_baked_silently(tmp_path):
    """The usual mistake: the OBJ left Blender in metres or with its axes turned. Next to the scan's own hull the
    mismatch shows in the bounding boxes; the record says so and how to export."""
    from opengonio.render.mesh import uv_sphere, write_ply_mesh
    K, poses, views = views_and_camera(every=6)
    scan = scan_folder(tmp_path, K, poses, views, [render(K, R, t) for R, t in views])
    write_ply_mesh(scan / "hull_mesh.ply", uv_sphere(R_MM, 12, 24))
    good = texture.bake_scan(CFG, sphere_obj(tmp_path / "s.obj"), scan, size=48)
    assert good["frame_check"].startswith("ok")
    text = (tmp_path / "s.obj").read_text(encoding="utf-8")
    metres = "\n".join(" ".join(["v"] + [f"{float(x) / 1000:.9f}" for x in ln.split()[1:]]) if ln.startswith("v ") else ln for ln in text.splitlines())
    (tmp_path / "m.obj").write_text(metres + "\n", encoding="utf-8")
    bad = texture.bake_scan(CFG, tmp_path / "m.obj", scan, size=48)
    assert bad["frame_check"].startswith("MISMATCH") and "millimetres" in bad["frame_check"] and "Up" in bad["frame_check"]
    # coverage does not show it: a 0.03 mm sphere at the centre is "seen" by every camera, and painted one colour


def test_a_coarse_patch_in_front_still_hides_what_is_behind_it(tmp_path):
    """The front square has only a few texels (a small corner of the texture), the back one many. Whether the back
    is hidden must not depend on how many texels the front one got."""
    quad = lambda z, h: [f"v {-h} {-h} {z}", f"v {h} {-h} {z}", f"v {h} {h} {z}", f"v {-h} {h} {z}"]
    obj = quad(0, 20) + quad(20, 8) + ["vt 0.1 0", "vt 1 0", "vt 1 1", "vt 0.1 1", "vt 0 0", "vt 0.08 0", "vt 0.08 0.08", "vt 0 0.08",
                                       "f 1/1 2/2 3/3 4/4", "f 5/5 6/6 7/7 8/8"]
    (tmp_path / "two.obj").write_text("\n".join(obj) + "\n", encoding="utf-8")
    mesh = texture.load_obj(tmp_path / "two.obj")
    K = np.array([[400.0, 0, 100], [0, 400.0, 100], [0, 0, 1]])
    R, t = np.diag([1.0, -1.0, -1.0]), np.array([0.0, 0.0, 200.0])
    img = np.full((200, 200), 0.2)
    uv, _ = texture.project(np.array([[-8.0, -8, 20], [8.0, 8, 20]]), K, R, t)
    x0, x1, y0, y1 = int(uv[:, 0].min()), int(uv[:, 0].max()), int(uv[:, 1].min()), int(uv[:, 1].max())
    img[y0:y1 + 1, x0:x1 + 1] = 0.9
    tex = texture.bake(mesh, [(R, t)], [img], K, size=64)
    pts, _, inside = texture.texel_points(mesh, 64)
    back = inside & (np.abs(pts[..., 2]) < 1e-6)
    hidden = back & (np.abs(pts[..., 0]) < 5) & (np.abs(pts[..., 1]) < 5)
    assert hidden.sum() > 20 and (tex.weight[hidden] == 0).all(), f"{int((tex.weight[hidden] > 0).sum())} of {int(hidden.sum())} hidden texels were painted"
    open_ = back & ((np.abs(pts[..., 0]) > 13) | (np.abs(pts[..., 1]) > 13))
    assert (tex.weight[open_] > 0).mean() > 0.95 and np.allclose(tex.value[open_ & (tex.weight > 0)], 0.2, atol=0.02)


def test_a_mesh_without_uvs_gets_its_own_patch_per_triangle(tmp_path):
    from opengonio.render.mesh import read_ply_mesh
    m = read_ply_mesh(sphere_ply(tmp_path / "s.ply"))
    mesh = texture.atlas(m.positions, m.indices, 512)
    assert len(mesh.tri) == len(m.indices) and mesh.uv.min() >= 0 and mesh.uv.max() <= 1
    pts, _, inside = texture.texel_points(mesh, 512)
    q = mesh.uv[mesh.tri_uv] * 512
    a, b = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
    area = 0.5 * np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    real = np.linalg.norm(np.cross(mesh.pos[mesh.tri[:, 1]] - mesh.pos[mesh.tri[:, 0]], mesh.pos[mesh.tri[:, 2]] - mesh.pos[mesh.tri[:, 0]]), axis=1) > 1e-9
    assert abs(inside.sum() - area[real].sum()) < 0.08 * area[real].sum()          # patches do not overlap: texels = area
    assert np.allclose(np.linalg.norm(pts[inside], axis=1), R_MM, rtol=0.03)        # and each texel lies on its triangle
    with pytest.raises(ValueError, match="--size"):                                 # 960 triangles do not fit 64 px
        texture.atlas(m.positions, m.indices, 64)


def test_a_renderer_reading_anywhere_in_a_triangle_gets_that_triangles_colour(tmp_path):
    """Triangles in shuffled order, so neighbours in the texture are far apart on the object: a renderer that blends
    the texels around a point at a triangle's edge must not pick up the colour of the patch next door."""
    from opengonio.render.mesh import read_ply_mesh
    m = read_ply_mesh(sphere_ply(tmp_path / "s.ply", shuffle=1))
    mesh = texture.atlas(m.positions, m.indices, 512)
    K, poses, views = views_and_camera()
    tex = texture.bake(mesh, views, [render(K, R, t) for R, t in views], K.K, size=512)
    pic = texture.fill(tex.value, tex.weight)
    rng = np.random.default_rng(0)
    k = rng.integers(0, len(mesh.tri), 6000)
    w = rng.dirichlet([0.35, 0.35, 0.35], 6000)                                     # most of them near an edge or a corner
    P = (w[:, :, None] * mesh.pos[mesh.tri[k]]).sum(1)
    uv = (w[:, :, None] * mesh.uv[mesh.tri_uv[k]]).sum(1)
    # the band every ring of cameras sees, without the pole, where the test pattern itself turns around a point
    band = (P[:, 2] > -0.5 * R_MM) & (P[:, 2] < 0.9 * R_MM)
    err = np.abs(sample(pic, uv[band]) - pattern(P[band])) / pattern(P[band])
    assert band.sum() > 2500 and np.percentile(err, 95) < 0.03 and err.max() < 0.06, (np.percentile(err, 95), err.max())


def test_the_scans_own_hull_is_textured_without_another_program(tmp_path):
    """No --mesh: the hull the scan made (hull_mesh.ply, no UVs) is unwrapped here and written as a textured OBJ and
    a textured .glb."""
    from opengonio.cli import main
    from opengonio.render.gltf import read_glb
    K, poses, views = views_and_camera()
    scan = scan_folder(tmp_path, K, poses, views, [render(K, R, t) for R, t in views])
    sphere_ply(scan / "hull_mesh.ply")
    assert main(["scan", "texture", "--size", "256", "--out", str(scan)]) == 0
    rec = json.loads((scan / "texture.json").read_text(encoding="utf-8"))
    assert rec["unwrap"].startswith("automatic") and rec["cell_px"] >= 8 and rec["frame_check"].startswith("ok")
    back = texture.load_obj(scan / "textured.obj")
    assert len(back.tri) == rec["triangles"] and (scan / "textured.obj").read_text(encoding="utf-8").startswith("# ")
    assert "mtllib textured.mtl" in (scan / "textured.obj").read_text(encoding="utf-8")
    assert "map_Kd albedo.png" in (scan / "textured.mtl").read_text(encoding="utf-8")
    doc, binary = read_glb(scan / "textured.glb")
    assert "TEXCOORD_0" in doc["meshes"][0]["primitives"][0]["attributes"]
    assert doc["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"]["index"] == 0
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    assert doc["images"][0]["mimeType"] == "image/png"
    assert binary[view["byteOffset"]:view["byteOffset"] + view["byteLength"]] == (scan / "albedo.png").read_bytes()
    # glTF counts v from the top of the picture: read the .glb's own UVs that way and the colours must be the pattern's
    from opengonio.imageio import read_png
    arr = lambda i, n: np.frombuffer(binary, "<f4", doc["accessors"][i]["count"] * n,                    # noqa: E731
                                     doc["bufferViews"][doc["accessors"][i]["bufferView"]]["byteOffset"]).reshape(-1, 3, n)
    mid, uv = arr(0, 3).mean(1), arr(3, 2).mean(1)
    pic = srgb_to_linear(read_png(scan / "albedo.png")[..., 0] / 255.0)
    band = (mid[:, 2] > -0.5 * R_MM) & (mid[:, 2] < 0.9 * R_MM)
    err = np.abs(sample(pic, np.stack([uv[band, 0], 1 - uv[band, 1]], 1)) - pattern(mid[band])) / pattern(mid[band])
    assert band.sum() > 500 and np.percentile(err, 95) < 0.05, np.percentile(err, 95)


def test_the_cameras_response_comes_from_the_calibration(tmp_path):
    """Photos from a camera with gamma 2.2 (M22.1 measured it): the texture must be built from linear values."""
    from opengonio.calibration import load_calibration
    from opengonio.cli import main
    from opengonio.imageio import read_png
    K, poses, views = views_and_camera()
    scan = scan_folder(tmp_path, K, poses, views, [render(K, R, t) ** (1 / 2.2) for R, t in views])
    obj = sphere_obj(tmp_path / "s.obj")
    cal = load_calibration(tmp_path / "cal.yaml")
    cal.data["gamma"] = 2.2
    cal.save(tmp_path / "cal.yaml")
    assert main(["--cal", str(tmp_path / "cal.yaml"), "scan", "texture", "--mesh", str(obj), "--size", "96", "--out", str(scan)]) == 0
    assert json.loads((scan / "texture.json").read_text(encoding="utf-8"))["gamma"] == 2.2
    pts, _, inside = texture.texel_points(texture.load_obj(obj), 96)
    png = read_png(scan / "albedo.png")
    grey = png.mean(axis=2) if png.ndim == 3 else png
    seen = inside & (pts[..., 2] > -0.5 * R_MM)
    err = np.abs(srgb_to_linear(grey[seen] / 255.0) - pattern(pts[seen])) / pattern(pts[seen])
    assert np.median(err) < 0.03


def test_photos_to_a_textured_hull_through_the_scans_own_steps(tmp_path):
    """Stages 12 and 13 in one line, on synthetic photos: silhouettes -> hull (`scan hull`) -> texture on that hull.
    The hull is only near the sphere (voxels, smoothing), so the photos do not agree exactly on its colour: that is
    the error a real scan has as well, and the numbers here are for this simulated sphere only."""
    from opengonio.imageio import read_png, write_png
    from opengonio.scan.process import hull
    K, poses, views = views_and_camera(scale=0.25)
    scan = scan_folder(tmp_path, K, poses, views, [render(K, R, t) for R, t in views])
    (scan / "background").mkdir()
    for i in range(len(views)):
        write_png(scan / "background" / f"img_{i:04d}.png", np.zeros((K.height, K.width), np.uint8))
    made = hull(CFG, scan, voxel_mm=1.5)
    rec = texture.bake_scan(CFG, None, scan, holdout=10)
    assert rec["triangles"] == made["triangles"] and rec["unwrap"].startswith("automatic") and rec["cell_px"] >= 8
    assert rec["frame_check"].startswith("ok") and rec["coverage"] > 0.6
    assert rec["held_out_error"] < 0.05, rec["held_out_error"]
    mesh = texture.load_obj(scan / "textured.obj")
    pic = srgb_to_linear(read_png(scan / "albedo.png")[..., 0] / 255.0)
    mid, uv = mesh.pos[mesh.tri].mean(1), mesh.uv[mesh.tri_uv].mean(1)             # the middle of every triangle
    band = (mid[:, 2] > -0.4 * R_MM) & (mid[:, 2] < 0.85 * R_MM)
    err = np.abs(sample(pic, uv[band]) - pattern(mid[band])) / pattern(mid[band])
    assert band.sum() > 2000 and np.median(err) < 0.02 and np.percentile(err, 95) < 0.08, (np.median(err), np.percentile(err, 95))


def test_photos_are_read_one_at_a_time(tmp_path):
    """A real scan is 144 photos of 12 megapixels: all of them in memory at once would be tens of gigabytes. Here: 72
    photos that would take 400 MB together; the bake must stay well under that."""
    import tracemalloc
    K, poses, views = views_and_camera(scale=0.25)
    scan = scan_folder(tmp_path, K, poses, views, [render(K, R, t) for R, t in views])
    together = len(views) * K.width * K.height * 8
    tracemalloc.start()
    texture.bake_scan(CFG, sphere_obj(tmp_path / "s.obj"), scan, size=128)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert together > 400e6 and peak < 0.4 * together, f"peak {peak / 1e6:.0f} MB, all photos together {together / 1e6:.0f} MB"


def test_a_binary_ply_is_read_like_an_ascii_one(tmp_path):
    """Photogrammetry programs write binary PLY (M35.1: `dense/meshed-poisson.ply`), often with a colour per point.
    Layout here: the usual one (little-endian; x y z float, red green blue uchar; faces as uchar count + int indices).
    No file from COLMAP itself was at hand to test with."""
    import struct
    from opengonio.render.mesh import read_ply_mesh, uv_sphere
    m = uv_sphere(R_MM, 8, 16)
    head = ("ply\nformat binary_little_endian 1.0\ncomment made by a test\n"
            f"element vertex {len(m.positions)}\nproperty float x\nproperty float y\nproperty float z\n"
            "property uchar red\nproperty uchar green\nproperty uchar blue\n"
            f"element face {len(m.indices)}\nproperty list uchar int vertex_indices\nend_header\n")
    body = b"".join(struct.pack("<3f3B", *p, 10, 20, 30) for p in m.positions)
    body += b"".join(struct.pack("<B3i", 3, *t) for t in m.indices)
    (tmp_path / "b.ply").write_bytes(head.encode("ascii") + body)
    back = read_ply_mesh(tmp_path / "b.ply")
    assert np.allclose(back.positions, m.positions, atol=1e-4) and (back.indices == m.indices).all()
    from opengonio.render.mesh import vertex_normals
    assert np.allclose(back.normals, vertex_normals(back.positions, back.indices))  # none in the file: worked out from the faces
    mesh, size, unwrapped = texture.read_mesh(tmp_path / "b.ply")
    assert unwrapped and len(mesh.tri) == len(m.indices) and size >= 256
    quads = head.replace(f"element face {len(m.indices)}", "element face 1").encode("ascii") + body[:len(m.positions) * 15] + struct.pack("<B4i", 4, 0, 1, 2, 3)
    (tmp_path / "q.ply").write_bytes(quads)
    with pytest.raises(ValueError, match="triangles"):
        read_ply_mesh(tmp_path / "q.ply")


def test_the_texture_size_follows_the_mesh_and_stops_where_memory_would_not():
    assert texture.auto_size(960) == 256                        # small meshes: never under 256 px
    assert texture.auto_size(14_576) == 1024                    # the simulated hull above
    assert texture.auto_size(76_832) == 2048                    # a 40 mm cube at 0.5 mm voxels
    assert texture.auto_size(500_000) == 4096                   # 8 px cells still hold a triangle
    with pytest.raises(ValueError, match="Decimate"):           # beyond that: say how to get there, do not fill the memory
        texture.auto_size(600_000)


def test_a_fit_gives_the_glb_its_roughness_and_a_missing_one_stops_before_the_bake(tmp_path, capsys):
    from opengonio.cli import main
    from opengonio.render.gltf import read_glb
    K, poses, views = views_and_camera(every=6)
    scan = scan_folder(tmp_path, K, poses, views, [render(K, R, t) for R, t in views])
    sphere_ply(scan / "hull_mesh.ply")
    assert main(["scan", "texture", "--out", str(scan), "--fit", str(tmp_path / "nowhere")]) == 1
    assert "fit.json" in capsys.readouterr().out and not (scan / "albedo.png").exists()
    run = tmp_path / "swatch"
    run.mkdir()
    (run / "fit.json").write_text(json.dumps({"base_color": 0.4, "roughness": 0.31, "metallic": 0.0}), encoding="utf-8")
    assert main(["scan", "texture", "--out", str(scan), "--fit", str(run)]) == 0
    pbr = read_glb(scan / "textured.glb")[0]["materials"][0]["pbrMetallicRoughness"]
    assert pbr["roughnessFactor"] == pytest.approx(0.31) and pbr["baseColorFactor"][:3] == [1.0, 1.0, 1.0]   # the colour is the picture's
    assert "swatch" in json.loads((scan / "texture.json").read_text(encoding="utf-8"))["material"]


def test_the_websites_viewer_reads_the_picture_and_writes_it_back(tmp_path):
    """render.html opens `textured.glb`: the loader in docs/og/render-gl.js must find the UVs and the picture, and
    'Save .glb' must not drop them. (File handling only, run in Node; the drawing was checked in a browser by hand.)"""
    import shutil
    import subprocess
    from pathlib import Path
    from opengonio.render.gltf import read_glb
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node not installed")
    K, poses, views = views_and_camera(every=6)
    scan = scan_folder(tmp_path, K, poses, views, [render(K, R, t) for R, t in views])
    sphere_ply(scan / "hull_mesh.ply")
    texture.bake_scan(CFG, None, scan, size=256)
    js = (Path(__file__).resolve().parents[2] / "docs" / "og" / "render-gl.js").read_text(encoding="utf-8")
    code = "globalThis.window = globalThis;\n" + js + """
const fs = require("fs"), R = window.OGRender;
const b = fs.readFileSync(process.argv[2]), buf = b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength);
const r = R.parseGLB(buf), m = r.mesh;
const again = R.glb(m, r.material);
fs.writeFileSync(process.argv[3], again);
console.log(JSON.stringify({ vertices: m.positions.length / 3, uvs: m.uvs ? m.uvs.length : 0, picture: m.picture ? m.picture.bytes.length : 0,
  mime: m.picture && m.picture.mime, base: r.material.base, uv0: m.uvs ? [m.uvs[0], m.uvs[1]] : null }));
"""
    out = subprocess.run([node, "-", str(scan / "textured.glb"), str(tmp_path / "again.glb")], input=code, capture_output=True,
                         text=True, timeout=120, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-800:]
    got = json.loads(out.stdout)
    png = (scan / "albedo.png").read_bytes()
    assert got["uvs"] == 2 * got["vertices"] and got["picture"] == len(png) and got["mime"] == "image/png" and got["base"] == [1, 1, 1]
    doc, binary = read_glb(tmp_path / "again.glb")
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    assert binary[view["byteOffset"]:view["byteOffset"] + view["byteLength"]] == png
    assert doc["meshes"][0]["primitives"][0]["attributes"]["TEXCOORD_0"] == 3
    assert doc["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"] == {"index": 0}
