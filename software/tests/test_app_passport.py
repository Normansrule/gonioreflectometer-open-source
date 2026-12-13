"""The control app: the active capture plan (plans/active.py) and the material passport of a run (passport/).
Simulated machine only: nothing here is a measurement."""
import csv
import io
import json
import re
import time
import zipfile

import pytest

from opengonio.app.server import PLANS, STATIC, App, respond
from opengonio.gantry.config import load_config
from opengonio.passport import features


def _app(tmp_path, material="plastic"):
    app = App(load_config(), tmp_path / "runs", str(tmp_path / "calibration.yaml"))
    app.connect("sim", material)
    app.home()
    return app


def _wait(job, n=6000):
    for _ in range(n):
        if job.status != "running":
            break
        time.sleep(0.05)
    return job


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    """One simulated session with an active run of 48 shots (the smallest the loop allows), made once."""
    tmp = tmp_path_factory.mktemp("active")
    app = _app(tmp)
    job = app.run("active", budget=48)
    first = (job.total, job.note)
    _wait(job)
    return app, job, first, tmp


# ---- the active plan as a capture ----------------------------------------------------------------------------------

def test_active_capture_runs_from_the_app_and_reads_back_like_any_run(session):
    app, job, first, tmp = session
    assert PLANS[-1] == "active" and respond(app, "GET", "/api/state", "", {})[1]["plans"] == list(PLANS)
    assert job.status == "finished", job.error
    assert job.name.endswith("_active_48")
    assert first[0] == 34 and "round 1" in first[1]                      # 32 fixed directions + 2 reference shots
    info = json.loads((tmp / "runs" / job.name / "active.json").read_text(encoding="utf-8"))
    assert info["status"] == "finished" and info["simulated"] is True and [p["shots"] for p in info["passes"]] == [32, 16]
    assert job.done == job.total == info["shots"] + 2 * len(info["passes"]) and job.note is None
    r = job.result
    assert r["result"] in ("PASS", "WARN", "FAIL") and r["shots"] == r["budget"] == 48 and r["stopped_by"] == "budget"
    assert [x["shots"] for x in r["rounds"]] == [32, 16] and all(x["mean_spread"] > 0 for x in r["rounds"])
    assert r["absolute"] is False and "white reference" in r["notes"][0]  # no calibration in this session
    assert app.runs()[0] == {"name": job.name, "status": "finished", "shots": 48, "curve": True, "simulated": True}
    code, c = respond(app, "GET", "/api/curve", f"run={job.name}", {})
    assert code == 200 and c["simulated"] is True and len(c["rows"]) == 48
    names = zipfile.ZipFile(io.BytesIO(app.download(job.name))).namelist()
    assert f"{job.name}/active.json" in names and f"{job.name}/pass1/manifest.json" in names
    assert not any(lt["on"] for lt in app.state()["lights"])


def test_the_shot_budget_is_checked_before_anything_moves(tmp_path):
    app = _app(tmp_path)
    for budget in (40, 300, "many"):                                      # under one chosen round; over the limit; not a number
        code, out = respond(app, "POST", "/api/run", "", {"plan": "active", "budget": budget})
        assert code == 400 and "budget" in out["error"], out
    assert app.job is None and not (tmp_path / "runs").exists()


def test_active_needs_the_tilt_axis(tmp_path):
    app = App(load_config().with_phase(7), tmp_path / "runs", str(tmp_path / "calibration.yaml"))
    code, out = respond(app, "POST", "/api/twin/plan", "", {"plan": "active", "budget": 64})
    assert code == 409 and "tilt axis" in out["error"]


def test_twin_simulates_the_first_round_of_an_active_run(tmp_path):
    pytest.importorskip("mujoco")
    app = _app(tmp_path)
    code, s = respond(app, "POST", "/api/twin/plan", "", {"plan": "active", "budget": 64})
    assert code == 200 and s["of"] == 32                                  # the chosen rounds depend on what is measured
    respond(app, "POST", "/api/twin/plan/stop", "", {})


