"""The control app's backend: one small JSON API over the same Gantry, camera and run code as the command line.

    opengonio app --sim mirror            simulated machine (every control works, nothing moves)
    opengonio app                         the real machine over USB (untested: no machine has been built yet)
    opengonio app --window                in a desktop window (pip install "opengonio[desktop]"), else the browser

Standard library only (http.server). One machine, one person: every motion goes through one lock, a capture runs
in a background thread and refuses other motion until it ends, and STOP is always accepted. The interface lives in
static/ and talks to these endpoints:

    GET  /api/state                     connection, pose, BRDF angles, lights, job progress, last error
    POST /api/connect {mode, material}  mode "sim" (material: mirror, ptfe, matte, paper, plastic) or "hardware"
    POST /api/disconnect | /api/home | /api/stop
    POST /api/check {pose}              angles and keep-out check without moving
    POST /api/move {pose} | /api/light {name, on}
    POST /api/run {plan, theta, step, budget}   capture -> verify -> curve, in the background (plan adaptive: step is
                                        the finest spacing; passes at 30, 15, 7.5 deg where the values change. plan
                                        active: budget is the most shots; five small networks choose them)
    POST /api/twin {pose}               physics twin: simulate one move (no hardware touched)
    POST /api/twin/plan {plan, theta, step, budget} | /api/twin/plan/stop   simulate a whole plan in the background
    GET  /api/twin/plan                 its progress, then verdict, summary and keyframes for playback
    GET  /api/twin/compare?run=NAME     a run's recorded move times against the twin (refused for simulated runs)
    POST /api/spectral                  one AS7341 reading (simulator only for now: the app doesn't open the hub yet)
    GET  /api/frame.png                 one camera frame (the simulated camera is 64 x 48 px)
    GET  /api/runs | /api/curve?run=NAME | /api/download?run=NAME (the run folder as a zip)
    GET  /api/passport?run=NAME         the run's material passport, or whether one can be made and why not
    POST /api/passport {run}            make it (seconds; holds no machine lock): finish, description, next directions
    GET  /api/pairing                   this computer only: the address and QR code phones pair with (--lan)

Phones and tablets (`opengonio app --lan`): the server listens on the Wi-Fi address too and prints a pairing address
with a one-time code (and shows it as a QR code under Phone in the app). A device that opened it keeps a cookie;
without it every request is refused. This computer's own browser needs no code; requests under any other host name
are refused (DNS rebinding), and POSTs from another origin too.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import csv
import hmac
import io
import json
import secrets
import socket
import threading
import time
import traceback
from dataclasses import replace, dataclass, field
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import zipfile

from .. import __version__
from ..calibration import load_calibration, DEFAULT_CAL
from ..gantry.collision import clearance_mm, pose_is_safe
from ..gantry.config import Machine, load_config
from ..gantry.fluidnc import FluidNC
from ..gantry.gantry import BLOCKED_LIGHTS, Gantry, GantryError
from ..gantry.hub import SafetyInterrupt
from ..gantry.kinematics import brdf_coords
from ..plans import hemisphere, inplane

STATIC = Path(__file__).parent / "static"
MATERIALS = ("mirror", "ptfe", "matte", "paper", "plastic")
PLANS = ("mirror", "inplane", "isotropic", "adaptive", "active")
ADAPTIVE_START = 30.0                                    # spacing of the adaptive plan's first pass (deg)
PHOTOS_MOST = 400                    # photos of one run the photo check looks at
PREVIEW = (160, 1600)                # px: smallest and largest long side a photo preview may be asked in
PREVIEWS_KEPT = 48                   # previews kept for the next look (the last ones asked)
ACTIVE_BUDGET = 96                                       # shots of an active run when none is given
ACTIVE_MOST = 256                                        # the most the app starts: about 15 rounds of training
SPECTRAL_CHANNELS = ("F1 415", "F2 445", "F3 480", "F4 515", "F5 555", "F6 590", "F7 630", "F8 680", "Clear", "NIR")   # AS7341, nm


class Refused(Exception):
    """A request the machine state does not allow (409): not connected, busy, not homed, unsafe."""


@dataclass
class Job:
    name: str
    plan: str
    total: int
    done: int = 0
    status: str = "running"            # running | finished | aborted | error
    result: dict | None = None
    error: str | None = None
    started: float = field(default_factory=time.time)
    note: str | None = None            # adaptive, active: which pass is running


class App:
    """Everything the endpoints touch. Methods raise Refused / GantryError; the handler turns them into JSON."""

    def __init__(self, cfg: Machine, data_dir: Path, cal_path: str = str(DEFAULT_CAL)):
        self.base_cfg = cfg
        self.cfg = cfg
        self.data = Path(data_dir)
        self.cal_path = cal_path
        self.lock = threading.RLock()
        self._photos = None                                # (key, result) of the last photo check
        self._previews: dict = {}                          # (file, changed, size) -> PNG bytes of the preview
        self.passport_lock = threading.Lock()              # one passport at a time; never held with self.lock
        self.g: Gantry | None = None
        self.cam = None
        self.mode = "disconnected"         # disconnected | sim | hardware
        self.material: str | None = None
        self.job: Job | None = None
        self.stop_flag = threading.Event()
        self.last_error: str | None = None
        self.spectral_last: dict | None = None
        self.sim_slip: dict = {}
        self.twin_job: dict | None = None  # physics twin, whole plan: {state, done, of, plan, result, error}
        self.twin_stop = threading.Event()

    # ---- connection -----------------------------------------------------------------------------------------
    def connect(self, mode: str, material: str | None = None) -> None:
        with self.lock:
            self._busy_refuse()
            self.disconnect()
            cal = load_calibration(self.cal_path)
            if mode == "sim":
                from ..sim import SimCamera, sim_transport
                if material not in MATERIALS:
                    raise Refused(f"unknown material {material!r}: choose one of {', '.join(MATERIALS)}")
                self.cfg = self.base_cfg.with_phase(max(self.base_cfg.installed_phase, 9))   # every axis to try
                if self.cfg.slip.get("mode", "rehome") == "rehome":                         # the simulator has switch pins: measure
                    self.cfg = replace(self.cfg, slip={**self.cfg.slip, "mode": "probe"})
                self.sim_slip = {}
                t = sim_transport(self.cfg)
                self.g = Gantry(self.cfg, FluidNC(t, timeout_s=1), offsets=cal.offsets)
                self.cam = SimCamera(self.cfg, t, material, {"M3": 0.4})                   # the same hidden table error as the demo
                self.material = material
            elif mode == "hardware":  # pragma: no cover - needs the machine
                from ..cli import _transport
                self.cfg = self.base_cfg
                try:
                    transport = _transport(self.cfg, False)
                except ModuleNotFoundError as exc:              # a fresh install: say what to install, not the import error
                    if exc.name != "serial":
                        raise
                    raise Refused("Talking to the machine needs the serial library. In a terminal: "
                                  "python -m pip install pyserial   then press Connect again") from None
                self.g = Gantry(self.cfg, FluidNC(transport, timeout_s=120), offsets=cal.offsets)
                self.g.handshake()
                self.cam = None                     # the USB camera opens on the first frame or capture
            else:
                raise Refused(f"unknown mode {mode!r}")
            self.mode = mode
            self.last_error = None

    def disconnect(self) -> None:
        self._busy_refuse()
        with self.lock:
            if self.g is not None:
                try:
                    self.g.all_lights_off()
                except Exception:                   # leaving anyway; the next connect starts clean
                    pass
            if self.cam is not None and hasattr(self.cam, "close"):
                self.cam.close()
            self.g, self.cam, self.mode, self.material = None, None, "disconnected", None
            self.spectral_last = None
            self.cfg = self.base_cfg

    def _gantry(self) -> Gantry:
        if self.g is None:
            raise Refused("not connected")
        return self.g

    def _busy_refuse(self) -> None:
        if self.job and self.job.status == "running":
            raise Refused(f"a capture is running ({self.job.name}): wait for it or press STOP")

    def _camera(self):
        if self.cam is None and self.mode == "hardware":  # pragma: no cover - needs the camera
            from ..camera.uvc import CameraSettings, UvcCamera
            c = self.cfg.camera
            self.cam = UvcCamera(int(c.get("index", 0)), int(c["width"]), int(c["height"]))
            self.cam.configure(CameraSettings(float(c.get("exposure_ms", 20))))
        return self.cam

    # ---- motion and lights ----------------------------------------------------------------------------------
    def home(self) -> None:
        with self.lock:
            self._busy_refuse()
            self._gantry().home()

    def move(self, pose: dict) -> None:
        with self.lock:
            self._busy_refuse()
            g = self._gantry()
            g.move({k: float(v) for k, v in pose.items() if k in g.axes})

    def light(self, name: str, on: bool) -> None:
        with self.lock:
            self._busy_refuse()
            if not isinstance(on, bool):
                raise ValueError("'on' must be true or false")
            self._gantry().light(name, on)

    def reference(self, axis: str | None = None) -> dict:
        """Send axes back to their home switch (measuring the drift first where the controller can) and return."""
        with self.lock:
            self._busy_refuse()
            g = self._gantry()
            keys = [axis] if axis else [k for k in g.axes if k in g.homed and k in g.slip]
            if not keys:
                raise Refused("nothing to check: home the axes first" if g.slip else "slip.mode is off in machine.yaml")
            measure = g.dialect["wake"] is None                    # grblHAL: the status report carries the switch pins
            return {"checks": [g.check(k, measure=measure) for k in keys]}

    def set_sim_slip(self, creep_pct: float = 0.0, lost_deg: float = 0.0) -> dict:
        """Simulator only: make the virtual belts creep (percent of travel) and/or lose steps on the next table move."""
        with self.lock:
            self._busy_refuse()
            g = self._gantry()
            if self.mode != "sim":
                raise Refused("slip can only be injected into the simulated machine")
            creep_pct, lost_deg = float(creep_pct), float(lost_deg)
            if not (0 <= creep_pct <= 1 and abs(lost_deg) <= 2):
                raise ValueError("creep_pct must be 0 to 1, lost_deg within 2")
            t = g.nc.t
            t.creep = {a.fluidnc_axis: creep_pct / 100.0 for a in g.axes.values()}
            if lost_deg:
                t.jump[g.axes["M3"].fluidnc_axis] = lost_deg
            self.sim_slip = {"creep_pct": creep_pct, "lost_deg": lost_deg}
            return self.sim_slip

    def stop(self) -> None:
        """Always accepted: flag the running job, then hold and reset the controller (re-home needed)."""
        self.stop_flag.set()
        g = self.g
        if g is None:
            return
        g.stop()                 # hold + reset first: realtime bytes, no lock and no reply to wait for
        if self.lock.acquire(timeout=5):      # then the lamp, once the capture thread has let go of the controller
            try:
                errs = g.all_lights_off()
            finally:
                self.lock.release()
            if errs:
                self.last_error = "LAMP MAY STILL BE ON: " + "; ".join(errs)
        else:                                  # the capture's own cleanup switches every light off as it ends
            self.last_error = "stopped; the capture is still releasing the controller and will switch the lamp off"

    def twin(self, pose: dict) -> dict:
        """Physics twin: simulate the move from where the machine is to `pose`. Touches no hardware."""
        from ..twin import AXES
        try:
            tw = self._twin_model()
        except RuntimeError as e:
            return {"available": False, "reason": str(e)}
        start = {**self.cfg.default_pose(), **(self.g.position if self.g else {})}
        target = {**start, **{k: float(v) for k, v in pose.items() if k in AXES}}
        for k in AXES:
            a = self.cfg.axes[k]
            if not a.min_deg <= target[k] <= a.max_deg:
                raise ValueError(f"{k} = {target[k]} is outside its travel ({a.min_deg} to {a.max_deg})")
        r = tw.simulate(start, target)
        moving = [k for k in AXES if abs(target[k] - start[k]) > 1e-9]
        step = max(1, -(-len(r.t) // 400))                           # at most 400 points per curve
        params = tw.parameters()
        return {"available": True, "from": start, "to": target, "moving": moving, "metrics": r.metrics,
                "t": [round(float(x), 3) for x in r.t[::step]],
                "lag_deg": {k: [round(float(x), 5) for x in (r.actual[k] - r.commanded[k])[::step]] for k in moving},
                "actual_deg": {k: [round(float(x), 3) for x in r.actual[k][::step]] for k in moving},
                "assumed": [p["name"] for p in params if p["assumed"]], "parameters": len(params),
                "note": "Simulation, not a measurement. Not yet compared with the machine."}

    def _twin_model(self):
        from ..twin import Twin
        tw = self._twin = getattr(self, "_twin", None) or Twin(self.cfg)
        return tw

    def twin_plan_state(self) -> dict:
        j = self.twin_job
        return {"state": "idle", "done": 0, "of": 0} if j is None else dict(j)

    def twin_plan(self, kind: str, theta: float = 30.0, step: float = 10.0, budget: int = ACTIVE_BUDGET) -> dict:
        """Physics twin: simulate every move of a capture plan, in the background. Touches no hardware; needs no
        connection. Poll twin_plan_state(); the result has the verdict, the summary and keyframes for playback."""
        plan = self.plan(kind, float(theta), float(step), self._budget(budget))   # same plans and limits as a capture
        try:
            tw = self._twin_model()
        except RuntimeError as e:
            return {"state": "idle", "done": 0, "of": 0, "available": False, "reason": str(e)}
        with self.lock:
            if self.twin_job and self.twin_job["state"] == "running":
                raise Refused("a plan simulation is already running: wait for it or stop it")
            job = self.twin_job = {"state": "running", "done": 0, "of": len(plan), "available": True,
                                   "plan": {"kind": kind, "theta": float(theta), "step": float(step)}, "result": None, "error": None}
            self.twin_stop.clear()
        threading.Thread(target=self._twin_plan_run, args=(job, tw, plan), daemon=True).start()
        return dict(job)

    def twin_plan_stop(self) -> dict:
        self.twin_stop.set()
        return self.twin_plan_state()

    def _twin_plan_run(self, job: dict, tw, plan: list[dict]) -> None:
        from ..plans.hemisphere import complete
        from ..twin import AXES, load_params, verdict
        try:
            # What a capture does: every built axis starts on its home switch and gets a value in every pose
            # (`complete`); an axis that is not built yet is not commanded, so it stays flat and unspun.
            rest = self.cfg.default_pose()
            start = {k: (self.cfg.axes[k].home_deg if k in self.cfg.active_axes else rest[k]) for k in AXES}
            poses = [{**{k: rest[k] for k in AXES if k not in self.cfg.active_axes}, **complete(self.cfg, p)} for p in plan]
            r = tw.run_plan(poses, progress=lambda k, n: job.update(done=k), stop=self.twin_stop.is_set, start=start)
            s, params = r["summary"], tw.parameters()
            for key in ("peak_lag_deg", "peak_torque_fraction", "worst_final_error_deg"):   # judge only the axes that are built
                s[key] = {k: v for k, v in s[key].items() if k in self.cfg.active_axes}
            job["result"] = {
                "plan": job["plan"], "summary": s, "margins": load_params()["verdict"],
                "verdict": verdict(s, self.cfg.repeatability_target_deg, load_params()["verdict"]),
                "t": [round(x, 2) for x in r["t"]], "pose": {k: [round(x, 2) for x in r["pose"][k]] for k in AXES},
                "boundaries": [round(x, 2) for x in r["boundaries"]],
                "moves": [{"to": m["to"], "move_s": round(m["move_s"], 3), "lost": m["lost_steps"],
                           "torque": round(max(a["peak_torque_fraction"] for k, a in m["axes"].items() if k in self.cfg.active_axes), 4),
                           "lag_deg": round(max(a["peak_lag_deg"] for k, a in m["axes"].items() if k in self.cfg.active_axes), 4)}
                          for m in r["moves"]],
                "assumed": [p["name"] for p in params if p["assumed"]], "parameters": len(params),
                "note": "Simulation, not a measurement. Not yet compared with the machine."}
            job["state"] = "stopped" if r["stopped"] else "done"
        except Exception as exc:                            # noqa: BLE001 - shown in the panel; the server keeps serving
            job["error"], job["state"] = str(exc), "error"

    def twin_compare(self, name: str) -> dict:
        """A finished run's recorded move times against the twin's prediction (refused for simulated runs)."""
        from ..twin import compare_with_run
        d = self._run_dir(name)
        if not (d / "manifest.json").is_file():             # adaptive, active: the moves are recorded pass by pass
            return {"available": True, "run": name, "comparable": False,
                    "reason": "this run is several passes, each with its own record of moves, in pass0, pass1 and so on"}
        man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        try:
            tw = self._twin_model()
        except RuntimeError as e:
            return {"available": False, "comparable": False, "reason": str(e)}
        c = compare_with_run(tw, man)
        if len(c.get("rows", [])) > 400:                    # the summary is the answer; the rows are for a chart
            c.pop("rows")
        return {"available": True, "run": name, **c}

    def check(self, pose: dict) -> dict:
        cfg = self.cfg
        p = {**cfg.default_pose(), **(self.g.position if self.g else {}), **{k: float(v) for k, v in pose.items()}}
        b = brdf_coords(cfg, p)
        return {"pose": p, "theta_i": round(b.theta_i, 2), "theta_r": round(b.theta_r, 2), "delta_phi": round(b.delta_phi, 2),
                "measurable": b.measurable, "safe": pose_is_safe(cfg, p), "clearance_mm": round(clearance_mm(cfg, p["M4"]), 1)}

    # ---- capture --------------------------------------------------------------------------------------------
    LIMITS = {"mirror": ("theta", 10.0, 80.0), "inplane": ("step", 5.0, 40.0), "isotropic": ("step", 10.0, 45.0),
              "adaptive": ("step", 7.5, ADAPTIVE_START), "active": ("budget", 48.0, float(ACTIVE_MOST))}

    @staticmethod
    def _budget(value) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            raise ValueError(f"budget must be a whole number of shots, not {value!r}") from None

    def plan(self, kind: str, theta: float, step: float, budget: float = ACTIVE_BUDGET) -> list[dict]:
        if kind in self.LIMITS:
            name, lo, hi = self.LIMITS[kind]
            v = {"theta": theta, "step": step, "budget": budget}[name]
            if not lo <= v <= hi:
                raise ValueError(f"{kind}: {name} must be between {lo:g} and {hi:g} " + ("shots" if name == "budget" else "degrees"))
        if kind == "mirror":
            return inplane.mirror_sweep(theta, span=3.0, step=0.2)
        if kind == "inplane":
            return inplane.grid(self.cfg, step)
        if kind == "isotropic":
            if "M2" not in self.cfg.active_axes:
                raise Refused("isotropic needs the tilt axis (stage 08)")
            return hemisphere.isotropic(self.cfg, step)
        if kind == "adaptive":                             # the first pass only: the later ones depend on what it measures
            if "M2" not in self.cfg.active_axes:
                raise Refused("adaptive needs the tilt axis (stage 08)")
            from ..plans import adaptive
            return [pose for _, pose in adaptive.poses_for(self.cfg, adaptive.grid(ADAPTIVE_START))]
        if kind == "active":                               # the 32 fixed directions only: the networks choose the rest
            if "M2" not in self.cfg.active_axes:
                raise Refused("active needs the tilt axis (stage 08)")
            from ..passport import planner
            return [pose for _, pose in planner.seed_plan(planner.candidates(self.cfg))]
        raise Refused(f"unknown plan {kind!r}: choose one of {', '.join(PLANS)}")

    def run(self, kind: str, theta: float = 30.0, step: float = 10.0, budget: int = ACTIVE_BUDGET) -> Job:
        budget = self._budget(budget)
        with self.lock:
            self._busy_refuse()
            g = self._gantry()
            missing = [k for k in g.axes if k not in g.homed]
            if missing:
                raise Refused(f"home first: {', '.join(missing)} not homed")
            plan = self.plan(kind, float(theta), float(step), budget)
            value = theta if kind == "mirror" else budget if kind == "active" else step
            name = time.strftime("%Y%m%d-%H%M%S") + f"_{kind}_{value:g}"
            self.job = Job(name, kind, total=len(plan) + 2)        # + reference shots before and after
            self.stop_flag.clear()
            if kind == "adaptive":
                self.job.note = f"pass 1: {len(plan)} shots every {ADAPTIVE_START:g}°"
            if kind == "active":
                self.job.note = f"round 1: {len(plan)} fixed directions"
        threading.Thread(target=self._run, args=(self.job, plan, float(budget if kind == "active" else step)), daemon=True).start()
        return self.job

    def _run(self, job: Job, plan: list[dict], step: float = 0.0) -> None:
        from ..imageio import save_image, write_png
        from ..station import run_plan
        from ..verify import curve, verify
        app = self

        class Counting:                                       # progress and STOP between shots
            def __init__(self, cam):
                self.cam = cam

            def grab(self):
                if app.stop_flag.is_set():
                    raise SafetyInterrupt("STOP pressed in the app")
                img = self.cam.grab()
                job.done += 1
                return img

            def __getattr__(self, k):
                return getattr(self.cam, k)
        try:
            with self.lock:
                cal = load_calibration(self.cal_path)
                cam = self._camera()
                sim = self.mode == "sim"
                if job.plan in ("adaptive", "active"):
                    several = self._run_adaptive if job.plan == "adaptive" else self._run_active
                    job.result = several(job, Counting(cam), cal, sim, step)
                    job.status = "finished"
                    return
                out = run_plan(self.g, Counting(cam), plan, self.data / job.name, write_png if sim else save_image, job.name,
                               light="white", cal=cal, reference=True, warmup_s=0.0 if sim else None,
                               sleep=(lambda s: None) if sim else time.sleep, exposure_ms=float(self.cfg.camera.get("exposure_ms", 20)),
                               stopped=lambda: "STOP pressed in the app" if app.stop_flag.is_set() else None)
            rep = verify(out, self.cfg, cal=cal)
            curve(out, self.cfg, cal=cal)
            job.result = {k: rep.get(k) for k in ("result", "problems", "notes", "mirror_peak_error_deg", "lamp_drift_pct", "shots")}
            job.status = "finished"
        except SafetyInterrupt as exc:
            job.status, job.error = "aborted", str(exc)
        except Exception as exc:                           # recorded in the run's manifest too
            if self.stop_flag.is_set():                    # STOP reset the controller mid-move: that is an abort
                job.status, job.error = "aborted", "STOP pressed in the app"
            else:
                job.status, job.error = "error", str(exc)
                self.last_error = str(exc)

    def _run_adaptive(self, job: Job, cam, cal, sim: bool, finest: float) -> dict:
        """The adaptive passes (plans/adaptive.py) as one job: the total grows as each pass is decided. Called with the
        lock held. The verdict is the worst of the passes' `verify`."""
        from ..imageio import save_image, write_png
        from ..plans import adaptive

        def on_pass(k: int, step: float, shots: int) -> None:
            if k:
                job.total += shots + 2                     # each pass has its own reference shot before and after
            job.note = f"pass {k + 1}: {shots} shots every {step:g}°"
        out = self.data / job.name
        info = adaptive.capture(self.cfg, self.g, cam, out, write_png if sim else save_image, cal, start=ADAPTIVE_START,
                                finest=finest, warmup_s=0.0 if sim else None, simulated=sim,
                                exposure_ms=float(self.cfg.camera.get("exposure_ms", 20)),
                                sleep=(lambda s: None) if sim else time.sleep, on_pass=on_pass,
                                stopped=lambda: "STOP pressed in the app" if self.stop_flag.is_set() else None)
        job.note = None
        return {**self._passes_verdict(out, info, cal), "passes": [{"step": p["step"], "shots": p["shots"]} for p in info["passes"]],
                "full_grid_step": info["full_grid_step"], "full_grid_shots": info["full_grid_shots"]}

    def _run_active(self, job: Job, cam, cal, sim: bool, budget: float) -> dict:
        """The active rounds (plans/active.py) as one job: 32 fixed directions, then 16 at a time where five small
        networks, trained on the shots so far, disagree most. Called with the lock held."""
        from ..imageio import save_image, write_png
        from ..plans import active

        def on_pass(k: int, _round: int, shots: int) -> None:
            if k:
                job.total += shots + 2
                job.note = f"round {k + 1}: {shots} directions the networks chose"
        out = self.data / job.name
        info = active.capture(self.cfg, self.g, cam, out, write_png if sim else save_image, cal, budget=int(budget),
                              warmup_s=0.0 if sim else None, simulated=sim, exposure_ms=float(self.cfg.camera.get("exposure_ms", 20)),
                              sleep=(lambda s: None) if sim else time.sleep, on_pass=on_pass,
                              stopped=lambda: "STOP pressed in the app" if self.stop_flag.is_set() else None)
        job.note = None
        return {**self._passes_verdict(out, info, cal), "budget": int(budget), "stopped_by": info["stopped_by"],
                "rounds": [{"shots": p["shots"], "mean_spread": p["mean_spread"]} for p in info["passes"]]}

    def _passes_verdict(self, out: Path, info: dict, cal) -> dict:
        """What a run of several passes reports: the worst `verify` of its passes, their problems and notes."""
        from ..verify import verify
        reps = [verify(out / p["folder"], self.cfg, cal=cal) for p in info["passes"]]
        order = {"PASS": 0, "WARN": 1, "FAIL": 2}
        tag = lambda key: [f"pass {k + 1}: {t}" for k, r in enumerate(reps) for t in (r.get(key) or [])]   # noqa: E731
        drifts = [r["lamp_drift_pct"] for r in reps if r.get("lamp_drift_pct") is not None]
        with open(out / "curve.csv", newline="", encoding="utf-8") as f:
            absolute = any(r.get("brdf_per_sr") for r in csv.DictReader(f))
        notes = tag("notes")
        if not absolute:
            notes = [n for n in notes if "white reference" not in n]       # said once below, not once per pass
            notes.insert(0, "no white reference: the passes were decided from the raw signal, not the BRDF, so even a matte "
                            "surface gets extra poses. Run `opengonio capture white`, then `opengonio calibrate white <folder>`, first")
        return {"result": max((r.get("result") for r in reps), key=lambda v: order.get(v, 3)), "problems": tag("problems"),
                "notes": notes, "absolute": absolute, "mirror_peak_error_deg": None, "lamp_drift_pct": max(drifts, key=abs) if drifts else None,
                "shots": info["shots"], "no_value": info["no_value"]}

    @staticmethod
    def _manifest(d: Path) -> dict | None:
        """What the app needs of a run's record: manifest.json, or for an adaptive or active run (passes in
        sub-folders, no manifest of its own) the same keys from adaptive.json or active.json and the first pass."""
        try:
            if (d / "manifest.json").is_file():
                return json.loads((d / "manifest.json").read_text(encoding="utf-8"))
            several = next((d / n for n in ("adaptive.json", "active.json") if (d / n).is_file()), None)
            if several:
                info = json.loads(several.read_text(encoding="utf-8"))
                first = d / "pass0" / "manifest.json"
                cam = json.loads(first.read_text(encoding="utf-8")).get("camera") if first.is_file() else None
                if not cam and info.get("simulated"):
                    cam = {"device": "sim:"}
                return {"status": info.get("status", "finished"), "shots": [None] * int(info.get("shots", 0)), "camera": cam or {}}
        except (OSError, ValueError):
            pass
        return None

    # ---- reading ---------------------------------------------------------------------------------------------
    def frame_png(self) -> bytes:
        from ..imageio import encode_png
        with self.lock:
            self._busy_refuse()
            cam = self._camera()
            if cam is None:
                raise Refused("not connected")
            return encode_png(cam.grab())

    def spectral(self) -> dict:
        """One AS7341 reading (raw counts, 8 bands + clear + NIR) at the current pose. The simulator answers from its
        material model; on the machine the sensor sits on the button hub, which the app doesn't open yet."""
        with self.lock:
            self._busy_refuse()
            if self.mode == "disconnected":
                raise Refused("not connected")
            if self.mode != "sim":
                raise Refused("the spectral sensor (AS7341, stage 10) reads through the button hub, which this app "
                              "doesn't open yet: it arrives with the hub in the app")
            counts = self.cam.spectral()
            self.spectral_last = {"channels": list(SPECTRAL_CHANNELS), "counts": counts, "simulated": True,
                                  "pose": dict(self._gantry().position), "time": time.time()}
            return self.spectral_last

    def devices(self) -> list[dict]:
        """What the app talks to, and how: simulated, connected, offline, or not built yet (stage in `stage`).
        Status words are for people; nothing here claims a part works before it has been built and tested."""
        sim, hw = self.mode == "sim", self.mode == "hardware"
        cam = self.cfg.camera
        white = next((spec for n, spec in self.cfg.lights.items() if n == "white"), {})
        phase = self.cfg.installed_phase
        return [
            {"id": "motion", "name": "Motion board", "part": "BTT SKR Pico · grblHAL · USB-C", "stage": 2,
             "status": "simulated" if sim else "connected" if hw else "offline",
             "detail": "4 × TMC2209, firmware simulated" if sim else "untested: no machine built yet" if hw else "connect to start"},
            {"id": "camera", "name": "Measuring camera", "part": f"Arducam IMX477 · {cam['width']} × {cam['height']}", "stage": 6,
             "status": "simulated" if sim else ("connected" if self.cam is not None else "standby") if hw else "offline",
             "detail": "64 × 48 px stand-in" if sim else "opens on the first frame" if hw else ""},
            {"id": "lamp", "name": "White lamp", "part": "3000 K COB · CRI 97", "stage": int(white.get("phase", 6)),
             "status": "simulated" if sim else "connected" if hw else "offline",
             "detail": f"warm-up {white.get('warmup_s', 60)} s" if white else ""},
            {"id": "spectral", "name": "Spectral sensor", "part": "AS7341 · 10 channels", "stage": 10,
             "status": "simulated" if sim else "not_built" if phase < 10 else "not_in_app",
             "detail": "read on demand" if sim else f"built in stage 10 (installed: {phase:02d})" if phase < 10 else "on the button hub"},
            {"id": "hub", "name": "Button hub", "part": "ESP32-S3 · MicroPython", "stage": 2,
             "status": "not_in_app", "detail": "buttons, display and sensors: used by `opengonio station`"},
        ]

    def runs(self) -> list[dict]:
        out = []
        if self.data.is_dir():
            for d in sorted(self.data.iterdir(), reverse=True):
                man = self._manifest(d) if d.is_dir() else None
                if man is not None:
                    device = str((man.get("camera") or {}).get("device", ""))
                    out.append({"name": d.name, "status": man.get("status"), "shots": len(man.get("shots", [])),
                                "curve": (d / "curve.csv").is_file(), "simulated": device.startswith("sim:")})
        return out[:50]

    def curve(self, name: str) -> dict:
        d = (self.data / name).resolve()
        if self.data.resolve() not in d.parents or not (d / "curve.csv").is_file():
            raise Refused(f"no curve for {name!r}")
        with open(d / "curve.csv", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        keys = ("M4", "M3", "M2", "M1", "theta_i", "theta_r", "delta_phi", "centre_mean", "linear_mean", "brdf_per_sr", "valid")
        man = self._manifest(d) or {}
        simulated = str((man.get("camera") or {}).get("device", "")).startswith("sim:")
        return {"run": name, "simulated": simulated, "rows": [{k: r.get(k) for k in keys} for r in rows]}

    def _run_dir(self, name: str) -> Path:
        d = (self.data / name).resolve()
        if self.data.resolve() not in d.parents or self._manifest(d) is None:
            raise Refused(f"no run {name!r}")
        return d

    @staticmethod
    def _photo_files(d: Path) -> list[Path]:
        """The run's photos in capture order (active and adaptive runs keep each pass in its own folder)."""
        return sorted(f for pattern in ("img_*.*", "pass*/img_*.*") for f in d.glob(pattern)
                      if f.suffix.lower() in (".png", ".jpg", ".jpeg"))[:PHOTOS_MOST]

    def photo(self, name: str, file: str, size: int = 0) -> tuple[bytes, str]:
        """One photo of the run with its media type: as it is on disk, or, with `size`, no larger than `size` px on its
        long side (whole blocks of pixels averaged, sent as PNG; a photo that already fits is sent as it is).
        Only a file the photo check lists is sent: the name is looked up in that list, never joined to a path."""
        if size and not PREVIEW[0] <= size <= PREVIEW[1]:
            raise Refused(f"preview size {size} px: choose {PREVIEW[0]} to {PREVIEW[1]}")
        d = self._run_dir(name)
        for f in self._photo_files(d):
            if f.relative_to(d).as_posix() == file and f.is_file() and d in f.resolve().parents:
                break
        else:
            raise Refused(f"no photo {file!r} in run {name!r}")
        kind = "image/png" if f.suffix.lower() == ".png" else "image/jpeg"
        if not size:
            return f.read_bytes(), kind
        key = (str(f), f.stat().st_mtime_ns, size)
        if key in self._previews:
            return self._previews[key], "image/png"
        import numpy as np
        from .. import imageio
        img = imageio.default_reader()(f)
        if img is None or not imageio.decoded(img) or max(img.shape[:2]) <= size:
            return f.read_bytes(), kind
        k = -(-max(img.shape[:2]) // size)                                      # block edge: the smallest that fits
        h, w = img.shape[0] // k * k, img.shape[1] // k * k
        small = img[:h, :w].reshape((h // k, k, w // k, k) + img.shape[2:]).mean(axis=(1, 3))
        body = imageio.encode_png(np.clip(small + 0.5, 0, 255).astype(np.uint8))
        while len(self._previews) >= PREVIEWS_KEPT:
            self._previews.pop(next(iter(self._previews)))
        self._previews[key] = body
        return body, "image/png"

    def run_photos(self, name: str) -> dict:
        """Every photo of the run looked at (opengonio.vision): is there a highlight, how wide, is it clipped."""
        from .. import imageio, vision
        d = self._run_dir(name)
        files = self._photo_files(d)
        key = (str(d), len(files), max((f.stat().st_mtime_ns for f in files), default=0))
        if self._photos and self._photos[0] == key:
            return self._photos[1]
        read, rows = imageio.default_reader(), []
        for f in files:
            img = read(f)
            if img is None or not imageio.decoded(img):
                rows.append({"name": f.relative_to(d).as_posix(), "found": False, "peak": 0, "clipped_percent": 0.0, "width_px": None, "unreadable": True})
                continue
            h = vision.highlight(img)
            rows.append({"name": f.relative_to(d).as_posix(), "found": h["found"], "peak": h["peak"], "clipped_percent": h["clipped_percent"], "width_px": h["width_px"],
                         "x": h["x"], "y": h["y"], "w": int(img.shape[1]), "h": int(img.shape[0])})
        clipped = [r["name"] for r in rows if r["clipped_percent"] > 0.5]
        bad = [r["name"] for r in rows if r.get("unreadable")]
        some = lambda names: ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")   # noqa: E731
        if not rows:
            say = "This run has no photos."
        elif bad:
            say = f"{len(bad)} photo{'s' if len(bad) > 1 else ''} cannot be read: {some(bad)}."
        elif clipped:
            say = (f"{len(clipped)} of {len(rows)} photos are clipped ({some(clipped)}): the brightest part is at the top of the "
                   "scale, so the brightness read there is too low. Shorten the exposure and capture again.")
        else:
            say = f"No photo is clipped. {sum(r['found'] for r in rows)} of {len(rows)} show a highlight."
        out = {"run": name, "photos": len(rows), "with_highlight": sum(r["found"] for r in rows), "clipped": len(clipped),
               "verdict": "check" if (clipped or bad) else "ok", "say": say, "backend": "opencv" if vision.available() else "numpy", "rows": rows}
        self._photos = (key, out)
        return out

    def run_material(self, name: str) -> dict:
        """The run's material for graphics: its fit, or why there is none (and, for a simulated run, the true one)."""
        from ..render.material import SIM_TRUTH, Material
        d = self._run_dir(name)
        man = self._manifest(d)
        device = str((man.get("camera") or {}).get("device", ""))
        sim = device.split(":", 1)[1] if device.startswith("sim:") else None
        out = {"run": name, "simulated": sim is not None}
        if (d / "fit.json").is_file():
            fj = json.loads((d / "fit.json").read_text(encoding="utf-8"))
            m = Material.from_fit(d / "fit.json")
            return {**out, "kind": "fit", "material": m.to_dict(), "rms_pct_of_peak": fj.get("rms_pct_of_peak"),
                    "holdout": fj.get("holdout"), "rows": fj.get("rows")}
        absolute = False
        if (d / "curve.csv").is_file():
            with open(d / "curve.csv", newline="", encoding="utf-8") as f:
                absolute = any(r.get("brdf_per_sr") for r in csv.DictReader(f))
        mirror = name.split("_")[1:2] == ["mirror"]
        if absolute and not mirror:
            return {**out, "kind": "fittable", "why": "absolute BRDF values: press Fit"}
        why = ("a mirror sweep checks angles; fit a material from an in-plane or isotropic run" if mirror else
               "relative values only (no white reference): run `opengonio capture white` + `calibrate white`, then capture again")
        res = {**out, "kind": "none", "why": why}
        if sim in SIM_TRUTH:
            res["preview"] = Material.sim(sim).to_dict()
        return res

    def fit_material(self, name: str) -> dict:
        from ..fit import fit_run
        d = self._run_dir(name)
        with self.lock:
            self._busy_refuse()
            fit_run(d)
        return self.run_material(name)

    def run_passport(self, name: str) -> dict:
        """The run's material passport (passport/passport.py) if it has one; if not, whether one can be made and why not."""
        from ..passport import ensemble
        d = self._run_dir(name)
        device = str((self._manifest(d).get("camera") or {}).get("device", ""))
        out = {"run": name, "simulated": device.startswith("sim:"), "passport": None, "rows": 0, "can_make": False, "why": None}
        try:
            out["rows"] = int(len(ensemble.read_rows(d)[0]))
            out["can_make"] = True
        except (OSError, ValueError) as exc:
            out["rows"], out["why"] = getattr(exc, "rows", 0), str(exc)
        f = d / "passport" / "passport.json"
        if f.is_file():
            try:
                out["passport"] = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                out["why"] = "the saved passport cannot be read; make it again"
        return out

    def make_passport(self, name: str) -> dict:
        """Train the five small networks on the run and write its passport. Seconds of arithmetic that touch no
        hardware: the machine lock stays free, so a move, a light and STOP answer meanwhile. One at a time."""
        from ..passport import passport
        d = self._run_dir(name)
        self._busy_refuse()                                 # a running capture is still writing its rows
        if not self.passport_lock.acquire(blocking=False):
            raise Refused("a passport is already being made: wait for it")
        try:
            passport.make(d, self.cfg)
        finally:
            self.passport_lock.release()
        return self.run_passport(name)

    def glb(self, name: str, shape: str = "ball") -> bytes:
        """The run's material on a shader ball or sphere as .glb (Blender, Unity, Unreal, three.js)."""
        from ..render.gltf import glb_bytes
        from ..render.material import Material
        from ..render.mesh import shader_ball, uv_sphere
        m = self.run_material(name)
        src = m.get("material") or m.get("preview")
        if not src:
            raise Refused(f"no material for {name!r}: {m.get('why', 'fit it first')}")
        mat = Material(src["name"], tuple(src["base_color"]), src["roughness"], src["metallic"], src["source"], src["notes"])
        mesh = uv_sphere(25) if shape == "sphere" else shader_ball()
        return glb_bytes(mesh, mat, extras={"opengonio": {"run": name, "simulated": m["simulated"], "kind": m["kind"]}})

    def download(self, name: str) -> bytes:
        """One run folder as a zip (manifest, images, curve.csv, checks): the data for the phone or another computer."""
        d = self._run_dir(name)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(d.rglob("*")):
                if f.is_file():
                    z.write(f, f"{name}/{f.relative_to(d).as_posix()}")
        return buf.getvalue()

    def state(self) -> dict:
        g, cfg = self.g, self.cfg
        lights = []
        for n, spec in cfg.lights.items():
            why = spec.get("blocked") or BLOCKED_LIGHTS.get(n)
            lights.append({"name": n, "installed": n in cfg.active_lights, "blocked": why, "on": bool(g and g.light_state.get(n))})
        axes = {k: {"min": a.min_deg, "max": a.max_deg, "home": a.home_deg, "stage": a.phase, "installed": k in cfg.active_axes,
                    "homed": bool(g and k in g.homed)} for k, a in cfg.axes.items()}
        s = {"version": __version__, "mode": self.mode, "material": self.material, "installed_phase": cfg.installed_phase,
             "materials": list(MATERIALS), "plans": list(PLANS), "axes": axes, "lights": lights,
             "position": dict(g.position) if g else {}, "last_error": self.last_error,
             "job": self.job.__dict__ if self.job else None, "data_dir": str(self.data),
             "devices": self.devices(), "spectral": self.spectral_last,
             "trust": g.trust() if g else {},
             "slip": {"mode": g.slip_cfg.mode if g else None, "sim": self.sim_slip if self.mode == "sim" else None,
                      "measures": bool(g and g.dialect["wake"] is None)},
             "camera": {"exposure_ms": float(cfg.camera.get("exposure_ms", 20)), "width": cfg.camera["width"], "height": cfg.camera["height"]}}
        if g and all(k in g.position and k in g.homed for k in g.axes):     # angles only from a trusted (homed) pose
            s["angles"] = self.check({})
        return s


PAIR_COOKIE = "og_pair"
MAX_BODY = 1 << 20                              # largest request body read (1 MiB); the app's own requests are < 1 kB
# Sent with every response. Scripts only from this server (no inline script, no eval); the page cannot be framed
# (clickjacking a "Move" or "Lamp on"); nothing is sent to other sites; no camera, microphone or location for the page.
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                               "img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; "
                               "form-action 'self'; frame-ancestors 'none'",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), usb=(), serial=()",
}
NOT_PAIRED = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>OpenGonio: pair this device</title><body style="font:18px system-ui;background:#0c0b0a;color:#efe9df;padding:2rem;max-width:32rem">
<h1 style="font-weight:500">Pair this device</h1><p>On the computer running OpenGonio, open <b>Phone</b> in the app's top bar and scan
the QR code with this device's camera. Only paired devices can see or control the machine.</p>"""


class Handler(SimpleHTTPRequestHandler):
    app: App
    token: str | None = None                  # set by serve(..., lan=True): the pairing code
    lan_host: str | None = None               # this computer's Wi-Fi address, the only other Host accepted

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(STATIC), **kw)

    def log_message(self, fmt, *args):          # quiet: the terminal is for errors
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
        super().end_headers()

    def _local_host(self) -> bool:
        port = self.server.server_address[1]
        return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}")

    def _host_ok(self) -> bool:
        """Only this computer's own names (and, with --lan, its Wi-Fi address): a DNS-rebinding page arrives under
        another Host and is refused."""
        return self._local_host() or (self.token is not None and self.headers.get("Host", "") ==
                                      f"{self.lan_host}:{self.server.server_address[1]}")

    def _local_client(self) -> bool:
        return self._local_host() and self.client_address[0] in ("127.0.0.1", "::1")

    def _paired(self) -> bool:
        """This computer, or a device that holds the pairing cookie (LAN mode)."""
        if self.token is None or self._local_client():
            return True
        for part in self.headers.get("Cookie", "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == PAIR_COOKIE and hmac.compare_digest(v, self.token):
                return True
        return False

    def _send(self, body: bytes, ctype: str, code: int = 200, headers: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def pairing(self) -> dict:
        """The address phones open (LAN mode), with its QR code as an SVG data URI when segno is installed."""
        if self.token is None:
            return {"lan": False, "hint": "Start the app with  opengonio app --lan  to pair phones on this Wi-Fi."}
        url = f"http://{self.lan_host}:{self.server.server_address[1]}/?pair={self.token}"
        try:
            import segno
            svg = segno.make(url, error="m").svg_data_uri(scale=5, dark="#0c0b0a", light="#efe9df", border=2)
        except ImportError:
            svg = None
        return {"lan": True, "url": url, "svg": svg}

    def _json(self, obj, code: int = 200) -> None:
        body = json.dumps(obj, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n < 0 or n > MAX_BODY:
            raise ValueError("request body too large")
        if not n:
            return {}
        data = json.loads(self.rfile.read(n) or b"{}")
        if not isinstance(data, dict):
            raise ValueError("JSON object expected")
        return data

    def do_GET(self):
        if not self._host_ok():
            return self._json({"error": "unknown host refused"}, HTTPStatus.FORBIDDEN)
        u = urlparse(self.path)
        extra = {}
        code = parse_qs(u.query).get("pair", [""])[0]
        if self.token is not None and code and hmac.compare_digest(code, self.token):
            extra["Set-Cookie"] = f"{PAIR_COOKIE}={self.token}; Path=/; Max-Age=2592000; HttpOnly; SameSite=Strict"
        elif not self._paired():
            if u.path.startswith("/api/"):
                return self._json({"error": "not paired: scan the QR code under Phone in the app on the computer",
                                   "kind": "pairing"}, HTTPStatus.UNAUTHORIZED)
            return self._send(NOT_PAIRED.encode(), "text/html; charset=utf-8", HTTPStatus.UNAUTHORIZED)
        if u.path == "/api/pairing":
            if not self._local_client():
                return self._json({"error": "pairing is shown on the computer only"}, HTTPStatus.FORBIDDEN)
            return self._json(self.pairing())
        if u.path == "/api/download":
            try:
                name = parse_qs(u.query).get("run", [""])[0]
                body = self.app.download(name)
            except Refused as exc:
                return self._json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
            return self._send(body, "application/zip", headers={"Content-Disposition": f'attachment; filename="{name}.zip"'})
        if u.path == "/api/photo":
            try:
                q = parse_qs(u.query)
                size = q.get("size", ["0"])[0]
                if not size.isdigit():
                    raise Refused("preview size must be a number of pixels")
                body, kind = self.app.photo(q.get("run", [""])[0], q.get("name", [""])[0], int(size))
            except Refused as exc:
                return self._json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
            return self._send(body, kind, headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"})
        if u.path == "/api/glb":
            try:
                name = parse_qs(u.query).get("run", [""])[0]
                body = self.app.glb(name)
            except Refused as exc:
                return self._json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
            return self._send(body, "model/gltf-binary", headers={"Content-Disposition": f'attachment; filename="{name}_material.glb"'})
        if u.path == "/manifest.webmanifest" and self.token is not None:     # the installed phone app re-pairs on launch
            m = json.loads((STATIC / "manifest.webmanifest").read_text(encoding="utf-8"))
            m["start_url"] = f"./?pair={self.token}"
            return self._send(json.dumps(m).encode(), "application/manifest+json", headers=extra)
        if u.path == "/api/frame.png":
            try:
                png = self.app.frame_png()
            except (Refused, GantryError) as exc:
                return self._json({"error": str(exc)}, HTTPStatus.CONFLICT)
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(png)))
            self.end_headers()
            self.wfile.write(png)
            return
        if u.path.startswith("/api/"):
            return self._json(*reversed(respond(self.app, "GET", u.path, u.query, {})))
        if extra:                                            # pairing visit: set the cookie on the page itself
            self._extra = extra
        return super().do_GET()

    def send_response(self, code, message=None):
        super().send_response(code, message)
        for k, v in getattr(self, "_extra", {}).items():
            self.send_header(k, v)
        self._extra = {}

    def do_POST(self):
        u = urlparse(self.path)
        if not self._host_ok():
            return self._json({"error": "unknown host refused"}, HTTPStatus.FORBIDDEN)
        if self.headers.get("Origin") and urlparse(self.headers["Origin"]).netloc != self.headers.get("Host"):
            return self._json({"error": "cross-origin request refused"}, HTTPStatus.FORBIDDEN)   # another site can't drive the machine
        if not self._paired():
            return self._json({"error": "not paired: scan the QR code under Phone in the app on the computer",
                               "kind": "pairing"}, HTTPStatus.UNAUTHORIZED)
        try:
            b = self._body()
        except ValueError as exc:
            return self._json({"error": f"bad request: {exc}"}, HTTPStatus.BAD_REQUEST)
        self._json(*reversed(respond(self.app, "POST", u.path, u.query, b)))


def call(app: App, fn, post: bool) -> tuple[int, dict]:
    """Run one endpoint function; Refused, machine and request errors become (status, {error, kind})."""
    try:
        out = fn() or {"ok": True}
        if post:
            app.last_error = None                  # a successful action clears the old error
        return HTTPStatus.OK, out
    except Refused as exc:
        return HTTPStatus.CONFLICT, {"error": str(exc), "kind": "refused"}
    except GantryError as exc:                    # unsafe, not homed, controller refused: the message says what to do
        app.last_error = str(exc)
        return HTTPStatus.CONFLICT, {"error": str(exc), "kind": "machine"}
    except (ValueError, KeyError, TypeError) as exc:
        return HTTPStatus.BAD_REQUEST, {"error": f"bad request: {exc}", "kind": "request"}
    except Exception as exc:                      # pragma: no cover - unexpected: show it, keep serving
        traceback.print_exc()
        app.last_error = str(exc)
        return HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc), "kind": "internal"}


