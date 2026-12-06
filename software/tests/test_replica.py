"""`opengonio replica`: the scan's textured mesh and the machine's fit in one file, with what limits how real it looks."""
import json

import numpy as np
import pytest

from opengonio import replica
from opengonio.cli import main
from opengonio.render.gltf import read_glb, write_glb
from opengonio.render.material import Material
from opengonio.render.mesh import uv_sphere


def _scan(tmp_path, held=0.031, coverage=0.94):
    d = tmp_path / "scan"
    d.mkdir()
    m = uv_sphere(20.0, 12, 24, name="textured")
    uv = np.zeros((len(m.positions), 2))
    from opengonio.imageio import write_png
    write_png(d / "albedo.png", (np.ones((8, 8, 3)) * 128).astype(np.uint8))
    write_glb(d / "textured.glb", m, Material("scan", (1.0, 1.0, 1.0), 1.0, 0.0, "scan texture"), uv=uv, png=(d / "albedo.png").read_bytes())
    (d / "texture.json").write_text(json.dumps({"held_out_error": held, "coverage": coverage, "views_used": 60, "lighting": "kept"}), encoding="utf-8")
    return d


def _fit(tmp_path, relative=False, rms=1.4):
    d = tmp_path / "run"
    d.mkdir()
    (d / "fit.json").write_text(json.dumps({"base_color": 0.2, "roughness": 0.31, "metallic": 0.0, "rms_pct_of_peak": rms,
                                            "holdout": {"rms_pct_of_peak": 1.9}, "provenance": {"relative_only": relative, "simulated": True}}), encoding="utf-8")
    return d


def test_replica_joins_the_scan_and_the_fit_and_keeps_the_picture(tmp_path):
    scan, run = _scan(tmp_path), _fit(tmp_path)
    assert main(["replica", str(scan), "--fit", str(run), "--out", str(tmp_path / "rep")]) == 0
    doc, _ = read_glb(tmp_path / "rep" / "replica.glb")
    pbr = doc["materials"][0]["pbrMetallicRoughness"]
    assert pbr["roughnessFactor"] == 0.31 and pbr["metallicFactor"] == 0.0 and "baseColorTexture" in pbr      # colour: the scan; gloss: the fit
    assert doc["images"][0]["mimeType"] == "image/png" and doc["accessors"] == read_glb(scan / "textured.glb")[0]["accessors"]
    rep = json.loads((tmp_path / "rep" / "replica.json").read_text(encoding="utf-8"))
    assert rep["colour"]["held_out_error"] == 0.031 and rep["gloss"]["holdout_rms_pct_of_peak"] == 1.9 and rep["simulated"] is True
    assert rep["verdict"] == "not measured against the real object" and len(rep["limits"]) >= 4
    assert any("one roughness for the whole object" in t for t in rep["limits"])


def test_replica_says_what_is_missing_instead_of_guessing(tmp_path, capsys):
    scan = _scan(tmp_path)
    (scan / "texture.json").unlink()
    assert main(["replica", str(scan), "--fit", str(_fit(tmp_path, relative=True)), "--out", str(tmp_path / "rep")]) == 0
    rep = json.loads((tmp_path / "rep" / "replica.json").read_text(encoding="utf-8"))
    assert rep["colour"]["held_out_error"] is None and any("--holdout" in t for t in rep["todo"])
    assert any("white reference" in t for t in rep["todo"])                      # the fit was to relative values
    assert main(["replica", str(tmp_path / "nothing"), "--fit", str(tmp_path / "run"), "--out", str(tmp_path / "x")]) == 2
    assert "scan texture" in capsys.readouterr().err


def test_replica_keeps_a_roughness_map_and_reports_how_much_of_it_was_measured(tmp_path):
    scan, run = _scan(tmp_path), _fit(tmp_path)
    m = uv_sphere(20.0, 12, 24, name="textured")
    png = (scan / "albedo.png").read_bytes()
    write_glb(scan / "textured.glb", m, Material("scan", (1.0, 1.0, 1.0), 0.31, 0.0, "scan texture"), uv=np.zeros((len(m.positions), 2)), png=png, mr_png=png)
    (scan / "texture.json").write_text(json.dumps({"held_out_error": 0.03, "coverage": 0.9, "gloss": {"measured_pct": 38.1, "fallback": 0.4, "median": 0.45,
                                                    "fallback_from": "the median of the measured texels", "held_out_error": {"with_highlights": 0.011, "matte_only": 0.026}}}), encoding="utf-8")
    assert main(["replica", str(scan), "--fit", str(run), "--out", str(tmp_path / "rep")]) == 0
    pbr = read_glb(tmp_path / "rep" / "replica.glb")[0]["materials"][0]["pbrMetallicRoughness"]
    assert pbr["roughnessFactor"] == 1.0 and pbr["metallicRoughnessTexture"] == {"index": 1}       # the map stands; the fit does not flatten it
    rep = json.loads((tmp_path / "rep" / "replica.json").read_text(encoding="utf-8"))
    assert rep["gloss"]["map"]["measured_pct"] == 38.1 and rep["gloss"]["map"]["held_out_error"]["with_highlights"] == 0.011
    assert not any("one roughness for the whole object" in t for t in rep["limits"])
    assert any("38.1 %" in t for t in rep["limits"]) and any("--fit" in t and "--gloss" in t for t in rep["todo"])   # the unmeasured part should take the fit
