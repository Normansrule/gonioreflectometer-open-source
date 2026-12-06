"""A replica of a scanned object for AR / VR: the scan's shape and colour, the machine's gloss, one file.

    opengonio replica <scan folder> --fit <run folder> --out <folder>

    <scan folder>   textured.glb and texture.json from `opengonio scan texture` (shape, colour picture)
    <run folder>    fit.json from `opengonio fit` (roughness, metallic of the material)
    writes          replica.glb   the scan's mesh and picture with the fit's roughness and metallic
                    replica.json  what is known about how close it is, what limits it, what to do next

The report does not give a "realism" number: nothing here compares the replica with the real object under the room's
light. It lists the errors that were measured (colour on photos held out of the bake, gloss on poses held out of the
fit) and the limits of the model, so the reader can see what stands between this file and the real thing.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

from .render.gltf import read_glb
from .runrecord import write_json_atomic

LIMITS = [
    "one roughness for the whole object: a worn rim or a matte base looks as glossy as the rest",
    "no transparency and no light travelling inside the surface (glass, liquids, wax, skin, thin porcelain)",
    "grey gloss: the fit uses one camera channel, so a coloured metal's reflection takes its colour from the picture only",
    "the colour picture is the camera's signal, not an absolute reflectance, unless the scan was lit and corrected for it",
    "shape from silhouettes: hollows the outline never shows (the inside of a cup) are filled unless `scan hull --refine` found them",
    "in a headset: the surroundings the object reflects are drawn or estimated, not the real room in detail",
]


def _pad(b: bytes, fill: bytes) -> bytes:
    return b + fill * (-len(b) % 4)


def build(scan: str | Path, fit: str | Path, out: str | Path) -> dict:
    scan, fit, out = Path(scan), Path(fit), Path(out)
    src = scan / "textured.glb"
    if not src.is_file():
        raise FileNotFoundError(f"no {src}: run `opengonio scan texture --out {scan}` first")
    fj = fit / "fit.json" if fit.is_dir() else fit
    if not fj.is_file():
        raise FileNotFoundError(f"no {fj}: run `opengonio fit {fit}` first")
    f = json.loads(fj.read_text(encoding="utf-8"))
    tex = json.loads((scan / "texture.json").read_text(encoding="utf-8")) if (scan / "texture.json").is_file() else {}
    doc, binary = read_glb(src)
    mat = doc["materials"][0]
    pbr = mat.setdefault("pbrMetallicRoughness", {})
    gmap = tex.get("gloss") if "metallicRoughnessTexture" in pbr else None      # a roughness per texel (scan texture --gloss)
    pbr["metallicFactor"] = float(f["metallic"])
    pbr["roughnessFactor"] = 1.0 if gmap is not None or "metallicRoughnessTexture" in pbr else float(f["roughness"])
    mat["name"] = "replica"
    prov = f.get("provenance") or {}
    mat.setdefault("extras", {})["opengonio"] = {"source": "opengonio replica", "colour": "scan texture", "gloss": f"fit of {fit.name}",
                                                  "simulated": bool(prov.get("simulated"))}
    js = _pad(json.dumps(doc, separators=(",", ":")).encode("utf-8"), b" ")
    out.mkdir(parents=True, exist_ok=True)
    (out / "replica.glb").write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(binary)) + struct.pack("<I4s", len(js), b"JSON") + js
                                      + struct.pack("<I4s", len(binary), b"BIN\x00") + binary)
    hold = f.get("holdout") or {}
    todo = []
    if tex.get("held_out_error") is None:
        todo.append("colour error unknown: bake again with `opengonio scan texture --holdout 8` so every eighth photo checks the picture")
    if prov.get("relative_only"):
        todo.append("the fit was to relative values: capture and calibrate the white reference, then fit again, for an absolute base colour and a trustworthy gloss level")
    if hold.get("rms_pct_of_peak") is None:
        todo.append("gloss error on held-out poses unknown: fit a run with more poses (`opengonio capture adaptive`)")
    if "metallicRoughnessTexture" not in pbr:
        todo.append("gloss that varies over the surface: bake with `opengonio scan texture --gloss --fit <run>` for a roughness per texel where the photos show a highlight")
    elif gmap is not None and "fit" not in str(gmap.get("fallback_from", "")):
        todo.append("the unmeasured part of the roughness map holds a placeholder: bake again with `opengonio scan texture --gloss --fit <run>` so it takes the machine's fit")
    todo.append("compare with the real object: photograph it and the replica side by side under one lamp; that test is not automated here")
    rep = {"files": ["replica.glb", "replica.json"], "scan": str(scan), "fit": str(fj), "simulated": bool(prov.get("simulated")),
           "colour": {"held_out_error": tex.get("held_out_error"), "coverage": tex.get("coverage"), "views_used": tex.get("views_used"),
                      "lighting": tex.get("lighting"), "meaning": "root-mean-square difference between the baked picture and photos kept out of the bake, on a 0 to 1 signal"},
           "gloss": {"roughness": float(f["roughness"]), "metallic": float(f["metallic"]), "fit_rms_pct_of_peak": f.get("rms_pct_of_peak"),
                     "holdout_rms_pct_of_peak": hold.get("rms_pct_of_peak"), "relative_only": bool(prov.get("relative_only")),
                     "map": gmap,
                     "meaning": "how far the Lambert + GGX model is from the measured reflectance, as a percentage of its peak; map: the roughness per "
                                "texel from the scan's photos, with its error on photos kept out of the bake"},
           "verdict": "not measured against the real object",
           "limits": ([f"roughness is measured on {gmap.get('measured_pct')} % of the surface, where the scan caught a highlight; the rest holds one value"]
                      if gmap is not None else LIMITS[:1]) + LIMITS[1:], "todo": todo,
           "view": "website: AR and VR, lesson 8 (Hold it), Load your scan (.glb)"}
    write_json_atomic(out / "replica.json", rep)
    return rep
