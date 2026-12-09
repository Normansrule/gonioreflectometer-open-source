"""AR / VR trainer (docs/og/xr.js): its JavaScript physics must equal the Python the machine uses.

Runs the page's own functions in Node (no browser, no headset). Skipped when Node is not installed.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from opengonio.fit import ggx
from opengonio.gantry import kinematics as K
from opengonio.gantry.config import load_config

ROOT = Path(__file__).resolve().parents[2]
node = shutil.which("node")
pytestmark = pytest.mark.skipif(node is None, reason="Node.js not installed")


def js(expr: str):
    """Evaluate `expr` in Node with the rig's metadata (not its mesh) and the page's script loaded."""
    code = ("globalThis.window = globalThis;\n" + (ROOT / "docs/og/model/rig.js").read_text(encoding="utf-8").split("window.RIG.data", 1)[0]
            + (ROOT / "docs/og/xr.js").read_text(encoding="utf-8") + f"\nconsole.log(JSON.stringify({expr}));")
    out = subprocess.run([node, "-"], input=code, capture_output=True, text=True, timeout=60, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-400:]
    return json.loads(out.stdout)


def test_brdf_equals_fit_py():
    rng = np.random.default_rng(3)
    cases = []
    for _ in range(40):
        wi, wo = rng.normal(size=3), rng.normal(size=3)
        wi[2], wo[2] = abs(wi[2]) + 0.05, abs(wo[2]) + 0.05
        cases.append((wi / np.linalg.norm(wi), wo / np.linalg.norm(wo), rng.uniform(0.05, 1), rng.uniform(0.05, 1), rng.uniform(0, 1)))
    arg = json.dumps([[list(a), list(b), {"base": c, "rough": d, "metal": e}] for a, b, c, d, e in cases])
    got = js(f"{arg}.map(c => XRTrain.brdf([0,0,1], c[0], c[1], c[2]))")
    want = [float(ggx(a, b, c, d, e)) for a, b, c, d, e in cases]
    assert np.allclose(got, want, rtol=1e-9, atol=1e-12)


def test_pose_angles_equal_the_machine_kinematics():
    cfg = load_config()
    for pose in ({"M1": 0, "M2": 0, "M3": 45, "M4": 120}, {"M1": 30, "M2": 25, "M3": -60, "M4": 200}, {"M1": 0, "M2": 90, "M3": 0, "M4": 90}):
        o = js(f"XRTrain.optics(window.RIG, {json.dumps(pose)}, {{base:0.8, rough:0.35, metal:0}})")
        n = K.sample_normal(pose["M3"], pose["M2"], pose["M1"])
        assert np.allclose(o["n"], n, atol=1e-9)
        c = K.brdf_coords(cfg, pose)
        assert o["ti"] == pytest.approx(c.theta_i, abs=1e-6) and o["tr"] == pytest.approx(c.theta_r, abs=1e-6)


def test_arcs_use_the_travel_limits_of_machine_yaml():
    cfg = load_config()
    assert js("window.RIG.ranges") == {k: [a.min_deg, a.max_deg] for k, a in cfg.axes.items()}
    geo = js("(() => { const s = {pose:{M1:0,M2:0,M3:45,M4:120}, mat:{base:0.8,rough:0.35,metal:0}, lesson:4, clock:0, sweep:324};"
             " const g = XRTrain.scene(window.RIG, s).geo; return [g.n, Array.from(g.pos).every(Number.isFinite)]; })()")
    assert geo[0] > 1000 and geo[0] % 3 == 0 and geo[1]


def test_two_point_alignment_puts_the_zero_point_and_the_camera_where_they_were_touched():
    p0, p1 = [0.2, 0.9, -0.6], [float(0.2 + 0.35 * np.cos(0.4)), 0.9, float(-0.6 - 0.35 * np.sin(0.4))]
    out = js(f"(() => {{ const R = window.RIG, P = XRTrain.place(R, {p0}, {p1}), m = P.matrix;"
             " const ap = v => [0,1,2].map(r => m[r]*v[0] + m[4+r]*v[1] + m[8+r]*v[2] + m[12+r]);"
             " return [ap([0,0,R.zero_z]), ap(R.camera), ap([0,0,R.zero_z+100]), P.residual_mm]; })()")
    assert np.allclose(out[0], p0, atol=1e-9) and np.allclose(out[1], p1, atol=1e-9)
    assert np.allclose(out[2], [p0[0], p0[1] + 0.1, p0[2]], atol=1e-9)          # machine up is headset up
    assert out[3] == pytest.approx(0.0, abs=1e-6)


def test_frame_time_summary():
    s = js("XRTrain.summary([11,11,11,11,11,11,11,11,11,33])")
    assert s["frames"] == 10 and s["late_frames"] == 1 and s["median_ms"] == 11 and s["fps"] == pytest.approx(1000 / 13.2, abs=0.01)


def test_run_data_lands_on_the_fitted_lobe():
    """The simulated run shipped with the site, drawn for theta_i = 50 degrees, must sit on the lobe of its own fit."""
    pre = (ROOT / "docs/og/sim-examples.js").read_text(encoding="utf-8")
    out = js("(() => { " + pre + " const ex = SIM_EXAMPLES.plastic, m = {base: ex.fit.base_color, rough: ex.fit.roughness, metal: ex.fit.metallic};"
             " const o = XRTrain.optics(window.RIG, {M1:0, M2:0, M3:45, M4:95}, m), d = XRTrain.dataPoints(o, ex.rows, 5);"
             " const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2];"
             " return [o.ti, d.theta_i, d.pts.map(q => [q.value, XRTrain.brdf(o.n, o.l, q.dir, m) * dot(o.n, q.dir)]),"
             " XRTrain.dataPoints(XRTrain.optics(window.RIG, {M1:0, M2:0, M3:45, M4:102}, m), ex.rows, 2).pts.length]; })()")
    assert out[0] == pytest.approx(50.0, abs=1e-6) and out[1] == 50 and len(out[2]) >= 5
    got, want = np.array(out[2]).T
    assert np.allclose(got, want, rtol=0.03)
    assert out[3] == 0                                       # theta_i = 57 degrees: no rows within 2 degrees, nothing drawn


def test_curve_csv_parser_keeps_gaps_and_rejects_a_missing_column():
    rows = js(r"XRTrain.parseCurve('M3,theta_i,phi_i,theta_r,phi_r,brdf_per_sr\n0,20,0,10,180,0.5\n0,20,0,80,180,\n')")
    assert rows == [[20, 0, 10, 180, 0.5], [20, 0, 80, 180, None]]
    bad = js(r"(() => { try { XRTrain.parseCurve('theta_i,phi_i\n1,2\n'); return 'ok'; } catch (e) { return e.message; } })()")
    assert "theta_r" in bad


def test_quiz_answers_are_the_models():
    """Every keyed answer is what the kinematics and the fit model give; options are distinct."""
    cfg = load_config()
    q = {x["id"]: x for x in js("XRTrain.quiz(window.RIG)")}
    assert len(q) == 8
    for x in q.values():
        assert len(set(x["options"])) == 4 and 0 <= x["answer"] < 4 and x["why"]
    right = {k: v["options"][v["answer"]] for k, v in q.items()}
    c = K.brdf_coords(cfg, {"M4": 80.0, "M3": 25.0, "M2": 0.0, "M1": 0.0})
    assert right["theta_i"] == f"{round(c.theta_i, 1):g}°" == "55°"
    assert right["mirror_pose"] == f"{K.specular_m3(80.0):g}°"
    assert right["fixed_part"] == "The camera" and "camera" in right["lamp_limit"]
    assert f"{cfg.axes['M4'].min_deg:g}°" in q["lamp_limit"]["q"]
    assert right["white_tile"] == f"{round(0.99 / np.pi, 3)} sr⁻¹"

    def f(m3):
        cc = K.brdf_coords(cfg, {"M4": 80.0, "M3": m3, "M2": 0.0, "M1": 0.0})
        ti, tr, dp = np.radians([cc.theta_i, cc.theta_r, cc.phi_r - cc.phi_i])
        return float(ggx(np.array([np.sin(ti), 0, np.cos(ti)]), np.array([np.sin(tr) * np.cos(dp), np.sin(tr) * np.sin(dp), np.cos(tr)]), 0.2, 0.3, 0.0))
    assert right["specular_ratio"] == f"About {round(f(40.0) / f(20.0))} times"
    n, l = K.sample_normal(40.0, 30.0, 0.0), K.light_dir(80.0)
    off = np.degrees(np.arccos(np.clip((2 * (n @ l) * n - l) @ K.camera_dir(), -1, 1)))
    assert f"by {round(off)}°" in right["tilt"] and n @ l > 0


def test_touch_error_of_15_mm_turns_the_overlay_by_2_5_degrees():
    """The paper's registration estimate [X15]: one pinch off by 15 mm across the 350 mm baseline."""
    p = js("XRTrain.place(window.RIG, [0, 0, 0], [0.35, 0, 0.015])")
    assert abs(p["yaw_deg"]) == pytest.approx(np.degrees(np.arctan(15 / 350)), abs=1e-6) == pytest.approx(2.454, abs=1e-3)
    assert 300 * np.tan(np.radians(abs(p["yaw_deg"]))) == pytest.approx(12.9, abs=0.1)          # shift of a point on the lamp arc, mm
    assert abs(p["residual_mm"]) < 0.5                                                           # the logged residual barely sees it


