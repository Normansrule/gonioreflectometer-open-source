"""A passport as one printable page: card.html beside passport.json.

One file, no script, nothing fetched: it opens from a memory stick and prints on any paper (File > Print, or
"Save as PDF"). Every number on it is in passport.json; the card adds no number of its own. What a value rests on
(a rule, a model fit, networks that are not trained) is printed with it, and a simulated run says so at the top.
"""
from __future__ import annotations

import re
from html import escape

from . import features

STYLE = """
@page { size: A5; margin: 12mm; }
* { box-sizing: border-box; }
body { margin: 0; padding: 24px; font: 15px/1.45 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #14120f; background: #fff; }
main { max-width: 36rem; margin: 0 auto; }
header { border-bottom: 2px solid #14120f; padding-bottom: 8px; margin-bottom: 12px; }
.kind { font-size: 12px; letter-spacing: .08em; text-transform: uppercase; margin: 0; }
h1 { font-size: 24px; line-height: 1.2; margin: 2px 0 0; overflow-wrap: anywhere; }
h2 { font-size: 12px; letter-spacing: .08em; text-transform: uppercase; margin: 16px 0 4px; }
p { margin: 0 0 8px; }
.flag { border: 2px solid #14120f; padding: 6px 10px; font-weight: 700; margin: 0 0 12px; }
.finish { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; margin: 0 0 4px; }
.finish strong { font-size: 28px; line-height: 1.1; text-transform: capitalize; }
.scale { display: flex; gap: 3px; list-style: none; margin: 0 0 8px; padding: 0; }
.scale li { flex: 1; border: 1.5px solid #14120f; font-size: 11px; text-align: center; padding: 3px 0; }
.scale li.on { background: #14120f; color: #fff; font-weight: 700; }
.say { font-size: 17px; }
dl { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 16px; margin: 0; }
dl div { display: flex; justify-content: space-between; gap: 12px; border-bottom: 1px solid #9a948a; padding: 4px 0; }
dt { color: #3a362f; }
dd { margin: 0; font-variant-numeric: tabular-nums; font-weight: 600; text-align: right; }
ol, ul { margin: 0; padding-left: 20px; }
.next { columns: 2; column-gap: 24px; font-variant-numeric: tabular-nums; }
.small { font-size: 12.5px; color: #3a362f; }
.swatch { display: inline-block; width: 12px; height: 12px; border: 1px solid #14120f; vertical-align: -1px; margin-right: 4px; }
@media print { body { padding: 0; } main { max-width: none; } .flag, .scale li.on { -webkit-print-color-adjust: exact; print-color-adjust: exact; } h2, .finish, dl div, li { break-inside: avoid; } }
"""


def _span(pair) -> str:
    return f"{pair[0]:g}° to {pair[1]:g}°"


def _rows(pairs) -> str:
    return "<dl>" + "".join(f"<div><dt>{escape(k)}</dt><dd>{v}</dd></div>" for k, v in pairs) + "</dl>"


