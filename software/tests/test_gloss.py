"""Gloss that varies over a scanned surface (opengonio/scan/gloss.py): one roughness per texel, where the photos show a highlight.

A turntable scan shows every point of the object under many angles between its normal and the half-way direction of
lamp and camera. A glossy point is bright only when the two line up; how fast that brightness falls off is its
roughness. Points whose highlight the photos never caught get no value of their own.
"""
import json

import numpy as np
import pytest

from opengonio.scan import gloss


def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def _scan(normals, alpha, strength, views=72, noise=0.0, seed=1, lamp_el=40.0, cam_el=20.0):
    """Signal of every point in every photo of a turntable scan: lamp and camera turn about z in the object's frame."""
    rng = np.random.default_rng(seed)
    acc = gloss.Accum(len(normals))
    for k in range(views):
        az = 2 * np.pi * k / views
        cam = _unit([np.cos(az) * np.cos(np.radians(cam_el)), np.sin(az) * np.cos(np.radians(cam_el)), np.sin(np.radians(cam_el))])
        lamp = _unit([np.cos(az + 0.5) * np.cos(np.radians(lamp_el)), np.sin(az + 0.5) * np.cos(np.radians(lamp_el)), np.sin(np.radians(lamp_el))])
        ci, co = normals @ lamp, normals @ cam
        seen = np.flatnonzero((ci > 0.1) & (co > 0.2))
        v = 0.3 * ci[seen] + strength[seen] * gloss.lobe(normals[seen], np.broadcast_to(cam, (len(seen), 3)), lamp, alpha[seen])
        acc.add(seen, v * (1 + noise * rng.standard_normal(len(seen))), normals[seen], np.broadcast_to(cam, (len(seen), 3)), lamp)
    return acc


def _band(n, seed=0):
    """Normals that the half-way direction sweeps across during the scan (elevation near 30 degrees)."""
    rng = np.random.default_rng(seed)
    az, el = rng.uniform(0, 2 * np.pi, n), np.radians(rng.uniform(24, 36, n))
    return np.stack([np.cos(az) * np.cos(el), np.sin(az) * np.cos(el), np.sin(el)], 1)


def test_two_finishes_on_one_object_get_their_own_roughness():
    n = _band(400)
    alpha = np.where(np.arange(400) % 2 == 0, 0.4, 0.6)
    res = _scan(n, alpha, np.full(400, 1.0), noise=0.01).solve()
    ok = res.evidence
    assert ok.mean() > 0.9
    step = np.diff(gloss.ALPHAS).max()
    assert np.abs(res.roughness[ok] - alpha[ok]).max() <= step + 1e-9                      # within one step of the search grid
    assert abs(np.median(res.roughness[ok & (alpha == 0.4)]) - 0.4) < 0.03 and abs(np.median(res.roughness[ok & (alpha == 0.6)]) - 0.6) < 0.03


def test_a_matte_point_and_a_point_whose_highlight_was_never_seen_get_no_value():
    n = _band(200)
    matte = _scan(n, np.full(200, 0.4), np.zeros(200), noise=0.01).solve()
    assert matte.evidence.mean() < 0.02                                                     # no highlight: nothing to measure a roughness from
    up = np.tile([[0.0, 0.0, 1.0]], (50, 1))                                               # facing straight up: 60 degrees from the half-way direction all scan long
    away = _scan(up, np.full(50, 0.4), np.full(50, 1.0)).solve()
    assert not away.evidence.any() and np.isnan(away.roughness).all()


def test_too_few_photos_is_not_evidence():
    n = _band(100)
    assert not _scan(n, np.full(100, 0.4), np.full(100, 1.0), views=6).solve().evidence.any()


def test_the_map_is_written_as_a_gltf_roughness_picture_with_the_measured_part_marked():
    res = gloss.Result(roughness=np.array([0.25, np.nan, 0.5]), evidence=np.array([True, False, True]), strength=np.zeros(3), views=np.array([40, 3, 40]))
    paint = np.zeros((2, 2), bool)
    paint[0, 0] = paint[0, 1] = paint[1, 0] = True
    pic, info = gloss.picture(res, paint, fallback=0.3)
    assert pic.shape == (2, 2, 3) and pic.dtype == np.uint8
    assert pic[0, 0].tolist() == [255, round(0.25 * 255), 255]          # R: measured here; G: roughness (glTF); B: metallic factor passes through
    assert pic[0, 1].tolist() == [0, round(0.3 * 255), 255]              # not measured: the fallback, and marked so
    assert pic[1, 1].tolist() == [0, round(0.3 * 255), 255]              # outside every patch: the fallback too
    assert info == {"measured_pct": pytest.approx(66.7, abs=0.1), "fallback": 0.3, "median": 0.375, "low": 0.25, "high": 0.5,
                    "resolution_limit": gloss.ALPHAS[0]}
    assert json.dumps(info)


