"""Stage 6: one sentence in plain words, from fixed rules. No network, no internet.

    "[finish] [colour] [substance][, metallic][, with a clear coat], like [an everyday thing]."

Colour names: the nearest of 30 named colours in CIELAB, a colour space built so that equal distances look about
equally different to the eye. What was not measured or not classified is said, not guessed.
"""
from __future__ import annotations

import numpy as np

ADJECTIVE = {"flat": "Flat", "eggshell": "Eggshell", "satin": "Satin", "semi-gloss": "Semi-gloss", "gloss": "Glossy", "mirror": "Mirror-like"}
COLOURS = {  # name: sRGB 0..255
    "black": (0, 0, 0), "charcoal": (54, 54, 54), "grey": (128, 128, 128), "silver": (192, 192, 192), "white": (255, 255, 255),
    "cream": (255, 253, 208), "beige": (220, 200, 160), "brown": (120, 72, 40), "maroon": (128, 0, 0), "red": (255, 0, 0),
    "coral": (255, 127, 80), "orange": (255, 140, 0), "gold": (212, 175, 55), "yellow": (255, 235, 0), "olive": (128, 128, 0),
    "lime": (160, 230, 30), "green": (0, 150, 40), "forest green": (20, 90, 40), "mint": (150, 230, 190), "teal": (0, 128, 128),
    "turquoise": (48, 213, 200), "sky blue": (120, 190, 240), "blue": (0, 70, 220), "royal blue": (30, 63, 168), "navy": (0, 0, 100),
    "indigo": (75, 0, 130), "purple": (128, 0, 160), "lavender": (190, 170, 240), "magenta": (230, 0, 160), "pink": (255, 170, 190),
}
LIKE = {  # (finish, substance): an everyday comparison; hand-written, extend freely
    ("gloss", "plastic"): "a phone case", ("semi-gloss", "plastic"): "a keyboard key", ("satin", "plastic"): "a printed part",
    ("flat", "plastic"): "a matte printed part", ("mirror", "metal"): "polished steel", ("gloss", "metal"): "a new coin",
    ("satin", "metal"): "brushed aluminium", ("flat", "fabric"): "a cotton shirt", ("flat", "rubber"): "an eraser",
    ("gloss", "paint"): "car paint", ("eggshell", "paint"): "wall paint", ("flat", "paint"): "chalk paint",
    ("gloss", "stone/ceramic"): "a glazed tile", ("flat", "stone/ceramic"): "unglazed clay",
}


def _lab(rgb) -> np.ndarray:
    """sRGB (0..1) -> CIELAB under D65."""
    c = np.asarray(rgb, float)
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = lin @ np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]).T / [0.95047, 1.0, 1.08883]
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def delta_e(a, b) -> float:
    """Colour difference between two sRGB colours (0..1): distance in CIELAB (CIE 1976)."""
    return float(np.linalg.norm(_lab(a) - _lab(b)))


def colour_name(srgb) -> str:
    """Nearest named colour for an sRGB colour (0..1)."""
    names = list(COLOURS)
    table = _lab(np.array([COLOURS[n] for n in names]) / 255.0)
    return names[int(np.argmin(np.linalg.norm(table - _lab(srgb), axis=1)))]


def to_srgb(linear) -> np.ndarray:
    c = np.clip(np.asarray(linear, float), 0.0, 1.0)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


def hex_code(srgb) -> str:
    return "#" + "".join(f"{int(round(255 * float(v))):02X}" for v in np.clip(srgb, 0, 1))


def sentence(finish: str, colour: str | None = None, substance: str | None = None, metallic: bool = False, clearcoat: bool = False) -> str:
    text = " ".join(w for w in (ADJECTIVE[finish], colour, substance or "surface") if w)
    text += (", metallic" if metallic else "") + (", with a clear coat" if clearcoat else "")
    missing = [m for m, gone in (("colour not measured: one-channel camera", colour is None), ("substance not classified", substance is None)) if gone]
    if missing:
        return f"{text} ({'; '.join(missing)})."
    like = LIKE.get((finish, substance))
    return f"{text}, like {like}." if like else f"{text}."
