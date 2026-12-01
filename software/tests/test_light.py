"""docs/light.html: the slow-motion page's numbers equal the fit model, and its derivations equal the wiki source."""
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from opengonio import fit

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def js(code: str):
    out = subprocess.run(["node", "-"], input=f"const L=require({json.dumps(str(ROOT / 'docs/og/light.js'))});\n{code}",
                         capture_output=True, text=True, cwd=ROOT, check=True, encoding="utf-8")
    return json.loads(out.stdout)


def ggx(m4, m3, base, rough, metal):
    ti, tr = math.radians(m4 - m3), math.radians(-m3)
    wi, wo = np.array([math.sin(ti), 0, math.cos(ti)]), np.array([math.sin(tr), 0, math.cos(tr)])
    return float(fit.ggx(wi, wo, base, rough, metal))


def test_page_brdf_equals_the_fit_model():
    cases = [(60, 30, 0.2, 0.3, 0.0), (70, 25, 0.2, 0.3, 0.0), (120, 40, 0.8, 0.6, 0.0), (90, 45, 0.9, 0.15, 1.0), (30, -20, 0.5, 0.9, 0.5)]
    got = js(f"console.log(JSON.stringify({json.dumps(cases)}.map(c=>L.terms(...c).f)))")
    for c, g in zip(cases, got):
        assert g == pytest.approx(ggx(*c), rel=1e-9), c
    t = js("console.log(JSON.stringify(L.terms(60,30,0.2,0.3,0)))")
    assert t["theta_i"] == pytest.approx(30) and t["theta_r"] == pytest.approx(30) and t["mirror_m3"] == 30
    assert t["light"] == {"azimuth": 60, "altitude": 0} and t["eye"] == {"azimuth": 0, "altitude": 0} and t["normal"] == {"azimuth": 30, "altitude": 0}
    assert t["spec"] + t["diff"] == pytest.approx(t["f"])


def test_unlit_pose_measures_nothing():
    t = js("console.log(JSON.stringify([L.terms(150,20,0.2,0.3,0), L.measure(150,20,0.2,0.3,0)]))")
    assert t[0]["lit"] is False and t[0]["f"] == 0 and t[1]["f_back"] == 0


def test_white_reference_ratio_recovers_the_brdf():
    """Derivation 3 with whole-number counts: the recovered value differs from the model only by rounding."""
    for c in ((60, 30, 0.2, 0.3, 0.0), (70, 25, 0.2, 0.3, 0.0), (100, 30, 0.6, 0.5, 0.0)):
        m = js(f"console.log(JSON.stringify(L.measure(...{json.dumps(c)})))")
        assert m["f_back"] == pytest.approx(m["f"], abs=2e-3)
        assert m["S"] == round(4000 * m["L"]) + 12


def test_every_step_shows_a_calculation():
    out = js("console.log(JSON.stringify(L.STAGES.map((s,i)=>L.calc(i,{M4:70,M3:25,base:.2,rough:.3,metal:0}))))")
    assert len(out) == 6 and all(len(step) >= 2 for step in out)
    assert "NaN" not in json.dumps(out) and "undefined" not in json.dumps(out)


def test_derivations_on_the_site_equal_the_wiki_source():
    sys.path.insert(0, str(ROOT / "tools"))
    import derive_page
    want = derive_page.parse(derive_page.SRC.read_text(encoding="utf-8"))
    text = (ROOT / "docs/derive-data.js").read_text(encoding="utf-8")
    assert json.loads(text[text.index("{"):text.rindex("}") + 1]) == want      # stale: run `make build`
    assert [s["n"] for s in want["sections"]] == list(range(1, 15))
    assert all(any(b["t"] == "math" for b in s["blocks"]) for s in want["sections"])


@pytest.mark.parametrize("pose", [{"M4": 120.0, "M3": 40.0, "M2": 20.0}, {"M4": 70.0, "M3": 25.0, "M2": -35.0}, {"M4": 200.0, "M3": 100.0, "M2": 10.0}])
def test_tilted_poses_equal_the_kinematics_and_the_fit_model(pose):
    """With tilt: the page's angles and azimuths equal gantry.kinematics, and its BRDF equals fit.ggx."""
    from opengonio.gantry.config import load_config
    from opengonio.gantry.kinematics import brdf_coords
    cfg = load_config()
    c = brdf_coords(cfg, {**cfg.default_pose(), **pose})
    t = js(f"console.log(JSON.stringify(L.terms({pose['M4']},{pose['M3']},0.2,0.3,0,{pose['M2']})))")
    assert t["theta_i"] == pytest.approx(c.theta_i, abs=1e-6) and t["theta_r"] == pytest.approx(c.theta_r, abs=1e-6)
    assert t["dphi"] == pytest.approx(c.delta_phi if hasattr(c, "delta_phi") else abs((c.phi_r - c.phi_i + 180.0) % 360.0 - 180.0), abs=1e-6)
    ti, tr, dp = math.radians(c.theta_i), math.radians(c.theta_r), math.radians(c.phi_r - c.phi_i)
    wi = np.array([math.sin(ti), 0.0, math.cos(ti)])
    wo = np.array([math.sin(tr) * math.cos(dp), math.sin(tr) * math.sin(dp), math.cos(tr)])
    assert t["f"] == pytest.approx(float(fit.ggx(wi, wo, 0.2, 0.3, 0.0)), rel=1e-9)


