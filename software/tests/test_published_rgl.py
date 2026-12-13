"""Step M48.1, second database: read a material of the RGL-EPFL database [R16] (Dupuy and Jakob, 2018 [R15]).

The database's files are not ours to ship, so the tests write a file in its layout (the "tensor file" its own loader
reads) from a known surface and read it back. The reader follows the database authors' loader (github.com/rgl-epfl/brdf-loader,
powitacq_rgb, commit c9ea6f9) step for step. Not checked here: agreement with that loader's output, and a real database file."""
import json
import math
import struct

import numpy as np
import pytest

from opengonio import cli, fit, published, rgl
from test_published import _run

DTYPES = {np.dtype("uint8"): 1, np.dtype("float32"): 10}


def write_tensor(path, fields):
    """The container: 'tensor_file', version 1.0, then name, rank, type, offset and shape per field, then the data."""
    head = 12 + 2 + 4 + sum(2 + len(k.encode()) + 2 + 1 + 8 + 8 * v.ndim for k, v in fields.items())
    out, blobs, at = [b"tensor_file\0", struct.pack("<BBI", 1, 0, len(fields))], [], head
    for name, arr in fields.items():
        out.append(struct.pack("<H", len(name.encode())) + name.encode() + struct.pack("<HBQ", arr.ndim, DTYPES[arr.dtype], at))
        out.append(struct.pack(f"<{arr.ndim}Q", *arr.shape))
        blobs.append(arr.tobytes())
        at += arr.nbytes
    path.write_bytes(b"".join(out + blobs))
    return path


def rgl_fields(base, rough, metal, tint=(1.0, 1.0, 1.0), n_theta=20, res=48, n_phi=1):
    """Lambert + GGX in the database's layout: slices over the lamp's angle, each tabulated over a warped half-vector.
    n_phi > 1: slices over the lamp's turn as well, brighter along x than along y (a made-up brushed surface)."""
    a2 = max(rough, 0.05) ** 4
    ggx_d = lambda t: a2 / (math.pi * (np.cos(t) ** 2 * (a2 - 1) + 1) ** 2)                      # noqa: E731
    theta_i = (np.linspace(0.0, 0.97, n_theta) ** 2 * (math.pi / 2)).astype("f4")
    phi_i = np.zeros(1, "f4") if n_phi == 1 else np.linspace(-math.pi, math.pi, n_phi).astype("f4")
    u = np.linspace(0.0, 1.0, 64)
    ndf = np.repeat(ggx_d(rgl.u2theta(u))[None], 2, 0).astype("f4")                              # (phi, theta)
    sigma = np.repeat(np.cos(rgl.u2theta(u))[None].clip(0.02), 2, 0).astype("f4")                # projected area of a height field
    g = np.linspace(0.0, 1.0, res)
    tm, pm = np.meshgrid(rgl.u2theta(g), rgl.u2phi(g))                                           # rows: phi, columns: theta
    lamp = lambda t, p: np.array([math.sin(t) * math.cos(p), math.sin(t) * math.sin(p), math.cos(t)])   # noqa: E731
    m = np.stack([np.sin(tm) * np.cos(pm), np.sin(tm) * np.sin(pm), np.cos(tm)], -1)
    vndf = np.empty((n_phi, n_theta, res, res), "f4")
    for j, p in enumerate(phi_i):
        for k, t in enumerate(theta_i):
            vndf[j, k] = ggx_d(tm) * np.clip(m @ lamp(t, p), 0, None) * np.sin(tm) * np.sqrt(np.clip(tm, 1e-4, None)) + 1e-3
    fields = {"description": np.frombuffer(b"test surface, not a measurement", "u1"), "jacobian": np.zeros(1, "u1"),
              "theta_i": theta_i, "phi_i": phi_i, "ndf": ndf, "sigma": sigma, "vndf": vndf,
              "luminance": np.ones((n_phi, n_theta, res, res), "f4")}
    warp = rgl.Warp(vndf.astype(float), (phi_i, theta_i), cdf=True)
    sx, sy = np.meshgrid(g, g)
    n = sx.size
    rgb = np.zeros((n_phi, n_theta, 3, res, res), "f4")
    for j, p in enumerate(phi_i):
        for k, t in enumerate(theta_i):
            uw, _ = warp.sample(np.stack([sx.ravel(), sy.ravel()], -1), (np.full(n, float(p)), np.full(n, float(t))))
            th, ph = rgl.u2theta(uw[:, 0]), rgl.u2phi(uw[:, 1])                # with one phi_i (lamp along x) the turn from the lamp is the turn itself
            h = np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)], -1)
            wi = np.broadcast_to(lamp(t, p), h.shape)
            wo = 2 * (wi * h).sum(-1, keepdims=True) * h - wi
            ok = (wo[:, 2] > 1e-3) & ((wi * h).sum(-1) > 0)
            f = np.where(ok, fit.ggx(wi, np.where(ok[:, None], wo, [0.0, 0.0, 1.0]), base, rough, metal), 0.0)
            f = f * (1.0 if n_phi == 1 else 1.0 + 0.3 * math.cos(2 * p))
            scale = 4 * np.interp(rgl.theta2u(t), u, sigma[0]) / np.interp(uw[:, 0], u, ndf[0])
            for c in range(3):
                rgb[j, k, c] = (f * scale * tint[c]).reshape(res, res)
    fields["rgb"] = rgb
    return fields


