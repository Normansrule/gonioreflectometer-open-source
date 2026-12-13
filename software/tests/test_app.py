"""Control app (opengonio app): the JSON API on the simulated machine, end to end over HTTP."""
import json
import re
import threading
import time
import urllib.error
import urllib.request

import pytest

from opengonio.app.server import STATIC, App, serve
from opengonio.gantry.config import load_config


@pytest.fixture()
def api(tmp_path):
    app = App(load_config(), tmp_path / "runs", str(tmp_path / "calibration.yaml"))
    srv = serve(app, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def call(path, body=None, headers=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(base + path, data=data, headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if r.headers["Content-Type"] == "application/json" else raw)
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())
    call.app = app
    yield call
    srv.shutdown()
    app.disconnect()


def test_disconnected_state_and_refusals(api):
    code, s = api("/api/state")
    assert code == 200 and s["mode"] == "disconnected" and s["job"] is None
    assert api("/api/home", {})[0] == 409                        # not connected
    assert api("/api/connect", {"mode": "sim", "material": "unobtainium"})[0] == 409


def test_sim_session_home_move_light_frame(api):
    assert api("/api/connect", {"mode": "sim", "material": "ptfe"})[0] == 200
    code, err = api("/api/move", {"pose": {"M4": 60}})
    assert code == 409 and "not homed" in err["error"]           # moves refused until homed
    assert api("/api/home", {})[0] == 200
    assert api("/api/move", {"pose": {"M4": 60, "M3": 30, "M2": 0, "M1": 0}})[0] == 200   # tilt and spin home at their switches
    s = api("/api/state")[1]
    assert s["position"]["M4"] == 60 and s["angles"]["theta_r"] == pytest.approx(30, abs=0.01)
    code, err = api("/api/light", {"name": "multispectral", "on": True})
    assert code == 409                                            # the colour LED bank stays off
    assert any(lt["name"] == "multispectral" and lt["blocked"] for lt in s["lights"])
    assert api("/api/light", {"name": "white", "on": True})[0] == 200
    code, png = api("/api/frame.png")
    assert code == 200 and png[:8] == b"\x89PNG\r\n\x1a\n"


def test_check_reports_angles_without_moving(api):
    api("/api/connect", {"mode": "sim", "material": "mirror"})
    c = api("/api/check", {"pose": {"M4": 80, "M3": 40, "M2": 0, "M1": 0}})[1]
    assert c["theta_i"] == pytest.approx(40, abs=0.01) and c["theta_r"] == pytest.approx(40, abs=0.01)
    assert c["safe"] and c["measurable"] and c["delta_phi"] == pytest.approx(180, abs=0.01)
    assert api("/api/state")[1]["position"] == {}                # nothing moved


def test_mirror_capture_finds_the_hidden_table_error(api):
    api("/api/connect", {"mode": "sim", "material": "mirror"})
    assert api("/api/run", {"plan": "mirror", "theta": 40})[0] == 409    # home first
    api("/api/home", {})
    code, r = api("/api/run", {"plan": "mirror", "theta": 40})
    assert code == 200 and r["job"]["total"] == 33
    for _ in range(100):
        job = api("/api/state")[1]["job"]
        if job["status"] != "running":
            break
        time.sleep(0.05)
    assert job["status"] == "finished" and job["done"] == 33
    assert job["result"]["result"] == "PASS"
    assert job["result"]["mirror_peak_error_deg"] == pytest.approx(-0.4, abs=0.1)
    runs = api("/api/runs")[1]["runs"]
    assert runs[0]["name"] == job["name"] and runs[0]["curve"]
    rows = api(f"/api/curve?run={job['name']}")[1]["rows"]
    assert len(rows) == 31
    assert api("/api/curve?run=../../etc")[0] == 409             # no paths outside the data folder


def test_stop_invalidates_homing(api):
    api("/api/connect", {"mode": "sim", "material": "mirror"})
    api("/api/home", {})
    assert api("/api/stop", {})[0] == 200
    s = api("/api/state")[1]
    assert not any(a["homed"] for a in s["axes"].values())       # re-home after a stop


def test_cross_origin_post_refused_and_ui_served(api):
    code, _ = api("/api/home", {}, headers={"Origin": "https://example.com"})
    assert code == 403                                            # another web page can't drive the machine
    code, html = api("/")
    assert code == 200 and b"OpenGonio control" in html
    for f in ("app.css", "app.js", "og/og.css", "og/og.js"):
        assert (STATIC / f).is_file()


def test_dns_rebinding_host_refused(api):
    code, _ = api("/api/light", {"name": "white", "on": True}, headers={"Host": "evil.example:80", "Origin": "http://evil.example:80"})
    assert code == 403
    assert api("/api/state", headers={"Host": "evil.example:80"})[0] == 403


def test_inputs_validated(api):
    api("/api/connect", {"mode": "sim", "material": "mirror"})
    api("/api/home", {})
    assert api("/api/light", {"name": "white", "on": "false"})[0] == 400     # a string is not a switch state
    assert not api("/api/state")[1]["lights"][0]["on"]
    assert api("/api/run", {"plan": "inplane", "step": 0})[0] == 400
    assert api("/api/run", {"plan": "mirror", "theta": 85})[0] == 400


def test_stop_during_a_capture_aborts_it(api):
    api("/api/connect", {"mode": "sim", "material": "matte"})
    api("/api/home", {})
    assert api("/api/run", {"plan": "inplane", "step": 5})[0] == 200
    assert api("/api/disconnect", {})[0] == 409                    # busy: no disconnect mid-run
    assert api("/api/stop", {})[0] == 200
    for _ in range(100):
        job = api("/api/state")[1]["job"]
        if job["status"] != "running":
            break
        time.sleep(0.05)
    assert job["status"] in ("aborted", "finished")                # finished only if the run beat the button
    if job["status"] == "aborted":
        assert api("/api/state")[1]["last_error"] is None
    assert not any(lt["on"] for lt in api("/api/state")[1]["lights"])


def test_devices_and_spectral_reading(api):
    devs = {d["id"]: d for d in api("/api/state")[1]["devices"]}
    assert set(devs) >= {"motion", "camera", "lamp", "spectral", "hub"} and devs["motion"]["status"] == "offline"
    assert api("/api/spectral", {})[0] == 409                    # not connected
    api("/api/connect", {"mode": "sim", "material": "ptfe"})
    api("/api/home", {})
    api("/api/light", {"name": "white", "on": True})
    code, r = api("/api/spectral", {})
    assert code == 200 and r["simulated"] and len(r["counts"]) == len(r["channels"]) == 10
    s = api("/api/state")[1]
    assert s["spectral"]["counts"] == r["counts"] and {d["id"]: d["status"] for d in s["devices"]}["spectral"] == "simulated"


def test_respond_is_the_one_route_table(tmp_path):
    """The web demo (docs/app, Pyodide) calls respond() directly: same answers as over HTTP, no server needed."""
    from opengonio.app.server import respond
    app = App(load_config(), tmp_path / "runs", str(tmp_path / "calibration.yaml"))
    code, s = respond(app, "GET", "/api/state", "", {})
    assert code == 200 and s["mode"] == "disconnected"
    assert respond(app, "POST", "/api/home", "", {})[0] == 409            # refused: not connected
    assert respond(app, "POST", "/api/connect", "", {"mode": "sim", "material": "mirror"})[0] == 200
    assert respond(app, "POST", "/api/move", "", {})[0] == 400              # bad request: no pose
    assert respond(app, "GET", "/api/nope", "", {})[0] == 404


def test_web_demo_package_is_reproducible():
    """docs/app/opengonio.zip: same bytes for the same sources, with the server and both config files inside."""
    import io
    import zipfile
    import site_app
    a, b = site_app.package_zip(), site_app.package_zip()
    assert a == b
    names = zipfile.ZipFile(io.BytesIO(a)).namelist()
    assert "software/src/opengonio/app/server.py" in names and "software/config/machine.yaml" in names
    assert not any("static/" in n or "__pycache__" in n for n in names)


def _lan(tmp_path):
    app = App(load_config(), tmp_path / "runs", str(tmp_path / "calibration.yaml"))
    srv = serve(app, port=0, lan=True, lan_host="10.9.8.7", token="s3cret")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]

    def call(path, host, cookie=None, body=None, origin=None):
        h = {"Host": f"{host}:{port}", "Content-Type": "application/json"}
        if cookie:
            h["Cookie"] = cookie
        if origin:
            h["Origin"] = origin
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", headers=h,
                                     data=None if body is None else json.dumps(body).encode())
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()
    return app, srv, call