def test_active_capture_stopped_in_the_app_is_listed_as_stopped(tmp_path):
    app = _app(tmp_path)
    job = app.run("active", budget=64)
    for _ in range(400):
        if job.done >= 3 or job.status != "running":
            break
        time.sleep(0.01)
    app.stop()
    _wait(job)
    assert job.status in ("aborted", "finished")                          # finished only if the run beat the button
    if job.status == "aborted":
        run = app.runs()[0]
        assert run["name"] == job.name and run["status"] == "aborted" and run["curve"] is False and run["simulated"]
        assert app.last_error is None and not any(lt["on"] for lt in app.state()["lights"])


# ---- the passport of a run -----------------------------------------------------------------------------------------

def test_a_run_says_whether_a_passport_can_be_made_before_one_exists(session):
    app, job, _, _ = session
    code, out = respond(app, "GET", "/api/passport", f"run={job.name}", {})
    assert code == 200 and out["run"] == job.name and out["simulated"] is True
    if out["passport"] is None:                                           # (another test of this module may have made it)
        assert out["can_make"] is True and out["why"] is None
        assert out["rows"] == 48 - job.result["no_value"]                 # shots with a usable value


def test_a_passport_is_made_and_read_back_through_the_app(session):
    app, job, _, tmp = session
    code, made = respond(app, "POST", "/api/passport", "", {"run": job.name})
    assert code == 200, made
    p = made["passport"]
    assert made["run"] == job.name and made["simulated"] is True and p["sample"] == job.name
    assert p["scan"]["samples"] + p["scan"]["left_out"] == 48 and p["scan"]["left_out"] == job.result["no_value"]
    assert p["scan"]["relative"] is True                                  # no white reference: shapes, not levels
    assert p["pbr"] is None and "calibrate white" in p["pbr_missing"]
    assert p["coverage"]["enough"] is True and p["finish"]["class"] in features.LEVELS and p["scan"]["simulated"] is True
    assert len(p["next_directions"]) == 16 and p["description"]
    code, again = respond(app, "GET", "/api/passport", f"run={job.name}", {})
    assert code == 200 and again["passport"] == p and again["can_make"] is True
    folder = tmp / "runs" / job.name / "passport"
    assert json.loads((folder / "passport.json").read_text(encoding="utf-8")) == p
    names = zipfile.ZipFile(io.BytesIO(app.download(job.name))).namelist()
    assert {f"{job.name}/passport/passport.json", f"{job.name}/passport/card.html", f"{job.name}/passport/description.txt"} <= set(names)


def test_the_printable_card_stands_alone_and_says_what_the_numbers_are(session):
    app, job, _, tmp = session
    respond(app, "POST", "/api/passport", "", {"run": job.name})
    html = (tmp / "runs" / job.name / "passport" / "card.html").read_text(encoding="utf-8")
    assert html.startswith("<!doctype html>") and job.name in html
    assert not re.search(r"<script|https?://|<link|@import|url\(", html)   # one file, nothing fetched, nothing run
    assert "Simulated machine: not a measurement" in html                  # this run never saw a real surface
    assert "no white reference" in html                                    # and its levels are relative
    assert "@media print" in html and "@page" in html


