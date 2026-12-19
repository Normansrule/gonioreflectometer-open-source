#!/usr/bin/env python3
"""Print list for black ABS: every printed part's size vs the printer's build volume, how many to print, and an
estimate of filament (solid volume from the STL, 4 walls + 25 % infill, ABS 1.04 g/cm3). Writes cad/PRINT.md and
fails if an STL is not watertight or a part does not fit the minimum build volume in BOM TLS-01 (220 x 220 x 200 mm).

    python tools/cad/printability.py

Needs numpy-stl (installed with cadquery: see `make setup`). Estimates are +-25 %: the slicer has the real number.
SPDX-License-Identifier: CERN-OHL-S-2.0
"""
from __future__ import annotations

import logging
import re
import sys
from pathlib import Path

import numpy as np
from stl import mesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import orient  # noqa: E402

logging.getLogger("stl").setLevel(logging.ERROR)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "cad" / "PRINT.md"
BED = (220.0, 220.0, 200.0)        # TLS-01 requirement (the printer bought must meet it)
RHO = 1.04                         # g/cm3, ABS
SHELL = 1.2                        # mm: average skin over all faces (4 x 0.45 mm walls, 5 x 0.2 mm top/bottom)
INFILL = 0.25
SUPPORT_FROM = 1.0                 # cm2 of downward surface off the bed from which a part is marked for supports
SUPPLY = 4000.0                    # g, FIL-01 (4 x 1 kg)
OPTIONAL_STAGES = {"10-color", "15-standalone"}
OPTIONAL_PARTS = {"CAL-06c": "chrome balls CAL-03", "ENC-04a": "dowel drape ENC-01/03"}   # serve optional bought parts
REG = dict((m[0], (m[1], m[3])) for m in re.findall(
    r'"([A-Z]+-\d+[a-z]?)": \("([\w-]+)", "(\w+)", [^,]+(?:\([^)]*\))?, "([^"]+)"\)', (ROOT / "tools/cad/parts.py").read_text(encoding="utf-8")))


def stats(stl: Path) -> tuple[np.ndarray, float, float, bool]:
    m = mesh.Mesh.from_file(str(stl))
    closed = bool(m.is_closed(exact=True))                    # watertight: slicers and the volume need it
    vol, _, _ = m.get_mass_properties()
    area = float(m.areas.sum())
    return m.max_ - m.min_, abs(vol), area, closed


def grams(vol: float, area: float) -> float:
    shell = min(vol, area * SHELL)
    return RHO * (shell + INFILL * (vol - shell)) / 1000.0


def supports(over: float, on_bed: float) -> str:
    if on_bed < 1.0:
        return "yes: no flat face on the bed"
    return "none" if over < SUPPORT_FROM else "yes"


def fits(size: np.ndarray) -> bool:
    x, y, z = size
    flat = max(x, y) <= BED[0] and min(x, y) <= BED[1]
    diag = (x + y) / 2 ** 0.5 <= BED[0]                       # turned 45 deg on the bed
    return z <= BED[2] and (flat or diag)


# Bottom up: what everything stands on is printed first, and one of a kind before the rest of its kind.
ORDER = [
    ("Fit coupon", ["PLAN-01"],
     "M03.4: which M2 self-tap hole, 608 pocket, M8 bore, hex trap and M2 clearance hole fit; length 100.0 ± 0.3 mm. Enter them: `make fit m2_tap=… pocket=… m8_bore=… m8_nut=… m2=… length=…`, then `make parts`"),
    ("One deck tile (centre)", ["FRM-01e"],
     "Skin down on a flat table: no corner lifts more than 0.5 mm; 200.0 ± 0.4 mm both ways; an M2 × 8 bites in a pilot boss and holds"),
    ("The other eight deck tiles", ["FRM-01a", "FRM-01b", "FRM-01c", "FRM-01d", "FRM-01f", "FRM-01g", "FRM-01h", "FRM-01i"],
     "Bolted 3 × 3: seams closed at the top, deck flat on the table, 600 ± 1 mm across"),
    ("Power plate, controller tray, button panel", ["PWR-18", "CTL-10a", "CTL-10b"],
     "Before printing: measure the jack, the e-stop box and the boards against the sizes at the top of `tools/cad/parts.py`. After: every module seats, the plates meet their deck pilots"),
    ("Outrigger, pillar, post, ring scale", ["FRM-02a", "FRM-02b", "FRM-09d", "FRM-09i", "FRM-09f", "FRM-09h", "FRM-09e", "FRM-02c", "FRM-02d", "FRM-09c"],
     "Print one bar and one saddle first: the bar slides into the saddle by hand and the screws clamp it"),
    ("Light ring and arm", ["LAR-08a", "LAR-08b", "LAR-08c", "LAR-08f", "LAR-08g", "LAR-08e"],
     "Print one rim segment first: it sits on the ring and the belt lies in its seat"),
    ("Table", ["TBL-07d", "TBL-07a", "TBL-07c", "TBL-07f", "TBL-07g", "TBL-07h", "TBL-07b"],
     "Post first: the M8 bolt head locks in its hex; then the drum: both 608s press in, the drum turns freely"),
    ("Camera and lamp", ["CAM-03b", "CAM-03a", "LSR-05a", "LSR-05b"], "Camera and lamp seat; clamps grip the bars"),
    ("Calibration holders", ["CAL-06a", "CAL-06b"], "Targets seat flat on the table top"),
    ("Tilt and spin", ["TLT-07a", "TLT-07b", "TLT-07c", "SPN-07a"], "Yoke first (the tallest print after the pillar): 608s press in, the cradle swings freely"),
    ("3D scan", ["SCN-03a", "SCN-03b", "SCN-03c", "SCN-03d"], "Risers stack on the table top"),
]


