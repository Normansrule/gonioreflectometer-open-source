"""`opengonio bringup`: the first-connection check, against stand-in boards (no hardware)."""
from types import SimpleNamespace

from opengonio.bringup import Check, expected_settings, report, run

WANT = {"$22": "15", "$10": "17", "$100": "213.333"}


class Board:
    def __init__(self, settings, info="[VER:1.1f.20240101:] [FIRMWARE:grblHAL] [BOARD:BTT SKR Pico 1.0]", state="Alarm"):
        self.settings, self.info, self.state, self.sent = settings, info, state, []

    def command(self, line):
        self.sent.append(line)
        return [self.info] if line == "$I" else [f"{k}={v}" for k, v in self.settings.items()]

    def status(self):
        self.sent.append("?")
        return SimpleNamespace(state=self.state)


class HubStub:
    def __init__(self, reply):
        self.reply, self.sent = reply, []

    def send(self, line):
        self.sent.append(line)

    def poll(self):
        return SimpleNamespace(kind="PONG", value=self.reply) if self.reply and self.sent else None


PORTS = [("/dev/ttyACM0", 0x2E8A), ("/dev/ttyACM1", 0x303A), ("/dev/ttyS0", None)]


def test_all_good_and_only_read_only_commands_are_sent():
    b, h = Board({**WANT, "$100": "213.33300"}), HubStub("OpenGonio-hub 4 POWER 0")
    checks = run(PORTS, lambda d: b, lambda d: h, WANT)
    text, code = report(checks)
    assert code == 0 and "FAIL" not in text and "Nothing was moved" in text
    assert b.sent == ["$I", "$$", "?"] and h.sent == ["PING"]            # nothing that moves or switches
    assert any("absent" in c.detail for c in checks)                     # POWER 0 is reported, not failed


def test_no_boards_points_at_the_usb_steps(monkeypatch):
    from opengonio import bringup
    monkeypatch.setattr(bringup, "in_wsl", lambda: True)                 # Ubuntu inside Windows: the USB bridge
    text, code = report(run([("/dev/ttyS0", None)], None, None, WANT))
    assert code == 1 and "M08.1" in text and "M09.1" in text and "usbipd attach" in text
    monkeypatch.setattr(bringup, "in_wsl", lambda: False)                # Windows, macOS or Linux itself: no bridge
    text, code = report(run([("COM1", None)], None, None, WANT))
    assert code == 1 and "usbipd" not in text and "cable" in text and "M08.1" in text


def test_ubuntu_inside_windows_is_told_apart_from_linux_itself():
    from opengonio.bringup import in_wsl
    assert in_wsl({"WSL_DISTRO_NAME": "Ubuntu"}, "6.6.87.2-microsoft-standard-WSL2") is True
    assert in_wsl({}, "5.15.167.4-microsoft-standard-WSL2") is True      # the variable is not passed to every shell
    assert in_wsl({}, "6.8.0-45-generic") is False and in_wsl({}, "24.1.0") is False


def test_wrong_settings_and_old_hub_are_named():
    b, h = Board({"$22": "0", "$10": "17"}), HubStub("OpenGonio-hub 3")
    text, code = report(run(PORTS, lambda d: b, lambda d: h, WANT))
    assert code == 1 and "$22 is 0, should be 15" in text and "$100 is missing" in text
    assert "version 3" in text and "opengonio controller settings" in text and "opengonio hub install" in text
    assert "scripts/" not in text                                            # the same command on Windows, macOS and Linux


def test_board_without_firmware_fails_cleanly():
    def boom(dev):
        raise TimeoutError("no answer")
    text, code = report(run(PORTS, boom, lambda d: HubStub(None), WANT))
    assert code == 1 and "M08.2" in text and "no PONG" in text


def test_expected_settings_come_from_the_repo_file():
    want = expected_settings()
    assert want and want["$22"] == "15" and want["$10"] == "17"
    assert isinstance(Check("x", True, "y"), Check)


def test_missing_serial_software_is_a_plain_message(monkeypatch):
    import opengonio.bringup as b

    def no_serial():
        raise ImportError("serial")
    monkeypatch.setattr(b, "usb_ports", no_serial)
    text, code = report(run())
    assert code == 1 and "pyserial" in text and "pip install" in text