def _fake_run(root, name, rows):
    d = root / name
    d.mkdir(parents=True)
    (d / "manifest.json").write_text(json.dumps({"status": "finished", "shots": [None] * rows, "camera": {"device": "sim:plastic"}}), encoding="utf-8")
    with open(d / "curve.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["i", "theta_i", "phi_i", "theta_r", "phi_r", "linear_mean", "brdf_per_sr"])
        for i in range(rows):
            w.writerow([i, 10 + 5 * i, 0, 20 + 3 * i, 90 + 7 * i, 50 + i, ""])
    return d


def test_passport_routes_refuse_what_is_not_a_run_and_say_why_a_small_run_cannot_have_one(tmp_path):
    app = _app(tmp_path)
    for query in ("run=nope", "run=../x", "run=", ""):
        assert respond(app, "GET", "/api/passport", query, {})[0] == 409
    assert respond(app, "POST", "/api/passport", "", {"run": "../x"})[0] == 409
    assert respond(app, "POST", "/api/passport", "", {})[0] == 400         # no run named
    _fake_run(tmp_path / "runs", "20260101-000000_inplane_40", 5)
    code, out = respond(app, "GET", "/api/passport", "run=20260101-000000_inplane_40", {})
    assert code == 200 and out["passport"] is None and out["can_make"] is False and out["rows"] == 5
    assert "at least 16" in out["why"]
    code, out = respond(app, "POST", "/api/passport", "", {"run": "20260101-000000_inplane_40"})
    assert code == 400 and "at least 16" in out["error"]
    assert not (tmp_path / "runs" / "20260101-000000_inplane_40" / "passport").exists()


def test_no_passport_is_made_while_a_capture_runs(tmp_path):
    app = _app(tmp_path)
    _fake_run(tmp_path / "runs", "20260101-000000_inplane_10", 40)
    job = app.run("mirror", 30, 10)
    try:
        code, out = respond(app, "POST", "/api/passport", "", {"run": "20260101-000000_inplane_10"})
        if job.status == "running":
            assert code == 409 and "capture is running" in out["error"]
    finally:
        _wait(job)
    assert respond(app, "POST", "/api/passport", "", {"run": "20260101-000000_inplane_10"})[0] == 200


def test_a_passport_request_does_not_hold_the_machine_lock(tmp_path, monkeypatch):
    """Making a passport takes seconds. Meanwhile a move, a light or the state must still answer."""
    import threading

    from opengonio.passport import passport
    app = _app(tmp_path)
    _fake_run(tmp_path / "runs", "20260101-000000_inplane_10", 40)
    inside, release, seen = threading.Event(), threading.Event(), {}

    def slow(run, cfg=None):
        inside.set()
        release.wait(10)
        return {"sample": "x"}
    monkeypatch.setattr(passport, "make", slow)
    t = threading.Thread(target=lambda: seen.update(out=respond(app, "POST", "/api/passport", "", {"run": "20260101-000000_inplane_10"})))
    t.start()
    assert inside.wait(10)
    try:
        got = app.lock.acquire(timeout=1)
        assert got, "the passport request holds the machine lock"
        app.lock.release()
        code, out = respond(app, "POST", "/api/passport", "", {"run": "20260101-000000_inplane_10"})
        assert code == 409 and "already being made" in out["error"]      # one at a time
    finally:
        release.set()
        t.join(10)
    assert seen["out"][0] == 200


# ---- the page ------------------------------------------------------------------------------------------------------

def test_the_page_offers_the_active_plan_with_a_shot_budget():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert re.search(r"active:\s*\{\s*label:\s*\"Active\",\s*param:\s*\"Shots\"", js)
    assert "budget: v" in js                                               # the number is sent as the budget
    assert "result.rounds" in js and "result.stopped_by" in js             # the rounds and why it ended, after the run


def test_the_page_has_a_passport_card_that_can_be_made_read_aloud_and_printed():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    for needle in ('id="run-pass"', 'id="pass-make"', 'id="pass-say"', 'id="pass-print"', 'id="pass-text"', 'id="pass-next"'):
        assert needle in html, needle
    assert "/api/passport" in js and "speechSynthesis" in js and "window.print()" in js
    assert '"speechSynthesis" in window' in js                             # no button where the browser cannot speak
    assert re.search(r"@media print\s*\{[^@]*#run-pass", css, re.S)       # printing shows the card, not the controls


def test_results_have_their_own_band_so_the_columns_stay_even():
    """Audit R2: the right column held capture, result, material, quality and the run list (about 2400 px against
    1000 px). The result cards now sit in a band of their own under the three columns."""
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    runs = html[html.index('<section class="runs"'):html.index("</section>", html.index('<section class="runs"'))]
    band = html[html.index('<section class="results"'):html.index("</section>", html.index('<section class="results"'))]
    assert 'id="result"' not in runs and 'id="run-mat"' not in runs
    for card in ('id="result"', 'id="run-mat"', 'id="run-pass"'):
        assert card in band, card
    assert html.index('<section class="runs"') < html.index('<section class="results"') < html.index('<section class="sensors"')
    assert 'id="results-empty"' in band                                    # says where a result will appear
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    assert re.search(r"\.results\s*\{[^}]*grid-column:\s*1\s*/\s*-1", css)
    assert 'data-tab="result"' in html                                     # a phone gets the band as its own tab


def test_a_finished_capture_is_shown_once_and_never_takes_the_view_back():
    """Found in the December audit, in a browser: with a finished capture in the session, an earlier run chosen from
    the list stayed for one poll (2 s), then the page put the last capture back. The page asked "is the last capture
    on screen?" on every poll; it must ask "have I shown this capture yet?"."""
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "shownRun !== j.name" not in js
    assert re.search(r'j\.status === "finished" && autoShown !== j\.name\) \{ autoShown = j\.name;', js)


def test_choosing_a_run_goes_to_the_result_and_a_finished_capture_only_marks_the_tab():
    """Opening a run is asked for, so the page goes to the result. A capture that ends while the reader is elsewhere
    must not move the page: it marks the Result tab and the step guide offers the way there."""
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert re.search(r'addEventListener\("click", \(\) => showRun\(b\.dataset\.run, null, true\)\)', js)
    show = js[js.index("async function showRun("):js.index("/* ---------- material:")]
    assert 'if (byUser) reveal("h-results", "result")' in show and 'dataset.new = "1"' in show
    assert 'reveal("h-results", "result")' in js[js.index("function guide("):][:2600]
    assert re.search(r'function showTab\(name\) \{[^\n]*delete [^\n]*dataset\.new', js)      # seen: the mark goes


def test_the_curve_is_redrawn_when_its_card_changes_width():
    """The curve is a bitmap sized once. In a band whose cards change width, and on a phone where the card is first
    drawn while its tab is hidden (zero width), it has to follow its box."""
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert re.search(r"new ResizeObserver\(.*drawCurve\(\)", js)


def test_runs_that_leave_the_plane_are_drawn_against_the_half_angle(tmp_path):
    """Out of the plane, many shots share one reflection angle: joined by lines against that angle they made a
    tangle. Such runs are drawn as points against the half angle (0 at the mirror direction), where a highlight
    is a peak. The page's formula is checked against the software's own (passport/halfdiff.py)."""
    import shutil
    import subprocess

    import numpy as np

    from opengonio.passport import halfdiff
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    m = re.search(r"function halfAngle\(ti, tr, dphi\) \{.*?\n  \}", js, re.S)
    assert m, "halfAngle(ti, tr, dphi) in degrees"
    assert "against the half angle" in js and "outOfPlane" in js
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed: the formula is checked where it is")
    rows = [(30, 30, 180), (10, 50, 180), (45, 60, 90), (20, 70, 135), (75, 75, 30), (0, 40, 0), (37.5, 45, 172.5)]
    script = m.group(0) + "\nconsole.log(JSON.stringify(" + json.dumps(rows) + ".map(r => halfAngle(...r))));"
    got = json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout)
    a = np.radians(np.array(rows, float))
    want = np.degrees(halfdiff.encode(a[:, 0], np.zeros(len(a)), a[:, 1], a[:, 2])[0])
    assert np.allclose(got, want, atol=1e-6), (got, want.tolist())
    assert got[0] == pytest.approx(0.0, abs=1e-6)                          # the mirror direction


