"""Materials for games: a small gallery in the model the machine fits, and the same material typed into each engine.

What a fit gives (base colour, roughness, metallic; material.py) is what a game engine's standard material takes
[T35][T40]. The gallery shows the range of that model on a row of balls in the AR / VR trainer (docs/og/xr.js,
lesson 6) and gives, per material, the lines that set it in Unity, Unreal, Godot, three.js and glTF.

Where the numbers come from:
  base colour   simulated samples: sim.py (render/material.py SIM_TRUTH).
                metals and the grey non-metals: the measured base colours Epic publishes [T46], linear RGB.
  roughness     simulated samples: sim.py. Everything else: an example value, not a measurement. Roughness is what
                this machine is for: measure the surface, `opengonio fit`, and use that value instead.
  metallic      1 for a bare metal, 0 for everything else.

The snippets are written from each engine's documented property names; they have not been run in the engines here.
"""
from __future__ import annotations

import json

from .material import SIM_TRUTH

EXAMPLE = "example value, not a measurement"
SIMULATED = "simulated sample (sim.py)"
EPIC = "measured base colour, Epic Games [T46]"


def _sim(key: str, name: str, games: str) -> dict:
    t = SIM_TRUTH[key]
    return {"id": key, "name": name, "base_color": [t["base_color"]] * 3, "roughness": t["roughness"], "metallic": t["metallic"],
            "base_source": SIMULATED, "roughness_source": SIMULATED, "games": games}


def _epic(key: str, name: str, rgb, roughness: float, metallic: float, games: str) -> dict:
    return {"id": key, "name": name, "base_color": [float(c) for c in rgb], "roughness": roughness, "metallic": metallic,
            "base_source": EPIC, "roughness_source": EXAMPLE, "games": games}


GALLERY: list[dict] = [
    _sim("plastic", "Glossy plastic", "Props, casings, toys, interface panels: a clear highlight on a coloured body."),
    _sim("paper", "Paper", "Posters, books, cardboard: almost no highlight, so the texture carries the look."),
    _sim("matte", "Matte grey", "A neutral ball for checking a scene's lighting and exposure before the art goes in."),
    _epic("gold", "Gold", (1.000, 0.766, 0.336), 0.25, 1.0, "Coins, jewellery, trim: the colour is in the reflection, there is no diffuse part."),
    _epic("copper", "Copper", (0.955, 0.637, 0.538), 0.35, 1.0, "Pipes, wiring, cookware; raise the roughness and darken the base colour for an aged surface."),
    _epic("iron", "Iron", (0.560, 0.570, 0.580), 0.5, 1.0, "Weapons, tools, machinery: a broad, soft highlight."),
    _epic("aluminium", "Aluminium", (0.913, 0.921, 0.925), 0.3, 1.0, "Vehicle and aircraft panels, laptop bodies."),
    _epic("chromium", "Polished chrome", (0.550, 0.556, 0.554), 0.08, 1.0, "Car trim, taps, mirror balls: needs reflections of the scene (probes or ray tracing) to read as metal."),
    _epic("concrete", "Fresh concrete", (0.51, 0.51, 0.51), 0.9, 0.0, "Buildings, pavements: large rough surfaces that set a level's overall brightness."),
    _epic("charcoal", "Charcoal", (0.02, 0.02, 0.02), 1.0, 0.0, "The darkest base colour a real surface has: a floor for dark materials, below it they stop receiving light."),
]


def srgb(c: float) -> float:
    """Linear value -> sRGB-encoded value (IEC 61966-2-1), 4 decimals: what a colour picker or a `Color` field takes."""
    c = min(max(float(c), 0.0), 1.0)
    return round(12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055, 4)


def snippets(m: dict) -> dict[str, str]:
    """The material in each engine's own property names and units. Linear base colour where the engine takes linear
    (Unreal FLinearColor, three.js setRGB, glTF), sRGB where it takes a colour field (Unity, Godot)."""
    r, g, b = m["base_color"]
    sr, sg, sb = (srgb(c) for c in m["base_color"])
    ro, me = m["roughness"], m["metallic"]
    f = lambda v: f"{v:g}"                                    # noqa: E731
    return {
        "Unity (URP Lit, C#)": (
            "var m = GetComponent<Renderer>().material;            // Universal Render Pipeline, Lit shader\n"
            f'm.SetColor("_BaseColor", new Color({f(sr)}f, {f(sg)}f, {f(sb)}f));   // sRGB of linear ({f(r)}, {f(g)}, {f(b)})\n'
            f'm.SetFloat("_Smoothness", {f(round(1 - ro, 4))}f);                   // 1 - roughness\n'
            f'm.SetFloat("_Metallic", {f(me)}f);'),
        "Unreal (C++)": (
            "// a Material whose BaseColor, Roughness and Metallic inputs are parameters with these names\n"
            "UMaterialInstanceDynamic* M = Mesh->CreateDynamicMaterialInstance(0);\n"
            f'M->SetVectorParameterValue(TEXT("BaseColor"), FLinearColor({f(r)}f, {f(g)}f, {f(b)}f));   // linear\n'
            f'M->SetScalarParameterValue(TEXT("Roughness"), {f(ro)}f);\n'
            f'M->SetScalarParameterValue(TEXT("Metallic"), {f(me)}f);'),
        "Godot 4 (GDScript)": (
            "var m := StandardMaterial3D.new()\n"
            f"m.albedo_color = Color({f(sr)}, {f(sg)}, {f(sb)})   # sRGB of linear ({f(r)}, {f(g)}, {f(b)})\n"
            f"m.roughness = {f(ro)}\n"
            f"m.metallic = {f(me)}\n"
            "$MeshInstance3D.material_override = m"),
        "three.js": (
            "const m = new THREE.MeshStandardMaterial({               // r152 or newer: setRGB takes linear values\n"
            f"  color: new THREE.Color().setRGB({f(r)}, {f(g)}, {f(b)}), roughness: {f(ro)}, metalness: {f(me)} }});"),
        "glTF 2.0": (                                          # written out, so the page (og/xr.js snippets) can match it character for character
            "{\n" f' "name": {json.dumps(m["name"], ensure_ascii=False)},\n'
            f' "pbrMetallicRoughness": {{ "baseColorFactor": [{f(r)}, {f(g)}, {f(b)}, 1], "metallicFactor": {f(me)}, "roughnessFactor": {f(ro)} }}\n' "}"),
    }


def fit_entry(material) -> dict:
    """A fitted Material (material.py) as a gallery entry: the measured surface beside the examples (og/xr.js fitEntry)."""
    src = f"{material.source}" + ("; " + "; ".join(material.notes) if material.notes else "")
    return {"id": "fit", "name": "Your fit", "base_color": [float(c) for c in material.base_color], "roughness": float(material.roughness),
            "metallic": float(material.metallic), "base_source": src + "; grey unless a tint was given: the fit uses one camera channel",
            "roughness_source": src, "games": "The surface you measured, beside the examples: these three numbers are what the engine needs."}


def page_data(extra: list[dict] | None = None) -> list[dict]:
    """What docs/og/materials.js holds (tools/make_assets.py writes it): the gallery plus sRGB swatch and snippets.
    `extra`: entries to add after the examples (a fit, in `opengonio xr export`)."""
    return [{**m, "srgb": [srgb(c) for c in m["base_color"]], "snippets": snippets(m)} for m in [*GALLERY, *(extra or [])]]
