"""`opengonio scan board`: the ChArUco board (CAL-04) and scan mat (SCN-02) as a print file at true size.
Checked by drawing the file's own rectangles into a picture and giving that to OpenCV's detector; no printer, no
paper and no camera were involved."""
import inspect
import json
import re

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")
if not hasattr(cv2, "aruco"):
    pytest.skip("this OpenCV build has no ArUco module", allow_module_level=True)

from opengonio.scan import board  # noqa: E402


def draw(svg: str, px_per_mm: float = 12.0) -> tuple[np.ndarray, float]:
    """The file as a printer would put it on paper: its black rectangles on white, at px_per_mm."""
    w_mm, h_mm = (float(x) for x in re.search(r'<svg[^>]*width="([\d.]+)mm"[^>]*height="([\d.]+)mm"', svg).groups())
    vb = [float(x) for x in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
    unit_mm = w_mm / vb[2]
    assert h_mm / vb[3] == pytest.approx(unit_mm)                          # same scale both ways: squares stay square
    img = np.full((round(h_mm * px_per_mm), round(w_mm * px_per_mm)), 255, np.uint8)
    cells = re.search(r'<g id="cells"[^>]*>(.*?)</g>', svg, re.S).group(1)
    s = unit_mm * px_per_mm
    for x, y, w, h in re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"/>', cells):
        x, y, w, h = float(x), float(y), float(w), float(h)
        img[round(y * s):round((y + h) * s), round(x * s):round((x + w) * s)] = 0
    return img, px_per_mm


def test_the_print_file_is_the_board_the_calibration_looks_for():
    svg = board.board_svg()
    img, ppm = draw(svg)
    spec = board.BOARD
    d = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, spec["dictionary"]))
    b = cv2.aruco.CharucoBoard(tuple(spec["squares"]), spec["square_mm"], spec["marker_mm"], d)
    corners, ids, marker_corners, marker_ids = cv2.aruco.CharucoDetector(b).detectBoard(img)
    nx, ny = spec["squares"]
    assert ids is not None and len(ids) == (nx - 1) * (ny - 1)             # every inner corner of the 7 x 5 board
    assert len(marker_ids) == (nx * ny) // 2                               # and every marker, each with the right number
    obj, pts = b.matchImagePoints(corners, ids)                            # where OpenCV says those corners are, in mm
    obj, pts = obj.reshape(-1, 3)[:, :2], pts.reshape(-1, 2) / ppm         # ... and where the file puts them, in mm
    shift = (pts - obj).mean(0)
    assert np.abs(pts - obj - shift).max() < 0.05                          # true size: 10 mm squares to 0.05 mm, no stretch


def test_the_file_states_its_size_and_carries_a_bar_to_check_the_printer():
    svg = board.board_svg()
    assert 'id="scale"' in svg and "50 mm" in svg and "100 %" in svg and "DICT_4X4_50" in svg
    w_mm = float(re.search(r'<svg[^>]*width="([\d.]+)mm"', svg).group(1))
    vb = [float(x) for x in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
    bar = re.search(r'<rect id="scale" x="([\d.]+)" y="[\d.]+" width="([\d.]+)"', svg)
    assert float(bar.group(2)) * w_mm / vb[2] == pytest.approx(50.0)       # the bar really is 50 mm long
    assert w_mm <= 101 and float(re.search(r'height="([\d.]+)mm"', svg).group(1)) <= 152   # fits the 4 x 6 inch frame (CAL-04)


def test_scan_calibration_uses_the_same_board():
    from opengonio.scan.run import calibrate_scan
    p = inspect.signature(calibrate_scan).parameters
    assert tuple(p["squares"].default) == tuple(board.BOARD["squares"])
    assert p["square_mm"].default == board.BOARD["square_mm"] and p["marker_mm"].default == board.BOARD["marker_mm"]


def test_board_command_writes_the_file(tmp_path, capsys):
    from opengonio.cli import main
    out = tmp_path / "charuco_board.svg"
    assert main(["scan", "board", "--out", str(out)]) == 0
    rec = json.loads(capsys.readouterr().out)
    assert rec["file"] == str(out) and rec["squares"] == [7, 5] and rec["square_mm"] == 10.0 and "100 %" in rec["print"]
    assert out.read_text(encoding="utf-8").startswith("<svg")


def test_the_calibration_file_is_saved_into_a_folder_that_does_not_exist_yet(tmp_path):
    """`opengonio scan calibrate` writes <out>/scan_calibration.yaml after twelve poses of pictures: a missing
    `scan_out` folder must not throw that work away."""
    from opengonio.scan.calibrate import CameraCalibration
    cal = CameraCalibration(np.eye(3), np.array([0.0, 0.0, 650.0]), 5000.0, 5000.0, 1920.0, 1516.0, 3840, 3032, [0.0, 0.0, 0.0, 0.0])
    path = tmp_path / "scan_out" / "scan_calibration.yaml"
    cal.save(path)
    back = CameraCalibration.load(path)
    assert back.fx == 5000.0 and back.width == 3840
