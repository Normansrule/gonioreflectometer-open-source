"""Extra scan rings for the roughness map. The five standard rings put a highlight only on surfaces that face 13 to
87 degrees away from the object's top; two more rings (table turned, a different tilt) reach the top and the band
around and just under the widest part. Simulated signals on a sphere of directions; no photos, no hardware."""
import json

import numpy as np
import pytest

from opengonio import cli
from opengonio.gantry.collision import pose_is_safe
from opengonio.gantry.config import load_config
from opengonio.scan import gloss
from opengonio.scan.geometry import light_in_object, object_to_camera
from opengonio.scan.plan import PlanError, rings_plan, scan_plan

CFG = load_config().with_phase(9)


def coverage(poses, n=1500, roughness=0.45):
    """Share of surface directions that end with a measured roughness, by angle from the object's top (deg)."""
    g = np.random.default_rng(0).standard_normal((n, 3))
    N = g / np.linalg.norm(g, axis=1, keepdims=True)
    polar = np.degrees(np.arccos(N[:, 2]))
    acc, scfg = gloss.Accum(n), CFG.for_scan()
    for pose in poses:
        R, t = object_to_camera(scfg, pose, 0.0, None)
        V = -R.T @ t
        V /= np.linalg.norm(V)
        L = light_in_object(CFG, pose, pose["M4"], "white")
        ci = N @ L
        seen = np.flatnonzero((N @ V > 0.2) & (ci > 0) & ((V[2] > 0) | (N[:, 2] > 0)))    # the platter hides the underside
        Vb = np.broadcast_to(V, (len(seen), 3))
        acc.add(seen, 0.3 * ci[seen] + 0.6 * gloss.lobe(N[seen], Vb, L, roughness), N[seen], Vb, L)
    ev = acc.solve().evidence
    return lambda lo, hi: float(ev[(polar >= lo) & (polar < hi)].mean())


def test_default_plan_is_unchanged_and_gloss_adds_the_configured_rings():
    base, more = rings_plan(CFG), scan_plan(CFG, gloss=True)
    assert [sp.pose for sp in scan_plan(CFG)] == [sp.pose for sp in base]
    extra = more[len(base):]
    assert [sp.pose for sp in more[:len(base)]] == [sp.pose for sp in base]
    assert len(extra) == sum(int(r["count"]) for r in CFG.scan["gloss_rings"]) > 0
    assert [sp.index for sp in more] == list(range(len(more)))                    # photo names keep counting
    assert {sp.ring for sp in extra} == {len(CFG.scan["rings"]) + k for k in range(len(CFG.scan["gloss_rings"]))}
    for ring, spec in zip(sorted({sp.ring for sp in extra}), CFG.scan["gloss_rings"]):
        poses = [sp.pose for sp in extra if sp.ring == ring]
        assert {p["M3"] for p in poses} == {float(spec["m3_deg"])} and {p["M2"] for p in poses} == {float(spec["m2_deg"])}
        assert len({p["M1"] for p in poses}) == int(spec["count"])
    assert all(pose_is_safe(CFG.for_scan(), sp.pose) for sp in extra)


def test_extra_rings_reach_the_top_and_the_widest_part():
    base = [sp.pose for sp in rings_plan(CFG)]
    one, two = coverage(base), coverage([sp.pose for sp in scan_plan(CFG, gloss=True)])
    assert one(15, 80) > 0.98 and two(15, 80) > 0.98                              # what worked keeps working
    assert one(0, 15) < 0.5 and two(0, 15) > 0.9                                  # the top
    assert one(90, 110) < 0.05 and two(90, 110) > 0.7                             # just under the widest part
    assert two(80, 90) > 0.9 > one(80, 90)
    assert two(110, 180) == 0.0                                                   # the underside stays unseen: say so, do not guess


def test_a_second_lamp_position_alone_adds_nothing():
    """Why the extra rings turn the table instead of the lamp arm: moving only the lamp does not move the band."""
    base = [sp.pose for sp in rings_plan(CFG)]
    lamp = base + [{**p, "M4": 90.0} for p in base]
    assert abs(coverage(lamp)(0, 180) - coverage(base)(0, 180)) < 0.01


def test_a_ring_outside_the_axis_range_is_refused():
    import dataclasses
    bad = dataclasses.replace(CFG, scan={**CFG.scan, "gloss_rings": [{"m3_deg": 0, "m2_deg": 120, "count": 12}]})
    with pytest.raises(PlanError, match="M2"):
        scan_plan(bad, gloss=True)