def main() -> int:
    rows, bad = [], []
    for pid, (stage, what) in REG.items():
        stl = next((ROOT / "phases" / stage / "3d").glob(f"{pid}_*.stl"), None)
        if stl is None:
            bad.append(f"{pid}: no STL (run make parts)")
            continue
        size, vol, area, closed = stats(stl)
        if not closed:
            bad.append(f"{pid}: STL is not watertight")
        n = int(m.group(1)) if (m := re.search(r"print (\d+)", what, re.I)) else 1
        g = grams(vol, area)
        ok = fits(size)
        if not ok:
            bad.append(f"{pid}: {size[0]:.0f} x {size[1]:.0f} x {size[2]:.0f} mm does not fit {BED}")
        tri = orient.read(stl)
        hang, on_bed = orient.hanging(tri), orient.score(tri, (0, 0, 1))[1]
        rows.append((stage, pid, stl.name, what, n, size, g, ok, hang, on_bed))
    optional = lambda r: r[0] in OPTIONAL_STAGES or r[1] in OPTIONAL_PARTS
    core = sum(r[4] * r[6] for r in rows if not optional(r))
    opt = sum(r[4] * r[6] for r in rows if optional(r))
    L = ["# Print list (black ABS)", "",
         "<!-- generated by tools/cad/printability.py - do not edit by hand -->", "",
         "Enclosed printer, nozzle 245–255 °C, bed 100–105 °C, fan ≤ 20 %, 0.2 mm layers, 4 walls, 25 % gyroid, brim on tall "
         "or long parts, door shut until cool; XY shrink compensation from the tolerance coupon (M03.3). Every STL lies the way it "
         "prints (`tools/cad/orient.py` turns it after export): load it and do not turn it. Supports off, except for the parts "
         f"marked *yes*: there the slicer adds them (threshold 45°). *Bridged* is ceiling held at both ends of a span of at most {orient.BRIDGE:.0f} mm: a flat bridge, or an arch such as the top of a sideways hole; printed without. "
         f"*Needs supports* is what is left: flat ceiling held on one side more than {orient.LIP:.0f} mm out, and undersides flatter than 45° held on one side; from {SUPPORT_FROM:.0f} cm² the part is marked. "
         "Measured on the files (`tools/cad/orient.py`), not checked in a slicer. Filament is an estimate (±25 %): the slicer has the real number.", "",
         f"**Core machine: ≈ {core:.0f} g of ABS** ({core / SUPPLY * 100:.0f} % of the 4 kg FIL-01 supply; ±25 %, plus any "
         f"reprints) · optional add-ons (stages 10, 15, {', '.join(OPTIONAL_PARTS)}): ≈ {opt:.0f} g · minimum build volume {BED[0]:.0f} × {BED[1]:.0f} × {BED[2]:.0f} mm "
         f"(largest part: {max(rows, key=lambda r: r[5][2])[1]}, {max(r[5][2] for r in rows):.0f} mm tall).", "",
         "| Stage | ID | Part | Print | Size x × y × z (mm) | ≈ g each | ≈ g total | Fits | Bridged cm² | Needs supports cm² | Supports |", "|---|---|---|---:|---|---:|---:|---|---:|---:|---|"]
    for stage, pid, name, what, n, size, g, ok, hang, on_bed in rows:
        tag = " (optional)" if optional((stage, pid)) else ""
        L.append(f"| {stage} | {pid}{tag} | [{what}](../phases/{stage}/3d/{name}) | {n} | {size[0]:.0f} × {size[1]:.0f} × {size[2]:.0f} "
                 f"| {g:.0f} | {n * g:.0f} | {'yes' if ok else '**NO**'} | {hang['bridged']:.1f} | {hang['needs']:.1f} | {supports(hang['needs'], on_bed)} |")
    by_id = {r[1]: r for r in rows}
    L += ["", "## Print order, bottom up", "",
          "One batch at a time; do the check before starting the next batch. A fit that is wrong is then found on the "
          "smallest part that shows it, not on the nine deck tiles. Optional parts are not in this order.", "",
          "| # | Batch | Parts | ≈ g | Check before the next batch |", "|---:|---|---|---:|---|"]
    for k, (name, pids, check) in enumerate(ORDER, 1):
        L.append(f"| {k} | {name} | {', '.join(pid + (' ×' + str(by_id[pid][4]) if by_id[pid][4] > 1 else '') for pid in pids)} "
                 f"| {sum(by_id[pid][4] * by_id[pid][6] for pid in pids):.0f} | {check} |")
    L += ["", f"Total all parts: ≈ {core + opt:.0f} g. Regenerate: `make parts` (or `python tools/cad/printability.py`).", ""]
    OUT.write_text("\n".join(L), encoding="utf-8")
    print(f"cad/PRINT.md: {len(rows)} parts, core ≈ {core:.0f} g ABS ({core / SUPPLY * 100:.0f} % of FIL-01), optional ≈ {opt:.0f} g")
    for b in bad:
        print("FAIL " + b, file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
