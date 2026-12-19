"""Computer vision the measurement and the scanner lean on (opengonio/vision.py): the object's outline in a photo,
where a highlight sits and whether it is clipped, and whether two neighbouring scan photos share enough detail for
photogrammetry. Synthetic pictures with known answers. Each function runs without OpenCV (plain numpy) and uses
OpenCV where it is installed; where both exist they must agree."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from opengonio import imageio, vision

ROOT = Path(__file__).resolve().parents[2]
BACKENDS = ["numpy"] + (["opencv"] if vision.available() else [])
needs_cv = pytest.mark.skipif(not vision.available(), reason="OpenCV not installed")


def scene(disc: bool, seed: int = 1) -> np.ndarray:
    """A grey backdrop with sensor noise and a few hot pixels; with `disc`, a darker disc of radius 40 at (150, 110)."""
    rng = np.random.default_rng(seed)
    img = np.full((220, 300), 170.0) + rng.normal(0, 3, (220, 300))
    y, x = np.mgrid[:220, :300]
    if disc:
        img[(x - 150) ** 2 + (y - 110) ** 2 <= 40 ** 2] -= 90
    img[rng.integers(0, 220, 12), rng.integers(0, 300, 12)] = 20          # specks that are not the object
    return np.clip(img, 0, 255).astype(np.uint8)


def highlight(cx: float, cy: float, sigma: float, peak: float) -> np.ndarray:
    y, x = np.mgrid[:200, :260]
    img = 12 + peak * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * sigma ** 2))
    return np.clip(img + np.random.default_rng(3).normal(0, 1.0, img.shape), 0, 255).astype(np.uint8)


@pytest.mark.parametrize("backend", BACKENDS)
def test_the_outline_is_the_object_without_the_specks_and_the_threshold_is_found(backend):
    mask, info = vision.silhouette(scene(True), scene(False, seed=2), backend=backend)
    y, x = np.mgrid[:220, :300]
    truth = (x - 150) ** 2 + (y - 110) ** 2 <= 40 ** 2
    assert mask.dtype == bool and (mask ^ truth).sum() < 0.03 * truth.sum()                 # within 3 % of the disc's area
    assert not mask[:40].any() and not mask[:, :80].any()                                   # no speck far from the disc survives
    assert info["backend"] == backend and 20 < info["threshold"] < 80 and info["objects"] >= 1
    assert info["area_percent"] == pytest.approx(100 * truth.mean(), abs=0.3)
    fixed, info2 = vision.silhouette(scene(True), scene(False, seed=2), threshold=45, backend=backend)       # half of the 90-level step
    assert info2["threshold"] == 45 and (fixed ^ truth).sum() < 0.03 * truth.sum()
    low = vision.silhouette(scene(True), scene(False, seed=2), threshold=20, backend=backend)[0]              # a low threshold grows the outline
    assert low.sum() > fixed.sum() and (low ^ truth).sum() < 0.08 * truth.sum()


@pytest.mark.parametrize("backend", BACKENDS)
def test_an_empty_photo_gives_no_object_instead_of_noise(backend):
    mask, info = vision.silhouette(scene(False), scene(False, seed=2), backend=backend)
    assert not mask.any() and info["objects"] == 0 and "no object" in info["note"]


@pytest.mark.parametrize("backend", BACKENDS)
def test_a_highlight_is_found_to_a_fraction_of_a_pixel_with_its_width(backend):
    got = vision.highlight(highlight(131.4, 88.7, 9.0, 180), backend=backend)
    assert got["x"] == pytest.approx(131.4, abs=0.3) and got["y"] == pytest.approx(88.7, abs=0.3)
    assert got["width_px"] == pytest.approx(2.3548 * 9.0, rel=0.08)                         # full width at half height of a Gaussian
    assert got["clipped_percent"] == 0.0 and got["found"] is True and got["peak"] > 180
    assert got["offset_px"] == pytest.approx(np.hypot(131.4 - 129.5, 88.7 - 99.5), abs=0.4)  # from the picture's centre


@pytest.mark.parametrize("backend", BACKENDS)
def test_a_clipped_highlight_and_a_flat_picture_are_said_to_be_so(backend):
    clipped = vision.highlight(highlight(130, 100, 14.0, 600), backend=backend)
    assert clipped["clipped_percent"] > 0.5 and "clipped" in clipped["note"]
    flat = vision.highlight(np.full((120, 160), 90, np.uint8), backend=backend)
    assert flat["found"] is False and flat["x"] is None and "no highlight" in flat["note"] and flat["clipped_percent"] == 0.0
    white = vision.highlight(np.full((120, 160), 255, np.uint8), backend=backend)          # an evenly lit, overexposed picture has no spot
    assert white["found"] is False and white["clipped_percent"] == 100.0 and "clipped" in white["note"]


@needs_cv
def test_both_backends_agree():
    a = vision.silhouette(scene(True), scene(False, seed=2), backend="numpy")[0]
    b = vision.silhouette(scene(True), scene(False, seed=2), backend="opencv")[0]
    assert (a ^ b).sum() < 0.02 * a.sum()
    h1, h2 = (vision.highlight(highlight(131.4, 88.7, 9.0, 180), backend=k) for k in ("numpy", "opencv"))
    assert h1["x"] == pytest.approx(h2["x"], abs=0.2) and h1["width_px"] == pytest.approx(h2["width_px"], rel=0.05)


def surface(seed: int = 5) -> np.ndarray:
    """A surface with fine random detail, 320 x 240 (smoothed noise, stretched to the full scale)."""
    g = vision._box((np.random.default_rng(seed).random((240, 320)) * 255), 3)
    g = vision._box(g, 3)
    return ((g - g.min()) / (g.max() - g.min()) * 255).astype(np.uint8)


@pytest.mark.parametrize("backend", BACKENDS)
def test_two_views_of_a_detailed_surface_match_and_a_plain_one_does_not(backend):
    detail = surface()
    moved = np.roll(detail, (6, 14), axis=(0, 1))                          # the next view: the same surface, shifted
    got = vision.match(detail, moved, backend=backend)
    assert got["backend"] == backend
    assert got["inliers"] >= 40 and got["enough"] is True and got["shift_px"] == pytest.approx(np.hypot(6, 14), abs=1.5)
    plain = np.full((240, 320), 128, np.uint8)
    none = vision.match(plain, plain, backend=backend)
    assert none["inliers"] == 0 and none["enough"] is False and "too little detail" in none["note"]


@pytest.mark.parametrize("backend", BACKENDS)
def test_two_different_surfaces_are_not_called_a_match(backend):
    """The check must be able to say no: two unrelated detailed pictures share nothing a camera move explains."""
    got = vision.match(surface(5), surface(6), backend=backend)
    assert got["corners"][0] > 100 and got["corners"][1] > 100             # there was detail to try
    assert got["enough"] is False and got["inliers"] < vision.ENOUGH


def test_the_numpy_matcher_stands_a_brightness_change_and_a_big_photo():
    """Auto exposure moves between scan photos, and camera photos are megapixels: the same answer either way."""
    detail = surface()
    moved = np.clip(np.roll(detail, (6, 14), axis=(0, 1)) * 0.7 + 30, 0, 255).astype(np.uint8)
    assert vision.match(detail, moved, backend="numpy")["enough"] is True
    big, big_moved = (np.kron(x, np.ones((4, 4), np.uint8)) for x in (detail, np.roll(detail, (6, 14), axis=(0, 1))))   # 1280 x 960
    got = vision.match(big, big_moved, backend="numpy")
    assert got["enough"] is True and got["shift_px"] == pytest.approx(4 * np.hypot(6, 14), abs=6.0)


def test_without_opencv_matching_carries_on_in_numpy(monkeypatch):
    monkeypatch.setattr(vision, "available", lambda: False)
    got = vision.match(surface(), np.roll(surface(), (6, 14), axis=(0, 1)))
    assert got["backend"] == "numpy" and got["enough"] is True
    with pytest.raises(RuntimeError, match=r'pip install "opengonio\[hw\]"'):
        vision.match(surface(), surface(), backend="opencv")               # asked for by name: say what to install
    assert vision.silhouette(scene(True), scene(False, seed=2))[1]["backend"] == "numpy"    # the others carry on


def test_the_commands_work_on_picture_files(tmp_path):
    imageio.write_png(tmp_path / "a.png", scene(True)); imageio.write_png(tmp_path / "bg.png", scene(False, seed=2))
    imageio.write_png(tmp_path / "h.png", highlight(131.4, 88.7, 9.0, 180))
    run = lambda *args: subprocess.run([sys.executable, "-m", "opengonio.cli", "vision", *args], capture_output=True, text=True, encoding="utf-8",   # noqa: E731
                                       cwd=ROOT / "software", env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "software" / "src")})
    out = run("outline", str(tmp_path / "a.png"), "--background", str(tmp_path / "bg.png"), "--out", str(tmp_path / "mask.png"))
    assert out.returncode == 0, out.stderr
    info = json.loads(out.stdout)
    assert info["objects"] >= 1 and (imageio.read_png(tmp_path / "mask.png") > 0).mean() * 100 == pytest.approx(info["area_percent"], abs=0.1)
    out = run("highlight", str(tmp_path / "h.png"))
    assert out.returncode == 0 and json.loads(out.stdout)["x"] == pytest.approx(131.4, abs=0.3)
    out = run("info")
    assert out.returncode == 0 and set(json.loads(out.stdout)) >= {"opencv", "outline", "highlight", "match"}
    out = run("highlight", str(tmp_path / "missing.png"))
    assert out.returncode == 2 and "missing.png" in out.stderr and "Traceback" not in out.stderr


def test_the_hull_can_find_its_own_threshold():
    src = (ROOT / "software" / "src" / "opengonio" / "scan" / "process.py").read_text(encoding="utf-8")
    assert "vision.silhouette(" in src and "auto_threshold" in src
    cli = (ROOT / "software" / "src" / "opengonio" / "cli.py").read_text(encoding="utf-8")
    assert "--auto-threshold" in cli