def test_scan_plan_command_counts_the_extra_photos(capsys):
    def last_record(text):                                   # the command prints the camera record, then the plan record
        dec, at, rec = json.JSONDecoder(), 0, None
        while at < len(text.rstrip()):
            rec, end = dec.raw_decode(text, at)
            at = end + len(text[end:]) - len(text[end:].lstrip())
        return rec
    assert cli.main(["scan", "plan"]) == 0
    plain = last_record(capsys.readouterr().out)
    assert cli.main(["scan", "plan", "--gloss"]) == 0
    more = last_record(capsys.readouterr().out)
    assert more["views"] == plain["views"] + sum(r["count"] for r in more["gloss_rings"]) and "gloss_rings" not in plain


def test_the_empty_platter_pass_repeats_the_object_pass_photo_for_photo():
    """Outlines come from comparing each photo with the same pose on the empty platter: the second pass reads its
    poses from the scan folder, so it matches whether or not the first pass had the extra rings."""
    from opengonio.scan.run import pass_plan, scan_meta
    first = pass_plan(CFG, None, gloss=True)
    meta = json.loads(json.dumps(scan_meta(CFG, first)))                 # as read back from scan.json
    again = pass_plan(CFG, meta)
    assert [sp.pose for sp in again] == [sp.pose for sp in first] and [sp.name for sp in again] == [sp.name for sp in first]
    assert len(pass_plan(CFG, None)) == len(rings_plan(CFG))


def test_through_the_bake_the_extra_rings_measure_the_top_and_the_widest_part(tmp_path):
    """The same claim through the whole chain: simulated photos of a glossy sphere -> texture bake -> roughness.png."""
    from test_gloss import _glossy_scan

    from opengonio.imageio import read_png
    from opengonio.scan import texture

    def measured(name, poses):
        tt, scan = _glossy_scan(tmp_path / name, poses=poses)
        obj = tt.sphere_obj(tmp_path / f"{name}.obj")
        rec = texture.bake_scan(tt.CFG, obj, scan, size=96, gloss=True)
        mesh, _, _ = texture.read_mesh(obj, 96)
        pts, _, inside = texture.texel_points(mesh, 96)
        polar = np.degrees(np.arccos(np.clip(pts[..., 2] / tt.R_MM, -1, 1)))
        got = np.asarray(read_png(scan / "roughness.png"))[..., 0] == 255
        share = lambda lo, hi: float(got[inside & (polar >= lo) & (polar < hi)].mean())     # noqa: E731
        return rec["gloss"]["measured_pct"], share

    (tmp_path / "base").mkdir()
    (tmp_path / "more").mkdir()
    pct1, one = measured("base", [sp.pose for sp in rings_plan(CFG)])
    pct2, two = measured("more", [sp.pose for sp in scan_plan(CFG, gloss=True)])
    assert pct2 > pct1 + 10
    assert two(0, 12) > 0.8 > one(0, 12)
    assert two(92, 108) > 0.6 and one(92, 108) < 0.1


# ---- the two passes of one scan share a folder, in either order ---------------------------------------------------

def _pretend_pass(out, plan, folder, background):
    from opengonio.runrecord import write_json_atomic
    from opengonio.scan.run import scan_meta
    meta = json.loads((out / "scan.json").read_text(encoding="utf-8")) if (out / "scan.json").exists() else scan_meta(CFG, plan)
    (out / folder).mkdir(exist_ok=True)
    (out / folder / plan[0].name).write_bytes(b"x")
    meta["background"] = meta.get("background", False) or background
    write_json_atomic(out / "scan.json", meta)


def test_empty_platter_pass_may_come_first_as_the_build_steps_say(tmp_path):
    """Steps M33.1 and M33.2: `scan run --background --out s`, then `scan run --out s`. The software used to refuse
    the first command and then the second."""
    from opengonio.scan.run import open_pass, pass_plan
    out, meta = open_pass(tmp_path / "s", background=True)
    assert out.is_dir() and meta is None
    plan = pass_plan(CFG, meta, gloss=True)
    _pretend_pass(out, plan, "background", True)
    out2, meta2 = open_pass(tmp_path / "s", background=False)
    assert out2 == out and [sp.pose for sp in pass_plan(CFG, meta2)] == [sp.pose for sp in plan]


def test_object_pass_first_still_works_and_a_finished_object_pass_is_not_overwritten(tmp_path):
    from opengonio.runrecord import RunExistsError
    from opengonio.scan.run import open_pass, pass_plan
    out, meta = open_pass(tmp_path / "s", background=False)
    plan = pass_plan(CFG, meta)
    _pretend_pass(out, plan, "images", False)
    assert open_pass(tmp_path / "s", background=True)[1]["plan"] == [sp.pose for sp in plan]
    with pytest.raises(RunExistsError):
        open_pass(tmp_path / "s", background=False)
    moved, meta3 = open_pass(tmp_path / "s", background=False, overwrite=True)      # --overwrite: the old scan is moved aside
    assert meta3 is None and not (moved / "images").exists() and len(list(tmp_path.glob("s.replaced-*"))) == 1
