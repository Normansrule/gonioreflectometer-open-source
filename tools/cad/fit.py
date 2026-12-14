#!/usr/bin/env python3
"""Enter what the fit coupon PLAN-01 showed (build step M03.4). Values live in cad/fit.yaml; tools/cad/parts.py
draws every printed part with them.

    python tools/cad/fit.py                                   # show what is set and what each may be
    python tools/cad/fit.py m2_tap=1.8 pocket=22.4 length=99.6
    make fit m2_tap=1.8 length=99.6                           # the same

Then `make parts` redraws the parts. Needs PyYAML only.
SPDX-License-Identifier: CERN-OHL-S-2.0
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "cad" / "fit.yaml"
STATIONS = {"m2_tap": (1.5, 1.6, 1.7, 1.8, 1.9), "pocket": (22.0, 22.2, 22.4), "m8_bore": (8.0, 8.2, 8.4),
            "m8_nut": (13.0, 13.3, 13.6), "m2": (2.2, 2.4, 2.6)}            # what the coupon offers, row by row
DEFAULT = {"m2_tap": 1.7, "pocket": 22.2, "m8_bore": 8.2, "m8_nut": 13.3, "m2": 2.4, "length_mm": None}
LENGTH = (97.0, 101.0)                                                       # ABS shrinks 0.3 to 1 %: outside this the measurement is wrong
NAMES = {"m2_tap": "M2_TAP", "pocket": "608 pocket", "m8_bore": "M8_BORE", "m8_nut": "M8_NUT", "m2": "M2", "length_mm": "length"}


def load(path: Path = FILE) -> dict:
    got = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {k: (got or {}).get(k, v) for k, v in DEFAULT.items()}


def check(values: dict) -> None:
    for key, value in values.items():
        if key == "length_mm":
            if value is not None and not LENGTH[0] <= float(value) <= LENGTH[1]:
                raise ValueError(f"length {value} mm: the coupon's long side is 100 mm; expected {LENGTH[0]:.0f} to {LENGTH[1]:.0f}. Measure again")
        elif key not in STATIONS:
            raise ValueError(f"{key}: not a fit. Use one of {', '.join(STATIONS)}, length")
        elif float(value) not in STATIONS[key]:
            raise ValueError(f"{key} = {value}: the coupon has {', '.join(str(s) for s in STATIONS[key])}")


def record(values: dict, path: Path = FILE) -> str:
    """Write the given results (others stay); returns what changed and what to do next."""
    check(values)
    old = load(path)
    new = {**old, **{k: (None if v is None else float(v)) for k, v in values.items()}}
    text = FILE.read_text(encoding="utf-8") if FILE.exists() else "".join(f"{k}: null\n" for k in DEFAULT)
    for key, value in new.items():
        text = re.sub(rf"(?m)^{key}:\s*\S+", f"{key}: {'null' if value is None else f'{value:g}'}", text)
    path.write_text(text, encoding="utf-8")
    lines = [f"{NAMES[k]} {old[k]:g} → {new[k]:g}" for k in STATIONS if new[k] != old[k]] or ["No fit changed."]
    if new["length_mm"]:
        pct = new["length_mm"]
        lines.append(f"Length {pct:g} mm of 100: in the slicer set the filament's shrinkage (X-Y) to {pct:g} % "
                     f"(or scale X and Y to {10000 / pct:.2f} %). The parts' files are not scaled.")
    lines.append("Next: `make parts` (redraws every printed part), then print the centre deck tile FRM-01e.")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if not argv:
        now = load()
        for key, stations in STATIONS.items():
            print(f"{key:8s} = {now[key]:g}   (coupon: {', '.join(str(s) for s in stations)})")
        print(f"length   = {now['length_mm'] if now['length_mm'] else 'not measured'}   (mm, the coupon's 100 mm side)")
        return 0
    values = {}
    for arg in argv:
        key, _, value = arg.partition("=")
        if value == "":
            continue                                                         # make passes empty ones
        values["length_mm" if key in ("length", "length_mm") else key] = value
    if not values:
        return main([])
    try:
        values = {k: float(v) for k, v in values.items()}
        print(record(values))
    except ValueError as err:
        print(f"Not saved. {err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