def respond(app: App, method: str, path: str, query: str, b: dict) -> tuple[int, dict]:
    """The JSON endpoints, shared by the local server and the in-browser demo (docs/app runs this file in Pyodide)."""
    a = app
    if method == "GET":
        routes = {
            "/api/state": a.state,
            "/api/runs": lambda: {"runs": a.runs()},
            "/api/curve": lambda: a.curve(parse_qs(query).get("run", [""])[0]),
            "/api/material": lambda: a.run_material(parse_qs(query).get("run", [""])[0]),
            "/api/photos": lambda: a.run_photos(parse_qs(query).get("run", [""])[0]),
            "/api/passport": lambda: a.run_passport(parse_qs(query).get("run", [""])[0]),
            "/api/twin/plan": a.twin_plan_state,
            "/api/twin/compare": lambda: a.twin_compare(parse_qs(query).get("run", [""])[0]),
        }
    else:
        routes = {
            "/api/connect": lambda: a.connect(b.get("mode", "sim"), b.get("material")),
            "/api/disconnect": a.disconnect,
            "/api/home": a.home,
            "/api/stop": a.stop,
            "/api/move": lambda: a.move(b["pose"]),
            "/api/check": lambda: a.check(b.get("pose", {})),
            "/api/twin": lambda: a.twin(b.get("pose", {})),
            "/api/twin/plan": lambda: a.twin_plan(b.get("plan", "mirror"), b.get("theta", 30), b.get("step", 10), b.get("budget", ACTIVE_BUDGET)),
            "/api/twin/plan/stop": a.twin_plan_stop,
            "/api/light": lambda: a.light(b["name"], b["on"]),
            "/api/spectral": a.spectral,
            "/api/reference": lambda: a.reference(b.get("axis")),
            "/api/simslip": lambda: a.set_sim_slip(b.get("creep_pct", 0), b.get("lost_deg", 0)),
            "/api/fit": lambda: a.fit_material(b["run"]),
            "/api/passport": lambda: a.make_passport(b["run"]),
            "/api/run": lambda: {"job": a.run(b.get("plan", "mirror"), b.get("theta", 30), b.get("step", 10), b.get("budget", ACTIVE_BUDGET)).__dict__},
        }
    fn = routes.get(path)
    if fn is None:
        return HTTPStatus.NOT_FOUND, {"error": "not found"}
    return call(a, fn, method == "POST")


