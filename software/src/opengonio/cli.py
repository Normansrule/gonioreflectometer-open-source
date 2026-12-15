"""opengonio command line.

    opengonio init                           installed package: copy machine.yaml to ~/.config/opengonio/ to edit
    opengonio check-pose M4=40 M3=20         offline: BRDF angles + collision check
    opengonio plan inplane --step 10         offline: list in-plane poses
    opengonio --dry-run move M4=60 M3=30     print the G-code instead of sending it
    opengonio home | move ... | light on|off | sleep | wake | status
    opengonio panel                          run the button panel (ESP32-S3 hub) loop
    opengonio app [--sim mirror] [--lan]     control app; --lan: phones on this Wi-Fi pair with a QR code
    opengonio send '$I' '?'                  raw controller lines (grblHAL / FluidNC); prints the replies
    opengonio bringup                        first connection: both boards on USB, firmware, settings (read-only)
    opengonio controller flash|settings|pins|test    motor board set-up, the same on Windows, macOS and Linux
    opengonio hub flash oct|plain | install | send TEXT    button and sensor hub: MicroPython, main.py, one line
    opengonio station                        standalone: buttons + OLED run jobs, images to station.data_dir
    opengonio pull pi@opengonio.local        copy job folders from the station to ./data
    opengonio verify data/<job>              check a job folder (PASS / WARN / FAIL)
    opengonio repeat M4 --at 60 --away 30    laser-and-mirror repeatability test (20 returns, you read the wall)
    opengonio capture mirror --theta 30      camera (+ --spectral) at every pose -> data/<name>/ (manifest, images)
    opengonio capture dark | white           5 shots at 45:0, lamp off | on (PTFE tile) for `calibrate`
    opengonio capture warmup --minutes 10    lamp brightness every 10 s -> warmup.csv + the warm-up time to set
    opengonio capture linearity              PTFE at 2-64 ms exposures -> `calibrate linearity` (camera response)
    opengonio capture isotropic --step 15    out-of-plane set from BRDF angles (needs M2, stage 08)
    opengonio capture spin --theta 30        theta_i 30, theta_r 40, sample spun 0-180 deg (needs M1, stage 09)
    opengonio fit data/<name>                game-engine material (base colour, roughness, metallic) -> fit.json + fit.svg
    opengonio curve data/<name>              curve.csv: angles, brightness, BRDF in 1/sr (+ spectral) per pose
    opengonio calibrate show | mirror DIRS | dark DIR | white DIR    measured values -> config/calibration.yaml
    opengonio --sim mirror capture mirror    same commands on the simulated machine (no hardware)
    opengonio sim-demo --out data/sim        simulated stage 06-07 walkthrough; ends with "ALL PASS"
    opengonio app --sim mirror               control app in the browser on a simulated machine (--window: desktop window)
"""
from __future__ import annotations

import argparse
import json
import sys
import textwrap
from pathlib import Path

from .calibration import DEFAULT_CAL, from_dark, from_mirror, from_white, load_calibration
from .gantry.collision import clearance_mm, min_safe_m4, pose_is_safe
from .gantry.config import load_config
from .gantry.fluidnc import FluidNC, RecordingTransport
from .gantry.gantry import Gantry
from .gantry.kinematics import brdf_coords
from .plans import inplane


def _pose(items: list[str]) -> dict[str, float]:
    return {k.upper(): float(v) for k, v in (i.split("=") for i in items)}


def _transport(cfg, dry: bool, sim: bool = False):
    if sim:
        from .sim import sim_transport
        return sim_transport(cfg)
    if dry:
        return RecordingTransport.for_machine(cfg)
    c = cfg.controller
    if c.get("transport", "serial") == "tcp":
        from .gantry.fluidnc import TcpTransport
        return TcpTransport(c.get("host", "fluidnc.local"), int(c.get("tcp_port", 23)))
    from .gantry.fluidnc import SerialTransport, dialect
    return SerialTransport(c.get("port", "auto"), int(c.get("baud", 115200)), dialect(cfg)["usb_vid"])


def _measuring_camera(cfg, exposure_ms: float):  # pragma: no cover - needs the camera
    """The measuring camera, opened and locked the same way for every command. Returns (camera, applied settings)."""
    from .camera.uvc import CameraSettings, UvcCamera
    cam = UvcCamera(int(cfg.camera.get("index", 0)), int(cfg.camera["width"]), int(cfg.camera["height"]))
    return cam, cam.configure(CameraSettings(exposure_ms))            # read back: refuses if the camera ignores it


def _frame(cfg, a, cal=None) -> int:
    from . import frame
    exposure = float(a.exposure_ms or cfg.camera.get("exposure_ms", 20))
    if a.sim:
        from .imageio import write_png as save
        from .sim import SimCamera, parse_error
        cam = SimCamera(cfg, _transport(cfg, False, True), a.sim, parse_error(a.sim_error), a.sim_drift, gamma=a.sim_gamma)
        cam.set_exposure_ms(exposure)
        applied = {"exposure_ms": cam.exposure_ms}
    else:  # pragma: no cover - needs the camera
        from .imageio import save_image as save
        cam, applied = _measuring_camera(cfg, exposure)
    try:
        rec = frame.take(cam, a.out, save, box=a.box, watch_s=a.watch, overwrite=a.overwrite, cal=cal, camera=applied,
                         simulated=bool(a.sim))
    except FileExistsError as exc:
        print(exc)
        return 1
    finally:
        if hasattr(cam, "close"):
            cam.close()
    print(json.dumps(rec, indent=1))
    return 0