def test_third_point_measures_the_heading_error_the_residual_cannot_see():
    """After the two alignment pinches the user touches a deck corner: the distance between the touch and where the
    overlay puts that corner is the registration error, including heading."""
    c = js("XRTrain.checkPoint(window.RIG)")
    assert c == [-300, -300, 0]                                           # the deck corner far from the camera, deck top
    exact = js("""(() => { const R = window.RIG, P = XRTrain.place(R, [1, 1.0, -2], [1.35, 1.0, -2]);
        const z0 = R.zero_z / 1000, touch = [1 - 0.3, 1.0 - z0, -2 + 0.3];   /* the corner, 150 mm below the zero point */
        return XRTrain.registrationError(R, P, touch); })()""")
    assert exact["error_mm"] == pytest.approx(0.0, abs=1e-6)
    off = js("""(() => { const R = window.RIG, good = XRTrain.place(R, [0, 0, 0], [0.35, 0, 0]), bad = XRTrain.place(R, [0, 0, 0], [0.35, 0, 0.015]);
        const z0 = R.zero_z / 1000, touch = [-0.3, -z0, 0.3];
        return [XRTrain.registrationError(R, good, touch), XRTrain.registrationError(R, bad, touch)]; })()""")
    assert off[0]["error_mm"] == pytest.approx(0.0, abs=1e-6)
    lever = float(np.hypot(300, 300))                                     # corner to the vertical through the zero point, mm
    assert off[1]["error_mm"] == pytest.approx(2 * lever * np.sin(np.arctan(15 / 350) / 2), abs=0.05) == pytest.approx(18.2, abs=0.1)
    assert off[1]["lever_mm"] == pytest.approx(lever, abs=0.01) and off[1]["heading_deg"] == pytest.approx(2.45, abs=0.01)


