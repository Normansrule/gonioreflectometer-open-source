"""passport.json for a run, and the change between two passports.

    opengonio passport make data/<run>         -> data/<run>/passport/: passport.json, card.html (printable),
                                                  description.txt, material.gltf, Unity and Unreal values, ensemble/
    opengonio passport diff data/<a> data/<b>  the same object at two dates: gloss, roughness, finish level, colour

What each entry rests on is written into the file ("stages"): stage 1 and the fixed formulas are built; the lobe
classifier, the material classifier and the parameter experts need the MERL tables to train and are not trained,
so finish comes from a rule, the rendering parameters from the model fit the project already has, and substance
is left empty.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

from .. import fit as _fit
from ..gantry.config import load_config
from . import card, describe, ensemble, features, halfdiff, planner

STAGES = {
    "s0_encode": "built", "s1_ensemble": "built",
    "s2_planner": "built; chooses the shots of `opengonio capture active`, tried on the simulated machine only",
    "s3_lobe_classifier": "not trained (needs the MERL tables); lobes come from the percentile rule that defines its labels",
    "s4_material_classifier": "not trained (needs the MERL tables); finish from a rule, metallic from the model fit, substance empty",
    "s5_parameters": "not trained (needs the MERL tables); roughness, metallic and base from the project's GGX fit",
    "s6_description": "built", "s7_export": "passport.json, description.txt, material.gltf, Unity and Unreal values, a printable card; no audio file",
}


def _write(path: Path, text: str) -> None:
    """Whole file or nothing: write beside it, then rename over it."""
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def read(run) -> dict:
    path = Path(run) / "passport" / "passport.json"
    if not path.is_file():
        raise ValueError(f"{run} has no passport yet; make one with `opengonio passport make {run}`")
    return json.loads(path.read_text(encoding="utf-8"))


NEED_DEG = {"theta_h_deg": 30.0, "theta_d_deg": 20.0, "phi_d_deg": 30.0}     # spread of the three angles a run must cover


def coverage(angles) -> dict:
    """How much of the hemisphere the rows cover, in the three angles the networks see. A mirror sweep or an
    in-plane grid stays in one plane; asked about the rest the networks would be guessing."""
    th, td, pd = (np.degrees(x) for x in halfdiff.encode(*np.asarray(angles, float).T))
    spans = {"theta_h_deg": [round(float(th.min()), 1), round(float(th.max()), 1)],
             "theta_d_deg": [round(float(td.min()), 1), round(float(td.max()), 1)],
             "phi_d_deg": [round(float(pd.min()), 1), round(float(pd.max()), 1)]}
    short = [k for k, need in NEED_DEG.items() if spans[k][1] - spans[k][0] < need]
    return {**spans, "enough": not short, "short_in": short}


def simulated(run: Path) -> bool | None:
    """Whether the run was made on the simulated machine, from its own record; None when the folder does not say."""
    try:
        if (run / "manifest.json").is_file():
            device = (json.loads((run / "manifest.json").read_text(encoding="utf-8")).get("camera") or {}).get("device")
            return None if device is None else str(device).startswith("sim:")
        for name in ("adaptive.json", "active.json"):
            if (run / name).is_file():
                flag = json.loads((run / name).read_text(encoding="utf-8")).get("simulated")
                return None if flag is None else bool(flag)
    except (OSError, ValueError):
        pass
    return None


def make(run, cfg=None) -> dict:
    run = Path(run)
    sim = simulated(run)
    angles, values, left_out, relative = ensemble.read_rows(run)
    ens = ensemble.fit_ensemble(angles, values, scale=ensemble.working_scale(values))
    feat = features.summary(ens, angles)
    cover = coverage(angles)
    deg = np.degrees(angles)
    model = None
    if not relative:                                                         # levels need a white reference; shapes do not
        model = _fit.fit({"theta_i": deg[:, 0], "phi_i": deg[:, 1], "theta_r": deg[:, 2], "phi_r": deg[:, 3], "f": values.mean(1)})
    colours = None
    if values.shape[1] == 3 and not relative:
        base = np.array(feat["base_per_sr"]) * np.pi                       # a matte surface of albedo rho reflects rho / pi
        srgb = describe.to_srgb(base / max(base.max(), 1.0))
        colours = {"base_srgb": describe.hex_code(srgb), "name": describe.colour_name(srgb),
                   "highlight_srgb": describe.hex_code(describe.to_srgb(np.array(feat["highlight_per_sr"]) / max(feat["highlight_per_sr"])))}
    metallic = bool(model and model["metallic"] >= 0.5)
    if cover["enough"]:
        finish = feat["finish"]
        text = describe.sentence(finish["class"], colours["name"] if colours else None, None, metallic)
        if finish["near"]:
            text += f" Finish close to {finish['near']}: another fit of the same run could give either."
    else:
        finish = None
        text = ("No description: this run looks at one small part of the hemisphere (" + ", ".join(
            f"{k[:-4].replace('_', ' ')} {cover[k][0]:g} to {cover[k][1]:g} degrees" for k in cover["short_in"])
            + "). Capture an isotropic, adaptive or active run.")
    if sim:
        text = "Simulated: " + text                                          # the sentence travels without its file
    pool = planner.candidates(cfg or load_config().with_phase(9))
    have = {tuple(round(float(v), 4) for v in (min(a[0], a[2]), max(a[0], a[2]), abs((a[3] - a[1] + 180) % 360 - 180))) for a in deg}
    picks = planner.next_directions(ens, pool, have, 16)
    spread = ens.predict(planner.node_angles([n for n, _ in picks]))[1].mean(1)
    levels = ("peak_per_sr", "base_per_sr", "highlight_per_sr")             # meaningless without a white reference
    out = {
        "sample": run.name,
        "scan": {"samples": int(len(angles)), "left_out": left_out, "relative": relative, "simulated": sim, "channels": int(values.shape[1]),
                 "mean_spread": feat["mean_spread"], "near_mirror": int((np.degrees(halfdiff.encode(*angles.T)[0]) < 5.0).sum()),
                 "note": "near_mirror: rows within 5 degrees of the mirror direction; with few of them the highlight is under-read"},
        "coverage": cover,
        "finish": finish,
        "metallic": {"value": metallic, "from": "GGX fit (metallic >= 0.5)"} if model else None,
        "substance": None,
        "colors": colours,
        "pbr": {"roughness": model["roughness"], "metallic": model["metallic"], "base": model["base_color"],
                "from": "GGX fit of the project (opengonio fit), on the mean of the channels"} if model else None,
        "features": {k: (None if relative and k in levels else feat[k])
                     for k in ("top1_share", "peak_per_sr", "highlight_width_deg", "highlight_width_raw_deg", "highlight_resolved", "highlight_note",
                               "base_per_sr", "highlight_per_sr", "grazing_rise", "lobes")},
        "description": text,
        "fit": {"r2_log": None if ens.r2_log is None else round(ens.r2_log, 4), "on": "rows each network did not train on",
                "epochs": [log["best_epoch"] for log in ens.logs]},
        "next_directions": [{"theta_i": n[0], "theta_r": n[1], "delta_phi": n[2], "spread": round(float(s), 4)} for (n, _), s in zip(picks, spread)],
        "stages": STAGES,
    }
    if relative:
        out["pbr_missing"] = ("no white reference: the values are camera signal on an unknown scale. Run `opengonio capture white` and "
                              "`opengonio calibrate white <folder>`, then capture again")
    if not all(np.isfinite(v) for v in (feat["top1_share"], feat["peak_per_sr"], feat["mean_spread"])):
        raise ValueError(f"{run.name}: the networks did not give finite numbers; no passport written")
    folder = run / "passport"
    ens.save(folder / "ensemble")
    _write(folder / "passport.json", json.dumps(out, indent=1, allow_nan=False))
    (folder / "description.txt").write_text(text + "\n", encoding="utf-8")
    _write(folder / "card.html", card.card_html(out))
    for name in ("material.gltf", "unity_material.json", "unreal_material.json"):
        (folder / name).unlink(missing_ok=True)                              # never leave an older run's export beside a new passport
    if model:
        b = model["base_color"]
        rgb = [b, b, b] if colours is None else [round(float(int(colours["base_srgb"][k:k + 2], 16)) / 255, 4) for k in (1, 3, 5)]
        gltf = {"asset": {"version": "2.0", "generator": "opengonio passport"},
                "materials": [{"name": run.name, "pbrMetallicRoughness": {"baseColorFactor": [*rgb, 1.0], "metallicFactor": model["metallic"],
                                                                          "roughnessFactor": model["roughness"]}}]}
        (folder / "material.gltf").write_text(json.dumps(gltf, indent=1), encoding="utf-8")
        note = "from the GGX fit; Unity: URP Lit, metallic workflow, smoothness = 1 - roughness; Unreal: Specular left at its default 0.5"
        (folder / "unity_material.json").write_text(json.dumps({"shader": "Universal Render Pipeline/Lit", "_BaseColor": [*rgb, 1.0],
            "_Metallic": model["metallic"], "_Smoothness": round(1 - model["roughness"], 3), "note": note}, indent=1), encoding="utf-8")
        (folder / "unreal_material.json").write_text(json.dumps({"BaseColor": rgb, "Metallic": model["metallic"],
            "Roughness": model["roughness"], "Specular": 0.5, "note": note}, indent=1), encoding="utf-8")
    return out


def diff(before, after) -> dict:
    """What changed between two passports of one object (run folders that hold passport/passport.json)."""
    a, b = read(before), read(after)
    if not (a.get("finish") and b.get("finish")):
        who = [p["sample"] for p in (a, b) if not p.get("finish")]
        return {"before": a["sample"], "after": b["sample"],
                "verdict": f"cannot compare: {' and '.join(dict.fromkeys(who))} covers too little of the hemisphere for a finish"}
    gloss = b["features"]["top1_share"] - a["features"]["top1_share"]
    both = bool(a.get("pbr") and b.get("pbr"))
    rough = b["pbr"]["roughness"] - a["pbr"]["roughness"] if both else None
    wa, wb = a["features"]["highlight_width_deg"], b["features"]["highlight_width_deg"]
    seen = wa is not None and wb is not None                     # None: no highlight, or the run's shots could not carry its width
    width = wb - wa if seen else None
    de = None
    if a["colors"] and b["colors"]:
        rgb = lambda p: [int(p["colors"]["base_srgb"][k:k + 2], 16) / 255 for k in (1, 3, 5)]     # noqa: E731
        de = round(describe.delta_e(rgb(a), rgb(b)), 2)
    words = []
    if gloss < -0.01 or (rough is not None and rough > 0.05):
        words.append("gloss loss")
    if gloss > 0.01 or (rough is not None and rough < -0.05):
        words.append("gloss gain")
    if de is not None and de > 2.0:
        words.append("colour shift")
    return {"before": a["sample"], "after": b["sample"], "delta_gloss": round(gloss, 4),
            "delta_roughness": None if rough is None else round(rough, 3),
            "delta_highlight_width_deg": None if width is None else round(width, 2), "finish_levels": b["finish"]["level"] - a["finish"]["level"], "delta_e": de,
            "delta_e_formula": "CIE 1976 distance in CIELAB (not CIEDE2000)",
            "verdict": ", ".join(words) if words else "no change found",
            "note": "limits are first guesses (gloss share 0.01, roughness 0.05, colour 2.0); not yet checked on changed samples"
                    + ("" if both else "; one run is relative (no white reference): roughness is not compared")
                    + ("" if seen else "; highlight width not compared: not resolved, or no highlight, in one of the runs")}
