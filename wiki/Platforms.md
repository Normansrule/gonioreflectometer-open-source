<!-- generated from wiki/src/Platforms.md by tools/refs_bib.py - edit the source -->

# Platforms

What runs on Windows, macOS, Linux, iPhone or iPad and Android, and how each line was checked. “Expected” means the code path exists and has not been run on that system. Nothing on this page was run on a real phone, a Mac or a Windows laptop by the author.

## What runs where

| Part                                                                           | Windows 10 / 11                                     | macOS                                     | Linux                                           | iPhone / iPad (Safari)                                                | Android (Chrome)                                                |
|--------------------------------------------------------------------------------|-----------------------------------------------------|-------------------------------------------|-------------------------------------------------|-----------------------------------------------------------------------|-----------------------------------------------------------------|
| Website (12 pages)                                                             | yes                                                 | yes                                       | yes                                             | yes                                                                   | yes                                                             |
| Website on the home screen, and without a network (pages opened once are kept) | Chrome: checked                                     | expected                                  | Chrome: checked                                 | expected: not run in Safari                                           | expected: Chrome’s engine, checked on a desktop                 |
| Simulator, analysis, fit, 3D scan tools, physics twin (`opengonio …`)          | expected                                            | expected                                  | yes                                             | no Python: use the website                                            | no Python: use the website                                      |
| Control app in a browser (`opengonio app`)                                     | expected                                            | expected                                  | yes                                             | as a remote over Wi-Fi (`opengonio app --lan`, pair with the QR code) | same                                                            |
| Control app as a program, no Python (zip from the GitHub release)              | `OpenGonio.exe`: starts on GitHub’s Windows machine | `OpenGonio.app`: built, start not yet run | `./OpenGonio`: starts on GitHub’s Linux machine | –                                                                     | –                                                               |
| Control app on the website (`docs/app`, Python in the browser)                 | yes                                                 | yes                                       | yes                                             | `[TBD]`: loads a Python runtime; memory on a phone not measured       | `[TBD]`, same                                                   |
| Board set-up (`opengonio controller …`, `opengonio hub …`)                     | expected, no Ubuntu needed                          | expected                                  | yes (stand-in boards only)                      | –                                                                     | –                                                               |
| Drive the machine over USB                                                     | expected (`COM…` ports)                             | expected (`/dev/cu.usbmodem…`)            | designed on it (`/dev/ttyACM…`)                 | through the laptop only                                               | through the laptop only                                         |
| Camera with locked exposure                                                    | DirectShow path; exposure in powers of two          | `[TBD]`: expected to refuse, see limits   | `v4l2-ctl` with read-back                       | –                                                                     | –                                                               |
| AR / VR trainer (`xr.html`)                                                    | page view; headset browsers untested                | page view                                 | page view                                       | page view only: no WebXR (Can I use, n.d.-b)                          | page view; WebXR in part (Can I use, n.d.-b), phone AR untested |
| Rebuild documents and figures (`make build`, `make all`)                       | inside Ubuntu (WSL)                                 | expected (Xcode command line tools)       | yes                                             | –                                                                     | –                                                               |
| Standalone station                                                             | –                                                   | –                                         | Raspberry Pi OS                                 | –                                                                     | –                                                               |

## Install