def test_two_fingers_zoom_the_page_view():
    """A phone has no wheel and no + key: spreading two fingers must bring the machine closer (zoom is a distance
    factor, so it falls), within the same limits as the wheel."""
    assert js("XRTrain.pinchZoom(1, 100, 200)") == pytest.approx(0.5)
    assert js("XRTrain.pinchZoom(1, 200, 100)") == pytest.approx(2.0)
    assert js("XRTrain.pinchZoom(0.5, 100, 400)") == pytest.approx(0.4)        # nearest
    assert js("XRTrain.pinchZoom(2, 400, 100)") == pytest.approx(2.5)          # farthest
    assert js("XRTrain.pinchZoom(1.3, 0, 50)") == pytest.approx(1.3)           # fingers started on one point: no jump
    src = (ROOT / "docs/og/xr.js").read_text(encoding="utf-8")
    assert "pointercancel" in src                                              # the system took the gesture: drop the drag


# ---- materials for games (lesson 6): opengonio/render/gallery.py -> docs/og/materials.js -> docs/og/xr.js ----------

def test_gallery_metals_carry_the_published_base_colours_and_every_value_is_in_range():
    from opengonio.render.gallery import GALLERY
    by = {m["id"]: m for m in GALLERY}
    assert len(by) == len(GALLERY) >= 8
    published = {"gold": (1.000, 0.766, 0.336), "copper": (0.955, 0.637, 0.538), "iron": (0.560, 0.570, 0.580),   # [T46]
                 "aluminium": (0.913, 0.921, 0.925), "chromium": (0.550, 0.556, 0.554)}
    for k, rgb in published.items():
        assert tuple(by[k]["base_color"]) == rgb and by[k]["metallic"] == 1.0 and "T46" in by[k]["base_source"]
    assert by["concrete"]["base_color"] == [0.51] * 3 and by["charcoal"]["base_color"] == [0.02] * 3
    for m in GALLERY:
        assert all(0 <= c <= 1 for c in m["base_color"]) and 0.05 <= m["roughness"] <= 1 and m["metallic"] in (0.0, 1.0)
        assert m["roughness_source"] in ("example value, not a measurement", "simulated sample (sim.py)")
        assert m["games"] and m["name"]
    from opengonio.render.material import SIM_TRUTH
    assert by["plastic"]["roughness"] == SIM_TRUTH["plastic"]["roughness"] and by["plastic"]["base_color"] == [0.2] * 3


