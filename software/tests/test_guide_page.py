"""The guide (docs/guide.html): a small network shown whole, the reader that tells which passage of the documentation a
question is about, and the agent around it. The page's numbers come from docs/og/guide.js; these tests run that file."""
import json
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
node = shutil.which("node")
needs_node = pytest.mark.skipif(node is None, reason="Node.js not installed")


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def run(code: str):
    src = "globalThis.window = globalThis;\n" + read("docs/og/guide-data.js") + read("docs/og/guide.js") + "const G = OGGUIDE, P = OGGUIDE_DATA.passages;\n" + code
    out = subprocess.run([node, "-"], input=src, capture_output=True, text=True, timeout=300, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


@lru_cache(maxsize=None)
def asked() -> dict:
    qs = ["Why is the mirror check done?", "M3 = 30 and M4 = 60", "M3 = 80, M4 = -40", "Is 0.9 per sr bright?", "a value of 0.318 per sr", "zxqv plorf", "How many pancakes fit on the table?"]
    return run("const m = G.reader(P, {}); const out = {curve: m.curve, score: G.score(m), size: m.enc.size, lines: m.set.length, a: {}};"
               f"for (const q of {json.dumps(qs)}) {{ const a = G.ask(m, q); out.a[q] = {{tool: a.tool, answer: a.answer, steps: a.steps.map(s => s.name), context: a.context.map(c => c.part),"
               " sources: a.sources.map(s => [s.title, s.page, s.url]), top: a.result.top ? a.result.top.map(t => t.p) : null, sum: a.result.logp ? Array.from(a.result.logp).reduce((s, v) => s + Math.exp(v), 0) : null,"
               " r: a.tool === 'lookup' ? null : a.result}; } console.log(JSON.stringify(out));")


def test_the_reading_matter_is_cut_from_the_wiki_and_nothing_else():
    import guide_data
    got = guide_data.passages()
    assert len(got) > 150 and {p["page"] for p in got} <= set(guide_data.PAGES)
    wiki = {page: guide_data.plain((ROOT / "wiki" / "src" / f"{page}.md").read_text(encoding="utf-8")) for page in guide_data.PAGES}
    for p in got:                                                          # every passage: its title and its opening words stand in its page
        assert p["title"] in wiki[p["page"]], (p["page"], p["title"])
        assert " ".join(p["text"].split("; ")[0].split()[:3]) in wiki[p["page"]], (p["page"], p["title"], p["text"][:40])
        assert sum(w.strip(".,;:()").isalpha() for w in p["text"].split()) >= 4, p["title"]   # words, not a row of numbers
    file = read("docs/og/guide-data.js")
    assert json.loads(file[file.index("{"):file.rindex("}") + 1])["passages"] == got, "run make build"


@needs_node
@pytest.mark.parametrize("act", ["tanh", "sigmoid", "relu", "leaky", "softplus", "linear"])
def test_the_backward_pass_agrees_with_the_definition_of_a_derivative(act):
    """Three hidden layers; each analytic gradient against moving one weight by a millionth."""
    got = run(f"console.log(JSON.stringify([G.gradcheck(G.make([2, 4, 4, 4, 1], '{act}', 'sigmoid', 3), [1, 0], 1), G.gradcheck(G.make([6, 5, 4, 3], '{act}', 'softmax', 4), [0.2, -0.4, 0.9, 0, 0.3, -0.7], 2)]))")
    assert max(got) < 1e-6, got


@needs_node
def test_xor_needs_a_bend_and_a_network_with_one_learns_it():
    got = run("const o = {task: 'xor', hidden: [4], rate: 0.5, epochs: 2000}; console.log(JSON.stringify(G.compare(o).map(r => [r.act, r.solved, r.of, r.median_loss, r.median_epochs])))")
    by = {r[0]: r for r in got}
    assert by["linear"][1] == 0 and abs(by["linear"][3] - 0.6931) < 0.001          # no bend: stuck at ln 2, a coin toss
    assert by["tanh"][1] == 5 and by["leaky"][1] == 5 and by["tanh"][3] < 0.01
    assert by["sigmoid"][4] > by["tanh"][4]                                         # same answer, several times slower: its slope is at most 0.25


@needs_node
def test_and_is_learned_even_without_a_bend():
    got = run("console.log(JSON.stringify(G.train({task: 'and', act: 'linear', hidden: [2], rate: 0.5, epochs: 2000, seed: 1}).accuracy))")
    assert got == 1


@needs_node
def test_the_reader_learns_and_its_probabilities_add_up():
    m = asked()
    assert m["curve"][0] > 4 and m["curve"][-1] < 0.3 and m["size"] > 800 and m["lines"] > 1000
    assert m["score"]["top1"] > 0.9 and m["score"]["top3"] > 0.95                    # passages with half their words removed, not practised on
    a = m["a"]["Why is the mirror check done?"]
    assert abs(a["sum"] - 1) < 1e-9 and a["top"] == sorted(a["top"], reverse=True)


@needs_node
def test_a_question_in_the_documentations_words_is_answered_by_quoting_it():
    a = asked()["a"]["Why is the mirror check done?"]
    assert a["tool"] == "lookup" and a["sources"][0][0] == "Mirror check" and a["sources"][0][2].endswith("/wiki/" + a["sources"][0][1])
    assert a["sources"][0][0] in a["answer"] and "M3 = M4 / 2" in a["answer"]
    assert "M3 = M4 / 2" in read("wiki/src/" + a["sources"][0][1] + ".md")           # the quote stands in the wiki
    assert a["steps"] == ["Read the question", "Choose a tool", "Run the tool", "Answer"] and a["context"] == ["rules", "tools", "question", "tool result"]


@needs_node
def test_it_says_when_it_does_not_know():
    a = asked()["a"]
    assert "do not know any word" in a["zxqv plorf"]["answer"] and a["zxqv plorf"]["sources"] == []
    pancakes = a["How many pancakes fit on the table?"]
    assert "not sure" in pancakes["answer"] and pancakes["top"][0] < 0.35 and 1 <= len(pancakes["sources"]) <= 3


@needs_node
def test_angles_are_calculated_not_looked_up():
    a = asked()["a"]["M3 = 30 and M4 = 60"]
    assert a["tool"] == "angles" and a["r"]["theta_i"] == 30 and a["r"]["theta_r"] == 30 and a["r"]["mirror"] is True and a["r"]["mirror_M3"] == 30
    b = asked()["a"]["M3 = 80, M4 = -40"]
    assert b["r"]["theta_i"] == 120 and b["r"]["measurable"] is False and "Not measurable" in b["answer"]
    assert "θi = M4 − M3" in read("wiki/src/Test-materials.md") and "M3 = M4 / 2" in read("wiki/src/Theory.md")   # the convention the tool follows


@needs_node
def test_a_reflectance_value_is_put_against_a_matte_white():
    a = asked()["a"]
    assert a["Is 0.9 per sr bright?"]["tool"] == "brightness" and "highlight" in a["Is 0.9 per sr bright?"]["answer"]
    white = a["a value of 0.318 per sr"]
    assert abs(white["r"]["ratio"] - 1) < 0.01 and "about as bright as a matte white" in white["answer"]


@needs_node
@pytest.mark.parametrize("encoding", ["tfidf", "binary", "trigram"])
def test_every_encoding_trains_a_reader_that_finds_the_mirror_check(encoding):
    got = run(f"const m = G.reader(P, {{encoding: '{encoding}'}}); const a = G.ask(m, 'mirror check'); console.log(JSON.stringify([m.curve[m.curve.length - 1], a.sources.map(s => s.title), G.score(m).top3]))")
    assert got[0] < 0.6 and "Mirror check" in got[1] and got[2] > 0.85, got
    if encoding == "trigram":                                                       # letter triples stand a misspelling
        assert "Mirror check" in run("const m = G.reader(P, {encoding: 'trigram'}); console.log(JSON.stringify(G.ask(m, 'miror chek').sources.map(s => s.title)))")


def test_the_page_is_registered_and_shows_the_whole_model():
    import site_nav
    page = read("docs/guide.html")
    assert "guide.html" in json.dumps(site_nav.GROUPS) and site_nav.PATH.index("guide.html") == site_nav.PATH.index("pipeline.html") + 1
    assert 'docs" / "guide.html"' in read("tools/check.py") and "tools/guide_data.py" in read("Makefile")
    for src in ("og/guide-data.js", "og/guide.js", "og/guide-page.js"):
        assert f'src="{src}"' in page
    for part in ('id="whole"', 'id="xor"', 'id="reader"', 'id="agent"', 'id="limits"', 'id="gd-context"', 'id="gd-compare"', "δ<sup>(l)</sup> = (W<sup>(l+1)ᵀ</sup> δ<sup>(l+1)</sup>) ⊙ f′(z<sup>(l)</sup>)"):
        assert part in page, part
    assert "not a text generator" in page and "no attention layers" in page         # said plainly: what it is not
    js = read("docs/og/guide-page.js")
    assert "prefers-reduced-motion" in js and "gradcheck" in js and 'aria-label' in js
