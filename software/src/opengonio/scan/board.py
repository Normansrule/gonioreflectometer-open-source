"""The ChArUco board as a print file at true size (CAL-04 under glass, SCN-02 as the scan mat).

    opengonio scan board --out charuco_board.svg

The pattern is drawn by OpenCV itself (the same call the detector's board comes from), so the print is the board
`opengonio scan calibrate` looks for. Written as a vector file in millimetres: open it in a browser and print at
100 % (no "fit to page"); the 50 mm bar under the board checks the printer.
"""
from __future__ import annotations

from fractions import Fraction
from functools import reduce
from math import gcd
from pathlib import Path

import numpy as np

# One place for the board: scan/run.py calibrate_scan() looks for exactly this (tests compare the two).
BOARD = {"squares": (7, 5), "square_mm": 10.0, "marker_mm": 7.0, "dictionary": "DICT_4X4_50"}
QUIET_MM = 5.0          # white around the pattern
BAR_MM = 50.0


def _unit(square_mm: float, marker_mm: float, bits: int = 4) -> Fraction:
    """Largest length that divides the square, a marker cell (marker / (bits + 2 border cells)) and the white rim
    between marker and square: every edge of the pattern then falls on a whole number of units."""
    parts = [Fraction(square_mm).limit_denominator(1000), Fraction(marker_mm).limit_denominator(1000) / (bits + 2),
             (Fraction(square_mm).limit_denominator(1000) - Fraction(marker_mm).limit_denominator(1000)) / 2]
    den = reduce(lambda a, b: a * b // gcd(a, b), [p.denominator for p in parts])
    return Fraction(reduce(gcd, [int(p * den) for p in parts]), den)


def board_cells(spec: dict = BOARD) -> tuple[np.ndarray, float]:
    """(black cells as a boolean picture, cell size in mm), drawn by OpenCV."""
    import cv2
    nx, ny = spec["squares"]
    unit = _unit(spec["square_mm"], spec["marker_mm"])
    per_square = Fraction(spec["square_mm"]).limit_denominator(1000) / unit
    assert per_square.denominator == 1
    d = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, spec["dictionary"]))
    b = cv2.aruco.CharucoBoard((nx, ny), float(spec["square_mm"]), float(spec["marker_mm"]), d)
    img = b.generateImage((nx * int(per_square), ny * int(per_square)), marginSize=0, borderBits=1)
    if not set(np.unique(img).tolist()) <= {0, 255}:                     # every edge on a cell boundary: no grey
        raise ValueError("the board does not fall on whole cells: change square_mm or marker_mm")
    return img == 0, float(unit)


def board_svg(spec: dict = BOARD) -> str:
    cells, unit = board_cells(spec)
    h, w = cells.shape
    q, bar = round(QUIET_MM / unit), round(BAR_MM / unit)
    text_h = round(12.0 / unit)                                           # room for the bar and two lines of text
    W, H = w + 2 * q, h + 2 * q + text_h
    rects, y = [], 0
    while y < h:                                                          # runs of black, equal rows merged
        y1 = y + 1
        while y1 < h and (cells[y1] == cells[y]).all():
            y1 += 1
        row = np.concatenate([[False], cells[y], [False]])
        starts, ends = np.flatnonzero(row[1:] & ~row[:-1]), np.flatnonzero(~row[1:] & row[:-1])
        rects += [f'<rect x="{q + a}" y="{q + y}" width="{b - a}" height="{y1 - y}"/>' for a, b in zip(starts, ends)]
        y = y1
    nx, ny = spec["squares"]
    fs = round(2.2 / unit, 1)
    by = q + h + q + round(1.0 / unit)
    label = (f'ChArUco {nx} × {ny} · squares {spec["square_mm"]:g} mm · markers {spec["marker_mm"]:g} mm · {spec["dictionary"]}')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W * unit:.4f}mm" height="{H * unit:.4f}mm" viewBox="0 0 {W} {H}" '
            f'shape-rendering="crispEdges">\n<title>{label}</title>\n<rect width="{W}" height="{H}" fill="#fff"/>\n'
            f'<g id="cells" fill="#000">\n' + "\n".join(rects) + '\n</g>\n'
            f'<rect id="scale" x="{q}" y="{by}" width="{bar}" height="{round(0.6 / unit)}" fill="#000"/>\n'
            f'<g font-family="Helvetica, Arial, sans-serif" font-size="{fs}" fill="#000">'
            f'<text x="{q}" y="{by + round(4.2 / unit)}">50 mm: print at 100 % and measure this bar</text>'
            f'<text x="{q}" y="{by + round(8.2 / unit)}">{label}</text></g>\n</svg>\n')


def write_board(out: str | Path, spec: dict = BOARD) -> dict:
    out = Path(out)
    if out.suffix.lower() != ".svg":
        out = out / "charuco_board.svg"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(board_svg(spec), encoding="utf-8")
    nx, ny = spec["squares"]
    return {"file": str(out), "squares": [nx, ny], "square_mm": float(spec["square_mm"]), "marker_mm": float(spec["marker_mm"]),
            "dictionary": spec["dictionary"], "pattern_mm": [nx * spec["square_mm"], ny * spec["square_mm"]],
            "print": "open in a browser, print at 100 % (not 'fit to page') on matte paper; the bar under the board must measure 50 mm"}