def test_engine_snippets_use_each_engines_own_units():
    from opengonio.render.gallery import GALLERY, snippets, srgb
    gold = next(m for m in GALLERY if m["id"] == "gold")
    s = snippets(gold)
    assert set(s) == {"Unity (URP Lit, C#)", "Unreal (C++)", "Godot 4 (GDScript)", "three.js", "glTF 2.0"}
    assert srgb(0.0) == 0 and srgb(1.0) == 1 and srgb(0.5) == pytest.approx(0.7354, abs=1e-4)      # IEC 61966-2-1
    r = gold["roughness"]
    assert f'"_Smoothness", {1 - r:g}f' in s["Unity (URP Lit, C#)"]                   # Unity: smoothness = 1 - roughness
    assert f"new Color(1f, {srgb(0.766):g}f, {srgb(0.336):g}f)" in s["Unity (URP Lit, C#)"]       # colour fields: sRGB
    assert "FLinearColor(1f, 0.766f, 0.336f)" in s["Unreal (C++)"] and f"{r:g}f" in s["Unreal (C++)"]   # linear
    assert f"Color({srgb(1.0):g}, {srgb(0.766):g}, {srgb(0.336):g})" in s["Godot 4 (GDScript)"]
    assert "setRGB(1, 0.766, 0.336)" in s["three.js"] and "metalness: 1" in s["three.js"]
    g = json.loads(s["glTF 2.0"])
    assert g["pbrMetallicRoughness"] == {"baseColorFactor": [1.0, 0.766, 0.336, 1.0], "metallicFactor": 1.0, "roughnessFactor": r}


def test_the_page_data_is_the_python_gallery():
    from opengonio.render.gallery import page_data
    text = (ROOT / "docs/og/materials.js").read_text(encoding="utf-8")
    assert json.loads(text.split("window.OG_MATERIALS = ", 1)[1].rsplit(";", 1)[0]) == page_data()
    html = (ROOT / "docs/xr.html").read_text(encoding="utf-8")
    assert html.index("og/materials.js") < html.index("og/xr.js") and 'id="xr-mats"' in html and 'id="xr-mat-code"' in html


def _js_with_gallery(expr: str):
    return js("(() => { " + (ROOT / "docs/og/materials.js").read_text(encoding="utf-8") + f" return {expr}; }})()")


def test_materials_lesson_puts_one_ball_per_material_in_front_of_the_machine():
    assert js("XRTrain.LESSONS.map(l => l.id)")[:6] == ["arcs", "incident", "reflect", "lobe", "scan", "materials"]
    n = _js_with_gallery("window.OG_MATERIALS.length")
    spots = js(f"XRTrain.gallerySpots(window.RIG, {n})")
    box = js("window.RIG.bbox")
    assert len(spots["at"]) == n and spots["r"] >= 30
    xs = [p[0] for p in spots["at"]]
    assert all(b - a >= 2 * spots["r"] for a, b in zip(xs, xs[1:]))                   # no two balls touch
    assert all(p[1] + spots["r"] < box[0][1] and p[2] - spots["r"] >= 0 for p in spots["at"])   # clear of the machine, on the bench


def test_eye_position_is_recovered_from_the_view_projection_matrix():
    got = js("(() => { const M = XRTrain.mat, eye = [420, -910, 380];"
             " return XRTrain.eyeOf(M.mul(M.persp(0.62, 1.5, 10, 8000), M.lookAt(eye, [40, 0, 150], [0, 0, 1]))); })()")
    assert got == pytest.approx([420, -910, 380], abs=1e-6)


def test_choosing_a_material_sets_the_lobe_to_it_and_the_play_mode_walks_the_gallery():
    got = _js_with_gallery("(() => { const s = { lesson: 5, pose: {}, mat: {}, gallery: 0 }, out = [];"
                           " for (const t of [0, 3.9, 4.1, 8.2]) { XRTrain.animate(window.RIG, s, t); out.push([s.gallery, s.mat.rough, s.mat.metal]); }"
                           " return { out, base: XRTrain.useMaterial(s, window.OG_MATERIALS.findIndex(m => m.id === 'gold')) }; })()")
    from opengonio.render.gallery import GALLERY
    assert [o[0] for o in got["out"]] == [0, 0, 1, 2]
    assert got["out"][2][1:] == [GALLERY[1]["roughness"], GALLERY[1]["metallic"]]
    assert got["base"] == pytest.approx((1.000 + 0.766 + 0.336) / 3, abs=1e-9)        # the lobe is grey: mean of the base colour