def test_lan_needs_pairing_and_refuses_other_hosts(tmp_path):
    """--lan: a phone without the code gets nothing; the QR address sets the cookie; another Host name is refused."""
    app, srv, call = _lan(tmp_path)
    try:
        assert call("/api/state", "10.9.8.7")[0] == 401
        assert call("/", "10.9.8.7")[0] == 401                                   # the 'pair this device' page
        assert call("/?pair=wrong", "10.9.8.7")[0] == 401
        code, headers, _ = call("/?pair=s3cret", "10.9.8.7")
        assert code == 200 and "og_pair=s3cret" in headers.get("Set-Cookie", "") and "HttpOnly" in headers["Set-Cookie"]
        assert call("/api/state", "10.9.8.7", cookie="og_pair=s3cret")[0] == 200
        assert call("/api/home", "10.9.8.7", body={})[0] == 401                  # POST without the cookie
        assert call("/api/connect", "10.9.8.7", cookie="og_pair=s3cret", body={"mode": "sim", "material": "mirror"},
                    origin="http://10.9.8.7:%d" % srv.server_address[1])[0] == 200
        assert call("/api/state", "evil.example", cookie="og_pair=s3cret")[0] == 403   # DNS rebinding
        assert call("/api/pairing", "10.9.8.7", cookie="og_pair=s3cret")[0] == 403    # the code is shown on the computer only
        code, _, body = call("/api/pairing", "127.0.0.1")
        p = json.loads(body)
        assert code == 200 and p["lan"] and p["url"].endswith("/?pair=s3cret")
        code, _, body = call("/manifest.webmanifest", "10.9.8.7", cookie="og_pair=s3cret")
        assert code == 200 and json.loads(body)["start_url"] == "./?pair=s3cret"      # the home-screen app re-pairs
    finally:
        srv.shutdown()