def test_the_twin_note_names_the_plan_the_run_was_made_with(session):
    app, job, _, _ = session
    code, out = respond(app, "GET", "/api/twin/compare", f"run={job.name}", {})
    assert code == 200 and out["comparable"] is False
    assert "adaptive" not in out["reason"] and "several passes" in out["reason"]     # this one was an active run


def test_the_axis_words_of_the_curve_fit_a_narrow_card():
    """In a 382 px card the words above the plot were cut off at "mirror directic". What the x axis is goes under it."""
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    draw = js[js.index("function drawCurve()"):js.index('window.addEventListener("og:theme"')]
    top = re.findall(r'" · against [^"]*"', draw)
    assert top and all(len(t) <= 34 for t in top), top
    assert "half angle from the mirror direction" in draw and "g.measureText" in draw      # the title under the axis; words measured, not guessed


def test_the_plan_chooser_is_one_tab_stop_and_its_arrows_skip_plans_that_cannot_run():
    """A radio group is one stop in the tab order; the arrows move inside it (five plans were five stops). And an arrow
    could land on a plan that is switched off (no tilt axis), choosing what a click could not."""
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    plans = js[js.index("(function plans() {"):js.index('$("run").addEventListener("click"')]
    assert re.search(r'b\.tabIndex = b\.dataset\.plan === k \? 0 : -1', plans)        # only the chosen plan takes the tab key
    assert '"ArrowDown"' in plans and '"ArrowUp"' in plans                            # both arrow pairs, as in any radio group
    assert "!b.disabled" in plans[plans.index('addEventListener("keydown"'):]         # the arrows pass over a plan that is off