def test_the_ball_shader_is_the_lessons_brdf():
    """The GLSL cannot run in Node; its direct term is written once in JavaScript too (ballDirect) and that is checked
    against the lesson's brdf() per colour channel, so the ball and the lobe cannot drift apart unnoticed."""
    got = js("(() => { const n = [0,0,1], l = [0.3,0.1,0.948], v = [-0.5,0.2,0.843], m = { rgb: [1.0, 0.766, 0.336], rough: 0.25, metal: 1 };"
             " return [XRTrain.ballDirect(n, l, v, m), m.rgb.map(c => XRTrain.brdf(n, l, v, { base: c, rough: m.rough, metal: m.metal }) * l[2])]; })()")
    assert got[0] == pytest.approx(got[1], rel=1e-9)
    src = (ROOT / "docs/og/xr.js").read_text(encoding="utf-8")
    assert "BALL_F" in src and "ch * ch * (a2 - 1.0) + 1.0" in src                    # the same GGX terms in the shader


def test_the_wiki_table_lists_the_gallery_as_it_is():
    from opengonio.render.gallery import GALLERY
    wiki = (ROOT / "wiki/src/XR-training.md").read_text(encoding="utf-8")
    for m in GALLERY:
        row = f"| {m['name']} | {', '.join(f'{c:g}' for c in m['base_color'])} | {m['roughness']:g} | {m['metallic']:g} |"
        assert row in wiki, m["name"]


# ---- a run's fit beside the examples (the eleventh ball) -----------------------------------------------------------

def test_the_pages_engine_lines_are_the_python_ones():
    """A loaded fit has no Python behind it in the browser: the page writes its engine lines itself, from the same rules."""
    from opengonio.render.gallery import page_data
    got = _js_with_gallery("window.OG_MATERIALS.map(m => [XRTrain.srgb(m.base_color[1]), XRTrain.snippets(m)])")
    for (s, snip), m in zip(got, page_data()):
        assert s == m["srgb"][1] and snip == m["snippets"], m["id"]


def test_a_fit_file_becomes_the_eleventh_ball_and_says_what_it_is():
    fit = {"base_color": 0.2031, "roughness": 0.2987, "metallic": 0.0, "rms_pct_of_peak": 1.2, "provenance": {"relative_only": False}}
    got = _js_with_gallery("(() => { const n = XRTrain.gallery().length, f = XRTrain.parseFit(%s);"
                           " XRTrain.setFit(XRTrain.fitEntry(f, 'plastic_run/fit.json', false));"
                           " const G = XRTrain.gallery(), e = G[G.length - 1], sp = XRTrain.gallerySpots(window.RIG, G.length);"
                           " return { n, len: G.length, e, r: sp.r, gap: sp.at[1][0] - sp.at[0][0] }; })()" % json.dumps(json.dumps(fit)))
    e = got["e"]
    assert got["len"] == got["n"] + 1 and e["id"] == "fit" and e["name"] == "Your fit"
    assert e["base_color"] == [0.2031] * 3 and e["roughness"] == 0.2987 and e["metallic"] == 0
    assert "plastic_run/fit.json" in e["roughness_source"] and "grey" in e["base_source"]
    assert '"_Smoothness", 0.7013f' in e["snippets"]["Unity (URP Lit, C#)"]
    assert got["gap"] >= 2 * got["r"] and got["r"] >= 30                                 # eleven balls still fit side by side
    sim = _js_with_gallery("XRTrain.fitEntry({ base: 0.2, rough: 0.3, metal: 0 }, 'the simulated run shipped with the page', true)")
    assert sim["name"] == "Simulated run's fit" and "not a measurement" in sim["roughness_source"]
    rel = _js_with_gallery("XRTrain.fitEntry(XRTrain.parseFit(%s), 'x', false)" % json.dumps(json.dumps({**fit, "provenance": {"relative_only": True}})))
    assert "not absolute" in rel["base_source"]


def test_a_file_that_is_not_a_fit_is_refused_with_the_reason():
    for bad in ('{"roughness": 0.3}', '{"base_color": 2, "roughness": 0.3, "metallic": 0}', "not json"):
        out = js("(() => { try { XRTrain.parseFit(%s); return 'accepted'; } catch (e) { return e.message; } })()" % json.dumps(bad))
        assert out != "accepted" and "fit.json" in out


# ---- dress a model (lesson 7): opengonio/render/props.py -> docs/og/props.js -> docs/og/xr.js ----------------------

