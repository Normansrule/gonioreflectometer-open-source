"""Printed parts lie in their files the way they go on the bed. A part is exported as it sits in the machine; that is
often not how it prints (the spin platter, as modelled, has 53 cm2 hanging over nothing and 3 cm2 on the bed; turned
over: 0.2 and 55). tools/cad/orient.py measures the downward surface that is not on the bed for the six axis
directions and lays the file down the best way; the print list says what is left and whether supports are needed."""
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("stl")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "cad"))
import orient  # noqa: E402
import printability as PR  # noqa: E402


def box(x0, y0, z0, x1, y1, z1) -> np.ndarray:
    """Twelve outward-facing triangles of a box."""
    p = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], float)
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)]
    return np.array([[p[a], p[b], p[c]] for a, b, c, d in quads for a, b, c in ((a, b, c), (a, c, d))])


def table() -> np.ndarray:
    """A 60 x 60 x 3 mm top on a 10 x 10 x 20 mm leg: as modelled the top overhangs; turned over nothing does."""
    return np.concatenate([box(-5, -5, 0, 5, 5, 20), box(-30, -30, 20, 30, 30, 23)])


def test_downward_surface_off_the_bed_is_counted_and_the_bed_face_is_not():
    over, bed, height = orient.score(table(), (0, 0, 1))
    assert over == pytest.approx(36.0) and bed == pytest.approx(1.0) and height == pytest.approx(23.0)      # cm2, cm2, mm
    over, bed, _ = orient.score(table(), (0, 0, -1))
    assert over == pytest.approx(1.0) and bed == pytest.approx(36.0)        # turned over: only the leg's end faces down, 20 mm up... on the top
    assert orient.score(box(0, 0, 0, 10, 10, 10), (0, 0, 1))[0] == 0.0


def test_the_best_way_up_is_found_and_the_part_is_turned_not_mirrored():
    name, turned = orient.lay(table())
    assert name == "turned over" and turned[:, :, 2].min() == pytest.approx(0.0)
    assert orient.score(turned, (0, 0, 1))[:2] == pytest.approx((1.0, 36.0))
    v = turned; signed = np.einsum("ij,ij->i", v[:, 0], np.cross(v[:, 1], v[:, 2])).sum() / 6       # volume keeps its sign: a rotation
    assert signed == pytest.approx(60 * 60 * 3 + 10 * 10 * 20)
    assert orient.lay(box(0, 0, 0, 30, 20, 10))[0] == "as modelled"          # nothing to gain: left alone
    mast = np.concatenate([box(0, 0, 0, 10, 100, 10), box(0, 0, 10, 40, 10, 20)])   # a way up with less overhang but a 1 cm2 foot
    assert orient.FOOT == 4.0 and orient.lay(mast)[0] != "on its -Y side" and orient.score(orient.lay(mast)[1], (0, 0, 1))[1] >= 4.0
    again = orient.lay(turned)
    assert again[0] == "as modelled" and np.allclose(again[1], turned)       # laying a laid part down changes nothing


def test_a_file_is_rewritten_the_same_way_every_time(tmp_path):
    a, b = tmp_path / "a.stl", tmp_path / "b.stl"
    orient.write(a, table()); orient.write(b, table())
    assert a.read_bytes() == b.read_bytes() and np.allclose(np.sort(orient.read(a).reshape(-1, 3), 0), np.sort(table().reshape(-1, 3), 0))


def test_every_printed_part_lies_the_way_it_prints():
    files = sorted((ROOT / "phases").glob("*/3d/*.stl"))
    assert len(files) >= 58
    for f in files:
        tri = orient.read(f)
        assert orient.lay(tri)[0] == "as modelled", f.name                   # no other way up is better by a square centimetre
        assert tri[:, :, 2].min() == pytest.approx(0.0, abs=1e-3), f.name    # and it stands on z = 0
    platter = orient.score(orient.read(next((ROOT / "phases").glob("*/3d/SPN-07a_*.stl"))), (0, 0, 1))
    assert platter[0] < 1.0 and platter[1] > 50.0


def test_the_print_list_says_which_parts_need_supports_and_the_first_batches_need_none():
    text = (ROOT / "cad" / "PRINT.md").read_text(encoding="utf-8")
    assert "| Unsupported cm² | Supports |" in text and "supports off" in text.lower()
    rows = {c[1].split(" ")[0]: c for c in ([x.strip() for x in line.strip().strip("|").split("|")] for line in text.splitlines() if "/3d/" in line)}
    for pid in ["PLAN-01"] + [f"FRM-01{c}" for c in "abcdefghi"]:
        assert rows[pid][-1] == "none", pid
    assert any(r[-1].startswith("yes") for r in rows.values())               # the list is honest about the rest
    assert PR.SUPPORT_FROM == 1.0