def test_run_download_is_a_zip_of_the_run(tmp_path):
    """Data collection: GET /api/download?run=NAME returns the run folder as a zip; other paths are refused."""
    import io
    import zipfile
    app, srv, call = _lan(tmp_path)
    try:
        app.connect("sim", "mirror")
        app.home()
        job = app.run("mirror", 40)
        for _ in range(600):
            if job.status != "running":
                break
            time.sleep(0.05)
        assert job.status == "finished", job.error
        code, headers, body = call(f"/api/download?run={job.name}", "127.0.0.1")
        assert code == 200 and headers["Content-Type"] == "application/zip"
        names = zipfile.ZipFile(io.BytesIO(body)).namelist()
        assert f"{job.name}/manifest.json" in names and f"{job.name}/curve.csv" in names
        assert call("/api/download?run=../../etc", "127.0.0.1")[0] == 404
    finally:
        srv.shutdown()


def test_material_preview_and_glb(tmp_path):
    """A relative-only simulated run cannot be fitted: the app says why and previews the simulated truth as a .glb."""
    from opengonio.app.server import respond
    from opengonio.render.gltf import read_glb
    app = App(load_config(), tmp_path / "runs", str(tmp_path / "calibration.yaml"))
    app.connect("sim", "plastic")
    app.home()
    job = app.run("inplane", 30, 20)
    for _ in range(1200):
        if job.status != "running":
            break
        time.sleep(0.05)
    assert job.status == "finished", job.error
    code, m = respond(app, "GET", "/api/material", f"run={job.name}", {})
    assert code == 200 and m["kind"] == "none" and "white" in m["why"]
    assert m["preview"]["roughness"] == 0.3 and m["simulated"]
    doc, _ = read_glb(app.glb(job.name))
    assert doc["materials"][0]["pbrMetallicRoughness"]["roughnessFactor"] == 0.3
    assert doc["asset"]["extras"]["opengonio"]["kind"] == "none"
    assert respond(app, "POST", "/api/fit", "", {"run": job.name})[0] == 400          # fit.py refuses relative values
    assert respond(app, "GET", "/api/material", "run=../../etc", {})[0] == 409