def test_props_are_closed_shapes_on_the_ground_with_a_gallery_material_on_every_part():
    from opengonio.render.gallery import GALLERY
    from opengonio.render.props import PROPS, build
    ids = {m["id"] for m in GALLERY}
    assert [p["id"] for p in PROPS] == ["car", "robot"]
    for p in PROPS:
        parts = build(p["id"])
        assert [q["id"] for q in parts] == [q["id"] for q in p["parts"]] and len({q["id"] for q in parts}) == len(parts) >= 5
        n = 0
        for q, spec in zip(parts, p["parts"]):
            m = q["mesh"]
            assert spec["default"] in ids and spec["name"]
            assert np.allclose(np.linalg.norm(m.normals, axis=1), 1, atol=1e-6)
            assert m.indices.min() >= 0 and m.indices.max() < len(m.positions) and m.positions[:, 2].min() >= -1e-6   # nothing under the bench
            assert m.volume_mm3() > 0                                                  # outward-facing triangles
            n += len(m.positions)
        assert n < 65536                                                               # 16-bit indices in the page


def test_the_page_props_are_the_python_props():
    import base64

    from opengonio.render.props import build, page_data
    text = (ROOT / "docs/og/props.js").read_text(encoding="utf-8")
    data = json.loads(text.split("window.OG_PROPS = ", 1)[1].rsplit(";", 1)[0])
    # The shapes come from cos, sin and powers, whose last bit differs between systems' maths libraries (Windows failed
    # an exact comparison on GitHub, commit ac21697). So: names and counts exactly, coordinates within one stored step.
    packed = ("pos", "<i2"), ("nrm", "i1"), ("idx", "<u2")
    for got, want in zip(data, page_data()):
        strip = lambda d: {k: v for k, v in d.items() if k not in ("pos", "nrm", "idx", "half", "height", "parts")}   # noqa: E731
        assert strip(got) == strip(want)
        assert [{k: v for k, v in q.items() if k != "centres"} for q in got["parts"]] == [{k: v for k, v in q.items() if k != "centres"} for q in want["parts"]]
        assert np.allclose(got["half"] + [got["height"]], want["half"] + [want["height"]], atol=0.11)
        for key, kind in packed:
            a, b = (np.frombuffer(base64.b64decode(d[key]), kind).astype(int) for d in (got, want))
            assert a.shape == b.shape and np.abs(a - b).max() <= (0 if key == "idx" else 1), key
    car = data[0]
    pos = np.frombuffer(base64.b64decode(car["pos"]), "<i2").reshape(-1, 3) / 10.0
    idx = np.frombuffer(base64.b64decode(car["idx"]), "<u2")
    parts = build("car")
    assert len(pos) == car["vertices"] == sum(len(q["mesh"].positions) for q in parts) and idx.max() < len(pos)
    first = car["parts"][1]
    assert np.allclose(pos[idx[first["first"]:first["first"] + first["count"]]].mean(0), parts[1]["mesh"].positions[parts[1]["mesh"].indices.ravel()].mean(0), atol=0.06)
    html = (ROOT / "docs/xr.html").read_text(encoding="utf-8")
    assert html.index("og/props.js") < html.index("og/xr.js") and 'id="xr-prop-parts"' in html


def _js_all(expr: str):
    return js("(() => { " + (ROOT / "docs/og/materials.js").read_text(encoding="utf-8") + (ROOT / "docs/og/props.js").read_text(encoding="utf-8") + f" return {expr}; }})()")


def test_the_model_stands_in_front_of_the_balls_and_starts_with_its_default_materials():
    assert js("XRTrain.LESSONS.map(l => l.id)")[5:7] == ["materials", "apply"]
    got = _js_all("(() => { const R = window.RIG, P = window.OG_PROPS[0], s = {}; XRTrain.useProp(s, 0);"
                  " return { at: XRTrain.propSpot(R), row: XRTrain.gallerySpots(R, 11), half: P.half, s, defaults: P.parts.map(q => [q.id, q.default]) }; })()")
    assert got["at"][1] + got["half"][1] < got["row"]["at"][0][1] - got["row"]["r"]             # clear of the ball row
    assert got["s"]["prop"] == {"model": 0, "yaw": 0, "last": None, "parts": dict(got["defaults"])}


