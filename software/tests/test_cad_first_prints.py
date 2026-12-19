"""The first two prints, bottom up: the fit coupon and a deck tile. The coupon must settle in one print every fit the
later parts depend on (M2 self-tap, M2 clearance, 608 pocket, M8 bore, M8 hex trap); a tile must not carry the first
layer's flare (elephant's foot) into the seams, where it would tip neighbouring tiles apart when the bolts pull the
walls together 16 mm lower. Geometry is asked point by point. Skipped where CadQuery is not installed."""
import math
import sys
from pathlib import Path

import numpy as np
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


def test_both_bearings_can_be_pressed_into_the_table_drum():
    """A 608 is 22 mm across. The lower seat opens at the drum's underside; the upper one must be reachable from the
    top: the nut recess above it was 20 mm wide, so the upper bearing could not go in (found 2026-12-15)."""
    drum = P.table_drum()
    top = P.TABLE_Z["hub_top"] - P.TABLE_Z["drum"]
    upper = P.TABLE_Z["b2"] - P.TABLE_Z["drum"]
    r = P.BEARING_608[0] / 2 - 0.15                                         # just inside the bearing's rim
    for a in (0, 45, 90, 200):
        x, y = r * math.cos(math.radians(a)), r * math.sin(math.radians(a))
        for z in np.arange(upper + 0.2, top - 0.05, 0.5):
            assert not solid_at(drum, x, y, float(z)), (a, round(float(z), 1))       # nothing in the upper bearing's way down
        for z in np.arange(0.1, P.STACK["bearing"] - 0.2, 0.5):
            assert not solid_at(drum, x, y, float(z)), (a, round(float(z), 1))       # the lower one goes in from below
    assert solid_at(drum, r, 0, upper - 0.5)                                # each seat still has its floor or ceiling
    assert solid_at(drum, r, 0, P.STACK["bearing"] + 0.5)


def test_the_lower_seat_of_the_drum_prints_without_supports():
    """Printed teeth down, the lower seat's ceiling was a 4 mm wide ring held on one side (2.3 cm2). Now a 1 mm
    shoulder for the outer race, then a 50 deg cone up to the bore; the upper belt flange stands on a small fillet."""
    drum = P.table_drum()
    z = P.STACK["bearing"]
    assert solid_at(drum, 10.5, 0, z + 0.5) and not solid_at(drum, 8.5, 0, z + 0.5)     # shoulder, then the cone
    assert solid_at(drum, 8.5, 0, z + 4.5) and not solid_at(drum, 6.5, 0, z + 4.5)      # above the cone: the bore as before
    import orient, tempfile                                                 # and, as it lies on the bed, nothing left to support
    import cadquery as cq
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "drum.stl"
        cq.exporters.export(drum, str(f), tolerance=0.05, angularTolerance=0.2)
        orient.lay_file(f)
        assert orient.hanging(orient.read(f))["needs"] < 1.0


SOON = {"LAR-08a": P.rim_segment, "LAR-08c": P.arm_segment, "TLT-07b": lambda: P.gt2_pulley(60), "TBL-07c": P.table_motor_bracket,
        "SCN-03a": lambda: P.riser(20), "SCN-03b": lambda: P.riser(40), "SCN-03c": lambda: P.riser(60),
        "CAM-03b": P.camera_plate, "SCN-03d": P.scan_camera_plate}


@pytest.mark.parametrize("pid", sorted(SOON))
def test_the_ring_table_and_riser_parts_print_without_supports(pid, tmp_path):
    """Each lies on the bed the way the print list says and leaves under 1 cm2 that a slicer would have to prop up."""
    import cadquery as cq
    sys.path.insert(0, str(ROOT / "tools" / "cad"))
    import orient
    import printability
    f = tmp_path / f"{pid}.stl"
    cq.exporters.export(SOON[pid](), str(f), tolerance=0.01, angularTolerance=0.1)
    _, lying = orient.lay(orient.read(f))
    assert orient.hanging(lying)["needs"] < printability.SUPPORT_FROM, orient.hanging(lying)
    assert orient.score(lying, (0, 0, 1))[1] >= orient.FOOT                     # and it stands on a flat face of at least 4 cm2