def lan_address() -> str:
    """This computer's address on the local network (the interface a packet to the internet would leave by; nothing is sent)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def serve(app: App, host: str = "127.0.0.1", port: int = 8747, lan: bool = False, lan_host: str | None = None,
          token: str | None = None) -> ThreadingHTTPServer:
    """lan=True: listen on every interface and require pairing (token) for any device other than this computer."""
    attrs = {"app": app}
    if lan:
        attrs.update(token=token or secrets.token_urlsafe(12), lan_host=lan_host or lan_address())
        host = "0.0.0.0"
    handler = type("BoundHandler", (Handler,), attrs)
    return ThreadingHTTPServer((host, port), handler)


def main(cfg: Machine, sim: str | None, port: int, data: str, window: bool, open_browser: bool, cal: str,
         lan: bool = False) -> int:
    app = App(cfg, Path(data), cal)
    if sim:
        app.connect("sim", sim)
    srv = serve(app, port=port, lan=lan)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"OpenGonio app on {url}  ({'simulated ' + sim if sim else 'not connected'}; Ctrl+C to quit)")
    if lan:
        h = srv.RequestHandlerClass
        phone = f"http://{h.lan_host}:{srv.server_address[1]}/?pair={h.token}"
        print(f"phones and tablets on this Wi-Fi: open {phone}  (or scan the QR code under Phone in the app)")
        try:
            import segno
            segno.make(phone, error="m").terminal(compact=True)
        except ImportError:
            pass
    try:
        if window:
            try:
                import webview  # pywebview: pip install "opengonio[desktop]"
            except ImportError:
                print("no desktop window (pip install \"opengonio[desktop]\"): opening the browser instead")
            else:  # pragma: no cover - opens a native window
                webview.create_window("OpenGonio", url, width=1360, height=860, min_size=(380, 600), background_color="#0c0b0a")
                webview.start()
                return 0
        if open_browser:
            import webbrowser
            webbrowser.open(url)
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    finally:
        app.disconnect()
        srv.shutdown()
    return 0
