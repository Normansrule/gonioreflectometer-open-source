"""Board set-up, the same on Windows, macOS and Linux (no shell script, no Ubuntu-on-Windows needed).

    opengonio controller flash      how to put grblHAL on the motor board (drag and drop)
    opengonio controller settings   send firmware/grblhal/settings.txt, then list the settings back
    opengonio controller pins       the board's pin and output-port map
    opengonio controller test       the bench motor test of stage 02
    opengonio hub flash oct|plain   erase the ESP32-S3 and write the pinned MicroPython release
    opengonio hub install           copy firmware/hub/main.py to the hub, restart it, ask it to answer
    opengonio hub send "SCREEN ON"  one line to the hub, print the reply

Files come from the project folder when the command is run inside it, else from the copy shipped in the package.
The flashing tools are this Python's own modules (`python -m esptool`, `python -m mpremote`): `pip install esptool mpremote`,
or the `boards` extra.
"""
from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

CONTROLLER_VID, HUB_VID = 0x2E8A, 0x303A
MICROPYTHON_URL = "https://micropython.org/resources/firmware/"
FLASH_STEPS = """1. Build the firmware in the grblHAL Web Builder: https://svn.io-engineering.com:8443/?driver=RP2040
   Board: "BTT SKR Pico 1.0".  Axes: 4 (X Y Z A).  Leave spindle and coolant off if the builder allows it
   (then the fan and heater outputs stay free as M62/M63 ports).  Download the .uf2 file.
2. Motor power OFF (e-stop pressed). Put the jumper cap on the board's BOOT pins, connect USB-C to the computer,
   press RESET. A drive called RPI-RP2 appears.
3. Copy the .uf2 onto RPI-RP2. The board restarts by itself; the drive disappears.
4. Remove the BOOT jumper, press RESET. Then: opengonio controller settings"""


class BoardError(RuntimeError):
    pass


def project_file(rel: str, start: Path | None = None) -> Path:
    """firmware/... from the project folder around the current directory, else the copy shipped with the package."""
    here = (start or Path.cwd()).resolve()
    for d in (here, *here.parents):
        if (d / rel).is_file() and (d / "firmware").is_dir():
            return d / rel
    packaged = Path(__file__).parent / "data" / rel
    if packaged.is_file():
        return packaged
    raise FileNotFoundError(f"{rel}: not in a project folder above {here} and not shipped with this installation")


def settings_lines(text: str) -> list[str]:
    """The `$n=value` lines of a settings file: comments (`; ...`) and blank lines dropped."""
    return [ln for ln in (re.sub(r";.*", "", raw).strip() for raw in text.splitlines()) if ln]


def hub_firmware(variant: str, version: str) -> tuple[str, str]:
    """(file name, download address) of the pinned MicroPython build. oct: modules marked N8R8 / N16R8 (octal PSRAM)."""
    if variant not in ("oct", "plain"):
        raise ValueError("say which module: oct or plain (oct if the metal can says N8R8 or N16R8)")
    name = f"ESP32_GENERIC_S3{'-SPIRAM_OCT' if variant == 'oct' else ''}-{version}.bin"
    return name, MICROPYTHON_URL + name


def usb_ports() -> list[tuple[str, int | None]]:  # pragma: no cover - needs pyserial and hardware
    from serial.tools import list_ports
    return [(p.device, p.vid) for p in list_ports.comports()]


def find_port(vid: int, ports: list[tuple[str, int | None]] | None = None) -> str | None:
    return next((dev for dev, v in (usb_ports() if ports is None else ports) if v == vid), None)


def need(module: str) -> None:
    if importlib.util.find_spec(module) is None:
        raise BoardError(f"{module} is not installed: python -m pip install pyserial esptool mpremote")


def _tool(module: str, *args: str) -> list[str]:
    return [sys.executable, "-m", module, *args]             # this Python's copy: no shell, nothing looked up on PATH


def hub_flash(variant: str, port: str, run=None, fetch=None, cache: Path | None = None,
              version: str | None = None) -> Path:
    """Erase the ESP32-S3 and write MicroPython. The firmware file is downloaded once into `cache`."""
    run, fetch = run or subprocess.run, fetch or urllib.request.urlretrieve
    version = version or project_file("firmware/hub/MICROPYTHON_VERSION").read_text(encoding="utf-8").strip()
    name, url = hub_firmware(variant, version)
    cache = Path(cache) if cache is not None else Path.cwd() / ".micropython"
    cache.mkdir(parents=True, exist_ok=True)
    image = cache / name
    if not image.is_file():
        tmp = image.with_suffix(".part")
        fetch(url, tmp)
        tmp.replace(image)
    # erase_flash / write_flash: the spelling esptool 4 and 5 both take (5 prefers erase-flash and says so in a warning)
    if run(_tool("esptool", "--chip", "esp32s3", "--port", port, "erase_flash")).returncode != 0:
        raise BoardError("erase failed. Download mode: hold BOOT, tap RST, release BOOT; then run the command again")
    if run(_tool("esptool", "--chip", "esp32s3", "--port", port, "write_flash", "-z", "0", str(image))).returncode != 0:
        raise BoardError("writing the firmware failed: run the command again (the board is erased, not harmed)")
    return image


def hub_install(port: str, program: Path, run=None) -> None:
    """Copy the hub program to the board as main.py and restart it. The display driver is optional."""
    run = run or subprocess.run
    mp = lambda *a: _tool("mpremote", "connect", port, *a)   # noqa: E731
    if run(mp("mip", "install", "ssd1306")).returncode != 0:
        print("no display driver installed (the display is optional)")
    if run(mp("cp", str(program), ":main.py")).returncode != 0:
        raise BoardError("could not copy main.py to the hub: is MicroPython on it? opengonio hub flash oct|plain")
    if run(mp("reset")).returncode != 0:
        raise BoardError("the hub did not restart: press its RST button")


def hub_send(port: str, text: str, wait_s: float = 0.5) -> str:  # pragma: no cover - needs hardware
    import serial
    with serial.Serial(port, 115200, timeout=1) as s:
        s.write(text.encode() + b"\n")
        time.sleep(wait_s)
        return s.read(400).decode(errors="ignore").strip() or "no reply"


def hub_command(action: str, arg: str | None) -> int:
    """`opengonio hub ...`: returns the exit code; prints what it did or what to do."""
    port = find_port(HUB_VID)
    if port is None:
        print("Hub not found: no USB port with Espressif's maker number (303a). Plug the cable into the board's USB "
              "socket (not UART). For flashing, set download mode: hold BOOT, tap RST, release BOOT.")
        return 1
    try:
        if action == "flash":
            if arg not in ("oct", "plain"):
                print("Say which module: opengonio hub flash oct   (the metal can says N8R8 or N16R8)   or   opengonio hub flash plain")
                return 1
            need("esptool")
            image = hub_flash(arg, port)
            print(f"Flashed {image.name} on {port}. Press RST, then: opengonio hub install")
        elif action == "install":
            need("mpremote")
            hub_install(port, project_file("firmware/hub/main.py"))
            time.sleep(2)
            port = find_port(HUB_VID)                         # a restarted board can come back under another name
            if port is None:
                print("The hub did not come back after its restart: press RST, then  opengonio hub send PING")
                return 1
            print(port, hub_send(port, "PING"))
            print("Press a button: run  opengonio panel")
        else:
            if not arg:
                print('Say what to send: opengonio hub send "SCREEN ON"')
                return 1
            print(hub_send(port, arg))
    except BoardError as exc:
        print(f"Stopped: {exc}.")
        return 1
    return 0
