"""A learned correction on top of the fitted material: a small regression of measured / model against two angles,
kept only when it lowers the error on rows it never saw. Synthetic curves; no photos, no hardware."""
import math

import numpy as np
import pytest

from opengonio import fit


def grid():
    """An in-plane grid plus one out-of-plane fan, as a capture would give: 4 lamp angles, views every 5 degrees."""
    rows = [(ti, 0.0, tr, pr) for ti in (15.0, 30.0, 45.0, 60.0) for pr in (0.0, 180.0) for tr in np.arange(0.0, 76.0, 5.0)]
    rows += [(30.0, 0.0, tr, pr) for pr in (90.0, 135.0) for tr in np.arange(10.0, 71.0, 10.0)]
    a = np.array(rows)
    return {"theta_i": a[:, 0], "phi_i": a[:, 1], "theta_r": a[:, 2], "phi_r": a[:, 3]}


def with_f(d, f):
    return {**d, "f": np.asarray(f, float)}


def vectors(d):
    return fit._vec(d["theta_i"], d["phi_i"]), fit._vec(d["theta_r"], d["phi_r"])


def noisy(f, seed=5):
    """2 % noise per row, as a measurement would carry."""
    return f * (1 + 0.02 * np.random.default_rng(seed).standard_normal(len(f)))


def rough_diffuse(d):
    """A surface the three-number material cannot draw: a matte layer that is brighter back toward the lamp
    (the shape of Oren and Nayar's rough-surface model), under a weak gloss."""
    wi, wo = vectors(d)
    ti, tr = np.radians(d["theta_i"]), np.radians(d["theta_r"])
    back = np.maximum(0, np.cos(np.radians(d["phi_r"] - d["phi_i"]))) * np.sin(np.maximum(ti, tr)) * np.tan(np.minimum(ti, tr))
    return noisy(0.7 / math.pi * (0.71 + 0.33 * back) + fit.ggx(wi, wo, 0.0, 0.4, 0.0), seed=7)


def velvety(d):
    """Another one: brighter toward grazing view angles than the model allows."""
    wi, wo = vectors(d)
    return noisy(fit.ggx(wi, wo, 0.3, 0.6, 0.0) * (1 + 0.8 * (1 - wo[..., 2]) ** 3), seed=6)


def test_a_curve_the_model_already_draws_gets_no_correction():
    d = grid()
    wi, wo = vectors(d)
    for base, rough, metal in ((0.4, 0.45, 0.0), (0.9, 0.2, 1.0), (0.8, 0.9, 0.0)):
        c = fit.learn_correction(with_f(d, noisy(fit.ggx(wi, wo, base, rough, metal))))
        assert c["used"] is False and "did not lower" in c["reason"]
        assert c["holdout_rms_pct"]["corrected"] >= 0.8 * c["holdout_rms_pct"]["model"]      # the numbers that decided it


def test_a_curve_the_model_cannot_draw_gets_one_judged_on_unseen_rows():
    for surface in (rough_diffuse, velvety):
        c = fit.learn_correction(with_f(grid(), surface(grid())))
        h = c["holdout_rms_pct"]
        assert c["used"] is True and h["corrected"] < 0.7 * h["model"] and c["rows_held_out"] >= 20, surface.__name__
    d = with_f(grid(), velvety(grid()))
    c = fit.learn_correction(d)
    # the kept correction is refitted on every row; applied to the model it reproduces the curve better than the model alone
    base = fit.fit(d)
    wi, wo = vectors(d)
    model = fit.ggx(wi, wo, base["base_color"], base["roughness"], base["metallic"])
    rms = lambda y: float(np.sqrt(np.mean((y - d["f"]) ** 2)))                              # noqa: E731
    assert rms(model * fit.correction_factor(c, wi, wo)) < 0.7 * rms(model)


def test_the_gate_scores_rows_the_regression_never_saw():
    """Spoil the held-out rows only: what was learned for the gate must not move, the verdict must."""
    d = with_f(grid(), velvety(grid()))
    held = np.arange(len(d["f"])) % 5 == 4
    spoiled = {**d, "f": np.where(held, d["f"] * 3.0, d["f"])}
    a, b = fit.learn_correction(d), fit.learn_correction(spoiled)
    assert a["gate_coef"] == b["gate_coef"]
    assert a["used"] is True and b["used"] is False


def test_factor_is_bounded_and_flat_outside_the_measured_angles():
    d = with_f(grid(), velvety(grid()))
    c = fit.learn_correction(d)
    far_i, far_o = fit._vec(np.array([85.0, 88.0]), np.array([0.0, 0.0])), fit._vec(np.array([85.0, 88.0]), np.array([180.0, 180.0]))
    f = fit.correction_factor(c, far_i, far_o)
    assert f[0] == pytest.approx(f[1])                                # beyond the range the edge value is held, not extrapolated
    wi, wo = vectors(grid())
    every = fit.correction_factor(c, wi, wo)
    assert np.all((every >= c["clamp"][0]) & (every <= c["clamp"][1]))
    assert c["range_deg"]["half_angle"][1] < 70 and c["range_deg"]["difference_angle"][1] <= 75
    assert np.all(fit.correction_factor({"used": False}, wi, wo) == 1.0) and np.all(fit.correction_factor(None, wi, wo) == 1.0)


def test_too_few_rows_is_said_not_guessed():
    d = grid()
    few = {k: v[:20] for k, v in with_f(d, velvety(d)).items()}
    c = fit.learn_correction(few)
    assert c["used"] is False and "rows" in c["reason"]


def test_fit_record_and_renderer_carry_the_correction(tmp_path):
    import csv
    import json

    from opengonio.render.material import Material
    d = with_f(grid(), velvety(grid()))
    run = tmp_path / "run"
    run.mkdir()
    with (run / "curve.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["theta_i", "phi_i", "theta_r", "phi_r", "brdf_per_sr"])
        w.writerows(zip(d["theta_i"], d["phi_i"], d["theta_r"], d["phi_r"], d["f"]))
    res = fit.fit_run(run)
    saved = json.loads((run / "fit.json").read_text(encoding="utf-8"))
    assert saved["correction"]["used"] is True and saved["correction"] == json.loads(json.dumps(res["correction"]))
    mat = Material.from_fit(run)
    assert mat.correction and any("correction" in n for n in mat.notes)
    assert mat.to_gltf()["extras"]["opengonio"]["correction"]["used"] is True      # travels with the file; engines ignore it
    assert Material.from_fit({"base_color": 0.5, "roughness": 0.5, "metallic": 0.0, "correction": {"used": False}}).correction is None


def test_renderer_applies_it_to_the_lamp_light_only():
    from opengonio.render import mesh as meshes
    from opengonio.render.material import Material
    from opengonio.render.raster import render
    d = with_f(grid(), velvety(grid()))
    base = fit.fit(d)
    plain = Material.from_fit({**base})
    fixed = Material.from_fit({**base, "correction": fit.learn_correction(d)})
    ball = meshes.uv_sphere(25.0, 24, 48)
    a, b = render(ball, plain, size=(96, 96))["linear"], render(ball, fixed, size=(96, 96))["linear"]
    assert not np.allclose(a, b) and a.shape == b.shape
    dark_a, dark_b = (render(ball, m, size=(96, 96), lamp_irradiance=0.0)["linear"] for m in (plain, fixed))
    assert np.allclose(dark_a, dark_b)                                # no lamp: the sky term is untouched
    assert math.isfinite(float(b.max()))
