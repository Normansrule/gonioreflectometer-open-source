"""`opengonio controller ...` and `opengonio hub ...`: the board set-up that used to need bash, now the same command
on Windows, macOS and Linux. Tested with stand-ins for the serial port, the download and the flashing tools."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from opengonio import boards
from opengonio.cli import main

ROOT = Path(__file__).resolve().parents[2]
VER = (ROOT / "firmware" / "hub" / "MICROPYTHON_VERSION").read_text(encoding="utf-8").strip()


def test_settings_lines_drop_comments_and_blank_lines():
    assert boards.settings_lines("$22=15 ; homing on\n\n; a comment only\n  $10=17\t\n") == ["$22=15", "$10=17"]
    real = boards.settings_lines((ROOT / "firmware/grblhal/settings.txt").read_text(encoding="utf-8"))
    assert real and all(ln.startswith("$") and ";" not in ln for ln in real)


def test_hub_firmware_is_the_pinned_release_never_latest():
    name, url = boards.hub_firmware("oct", VER)
    assert name == f"ESP32_GENERIC_S3-SPIRAM_OCT-{VER}.bin" and url == "https://micropython.org/resources/firmware/" + name
    assert boards.hub_firmware("plain", VER)[0] == f"ESP32_GENERIC_S3-{VER}.bin"
    with pytest.raises(ValueError, match="oct or plain"):
        boards.hub_firmware("latest", VER)


def test_find_port_by_the_usb_maker_number():
    ports = [("COM3", 0x2E8A), ("COM7", 0x303A), ("/dev/ttyS0", None)]
    assert boards.find_port(0x303A, ports) == "COM7" and boards.find_port(0x2E8A, ports) == "COM3"
    assert boards.find_port(0x303A, [("COM3", 0x2E8A)]) is None


def tools(codes=None):
    ran = []

    def run(cmd, **kw):
        ran.append(list(cmd))
        return SimpleNamespace(returncode=(codes or {}).get(len(ran), 0))
    return ran, run


def test_hub_flash_downloads_once_then_erases_and_writes(tmp_path):
    ran, run = tools()
    got = []

    def fetch(url, dest):
        got.append(url)
        Path(dest).write_bytes(b"firmware")
    boards.hub_flash("oct", "COM7", run=run, fetch=fetch, cache=tmp_path, version=VER)
    assert got == ["https://micropython.org/resources/firmware/" + boards.hub_firmware("oct", VER)[0]]
    assert all(c[:3] == [sys.executable, "-m", "esptool"] for c in ran)       # this Python's esptool: no shell, no PATH
    assert ran[0][3:] == ["--chip", "esp32s3", "--port", "COM7", "erase_flash"]
    assert ran[1][3:9] == ["--chip", "esp32s3", "--port", "COM7", "write_flash", "-z"] and ran[1][9] == "0"
    assert Path(ran[1][10]) == tmp_path / boards.hub_firmware("oct", VER)[0]
    boards.hub_flash("oct", "COM7", run=run, fetch=fetch, cache=tmp_path, version=VER)
    assert len(got) == 1                                                       # second time: the file is already there


def test_hub_flash_does_not_write_after_a_failed_erase(tmp_path):
    ran, run = tools({1: 2})
    with pytest.raises(boards.BoardError, match="erase"):
        boards.hub_flash("plain", "COM7", run=run, fetch=lambda u, d: Path(d).write_bytes(b"x"), cache=tmp_path, version=VER)
    assert len(ran) == 1


def test_hub_install_copies_the_program_and_restarts_the_board(tmp_path):
    ran, run = tools({1: 1})                                                   # the display driver may fail to install: optional
    prog = tmp_path / "main.py"
    prog.write_text("print('hub')", encoding="utf-8")
    boards.hub_install("COM7", prog, run=run)
    assert all(c[:5] == [sys.executable, "-m", "mpremote", "connect", "COM7"] for c in ran)
    assert [c[5:] for c in ran] == [["mip", "install", "ssd1306"], ["cp", str(prog), ":main.py"], ["reset"]]
    ran2, run2 = tools({2: 1})
    with pytest.raises(boards.BoardError, match="copy"):
        boards.hub_install("COM7", prog, run=run2)


def test_firmware_files_ship_with_the_package_byte_for_byte():
    data = Path(boards.__file__).parent / "data" / "firmware"
    for rel in ("grblhal/settings.txt", "hub/main.py", "hub/MICROPYTHON_VERSION"):
        assert (data / rel).read_bytes() == (ROOT / "firmware" / rel).read_bytes(), f"{rel}: run `make build`"


def test_project_file_prefers_the_project_folder_then_the_packaged_copy(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT / "software")
    assert boards.project_file("firmware/hub/main.py") == ROOT / "firmware" / "hub" / "main.py"
    monkeypatch.chdir(tmp_path)                                                # an installed copy, far from the project
    p = boards.project_file("firmware/hub/main.py")
    assert p.is_file() and "data" in p.parts and p.read_bytes() == (ROOT / "firmware/hub/main.py").read_bytes()
    with pytest.raises(FileNotFoundError):
        boards.project_file("firmware/nothing.txt")


def test_controller_flash_prints_the_steps_without_touching_anything(capsys):
    assert main(["controller", "flash"]) == 0
    out = capsys.readouterr().out
    assert "RPI-RP2" in out and ".uf2" in out and "opengonio controller settings" in out


def test_controller_settings_sends_every_line_then_lists_them(capsys):
    assert main(["--dry-run", "controller", "settings"]) == 0
    out = capsys.readouterr().out
    want = boards.settings_lines((ROOT / "firmware/grblhal/settings.txt").read_text(encoding="utf-8"))
    sent = [ln for ln in out.splitlines() if ln.startswith("$")]            # a dry run lists what it would have sent
    assert sent == want + ["$$"]


def test_controller_pins_asks_for_the_pin_map(capsys):
    assert main(["--dry-run", "controller", "pins"]) == 0
    assert "$PINS" in capsys.readouterr().out.splitlines()


def test_hub_commands_say_what_to_do_when_no_board_is_found(capsys, monkeypatch):
    monkeypatch.setattr(boards, "usb_ports", lambda: [("COM3", 0x2E8A)])
    for args in (["hub", "install"], ["hub", "flash", "oct"], ["hub", "send", "PING"]):
        assert main(args) == 1
        out = capsys.readouterr().out
        assert "303a" in out.lower() and "USB" in out and "Traceback" not in out


def test_hub_flash_needs_the_variant(capsys, monkeypatch):
    monkeypatch.setattr(boards, "usb_ports", lambda: [("COM7", 0x303A)])
    assert main(["hub", "flash"]) == 1
    assert "oct" in capsys.readouterr().out


def test_hub_install_asks_the_board_on_the_port_it_has_after_the_restart(tmp_path, capsys, monkeypatch):
    """A restarted ESP32-S3 can come back under another port name: look again before PING (as hub.sh did)."""
    seen = iter([[("COM7", 0x303A)], [("COM9", 0x303A)]])
    monkeypatch.setattr(boards, "usb_ports", lambda: next(seen))
    monkeypatch.setattr(boards, "need", lambda module: None)
    monkeypatch.setattr(boards.subprocess, "run", lambda cmd, **kw: SimpleNamespace(returncode=0))
    monkeypatch.setattr(boards.time, "sleep", lambda s: None)
    asked = []
    monkeypatch.setattr(boards, "hub_send", lambda port, text, wait_s=0.5: asked.append((port, text)) or "PONG OpenGonio-hub 4")
    assert main(["hub", "install"]) == 0
    assert asked == [("COM9", "PING")]
    assert "COM9 PONG OpenGonio-hub 4" in capsys.readouterr().out


def test_hub_install_says_so_when_the_board_does_not_come_back(capsys, monkeypatch):
    seen = iter([[("COM7", 0x303A)], []])
    monkeypatch.setattr(boards, "usb_ports", lambda: next(seen))
    monkeypatch.setattr(boards, "need", lambda module: None)
    monkeypatch.setattr(boards.subprocess, "run", lambda cmd, **kw: SimpleNamespace(returncode=0))
    monkeypatch.setattr(boards.time, "sleep", lambda s: None)
    assert main(["hub", "install"]) == 1
    assert "did not come back" in capsys.readouterr().out


def no_serial(monkeypatch):
    """A fresh install without the serial library: `import serial` fails, as on a builder's new laptop."""
    import builtins
    real = builtins.__import__

    def fake(name, *a, **k):
        if name == "serial" or name.startswith("serial."):
            raise ModuleNotFoundError("No module named 'serial'", name="serial")
        return real(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", fake)
    for mod in [m for m in sys.modules if m == "serial" or m.startswith("serial.")]:
        monkeypatch.delitem(sys.modules, mod)


@pytest.mark.parametrize("args", [["hub", "install"], ["hub", "flash", "oct"], ["hub", "send", "PING"],
                                  ["controller", "settings"], ["controller", "pins"], ["send", "?"], ["home"]])
def test_a_missing_serial_library_is_one_line_with_the_install_command(args, capsys, monkeypatch):
    no_serial(monkeypatch)
    assert main(args) == 2
    out = capsys.readouterr().out
    assert "python -m pip install pyserial esptool mpremote" in out and "Traceback" not in out and len(out.splitlines()) <= 2
