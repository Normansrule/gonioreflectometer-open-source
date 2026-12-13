"""The website's "learn the network" page computes with docs/og/nn-math.js. The numbers a reader follows by hand
there must be the numbers the Python network (opengonio.passport.network) produces: same forward pass, same
gradients, same update, same half and difference angles. The arithmetic runs in Node."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from opengonio import fit
from opengonio.passport import halfdiff
from opengonio.passport.network import ACTIVATIONS, Network

ROOT = Path(__file__).resolve().parents[2]
MATH = (ROOT / "docs/og/nn-math.js").read_text(encoding="utf-8")
PAGE = (ROOT / "docs/network.html").read_text(encoding="utf-8")
UI = (ROOT / "docs/og/nn-page.js").read_text(encoding="utf-8")
node = shutil.which("node")
needs_node = pytest.mark.skipif(node is None, reason="Node.js not installed")


def run(code: str):
    out = subprocess.run([node, "-"], input="globalThis.window = globalThis;\n" + MATH + code, capture_output=True, text=True, timeout=60, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


@needs_node
@pytest.mark.parametrize("activation", ACTIVATIONS)
def test_forward_backward_and_one_step_equal_the_python_network(activation):
    rng = np.random.default_rng(9)
    net = Network([3, 4, 3, 1], activation, seed=5)
    for w in net.weights:
        w[:, 0] = rng.normal(0, 0.3, len(w))
    x, t = rng.normal(size=(1, 3)), rng.normal(size=(1, 1))
    w = json.dumps([m.tolist() for m in net.weights])
    got = run(f"const W = {w}, f = OGNN.forward(W, {x[0].tolist()}, '{activation}'), b = OGNN.backward(W, f, {t[0].tolist()}, '{activation}');"
              f"console.log(JSON.stringify({{y: f.y, z: f.layers.map(l => l.z), a: f.layers.map(l => l.a), error: b.error, grads: b.grads, deltas: b.deltas,"
              f" after: OGNN.step(W, b.grads, 0.1)}}));")
    assert np.allclose(got["y"], net.forward(x)[0]) and np.isclose(got["error"], net.error(x, t))
    assert all(np.allclose(a, b[0]) for a, b in zip(got["a"], net.outputs))
    grads = net.gradients(x, t)
    assert all(np.allclose(a, b) for a, b in zip(got["grads"], grads))
    net.step(grads, 0.1)
    assert all(np.allclose(a, b) for a, b in zip(got["after"], net.weights))


@needs_node
def test_a_batch_gradient_is_the_average_and_an_epoch_lowers_the_error():
    rng = np.random.default_rng(10)
    net = Network([3, 4, 3, 1], "tanh", seed=6)
    X, T = rng.normal(size=(12, 3)), rng.normal(size=(12, 1))
    w = json.dumps([m.tolist() for m in net.weights])
    got = run(f"const W = {w}, X = {X.tolist()}, T = {T.tolist()}; const g = OGNN.batchGradients(W, X, T, 'tanh');"
              "const d = OGNN.dataset(240, 7); let V = OGNN.init([3, 4, 3, 1], 'tanh', 3); const e0 = OGNN.meanError(V, d.train.X, d.train.T, 'tanh');"
              "const rnd = OGNN.rng(1); for (let k = 0; k < 30; k++) V = OGNN.trainEpoch(V, d.train.X, d.train.T, 0.05, 8, 'tanh', rnd).weights;"
              "console.log(JSON.stringify({grads: g.grads, error: g.error, e0, e1: OGNN.meanError(V, d.train.X, d.train.T, 'tanh'),"
              " n: [d.train.X.length, d.valid.X.length], same: JSON.stringify(OGNN.init([3,4,3,1],'tanh',3)) === JSON.stringify(OGNN.init([3,4,3,1],'tanh',3)),"
              " bias0: OGNN.init([3,4,3,1],'relu',2).every(m => m.every(r => r[0] === 0))}));")
    assert all(np.allclose(a, b) for a, b in zip(got["grads"], net.gradients(X, T))) and np.isclose(got["error"], net.error(X, T))
    assert got["e1"] < 0.25 * got["e0"] and got["n"] == [180, 60] and got["same"] and got["bias0"]


@needs_node
def test_the_pages_samples_are_the_simulated_surface_in_the_networks_three_angles():
    got = run("const d = OGNN.dataset(240, 7); console.log(JSON.stringify({raw: d.raw.slice(0, 40), surface: d.surface, mean: d.mean, std: d.std,"
              " x: d.train.X.slice(0, 5), ti: d.train.rows.slice(0, 5), tmean: d.tmean, tstd: d.tstd, t: d.train.T.slice(0, 5)}));")
    raw = np.array([[r[k] for k in ("ti", "pi", "to", "po", "th", "td", "pd", "f")] for r in got["raw"]])
    s = got["surface"]
    assert np.allclose(np.stack(halfdiff.encode(*raw[:, :4].T), 1), raw[:, 4:7], atol=1e-9)
    want = fit.ggx(halfdiff.vectors(raw[:, 0], raw[:, 1]), halfdiff.vectors(raw[:, 2], raw[:, 3]), s["base"], s["rough"], s["metal"])
    assert np.allclose(raw[:, 7], want, rtol=1e-9)
    rows = [got["raw"][i] for i in got["ti"]]
    assert np.allclose(got["x"], [[(r[k] - m) / d for k, m, d in zip(("th", "td", "pd"), got["mean"], got["std"])] for r in rows])
    assert np.allclose(got["t"], [[(np.log1p(r["f"]) - got["tmean"]) / got["tstd"]] for r in rows])


def test_the_page_walks_every_step_and_says_what_it_is():
    steps = re.findall(r'id: "([a-z0-9-]+)"', UI)
    assert steps == ["inputs", "weights", "sum1", "activation", "layer2", "output", "error", "back-output", "back-hidden2", "back-hidden1",
                     "descent", "sgd"]
    for word in ("tanh", "sigmoid", "ReLU", "leaky ReLU", "bias", "learning rate", "mini-batch", "epoch", "validation", "chain rule"):
        assert word in UI or word in PAGE, word
    assert "Simulated surface" in PAGE and "no measurement" in PAGE.lower()
    assert 'id="nn-graph"' in PAGE and 'id="nn-activation"' in PAGE and 'role="status"' in PAGE


@needs_node
def test_the_page_script_draws_every_step_for_every_activation():
    """A stand-in for the browser: enough of a document to run nn-page.js and collect what it writes."""
    stub = """
