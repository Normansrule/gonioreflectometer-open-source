"""Engine-neutral export of what the AR / VR trainer shows, for headsets and engines other than the web page.

    opengonio xr export --out xr_bundle            # scene.json + lobe.glb

scene.json (schema "opengonio.xr-scene/1"): the machine's frame, zero point, camera, lamp circle, every axis with
its travel limits, the pose, the material, the lessons and the two alignment points, in millimetres, plus the
axis conversions to glTF, Unity and Unreal. lobe.glb: the BRDF lobe for that pose as a glTF 2.0 mesh.
Everything comes from machine.yaml and the fit model. Status: the files are checked by tests; no loader for
Unity, Unreal, Godot or visionOS has been written or run (wiki: XR training).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from . import fit
from .gantry.config import Machine
from .render import props
from .render.gltf import glb_parts, write_glb
from .render.gallery import fit_entry, page_data
from .render.material import Material
from .render.mesh import Mesh, uv_sphere, vertex_normals

SCHEMA = "opengonio.xr-scene/1"
LESSONS = ["arcs", "incident", "reflect", "lobe", "scan", "materials", "apply", "hold"]           # ids of docs/og/xr.js LESSONS (test_xr_export)
# Machine frame: right-handed, +Z up, +X toward the camera, origin at the zero point, millimetres.
# Each row gives the target engine's (x, y, z) as a combination of the machine's, then the unit scale.
CONVERSIONS = {
    "gltf": {"axes": [[1, 0, 0], [0, 0, 1], [0, -1, 0]], "scale": 0.001, "note": "right-handed, +Y up, metres (WebXR, three.js, Godot, visionOS RealityKit)"},
    "unity": {"axes": [[1, 0, 0], [0, 0, 1], [0, 1, 0]], "scale": 0.001, "note": "left-handed, +Y up, metres (Unity: MRTK, Meta XR SDK)"},
    "unreal": {"axes": [[1, 0, 0], [0, -1, 0], [0, 0, 1]], "scale": 0.1, "note": "left-handed, +Z up, centimetres (Unreal)"},
}


def sample_frame(pose: dict) -> np.ndarray:
    """Columns t, b, n of the sample for a pose: R = Rz(M3) Ry(-M2) Rx(M1); n = R x, t = R y, b = R z."""
    a3, a2, a1 = (math.radians(pose.get(k, 0.0)) for k in ("M3", "M2", "M1"))
    rz = np.array([[math.cos(a3), -math.sin(a3), 0], [math.sin(a3), math.cos(a3), 0], [0, 0, 1]])
    ry = np.array([[math.cos(-a2), 0, math.sin(-a2)], [0, 1, 0], [-math.sin(-a2), 0, math.cos(-a2)]])
    rx = np.array([[1, 0, 0], [0, math.cos(a1), -math.sin(a1)], [0, math.sin(a1), math.cos(a1)]])
    r = rz @ ry @ rx
    return np.stack([r[:, 1], r[:, 2], r[:, 0]], axis=1)


def lamp_direction(pose: dict, elevation_deg: float = 0.0) -> np.ndarray:
    a, e = math.radians(pose.get("M4", 90.0)), math.radians(elevation_deg)
    return np.array([math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)])


def lobe_mesh(pose: dict, material: Material, radius_mm: float = 120.0, n_theta: int = 30, n_phi: int = 96) -> Mesh:
    """The BRDF lobe over the sample for the lamp where the pose puts it: radius = radius_mm * sqrt(f cos(theta_r) / max),
    the same square-root scale as the trainer. Origin: the zero point."""
    tbn = sample_frame(pose)
    wi = tbn.T @ lamp_direction(pose)
    th = np.linspace(0.0, math.radians(89.0), n_theta)
    ph = np.linspace(0.0, 2 * math.pi, n_phi, endpoint=False)
    T, Ph = np.meshgrid(th, ph, indexing="ij")
    wo = np.stack([np.sin(T) * np.cos(Ph), np.sin(T) * np.sin(Ph), np.cos(T)], axis=-1)
    base = float(np.mean(material.base_color))
    val = fit.ggx(np.broadcast_to(wi, wo.shape), wo, base, material.roughness, material.metallic) * wo[..., 2]
    r = radius_mm * np.sqrt(val / val.max()) if val.max() > 0 else np.zeros_like(val)
    pos = (wo * r[..., None]).reshape(-1, 3) @ tbn.T
    idx = []
    for i in range(n_theta - 1):
        for j in range(n_phi):
            a, b = i * n_phi + j, i * n_phi + (j + 1) % n_phi
            c, d = a + n_phi, b + n_phi
            idx += [[a, c, b], [b, c, d]]
    idx = np.array(idx, dtype=np.int64)
    return Mesh(pos, vertex_normals(pos, idx), idx, name="brdf_lobe")


def scene(cfg: Machine, material: Material, pose: dict | None = None) -> dict:
    pose = {**cfg.default_pose(), **(pose or {})}
    d = cfg.camera_distance_mm
    axes = {
        "M4": {"name": cfg.axes["M4"].name, "carries": "lamp", "centre": [0, 0, 0], "axis": [0, 0, 1], "radius_mm": cfg.light_distance_mm},
        "M3": {"name": cfg.axes["M3"].name, "carries": "sample table", "centre": [0, 0, 0], "axis": [0, 0, 1], "radius_mm": 0.6 * cfg.ring_radius_mm},
        "M2": {"name": cfg.axes["M2"].name, "carries": "sample tilt", "centre": [0, 0, 0], "axis": "horizontal, turns with M3: (sin M3, -cos M3, 0)", "radius_mm": 0.45 * cfg.ring_radius_mm},
        "M1": {"name": cfg.axes["M1"].name, "carries": "sample spin", "centre": [0, 0, 0], "axis": "the sample normal", "radius_mm": 0.3 * cfg.ring_radius_mm},
    }
    for k, a in axes.items():
        a["range_deg"] = [cfg.axes[k].min_deg, cfg.axes[k].max_deg]
        a["home_deg"] = cfg.axes[k].home_deg
        a["zero_direction"] = "+X (toward the camera)"
    n = sample_frame(pose)[:, 2]
    l = lamp_direction(pose)                                                                   # noqa: E741
    return {
        "schema": SCHEMA, "machine": cfg.name, "units": "mm, degrees",
        "frame": "right-handed, +Z up, +X toward the camera, origin = zero point (centre of the sample surface)",
        "conversions": CONVERSIONS,
        "zero_point": [0, 0, 0],
        "camera": {"position": [d * math.cos(math.radians(cfg.camera_elevation_deg)), 0, d * math.sin(math.radians(cfg.camera_elevation_deg))], "looks_at": [0, 0, 0], "fixed": True},
        "lamp": {"distance_mm": cfg.light_distance_mm, "position": (l * cfg.light_distance_mm).round(4).tolist(), "keep_out_deg": cfg.min_phase_angle_deg},
        "axes": axes,
        "axis_radius_note": "M4's radius is the lamp's real distance; the M3, M2 and M1 radii are drawing sizes for their arcs, not parts",
        "pose": pose,
        "sample_normal": n.round(6).tolist(),
        "angles": {"theta_i_deg": round(math.degrees(math.acos(max(-1.0, min(1.0, float(n @ l))))), 4),
                   "theta_r_deg": round(math.degrees(math.acos(max(-1.0, min(1.0, float(n[0]))))), 4)},
        "material": {"name": material.name, "base_color": list(map(float, material.base_color)), "roughness": float(material.roughness),
                     "metallic": float(material.metallic), "source": material.source, "model": "Lambert + GGX, F0 dielectric 0.04 (fit.py ggx)",
                     "engines": material.engines()},
        "lobe": {"file": "lobe.glb", "radius": "radius_mm * sqrt(f cos(theta_r) / max)", "origin": "zero point"},
        "alignment": {"method": "two points", "points": {"zero_point": [0, 0, 0], "camera_lens": [d, 0, 0]}, "separation_mm": d,
                      "yaw": "atan2 of the horizontal direction from the first touch to the second gives +X; +Z is up"},
        "lessons": LESSONS,
        "gallery": [{**g, "file": f"materials/{g['id']}.glb"}                              # lesson 6: one ball per material,
                    for g in page_data([fit_entry(material)] if material.source.startswith("fit") else None)],   # and the fit, if this is one
        "props": [{"id": p["id"], "name": p["name"], "about": p["about"], "file": f"props/{p['id']}.glb", "units": "mm, +z up, +x forward, origin on the ground",
                   "parts": [{"id": q["id"], "name": q["name"], "default": q["default"]} for q in p["parts"]]} for p in props.PROPS],   # lesson 7
        "props_note": "simple original shapes, not game assets; each part is one material slot, set to its default gallery material",
        "gallery_note": "base colours linear; roughness of non-simulated materials is an example value, not a measurement; "
                        "engine snippets are written from the engines' documentation and have not been run in them",
        "status": "generated from machine.yaml; not validated on any headset",
    }


def export(out: str | Path, cfg: Machine, material: Material, pose: dict | None = None) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    sc = scene(cfg, material, pose)
    (out / "scene.json").write_text(json.dumps(sc, indent=1), encoding="utf-8")
    mesh = lobe_mesh(sc["pose"], material)
    write_glb(out / "lobe.glb", mesh, material, extras={"opengonio": {"schema": SCHEMA, "pose": sc["pose"]}})
    (out / "materials").mkdir(exist_ok=True)
    (out / "props").mkdir(exist_ok=True)
    by = {g["id"]: g for g in sc["gallery"]}
    for p in props.PROPS:                                      # a model with one material slot per part
        pairs = []
        for q, spec in zip(props.build(p["id"]), p["parts"]):
            g = by[spec["default"]]
            pairs.append((q["mesh"], Material(f"{q['id']} ({g['id']})", tuple(g["base_color"]), g["roughness"], g["metallic"], "gallery (render/gallery.py)")))
        (out / "props" / f"{p['id']}.glb").write_bytes(glb_parts(pairs, p["id"], extras={"opengonio": {"schema": SCHEMA, "prop": p["id"]}}))
    for g in sc["gallery"]:                                    # a 50 mm ball with the material set: imports as is
        m = Material(g["id"], tuple(g["base_color"]), g["roughness"], g["metallic"], "gallery (render/gallery.py)",
                     [f"base colour: {g['base_source']}", f"roughness: {g['roughness_source']}"])
        write_glb(out / g["file"], uv_sphere(25.0, 24, 48, name=g["id"]), m, extras={"opengonio": {"schema": SCHEMA, "gallery": g["id"]}})
    return {"scene": str(out / "scene.json"), "lobe": str(out / "lobe.glb"), "triangles": mesh.triangles, "schema": SCHEMA}