def rgl_file(path, base, rough, metal, tint=(1.0, 1.0, 1.0)):
    return write_tensor(path, rgl_fields(base, rough, metal, tint))


def directions(n, seed, floor=0.35):
    rng = np.random.default_rng(seed)
    a, b = rng.normal(size=(n, 3)), rng.normal(size=(n, 3))
    a[:, 2], b[:, 2] = np.abs(a[:, 2]) + floor, np.abs(b[:, 2]) + floor
    return a / np.linalg.norm(a, axis=1, keepdims=True), b / np.linalg.norm(b, axis=1, keepdims=True)


def test_reads_the_layout_and_refuses_anything_else(tmp_path):
    m = rgl.read_rgl(rgl_file(tmp_path / "x_rgb.bsdf", 0.4, 0.5, 0.0))
    assert m.isotropic and m.description == "test surface, not a measurement" and len(m.theta_i) == 20
    (tmp_path / "bad.bsdf").write_bytes(b"not a tensor file at all, just text")
    with pytest.raises(ValueError, match="not an RGL"):
        rgl.read_rgl(tmp_path / "bad.bsdf")
    whole = (tmp_path / "x_rgb.bsdf").read_bytes()
    (tmp_path / "cut.bsdf").write_bytes(whole[:-100])                          # a download that stopped early
    with pytest.raises(ValueError, match="cut short"):
        rgl.read_rgl(tmp_path / "cut.bsdf")
    spectral = rgl_fields(0.4, 0.5, 0.0)
    spectral["spectra"] = spectral.pop("rgb")                                  # the database's *_spec.bsdf files
    with pytest.raises(ValueError, match="_rgb.bsdf"):
        rgl.read_rgl(write_tensor(tmp_path / "x_spec.bsdf", spectral))


def test_the_warp_and_its_inverse_undo_each_other(tmp_path):
    m = rgl.read_rgl(rgl_file(tmp_path / "x_rgb.bsdf", 0.4, 0.5, 0.0))
    s = np.random.default_rng(5).uniform(0.02, 0.98, (400, 2))
    par = (np.zeros(400), np.random.default_rng(6).uniform(0.0, 1.3, 400))
    there, pdf = m.vndf.sample(s, par)
    back, pdf2 = m.vndf.invert(there, par)
    assert np.allclose(back, s, atol=2e-6) and np.allclose(pdf, pdf2, rtol=1e-6)


