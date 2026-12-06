"""Engine-neutral trainer export: the scene equals machine.yaml and the kinematics, the lobe equals the fit model."""
import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

from opengonio import fit, xr_export
from opengonio.cli import main
from opengonio.gantry.config import load_config
from opengonio.gantry.kinematics import brdf_coords
from opengonio.render.gltf import mesh_from_glb, read_glb
from opengonio.render.material import Material

ROOT = Path(__file__).resolve().parents[2]
MAT = Material.sim("plastic")


def test_scene_equals_the_machine_config():
    cfg = load_config()
    sc = xr_export.scene(cfg, MAT, {"M4": 60, "M3": 30})
    assert sc["schema"] == "opengonio.xr-scene/1"
    for k, a in cfg.axes.items():
        assert sc["axes"][k]["range_deg"] == [a.min_deg, a.max_deg]
    assert sc["camera"]["position"] == [cfg.camera_distance_mm, 0, 0]
    assert sc["alignment"]["separation_mm"] == cfg.camera_distance_mm
    assert np.linalg.norm(sc["lamp"]["position"]) == pytest.approx(cfg.light_distance_mm)
    assert sc["angles"] == {"theta_i_deg": 30.0, "theta_r_deg": 30.0}


@pytest.mark.parametrize("pose", [{"M4": 60, "M3": 30}, {"M4": 120, "M3": 40, "M2": 20, "M1": 35}, {"M4": 200, "M3": 100, "M2": -30}])
def test_angles_equal_the_kinematics(pose):
    cfg = load_config()
    sc = xr_export.scene(cfg, MAT, pose)
    full = {**cfg.default_pose(), **pose}
    ang = brdf_coords(cfg, full)
    assert sc["angles"]["theta_i_deg"] == pytest.approx(ang.theta_i, abs=1e-3)
    assert sc["angles"]["theta_r_deg"] == pytest.approx(ang.theta_r, abs=1e-3)


def test_conversions_have_the_right_handedness():
    det = {k: round(float(np.linalg.det(np.array(v["axes"])))) for k, v in xr_export.CONVERSIONS.items()}
    assert det == {"gltf": 1, "unity": -1, "unreal": -1}                 # left-handed engines mirror once
    up = {k: (np.array(v["axes"]) @ [0, 0, 1]).tolist() for k, v in xr_export.CONVERSIONS.items()}
    assert up == {"gltf": [0, 1, 0], "unity": [0, 1, 0], "unreal": [0, 0, 1]}


def test_lobe_mesh_is_the_fit_model():
    pose = {"M4": 60.0, "M3": 30.0, "M2": 0.0, "M1": 0.0}
    m = xr_export.lobe_mesh(pose, MAT, radius_mm=100.0)
    r = np.linalg.norm(m.positions, axis=1)
    assert r.max() == pytest.approx(100.0)
    peak = m.positions[r.argmax()] / r.max()
    n, l = xr_export.sample_frame(pose)[:, 2], xr_export.lamp_direction(pose)
    mirror = 2 * (n @ l) * n - l
    assert math.degrees(math.acos(float(peak @ mirror))) < 8.0           # the peak sits near the mirror direction
    assert (m.positions @ n).min() > -1e-6                                # nothing below the surface
    base = float(np.mean(MAT.base_color))                                  # one vertex, by hand
    tbn = xr_export.sample_frame(pose)
    i = len(r) // 3
    wo = tbn.T @ (m.positions[i] / r[i])
    wi = tbn.T @ l
    grid = [fit.ggx(wi, np.array([math.sin(t) * math.cos(p), math.sin(t) * math.sin(p), math.cos(t)]), base, MAT.roughness, MAT.metallic) * math.cos(t)
            for t in np.linspace(0, math.radians(89), 30) for p in np.linspace(0, 2 * math.pi, 96, endpoint=False)]
    want = 100.0 * math.sqrt(float(fit.ggx(wi, wo, base, MAT.roughness, MAT.metallic)) * wo[2] / max(map(float, grid)))
    assert r[i] == pytest.approx(want, rel=1e-6)


def test_command_writes_a_bundle_engines_can_read(tmp_path, capsys):
    assert main(["xr", "export", "M4=60", "M3=30", "--out", str(tmp_path / "b")]) == 0
    out = json.loads(capsys.readouterr().out)
    sc = json.loads((tmp_path / "b" / "scene.json").read_text(encoding="utf-8"))
    assert sc["pose"]["M4"] == 60 and sc["material"]["engines"]
    mesh, _ = mesh_from_glb(tmp_path / "b" / "lobe.glb")
    assert mesh.triangles == out["triangles"] > 1000
    assert read_glb(tmp_path / "b" / "lobe.glb")[0]["asset"]["version"] == "2.0"


