"""One picture from the measuring camera, with its locked settings, and three numbers about it.

    opengonio frame --out data/frames/focus.png        -> the picture, a magnified centre crop, brightness, sharpness
    opengonio frame --watch 60                          -> one line per second while you turn the lens (focus) or a
                                                           polariser (darkest picture): sharpness and brightness

For stage 06: focus (M17.3), centre (M17.4), exposure lock (M17.5), and later the tilt check (M25.5). Nothing moves
and the motor board is not opened. `sharpness` is relative: compare values of the same scene and light only.
"""
from __future__ import annotations

import math
import time
from pathlib import Path

import numpy as np

from .imageio import centre_box, centre_mean, clipped, signal_plane

MARKER = (255, 0, 255)            # the tolerance square and centre ticks in the crop: a colour no sample has by accident


def sharpness(img) -> float:
    """RMS brightness step between neighbouring pixels of the middle third, per mille of its mean brightness.
    Highest when the picture is in focus; unchanged by a brighter or dimmer lamp."""
    p = np.asarray(signal_plane(img), float)
    y0, y1, x0, x1 = centre_box(p.shape)
    r = p[y0:y1, x0:x1]
    mean = float(r.mean()) if r.size else 0.0
    if mean <= 0 or r.shape[0] < 2 or r.shape[1] < 2:
        return 0.0
    return 1000.0 * math.sqrt(float((np.diff(r, axis=1) ** 2).mean() + (np.diff(r, axis=0) ** 2).mean())) / mean


def measure(img, cal=None) -> dict:
    """centre_mean: counts (0 to 255) of the middle third. centre_linear: the same in proportion to light (dark level
    removed, camera response undone): the number to use when two pictures are compared as a ratio."""
    a = np.asarray(img)
    mean = centre_mean(a)
    dates = (cal.data.get("dates") or {}) if cal is not None else {}
    known = bool(dates.get("dark_counts") or dates.get("gamma"))        # a date = that value was measured
    return {"size": [int(a.shape[1]), int(a.shape[0])], "centre_mean": round(mean, 2),
            "centre_linear": round(cal.linear(mean), 2) if known else round(mean, 2),
            "linear_from": (f"dark level {cal.dark:g}, camera response {cal.gamma:g} (calibration)" if known else
                            "dark level and camera response not measured yet (M21.3, M22.1): same as centre_mean"),
            "saturated_pct": round(100.0 * float(clipped(a).mean()), 2), "sharpness": round(sharpness(a), 1)}


def centre_crop(img, half: int = 100, box: int = 15, zoom: int = 4) -> np.ndarray:
    """The (2 half + 1) px around the picture's centre, magnified `zoom` times, with a square `box` px to each side of
    the centre pixel and four ticks outside it. A mark whose middle is inside the square is within `box` px of centre."""
    a = np.asarray(img)
    rgb = np.stack([a] * 3, -1) if a.ndim == 2 else a[..., :3]
    if rgb.dtype != np.uint8:
        rgb = (rgb / 257).astype(np.uint8) if rgb.dtype == np.uint16 else np.clip(rgb, 0, 255).astype(np.uint8)
    cy, cx = rgb.shape[0] // 2, rgb.shape[1] // 2
    half = min(half, cy, cx, rgb.shape[0] - 1 - cy, rgb.shape[1] - 1 - cx)
    box = min(box, half - 1)
    out = np.repeat(np.repeat(rgb[cy - half:cy + half + 1, cx - half:cx + half + 1], zoom, 0), zoom, 1).copy()
    c = half * zoom + zoom // 2                                   # the middle of the centre pixel
    lo, hi = (half - box) * zoom - 2, (half + box + 1) * zoom     # first line just outside the pixels within `box`
    for a0 in (lo, hi):
        out[a0:a0 + 2, lo:hi + 2] = MARKER
        out[lo:hi + 2, a0:a0 + 2] = MARKER
    out[c - 1:c + 1, :lo] = out[c - 1:c + 1, hi:] = MARKER        # ticks: outside the square only, the inside stays the picture
    out[:lo, c - 1:c + 1] = out[hi:, c - 1:c + 1] = MARKER
    return out


def watch(cam, seconds: float, every_s: float = 1.0, sleep=time.sleep, clock=time.monotonic, say=print):
    """Print the sharpness once per `every_s` while the lens is turned. Returns (last picture, best sharpness)."""
    best, last, t0 = 0.0, None, clock()
    while clock() - t0 < seconds:
        last = cam.grab()
        s = sharpness(last)
        say(f"sharpness {s:8.1f}   mean {centre_mean(np.asarray(last)):6.1f}   " + ("best" if s >= best else f"best so far {best:.1f}"))
        best = max(best, s)
        sleep(every_s)
    return last, best


def take(cam, out: str | Path, save, box: int = 15, watch_s: float = 0.0, overwrite: bool = False, cal=None, **extra) -> dict:
    """Grab one picture (after `watch_s` seconds of focus read-out, if asked), save it and its centre crop."""
    out = Path(out)
    crop = out.with_name(out.stem + "_centre" + out.suffix)
    if not overwrite and (out.exists() or crop.exists()):
        raise FileExistsError(f"{out} exists: choose another --out, or add --overwrite")
    out.parent.mkdir(parents=True, exist_ok=True)
    best = None
    if watch_s > 0:
        _, best = watch(cam, watch_s)
    img = cam.grab()
    save(out, img)
    save(crop, centre_crop(img, box=box))
    return {"file": str(out), "centre": str(crop), **measure(img, cal), **({"best_sharpness_seen": round(best, 1)} if best is not None else {}),
            "box_px": box, **extra}