# ---- through the bake: photos of a sphere with two finishes -> roughness.png in the .glb --------------------------

def _glossy_scan(tmp_path, strength=1.0, poses=None):
    import test_texture as tt
    from opengonio.scan.geometry import light_in_object, object_to_camera
    K, base, views = tt.views_and_camera(scale=0.08, every=1)
    poses = base if poses is None else poses
    views = views if poses is base else [object_to_camera(tt.SCFG, pose) for pose in poses]
    lamps = [light_in_object(tt.CFG, pose, float(pose.get("M4", tt.CFG.scan["lamp_m4_deg"])), "white") for pose in poses]
    images = []
    for (R, t), lamp in zip(views, lamps):
        v, u = np.mgrid[0:K.height, 0:K.width]
        rays = np.stack([u + 0.0, v + 0.0, np.ones_like(u, float)], -1) @ np.linalg.inv(K.K).T @ R
        c = -R.T @ t
        a, b, cc = (rays * rays).sum(-1), 2 * (rays @ c), c @ c - tt.R_MM ** 2
        disc = b * b - 4 * a * cc
        hit = disc > 0
        s = (-b - np.sqrt(np.where(hit, disc, 0))) / (2 * a)
        p = (c + s[..., None] * rays)[hit]
        n = p / tt.R_MM
        view = _unit(c - p)
        rough = np.where(n[:, 0] > 0, 0.4, 0.6)                                           # one side glossier than the other
        img = np.zeros(hit.shape)
        img[hit] = 0.25 * np.clip(n @ lamp, 0, None) + 0.05 * strength * gloss.lobe(n, view, lamp, rough)
        images.append(img)
    return tt, tt.scan_folder(tmp_path, K, poses, views, images)


def test_scan_texture_with_gloss_writes_a_roughness_map_that_tells_the_two_finishes_apart(tmp_path):
    from opengonio.imageio import read_png
    from opengonio.render.gltf import read_glb
    from opengonio.scan import texture
    tt, scan = _glossy_scan(tmp_path)
    obj = tt.sphere_obj(tmp_path / "s.obj")
    rec = texture.bake_scan(tt.CFG, obj, scan, size=128, gloss=True)
    g = rec["gloss"]
    assert g["measured_pct"] > 5 and g["low"] >= gloss.ALPHAS[0] and "roughness.png" in rec["files"]
    pic = np.asarray(read_png(scan / "roughness.png"))
    mesh, _, _ = texture.read_mesh(obj, 128)
    pts, _, _ = texture.texel_points(mesh, 128)
    measured = pic[..., 0] == 255
    upper, lower = measured & (pts[..., 0] > 4), measured & (pts[..., 0] < -4)
    assert upper.sum() > 50 and lower.sum() > 50
    assert not (measured & (pts[..., 2] < -0.5 * tt.R_MM)).any()                        # lamp and camera are above: no highlight underneath
    assert abs(np.median(pic[upper, 1]) / 255 - 0.4) <= 0.06 and abs(np.median(pic[lower, 1]) / 255 - 0.6) <= 0.06
    doc, _ = read_glb(scan / "textured.glb")
    pbr = doc["materials"][0]["pbrMetallicRoughness"]
    assert pbr["metallicRoughnessTexture"] == {"index": 1} and pbr["roughnessFactor"] == 1.0 and len(doc["images"]) == 2
    held = texture.bake_scan(tt.CFG, obj, scan, size=128, gloss=True, holdout=8)["gloss"]["held_out_error"]
    assert held["with_highlights"] < 0.5 * held["matte_only"]                            # photos the fit never saw: predicted far better with the highlights
    plain = texture.bake_scan(tt.CFG, obj, scan, size=128)                               # without the flag: as before
    assert "gloss" not in plain and "metallicRoughnessTexture" not in read_glb(scan / "textured.glb")[0]["materials"][0]["pbrMetallicRoughness"]


def test_a_matte_object_gets_no_map_values_and_the_record_says_so(tmp_path):
    from opengonio.scan import texture
    tt, scan = _glossy_scan(tmp_path, strength=0.0)
    rec = texture.bake_scan(tt.CFG, tt.sphere_obj(tmp_path / "s.obj"), scan, size=96, gloss=True)
    assert rec["gloss"]["measured_pct"] < 1 and rec["gloss"]["median"] is None and "no highlight" in rec["gloss"]["note"]
