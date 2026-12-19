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


def test_one_photo_of_a_run_is_served_as_it_is_on_disk(tmp_path):
    """The card shows the photo behind a bar: the server sends that file's own bytes and says what kind it is."""
    app, job = finished_run(tmp_path)
    _, p = respond(app, "GET", "/api/photos", f"run={job.name}", {})
    name = p["rows"][2]["name"]
    body, kind = app.photo(job.name, name)
    assert body == (tmp_path / "runs" / job.name / name).read_bytes() and kind == "image/png" and body[:4] == b"\x89PNG"


def test_only_files_the_photo_check_listed_are_served(tmp_path):
    """Not the manifest, not a path that climbs out, not another run's photo by a relative path."""
    import pytest
    from opengonio.app.server import Refused
    app, job = finished_run(tmp_path)
    (tmp_path / "secret.png").write_bytes(b"\x89PNG not yours")
    for name in ("manifest.json", "../secret.png", "..\\secret.png", "/etc/passwd", "", "img_9999.png", "pass1/../../secret.png"):
        with pytest.raises(Refused):
            app.photo(job.name, name)
    with pytest.raises(Refused):
        app.photo("../..", "img_0000.png")


def test_the_card_can_show_the_photo_behind_a_bar_with_keyboard_and_text():
    """A slider steps through the photos (arrow keys work on it), the photo has a text alternative that changes with
    it, and a line of text says what the check read there: nothing is told by the picture or by colour alone."""
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    card = html[html.index('id="run-photos"'):html.index('id="run-pass"')]
    assert 'type="range"' in card and 'id="photo-pick"' in card and '<label for="photo-pick"' in card
    assert 'id="photo-img"' in card and "alt=" in card[card.index('id="photo-img"') - 120:card.index('id="photo-img"') + 200]
    assert 'id="photo-one"' in card and 'id="photo-mark"' in card
    assert "/api/photo?run=" in js and "pickPhoto(" in js and '.alt = ' in js[js.index("function pickPhoto"):js.index("function pickPhoto") + 2500]
    src = Path(STATIC.parent / "server.py").read_text(encoding="utf-8")
    assert '"/api/photo"' in src and "self.app.photo(" in src


def big_photo(tmp_path):
    """A run whose third photo is replaced by a 1200 x 900 one with a bright spot at (900, 300)."""
    app, job = finished_run(tmp_path)
    _, p = respond(app, "GET", "/api/photos", f"run={job.name}", {})
    name = p["rows"][2]["name"]
    y, x = np.mgrid[:900, :1200]
    img = np.clip(20 + 200 * np.exp(-((x - 900) ** 2 + (y - 300) ** 2) / (2 * 40.0 ** 2)), 0, 255).astype(np.uint8)
    imageio.write_png(tmp_path / "runs" / job.name / name, img)
    return app, job, name, img


def test_a_large_photo_is_sent_as_a_small_preview_when_a_size_is_asked(tmp_path):
    """The card asks for at most 640 px on the long side: a 1200 x 900 photo comes as 600 x 450 (every 2 x 2 block
    averaged), a fraction of the bytes, with the bright spot at the same place in the picture."""
    app, job, name, img = big_photo(tmp_path)
    full, _ = app.photo(job.name, name)
    small, kind = app.photo(job.name, name, 640)
    got = imageio._read_png(small)
    assert kind == "image/png" and got.shape[:2] == (450, 600) and len(small) < len(full) / 2
    yy, xx = np.unravel_index(int(np.argmax(imageio.signal_plane(got))), got.shape[:2])
    assert abs(xx / 600 - 900 / 1200) < 0.01 and abs(yy / 450 - 300 / 900) < 0.01
    assert abs(float(imageio.signal_plane(got).mean()) - float(img.mean())) < 1.0          # averaged, not picked: brightness kept


def test_a_photo_that_already_fits_is_sent_untouched_and_odd_sizes_are_refused(tmp_path):
    import pytest
    from opengonio.app.server import Refused
    app, job = finished_run(tmp_path)
    _, p = respond(app, "GET", "/api/photos", f"run={job.name}", {})
    name = p["rows"][0]["name"]
    assert app.photo(job.name, name, 640)[0] == app.photo(job.name, name)[0]                # 160 x 120: nothing to shrink
    for size in (-1, 5, 100000):
        with pytest.raises(Refused):
            app.photo(job.name, name, size)


def test_a_preview_follows_the_file_when_it_changes(tmp_path):
    """Previews are kept for the next look, but a photo written again (a repeated capture) must not show the old one."""
    app, job, name, _ = big_photo(tmp_path)
    first = app.photo(job.name, name, 640)[0]
    assert app.photo(job.name, name, 640)[0] is first                                       # kept
    time.sleep(0.02)
    imageio.write_png(tmp_path / "runs" / job.name / name, np.full((900, 1200), 77, np.uint8))
    again = imageio._read_png(app.photo(job.name, name, 640)[0])
    assert int(imageio.signal_plane(again).max()) == 77


def test_the_card_asks_for_previews_and_offers_the_full_photo():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "&size=" in js[js.index("function pickPhoto"):js.index("function pickPhoto") + 3000]
    assert 'id="photo-full"' in html and "Open the full photo" in html
    src = Path(STATIC.parent / "server.py").read_text(encoding="utf-8")
    assert 'q.get("size"' in src