def test_physics_twin_simulates_the_move_without_moving_the_machine(api):
    pytest.importorskip("mujoco")
    assert api("/api/connect", {"mode": "sim", "material": "ptfe"})[0] == 200
    assert api("/api/home", {})[0] == 200
    before = api("/api/state")[1]["position"]
    code, r = api("/api/twin", {"pose": {"M4": before["M4"] + 60}})
    assert code == 200 and r["available"] and r["moving"] == ["M4"] and len(r["t"]) == len(r["lag_deg"]["M4"]) <= 420
    assert r["metrics"]["move_s"] > 5 and not r["metrics"]["lost_steps"] and "Simulation" in r["note"] and r["assumed"]
    assert api("/api/state")[1]["position"] == before                               # nothing moved
    code, err = api("/api/twin", {"pose": {"M4": 500}})
    assert code >= 400 and "travel" in err["error"]


def test_security_headers_and_body_limit(api):
    """Every response carries the browser protections; the page has no inline script; oversized bodies are refused."""
    import http.client
    import re
    from opengonio.app.server import MAX_BODY, SECURITY_HEADERS
    port = api.app and int(api.__closure__[0].cell_contents.rsplit(":", 1)[1])
    for path in ("/", "/api/state", "/app.js"):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.request("GET", path)
        r = c.getresponse()
        r.read()
        for k, v in SECURITY_HEADERS.items():
            assert r.getheader(k) == v, (path, k)
        assert r.getheader("X-Content-Type-Options") == "nosniff"
    csp = SECURITY_HEADERS["Content-Security-Policy"]
    assert "script-src 'self'" in csp and "'unsafe-eval'" not in csp and "frame-ancestors 'none'" in csp
    assert "'unsafe-inline'" not in csp.split("script-src")[1].split(";")[0]
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<script(?![^>]*\bsrc=)", html)          # the policy would block an inline script
    assert not re.search(r"\son[a-z]+\s*=", html)                   # and inline event handlers
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.putrequest("POST", "/api/home")
    c.putheader("Content-Type", "application/json")
    c.putheader("Content-Length", str(MAX_BODY + 1))
    c.endheaders()
    r = c.getresponse()
    assert r.status == 400 and b"too large" in r.read()


def _wait_plan(api, timeout_s=60):
    import time
    end = time.time() + timeout_s
    while time.time() < end:
        code, s = api("/api/twin/plan")
        assert code == 200
        if s["state"] != "running":
            return s
        time.sleep(0.1)
    raise AssertionError("twin plan did not finish")


def test_physics_twin_simulates_a_whole_plan_in_the_background(api):
    pytest.importorskip("mujoco")
    assert api("/api/twin/plan")[1]["state"] == "idle"
    code, s = api("/api/twin/plan", {"plan": "mirror", "theta": 30})
    assert code == 200 and s["state"] in ("running", "done") and s["of"] == 31          # the mirror sweep: 31 poses
    s = _wait_plan(api)
    assert s["state"] == "done" and s["done"] == s["of"] == 31
    r = s["result"]
    assert r["summary"]["moves"] == 31 and r["verdict"]["level"] in ("ok", "warn", "fail")
    assert len(r["t"]) == len(r["pose"]["M4"]) > 31 and r["t"][-1] == pytest.approx(r["summary"]["simulated_s"], abs=0.3)
    assert r["plan"] == {"kind": "mirror", "theta": 30.0, "step": 10.0} and "not a measurement" in r["note"]
    assert 0 < r["margins"]["torque_warn"] < r["margins"]["torque_fail"] and len(r["moves"]) == 31
    assert api("/api/state")[1]["mode"] == "disconnected"                                # no machine was needed or touched


def test_physics_twin_plan_can_be_stopped_and_bad_plans_are_refused(api):
    pytest.importorskip("mujoco")
    code, err = api("/api/twin/plan", {"plan": "inplane", "step": 1})
    assert code == 400 and "step" in err["error"]
    assert api("/api/twin/plan", {"plan": "inplane", "step": 10})[0] == 200
    assert api("/api/twin/plan/stop", {})[0] == 200
    s = _wait_plan(api)
    assert s["state"] == "stopped" and s["done"] < s["of"]


def test_twin_comparison_refuses_a_simulated_run(api):
    pytest.importorskip("mujoco")
    assert api("/api/connect", {"mode": "sim", "material": "mirror"})[0] == 200
    assert api("/api/home", {})[0] == 200
    assert api("/api/run", {"plan": "mirror", "theta": 30})[0] == 200
    import time
    for _ in range(300):                                    # the job's field is `status`; waiting on a wrong key
        s = api("/api/state")[1]                            # ended the wait at once and raced the run's first file
        if s["job"]["status"] != "running":
            break
        time.sleep(0.1)
    assert s["job"]["status"] == "finished", s["job"]
    name = api("/api/runs")[1]["runs"][0]["name"]
    code, c = api("/api/twin/compare?run=" + name)
    assert code == 200 and c["comparable"] is False and "simulated" in c["reason"]


