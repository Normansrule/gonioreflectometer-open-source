"""Sight lines for the scan rings, from the machine's own CAD model (app/static/og/model/rig.js).

A highlight is measured only where both the scan camera and the lamp have a free line to the surface. The coverage
figures in test_gloss_rings.py assume they do; this asks the model. Geometry only: no photos, no hardware."""
import dataclasses
import json

import numpy as np
import pytest

from opengonio import cli
from opengonio.gantry.config import load_config
from opengonio.gantry.kinematics import light_dir
from opengonio.scan import sight
from opengonio.scan.geometry import world_to_camera
from opengonio.scan.plan import PlanError, scan_plan

CFG = load_config().with_phase(9)


def test_the_model_and_the_software_agree_on_where_camera_and_lamp_are():
    rig = sight.load_rig()
    _, centre = world_to_camera(CFG.for_scan())
    lens = rig.part_centre(sight.CAMERA_PARTS[-1])
    assert np.linalg.norm(lens - (centre + rig.zero)) < 10.0                       # mm
    for m4 in (30.0, 90.0, 200.0):
        want = CFG.light_distance_mm * light_dir(m4, CFG.light_elevation("white")) + rig.zero
        assert np.linalg.norm(rig.lamp({"M4": m4, "M3": 0.0, "M2": 90.0, "M1": 0.0}) - want) < 10.0


def test_the_posed_model_turns_the_object_the_way_the_software_does():
    """Every number below rests on this: camera and lamp seen from the object, model against scan/geometry.py."""
    from opengonio.scan.geometry import light_in_object, object_to_camera
    rig, scfg = sight.load_rig(), CFG.for_scan()
    _, centre = world_to_camera(scfg)
    for pose in ({"M4": 30.0, "M3": 0.0, "M2": 90.0, "M1": 0.0}, {"M4": 30.0, "M3": 0.0, "M2": 40.0, "M1": 50.0},
                 {"M4": 30.0, "M3": -175.0, "M2": 75.0, "M1": -60.0}, {"M4": 200.0, "M3": 35.0, "M2": 70.0, "M1": -120.0}):
        r_oc, t_oc = object_to_camera(scfg, pose, 0.0, None)
        v = -r_oc.T @ t_oc
        v, lamp = v / np.linalg.norm(v), light_in_object(CFG, pose, pose["M4"], "white")
        m = rig.matrices(pose)[rig.meta["groups"].index("spin")][:3, :3]
        v2, l2 = m.T @ (centre + rig.zero - rig.zero), m.T @ (rig.lamp(pose) - rig.zero)
        v2, l2 = v2 / np.linalg.norm(v2), l2 / np.linalg.norm(l2)
        assert abs(v[2] - v2[2]) < 0.01 and abs(lamp[2] - l2[2]) < 0.02              # height above the platter
        assert abs(v @ lamp - v2 @ l2) < 0.02                                         # angle between camera and lamp
        assert np.allclose([-v[1], v[0]], v2[:2], atol=0.01)                          # same turn about the platter's axis


def test_the_parts_a_ray_starts_inside_exist_in_the_model():
    names = set(sight.load_rig().names)                    # a renamed CAD part must not silently start blocking its own ray
    assert set(sight.CAMERA_PARTS) | set(sight.LAMP_PARTS) <= names


def test_every_ring_of_the_plan_has_both_sight_lines_clear():
    rows = sight.plan_sight(CFG, scan_plan(CFG, gloss=True))
    assert len(rows) == len(CFG.scan["rings"]) + len(CFG.scan["gloss_rings"])
    for row in rows:
        assert row["camera_clear"] >= sight.MIN_CLEAR and row["highlight_clear"] >= sight.MIN_CLEAR, row
    side, top = rows[-2], rows[-1]
    assert 90 < side["highlight_from_top_deg"] < 110 and top["highlight_from_top_deg"] < 15     # what each extra ring is for


def test_the_lamp_arms_own_upright_shades_the_edge_of_the_largest_object_only():
    """Found by this check: LAR-08f stands 135 mm from the centre, 26 to 46 mm off the lamp's line. A grazing edge, never a highlight."""
    pose = {"M4": 30.0, "M3": 0.0, "M2": 55.0, "M1": 0.0}
    big, small = sight.ring_sight(CFG, pose), sight.ring_sight(CFG, pose, radius_mm=40.0)
    assert 0.8 < big["lamp_clear"] < 1.0 and "LAR-08f_upright_bar" in big["lamp_blocked_by"]
    assert "LAR-08f_upright_bar" not in small["lamp_blocked_by"] and small["lamp_clear"] >= 0.95
    assert big["highlight_clear"] == 1.0 and big["camera_clear"] == 1.0


def test_a_ring_behind_the_tilt_yoke_is_reported_blocked_with_the_part_that_blocks():
    """The side ring shipped first (table at -90, tilt 40): the yoke stands between camera and object."""
    row = sight.ring_sight(CFG, {"M4": 30.0, "M3": -90.0, "M2": 40.0, "M1": 0.0})
    assert row["camera_clear"] < 0.6 and row["highlight_clear"] < 0.5
    assert "TLT-07a_tilt_yoke" in row["camera_blocked_by"]


def test_a_blocked_extra_ring_is_refused_when_sight_is_checked():
    bad = dataclasses.replace(CFG, scan={**CFG.scan, "gloss_rings": [{"m3_deg": -90, "m2_deg": 40, "count": 36}]})
    with pytest.raises(PlanError, match="TLT-07a_tilt_yoke"):
        sight.check_plan(bad, scan_plan(bad, gloss=True))
    sight.check_plan(CFG, scan_plan(CFG, gloss=True))


def test_scan_plan_command_reports_sight_lines_on_request(capsys):
    assert cli.main(["scan", "plan", "--gloss", "--sight"]) == 0
    out = capsys.readouterr().out
    dec, at, rec = json.JSONDecoder(), 0, None                # the command prints the camera record, then the plan record
    while at < len(out.rstrip()):
        rec, end = dec.raw_decode(out, at)
        at = end + len(out[end:]) - len(out[end:].lstrip())
    assert len(rec["sight"]) == len(CFG.scan["rings"]) + len(CFG.scan["gloss_rings"])
    assert all(r["camera_clear"] >= sight.MIN_CLEAR and r["highlight_clear"] >= sight.MIN_CLEAR for r in rec["sight"])
    assert "model" in rec["sight_from"]
