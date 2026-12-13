"""The learned correction in the browser: the website's viewer and the trainer draw the same factor as fit.py.
The arithmetic runs in Node; the shader text is checked for the same terms. Drawing itself is checked by hand."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from opengonio import fit
from test_correction import grid, velvety, with_f

ROOT = Path(__file__).resolve().parents[2]
GL = (ROOT / "docs/og/render-gl.js").read_text(encoding="utf-8")
XR = (ROOT / "docs/og/xr.js").read_text(encoding="utf-8")
node = shutil.which("node")
pytestmark = pytest.mark.skipif(node is None, reason="Node.js not installed")
CORR = fit.learn_correction(with_f(grid(), velvety(grid())))


def run(code: str, *args):
    rig = (ROOT / "docs/og/model/rig.js").read_text(encoding="utf-8").split("window.RIG.data", 1)[0]
    src = "globalThis.window = globalThis;\n" + GL + rig + XR + code
    out = subprocess.run([node, "-", *map(str, args)], input=src, capture_output=True, text=True, timeout=60, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def test_factor_in_the_page_equals_fit_py():
    assert CORR["used"]
    rng = np.random.default_rng(4)
    L, V = [], []
    for _ in range(60):                                   # includes grazing pairs beyond the measured range
        a, b = rng.normal(size=3), rng.normal(size=3)
        a[2], b[2] = abs(a[2]) + 0.02, abs(b[2]) + 0.02
        L.append(a / np.linalg.norm(a))
        V.append(b / np.linalg.norm(b))
    got = run(f"const c = {json.dumps(CORR)}, L = {json.dumps([list(x) for x in L])}, V = {json.dumps([list(x) for x in V])};"
              "console.log(JSON.stringify(L.map((l, i) => OGRender.correctionFactor(c, [0, 0, 1], l, V[i]))));")
    want = fit.correction_factor(CORR, np.array(L), np.array(V))
    assert np.allclose(got, want, rtol=1e-9)
    assert run("console.log(JSON.stringify([OGRender.correctionFactor(null, [0,0,1], [0,0,1], [0,0,1]), "
               "OGRender.correctionFactor({used: false}, [0,0,1], [0,0,1], [0,0,1])]));") == [1, 1]


def test_both_shaders_hold_the_same_terms_in_fit_pys_order():
    snippet = run("console.log(JSON.stringify(OGRender.CORR_GLSL));")
    assert "uCorr[i * 3 + j]" in snippet and "i < 4" in snippet and "j < 3" in snippet          # u^i v^j, i outer: _basis()
    assert "sqrt(clamp(th, uCorrRng.x, uCorrRng.y) / 1.5707963" in snippet                       # the half angle's square root, held at the range
    assert "clamp(exp(s), uCorrClamp.x, uCorrClamp.y)" in snippet and "if (uCorrOn < 0.5) return 1.0;" in snippet
    assert "brdf(n, uL, v) * corrFactor(n, uL, v)" in GL                                         # lamp light only, as raster.py
    assert "* corrFactor(n, l, v) * ci * uLight" in XR
    assert "OGRender.CORR_GLSL" in XR                                                             # one copy of the text
    assert "corr: usedCorr(m.corr) }" in GL                                                       # the next material does not inherit it
    u = run(f"console.log(JSON.stringify(OGRender.corrUniforms({json.dumps(CORR)})));")
    assert u["on"] == 1 and np.allclose(u["coef"], CORR["coef"], atol=1e-6) and u["clamp"] == CORR["clamp"]
    assert np.allclose(u["rng"], np.radians(CORR["range_deg"]["half_angle"] + CORR["range_deg"]["difference_angle"]))
    assert run("console.log(JSON.stringify(OGRender.corrUniforms(null)));")["on"] == 0


def test_viewer_reads_the_correction_from_the_file_and_writes_it_back(tmp_path):
    from opengonio.render import mesh as meshes
    from opengonio.render.gltf import read_glb, write_glb
    from opengonio.render.material import Material
    base = fit.fit(with_f(grid(), velvety(grid())))
    write_glb(tmp_path / "m.glb", meshes.uv_sphere(25.0, 12, 24), Material.from_fit({**base, "correction": CORR}))
    got = run("""
const fs = require("fs"), b = fs.readFileSync(process.argv[2]), r = OGRender.parseGLB(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
fs.writeFileSync(process.argv[3], OGRender.glb(r.mesh, r.material));
console.log(JSON.stringify({ used: r.material.corr && r.material.corr.used, coef: r.material.corr && r.material.corr.coef }));""",
              tmp_path / "m.glb", tmp_path / "again.glb")
    assert got["used"] is True and got["coef"] == CORR["coef"]
    again = json.loads(json.dumps(read_glb(tmp_path / "again.glb")[0]["materials"][0]["extras"]["opengonio"]["correction"]))
    assert again["coef"] == CORR["coef"]
    write_glb(tmp_path / "plain.glb", meshes.uv_sphere(25.0, 12, 24), Material.from_fit(base))
    assert run("""const fs = require("fs"), b = fs.readFileSync(process.argv[2]);
console.log(JSON.stringify(OGRender.parseGLB(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength)).material.corr || null));""", tmp_path / "plain.glb") is None


def test_trainer_takes_it_from_fit_json():
    f = {"base_color": 0.3, "roughness": 0.6, "metallic": 0.0, "rms_pct_of_peak": 1.2, "correction": CORR}
    got = run(f"const f = XRTrain.parseFit({json.dumps(json.dumps(f))}), m = XRTrain.fitEntry(f, 'x', false);"
              "console.log(JSON.stringify({ used: f.corr.used, entry: m.corr.coef.length, text: m.roughness_source }));")
    assert got["used"] is True and got["entry"] == 12 and "correction" in got["text"]
    f["correction"] = {"used": False, "reason": "did not lower"}
    assert run(f"const f = XRTrain.parseFit({json.dumps(json.dumps(f))}); console.log(JSON.stringify([f.corr, XRTrain.fitEntry(f, 'x', false).corr || null]));") == [None, None]