def test_eval_returns_the_surface_the_file_was_written_from(tmp_path):
    m = rgl.read_rgl(rgl_file(tmp_path / "x_rgb.bsdf", 0.4, 0.5, 0.0, tint=(1.0, 0.5, 0.25)))
    wi, wo = directions(400, 2)
    got, want = m.eval(wi, wo), fit.ggx(wi, wo, 0.4, 0.5, 0.0)
    err = np.abs(got[:, 0] / want - 1)
    assert np.median(err) < 0.02 and np.percentile(err, 95) < 0.10             # tables are interpolated, not exact
    assert np.allclose(got[:, 1], 0.5 * got[:, 0], rtol=1e-5) and np.allclose(got[:, 2], 0.25 * got[:, 0], rtol=1e-5)
    below = m.eval(wi, wo * [1, 1, -1])
    assert (below == 0).all()                                                  # as the database's loader: nothing below the surface
    assert np.isnan(m.lookup(wi, wo * [1, 1, -1])).all() and np.allclose(m.lookup(wi, wo), got.mean(1))
    assert np.allclose(m.lookup(wi, wo, "g"), got[:, 1])


def test_a_file_with_slices_over_the_lamps_turn_is_read_with_the_turn(tmp_path):
    """Files of materials that are not isotropic: more than two phi_i, the half-way direction's turn is absolute."""
    path = write_tensor(tmp_path / "brushed_rgb.bsdf", rgl_fields(0.4, 0.5, 0.0, n_theta=14, res=32, n_phi=25))
    m = rgl.read_rgl(path)
    assert not m.isotropic and len(m.phi_i) == 25
    wi, wo = directions(400, 4, floor=0.6)
    turn = np.arctan2(wi[:, 1], wi[:, 0])
    got, want = m.eval(wi, wo)[:, 0], fit.ggx(wi, wo, 0.4, 0.5, 0.0) * (1.0 + 0.3 * np.cos(2 * turn))
    err = np.abs(got / want - 1)
    assert np.median(err) < 0.03 and np.percentile(err, 95) < 0.12
    plain = fit.ggx(wi, wo, 0.4, 0.5, 0.0)
    assert np.median(np.abs(got / plain - 1)) > 2 * np.median(err)             # the turn matters: ignoring it is clearly worse
    part = rgl_fields(0.4, 0.5, 0.0, n_theta=6, res=8, n_phi=5)
    part["phi_i"] = np.linspace(0.0, math.pi, 5).astype("f4")                  # half a circle: the loader refuses it too
    with pytest.raises(ValueError, match="part of a circle"):
        rgl.read_rgl(write_tensor(tmp_path / "half_rgb.bsdf", part))


def test_compare_takes_either_database_and_says_which(tmp_path):
    ref = rgl_file(tmp_path / "plastic_rgb.bsdf", 0.3, 0.42, 0.0)
    near = published.compare(_run(tmp_path, "near", 0.45), ref)
    far = published.compare(_run(tmp_path, "far", 0.7), ref)
    assert near["agree"] is True and abs(near["roughness_ratio"] - 0.45 / 0.42) < 0.08
    assert far["agree"] is False and far["roughness_ratio"] > 1.2
    assert "RGL" in near["published"]["source"] and "MERL" not in near["published"]["source"]
    assert near["published"]["file"] == "plastic_rgb.bsdf" and "nearest bin" not in near["note"] and "interpolated" in near["note"]
    saved = json.loads((tmp_path / "near" / "published.json").read_text(encoding="utf-8"))
    assert saved["published"]["description"] == "test surface, not a measurement"
    assert "plastic_rgb.bsdf" in (tmp_path / "near" / "published.svg").read_text(encoding="utf-8")


def test_command_and_a_file_of_neither_database(tmp_path, capsys):
    run = _run(tmp_path, "run", 0.42)
    assert cli.main(["compare", str(run), str(rgl_file(tmp_path / "plastic_rgb.bsdf", 0.3, 0.42, 0.0))]) == 0
    assert '"agree": true' in capsys.readouterr().out
    (tmp_path / "notes.txt").write_text("hello", encoding="utf-8")
    assert cli.main(["compare", str(run), str(tmp_path / "notes.txt")]) == 2
    err = capsys.readouterr().err
    assert "MERL" in err and "RGL" in err
