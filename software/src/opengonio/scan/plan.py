"""Scan plans: rings of views on the object's view sphere.

Camera elevation seen from the object = 90 - M2 (platter normal up at M2 = 90). Each ring
spins M1 through 360 deg; rings alternate direction so M1 never unwinds a full turn.
Default rings give 144 views, the image count the original brief targeted.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..gantry.config import Machine


@dataclass(frozen=True)
class ScanPose:
    index: int
    ring: int
    elevation_deg: float
    pose: dict[str, float]

    @property
    def name(self) -> str:
        return f"img_{self.index:04d}.jpg"


class PlanError(ValueError):
    pass


def check_object(cfg: Machine, radius_mm: float | None = None) -> None:
    """Object must clear the light arm (keep-out) and fit the scan field of view."""
    r = float(radius_mm if radius_mm is not None else cfg.scan["object_max_radius_mm"])
    reach = cfg.ring_radius_mm - cfg.arm_radius_mm - cfg.keep_out_mm
    if r > reach:
        raise PlanError(f"object radius {r} mm > {reach} mm: would enter the light-arm keep-out")
    from .geometry import intrinsics
    k = intrinsics(cfg.for_scan(), cfg.scan["camera_distance_mm"])
    half_h_mm = (k.height / 2) / k.fy * cfg.scan["camera_distance_mm"]
    if r > 0.95 * half_h_mm:
        raise PlanError(f"object radius {r} mm does not fit the {2 * half_h_mm:.0f} mm tall field of view")
    if cfg.for_scan().camera.get("index") != cfg.camera.get("index"):      # two cameras: look over the first one
        from .geometry import scan_view_clearance_mm
        cl = scan_view_clearance_mm(cfg)
        if cl["line_of_sight_mm"] <= 0:
            raise PlanError(f"scan camera can't see over the measuring camera ({cl}): raise scan.camera_elevation_deg")
    dof = scan_dof_mm(float(cfg.camera["focal_length_mm"]), float(cfg.scan["camera_distance_mm"]),
                      float(cfg.scan["aperture_f"]), float(cfg.camera["pixel_um"]))
    if 2 * r > dof:
        raise PlanError(f"object depth {2 * r:.0f} mm exceeds the {dof:.0f} mm depth of field")


def scan_dof_mm(f_mm: float, object_mm: float, n: float, pixel_um: float, lam_um: float = 0.55) -> float:
    """Thin-lens depth of field, blur circle = max(2 pixels, diffraction FWHM 1.03 lambda N): same model as
    tools/optics.py (tests/test_audit.py checks they agree), here so an installed package always runs the check."""
    m = f_mm / (abs(object_mm) - f_mm)
    coc_um = max(2 * pixel_um, 1.03 * lam_um * n)
    return 2 * n * (coc_um / 1000.0) * (1 + m) / (m * m)


def rings_plan(cfg: Machine, rings: list[dict] | None = None, lamp_m4: float | None = None) -> list[ScanPose]:
    if not {"M1", "M2"} <= set(cfg.active_axes):
        raise PlanError("scanning needs M2 (phase 8) and M1 (phase 9)")
    rings = rings or cfg.scan["rings"]
    m4 = float(lamp_m4 if lamp_m4 is not None else cfg.scan["lamp_m4_deg"])
    a2, a1 = cfg.axes["M2"], cfg.axes["M1"]
    out, idx = [], 0
    for ri, ring in enumerate(rings):
        e = float(ring["elevation_deg"])
        m2 = 90.0 - e + cfg.for_scan().camera_elevation_deg      # view elevation = 90 - |M2 - camera elevation|
        if not a2.in_range(m2):
            raise PlanError(f"elevation {e} needs M2 = {m2}, outside the tilt range")
        n = int(ring["count"])
        step = 360.0 / n
        m1s = [a1.min_deg + k * step for k in range(n)]
        if ri % 2:
            m1s.reverse()
        for m1 in m1s:
            out.append(ScanPose(idx, ri, e, {"M4": m4, "M3": 0.0, "M2": m2, "M1": round(m1, 4)}))
            idx += 1
    return out


def scan_plan(cfg: Machine, gloss: bool = False) -> list[ScanPose]:
    """The photos of one scan: the rings, then (gloss=True) the extra rings of scan.gloss_rings.

    A highlight shows where a surface faces half-way between camera and lamp. While the object spins, that direction
    stays at one angle from the object's top, so each ring lights one band; the standard rings cover about 13 to 87
    degrees. The extra rings turn the table (M3) and change the tilt (M2), which moves the band to the top and to the
    widest part. Moving only the lamp arm does not move it (software/tests/test_gloss_rings.py). scan/sight.py checks
    against the CAD model that no part stands in the camera's or the lamp's way."""
    out = rings_plan(cfg)
    if not gloss:
        return out
    m4 = float(cfg.scan["lamp_m4_deg"])
    a1 = cfg.axes["M1"]
    idx, first = len(out), len(cfg.scan["rings"])
    for k, spec in enumerate(cfg.scan.get("gloss_rings") or []):
        fixed = {"M4": m4, "M3": float(spec["m3_deg"]), "M2": float(spec["m2_deg"])}
        for axis in ("M3", "M2"):
            if axis not in cfg.axes or not cfg.axes[axis].in_range(fixed[axis]):
                raise PlanError(f"gloss ring {k}: {axis} = {fixed[axis]} is outside that axis's range")
        n = int(spec["count"])
        from .geometry import object_to_camera
        r_oc, t_oc = object_to_camera(cfg.for_scan(), {**fixed, "M1": 0.0}, 0.0, None)
        seen_from = -r_oc.T @ t_oc                                                # the camera, in the object's frame
        elevation = round(math.degrees(math.asin(seen_from[2] / math.hypot(*seen_from))), 1)
        for j in range(n):
            out.append(ScanPose(idx, first + k, elevation, {**fixed, "M1": round(a1.min_deg + j * 360.0 / n, 4)}))
            idx += 1
    return out


def photometric_stations(cfg: Machine, every_deg: float = 60.0, elevation_deg: float = 30.0) -> list[dict[str, float]]:
    """Object poses where the LED bank sweeps for photometric stereo (object held still)."""
    m2 = 90.0 - elevation_deg + cfg.for_scan().camera_elevation_deg
    a1 = cfg.axes["M1"]
    n = int(round(360.0 / every_deg))
    return [{"M3": 0.0, "M2": m2, "M1": a1.min_deg + k * every_deg} for k in range(n)]
