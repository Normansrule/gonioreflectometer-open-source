"""The control app's photo check: every photo of a run looked at with opengonio.vision (is there a highlight, where,
how wide, is it clipped), shown as a card in the result band."""
import time
from pathlib import Path

import numpy as np

from opengonio import imageio
from opengonio.app.server import STATIC, App, respond
from opengonio.gantry.config import load_config


def finished_run(tmp_path):
    app = App(load_config(), tmp_path / "runs", str(tmp_path / "calibration.yaml"))
    app.connect("sim", "plastic")
    app.home()
    job = app.run("inplane", 30, 20)
    for _ in range(1200):
        if job.status != "running":
            break
        time.sleep(0.05)
    assert job.status == "finished", job.error
    return app, job


def test_every_photo_of_a_run_is_checked_and_counted(tmp_path):
    app, job = finished_run(tmp_path)
    code, p = respond(app, "GET", "/api/photos", f"run={job.name}", {})
    files = sorted((tmp_path / "runs" / job.name).glob("img_*.png"))
    assert code == 200 and p["run"] == job.name and p["photos"] == len(files) == len(p["rows"]) > 3
    assert [r["name"] for r in p["rows"]] == [f.name for f in files] and p["backend"] in ("opencv", "numpy")
    for r in p["rows"]:
        assert set(r) >= {"name", "found", "peak", "clipped_percent", "width_px"} and 0 <= r["peak"] <= 255
    assert p["with_highlight"] == sum(r["found"] for r in p["rows"]) and p["clipped"] == sum(r["clipped_percent"] > 0.5 for r in p["rows"])
    assert p["verdict"] in ("ok", "check") and p["say"]


def test_a_clipped_photo_turns_the_verdict_and_is_named(tmp_path):
    app, job = finished_run(tmp_path)
    first = sorted((tmp_path / "runs" / job.name).glob("img_*.png"))[0]
    y, x = np.mgrid[:120, :160]
    imageio.write_png(first, np.clip(10 + 900 * np.exp(-((x - 80) ** 2 + (y - 60) ** 2) / (2 * 12.0 ** 2)), 0, 255).astype(np.uint8))
    _, p = respond(app, "GET", "/api/photos", f"run={job.name}", {})
    assert p["verdict"] == "check" and p["clipped"] >= 1 and first.name in p["say"] and p["rows"][0]["clipped_percent"] > 0.5


def test_no_run_and_paths_outside_the_data_folder_are_refused(tmp_path):
    app, _ = finished_run(tmp_path)
    assert respond(app, "GET", "/api/photos", "run=../../etc", {})[0] == 409
    assert respond(app, "GET", "/api/photos", "run=nothing", {})[0] == 409


def test_the_card_is_in_the_result_band_with_a_text_alternative():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert 'id="run-photos"' in html and 'id="photo-strip"' in html and 'id="photo-vals"' in html and 'id="photo-say"' in html
    assert html.index('id="run-mat"') < html.index('id="run-photos"') < html.index('id="run-pass"')
    assert 'role="img"' in html[html.index('id="photo-strip"') - 200:html.index('id="photo-strip"') + 300]
    assert "/api/photos?run=" in js and "showPhotos(name)" in js
    assert Path(STATIC / "app.css").read_text(encoding="utf-8").count("#run-photos") >= 1