| System                      | Steps                                                 | A board appears as                   |
|-----------------------------|-------------------------------------------------------|--------------------------------------|
| Windows with Ubuntu (WSL)   | manual M00.1 to M00.3                                 | `/dev/ttyACM…` after `usbipd attach` |
| Windows, PowerShell only    | [below](#windows-without-ubuntu-powershell)           | `COM…`                               |
| macOS                       | Terminal: `xcode-select --install`, then manual M00.2 | `/dev/cu.usbmodem…`                  |
| Linux                       | manual M00.2; `sudo usermod -aG dialout $USER`        | `/dev/ttyACM…`                       |
| Any of the three, no Python | the desktop zip of the latest release                 | found by the app                     |

`opengonio bringup` prints the ports it found on any of them. Board commands are the same everywhere: `opengonio controller flash|settings|pins|test`, `opengonio hub flash oct|plain`, `opengonio hub install`, `opengonio hub send "TEXT"`. They need `python -m pip install pyserial esptool mpremote` (`make setup` and M00.5 install them).

## Windows without Ubuntu (PowerShell)

Replaces manual steps M00.1 to M00.3. Status: not yet tried on real boards.

**Do**

1.  Press the Windows key, type `PowerShell`, Enter (no administrator needed).
2.  `winget install -e --id Python.Python.3.12`, then `winget install -e --id Git.Git`. Close PowerShell and open a new one (so it finds the new commands).
3.  `git clone https://github.com/Normansrule/gonioreflectometer-open-source.git`, then `cd gonioreflectometer-open-source` (every later command is typed in this folder).
4.  `py -m venv .venv`, then `.venv\Scripts\Activate.ps1` (the prompt now starts with `(.venv)`; repeat the second command in every new PowerShell window).
5.  `python -m pip install -e "./software[hw,boards,twin,lan]"` (the software with the serial port, the camera library, the board flashing tools, the physics twin and the phone pairing code; 3 to 10 min).
6.  Where a later step says `make build` after a change to `software/config/machine.yaml`: `python tools/grblhal_settings.py` (rewrites `firmware/grblhal/settings.txt`), then `opengonio controller settings`. The other `make` commands rebuild documents and figures; they need Ubuntu (M00.1), macOS or Linux.
7.  Where a later step says `source .venv/bin/activate`: `.venv\Scripts\Activate.ps1`. Where it names a port `/dev/ttyACM…`: `opengonio bringup` prints the port names on this laptop (`COM…`).

Every `opengonio …` command of the manual is then typed the same way. Lines that say `usbipd`, `usermod` or *Ubuntu window* do not apply: a board is seen as soon as it is plugged in.

**Check**

- `opengonio --help` prints the list of commands.
- `opengonio doctor` shows `ok` for opengonio, Python, numpy, PyYAML, pyserial and OpenCV.
- `opengonio app` prints an address and the page opens (M00.4 from its second line on).

**If it fails**

- `winget` is not recognized: install *App Installer* from the Microsoft Store; or run the installers from python.org (tick *Add python.exe to PATH*) and git-scm.com.
- `Activate.ps1 cannot be loaded because running scripts is disabled on this system`: either type `.venv\Scripts\opengonio` in place of `opengonio` (nothing to change), or allow your own scripts once with `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` (the fix Python’s venv documentation gives), then run the activate line again.
- `opengonio` is not recognized: the activate line was not run in this window.
- A command with `$` in it (`opengonio send '$I'`) must keep its single quotes in PowerShell; in the old Command Prompt leave the quotes out.

## How it was checked

| Check                                                                                                                                                            | Where it ran                                                    | Result (2026-11-30)                                                                                                               |
|------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------|
| Software tests                                                                                                                                                   | Linux, Python 3.11, 3.12 and 3.13                               | 382 pass on each                                                                                                                  |
| Software tests on the oldest Python the package declares (3.10)                                                                                                  | `platforms` workflow                                            | not run yet                                                                                                                       |
| Same tests with an ASCII-only console and file encoding (stand-in for a Windows code page)                                                                       | Linux                                                           | 382 pass; found and fixed: 93 text reads and writes without `encoding="utf-8"`, one command that crashed on `→`                   |
| Software tests on Windows and macOS                                                                                                                              | `platforms` workflow (new)                                      | not run yet: its first run on GitHub decides                                                                                      |
| Packed app starts and answers                                                                                                                                    | `desktop` workflow                                              | Windows and Linux: pass; macOS: start step added, not run yet                                                                     |
| Physics twin inside the packed app                                                                                                                               | local Linux build                                               | one plan and one move simulated; Windows and macOS: reported by the workflow, not run yet                                         |
| Every page and the app at 320, 393 and 412 px wide and 740 × 360 (touch, phone user agent)                                                                       | Chrome device emulation                                         | no sideways scroll; no form field under 16 px; every link and button ≥ 24 px (one hidden file input is reached through its label) |
| Trainer: one finger turns, two fingers zoom, the page does not scroll under the gesture                                                                          | Chrome touch emulation                                          | pass                                                                                                                              |
| Website without a network: first visit, reload offline, a page never opened, pages opened before, a page changed on the server, a server that answers after 20 s | Chrome, phone size                                              | saved pages open offline; a changed page is shown new when online; the slow server costs 4 s, not 20 s                            |
| Phone as a remote (`opengonio app --lan`): unpaired, pairing link, STOP                                                                                          | Chrome, phone sizes, from a second network address              | unpaired: “Pair this device”; paired: works, the code leaves the address bar; STOP 88 × 44 px, always in view                     |
| Web demo when the Python download is blocked                                                                                                                     | Chrome, here (the download is blocked in the build environment) | says why and what to do; before: “Starting…” for ever                                                                             |
| Scripts and Makefile against macOS’s bash 3.2 and BSD tools                                                                                                      | text scan (a test)                                              | one Linux-only option found and replaced (`cp --parents`)                                                                         |
| Windows and macOS camera path                                                                                                                                    | stand-in camera (tests)                                         | applied exposure recorded (20 ms asked, 15.625 ms applied); a camera that ignores the exposure is refused                         |
| Safari (WebKit)                                                                                                                                                  | –                                                               | not run: the WebKit test browser could not be downloaded in the build environment                                                 |
| Boards flashed or driven from Windows or macOS                                                                                                                   | –                                                               | not run                                                                                                                           |

Found and fixed at phone sizes: footer links 22 px high; a 23 px wide link; axis buttons 20 px wide; step numbers of the build book 22 px high; six form fields under 16 px (iOS Safari zooms the page when such a field takes focus); the first page’s header 93 px too wide on a phone held sideways; file paths and commands that ran past a 320 px screen; no zoom gesture in the trainer; STOP only 34 px high in the app’s phone layout; the pairing code staying in the address bar.

## Known limits

| Limit                              | Detail                                                                                                                                                                                                                                                                                                                                             |
|------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| iPhone and iPad have no WebXR      | The AR and VR buttons stay off; the trainer runs in its on-screen view (Can I use, n.d.-b).                                                                                                                                                                                                                                                        |
| Browser age                        | The styles use `color-mix()`: Safari 16.2, Chrome 111, Firefox 113 or newer (Can I use, n.d.-a).                                                                                                                                                                                                                                                   |
| macOS camera                       | The software refuses to capture unless the camera confirms manual exposure. OpenCV’s macOS capture path is reported to ignore exposure settings ([OpenCV forum](https://forum.opencv.org/t/opencv-cannot-access-to-uvc-camera-properties/24154)), so a Mac is expected to stop with “exposure not applied”. Not tried; no work-around yet `[TBD]`. |
| Windows camera                     | DirectShow takes exposure as a power of two in seconds: the applied value is the nearest one, recorded in the run.                                                                                                                                                                                                                                 |
| Website without a network          | Only pages opened once on that device are kept, and only from this site. The web demo of the control app still needs its Python download (cdn.jsdelivr.net, about 20 MB). To clear the copy: the browser’s site-data setting.                                                                                                                      |
| Camera settings the system refuses | Exposure must be confirmed or the capture stops. Gain or white balance that the camera library refuses are recorded in the run (`camera.not_applied`) and `opengonio verify` then answers WARN.                                                                                                                                                    |
| Phones do not drive the machine    | USB serial and the camera need the laptop or the Raspberry Pi; a phone is a second screen (`--lan`). STOP works from it.                                                                                                                                                                                                                           |
| Windows without Ubuntu             | No `make`: after editing `machine.yaml` run `python tools/grblhal_settings.py`; document rebuilds need Ubuntu, macOS or Linux.                                                                                                                                                                                                                     |
| Line endings                       | `.gitattributes` keeps every text file LF on checkout, so Git for Windows does not break the scripts.                                                                                                                                                                                                                                              |
| Unsigned desktop app               | Windows SmartScreen and macOS Gatekeeper ask once (README-desktop.txt in the zip).                                                                                                                                                                                                                                                                 |

## References

Can I use. (n.d.-a). *Color-mix()*. Retrieved <https://caniuse.com/wf-color-mix>

Can I use. (n.d.-b). *WebXR device API*. Retrieved <https://caniuse.com/webxr>