def test_app_ships_the_plan_playback_and_the_machine_model():
    """The playback controls exist, and the app carries the website's 3D machine view and model, byte for byte."""
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    for i in ("twin-plan-run", "twin-plan-stop", "twin-3d", "twin-play", "twin-scrub", "twin-prev", "twin-next", "twin-vs-run"):
        assert f'id="{i}"' in html, i
    docs = STATIC.parents[4] / "docs" / "og"
    for f in ("rigview.js", "model/rig.js"):
        assert (STATIC / "og" / f).read_bytes() == (docs / f).read_bytes(), f"{f}: run `make build`"
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "/api/twin/plan" in js and "/api/twin/compare" in js


def _plan_result(app, kind="mirror", theta=30.0):
    import time
    app.twin_plan(kind, theta)
    for _ in range(600):
        s = app.twin_plan_state()
        if s["state"] != "running":
            return s["result"]
        time.sleep(0.1)
    raise AssertionError("twin plan did not finish")


def test_twin_plan_moves_what_a_capture_would_move(tmp_path):
    """Installed axes start at their home switch and get a value in every pose (as `complete` does for a capture);
    axes that are not built yet stay flat and unspun."""
    pytest.importorskip("mujoco")
    cfg = load_config()
    app = App(cfg.with_phase(6), tmp_path / "runs", str(tmp_path / "cal.yaml"))             # M4 and M3 only
    r = _plan_result(app)
    assert max(map(abs, r["pose"]["M2"])) < 0.1 and max(map(abs, r["pose"]["M1"])) < 0.1     # held flat (the model's sag only)
    assert set(r["summary"]["worst_final_error_deg"]) == {"M4", "M3"}                        # an axis that is not built is not judged
    assert r["pose"]["M3"][0] == pytest.approx(cfg.axes["M3"].home_deg, abs=0.05) and r["pose"]["M4"][0] == pytest.approx(cfg.axes["M4"].home_deg, abs=0.05)
    full = App(cfg.with_phase(9), tmp_path / "runs9", str(tmp_path / "cal9.yaml"))          # tilt and spin built
    r = _plan_result(full)
    assert r["pose"]["M2"][0] == pytest.approx(cfg.axes["M2"].home_deg, abs=0.05)            # starts on its switch
    assert r["moves"][0]["to"]["M2"] == 0.0 and r["moves"][0]["to"]["M1"] == 0.0             # the first move lays the sample flat
    assert r["pose"]["M2"][-1] == pytest.approx(0.0, abs=0.1) and "M2" in r["summary"]["worst_final_error_deg"]


def test_the_pairing_code_leaves_the_address_bar():
    """A phone pairs with /?pair=<code>. Once the cookie is set the code must not stay on screen (a screenshot or
    the share sheet would hand the machine to someone else). Other parts of the address are kept."""
    import shutil
    import subprocess
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node not installed")
    src = (STATIC / "app.js").read_text(encoding="utf-8")
    line = next(ln for ln in src.splitlines() if ln.strip().startswith("const withoutPair = "))
    code = line + '\nconsole.log(JSON.stringify([withoutPair("?pair=abc", "/", ""), withoutPair("?pair=abc&run=r1", "/", "#curve"), withoutPair("", "/x", "")]));'
    out = subprocess.run([node, "-"], input=code, capture_output=True, text=True, timeout=30, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-300:]
    assert json.loads(out.stdout) == ["/", "/?run=r1#curve", "/x"]
    assert 'history.replaceState(null, "", withoutPair(' in src


def test_stop_is_a_full_size_target_on_a_phone():
    """At phone width the top bar's buttons shrink to 34 px to fit. STOP must not: it is the one button pressed in a hurry."""
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    i = css.index(".bar .btn { min-height: 34px;")
    j = css.index(".bar .stop {", i)
    rule = css[j:css.index("}", j)]
    assert "min-height: 44px" in rule and "min-width: 88px" in rule


