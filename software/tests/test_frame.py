"""`opengonio frame`: one picture from the measuring camera and three numbers about it (stage 06: focus, centre,
exposure lock). Checked on arrays and on the simulated camera; no real camera was used."""
import json

import numpy as np
import pytest

from opengonio import frame


def checker(n=120, period=6, lo=60, hi=180):
    y, x = np.mgrid[0:n, 0:n]
    return np.where(((x // period) + (y // period)) % 2 == 0, lo, hi).astype(np.uint8)


def blur(a, k=5):
    a = a.astype(float)
    out = np.zeros_like(a)
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1):
            out += np.roll(a, (dy, dx), (0, 1))
    return out / (2 * k + 1) ** 2


def test_sharpness_is_higher_in_focus_and_does_not_follow_brightness():
    sharp, soft = checker(), blur(checker())
    assert frame.sharpness(sharp) > 3 * frame.sharpness(soft)
    assert frame.sharpness(np.round(sharp * 0.5)) == pytest.approx(frame.sharpness(sharp), rel=0.03)   # a dimmer lamp is not "less sharp"
    assert frame.sharpness(np.full((90, 90), 100, np.uint8)) == 0.0
    rgb = np.stack([sharp] * 3, -1)
    assert frame.sharpness(rgb) == pytest.approx(frame.sharpness(sharp), rel=1e-6)


def test_the_centre_crop_shows_a_mark_against_the_tolerance_square():
    img = np.full((301, 401), 90, np.uint8)
    img[150 + 4, 200 + 10] = 255                               # a mark 10 px right of and 4 px below the picture's centre
    crop = frame.centre_crop(img, half=50, box=15, zoom=4)
    assert crop.shape == (404, 404, 3) and crop.dtype == np.uint8
    c = 50 * 4 + 2                                             # the centre pixel's middle in the magnified picture
    mark = np.argwhere((crop == 255).all(axis=2))
    assert len(mark) == 16 and abs(mark[:, 1].mean() - (c + 40)) <= 2 and abs(mark[:, 0].mean() - (c + 16)) <= 2
    edge = crop[c, c + 15 * 4 + 2]                             # the square's right edge, 15 px from the centre
    assert tuple(edge) == frame.MARKER and tuple(crop[c + 15 * 4 + 2, c]) == frame.MARKER
    assert tuple(crop[c + 30, c + 30]) == (90, 90, 90)         # inside the square the picture itself, untouched


def test_measure_reports_brightness_clipping_and_size():
    img = np.full((90, 120, 3), 100, np.uint8)
    img[30:60, 40:80] = 255                                    # the middle third is clipped
    m = frame.measure(img)
    assert m["size"] == [120, 90] and m["centre_mean"] == pytest.approx(255.0) and m["saturated_pct"] == pytest.approx(100 * 30 * 40 / (90 * 120), abs=0.01)


def test_frame_command_saves_the_picture_and_the_crop_and_moves_nothing(tmp_path, capsys):
    from opengonio.cli import main
    from opengonio.imageio import read_png
    out = tmp_path / "frames" / "focus.png"
    assert main(["--sim", "ptfe", "frame", "--out", str(out)]) == 0
    rec = json.loads(capsys.readouterr().out)
    assert rec["file"] == str(out) and rec["centre"] == str(tmp_path / "frames" / "focus_centre.png")
    assert set(rec) >= {"size", "centre_mean", "saturated_pct", "sharpness", "box_px", "simulated"} and rec["simulated"] is True
    img = read_png(out)
    assert list(img.shape[:2][::-1]) == rec["size"] and read_png(rec["centre"]).ndim == 3
    assert sorted(p.name for p in out.parent.iterdir()) == ["focus.png", "focus_centre.png"]   # no run folder, no manifest


def test_frame_refuses_to_overwrite_unless_told(tmp_path, capsys):
    from opengonio.cli import main
    out = tmp_path / "a.png"
    assert main(["--sim", "ptfe", "frame", "--out", str(out)]) == 0
    capsys.readouterr()
    assert main(["--sim", "ptfe", "frame", "--out", str(out)]) == 1
    assert "exists" in capsys.readouterr().out
    assert main(["--sim", "ptfe", "frame", "--out", str(out), "--overwrite"]) == 0


def test_watch_prints_one_line_per_look_and_names_the_best():
    class Cam:
        def __init__(self):
            self.frames = [blur(checker(), 4), blur(checker(), 1), checker(), blur(checker(), 2)]
            self.i = 0

        def grab(self):
            self.i += 1
            return self.frames[min(self.i - 1, 3)].astype(np.uint8)
    now = [0.0]
    lines = []
    last, best = frame.watch(Cam(), seconds=4, every_s=1.0, sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0],
                             say=lines.append)
    assert len(lines) == 4 and all("sharpness" in ln and "best" in ln for ln in lines)
    assert best == pytest.approx(frame.sharpness(checker())) and "best so far" not in lines[2]   # the third look IS the best
    assert last.shape == (120, 120)


def test_a_camera_that_refuses_its_settings_ends_in_one_line_not_a_traceback(monkeypatch, capsys):
    """A camera that keeps automatic exposure is the first thing to go wrong in stage 06: the message the camera
    code wrote must reach the builder as it is."""
    from opengonio import cli
    from opengonio.camera.uvc import CameraSettingsError

    def refuse(argv):
        raise CameraSettingsError("exposure not applied (read back -4.0, wanted -6).")
    monkeypatch.setattr(cli, "_main", refuse)
    assert cli.main(["frame"]) == 5
    out = capsys.readouterr().out
    assert out.strip() == "camera: exposure not applied (read back -4.0, wanted -6)."


def test_linear_brightness_uses_the_dark_level_and_camera_response_from_the_calibration(tmp_path, capsys):
    """Counts are encoded for screens: 1/20 in counts is not 1/20 in light. Ratios between two pictures (crossed
    against parallel polarisers, M30.4) need `centre_linear` = (counts - dark) ** gamma."""
    from opengonio.calibration import load_calibration
    from opengonio.cli import main
    cal = load_calibration(tmp_path / "cal.yaml")
    cal.set("dark_counts", 4.0)
    cal.set("gamma", 2.0)
    cal.save(tmp_path / "cal.yaml")
    assert main(["--cal", str(tmp_path / "cal.yaml"), "--sim", "ptfe", "frame", "--out", str(tmp_path / "a.png")]) == 0
    rec = json.loads(capsys.readouterr().out)
    assert rec["centre_linear"] == pytest.approx((rec["centre_mean"] - 4.0) ** 2.0, rel=1e-3)
    assert "4" in rec["linear_from"] and "2" in rec["linear_from"]
    assert main(["--cal", str(tmp_path / "none.yaml"), "--sim", "ptfe", "frame", "--out", str(tmp_path / "b.png")]) == 0
    rec = json.loads(capsys.readouterr().out)
    assert rec["centre_linear"] == pytest.approx(rec["centre_mean"], rel=1e-3) and "not measured" in rec["linear_from"]


def test_exposure_can_be_set_for_one_picture(tmp_path, capsys):
    """A mirror throws the whole lamp into the camera: that picture needs a shorter exposure than the calibrated one."""
    from opengonio.cli import main
    assert main(["--sim", "ptfe", "frame", "--out", str(tmp_path / "a.png"), "--exposure-ms", "2"]) == 0
    assert json.loads(capsys.readouterr().out)["camera"]["exposure_ms"] == 2.0


def test_watch_lines_carry_the_brightness_too():
    class Cam:
        def grab(self):
            return checker()
    now = [0.0]
    lines = []
    frame.watch(Cam(), seconds=2, sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0], say=lines.append)
    assert len(lines) == 2 and "mean  120.0" in lines[0]          # turning a polariser to the darkest picture needs this number
