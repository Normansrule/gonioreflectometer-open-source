"""First connection check: `opengonio bringup`.

Read-only. It sends `$I`, `$$` and `?` to the motor board and `PING` to the hub: nothing moves, no lamp and no
output is switched. Each line says what was found and, when it fails, which manual step fixes it.
"""
from __future__ import annotations

import os
import platform
import re
from dataclasses import dataclass
from pathlib import Path

CONTROLLER_VID, HUB_VID, HUB_VERSION = 0x2E8A, 0x303A, 4


def in_wsl(env=None, release: str | None = None) -> bool:
    """Ubuntu inside Windows (WSL): USB devices reach it only through the usbipd bridge."""
    env = os.environ if env is None else env
    return bool(env.get("WSL_DISTRO_NAME")) or "microsoft" in (platform.uname().release if release is None else release).lower()


def attach_hint() -> str:
    if in_wsl():
        return "Windows: `usbipd list`, then `usbipd attach --wsl --busid <busid>` (again after every unplug or reset)"
    return "Check the cable (a charge-only cable carries no data) and try another USB port"


@dataclass
class Check:
    name: str
    ok: bool | None            # None = not checked
    detail: str
    step: str = ""             # manual step to go to when it fails


def usb_ports() -> list[tuple[str, int | None]]:  # pragma: no cover - needs pyserial and hardware
    from serial.tools import list_ports
    return [(p.device, p.vid) for p in list_ports.comports()]


def expected_settings(start: Path | None = None) -> dict[str, str] | None:
    """{'$22': '15', ...} from firmware/grblhal/settings.txt of the project folder around `start` (None if not there)."""
    here = (start or Path.cwd()).resolve()
    for d in (here, *here.parents):
        f = d / "firmware" / "grblhal" / "settings.txt"
        if f.is_file():
            out = {}
            for line in f.read_text(encoding="utf-8").splitlines():
                m = re.match(r"\s*(\$\d+)=([^;\s]+)", line)
                if m:
                    out[m.group(1)] = m.group(2)
            return out
    return None


def same(a: str, b: str) -> bool:
    try:
        return abs(float(a) - float(b)) < 1e-3
    except ValueError:
        return a.strip() == b.strip()


def run(ports=None, open_controller=None, open_hub=None, settings: dict[str, str] | None = None) -> list[Check]:
    """ports: [(device, usb vendor id)]. open_controller(device) -> object with command(line) -> [text] and status().
    open_hub(device) -> object with send(line) and poll() -> event with .kind / .value (or None)."""
    out: list[Check] = []
    if ports is None:
        try:
            ports = usb_ports()
        except ImportError:
            return [Check("Serial port software (pyserial)", False, 'not installed: `pip install -e "./software[hw]"` in the project folder', "M08.1")]
    ctl = [d for d, v in ports if v == CONTROLLER_VID]
    hub = [d for d, v in ports if v == HUB_VID]
    out.append(Check("Motor board on USB", bool(ctl), f"found at {ctl[0]}" if ctl else "no port with the RP2040's USB maker number (2e8a). " + attach_hint(), "M08.1"))
    out.append(Check("Hub (ESP32-S3) on USB", bool(hub), f"found at {hub[0]}" if hub else "no port with Espressif's USB maker number (303a); use the board's USB socket, not UART. " + attach_hint(), "M09.1"))

    nc = None
    if ctl and open_controller:
        try:
            nc = open_controller(ctl[0])
            info = " ".join(nc.command("$I"))
            ok = "grblhal" in info.lower() or "grbl" in info.lower()
            out.append(Check("Motor board firmware answers", ok, info[:120] or "empty answer to $I", "M08.2"))
        except Exception as exc:                                    # noqa: BLE001 - any failure is the finding
            out.append(Check("Motor board firmware answers", False, f"{type(exc).__name__}: {exc}. No firmware yet, or the port is busy (close other programs using it)", "M08.2"))
            nc = None
    else:
        out.append(Check("Motor board firmware answers", None, "not checked: board not found"))

    if nc is not None:
        try:
            got = dict(m.groups() for m in (re.match(r"(\$\d+)=(\S+)", ln.strip()) for ln in nc.command("$$")) if m)
            want = settings if settings is not None else expected_settings()
            if want is None:
                out.append(Check("Settings equal firmware/grblhal/settings.txt", None, "not checked: run this from the project folder"))
            else:
                bad = [f"{k} is {got.get(k, 'missing')}, should be {v}" for k, v in want.items() if k not in got or not same(got[k], v)]
                out.append(Check("Settings equal firmware/grblhal/settings.txt", not bad,
                                 f"all {len(want)} match" if not bad else f"{len(bad)} differ: " + "; ".join(bad[:4]) + (" …" if len(bad) > 4 else "") + ". Send them: `opengonio controller settings`", "M08.2"))
        except Exception as exc:                                    # noqa: BLE001
            out.append(Check("Settings equal firmware/grblhal/settings.txt", False, f"{type(exc).__name__}: {exc}", "M08.2"))
        try:
            st = nc.status()
            state = getattr(st, "state", str(st))
            out.append(Check("Motor board state", state in ("Idle", "Alarm"), f"{state}" + (": normal before homing" if state == "Alarm" else ""), "M08.2"))
        except Exception as exc:                                    # noqa: BLE001
            out.append(Check("Motor board state", False, f"{type(exc).__name__}: {exc}", "M08.2"))

    if hub and open_hub:
        try:
            h = open_hub(hub[0])
            h.send("PING")
            pong = None
            for _ in range(40):
                ev = h.poll()
                if ev is not None and ev.kind == "PONG":
                    pong = ev.value
                    break
            if pong is None:
                out.append(Check("Hub firmware answers", False, "no PONG: MicroPython or main.py is not on the board; `opengonio hub flash oct|plain`, then `opengonio hub install`", "M09.1"))
            else:
                m = re.match(r"OpenGonio-hub (\d+)(?: POWER (\d))?", pong)
                ver = int(m.group(1)) if m else None
                out.append(Check("Hub firmware answers", ver == HUB_VERSION, f"PONG {pong}" + ("" if ver == HUB_VERSION else f": version {ver}, this software expects {HUB_VERSION}; run `opengonio hub install`"), "M09.1"))
                if m and m.group(2) is not None:
                    on = m.group(2) == "1"
                    out.append(Check("Motor power as the hub senses it", None, "present" if on else "absent: e-stop pressed, adapter unplugged, or the sense wire is not connected yet (expected before stage 01 is finished)"))
        except Exception as exc:                                    # noqa: BLE001
            out.append(Check("Hub firmware answers", False, f"{type(exc).__name__}: {exc}", "M09.1"))
    else:
        out.append(Check("Hub firmware answers", None, "not checked: board not found"))
    return out


def report(checks: list[Check]) -> tuple[str, int]:
    mark = {True: "OK  ", False: "FAIL", None: " -  "}
    lines = [f"{mark[c.ok]} {c.name}: {c.detail}" + (f"  → manual step {c.step}" if c.ok is False and c.step else "") for c in checks]
    fails = [c for c in checks if c.ok is False]
    lines.append("")
    lines.append("Nothing was moved or switched." + (f" First thing to fix: step {fails[0].step} ({fails[0].name})." if fails else " Both boards answer: go on with the bench motor (M08.3) or the keypads (M09.2)."))
    return "\n".join(lines), 1 if fails else 0