def test_a_pinch_at_a_part_gives_that_part_the_next_material_and_a_pinch_elsewhere_does_nothing():
    got = _js_all("(() => { const R = window.RIG, P = window.OG_PROPS[0], s = {}, at = XRTrain.propSpot(R); XRTrain.useProp(s, 0);"
                  " const tyre = P.parts.find(q => q.id === 'tyres'), c0 = tyre.centres[0], wheel = [c0[0], c0[1], c0[2] + 46], ids = window.OG_MATERIALS.map(m => m.id);"
                  " const hit = XRTrain.pickPart(P, at, 0, [at[0] + wheel[0], at[1] + wheel[1], at[2] + wheel[2]], 80);"
                  " const turned = XRTrain.pickPart(P, at, 90, [at[0] - wheel[1], at[1] + wheel[0], at[2] + wheel[2]], 80);"
                  " const far = XRTrain.pickPart(P, at, 0, [at[0], at[1], at[2] + 900], 80);"
                  " const before = s.prop.parts.tyres, a = XRTrain.touchProp(s, at, [at[0] + wheel[0], at[1] + wheel[1], at[2] + wheel[2]]);"
                  " const after = s.prop.parts.tyres, b = XRTrain.touchProp(s, at, [at[0], at[1], at[2] + 900]);"
                  " s.prop.parts.tyres = ids[ids.length - 1]; XRTrain.touchProp(s, at, [at[0] + wheel[0], at[1] + wheel[1], at[2] + wheel[2]]);"
                  " return { hit, turned, far, before, after, a, b, ids, wrapped: s.prop.parts.tyres, last: s.prop.last }; })()")
    assert got["hit"] == "tyres" == got["turned"] and got["far"] is None           # the top of the tread: the tyre, not the rim inside it
    assert got["a"] == "tyres" and got["b"] is None and got["last"] == "tyres"
    if True:
        assert got["after"] == got["ids"][(got["ids"].index(got["before"]) + 1) % len(got["ids"])] and got["wrapped"] == got["ids"][0]


def test_a_headset_point_is_brought_back_into_machine_millimetres():
    got = js("(() => { const R = window.RIG, pl = XRTrain.place(R, [0.2, 0.75, -0.6], [0.5, 0.75, -0.9]), v = [123, -456, 78];"
             " const m = pl.matrix, w = [0, 1, 2].map(r => m[r] * v[0] + m[4 + r] * v[1] + m[8 + r] * v[2] + m[12 + r]); return XRTrain.toMachine(m, w); })()")
    assert got == pytest.approx([123, -456, 78], abs=1e-6)


# ---- hold it (lesson 8): a scanned object in the hand, lit by the room -------------------------------------------

def _rot(axis, deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    m = np.eye(4)
    i, j = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}[axis]
    m[i, i], m[i, j], m[j, i], m[j, j] = c, -s, s, c
    return m


def _tr(x, y, z):
    m = np.eye(4)
    m[:3, 3] = [x, y, z]
    return m


def _cm(m):                                                  # numpy 4x4 -> the column-major list WebGL uses
    return [float(v) for v in np.asarray(m).T.ravel()]


def test_the_object_follows_the_hand_that_grabbed_it_and_stays_where_it_is_let_go():
    assert js("XRTrain.LESSONS.map(l => l.id)")[-1] == "hold"
    obj0, a = _tr(200, -700, 30) @ _rot("z", 20), _tr(230, -690, 60) @ _rot("z", 30) @ _rot("x", 10)
    b = _tr(40, 15, 180) @ a @ _rot("y", 75)                 # the hand moved and turned
    far = _tr(900, 0, 0) @ a
    got = js("(() => { const s = { held: { pose: %s, centre: [0, 0, 20], grab: null } }, X = XRTrain;"
             " const miss = X.grab(s, %s, 150), hit = X.grab(s, %s, 150); X.carry(s, %s); const moved = Array.from(s.held.pose);"
             " X.release(s); X.carry(s, %s); return { miss, hit, moved, after: Array.from(s.held.pose), id: Array.from(X.mat.mul(X.invAffine(%s), %s)) }; })()"
             % (_cm(obj0), _cm(far), _cm(a), _cm(b), _cm(far), _cm(a), _cm(a)))
    assert got["miss"] is False and got["hit"] is True
    want = b @ np.linalg.inv(a) @ obj0                       # rigid: the object keeps its place in the hand
    assert np.allclose(np.array(got["moved"]).reshape(4, 4).T, want, atol=1e-6)
    assert got["after"] == got["moved"]                      # let go: a later hand movement does not move it
    assert np.allclose(np.array(got["id"]).reshape(4, 4).T, np.eye(4), atol=1e-9)


