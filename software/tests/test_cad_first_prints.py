"""The first two prints, bottom up: the fit coupon and a deck tile. The coupon must settle in one print every fit the
later parts depend on (M2 self-tap, M2 clearance, 608 pocket, M8 bore, M8 hex trap); a tile must not carry the first
layer's flare (elephant's foot) into the seams, where it would tip neighbouring tiles apart when the bolts pull the
walls together 16 mm lower. Geometry is asked point by point. Skipped where CadQuery is not installed."""
import math
import sys
from pathlib import Path

import pytest

pytest.importorskip("cadquery")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "cad"))
import parts as P  # noqa: E402


def solid_at(shape, x, y, z) -> bool:
    return bool(shape.val().isInside((x, y, z)))


@pytest.fixture(scope="module")
def coupon():
    return P.tolerance_coupon()


def test_the_coupon_keeps_its_first_row_and_length(coupon):
    bb = coupon.val().BoundingBox()
    assert (round(bb.xlen, 3), round(bb.ylen, 3), round(bb.zlen, 3)) == (100.0, 88.0, 8.0)     # 100 mm: the shrink check of M03.3
    for i, d in enumerate((1.5, 1.6, 1.7, 1.8, 1.9)):                      # M2 self-tap holes, through
        x = 12 + 19 * i
        assert not solid_at(coupon, x, 10, 4) and solid_at(coupon, x + d / 2 + 0.04, 10, 4) and not solid_at(coupon, x + d / 2 - 0.04, 10, 4)
    for i, d in enumerate((22.0, 22.2, 22.4)):                             # 608 pockets, floor 0.9 mm
        x = 18 + 32 * i
        assert not solid_at(coupon, x + d / 2 - 0.04, 40, 4) and solid_at(coupon, x + d / 2 + 0.04, 40, 4) and solid_at(coupon, x, 40, 0.5)


def test_the_coupon_also_settles_the_m8_axle_fits_and_the_m2_clearance_hole(coupon):
    assert P.COUPON_M8 == ((8.0, 13.0), (8.2, 13.3), (8.4, 13.6)) and P.COUPON_M2 == (2.2, 2.4, 2.6)
    assert P.M8_BORE == 8.2 and P.M8_NUT == 13.3 and P.M2 == 2.4          # the middle station of each row is what the parts use today
    for i, (bore, flats) in enumerate(P.COUPON_M8):
        x = 18 + 32 * i
        assert not solid_at(coupon, x, 74, 1) and not solid_at(coupon, x, 74, 7)                # through
        assert solid_at(coupon, x + bore / 2 + 0.04, 74, 2) and not solid_at(coupon, x + bore / 2 - 0.04, 74, 2)
        a = math.radians(30)                                               # across a flat of the trap (4 mm deep, open on top)
        r = flats / 2
        assert solid_at(coupon, x + (r + 0.04) * math.cos(a), 74 + (r + 0.04) * math.sin(a), 6)
        assert not solid_at(coupon, x + (r - 0.04) * math.cos(a), 74 + (r - 0.04) * math.sin(a), 6)
        assert solid_at(coupon, x + (r - 0.04) * math.cos(a), 74 + (r - 0.04) * math.sin(a), 3.9) or bore / 2 > r   # trap is blind
    for k, d in enumerate(P.COUPON_M2):
        y = 66 + 8 * k
        assert not solid_at(coupon, 34, y, 4) and solid_at(coupon, 34 + d / 2 + 0.04, y, 4) and not solid_at(coupon, 34 + d / 2 - 0.04, y, 4)


@pytest.mark.parametrize("k", [4, 0])                                      # the centre tile and a corner tile
def test_a_deck_tile_has_no_first_layer_flare_on_its_outer_edge(k):
    tile = P.deck_tile_k(k)
    bb = tile.val().BoundingBox()
    assert (round(bb.xlen, 3), round(bb.ylen, 3), round(bb.zlen, 3)) == (200.0, 200.0, 24.0)
    assert P.DECK_FOOT == 0.4
    for x, y in ((99.9, 20.0), (-99.9, 20.0), (20.0, 99.9), (20.0, -99.9)):
        assert not solid_at(tile, x, y, 0.05), (x, y)                      # bed side: the edge is cut back
        assert solid_at(tile, x, y, 0.6) and solid_at(tile, x, y, 20.0)    # above it the wall is whole: the seam faces still meet
    assert solid_at(tile, 99.5, 20.0, 0.05) and solid_at(tile, 0.0, 20.0, 0.05)   # the deck top itself is untouched


def test_the_print_order_starts_at_the_bottom_and_names_every_core_part_once():
    import printability as PR
    ids = [pid for _, pids, _ in PR.ORDER for pid in pids]
    core = [pid for pid, (stage, *_) in P.PARTS.items() if stage not in PR.OPTIONAL_STAGES and pid not in PR.OPTIONAL_PARTS]
    assert sorted(ids) == sorted(core) and len(ids) == len(set(ids))
    assert PR.ORDER[0][1] == ["PLAN-01"] and PR.ORDER[1][1] == ["FRM-01e"]     # the fit coupon, then one tile before the other eight
    assert set(PR.ORDER[2][1]) == {f"FRM-01{c}" for c in "abcdfghi"}
    text = (ROOT / "cad" / "PRINT.md").read_text(encoding="utf-8")
    assert "## Print order, bottom up" in text and all(check in text for _, _, check in PR.ORDER)