def test_a_run_stopped_in_the_middle_of_a_move_is_recorded_as_stopped_not_as_a_machine_fault(api):
    """STOP resets the controller. When that lands during a move, the capture fails on its next command with
    "not homed". The app knew it was a STOP; the run's own record said `error: GantryError`, which reads like a
    machine fault to whoever opens the folder later."""
    from opengonio.verify import verify
    api("/api/connect", {"mode": "sim", "material": "matte"})
    api("/api/home", {})
    app = api.app
    real_move, calls = app.g.move, []

    def move(pose, *a, **k):
        calls.append(pose)
        if len(calls) == 4:                                        # what a STOP from another thread does, mid-plan
            app.stop_flag.set()
            app.g.stop()
        return real_move(pose, *a, **k)
    app.g.move = move
    assert api("/api/run", {"plan": "inplane", "step": 5})[0] == 200
    for _ in range(200):
        job = api("/api/state")[1]["job"]
        if job["status"] != "running":
            break
        time.sleep(0.05)
    assert job["status"] == "aborted" and job["error"] == "STOP pressed in the app"
    run = app.data / job["name"]
    man = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    assert man["status"] == "aborted", man["errors"]
    assert man["errors"][0] == "STOP pressed in the app"           # the reason first; the controller's message after it
    assert any("not homed" in e for e in man["errors"][1:])
    rep = verify(run, app.cfg)
    assert rep["result"] == "FAIL" and any("status aborted: STOP pressed in the app" in p for p in rep["problems"])