def test_headset_scale_cancels_when_the_hand_is_given_in_machine_millimetres():
    """The placement matrix scales metres to millimetres; the held object must not grow or shrink."""
    got = js("(() => { const R = window.RIG, X = XRTrain, pl = X.place(R, [0.2, 0.75, -0.6], [0.5, 0.75, -0.9]);"
             " const world = t => [1,0,0,0, 0,1,0,0, 0,0,1,0, t[0],t[1],t[2],1], s = { held: { pose: [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1], centre: [0,0,0], grab: null } };"
             " const h0 = X.handInMachine(pl.matrix, world([0.2, 0.75, -0.6])), h1 = X.handInMachine(pl.matrix, world([0.2, 0.85, -0.6]));"
             " s.held.pose[12] = h0[12]; s.held.pose[13] = h0[13]; s.held.pose[14] = h0[14]; X.grab(s, h0, 150); X.carry(s, h1);"
             " const p = s.held.pose; return { scale: Math.hypot(p[0], p[1], p[2]), lift: Math.hypot(p[12] - h0[12], p[13] - h0[13], p[14] - h0[14]) }; })()")
    assert got["scale"] == pytest.approx(1.0, abs=1e-9) and got["lift"] == pytest.approx(100.0, abs=1e-6)   # 0.1 m up = 100 mm


def test_room_light_from_the_headset_sets_direction_colour_and_fill_and_falls_back_to_the_lamp():
    got = js("(() => { const R = window.RIG, X = XRTrain, pl = X.place(R, [0, 0.75, -0.75], [0.35, 0.75, -0.75]);"
             " const sh = new Array(27).fill(0); sh[0] = 0.6; sh[1] = 0.5; sh[2] = 0.4;"
             " const est = { primaryLightDirection: { x: 0, y: 1, z: 0 }, primaryLightIntensity: { x: 4, y: 3, z: 2 }, sphericalHarmonicsCoefficients: sh };"
             " return { room: X.roomLight(est, pl.matrix), none: X.roomLight(null, pl.matrix), dark: X.roomLight({ primaryLightDirection: { x: 0, y: 1, z: 0 }, primaryLightIntensity: { x: 0, y: 0, z: 0 }, sphericalHarmonicsCoefficients: sh }, pl.matrix) }; })()")
    room = got["room"]
    assert got["none"] is None and got["dark"] is None       # no estimate, or no light found: the machine's lamp is used
    assert room["dir"] == pytest.approx([0, 0, 1], abs=1e-9)                     # the headset's up is the machine's +z
    assert room["rgb"] == pytest.approx([3.0, 2.25, 1.5]) and max(room["rgb"]) == 3.0          # colour kept, level as the lamp's
    assert room["amb"][0] > room["amb"][1] > room["amb"][2] > 0 and max(room["amb"]) == pytest.approx(1.0)


def test_the_page_can_hold_the_scanned_mug_or_a_file_of_your_own():
    html = (ROOT / "docs/xr.html").read_text(encoding="utf-8")
    assert html.index("og/render-gl.js") < html.index("og/xr.js")                 # its .glb reader
    assert 'id="xr-hold-file"' in html and 'accept=".glb' in html and 'id="xr-hold-turn"' in html
    src = (ROOT / "docs/og/xr.js").read_text(encoding="utf-8")
    assert "light-estimation" in src and "selectstart" in src and "selectend" in src and "OES_element_index_uint" in src
    assert (ROOT / "docs/assets/render/mug_hull.glb").is_file()


def test_each_lessons_controls_sit_beside_the_view_and_only_that_lessons_show():
    html = (ROOT / "docs/xr.html").read_text(encoding="utf-8")
    trainer = html[html.index('<section id="trainer"'):html.index("</section>", html.index('<section id="trainer"'))]
    assert trainer.index('id="xr-lessons"') < trainer.index('id="xr-stage"')            # the lesson tabs run across the top of the view
    panels = re.findall(r'<div class="xr-panel" data-for="([\d ]+)"', trainer)
    assert panels == ["0 1 2 3 4", "5", "6", "7"]
    for ident, lesson in (("xr-m4", "0 1 2 3 4"), ("xr-mats", "5"), ("xr-mat-code", "5"), ("xr-prop-parts", "6"), ("xr-hold-file", "7")):
        at = trainer.index(f'id="{ident}"')
        owner = re.findall(r'<div class="xr-panel" data-for="([\d ]+)"', trainer[:at])[-1]
        assert owner == lesson, ident
    src = (ROOT / "docs/og/xr.js").read_text(encoding="utf-8")
    assert "data-for" in src and ".xr-panel" in src
