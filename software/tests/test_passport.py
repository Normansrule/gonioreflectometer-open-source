"""Material passport: from a run's rows to passport.json. Surfaces here are simulated (the GGX model the simulated
machine uses); nothing in this file is a measurement, and the classifiers that need the MERL files are not trained."""
import csv
import json

import numpy as np
import pytest

from opengonio import cli, fit
from opengonio.gantry.config import load_config
from opengonio.passport import describe, ensemble, features, halfdiff, passport, planner

CFG = load_config().with_phase(9)
SHINY, SATIN, MATTE = (0.3, 0.25, 0.0), (0.3, 0.45, 0.0), (0.5, 0.9, 0.0)   # base, roughness, metal


def scan(surface, nodes, noise=0.02, seed=1):
    a = planner.node_angles(nodes)
    f = fit.ggx(halfdiff.vectors(a[:, 0], a[:, 1]), halfdiff.vectors(a[:, 2], a[:, 3]), *surface)
    return a, (f * (1 + noise * np.random.default_rng(seed).standard_normal(len(f))))[:, None]


@pytest.fixture(scope="module")
def pool():
    return planner.candidates(CFG)


def halves(pool):
    """A random half of the reachable directions to learn from, the other half to be asked about."""
    order = np.random.default_rng(0).permutation(len(pool))
    nodes = [n for n, _ in pool]
    return [nodes[i] for i in order[: len(pool) // 2]], [nodes[i] for i in order[len(pool) // 2:]]


@pytest.fixture(scope="module")
def shiny(pool):
    return ensemble.fit_ensemble(*scan(SATIN, halves(pool)[0]))


def run_folder(tmp_path, name, surface, pool, every=1):
    a, f = scan(surface, [n for n, _ in pool][::every])
    d = tmp_path / name
    d.mkdir()
    with (d / "curve.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["theta_i", "phi_i", "theta_r", "phi_r", "brdf_per_sr"])
        w.writerows(zip(*np.degrees(a).T, f[:, 0]))
    return d


def test_five_networks_fit_a_run_and_agree_with_the_surface(shiny, pool):
    assert len(shiny.nets) == 5 and [n.seed for n in shiny.nets] == [511, 512, 513, 514, 515]
    assert all(n.layer_sizes == [3, 8, 6, 1] and n.activation == "tanh" and n.target == "log1p" for n in shiny.nets)
    a, _ = scan(SATIN, halves(pool)[1], noise=0.0)                   # directions the networks never saw
    truth = np.log1p(fit.ggx(halfdiff.vectors(a[:, 0], a[:, 1]), halfdiff.vectors(a[:, 2], a[:, 3]), *SATIN))
    mean, spread = shiny.predict(a)
    assert mean.shape == spread.shape == (len(a), 1) and (spread >= 0).all()
    # Measured here: about 0.78. The design's goal is 0.99; a few mirror and grazing directions carry nearly all the error.
    assert features.r2(truth, mean[:, 0]) > 0.6
    err = np.abs(mean[:, 0] - truth)
    rank = lambda v: np.argsort(np.argsort(v)).astype(float)         # noqa: E731
    assert np.corrcoef(rank(spread[:, 0]), rank(err))[0, 1] > 0.3     # where the five disagree, the error is larger
    assert (shiny.reflectance(a) >= 0).all()


def test_the_networks_disagree_most_where_nothing_was_measured(pool):
    near = [n for n, _ in pool if max(n[0], n[1]) <= 45.0]           # a scan that never goes past 45 degrees
    ens = ensemble.fit_ensemble(*scan(SHINY, near))
    far = [n for n, _ in pool if min(n[0], n[1]) >= 60.0]
    inside, outside = ens.predict(planner.node_angles(near))[1].mean(), ens.predict(planner.node_angles(far))[1].mean()
    assert outside > 2 * inside


def test_an_ensemble_is_saved_as_text_and_read_back(shiny, tmp_path, pool):
    shiny.save(tmp_path / "ensemble")
    assert sorted(p.name for p in (tmp_path / "ensemble").iterdir()) == [f"net-{s}.txt" for s in range(511, 516)]
    a = planner.node_angles([n for n, _ in pool][:50])
    back = ensemble.Ensemble.load(tmp_path / "ensemble")
    assert np.array_equal(back.predict(a)[0], shiny.predict(a)[0])


def test_the_seed_scan_and_the_candidates_are_poses_the_machine_can_reach(pool):
    from opengonio.plans.hemisphere import reachable
    assert len(pool) > 1000 and all(reachable(CFG, p) for _, p in pool[::25])
    seed = planner.seed_plan(pool)
    kinds = [planner.zone(n) for n, _ in seed]
    assert len(seed) == 32 and len({n for n, _ in seed}) == 32
    assert (kinds.count("specular"), kinds.count("middle"), kinds.count("grazing")) == (12, 12, 8)


def test_the_planner_asks_for_new_directions_where_the_networks_disagree(pool):
    near = [it for it in pool if max(it[0][0], it[0][1]) <= 45.0]
    ens = ensemble.fit_ensemble(*scan(SHINY, [n for n, _ in near]))
    picks = planner.next_directions(ens, pool, measured={n for n, _ in near}, count=16, at=near[0][1])
    assert len(picks) == 16 and len({n for n, _ in picks}) == 16 and not {n for n, _ in picks} & {n for n, _ in near}
    spread = lambda nodes: ens.predict(planner.node_angles(nodes))[1].mean()         # noqa: E731
    assert spread([n for n, _ in picks]) > 2 * spread([n for n, _ in pool])
    far_first = planner.next_directions(ens, pool, measured=set(), count=16, at=near[0][1], travel=0.0)
    close_first = planner.next_directions(ens, pool, measured=set(), count=16, at=near[0][1], travel=5.0)
    move = lambda picks: np.mean([planner.distance(near[0][1], p) for _, p in picks])   # noqa: E731
    assert move(close_first) < move(far_first)                                         # the travel cost keeps the moves short


def test_the_simulated_loop_stops_at_the_budget_and_reports_both_plans(pool):
    out = planner.simulate(CFG, SHINY, budget=96, per_round=16, pool=pool)
    assert out["active"][0]["samples"] == 32 and out["active"][-1]["samples"] <= 96 and out["stopped_by"] in ("budget", "uncertainty")
    assert [r["samples"] for r in out["fixed"]] == [r["samples"] for r in out["active"]]
    assert all(set(r) >= {"samples", "r2_log", "mean_spread"} for r in out["active"])
    assert out["active"][-1]["r2_log"] > out["active"][0]["r2_log"] and "simulated" in out["note"]


def test_fixed_formulas_tell_a_shiny_surface_from_a_matte_one(pool):
    every = [n for n, _ in pool]
    s, m = (features.summary(ensemble.fit_ensemble(*scan(surface, every)), scan(surface, every)[0]) for surface in (SHINY, MATTE))
    assert s["top1_share"] > 5 * m["top1_share"] and s["peak_per_sr"] > 10 * m["peak_per_sr"]
    # The width is asked for under its raw name: whether it also counts as resolved sits on a bound for this run
    # (first shot off the mirror direction at 1.004 degrees, so resolved from 2.008; the networks give 2.0 to 2.2).
    assert 0.5 < s["highlight_width_raw_deg"] < 6.0 and m["highlight_width_raw_deg"] is None   # nothing stands out of a matte surface
    assert s["highlight_width_deg"] == (s["highlight_width_raw_deg"] if s["highlight_resolved"] else None)
    assert features.LEVELS.index(s["finish"]["class"]) > features.LEVELS.index(m["finish"]["class"])
    assert s["finish"]["from"].startswith("rule") and abs(sum(s["lobes"].values()) - 1) < 1e-9
    assert [features.finish(x)["class"] for x in (0.005, 0.02, 0.05, 0.2, 0.45, 0.8)] == list(features.LEVELS)
    grid = features.canonical()
    assert grid["angles"].shape == (32 ** 3, 4) and 0.5 < grid["valid"].mean() < 1.0
    inside = features.in_range(grid)
    assert np.degrees(grid["angles"][inside][:, [0, 2]]).max() <= 75.0 and 0.3 < inside.mean() < grid["valid"].mean()


def test_the_finish_bounds_are_the_designs_bounds_carried_into_the_machines_range():
    """Whole-hemisphere share -> roughness of the simulated surface with that share -> its share within 75 degrees."""
    g = features.canonical()
    full, inside = g["valid"], features.in_range(g)
    share = lambda mask, rough: features.top1_share(fit.ggx(g["wi"][mask], g["wo"][mask], 0.3, rough, 0.0))     # noqa: E731
    for bound, converted in zip(features.FULL_BOUNDS, features.BOUNDS):
        lo, hi = 0.03, 1.0
        for _ in range(30):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if share(full, mid) > bound else (lo, mid)
        assert abs(share(inside, mid) - converted) < 0.004, (bound, share(inside, mid))


def test_colour_names_and_the_sentence():
    assert describe.colour_name((1.0, 0.0, 0.0)) == "red" and describe.colour_name((0.02, 0.02, 0.02)) == "black"
    assert describe.colour_name((0.12, 0.25, 0.66)) in ("royal blue", "blue") and len(describe.COLOURS) == 30
    full = describe.sentence("gloss", colour="royal blue", substance="plastic")
    assert full == "Glossy royal blue plastic, like a phone case."
    assert describe.sentence("flat", colour=None, substance=None) == "Flat surface (colour not measured: one-channel camera; substance not classified)."
    assert "metallic" in describe.sentence("mirror", colour="grey", substance="metal", metallic=True)


def test_a_run_becomes_a_passport(tmp_path, pool):
    run = run_folder(tmp_path, "shiny", SHINY, pool, every=2)
    p = passport.make(run)
    saved = json.loads((run / "passport" / "passport.json").read_text(encoding="utf-8"))
    assert saved == p and p["sample"] == "shiny" and p["scan"]["samples"] == len(pool[::2]) and p["scan"]["near_mirror"] > 10
    assert p["finish"]["class"] in features.LEVELS and 0 < p["fit"]["r2_log"] <= 1
    assert abs(p["pbr"]["roughness"] - 0.25) < 0.05 and p["pbr"]["from"].startswith("GGX fit")
    assert p["colors"] is None and "not measured" in p["description"]
    assert p["stages"]["s3_lobe_classifier"].startswith("not trained") and p["stages"]["s4_material_classifier"].startswith("not trained")
    assert p["stages"]["s1_ensemble"] == "built" and p["substance"] is None
    for name in ("description.txt", "material.gltf", "ensemble/net-511.txt"):
        assert (run / "passport" / name).exists()
    gltf = json.loads((run / "passport" / "material.gltf").read_text(encoding="utf-8"))
    assert gltf["asset"]["version"] == "2.0" and abs(gltf["materials"][0]["pbrMetallicRoughness"]["roughnessFactor"] - p["pbr"]["roughness"]) < 1e-9
    nxt = p["next_directions"]
    assert len(nxt) == 16 and set(nxt[0]) == {"theta_i", "theta_r", "delta_phi", "spread"}


def test_colour_rows_give_three_outputs_and_a_colour_name(tmp_path, pool):
    a, f = scan(SHINY, [n for n, _ in pool][::6])
    d = tmp_path / "blue"
    d.mkdir()
    with (d / "measurements.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["theta_in", "phi_in", "theta_out", "phi_out", "red", "green", "blue", "round"])
        w.writerows((*row, 0.1 * v, 0.25 * v, 1.6 * v, 0) for row, v in zip(a, f[:, 0]))
    p = passport.make(d)
    assert p["scan"]["channels"] == 3 and p["colors"]["name"] in ("blue", "royal blue", "sky blue", "navy") and p["colors"]["base_srgb"].startswith("#")


def test_two_passports_of_one_object_give_the_change(tmp_path, pool):
    new = passport.make(run_folder(tmp_path, "chip-new", SHINY, pool))
    worn = passport.make(run_folder(tmp_path, "chip-worn", (0.3, 0.55, 0.0), pool))
    same = passport.diff(tmp_path / "chip-new", tmp_path / "chip-new")
    d = passport.diff(tmp_path / "chip-new", tmp_path / "chip-worn")
    assert same["verdict"] == "no change found" and d["delta_gloss"] < -0.05 and d["delta_roughness"] > 0.2
    assert "gloss loss" in d["verdict"] and d["delta_e"] is None and d["finish_levels"] < 0
    assert d["finish_levels"] == worn["finish"]["level"] - new["finish"]["level"]


def test_commands(tmp_path, pool, capsys):
    run = run_folder(tmp_path, "shiny", SHINY, pool)
    assert cli.main(["passport", "make", str(run)]) == 0
    assert '"finish"' in capsys.readouterr().out
    assert cli.main(["passport", "diff", str(run), str(run)]) == 0
    assert "no change found" in capsys.readouterr().out
    assert cli.main(["passport", "make", str(tmp_path / "nothing")]) == 2


def test_rows_without_a_finite_value_are_left_out_and_counted(tmp_path, pool):
    """Audit C2: `nan` and `inf` in a curve once became "Mirror-like surface" with empty numbers."""
    run = run_folder(tmp_path, "holes", SATIN, pool, every=3)
    rows = (run / "curve.csv").read_text(encoding="utf-8").splitlines()
    for k, bad in ((5, "nan"), (9, "inf"), (12, "-inf")):
        rows[k] = rows[k].rsplit(",", 1)[0] + "," + bad
    (run / "curve.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    p = passport.make(run)
    assert p["scan"]["samples"] == len(pool[::3]) - 3 and p["scan"]["left_out"] == 3
    assert np.isfinite(p["features"]["top1_share"]) and np.isfinite(p["fit"]["r2_log"]) and p["finish"]["class"] != "mirror"
    json.loads((run / "passport" / "passport.json").read_text(encoding="utf-8"), parse_constant=lambda c: pytest.fail(f"{c} in passport.json"))
    rows[1:] = [r.rsplit(",", 1)[0] + ",nan" for r in rows[1:-20]] + rows[-20:]            # nearly everything bad
    rows[-20:] = [r.rsplit(",", 1)[0] + ",nan" for r in rows[-20:-10]] + rows[-10:]
    (run / "curve.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="at least 16"):
        passport.make(run)


def test_errors_say_which_file_is_missing_and_what_makes_it(tmp_path, capsys):
    (tmp_path / "empty").mkdir()
    assert cli.main(["passport", "make", str(tmp_path / "empty")]) == 2
    err = capsys.readouterr().err
    assert "no curve.csv or measurements.csv" in err and "Errno" not in err and "opengonio capture" in err
    assert "opengonio curve" in err                                            # a captured run gets its curve.csv from that command
    assert cli.main(["passport", "make", str(tmp_path / "nowhere")]) == 2
    assert "is not a folder" in capsys.readouterr().err
    assert cli.main(["passport", "diff", str(tmp_path / "empty"), str(tmp_path / "empty")]) == 2
    err = capsys.readouterr().err
    assert "no passport yet" in err and "opengonio passport make" in err and "Errno" not in err


def test_the_passport_file_is_replaced_whole_or_not_at_all(tmp_path, pool, monkeypatch):
    """A crash in the middle of writing must leave the earlier passport readable (audit R6)."""
    import pathlib
    run = run_folder(tmp_path, "chip", SATIN, pool, every=4)
    passport.make(run)
    before = (run / "passport" / "passport.json").read_text(encoding="utf-8")
    real = pathlib.Path.write_text

    def half_then_crash(self, text, *a, **k):
        if self.name.startswith("passport.json"):
            real(self, text[: len(text) // 2], *a, **k)
            raise OSError("disk full")
        return real(self, text, *a, **k)
    monkeypatch.setattr(pathlib.Path, "write_text", half_then_crash)
    with pytest.raises(OSError):
        passport.make(run)
    monkeypatch.undo()
    assert (run / "passport" / "passport.json").read_text(encoding="utf-8") == before
    assert not [p.name for p in (run / "passport").iterdir() if "tmp" in p.name]


def narrow_run(tmp_path, name, calibrated=True):
    """A mirror sweep: lamp fixed, table turned 3 degrees either way. One small patch of the hemisphere."""
    d = tmp_path / name
    d.mkdir()
    t = np.linspace(27.0, 33.0, 31)
    a = np.radians(np.stack([t, np.zeros(31), 60.0 - t, np.full(31, 180.0)], 1))
    f = fit.ggx(halfdiff.vectors(a[:, 0], a[:, 1]), halfdiff.vectors(a[:, 2], a[:, 3]), *SATIN)
    with (d / "curve.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["theta_i", "phi_i", "theta_r", "phi_r", "linear_mean", "brdf_per_sr"])
        w.writerows((ti, 0.0, 60.0 - ti, 180.0, 400.0 * v, v if calibrated else "") for ti, v in zip(t, f))
    return d


def test_a_run_that_looks_at_one_small_patch_gets_no_finish(tmp_path):
    """A mirror sweep has 31 rows, enough to train on, but every row within 3 degrees of one direction pair: asked
    about the rest of the hemisphere the networks would be guessing. The passport says so instead."""
    p = passport.make(narrow_run(tmp_path, "sweep"))
    assert p["coverage"]["enough"] is False and p["finish"] is None and p["next_directions"]
    assert "isotropic, adaptive or active" in p["description"] and p["coverage"]["theta_d_deg"][1] - p["coverage"]["theta_d_deg"][0] < 5
    assert passport.diff(tmp_path / "sweep", tmp_path / "sweep")["verdict"].startswith("cannot compare")


def test_a_run_without_a_white_reference_keeps_shapes_and_drops_levels(tmp_path, pool):
    """No white reference: the values are camera signal on an unknown scale. Finish (a ratio) stays; the rendering
    parameters and the peak (levels) are left out, with the command that would give them."""
    a, f = scan(SATIN, [n for n, _ in pool][::2])
    d = tmp_path / "relative"
    d.mkdir()
    with (d / "curve.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["theta_i", "phi_i", "theta_r", "phi_r", "linear_mean", "brdf_per_sr"])
        w.writerows((*np.degrees(row), 731.0 * v, "") for row, v in zip(a, f[:, 0]))
    p = passport.make(d)
    cal = passport.make(run_folder(tmp_path, "calibrated", SATIN, pool, every=2))
    assert p["scan"]["relative"] is True and p["pbr"] is None and "calibrate white" in p["pbr_missing"]
    # This surface sits on the satin / semi-gloss bound (share 0.09 to 0.13 against 0.11), so the two runs may land one
    # step apart; each then names the other step as near. What must hold: the level is not lost with the white reference.
    assert p["coverage"]["enough"] and abs(p["finish"]["level"] - cal["finish"]["level"]) <= 1
    assert p["finish"]["class"] in ("satin", "semi-gloss") and p["finish"]["near"] in ("satin", "semi-gloss")
    assert abs(p["features"]["top1_share"] - cal["features"]["top1_share"]) < 0.05 and p["features"]["peak_per_sr"] is None
    assert "relative" in passport.diff(d, tmp_path / "calibrated")["note"]


def test_the_passport_says_whether_its_run_was_simulated(tmp_path, pool):
    """A file copied out of its folder must still say that no real surface was looked at."""
    d = run_folder(tmp_path, "unknown", SATIN, pool, every=6)
    assert passport.make(d, CFG)["scan"]["simulated"] is None            # a table of rows alone does not say
    for name, record, expect in (("sim", {"camera": {"device": "sim:plastic"}}, True), ("real", {"camera": {"device": "uvc:0"}}, False)):
        d = run_folder(tmp_path, name, SATIN, pool, every=6)
        (d / "manifest.json").write_text(json.dumps(record), encoding="utf-8")
        assert passport.make(d, CFG)["scan"]["simulated"] is expect
    d = run_folder(tmp_path, "rounds", SATIN, pool, every=6)
    (d / "active.json").write_text(json.dumps({"simulated": True}), encoding="utf-8")
    p = passport.make(d, CFG)
    assert p["scan"]["simulated"] is True and p["description"].startswith("Simulated: ")
    assert (d / "passport" / "description.txt").read_text(encoding="utf-8").startswith("Simulated: ")


def test_the_card_is_one_printable_file_with_the_numbers_and_what_they_rest_on(tmp_path, pool):
    import re

    from opengonio.passport import card
    d = run_folder(tmp_path, "card", SATIN, pool, every=3)
    p = passport.make(d, CFG)
    html = (d / "passport" / "card.html").read_text(encoding="utf-8")
    assert html == card.card_html(p) and html.startswith("<!doctype html>")
    assert p["finish"]["scale"] == list(features.LEVELS)                   # the file names its own steps: a reader needs no code
    other = {**p, "finish": {**p["finish"], "class": "pearl", "level": 1, "scale": ["dull", "pearl", "glass"]}}
    assert "pearl" in card.card_html(other) and "step 2 of 3" in card.card_html(other)
    assert not re.search(r"<script|https?://|<link|@import|url\(", html)   # one file: nothing fetched, nothing run
    assert "@media print" in html and "@page" in html
    for text in ("card", p["finish"]["class"], p["description"], f'{p["pbr"]["roughness"]:.2f}', "Not measured", "next directions"):
        assert text.lower() in html.lower(), text
    assert "Not trained" in html                                           # which parts are rules, not networks
    assert "Simulated machine" not in html                                 # nothing says this table came from the simulator
    p["scan"]["simulated"] = True
    assert "Simulated machine: not a measurement" in card.card_html(p)


def test_the_card_escapes_what_it_is_given_and_copes_with_a_run_too_narrow_for_a_finish(tmp_path):
    from opengonio.passport import card
    d = narrow_run(tmp_path, "narrow<b>")
    p = passport.make(d, CFG)
    html = card.card_html(p)
    assert "narrow&lt;b&gt;" in html and "narrow<b>" not in html
    assert "No finish" in html and "isotropic, adaptive or active" in html


def test_the_highlight_width_is_a_half_width_that_follows_the_surface(pool):
    """The design's width (spread of the half angle over the brightest 1 % of directions) read about 1 degree for
    every glossy surface tried, whatever its roughness: the brightest 1 % is a fixed share of the grid. The number
    is now the half angle at which the highlight falls to half its height above the floor of the cut.
    Simulated surfaces, three noise seeds each: true 2.3 and 7.7 degrees for roughness 0.25 and 0.45; the networks
    gave 2.1 to 2.2 and 6.0 to 6.9 from all 1223 reachable directions, 2.3 to 2.7 and 7.2 to 7.6 from a third."""
    def truth(surface):
        return lambda a: fit.ggx(halfdiff.vectors(a[:, 0], a[:, 1]), halfdiff.vectors(a[:, 2], a[:, 3]), *surface)
    assert features.half_width(truth(SHINY)) == pytest.approx(2.3, abs=0.1)
    assert features.half_width(truth(SATIN)) == pytest.approx(7.7, abs=0.1)
    assert features.half_width(truth(MATTE)) is None                           # no highlight stands out of the base
    nodes = [n for n, _ in pool]
    for surface, true in ((SHINY, 2.3), (SATIN, 7.7)):
        a, f = scan(surface, nodes)
        s = features.summary(ensemble.fit_ensemble(a, f, scale=ensemble.working_scale(f)), a)
        assert s["highlight_width_raw_deg"] == pytest.approx(true, rel=0.3), surface
        assert s["highlight_width_deg"] == (s["highlight_width_raw_deg"] if s["highlight_resolved"] else None)
        assert s["highlight_resolved"] is True or surface is SHINY           # 2.1 to 2.2 degrees against a bound of 2.008
    a, f = scan(MATTE, nodes[::3])
    s = features.summary(ensemble.fit_ensemble(a, f, scale=ensemble.working_scale(f)), a)
    assert s["highlight_width_deg"] is None and s["highlight_resolved"] is None


def test_a_highlight_narrower_than_the_run_can_see_is_marked_as_not_resolved(pool):
    """Every eighth direction leaves 5 shots within 5 degrees of the mirror direction; the nearest one off it is at
    3.75 degrees. The networks then read a 2.3 degree highlight as 6.6 to 7.7 degrees (three seeds), and an active
    run of 96 shots read a 3.3 degree one as 0.3: wrong either way. So no width is given: the networks' reading is
    kept apart under another name, and the reason is written beside it."""
    a, f = scan(SHINY, [n for n, _ in pool][::8])
    ens = ensemble.fit_ensemble(a, f, scale=ensemble.working_scale(f))
    s = features.summary(ens, a)
    assert s["highlight_resolved"] is False and "3.75" in s["highlight_note"] and "5 shots" in s["highlight_note"]
    assert s["highlight_width_deg"] is None and s["highlight_width_raw_deg"] > 4.0          # wrong, so not given as the width
    assert "too wide" not in s["highlight_note"]                               # it can be wrong in either direction
    rows = features.summary(ens)                                               # no rows given: nothing can be claimed
    assert rows["highlight_resolved"] is None and rows["highlight_width_deg"] is None and rows["highlight_width_raw_deg"] > 4.0


def test_a_change_in_width_is_given_only_between_two_resolved_highlights(tmp_path, pool):
    wide, coarse = run_folder(tmp_path, "wide", SATIN, pool), run_folder(tmp_path, "coarse", SHINY, pool, every=8)
    a, b = passport.make(wide, CFG), passport.make(coarse, CFG)
    assert a["features"]["highlight_resolved"] is True and b["features"]["highlight_resolved"] is False
    assert a["features"]["highlight_width_deg"] > 4.0 and b["features"]["highlight_width_deg"] is None
    d = passport.diff(wide, coarse)
    assert d["delta_highlight_width_deg"] is None and "not resolved" in d["note"]
    assert passport.diff(wide, wide)["delta_highlight_width_deg"] == 0.0


def test_the_card_and_the_page_say_when_the_width_is_not_resolved(tmp_path, pool):
    from opengonio.app.server import STATIC
    from opengonio.passport import card
    p = passport.make(run_folder(tmp_path, "coarse", SHINY, pool, every=8), CFG)
    html = card.card_html(p)
    raw = f'{p["features"]["highlight_width_raw_deg"]:.1f}°'
    assert "<dd>not resolved</dd>" in html and p["features"]["highlight_note"] in html and raw not in html   # no number to misread
    assert "not resolved" not in card.card_html(passport.make(run_folder(tmp_path, "full", SATIN, pool), CFG))
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "feat.highlight_resolved === false" in js and "highlight_width_raw_deg" not in js   # the page shows no unresolved number either


def test_the_card_takes_nothing_from_a_passport_file_on_trust(tmp_path, pool):
    """passport.json can be edited by hand or come from elsewhere. Text is escaped; a colour is used only if it is
    six hexadecimal digits (a style attribute could otherwise make the page fetch an address)."""
    import copy
    import re

    from opengonio.passport import card
    p = copy.deepcopy(passport.make(run_folder(tmp_path, "hostile", SATIN, pool, every=3), CFG))
    p["colors"] = {"base_srgb": "red;background-image:url(//example.invalid/x)", "name": "<b>blue</b>", "highlight_srgb": "#ffffff"}
    p["scan"]["samples"] = "<img src=x>"
    p["description"] = "<script>alert(1)</script>"
    html = card.card_html(p)
    assert "<script" not in html and "<img" not in html and "<b>blue" not in html
    assert not re.search(r"url\(|example\.invalid", html) and 'class="swatch"' not in html
    good = copy.deepcopy(p)
    good["colors"]["base_srgb"] = "#1E3FA8"
    assert '<span class="swatch" style="background:#1E3FA8">' in card.card_html(good)


def test_a_finish_close_to_a_bound_names_the_step_on_the_other_side():
    """The same run fitted on another computer gives a slightly different share: training amplifies rounding.
    Measured (simulated satin surface, every second direction, inputs changed by one part in 10^12, eight fits):
    share 0.089 to 0.129 around the bound 0.11. So within NEAR_BOUND of a bound the finish names its neighbour."""
    assert features.NEAR_BOUND == 0.2
    assert features.finish(0.115)["class"] == "semi-gloss" and features.finish(0.115)["near"] == "satin"
    assert features.finish(0.10)["class"] == "satin" and features.finish(0.10)["near"] == "semi-gloss"
    assert features.finish(0.2)["near"] is None and features.finish(0.06)["near"] is None
    assert features.finish(0.001)["near"] is None and features.finish(0.9)["near"] is None
    for share in (0.089, 0.129):                                             # both ends of the measured spread say so
        assert {features.finish(share)["class"], features.finish(share)["near"]} == {"satin", "semi-gloss"}


def test_the_card_and_the_sentence_say_when_the_finish_is_on_a_bound(tmp_path, pool):
    p = passport.make(run_folder(tmp_path, "edge", SATIN, pool, every=2))
    near = p["finish"]["near"]
    assert near in ("satin", "semi-gloss") and f"close to {near}" in p["description"]
    assert f"close to {near}" in (tmp_path / "edge" / "passport" / "card.html").read_text(encoding="utf-8")