def _scan_offline(cfg, a, cal=None) -> int:
    from .scan import demo
    from .scan.colmap import write_model
    from .scan.geometry import intrinsics
    from .scan.plan import check_object, rings_plan, scan_plan
    cfg4 = cfg.with_phase(max(cfg.installed_phase, 10))
    if a.action == "plan":
        check_object(cfg4)
        plan = scan_plan(cfg4, gloss=a.gloss)
        rec = {"views": len(plan), "rings": cfg4.scan["rings"]}
        if a.gloss:
            rec["gloss_rings"] = cfg4.scan.get("gloss_rings") or []
        if a.sight:
            from .scan import sight
            rec["sight"] = sight.check_plan(cfg4, plan)
            rec["sight_from"] = ("the CAD model in the app (og/model/rig.js): printed and bought parts only, no cables, "
                                 "not the object's own shape; the first photos of a ring are the final check")
        print(json.dumps({**rec, "first": plan[0].pose, "last": plan[-1].pose}, indent=2))
    elif a.action == "sync-ids":
        from .scan.colmap import sync_image_ids
        print(f"updated {sync_image_ids(a.db, a.model)} image IDs")
    elif a.action == "export-colmap":
        plan = rings_plan(cfg4)
        K = intrinsics(cfg4.for_scan(), cfg4.scan["camera_distance_mm"])
        calib = None
        if cfg4.scan.get("calibration"):
            from .scan.calibrate import CameraCalibration
            calib = CameraCalibration.load(cfg4.scan["calibration"])
        out = write_model(f"{a.out}/sparse_known", cfg4.for_scan(), plan, K,
                          float(cfg4.scan["platter_offset_mm"]), calib)
        print(f"wrote {out} ({len(plan)} images) and {a.out}/run_colmap.sh")
    elif a.action == "demo":
        print(json.dumps(demo.run(cfg4, a.out), indent=2))
    elif a.action == "board":
        from .scan.board import write_board
        try:
            print(json.dumps(write_board(a.out), indent=1))
        except ModuleNotFoundError:
            print("The board is drawn by OpenCV: python -m pip install opencv-python-headless")
            return 1
    elif a.action == "texture":
        from .scan.texture import bake_scan
        try:
            rec = bake_scan(cfg, a.mesh, a.out, size=a.size, gamma=cal.gamma if cal else 1.0, unshade=a.unshade, gloss=a.gloss,
                            holdout=a.holdout, fit=a.fit)
        except (FileNotFoundError, ValueError) as exc:
            print(exc)
            return 1
        print(json.dumps(rec, indent=1))
    elif a.action == "hull":
        from .scan.process import hull
        print(json.dumps(hull(cfg4, a.out, a.voxel, clip_below_mm=a.clip_below, refine=a.refine,
                              gamma=cal.gamma if cal else 1.0, max_depth_mm=a.max_depth, fill_holes=a.fill_holes,
                              auto_threshold=a.auto_threshold), indent=1))
    elif a.action == "ps":
        from .scan.process import ps
        print(json.dumps(ps(cfg4, a.out, a.station, cal.gamma if cal else 1.0, a.sphere), indent=1))
    return 0


def _init(force: bool) -> int:
    """Installed package: put an editable machine.yaml where load_config() finds it (never overwrites silently)."""
    import shutil
    from .gantry.config import PACKAGED_CONFIG, USER_CONFIG, default_config_path
    if USER_CONFIG.exists() and not force:
        print(f"{USER_CONFIG} exists (use --force to replace it; the old file is kept as .bak)")
        return 1
    USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    if USER_CONFIG.exists():
        shutil.copyfile(USER_CONFIG, USER_CONFIG.with_suffix(".yaml.bak"))
    shutil.copyfile(PACKAGED_CONFIG, USER_CONFIG)
    print(f"wrote {USER_CONFIG}\nin use now: {default_config_path()}\ncalibration: {DEFAULT_CAL}")
    return 0


def main(argv: list[str] | None = None) -> int:
    from .calibration import CalibrationError
    from .camera.uvc import CameraSettingsError
    from .gantry.gantry import GantryError
    from .runrecord import AcquisitionError, RunExistsError
    for stream in (sys.stdout, sys.stderr):          # a console that cannot encode "°" or "→" (Windows code pages, a
        if hasattr(stream, "reconfigure"):           # redirected output) prints "?" there instead of ending in a traceback
            stream.reconfigure(errors="replace")
    try:
        return _main(argv)
    except (GantryError, RunExistsError, CalibrationError) as exc:   # unsafe / not homed / run exists: refuse
        print(f"refused: {exc}")
        return 3
    except AcquisitionError as exc:            # run stopped part-way; its manifest records why
        print(f"acquisition failed: {exc}")
        return 4
    except CameraSettingsError as exc:         # did not open, wrong size, or kept its automatic exposure
        print(f"camera: {exc}")
        return 5
    except ModuleNotFoundError as exc:         # a fresh install: the serial library comes with the hardware extras
        if exc.name != "serial":
            raise
        print("Talking to the boards needs three packages that are not installed here.\n"
              "Install them, then run the command again:  python -m pip install pyserial esptool mpremote")
        return 2


# `opengonio --help` lists the commands under these headings, in this order (software/tests/test_cli_help.py).
GROUPS = [
    ("Start here", ["sim-demo", "app", "doctor", "init"]),
    ("Set up the boards", ["bringup", "controller", "hub", "send"]),
    ("Move and look", ["home", "status", "move", "light", "frame", "check-pose", "sleep", "wake", "panel"]),
    ("Measure", ["plan", "capture", "verify", "vision", "curve", "fit", "compare", "passport", "calibrate", "repeat", "slip"]),
    ("3D, rendering, AR and VR", ["scan", "render", "replica", "xr", "twin"]),
    ("Standalone station", ["station", "pull"]),
]


