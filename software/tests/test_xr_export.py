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