const els = {}; const el = id => els[id] || (els[id] = {id, innerHTML: "", textContent: "", value: "8", disabled: false, onclick: null, listeners: {},
  addEventListener(t, f) { this.listeners[t] = f; }, setAttribute() {}, removeAttribute() {}, scrollIntoView() {},
  querySelectorAll() { return this.id === "nn-steps" ? Array.from({length: 12}, (_, i) => el("step" + i)) : []; }});
globalThis.location = {hash: ""};
globalThis.document = {getElementById: el, addEventListener(t, f) { globalThis.ready = f; }};
"""
    out = subprocess.run([node, "-"], input="globalThis.window = globalThis;\n" + stub + MATH + UI + """
ready(); const seen = [];
for (const a of ["tanh", "sigmoid", "relu", "leaky_relu"]) {
  el("nn-activation").listeners.change({target: {value: a}});
  for (let i = 0; i < 12; i++) { el("step" + i).listeners.click(); seen.push([a, i, el("nn-title").textContent, el("nn-body").innerHTML.length, /NaN|undefined/.test(el("nn-body").innerHTML + el("nn-graph").innerHTML)]); }
}
el("step10").listeners.click(); const before = el("nn-status").textContent; el("nn-apply").onclick(); const applied = el("nn-status").textContent;
el("step11").listeners.click(); el("nn-epoch25").onclick();
console.log(JSON.stringify({seen, before, applied, trained: el("nn-body").innerHTML.match(/Epoch \\d+: training error [0-9.]+, validation error [0-9.]+/)[0], status: el("nn-status").textContent}));
""", capture_output=True, text=True, timeout=120, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-800:]
    got = json.loads(out.stdout)
    assert len(got["seen"]) == 48 and all(size > 200 and not bad for _, _, _, size, bad in got["seen"])
    assert [t for a, _, t, _, _ in got["seen"] if a == "tanh"][0].startswith("1 ·") and "Step taken" in got["applied"]
    assert got["trained"].startswith("Epoch 25") and "575 steps" in got["status"]


def test_the_network_picture_fits_its_card_on_a_desktop():
    """Audit C5: a minimum width made the picture wider than its card at 1280 px; the output neuron was cut off."""
    css = (ROOT / "docs/og/network.css").read_text(encoding="utf-8")
    plain = re.sub(r"@media[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", css)
    assert "#nn-graph" in plain and not re.search(r"#nn-graph\s*\{[^}]*min-width", plain)
    narrow = re.search(r"@media \(max-width: (\d+)px\)\s*\{[^@]*#nn-graph\s*\{[^}]*min-width: (\d+)px", css)
    assert narrow and int(narrow.group(1)) <= 700 and int(narrow.group(2)) >= 480          # on a phone it may scroll instead of shrinking


@needs_node
def test_the_first_sample_is_an_ordinary_direction_pair():
    """Audit R4: the first sample a reader meets was lamp 0.9 deg, camera 0 deg."""
    got = run("const r = OGNN.dataset(240, 7).raw[0]; console.log(JSON.stringify([r.ti, r.to, r.po, r.f]));")
    assert np.allclose(np.degrees(got[:3]), [30.0, 40.0, 170.0]) and got[3] > 0


def test_the_first_screen_shows_what_the_networks_are_for():
    """Audit R4: the right half of the first screen held one status line. It now shows the path from a run to a
    passport in four plain steps, without a number that could be taken for a measurement."""
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    page = (root / "docs" / "network.html").read_text(encoding="utf-8")
    intro = page[page.index('<section class="intro">'):page.index('<section id="learn">')]
    m = re.search(r'<ol class="pipe" aria-label="([^"]+)">(.*?)</ol>', intro, re.S)
    assert m and "run" in m.group(1).lower() and "passport" in m.group(1).lower()
    steps = re.findall(r"<li><b>([^<]+)</b>([^<]*)</li>", m.group(2))
    assert len(steps) == 4 and all(text.strip() for _, text in steps)
    assert not re.search(r"\d", "".join(text for _, text in steps).replace("five", ""))   # words only: nothing to mistake for a result
    assert 'class="note"' in intro and "Simulated" in intro                              # the status line stays
    css = (root / "docs" / "og" / "network.css").read_text(encoding="utf-8")
    assert re.search(r"\.pipe li\s*\{", css) and "counter-increment" in css
