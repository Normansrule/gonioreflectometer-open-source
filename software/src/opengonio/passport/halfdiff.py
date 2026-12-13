"""The three angles the network sees instead of four (Rusinkiewicz, 1998).

A direction pair is described by the half-way direction h between light and camera and by where the light sits
around h:

    theta_h   angle between h and the surface normal: 0 on the mirror direction, so the highlight sits at one place
    theta_d   angle between the light and h: half the angle between light and camera
    phi_d     turn of the light around h, folded into 0..pi (exchanging light and camera changes nothing)

For a surface that looks the same when turned under the light (isotropic), the fourth angle, the turn of h itself,
does not matter and is dropped. All angles in radians.
"""
from __future__ import annotations

import numpy as np


def vectors(theta, phi) -> np.ndarray:
    s = np.sin(theta)
    return np.stack([s * np.cos(phi), s * np.sin(phi), np.cos(theta)], -1)


def angles(v) -> tuple[np.ndarray, np.ndarray]:
    return np.arccos(np.clip(v[..., 2], -1, 1)), np.arctan2(v[..., 1], v[..., 0])


def encode(theta_i, phi_i, theta_o, phi_o):
    """(theta_h, theta_d, phi_d) for arrays of light and camera angles."""
    wi, wo = vectors(np.asarray(theta_i, float), np.asarray(phi_i, float)), vectors(np.asarray(theta_o, float), np.asarray(phi_o, float))
    h = wi + wo
    h = h / np.linalg.norm(h, axis=-1, keepdims=True)
    theta_h, phi_h = angles(h)
    c, s = np.cos(-phi_h), np.sin(-phi_h)                           # turn h into the x-z plane ...
    x, y, z = c * wi[..., 0] - s * wi[..., 1], s * wi[..., 0] + c * wi[..., 1], wi[..., 2]
    c, s = np.cos(-theta_h), np.sin(-theta_h)                       # ... then tip it onto the normal
    dx, dz = c * x + s * z, -s * x + c * z
    theta_d, phi_d = np.arccos(np.clip(dz, -1, 1)), np.arctan2(y, dx)
    return theta_h, theta_d, np.where(phi_d < 0, phi_d + np.pi, phi_d) % np.pi


def decode(theta_h, theta_d, phi_d):
    """One light and camera direction for the three angles (h in the x-z plane)."""
    d = vectors(np.asarray(theta_d, float), np.asarray(phi_d, float))
    c, s = np.cos(theta_h), np.sin(theta_h)
    wi = np.stack([c * d[..., 0] + s * d[..., 2], d[..., 1], -s * d[..., 0] + c * d[..., 2]], -1)
    h = np.stack([s, np.zeros_like(s), c], -1)
    return wi, 2 * (wi * h).sum(-1, keepdims=True) * h - wi