def test_connecting_to_the_machine_without_the_serial_library_says_what_to_install(api, monkeypatch):
    """A fresh install has no serial library. The app's banner showed "No module named 'serial'" (HTTP 500)."""
    import builtins
    import sys
    real = builtins.__import__

    def fake(name, *a, **k):
        if name == "serial" or name.startswith("serial."):
            raise ModuleNotFoundError("No module named 'serial'", name="serial")
        return real(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", fake)
    for mod in [m for m in sys.modules if m == "serial" or m.startswith("serial.")]:
        monkeypatch.delitem(sys.modules, mod)
    code, body = api("/api/connect", {"mode": "hardware"})
    assert code == 409 and body["kind"] == "refused"
    assert "python -m pip install pyserial" in body["error"] and "No module named" not in body["error"]
    assert api("/api/state")[1]["mode"] == "disconnected"


def _wait_job(job, n=2400):
    for _ in range(n):
        if job.status != "running":
            break
        time.sleep(0.05)
    return job


def test_adaptive_capture_runs_from_the_app_and_reads_back_like_any_run(tmp_path):
    """The adaptive plan (plans/adaptive.py) through the app: passes counted as they are decided, one curve, one row
    in the run list, the same download and material routes as a single-folder run."""
    import io
    import zipfile

    from opengonio.app.server import PLANS, respond
    app = App(load_config(), tmp_path / "runs", str(tmp_path / "calibration.yaml"))
    assert "adaptive" in PLANS and respond(app, "GET", "/api/state", "", {})[1]["plans"] == list(PLANS)
    app.connect("sim", "plastic")
    app.home()
    assert respond(app, "POST", "/api/run", "", {"plan": "adaptive", "step": 5})[0] == 400       # finer than 7.5: refused
    job = app.run("adaptive", 30, 15)
    assert job.total == 22                                                # first pass: 20 poses + 2 reference shots
    _wait_job(job)
    assert job.status == "finished", job.error
    info = json.loads((tmp_path / "runs" / job.name / "adaptive.json").read_text(encoding="utf-8"))
    assert info["status"] == "finished" and info["simulated"] is True and [p["step"] for p in info["passes"]] == [30.0, 15.0]
    assert job.done == job.total == info["shots"] + 2 * len(info["passes"])
    r = job.result
    assert r["result"] in ("PASS", "WARN", "FAIL") and r["shots"] == info["shots"] and r["full_grid_shots"] == 176
    assert [p["shots"] for p in r["passes"]] == [p["shots"] for p in info["passes"]] and info["shots"] < 176
    assert r["absolute"] is False and "white reference" in r["notes"][0]  # no calibration here: decided from the raw signal
    runs = app.runs()
    assert runs[0] == {"name": job.name, "status": "finished", "shots": info["shots"], "curve": True, "simulated": True}
    code, c = respond(app, "GET", "/api/curve", f"run={job.name}", {})
    assert code == 200 and c["simulated"] is True and len(c["rows"]) == info["shots"]
    code, m = respond(app, "GET", "/api/material", f"run={job.name}", {})
    assert code == 200 and m["simulated"] and m["preview"]["roughness"] == 0.3            # relative values: the truth as preview
    names = zipfile.ZipFile(io.BytesIO(app.download(job.name))).namelist()
    assert f"{job.name}/adaptive.json" in names and f"{job.name}/pass1/manifest.json" in names
    assert not any(lt["on"] for lt in app.state()["lights"])


def test_adaptive_capture_stopped_in_the_app_is_listed_as_stopped(tmp_path):
    app = App(load_config(), tmp_path / "runs", str(tmp_path / "calibration.yaml"))
    app.connect("sim", "plastic")
    app.home()
    job = app.run("adaptive", 30, 7.5)
    for _ in range(400):                                                  # let it take a few shots first
        if job.done >= 3 or job.status != "running":
            break
        time.sleep(0.01)
    app.stop()
    _wait_job(job)
    assert job.status in ("aborted", "finished")                          # finished only if the run beat the button
    if job.status == "aborted":
        run = app.runs()[0]
        assert run["name"] == job.name and run["status"] == "aborted" and run["curve"] is False and run["simulated"]
        assert app.last_error is None and not any(lt["on"] for lt in app.state()["lights"])


def test_twin_simulates_the_first_adaptive_pass_and_says_so(api):
    pytest.importorskip("mujoco")
    assert api("/api/twin/plan", {"plan": "adaptive", "step": 15})[0] == 409       # as built so far: no tilt axis
    api("/api/connect", {"mode": "sim", "material": "plastic"})                    # the simulator has every axis
    code, s = api("/api/twin/plan", {"plan": "adaptive", "step": 15})
    assert code == 200 and s["of"] == 20                                  # later passes depend on what is measured
    api("/api/twin/plan/stop", {})


def test_the_page_offers_the_adaptive_plan_and_shows_its_passes():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "adaptive:" in js and "Finest spacing" in js
    assert "j.note" in js                                                 # which pass is running
    assert "full_grid_shots" in js                                        # the saving against a regular grid, after the run
    assert "first pass" in js                                             # the twin cannot know the later passes


# ---- layout: what to do next, fewer panels at first, tabs on a phone ---------------------------------------------

def test_the_page_says_what_to_do_next_in_four_steps():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    m = re.search(r'<ol class="steps" id="steps"[^>]*>(.*?)</ol>', html, re.S)
    assert m and re.findall(r'data-step="(\w+)"', m.group(1)) == ["connect", "home", "capture", "result"]
    assert html.index('id="steps"') < html.index('<main')                        # above the panels, under the header
    assert 'id="next"' in html and 'id="next-go"' in html                         # one sentence and one button for the step you are on
    assert "function guide(" in js and "aria-current" in js


def test_tools_a_first_run_does_not_need_are_folded_away_and_stay_as_left():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    more = re.search(r'<details class="more" id="more">(.*?)</details>\s*</section>', html, re.S)
    assert more, "Position trust, Physics twin, Spectral sensor and Session belong in one fold"
    for h in ("Position trust", "Physics twin", "Spectral sensor", "Session"):
        assert f">{h}</h2>" in more.group(1), h
    assert ">Run quality</h2>" not in more.group(1)                               # that one reads a run: it stays in sight
    assert "<summary" in more.group(1) and "opengonio-more" in js                 # open or closed is remembered


def test_a_phone_gets_tabs_and_the_stop_button_stays_in_the_header():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    css = " ".join((STATIC / "app.css").read_text(encoding="utf-8").split())
    m = re.search(r'<nav class="tabbar" id="tabbar" aria-label="Sections"[^>]*>(.*?)</nav>', html, re.S)
    assert m and re.findall(r'data-tab="(\w+)"', m.group(1)) == ["move", "view", "capture", "result", "more"]
    assert html.index('id="stop"') < html.index('id="tabbar"')
    assert ".tabbar { display: none" in css                                       # wide screens: every panel at once, no tabs
    narrow = css[css.index("@media (max-width: 760px)"):]
    assert ".tabbar { display: grid" in narrow and 'body[data-tab="move"] .app > section:not(#controls)' in narrow
    assert 'body[data-tab="result"] .app > section:not(#results)' in narrow       # the result band is a tab of its own
    assert "min-height: 56px" in narrow                                           # thumb-sized
