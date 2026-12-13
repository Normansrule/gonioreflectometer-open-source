"""The website's one-page derivation (docs/derivation.html, docs/og/nn-derive.js): every equation of a small network
from the inputs to the weight update, derived once with symbols and then worked with numbers for several rounds in a
row. The numbers on the page must be the numbers of the Python network (opengonio.passport.network), round after
round, and each round must start from the weights the round before ended with. The arithmetic runs in Node."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from opengonio.passport.network import ACTIVATIONS, Network

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
node = shutil.which("node")
needs_node = pytest.mark.skipif(node is None, reason="Node.js not installed")


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def run(code: str):
    src = "globalThis.window = globalThis;\n" + read("docs/og/nn-math.js") + read("docs/og/nn-derive.js") + code
    out = subprocess.run([node, "-"], input=src, capture_output=True, text=True, timeout=120, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


@needs_node
@pytest.mark.parametrize("activation", ACTIVATIONS)
def test_every_round_is_the_python_network_and_starts_where_the_last_one_ended(activation):
    got = run(f"console.log(JSON.stringify(OGDERIVE.rounds({{activation: '{activation}', rate: 0.1, count: 3}})));")
    assert [r["sample"] for r in got] == [0, 1, 0]                          # A, B, then A again to see what was learned
    net = Network([3, 4, 3, 1], activation, seed=1)
    net.weights = [np.array(m) for m in got[0]["W"]]
    for k, r in enumerate(got):
        assert all(np.allclose(a, b) for a, b in zip(r["W"], net.weights)), k   # this round's start = last round's end
        x, t = np.array([r["x"]]), np.array([r["t"]])
        assert np.allclose(r["f"]["y"], net.forward(x)[0]) and np.isclose(r["b"]["error"], net.error(x, t))
        grads = net.gradients(x, t)
        assert all(np.allclose(a, b) for a, b in zip(r["b"]["grads"], grads))
        net.step(grads, 0.1)
        assert all(np.allclose(a, b) for a, b in zip(r["after"], net.weights))
        assert np.isclose(r["errorAfter"], net.error(x, t))                 # the same sample asked again with the new weights


@needs_node
def test_the_page_text_has_every_equation_once_and_every_round_with_its_numbers():
    got = run("const o = {activation: 'tanh', rate: 0.1, count: 3}; console.log(JSON.stringify({html: OGDERIVE.html(o), rounds: OGDERIVE.rounds(o), n: OGDERIVE.EQUATIONS}));")
    html, rounds = got["html"], got["rounds"]
    assert not re.search(r"NaN|undefined|Infinity", html)
    general = html[html.index('id="general"'):html.index('id="round-1"')]
    numbers = [int(n) for n in re.findall(r'<span class="dv-n">\((\d+)\)</span>', general)]
    assert numbers == list(range(1, got["n"] + 1)) and got["n"] >= 17      # forward, error, backward, update: numbered in order
    for words in ("chain rule", "all in one", "bias"):
        assert words in general.lower(), words
    for k in (1, 2, 3):
        part = html[html.index(f'id="round-{k}"'):html.index(f'id="round-{k + 1}"') if k < 3 else html.index('id="summary"')]
        used = {int(n) for n in re.findall(r'<span class="dv-n">\((\d+)\)</span>', part)}
        assert set(range(2, 18)) - {7} <= used, (k, sorted(used))           # each round works through the equations by number
        r = rounds[k - 1]
        fmt = lambda v: ("0.000" if abs(v) < 0.0005 else f"{v:.3f}").replace("-", "−")     # noqa: E731
        for value in (r["f"]["y"][0], r["b"]["error"], r["b"]["deltas"][0][2], r["after"][0][3][3], r["b"]["grads"][1][1][2]):
            assert fmt(value) in part, (k, value)
    fell = rounds[2]["b"]["error"] < rounds[0]["b"]["error"]               # sample A the second time: the page says which way it went
    summary = html[html.index('id="summary"'):html.index('id="batch"')]
    assert ("moved toward the target" in summary) == fell and ("pushed it the other way" in summary) == (not fell)
    assert 'id="summary"' in html and 'id="batch"' in html


def test_the_page_is_part_of_the_site_and_prints():
    import site_nav
    page = read("docs/derivation.html")
    assert "derivation.html" in json.dumps(site_nav.GROUPS) and "derivation.html" in site_nav.PATH
    assert site_nav.PATH.index("derivation.html") == site_nav.PATH.index("network.html") + 1
    assert 'docs" / "derivation.html"' in read("tools/check.py")
    assert 'href="derivation.html"' in read("docs/network.html")           # the step-by-step page leads to the whole thing
    assert 'src="og/nn-math.js"' in page and 'src="og/nn-derive.js"' in page and len(re.findall(r"<h1", page)) == 1
    assert "needs JavaScript" in page and 'id="dv-print"' in page
    css = read("docs/og/network.css")
    assert re.search(r"@media print\s*\{[^@]*\.dv-", css, re.S)
    assert "Simulated" in page                                             # the samples are a simulated surface, and it says so


@needs_node
@pytest.mark.parametrize("activation", ACTIVATIONS)
def test_the_table_of_many_rounds_is_what_the_python_network_reaches(activation):
    got = run(f"const o = {{activation: '{activation}', rate: 0.1, count: 3}}; console.log(JSON.stringify({{long: OGDERIVE.longRun(o), r: OGDERIVE.rounds(o), html: OGDERIVE.html(o)}}));")
    long, r = got["long"], got["r"]
    assert [row["rounds"] for row in long] == [0, 2, 10, 50, 200]
    net = Network([3, 4, 3, 1], activation, seed=1)
    net.weights = [np.array(m) for m in r[0]["W"]]
    X, T = [np.array([r[k]["x"]]) for k in (0, 1)], [np.array([r[k]["t"]]) for k in (0, 1)]
    mean = lambda: (net.error(X[0], T[0]) + net.error(X[1], T[1])) / 2     # noqa: E731
    want = {0: mean()}
    for k in range(200):
        net.step(net.gradients(X[k % 2], T[k % 2]), 0.1)
        if k + 1 in (2, 10, 50, 200):
            want[k + 1] = mean()
    for row in long:
        assert np.isclose(row["error"], want[row["rounds"]], rtol=1e-6, atol=1e-12), row
    summary = got["html"][got["html"].index('id="summary"'):got["html"].index('id="batch"')]
    assert "If the rounds go on" in summary and "two samples" in summary   # and it says this is not yet a trained model