def test_the_web_demo_can_run_the_active_plan_and_the_passport_with_numpy_and_yaml_alone(tmp_path):
    """docs/app runs this package in the browser, where only numpy and PyYAML are loaded and a thread runs to its end
    inside the request (docs/app/worker.js). The demo cannot be opened in every test environment, so its conditions
    are set up here: the package is unpacked from the demo's own zip, every other import is refused, threads are
    inline. Speed in the browser is not tested."""
    import subprocess
    import sys

    import site_app
    (tmp_path / "opengonio.zip").write_bytes(site_app.package_zip())
    script = r'''
import importlib.abc, json, sys, threading, zipfile
zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])
ALLOWED = {"numpy", "yaml", "_yaml", "opengonio"}
class Refuse(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        top = name.split(".")[0]
        if top in sys.stdlib_module_names or top in ALLOWED:
            return None
        raise ModuleNotFoundError(f"the web demo has no module {name!r}", name=name)
sys.meta_path.insert(0, Refuse())
sys.path.insert(0, sys.argv[2] + "/software/src")
class Inline(threading.Thread):
    def start(self):
        self.run()
threading.Thread = Inline
from pathlib import Path
from opengonio.app.server import App, respond
from opengonio.gantry.config import load_config
app = App(load_config(), Path(sys.argv[2]) / "data")
out = {}
for step, (method, path, body) in enumerate([("POST", "/api/connect", {"mode": "sim", "material": "plastic"}), ("POST", "/api/home", {}),
                                             ("POST", "/api/run", {"plan": "active", "budget": 48})]):
    code, res = respond(app, method, path, "", body)
    assert code == 200, (path, res)
job = app.job
assert job.status == "finished", job.error
code, res = respond(app, "POST", "/api/passport", "", {"run": job.name})
assert code == 200, res
p = res["passport"]
print(json.dumps({"shots": job.result["shots"], "finish": p["finish"]["class"], "simulated": p["scan"]["simulated"], "next": len(p["next_directions"]),
                  "heavy": sorted(m for m in sys.modules if m.split(".")[0] in ("scipy", "cv2", "serial", "mujoco", "matplotlib"))}))
'''
    run = subprocess.run([sys.executable, "-c", script, str(tmp_path / "opengonio.zip"), str(tmp_path / "og")],
                         capture_output=True, text=True, timeout=600, encoding="utf-8")
    assert run.returncode == 0, run.stderr[-1500:]
    got = json.loads(run.stdout.strip().splitlines()[-1])
    assert got["shots"] == 48 and got["simulated"] is True and got["next"] == 16 and got["finish"] in features.LEVELS
    assert got["heavy"] == []


def test_the_make_button_comes_back_when_another_run_was_chosen_meanwhile():
    """Making takes seconds. If the reader opens another run before it ends, that run's card was drawn with the
    button switched off ("Making…") and nothing switched it on again."""
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    make = js[js.index('$("pass-make").addEventListener("click"'):js.index('$("pass-say").addEventListener("click"')]
    assert make.count("else if (passRun) showPassport(passRun)") == 2          # after a success and after a refusal


def test_values_from_a_passport_file_are_written_as_text_not_as_markup():
    """passport.json is a file on disk that anyone can edit. Its values go into the page as text or as numbers."""
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    draw = js[js.index("function drawPassport(r)"):js.index('$("pass-make").addEventListener("click"')]
    cells = re.search(r'\$\("pass-next-rows"\)\.innerHTML = (.*?);\n', draw, re.S).group(1)
    assert cells.count("deg(") == 3 and "function deg(" in js                  # each angle goes through one number formatter
    assert re.search(r"function deg\(v\) \{ return isFinite\(\+v\) \? ", js)
    assert 'esc(String(n(sc.samples)))' in draw
    assert ".innerHTML = p.description" not in draw and '$("pass-text").textContent = p.description' in draw