def test_lamp_intensity_cancels_in_the_ratio():
    a, b = js("console.log(JSON.stringify([0.5,2].map(I=>L.measure(70,25,0.2,0.3,0,0,false,I))))")
    assert b["S"] > 3 * a["S"]                                         # four times the light: about four times the counts
    assert a["f_back"] == pytest.approx(b["f_back"], abs=2e-3) and b["f_back"] == pytest.approx(b["f"], abs=1e-3)


def test_lambert_preset_is_rho_over_pi():
    t = js("console.log(JSON.stringify(L.terms(70,25,0.5,1,0,0,true)))")
    assert t["f"] == pytest.approx(0.5 / math.pi) and t["spec"] == 0


def test_example_materials_are_the_simulators():
    from opengonio.render.material import SIM_TRUTH
    text = (ROOT / "docs/derive-data.js").read_text(encoding="utf-8")
    mats = {m["name"]: m for m in json.loads(text[text.index("{"):text.rindex("}") + 1])["materials"]}
    assert set(mats) == set(SIM_TRUTH)
    for k, v in SIM_TRUTH.items():
        assert (mats[k]["base"], mats[k]["rough"], mats[k]["metal"], mats[k]["lambert"]) == (v["base_color"], v["roughness"], v["metallic"], bool(v.get("lambert")))


def test_readout_lists_every_angle_and_material_value():
    rows = dict((k, v) for k, v in js("console.log(JSON.stringify(L.readout({M4:70,M3:25,M2:10,I:1,base:0.2,rough:0.3,metal:0,name:'plastic'})))") if v)
    for k in ("Light direction l", "Eye direction v (camera)", "Surface normal n", "Angle of incidence θi", "Viewing angle θr", "Base colour ρ", "Metallic m", "BRDF f", "Lamp intensity I"):
        assert k in rows, k
    assert "azimuth 70°" in rows["Light direction l"] and "altitude 10°" in rows["Surface normal n"] and "azimuth 0°" in rows["Eye direction v (camera)"]


def test_ray_tracing_converges_to_the_formula():
    """Derivation 14: 200 000 random rays rebuild the lobe and the fraction of light that leaves."""
    out = js("""const m={base:0.2,rough:0.6,metal:0}; const r=L.trace(40,m,200000,7); let worst=0;
      r.out.forEach((s,i)=>{const mean=L.inBand(40,m,s); if(mean>0.05) worst=Math.max(worst,Math.abs(r.est[i]/mean-1));});
      const g={base:0.2,rough:0.3,metal:0}, rg=L.trace(45,g,400000,5); let worstG=0, peak=0;
      rg.out.forEach((s,i)=>{const mean=L.inBand(45,g,s); if(mean>0.3) worstG=Math.max(worstG,Math.abs(rg.est[i]/mean-1)); if(rg.est[i]>rg.est[peak]) peak=i;});
      const mm={base:0.9,rough:0.3,metal:1}, lam={base:0.5,rough:1,metal:0,lambert:true};
      console.log(JSON.stringify({mc:r.albedo, quad:L.albedo(40,m), worst, worstG, peak:rg.out[peak], metal:[L.trace(30,mm,200000,3).albedo, L.albedo(30,mm)], lambert:L.trace(30,lam,100000,3).albedo}))""")
    assert out["mc"] == pytest.approx(out["quad"], rel=0.01)
    assert out["worst"] < 0.10
    assert out["worstG"] < 0.10 and -52 < out["peak"] < -42               # a glossy lobe too: peak near the mirror direction (-45)
    assert out["metal"][0] == pytest.approx(out["metal"][1], rel=0.01) and out["metal"][0] < 1.0
    assert out["lambert"] == pytest.approx(0.5, abs=1e-9)                   # an ideal diffuser returns exactly its albedo