def _menu(helps: dict[str, str]) -> str:
    lines = ["Measure how a surface reflects light, on the machine or on a simulated one.",
             "No hardware? Try:  opengonio --sim mirror sim-demo   then   opengonio app --sim mirror",
             "Help for one command:  opengonio COMMAND --help"]
    width = max(len(n) for n in helps) + 2
    for title, names in GROUPS:
        lines += ["", f"{title}:"]
        lines += [textwrap.fill(helps.get(n, ""), 100, initial_indent=f"  {n:<{width}}", subsequent_indent=" " * (width + 2)) for n in names]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    """Every command and option the program takes (also read by the test that checks the manual's commands)."""
    ap = argparse.ArgumentParser(prog="opengonio", formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", help="machine.yaml to use instead of the default one")
    ap.add_argument("--dry-run", action="store_true", help="print what would be sent; nothing moves")
    ap.add_argument("--cal", default=str(DEFAULT_CAL), help="calibration file (default config/calibration.yaml)")
    ap.add_argument("--sim", metavar="MATERIAL", help="simulated machine: mirror, ptfe, matte, paper, plastic")
    ap.add_argument("--sim-error", action="append", metavar="AXIS=DEG", help="hidden zero error of the simulated machine (repeatable)")
    ap.add_argument("--sim-drift", type=float, default=0.0, metavar="PCT", help="simulated lamp dimming per shot")
    ap.add_argument("--sim-gamma", type=float, default=1.0, metavar="G", help="simulated camera response (2.2 = sRGB-like)")
    ap.add_argument("--all-axes", action="store_true", help="with --sim: the simulated machine has every axis, whatever machine.yaml says is built")
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="COMMAND", help=argparse.SUPPRESS)
    helps: dict[str, str] = {}
    _add_parser = sub.add_parser

    def add_parser(name, help="", **kw):     # the help line goes to the grouped menu and to the command's own --help
        helps[name] = help
        return _add_parser(name, description=help or None, **kw)
    sub.add_parser = add_parser
    tw = sub.add_parser("twin", help="physics twin: simulate moves with the machine's masses and stepper drives (needs MuJoCo; no hardware)")
    tw.add_argument("action", choices=["params", "move", "plan", "compare"])
    tw.add_argument("target", nargs="*", help="move: axis=degrees ... ; compare: a run folder")
    tw.add_argument("--from", dest="start", nargs="*", default=[], help="move: start pose, axis=degrees ... (default: home)")
    tw.add_argument("--plan", default="inplane", choices=["inplane", "isotropic"], help="plan: which pose list")
    tw.add_argument("--payload-g", type=float, default=0.0, help="sample mass on the platter, grams")
    tw.add_argument("--csv", help="move: write time, commanded and simulated angles here")
    co = sub.add_parser("controller", help="motor board set-up on any system: flash (how to), settings, pins, test")
    co.add_argument("action", choices=["flash", "settings", "pins", "test"])
    hu = sub.add_parser("hub", help="button and sensor hub set-up on any system: flash oct|plain, install, send TEXT")
    hu.add_argument("action", choices=["flash", "install", "send"])
    hu.add_argument("arg", nargs="?", help="flash: oct or plain; send: the line to send")
    sub.add_parser("bringup", help="first connection check: are both boards on USB, do they answer, are the settings right (read-only: nothing moves)")
    xr = sub.add_parser("xr", help="export the AR / VR trainer's scene for other engines: scene.json + lobe.glb (no hardware)")
    xr.add_argument("action", choices=["export"])
    xr.add_argument("pose", nargs="*", help="axis=degrees ... (default M4=90 M3=0)")
    xr.add_argument("--out", default="xr_bundle")
    xr.add_argument("--material", default="plastic", help="a simulated material name, or a run folder with fit.json")
    vi = sub.add_parser("vision", help="computer vision on photos: the object's outline, where a highlight sits and whether it is clipped, "
                                       "detail shared by two scan photos (OpenCV where installed; no hardware)")
    vi.add_argument("action", choices=["info", "outline", "highlight", "match"])
    vi.add_argument("files", nargs="*", help="picture files: one for outline and highlight, two for match")
    vi.add_argument("--background", help="outline: the same view without the object")
    vi.add_argument("--threshold", type=float, help="outline: grey-level difference that counts as object (default: found by Otsu's method)")
    vi.add_argument("--out", help="outline: write the mask here as a PNG")
    vi.add_argument("--backend", choices=["numpy", "opencv"], help="force one implementation (default: OpenCV when installed)")
    sub.add_parser("doctor", help="which software this project uses is installed (OpenCV, pyserial, COLMAP, LaTeX): versions and gaps")
    it = sub.add_parser("init", help="copy the default machine.yaml to ~/.config/opengonio/ (installed package)")
    it.add_argument("--force", action="store_true", help="replace an existing user machine.yaml (old one kept as .bak)")
    cp = sub.add_parser("check-pose", help="is a pose reachable and safe: its angles and the lamp arm's clearance (nothing moves)"); cp.add_argument("pose", nargs="+")
    pl = sub.add_parser("plan", help="list a plan's poses and how long it takes (nothing moves)"); pl.add_argument("kind", choices=["inplane", "mirror", "isotropic", "spin"])
    pl.add_argument("--step", type=float, default=10.0); pl.add_argument("--theta", type=float, default=30.0)
    sub.add_parser("home", help="drive every axis to its home switch")
    sub.add_parser("status", help="where the controller says each axis is")
    sub.add_parser("sleep", help="lamps off and motors released (home again before measuring)")
    sub.add_parser("wake", help="leave sleep (grblHAL does it by a reset: home again)")
    rp = sub.add_parser("replica", help="a scanned object for AR / VR: the scan's shape and colour with the fit's gloss, "
                                        "and a report of what limits how real it looks (no hardware)")
    rp.add_argument("scan", help="scan folder holding textured.glb (from `opengonio scan texture`)")
    rp.add_argument("--fit", required=True, help="run folder holding fit.json (from `opengonio fit`)")
    rp.add_argument("--out", required=True, help="folder for replica.glb and replica.json")
    fr = sub.add_parser("frame", help="one picture from the camera with its locked settings: brightness, sharpness, a magnified "
                                      "centre crop (nothing moves; stage 06)")
    fr.add_argument("--out", default="data/frames/frame.png")
    fr.add_argument("--watch", type=float, default=0.0, metavar="SECONDS", help="first print the sharpness once a second for this long (turn the lens to the highest)")
    fr.add_argument("--box", type=int, default=15, metavar="PX", help="half-width of the tolerance square in the centre crop (15 px = 0.5 mm at 350 mm)")
    fr.add_argument("--exposure-ms", type=float, help="for this picture only (default: camera.exposure_ms); a mirror needs far less than a white tile")
    fr.add_argument("--overwrite", action="store_true")
    mv = sub.add_parser("move", help="home, then move to a pose, e.g. M4=60 M3=30"); mv.add_argument("pose", nargs="+")
    li = sub.add_parser("light", help="lamp on or off"); li.add_argument("state", choices=["on", "off"]); li.add_argument("--name", default="white")
    sub.add_parser("panel", help="run from the keypad: HOME START STOP LIGHT NEXT PAUSE")
    se = sub.add_parser("send", help="send raw lines to the motor controller"); se.add_argument("lines", nargs="+")
    sub.add_parser("station", help="standalone mode (no laptop)")
    pp = sub.add_parser("passport", help="material passport of a run: small neural networks give a model, its uncertainty, a finish, "
                                         "a sentence and the next directions to measure")
    pp.add_argument("action", choices=["make", "diff", "simulate"])
    pp.add_argument("runs", nargs="*", help="make: one run folder; diff: the earlier and the later run of one object")
    pp.add_argument("--surface", nargs=3, type=float, default=[0.3, 0.25, 0.0], metavar=("BASE", "ROUGH", "METAL"),
                    help="simulate: the simulated surface")
    pp.add_argument("--budget", type=int, default=256, help="simulate: most samples")
    cmp_ = sub.add_parser("compare", help="compare a run's fit with a published measurement (a MERL or RGL database file), read at the run's own angles")
    cmp_.add_argument("run"); cmp_.add_argument("merl", help="a .binary file of the MERL BRDF database or a *_rgb.bsdf file of the RGL material database (download it yourself)")
    cmp_.add_argument("--channel", choices=["mean", "r", "g", "b"], default="mean", help="which of the file's colour channels (default: their mean)")
    pu = sub.add_parser("pull", help="copy job folders from the station"); pu.add_argument("host"); pu.add_argument("--dest", default="data")
    ve = sub.add_parser("verify", help="check a run folder: missing, corrupt, saturated or dark photos, unsafe poses -> PASS, WARN or FAIL"); ve.add_argument("dirs", nargs="+")
    ca = sub.add_parser("capture", help="move through a plan, image (+ spectral) at every pose")
    ca.add_argument("plan", choices=["mirror", "inplane", "dark", "white", "warmup", "linearity", "isotropic",
                                     "anisotropic", "spin", "adaptive", "active"])
    ca.add_argument("--budget", type=int, default=256, help="active: most shots; five small networks choose them round by round (48 or more)")
    ca.add_argument("--start", type=float, default=30.0, help="adaptive: spacing of the first, coarse pass (deg)")
    ca.add_argument("--finest", type=float, default=7.5, help="adaptive: smallest spacing it may refine to (deg)")
    ca.add_argument("--ratio", type=float, default=0.2, help="adaptive: refine between neighbours that differ by more than this fraction")
    ca.add_argument("--exposures", type=float, nargs="+", default=[2, 4, 8, 16, 32, 64], help="linearity: ms")
    ca.add_argument("--phi-step", type=float, default=30.0, help="anisotropic: phi_i step (deg)")
    ca.add_argument("--off", type=float, default=10.0, help="spin: theta_r - theta_i (deg)")
    ca.add_argument("--minutes", type=float, default=10.0, help="warmup: how long to watch the lamp"); ca.add_argument("--theta", type=float, default=30.0)
    ca.add_argument("--step", type=float, default=10.0); ca.add_argument("--out")
    ca.add_argument("--spectral", action="store_true", help="also read the AS7341 at every pose")
    ca.add_argument("--no-camera", action="store_true", help="spectral sensor only")
    ca.add_argument("--overwrite", action="store_true", help="--out already holds a run: move it aside and start fresh")
    cu = sub.add_parser("curve", help="angles + brightness per pose -> curve.csv"); cu.add_argument("dirs", nargs="+")
    cu.add_argument("--recalibrate", action="store_true",
                    help="use the current calibration file instead of the run's own snapshot (writes curve_recal-<id>.csv)")
    rp = sub.add_parser("repeat", help="repeatability test with a laser, a mirror and a wall")
    rp.add_argument("axis", choices=["M4", "M3", "M2", "M1"]); rp.add_argument("--at", type=float, required=True)
    rp.add_argument("--away", type=float, default=30.0); rp.add_argument("--n", type=int, default=20)
    rp.add_argument("--wall-mm", type=float, default=2000.0); rp.add_argument("--home", action="store_true", help="re-home instead of moving away")
    sl = sub.add_parser("slip", help="measure an axis's drift: travel, find the home switch again, repeat (grblHAL)")
    sl.add_argument("axis", choices=["M4", "M3", "M2", "M1"]); sl.add_argument("--travel", type=float, default=360.0, help="degrees per round")
    sl.add_argument("--n", type=int, default=5, help="rounds"); sl.add_argument("--span", type=float, default=60.0, help="degrees per stroke")
    sl.add_argument("--creep", type=float, default=0.0, help="with --sim: slip the simulated axis by this many degrees per degree")
    cb = sub.add_parser("calibrate", help="measured values -> calibration.yaml")
    cb.add_argument("action", choices=["show", "mirror", "dark", "white", "linearity"]); cb.add_argument("dirs", nargs="*")
    cb.add_argument("--rho", type=float, default=0.99, help="PTFE reflectance (datasheet)")
    cb.add_argument("--rho-source", default="assumed (datasheet nominal, not a certificate)",
                    help="where --rho comes from (certificate number, datasheet); recorded with the white reference")
    fi = sub.add_parser("fit", help="fit a game-engine material to curve.csv"); fi.add_argument("dirs", nargs="+")
    sd = sub.add_parser("sim-demo", help="simulated calibration walkthrough"); sd.add_argument("--out", default="data/sim")
    apx = sub.add_parser("app", help="control app: browser or desktop window (stage 14)")
    apx.add_argument("--sim", dest="app_sim", metavar="MATERIAL", help="start on a simulated machine: " + ", ".join(
        ("mirror", "ptfe", "matte", "paper", "plastic")))
    apx.add_argument("--port", type=int, default=8747)
    apx.add_argument("--data", default="data/app", help="folder for the app's runs")
    apx.add_argument("--window", action="store_true", help='desktop window (pip install "opengonio[desktop]"), else the browser')
    apx.add_argument("--no-browser", action="store_true", help="only serve; open the printed address yourself")
    apx.add_argument("--lan", action="store_true", help="also serve phones and tablets on this Wi-Fi (they pair with a QR code)")
    rn = sub.add_parser("render", help="fitted material on a sphere or a scanned mesh -> .glb + picture")
    rn.add_argument("what", help="a run folder with fit.json (opengonio fit), or 'demo' for the offline pipeline")
    rn.add_argument("--mesh", help="hull_mesh.ply or a .glb (default: the shader ball)")
    rn.add_argument("--color", type=float, nargs=3, metavar=("R", "G", "B"), help="tint 0-1 (the fit is grey)")
    rn.add_argument("--size", type=int, default=480, help="picture size (px)")
    rn.add_argument("--out", help="output folder (default: the run folder; demo: data/render_demo)")
    sc = sub.add_parser("scan", help="3D photo scanner (phases 11-12)")
    sc.add_argument("action", choices=["plan", "export-colmap", "demo", "run", "calibrate", "sync-ids", "hull", "ps", "texture", "board"])
    sc.add_argument("--mesh", help="texture: a mesh in the scan's frame, OBJ or ASCII PLY (default: <out>/hull_mesh.ply, unwrapped here)")
    sc.add_argument("--size", type=int, help="texture: picture size in pixels, square (default: chosen for the mesh, or 1024 with its own UVs)")
    sc.add_argument("--unshade", action="store_true", help="texture: divide the white lamp's Lambert term out (matte surfaces)")
    sc.add_argument("--fit", help="texture: a run folder with fit.json, for the .glb's roughness and metallic")
    sc.add_argument("--gloss", action="store_true", help="texture: also measure a roughness per texel from the highlights in the photos "
                                                         "(roughness.png, in the .glb); texels without a highlight take --fit's roughness. "
                                                         "plan, run: add the extra rings (scan.gloss_rings) that put highlights on the top and the widest part")
    sc.add_argument("--sight", action="store_true", help="plan: also check against the CAD model that no part stands between the scan camera, "
                                                         "the lamp and the object in each ring (share reachable, and what is in the way)")
    sc.add_argument("--holdout", type=int, default=0, help="texture: keep every N-th photo out of the bake and report how well the texture predicts it")
    sc.add_argument("--voxel", type=float, default=1.0, help="hull: voxel size (mm)")
    sc.add_argument("--auto-threshold", action="store_true", help="hull: find each photo's outline threshold by Otsu's method and remove specks "
                                                                  "(opengonio.vision), in place of the fixed difference of 12 grey levels")
    sc.add_argument("--clip-below", type=float, help="hull: drop voxels below this height (mm, object frame)")
    sc.add_argument("--refine", action="store_true", help="hull: then cut hollows down to where the surface pattern agrees between "
                                                          "the photos (needs a matte, patterned surface; stage 17)")
    sc.add_argument("--max-depth", type=float, default=20.0, metavar="MM", help="hull --refine: how far under the hull to look")
    sc.add_argument("--fill-holes", action="store_true", help="hull: dark regions inside the outline are object, not background "
                                                              "(shadows in a hollow; not for objects with an opening through them)")
    sc.add_argument("--station", type=int, default=0, help="ps: photometric station")
    sc.add_argument("--sphere", action="store_true", help="ps: report the normal error against an ideal sphere (S6)")
    sc.add_argument("--db", default="database.db")
    sc.add_argument("--model", default="sparse_known")
    sc.add_argument("--background", action="store_true", help="capture the empty-platter pass")
    sc.add_argument("--out", default="scan_out")
    sc.add_argument("--exposure-ms", type=float, default=20.0)
    sc.add_argument("--overwrite", action="store_true", help="--out already holds a scan: move it aside")
    ap.description = _menu(helps)
    return ap