def card_html(p: dict) -> str:
    """The card for one passport (the dict in passport.json). Text from the passport is escaped."""
    scan, feat, fin, pbr, cover = p["scan"], p["features"], p.get("finish"), p.get("pbr"), p["coverage"]
    name = escape(str(p["sample"]))                                      # every value below is a number formatted here, or escaped
    out = ["<!doctype html>", '<html lang="en"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           f"<title>Material passport card: {name}</title>", f"<style>{STYLE}</style></head><body><main>",
           f'<header><p class="kind">OpenGonio · material passport card</p><h1>{name}</h1></header>']
    if scan.get("simulated"):
        out.append('<p class="flag">Simulated machine: not a measurement. No real surface was looked at.</p>')
    if fin:
        level, steps = int(fin["level"]), fin.get("scale") or features.LEVELS
        near = f'; close to {escape(str(fin["near"]))}, another fit could give either' if fin.get("near") else ""
        out.append(f'<div class="finish"><strong>{escape(fin["class"])}</strong><span>finish, step {level + 1} of {len(steps)}{near}</span></div>')
        on = ' class="on"'
        out.append('<ol class="scale" aria-label="Finish scale, dull to mirror">'
                   + "".join(f"<li{on if k == level else ''}>{escape(n)}</li>" for k, n in enumerate(steps)) + "</ol>")
    else:
        out.append('<div class="finish"><strong>No finish</strong><span>the run covers too little of the hemisphere</span></div>')
    out.append(f'<p class="say">{escape(p["description"])}</p>')

    num = lambda v, d=2, unit="": "not given" if v is None else f"{v:.{d}f}{unit}"                         # noqa: E731
    width = feat.get("highlight_width_deg")
    pairs = [("Gloss share (brightest 1 %)", num(feat["top1_share"], 3)),
             ("Highlight half-width", num(width, 1, "°") if width is not None
              else "not resolved" if feat.get("highlight_resolved") is False else "no highlight stands out"),
             ("Rise toward grazing", num(feat["grazing_rise"], 2, "×"))]
    if pbr:
        pairs += [("Roughness", num(pbr["roughness"])), ("Metallic", num(pbr["metallic"])), ("Base level", num(pbr["base"]))]
    if p.get("colors"):
        c = p["colors"]
        code = str(c["base_srgb"])
        patch = f'<span class="swatch" style="background:{code}"></span>' if re.fullmatch(r"#[0-9A-Fa-f]{6}", code) else ""   # nothing else enters a style
        pairs.append(("Base colour", f'{patch}{escape(str(c["name"]))}' + (f" {code}" if patch else "")))             # a code that is not one is not shown
    out += ["<h2>Values</h2>", _rows(pairs)]
    if feat.get("highlight_note"):
        out.append(f'<p class="small">Highlight half-width {escape(feat["highlight_note"])}.</p>')
    if not pbr:
        out.append(f'<p class="small">Roughness, metallic and base level: not given. {escape(p.get("pbr_missing") or "no model fit")}.</p>')

    r2 = p["fit"]["r2_log"]
    left = f', {scan["left_out"]} left out (no usable value)' if scan["left_out"] else ""
    out += ["<h2>Scan</h2>", _rows([
        ("Directions used", escape(f'{scan["samples"]}{left}')), ("Within 5° of the mirror direction", escape(str(scan["near_mirror"]))),
        ("Half angle covered", _span(cover["theta_h_deg"])), ("Difference angle covered", _span(cover["theta_d_deg"])),
        ("Networks agree to (mean spread)", num(scan["mean_spread"], 3)),
        ("Fit on rows not trained on (R² of log)", num(r2, 2))])]

    nxt = p.get("next_directions") or []
    if nxt:
        out += ["<h2>Next directions</h2>",
                '<p class="small">Where the five networks disagree most. Lamp and camera from the surface normal, then the turn between them.</p>',
                '<ol class="next">' + "".join(f'<li>lamp {d["theta_i"]:g}°, camera {d["theta_r"]:g}°, turn {d["delta_phi"]:g}°</li>' for d in nxt[:8]) + "</ol>"]

    built = [k.split("_", 1)[1].replace("_", " ") for k, v in p["stages"].items() if v.startswith("built")]
    missing = [k.split("_", 1)[1].replace("_", " ") for k, v in p["stages"].items() if v.startswith("not trained")]
    out += ["<h2>What this rests on</h2>", '<ul class="small">',
            f"<li>Built: {escape(', '.join(built))}. Five small networks trained on this run only.</li>"]
    if missing:
        out.append(f"<li>Not trained: {escape(', '.join(missing))} (they need the MERL tables). "
                   "Finish comes from a rule, roughness and metallic from a model fit, substance is left empty.</li>")
    out.append("<li>Not measured: gloss units, haze, colour under a standard light, direction-dependent (brushed) surfaces. "
               "The finish bounds are design values, not yet tuned on measured samples.</li>")
    if scan.get("relative"):
        out.append("<li>Relative values: no white reference, so shapes and ratios hold but levels do not.</li>")
    out += ["</ul>", '<p class="small">Every number here is in passport.json in the same folder.</p>', "</main></body></html>"]
    return "\n".join(out) + "\n"
