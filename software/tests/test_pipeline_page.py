"""The website's pipeline page (docs/pipeline.html, docs/og/nn-pipeline.js): one row of a run followed from the
angles through the chosen encoding, the five networks, the logarithm and back to a reflectance, then through every
later stage to the passport. The page computes in the browser; here the same script runs in Node and its numbers are
compared with the Python package: same encoding, same scale, same network answers, same fixed formulas."""
import json
import re
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

from opengonio.passport import ensemble, features, halfdiff
from opengonio.passport.network import Network

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
node = shutil.which("node")
needs_node = pytest.mark.skipif(node is None, reason="Node.js not installed")
ENCODINGS = ("halfdiff", "machine", "halfdiff_cs")


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def run(code: str):
    src = "globalThis.window = globalThis;\n" + "".join(read(f"docs/og/{f}.js") for f in ("nn-math", "nn-derive", "nn-pipeline")) + code
    out = subprocess.run([node, "-"], input=src, capture_output=True, text=True, timeout=300, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


@lru_cache(maxsize=None)
def built(encoding: str) -> dict:
    return run(f"const m = OGPIPE.build({{encoding: '{encoding}'}}); console.log(JSON.stringify({{m: m, html: OGPIPE.html(m)}}));")


def python_ensemble(m: dict) -> ensemble.Ensemble:
    nets = []
    for n in m["nets"]:
        net = Network([3, 8, 6, 1], "tanh", n["seed"])
        net.weights = [np.array(w) for w in n["W"]]
        net.input_mean, net.input_std = np.array(n["inMean"]), np.array(n["inStd"])
        net.target_mean, net.target_std = np.array([n["tMean"]]), np.array([n["tStd"]])
        nets.append(net)
    return ensemble.Ensemble(nets, scale=m["scale"])


@needs_node
def test_the_encodings_and_the_scale_are_the_packages():
    got = run("""const d = OGNN.dataset(240, 7); console.log(JSON.stringify({rows: d.raw.slice(0, 40),
        hd: d.raw.slice(0, 40).map(r => OGPIPE.encode('halfdiff', r)), cs: d.raw.slice(0, 40).map(r => OGPIPE.encode('halfdiff_cs', r)),
        ma: d.raw.slice(0, 40).map(r => OGPIPE.encode('machine', r)), back: d.raw.slice(0, 40).map(r => OGPIPE.decode(r.th, r.td, r.pd)),
        scale: OGPIPE.workingScale(d.raw.map(r => r.f)), f: d.raw.map(r => r.f), list: OGPIPE.ENCODINGS}));""")
    a = np.array([[r["ti"], r["pi"], r["to"], r["po"]] for r in got["rows"]])
    th, td, pd = halfdiff.encode(*a.T)
    assert np.allclose(got["hd"], np.stack([th, td, pd], 1))
    assert np.allclose(got["cs"], np.stack([th, td, np.cos(2 * pd), np.sin(2 * pd)], 1))
    turn = np.abs((a[:, 3] - a[:, 1] + np.pi) % (2 * np.pi) - np.pi)
    assert np.allclose(got["ma"], np.stack([a[:, 0], a[:, 2], turn], 1))
    wi, wo = halfdiff.decode(th, td, pd)
    assert np.allclose([b["wi"] for b in got["back"]], wi) and np.allclose([b["wo"] for b in got["back"]], wo)
    assert got["scale"] == pytest.approx(ensemble.working_scale(np.array(got["f"])))
    assert [e["id"] for e in got["list"]] == list(ENCODINGS) and [e["id"] for e in got["list"] if e["project"]] == ["halfdiff"]


@needs_node
def test_the_followed_row_and_every_later_stage_are_what_the_package_computes_from_the_same_weights():
    m = built("halfdiff")["m"]
    ens, s = python_ensemble(m), m["sample"]
    angles = np.array([[s["raw"]["ti"], s["raw"]["pi"], s["raw"]["to"], s["raw"]["po"]]])
    mean, spread = ens.predict(angles)
    assert s["mean"] == pytest.approx(mean[0, 0]) and s["spread"] == pytest.approx(spread[0, 0])
    assert s["reflectance"] == pytest.approx(ens.reflectance(angles)[0, 0])
    assert [n["seed"] for n in m["nets"]] == list(ensemble.SEEDS) and len(s["perNet"]) == 5
    rows = np.array([[r["ti"], r["pi"], r["to"], r["po"]] for r in m["rows"]])
    want, f = features.summary(ens, rows), m["features"]
    assert f["top1"] == pytest.approx(want["top1_share"], abs=1e-4) and f["peak"] == pytest.approx(want["peak_per_sr"], abs=1e-4)
    assert f["finish"]["class"] == want["finish"]["class"] and f["finish"]["near"] == want["finish"]["near"]
    assert f["width"] == want["highlight_width_raw_deg"] and f["resolved"] == want["highlight_resolved"]
    assert f["meanSpread"] == pytest.approx(want["mean_spread"], abs=1e-4)
    for k in ("diffuse", "transition", "specular"):
        assert f["lobes"][k] == pytest.approx(want["lobes"][k], abs=1e-9)
    for share in (0.001, 0.02, 0.10, 0.115, 0.2, 0.5, 0.9):
        js = run(f"console.log(JSON.stringify(OGPIPE.finish({share})));")
        assert (js["class"], js["level"], js["near"]) == tuple(features.finish(share)[k] for k in ("class", "level", "near"))


@needs_node
@pytest.mark.parametrize("encoding", ENCODINGS)
def test_training_keeps_the_best_epoch_and_the_page_shows_every_stage_with_numbered_equations(encoding):
    m, html = built(encoding)["m"], built(encoding)["html"]
    assert not re.search(r"NaN|undefined|Infinity", html)
    for n in m["nets"]:
        v = n["log"]["validation"]
        assert n["bestEpoch"] == int(np.argmin(v)) + 1 and n["bestError"] == pytest.approx(min(v)) and len(v) <= 400
        assert n["stopped"] in ("patience", "epochs") and (n["stopped"] == "epochs" or len(v) - n["bestEpoch"] == 40)
    numbers = [int(x) for x in re.findall(r'<span class="dv-n">\((\d+)\)</span>', html)]
    first = [x for i, x in enumerate(numbers) if x not in numbers[:i]]
    assert first == list(range(1, max(numbers) + 1)) and max(numbers) >= 30          # numbered in order, none skipped
    ids = re.findall(r'<section[^>]* id="([a-z0-9-]+)"', html)
    assert ids == ["p-data", "p-encode", "p-scale", "p-forward", "p-backward", "p-train", "p-ensemble", "p-decode",
                   "p-planner", "p-lobes", "p-finish", "p-params", "p-sentence", "p-passport"]
    s = m["sample"]
    fmt = lambda v: ("0.000" if abs(v) < 0.0005 else f"{v:.3f}").replace("-", "−")     # noqa: E731
    for value in (s["mean"], s["spread"], s["x"][0], s["z"][0], s["perNet"][0]["y"], s["perNet"][4]["u"], m["features"]["top1"]):
        assert fmt(value) in html, value
    assert f'{s["reflectance"]:.4f}' in html and f'{s["raw"]["f"]:.4f}' in html
    for words in ("not trained", "Simulated", "softmax", "one-channel"):         # what is a rule today, said where it is used
        assert words in html, words
    assert m["encoding"] == encoding and len(s["x"]) == len(m["names"]) == (4 if encoding == "halfdiff_cs" else 3)


@needs_node
def test_the_three_encodings_are_compared_on_rows_no_network_trained_on():
    got = {e: built(e)["m"] for e in ENCODINGS}
    for e, m in got.items():
        assert m["r2"] is not None and m["r2"] < 1.0, e
        assert f'{m["r2"]:.3f}'.replace("-", "−") in built(e)["html"]
    table = run("console.log(JSON.stringify(OGPIPE.compare()));")
    assert [row["id"] for row in table] == list(ENCODINGS)
    for row in table:
        assert row["r2"] == pytest.approx(got[row["id"]]["r2"]) and row["top1"] == pytest.approx(got[row["id"]]["features"]["top1"])


def test_the_page_is_part_of_the_site_and_prints():
    import site_nav
    page = read("docs/pipeline.html")
    assert "pipeline.html" in json.dumps(site_nav.GROUPS) and site_nav.PATH.index("pipeline.html") == site_nav.PATH.index("derivation.html") + 1
    assert 'docs" / "pipeline.html"' in read("tools/check.py")
    assert 'href="pipeline.html"' in read("docs/network.html") and 'href="pipeline.html"' in read("docs/derivation.html")
    for src in ("og/nn-math.js", "og/nn-derive.js", "og/nn-pipeline.js"):
        assert f'src="{src}"' in page
    assert 'id="pp-encoding"' in page and 'id="pp-print"' in page and "needs JavaScript" in page and len(re.findall(r"<h1", page)) == 1
    assert re.search(r"@media print\s*\{[^@]*\.pp-", read("docs/og/network.css"), re.S)
