"""Step M48.1: compare a run with a published MERL measurement, fitted with the same model at the same angles.
The MERL files are not ours to ship, so the tests write a file in MERL's layout from a known surface."""
import json
import math

import numpy as np
import pytest

from opengonio import cli, fit, published
from test_correction import grid, with_f


def merl_file(path, base, rough, metal, tint=(1.0, 1.0, 1.0)):
    """A file in MERL's layout holding Lambert + GGX: 3 ints, then red, green and blue tables as doubles."""
    wi, wo = published.bin_directions()
    f = fit.ggx(wi, wo, base, rough, metal)
    f = np.where((wi[..., 2] > 0) & (wo[..., 2] > 0), f, -1.0)                 # below the horizon: MERL marks it negative
    planes = [np.where(f < 0, -1.0, f * t) / s for t, s in zip(tint, published.SCALE)]
    with open(path, "wb") as fh:
        np.array(published.DIMS, "<i4").tofile(fh)
        np.stack(planes).astype("<f8").tofile(fh)
    return path


def test_reads_the_layout_and_refuses_anything_else(tmp_path):
    t = published.read_merl(merl_file(tmp_path / "x.binary", 0.5, 0.5, 0.0, tint=(1.0, 0.5, 0.25)))
    assert t.shape == (3, 90, 90, 180)
    ok = t[0] > 0
    assert np.allclose(t[1][ok] / t[0][ok], 0.5) and np.allclose(t[2][ok] / t[0][ok], 0.25)     # each channel's own scale undone
    (tmp_path / "bad.binary").write_bytes(b"\x01\x00\x00\x00" * 3 + b"\x00" * 64)
    with pytest.raises(ValueError, match="not a MERL"):
        published.read_merl(tmp_path / "bad.binary")
    whole = (tmp_path / "x.binary").read_bytes()
    (tmp_path / "cut.binary").write_bytes(whole[:-8])                         # a download that stopped early
    with pytest.raises(ValueError, match="not a MERL"):
        published.read_merl(tmp_path / "cut.binary")


def test_lookup_returns_the_surface_at_any_direction_pair(tmp_path):
    t = published.read_merl(merl_file(tmp_path / "x.binary", 0.4, 0.5, 0.0))
    rng = np.random.default_rng(2)
    a, b = rng.normal(size=(300, 3)), rng.normal(size=(300, 3))
    a[:, 2], b[:, 2] = np.abs(a[:, 2]) + 0.3, np.abs(b[:, 2]) + 0.3
    wi, wo = a / np.linalg.norm(a, axis=1, keepdims=True), b / np.linalg.norm(b, axis=1, keepdims=True)
    got, want = published.lookup(t, wi, wo), fit.ggx(wi, wo, 0.4, 0.5, 0.0)
    assert np.median(np.abs(got / want - 1)) < 0.02 and np.max(np.abs(got / want - 1)) < 0.25   # nearest bin, 1 degree wide
    assert np.allclose(published.lookup(t, wo, wi), got, rtol=1e-12)                              # MERL stores half of phi: reciprocity


def test_fit_of_the_published_table_at_the_runs_angles_recovers_its_roughness(tmp_path):
    t = published.read_merl(merl_file(tmp_path / "x.binary", 0.3, 0.42, 0.0))
    d = published.sample(t, grid())
    p = fit.fit(d)
    assert abs(p["roughness"] / 0.42 - 1) < 0.1 and len(d["f"]) == len(grid()["theta_i"])


def _run(tmp_path, name, rough):
    import csv
    d = grid()
    wi, wo = fit._vec(d["theta_i"], d["phi_i"]), fit._vec(d["theta_r"], d["phi_r"])
    f = 2.5 * fit.ggx(wi, wo, 0.3, rough, 0.0) * (1 + 0.02 * np.random.default_rng(3).standard_normal(len(wi)))   # relative: an unknown scale
    run = tmp_path / name
    run.mkdir()
    with (run / "curve.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["theta_i", "phi_i", "theta_r", "phi_r", "brdf_per_sr"])
        w.writerows(zip(d["theta_i"], d["phi_i"], d["theta_r"], d["phi_r"], f))
    return run


def test_compare_says_agree_within_20_percent_and_not_beyond(tmp_path):
    ref = merl_file(tmp_path / "plastic.binary", 0.3, 0.42, 0.0)
    near = published.compare(_run(tmp_path, "near", 0.45), ref)
    far = published.compare(_run(tmp_path, "far", 0.7), ref)
    assert near["agree"] is True and abs(near["roughness_ratio"] - 0.45 / 0.42) < 0.08
    assert far["agree"] is False and far["roughness_ratio"] > 1.2
    assert near["criterion"] == "fitted roughness within 20 % of the published fit (step M48.1)"
    assert near["rows"] == near["rows_measured"] and near["channel"] == "mean of red, green, blue"
    assert 0 < near["curve_rms_pct_after_scaling"] < far["curve_rms_pct_after_scaling"]      # shape compared after one free scale
    saved = json.loads((tmp_path / "near" / "published.json").read_text(encoding="utf-8"))
    assert saved["agree"] is True and saved["published"]["file"] == "plastic.binary" and "sha256" in saved["published"]
    svg = (tmp_path / "near" / "published.svg").read_text(encoding="utf-8")
    assert svg.startswith("<svg") and "published" in svg and "measured" in svg


def test_rows_the_table_does_not_hold_are_left_out_and_counted(tmp_path):
    ref = merl_file(tmp_path / "plastic.binary", 0.3, 0.42, 0.0)
    path = ref
    t = published.read_merl(path)
    t[:, :, 60:, :] = -1.0                                    # as real files: no data at large difference angles
    with open(path, "wb") as fh:
        np.array(published.DIMS, "<i4").tofile(fh)
        (t / np.array(published.SCALE)[:, None, None, None]).astype("<f8").tofile(fh)
    r = published.compare(_run(tmp_path, "r", 0.42), path)
    assert r["rows"] < r["rows_measured"] and "left out" in r["note"]


def test_command(tmp_path, capsys):
    ref = merl_file(tmp_path / "plastic.binary", 0.3, 0.42, 0.0)
    run = _run(tmp_path, "run", 0.42)
    assert cli.main(["compare", str(run), str(ref)]) == 0
    assert '"agree": true' in capsys.readouterr().out
    assert cli.main(["compare", str(run), str(tmp_path / "none.binary")]) == 2
    assert "none.binary" in capsys.readouterr().err
    assert math.isclose(sum(published.SCALE) * 1500, 3.81)