def test_the_belt_rim_keeps_the_pinion_flange_free_and_the_belt_backed():
    """The wedge under the belt band stays inside the radius the 20T pinion's 16 mm flange reaches (below the band),
    and the band still backs the belt from 0.3 mm above its lower edge to its upper edge."""
    seg = P.rim_segment()
    a = math.radians(22.5)
    at = lambda r, z: solid_at(seg, r * math.cos(a), r * math.sin(a), z)       # noqa: E731
    flange = P.RIM_R + 20 * P.GT2_PITCH / (2 * math.pi) - 8.0                   # nearest point of the flange to the ring axis
    for z in (0.2, 0.8, 1.45):
        assert not at(flange + 0.05, z), z                                      # nothing where the flange passes
    assert at(P.RIM_SEAT_R - 0.05, P.BAND_Z[0] + 0.35) and at(P.RIM_SEAT_R - 0.05, P.BAND_Z[1] - 0.05)
    assert not at(P.RIM_SEAT_R - 0.05, P.BAND_Z[1] + 0.1)                       # no lip above the band either


def test_the_arm_socket_keeps_its_bar_hole_whole():
    """Cutting the socket's overhanging lower corners must not open the 20 mm bar hole or thin its floor."""
    seg = P.arm_segment()
    a = math.radians(22.5 - P.UPRIGHT_LEAD)
    c, s = math.cos(a), math.sin(a)
    cx, cy = P.ARM_R * math.cos(math.radians(22.5)), P.ARM_R * math.sin(math.radians(22.5))
    half = P.BAR_FIT / 2
    for u, v in ((1, 1), (1, -1), (-1, 1), (-1, -1)):                           # just outside each corner of the hole, and under it
        x, y = cx + (u * c - v * s) * (half + 1.0), cy + (u * s + v * c) * (half + 1.0)
        assert solid_at(seg, x, y, P.RIM_H + 4.5) and solid_at(seg, x, y, P.RIM_H + 25), (u, v)
        x, y = cx + (u * c - v * s) * (half - 1.0), cy + (u * s + v * c) * (half - 1.0)
        assert solid_at(seg, x, y, P.RIM_H + 3.5) and not solid_at(seg, x, y, P.RIM_H + 4.5), (u, v)


@pytest.mark.parametrize("make, tilt, off", [(P.camera_plate, 0.0, P.CAM_CLAMP / 2), (P.scan_camera_plate, P.SCAN_TILT, P.SCAN_CLAMP_OFF)])
def test_a_camera_plate_keeps_its_post_channel_and_screw_path_open(make, tilt, off):
    """The gussets under the plate and the flat base must leave the 20 mm post channel and the clamp screw's way free,
    and the channel must stay closed behind the post (a wall of at least 2 mm)."""
    plate = make()
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    at = lambda y, z: (y * c + z * s, -y * s + z * c)                           # noqa: E731  block frame -> plate frame
    half = P.BAR_FIT / 2
    for v in (-30.0, -15.0, 0.0, 15.0, 30.0):                                   # along the post
        for u, w in ((0.0, 0.0), (half - 0.5, half - 0.5), (-half + 0.5, -half + 0.5)):
            y, z = at(v, -off + w)
            if z < -0.2:
                assert not solid_at(plate, u, y, z), (v, u, w)
    y, z = at(0.0, -off)
    assert not solid_at(plate, 12.0, y, z) and not solid_at(plate, -12.0, y, z)  # the M2 x 16 from the side
    y, z = at(0.0, -off - half - 1.0)
    assert solid_at(plate, 0.0, y, z)                                           # wall behind the post