def test_lessons_match_the_web_trainer():
    js = (ROOT / "docs/og/xr.js").read_text(encoding="utf-8")
    block = js[js.index("const LESSONS = ["):js.index("];", js.index("const LESSONS = ["))]
    assert re.findall(r'id: "(\w+)"', block) == xr_export.LESSONS


def test_bundle_carries_the_material_gallery_as_one_glb_per_material(tmp_path):
    """Lesson 6 for other engines: each gallery material on a ball, as a file every engine imports with the material set."""
    from opengonio.render.gallery import GALLERY
    assert main(["xr", "export", "--out", str(tmp_path / "b")]) == 0
    sc = json.loads((tmp_path / "b" / "scene.json").read_text(encoding="utf-8"))
    assert [g["id"] for g in sc["gallery"]] == [m["id"] for m in GALLERY]
    gold = next(g for g in sc["gallery"] if g["id"] == "gold")
    assert gold["file"] == "materials/gold.glb" and "Unity (URP Lit, C#)" in gold["snippets"] and gold["roughness_source"].startswith("example")
    doc, _ = read_glb(tmp_path / "b" / gold["file"])
    assert doc["materials"][0]["pbrMetallicRoughness"] == {"baseColorFactor": [1.0, 0.766, 0.336, 1.0], "metallicFactor": 1.0, "roughnessFactor": 0.25}
    assert len(list((tmp_path / "b" / "materials").glob("*.glb"))) == len(GALLERY)


def test_a_fitted_material_is_exported_as_a_gallery_ball_too(tmp_path):
    from opengonio.gantry.config import load_config
    from opengonio.render.gallery import GALLERY
    from opengonio.render.material import Material
    m = Material.from_fit({"base_color": 0.21, "roughness": 0.31, "metallic": 0.0})
    xr_export.export(tmp_path / "b", load_config(), m)
    sc = json.loads((tmp_path / "b" / "scene.json").read_text(encoding="utf-8"))
    assert len(sc["gallery"]) == len(GALLERY) + 1 and sc["gallery"][-1]["id"] == "fit" and sc["gallery"][-1]["file"] == "materials/fit.glb"
    assert sc["gallery"][-1]["roughness"] == 0.31 and "fit" in sc["gallery"][-1]["roughness_source"]
    doc, _ = read_glb(tmp_path / "b" / "materials" / "fit.glb")
    assert doc["materials"][0]["pbrMetallicRoughness"]["roughnessFactor"] == 0.31
    xr_export.export(tmp_path / "c", load_config(), Material.sim("plastic"))            # not a fit: the examples only
    assert len(json.loads((tmp_path / "c" / "scene.json").read_text(encoding="utf-8"))["gallery"]) == len(GALLERY)


def test_bundle_carries_the_models_with_one_material_per_part(tmp_path):
    """Lesson 7 for other engines: car and robot as .glb, each part its own material slot, set to the default."""
    from opengonio.render.gallery import GALLERY
    from opengonio.render.props import PROPS
    assert main(["xr", "export", "--out", str(tmp_path / "b")]) == 0
    sc = json.loads((tmp_path / "b" / "scene.json").read_text(encoding="utf-8"))
    assert [p["id"] for p in sc["props"]] == ["car", "robot"] and sc["props"][0]["file"] == "props/car.glb"
    doc, _ = read_glb(tmp_path / "b" / "props" / "car.glb")
    car = PROPS[0]
    prims = doc["meshes"][0]["primitives"]
    assert len(prims) == len(car["parts"]) == len(doc["materials"]) and [p["material"] for p in prims] == list(range(len(prims)))
    by = {m["id"]: m for m in GALLERY}
    for mat, part in zip(doc["materials"], car["parts"]):
        g = by[part["default"]]
        assert mat["name"] == f"{part['id']} ({part['default']})"
        assert mat["pbrMetallicRoughness"]["roughnessFactor"] == g["roughness"] and mat["pbrMetallicRoughness"]["metallicFactor"] == g["metallic"]
    assert doc["nodes"][0]["scale"] == [0.001] * 3 and doc["asset"]["version"] == "2.0"