def _main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    a = ap.parse_args(argv)
    if a.cmd == "init":
        return _init(a.force)
    if a.cmd == "twin":
        from .twin_cli import run as twin_run
        return twin_run(a, load_config(a.config) if getattr(a, "config", None) else load_config())
    if a.cmd == "hub":
        from .boards import hub_command
        return hub_command(a.action, a.arg)
    if a.cmd == "controller":
        from . import boards
        argv = list(sys.argv[1:] if argv is None else argv)
        pre = argv[:argv.index("controller")]                 # the options given before the command (--dry-run, --config ...)
        if a.action == "flash":
            print(boards.FLASH_STEPS)
            return 0
        if a.action == "settings":
            lines = boards.settings_lines(boards.project_file("firmware/grblhal/settings.txt").read_text(encoding="utf-8"))
            return _main(pre + ["send", *lines, "$$"])        # stops at the first 'error:': read it, fix the line, run again
        if a.action == "pins":
            return _main(pre + ["send", "$PINS"])
        cfg = load_config(a.config) if getattr(a, "config", None) else load_config()
        steps = [["send", "$I", "?"], ["home"], ["move", "M4=60"]]
        steps += [["move", "M4=90", "M3=45"]] if "M3" in cfg.active_axes else []
        for step in steps + [["status"], ["sleep"]]:          # any failed step stops the test: read the message, fix, run again
            print("opengonio " + " ".join(step))
            code = _main(pre + step)
            if code:
                return code
        if "M3" not in cfg.active_axes:
            print("M3 not installed (installed_phase in machine.yaml): table move skipped")
        return 0
    if a.cmd == "bringup":  # pragma: no cover - needs hardware (logic tested in test_bringup.py)
        from .bringup import report, run
        from .gantry import fluidnc as _nc, hub as _hub          # module names: a bare `from … import FluidNC` here would shadow the module-level name
        text, code = report(run(open_controller=lambda dev: _nc.FluidNC(_nc.SerialTransport(dev), timeout_s=5.0), open_hub=lambda dev: _hub.Hub(dev)))
        print(text)
        return code
    if a.cmd == "xr":
        from .render.material import Material
        from .xr_export import export
        mat = Material.from_fit(Path(a.material) / "fit.json") if Path(a.material).is_dir() else Material.sim(a.material)
        pose = {k: float(v) for k, v in (p.split("=", 1) for p in a.pose)}
        print(json.dumps(export(a.out, load_config(a.config) if getattr(a, "config", None) else load_config(), mat, pose), indent=2))
        return 0
    if a.cmd == "replica":
        from .replica import build
        try:
            print(json.dumps(build(a.scan, a.fit, a.out), indent=2))
        except FileNotFoundError as exc:
            print(f"replica: {exc}", file=sys.stderr)
            return 2
        return 0
    if a.cmd == "vision":
        from . import vision
        return vision.command(a)
    if a.cmd == "doctor":
        from .doctor import report
        text, code = report()
        print(text)
        return code
    cfg = load_config(a.config) if a.config else load_config()
    if a.all_axes:
        if not a.sim:
            ap.error("--all-axes is for the simulated machine (add --sim MATERIAL): a real machine has the axes that are built")
        cfg = cfg.with_phase(max(cfg.installed_phase, 9))      # as the app's simulator does: every axis to try
    cal = load_calibration(a.cal)

    if a.cmd == "app":
        from .app.server import main as app_main
        return app_main(cfg, a.app_sim or a.sim, a.port, a.data, a.window, not a.no_browser, a.cal, a.lan)
    if a.cmd == "render":
        from .render.cli import main as render_main
        return render_main(a, cfg)
    if a.cmd == "sim-demo":
        from .sim import demo
        rep = demo(cfg.with_phase(max(cfg.installed_phase, 6)), a.out)
        print(json.dumps(rep, indent=1))
        return 0 if rep["result"] == "ALL PASS" else 1
    if a.cmd == "calibrate":
        if a.action == "show":
            print(json.dumps({**cal.data, "stale": cal.stale(), "not measured yet": cal.missing()}, indent=1, default=str))
            return 0
        if not a.dirs:
            ap.error("calibrate mirror|dark|white needs run folder(s)")
        if a.action == "mirror":
            from .verify import verify
            errs = [verify(d, cfg, cal=cal).get("mirror_peak_error_deg") for d in a.dirs]
            if None in errs:
                ap.error("every folder must be a mirror run (opengonio capture mirror)")
            print(json.dumps({"peak_errors_deg": errs, "M3_offset_deg": from_mirror(cal, errs)}))
        elif a.action == "dark":
            print(json.dumps(from_dark(cal, a.dirs[0])))
        elif a.action == "linearity":
            from .calibration import from_linearity
            print(json.dumps(from_linearity(cal, a.dirs[0])))
        else:
            print(json.dumps(from_white(cal, a.dirs[0], cfg, a.rho, rho_source=a.rho_source)))
        print(f"saved {cal.save()}")
        return 0

    if a.cmd == "check-pose":
        pose = {**cfg.default_pose(), **_pose(a.pose)}
        b = brdf_coords(cfg, pose)
        print(json.dumps({"pose": pose, "theta_i": round(b.theta_i, 3), "theta_r": round(b.theta_r, 3),
                          "delta_phi": round(b.delta_phi, 3), "measurable": b.measurable,
                          "clearance_mm": round(clearance_mm(cfg, pose["M4"]), 1),
                          "min_safe_M4": min_safe_m4(cfg), "safe": pose_is_safe(cfg, pose)}, indent=2))
        return 0 if pose_is_safe(cfg, pose) else 2
    if a.cmd == "plan":
        from .plans import hemisphere
        poses = {"inplane": lambda: inplane.grid(cfg, a.step), "mirror": lambda: inplane.mirror_sweep(a.theta),
                 "isotropic": lambda: hemisphere.isotropic(cfg, a.step), "spin": lambda: hemisphere.spin(cfg, a.theta, a.step)}[a.kind]()
        print(json.dumps({"poses": len(poses), "minutes_at_5s_each": round(len(poses) * 5 / 60, 1),
                          "first": poses[:3], "axes": sorted({k for p in poses for k in p})}))
        return 0

    if a.cmd == "scan" and a.action == "plan":
        from .scan.geometry import scan_view_clearance_mm
        s = cfg.for_scan()
        print(json.dumps({"scan_camera": {"index": s.camera["index"], "distance_mm": s.camera_distance_mm,
                                          "elevation_deg": s.camera_elevation_deg,
                                          "two_cameras": s.camera["index"] != cfg.camera.get("index", 0),
                                          "clearance_over_measuring_camera_mm": scan_view_clearance_mm(cfg)}}, indent=2))
    if a.cmd == "scan" and a.action not in ("run", "calibrate"):
        return _scan_offline(cfg, a, cal)
    if a.cmd == "frame":                   # the camera alone: the motor board is not opened
        return _frame(cfg, a, cal)
    if a.cmd == "verify":
        from .verify import verify
        worst = 0
        for d in a.dirs:
            rep = verify(d, cfg, cal=cal)
            print(json.dumps(rep, indent=1))
            worst = max(worst, {"PASS": 0, "WARN": 1, "FAIL": 2}[rep["result"]])
        return worst
    if a.cmd == "passport":
        from .passport import passport as _pp, planner as _pl
        try:
            if a.action == "simulate":
                r, where = _pl.simulate(load_config().with_phase(9), tuple(a.surface), budget=a.budget), ""
            elif a.action == "make" and len(a.runs) == 1:
                r, where = _pp.make(a.runs[0]), f"-> {a.runs[0]}/passport/"
            elif a.action == "diff" and len(a.runs) == 2:
                r, where = _pp.diff(*a.runs), ""
            else:
                ap.error("passport make takes one run folder, passport diff two")
        except (OSError, ValueError) as exc:
            print(f"passport: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(r, indent=1), where)
        return 0
    if a.cmd == "compare":
        from .published import compare
        try:
            r = compare(a.run, a.merl, a.channel)
        except (OSError, ValueError) as exc:
            print(f"compare: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(r, indent=1), f"-> {a.run}/published.json, {a.run}/published.svg")
        return 0
    if a.cmd == "fit":
        from .fit import fit_run
        for d in a.dirs:
            r = fit_run(d)
            shown = {k: v for k, v in r.items() if k != "engines"}
            shown["correction"] = {k: v for k, v in (r.get("correction") or {}).items() if k in ("used", "reason", "holdout_rms_pct")}
            print(json.dumps(shown), f"-> {d}/fit.json, {d}/fit.svg")
        return 0
    if a.cmd == "curve":
        from .verify import curve
        for d in a.dirs:
            print(curve(d, cfg, cal=cal, recalibrate=a.recalibrate))
        return 0
    if a.cmd == "pull":  # pragma: no cover - needs the station
        import shutil
        import subprocess
        src = f"{a.host}:{cfg.station.get('data_dir', '~/opengonio-data').replace('~/', '')}/"
        cmd = ["rsync", "-av", src, a.dest + "/"] if shutil.which("rsync") else ["scp", "-r", src + ".", a.dest]
        Path(a.dest).mkdir(exist_ok=True)
        return subprocess.call(cmd)
    if a.cmd == "station":  # pragma: no cover - hardware loop
        from dataclasses import replace
        from .camera.uvc import CameraSettings, UvcCamera
        from .gantry.hub import Hub
        from .imageio import save_image
        from .station import Station
        st_cfg = cfg.station
        cfg = replace(cfg, controller={**cfg.controller, **st_cfg.get("controller", {})})
        g = Gantry(cfg, FluidNC(_transport(cfg, False)))
        g.handshake()
        hub = Hub(st_cfg.get("hub_port", "/dev/serial0"), int(cfg.hub.get("baud", 115200)))
        cam = UvcCamera(int(cfg.camera.get("index", 0)), int(cfg.camera["width"]), int(cfg.camera["height"]))
        cam.configure(CameraSettings(float(st_cfg.get("exposure_ms", 20))))
        g.offsets = cal.offsets
        sc_i = int(cfg.for_scan().camera["index"])
        scan_cam = None if sc_i == int(cfg.camera.get("index", 0)) else \
            UvcCamera(sc_i, int(cfg.camera["width"]), int(cfg.camera["height"]))
        st = Station(cfg, g, hub, cam, Path(st_cfg.get("data_dir", "~/opengonio-data")),
                     save=save_image, cal=cal, scan_cam=scan_cam)
        print("station ready: NEXT chooses a job, START runs it", flush=True)
        while True:
            ev = hub.poll()
            if ev:
                st.handle(ev.kind, ev.value)
            st.tick()

    t = _transport(cfg, a.dry_run, bool(a.sim))
    g = Gantry(cfg, FluidNC(t, timeout_s=1 if a.sim else 120), offsets=cal.offsets)
    if a.dry_run:                      # pretend everything is homed at its home position
        g.position = {k: ax.home_deg + g.offsets.get(k, 0.0) for k, ax in cfg.active_axes.items()}
        g.homed = set(cfg.active_axes)
    if a.cmd == "home":
        g.home()
    elif a.cmd == "move":
        if not a.dry_run:
            g.home()                   # positions are not persisted between CLI calls
        g.move(_pose(a.pose))
    elif a.cmd == "light":
        g.light(a.name, a.state == "on")
    elif a.cmd == "sleep":
        g.sleep()
    elif a.cmd == "wake":
        g.wake()
    elif a.cmd == "capture":
        from .station import run_plan
        at45 = [{"M4": 45.0, "M3": 0.0}] * 5              # 45:0 geometry: lamp 45 deg off the camera, sample facing it
        from .plans import hemisphere
        if a.plan in ("adaptive", "active") and "M2" not in cfg.active_axes:
            ap.error(f"{a.plan} needs the tilt axis: set installed_phase: 8 in machine.yaml once M2 is built"
                     + (". On the simulated machine, add --all-axes before the command to try it now" if a.sim else ""))
        plan = {"adaptive": lambda: [], "active": lambda: [],
                "mirror": lambda: inplane.mirror_sweep(a.theta, span=3.0, step=0.2), "inplane": lambda: inplane.grid(cfg, a.step),
                "dark": lambda: at45, "white": lambda: at45, "warmup": lambda: at45,
                "linearity": lambda: at45[:1] * len(a.exposures),
                "isotropic": lambda: hemisphere.isotropic(cfg, a.step), "spin": lambda: hemisphere.spin(cfg, a.theta, a.step, off=a.off),
                "anisotropic": lambda: hemisphere.anisotropic(cfg, a.step, a.phi_step)}[a.plan]()
        if a.plan in ("spin", "anisotropic") and "M1" not in cfg.active_axes:
            ap.error(f"{a.plan} needs the spin axis: set installed_phase: 9 in machine.yaml once M1 is built")
        name = {"mirror": f"mirror_{a.theta:g}", "inplane": f"inplane_{a.step:g}", "spin": f"spin_{a.theta:g}"}.get(a.plan, a.plan)
        cam = save = spec = None
        exposure = float(cfg.camera.get("exposure_ms", 20))
        if a.sim:
            from .imageio import write_png
            from .sim import SimCamera, parse_error
            sim_cam = SimCamera(cfg, t, a.sim, parse_error(a.sim_error), a.sim_drift, gamma=a.sim_gamma)
            cam, save = (None if a.no_camera else sim_cam), write_png
            spec = sim_cam.spectral if a.spectral else None
        else:  # pragma: no cover - needs hardware
            if not a.no_camera:
                from .imageio import save_image
                cam, _ = _measuring_camera(cfg, exposure)
                save = save_image
            if a.spectral:
                from .gantry.hub import Hub
                spec = Hub(cfg.hub.get("port", "auto"), int(cfg.hub.get("baud", 115200))).spectral
        if not a.sim and not a.dry_run:  # pragma: no cover - needs hardware
            g.handshake()
        g.home()
        if a.plan == "adaptive":
            from .plans.adaptive import capture as capture_adaptive
            info = capture_adaptive(cfg, g, cam, Path(a.out or "data/adaptive"), save, cal, start=a.start, finest=a.finest,
                                    ratio=a.ratio, spectral=spec, warmup_s=0.0 if a.sim else None, exposure_ms=exposure,
                                    overwrite=a.overwrite, simulated=bool(a.sim))
            print(json.dumps({k: v for k, v in info.items() if k != "nodes"}, indent=1))
            return 0
        if a.plan == "active":
            from .plans.active import capture as capture_active
            try:
                info = capture_active(cfg, g, cam, Path(a.out or "data/active"), save, cal, budget=a.budget, spectral=spec,
                                      warmup_s=0.0 if a.sim else None, exposure_ms=exposure, overwrite=a.overwrite, simulated=bool(a.sim))
            except ValueError as exc:
                ap.error(str(exc))
            print(json.dumps(info, indent=1))
            return 0
        if a.plan == "warmup":
            from .station import run_warmup
            print(json.dumps(run_warmup(g, cam, Path(a.out or "data/warmup"), a.minutes,
                                        sleep=(lambda s: None) if a.sim else __import__("time").sleep,
                                        overwrite=a.overwrite), indent=1))
            return 0
        print(run_plan(g, cam, plan, Path(a.out or f"data/{name}"), save, name, spectral=spec,
                       light=None if a.plan == "dark" else "white", cal=cal,
                       reference=a.plan in ("mirror", "inplane", "isotropic", "spin", "anisotropic"),
                       warmup_s=0.0 if a.sim else None, exposure_ms=exposure,
                       exposures=a.exposures if a.plan == "linearity" else None, overwrite=a.overwrite))
    elif a.cmd == "slip":
        from .gantry.slip import travel_until_due
        ax = cfg.active_axes.get(a.axis)
        if ax is None or not g.slip:
            ap.error(f"{a.axis} is not installed (installed_phase) or slip.mode is off in machine.yaml")
        if a.sim and a.creep:
            t.creep[ax.fluidnc_axis] = a.creep
        g.home()
        away = g._away(a.axis)
        lo = ax.home_deg + away * 5.0
        hi = lo + away * min(a.span, abs(ax.max_deg - ax.min_deg) - 10.0)
        rows = []
        for _ in range(a.n):
            for _ in range(max(1, round(a.travel / (2 * abs(hi - lo))))):
                g.move({a.axis: hi}); g.move({a.axis: lo})
            rows.append(g.check(a.axis, measure=True))
        est = g.slip[a.axis]
        print(json.dumps({"axis": a.axis, "simulated": bool(a.sim), "rounds": rows, "creep_pct": round(100 * est.s, 4),
                          "creep_sd_pct": round(100 * est.pss ** 0.5, 4), "events": est.events,
                          "travel_between_references_deg": round(travel_until_due(g.slip_cfg, est.pss ** 0.5), 0)}, indent=1))
        return 1 if est.events else 0
    elif a.cmd == "repeat":  # pragma: no cover - needs hardware and a person
        from .plans.repeatability import laser_angle_deg, laser_limit_mm, summarize
        limit = laser_limit_mm(cfg.repeatability_target_deg, a.wall_mm)
        g.home() if not a.dry_run else None
        g.move({a.axis: a.at})
        input(f"Mark the laser spot on the wall ({a.wall_mm:.0f} mm away), then press Enter ")
        shifts = []
        for i in range(a.n):
            if a.home:
                g.home((a.axis,))
            else:
                g.move({a.axis: a.at + a.away})
            g.move({a.axis: a.at})
            v = input(f"{i + 1}/{a.n}: spot distance from the mark in mm (pass if <= {limit:.1f}): ")
            shifts.append(float(v or 0))
        rep = summarize([laser_angle_deg(x, a.wall_mm) for x in shifts], cfg.repeatability_target_deg)
        rep["max_shift_mm"] = max(shifts)
        print(json.dumps(rep, indent=1))
        return 0 if rep["pass"] else 1
    elif a.cmd == "send":
        from .gantry.gantry import GantryError, switches_blocked_output
        bad = [ln for ln in a.lines if switches_blocked_output(cfg, ln)]
        if bad:
            raise GantryError(f"{bad[0]} switches a blocked light on (see phases/10-color/design.md)")
        for line in a.lines:
            if line == "?":
                print(g.nc.status())
            else:
                print("\n".join(g.nc.command(line)) or "ok")
    elif a.cmd == "status":
        st = g.nc.status()
        print(st)                                    # raw controller machine position (grblHAL: 0 at each switch)
        print("true angles:", {k: round(v, 4) for k, v in g._true(st.mpos).items()})
    elif a.cmd == "panel":  # pragma: no cover - hardware loop
        from .gantry.hub import Hub
        from .gantry.panel import Panel
        hub = Hub(cfg.hub.get("port", "auto"), int(cfg.hub.get("baud", 115200)))
        panel = Panel(g, inplane.grid(cfg, 10.0))
        print("panel ready: HOME START STOP LIGHT NEXT PAUSE")
        hub.send("POWER?")
        try:
            while True:
                ev = hub.poll()
                if ev:
                    panel.handle(ev.kind, ev.value)
                    print(panel.log[-1] if panel.log else ev)
                panel.tick()
        finally:                                          # any error or Ctrl+C: lamp off before leaving
            errs = g.all_lights_off()
            if errs:
                print("LAMP MAY STILL BE ON: " + "; ".join(errs))
    elif a.cmd == "scan":  # pragma: no cover - hardware
        from .camera.uvc import UvcCamera
        from .gantry.hub import Hub
        from .scan.run import run_scan
        c = cfg.for_scan().camera                 # the scan camera (second camera, or the moved one)
        g.handshake()
        g.home()
        if a.action == "calibrate":
            from .scan.run import calibrate_scan
            try:
                calibrate_scan(cfg, g, UvcCamera(int(c["index"]), int(c["width"]), int(c["height"])),
                               f"{a.out}/scan_calibration.yaml")
            except ValueError as exc:             # too few usable board views: the message says what to change
                print(exc)
                return 1
            return 0
        run_scan(cfg, g, UvcCamera(int(c["index"]), int(c["width"]), int(c["height"])),
                 Hub(cfg.hub.get("port", "auto")), a.out, a.exposure_ms, background=a.background, gloss=a.gloss,
                 ps="multispectral" in cfg.active_lights and not cfg.lights["multispectral"].get("blocked"), overwrite=a.overwrite)   # photometric set only with the optional LED bank
    if isinstance(t, RecordingTransport) and not a.sim:
        print("\n".join(t.lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
