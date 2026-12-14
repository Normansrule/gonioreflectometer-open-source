# Platforms

What runs on Windows, macOS, Linux, iPhone or iPad and Android, and how each line was checked. "Expected" means the code path exists and has not been run on that system. "GitHub" means GitHub's own Windows, macOS or Linux machine ran it in a workflow: no boards, no camera, no screen. Nothing was run on a real phone, or on any computer with the machine attached.

## What runs where

| Part | Windows 10 / 11 | macOS | Linux | iPhone / iPad (Safari) | Android (Chrome) |
|---|---|---|---|---|---|
| Website (12 pages) | yes | yes | yes | yes | yes |
| Website on the home screen, and without a network (pages opened once are kept) | Chrome: checked | expected | Chrome: checked | expected: not run in Safari | expected: Chrome's engine, checked on a desktop |
| Simulator, analysis, fit, 3D scan tools, physics twin (`opengonio …`) | GitHub: tests pass | GitHub: tests pass | yes | no Python: use the website | no Python: use the website |
| Control app in a browser (`opengonio app`) | GitHub: its tests pass; no browser opened there | same | yes | as a remote over Wi-Fi (`opengonio app --lan`, pair with the QR code) | same |
| Control app as a program, no Python (zip from the GitHub release) | `OpenGonio.exe` (76 MB zip): GitHub: starts, answers, simulates a move | `OpenGonio.app` (161 MB zip): GitHub: the same | `./OpenGonio` (107 MB zip): GitHub: the same | – | – |
| Control app on the website (`docs/app`, Python in the browser) | yes | yes | yes | `[TBD]`: loads a Python runtime; memory on a phone not measured | `[TBD]`, same |
| Board set-up (`opengonio controller …`, `opengonio hub …`) | GitHub: tests and dry runs pass; no board flashed; no Ubuntu needed | GitHub: the same | yes (stand-in boards only) | – | – |
| Drive the machine over USB | expected (`COM…` ports) | expected (`/dev/cu.usbmodem…`) | designed on it (`/dev/ttyACM…`) | through the laptop only | through the laptop only |
| Camera with locked exposure | DirectShow path; exposure in powers of two | `[TBD]`: expected to refuse, see limits | `v4l2-ctl` with read-back | – | – |
| AR / VR trainer (`xr.html`) | page view; headset browsers untested | page view | page view | page view only: no WebXR [@X17] | page view; WebXR in part [@X17], phone AR untested |
| Rebuild documents and figures (`make build`, `make all`) | inside Ubuntu (WSL) | expected (Xcode command line tools) | yes | – | – |
| Standalone station | – | – | Raspberry Pi OS | – | – |

## Install

| System | Steps | A board appears as |
|---|---|---|
| Windows with Ubuntu (WSL) | manual M00.1 to M00.3 | `/dev/ttyACM…` after `usbipd attach` |
| Windows, PowerShell only | [below](#windows-without-ubuntu-powershell) | `COM…` |
| macOS | Terminal: `xcode-select --install`, then manual M00.2 | `/dev/cu.usbmodem…` |
| Linux | manual M00.2; `sudo usermod -aG dialout $USER` | `/dev/ttyACM…` |
| Any of the three, no Python | the desktop zip of the latest release | found by the app |

`opengonio bringup` prints the ports it found on any of them. Board commands are the same everywhere: `opengonio controller flash|settings|pins|test`, `opengonio hub flash oct|plain`, `opengonio hub install`, `opengonio hub send "TEXT"`. They need `python -m pip install pyserial esptool mpremote` (`make setup` and M00.5 install them).

## Windows without Ubuntu (PowerShell)

Replaces manual steps M00.1 to M00.3. Status: not yet tried on real boards.

**Do**

1. Press the Windows key, type `PowerShell`, Enter (no administrator needed).
2. `winget install -e --id Python.Python.3.12`, then `winget install -e --id Git.Git`. Close PowerShell and open a new one (so it finds the new commands).
3. `git clone https://github.com/Normansrule/gonioreflectometer-open-source.git`, then `cd gonioreflectometer-open-source` (every later command is typed in this folder).
4. `py -m venv .venv`, then `.venv\Scripts\Activate.ps1` (the prompt now starts with `(.venv)`; repeat the second command in every new PowerShell window).
5. `python -m pip install -e "./software[hw,boards,twin,lan]"` (the software with the serial port, the camera library, the board flashing tools, the physics twin and the phone pairing code; 3 to 10 min).
6. Where a later step says `make build` after a change to `software/config/machine.yaml`: `python tools/grblhal_settings.py` (rewrites `firmware/grblhal/settings.txt`), then `opengonio controller settings`. The other `make` commands rebuild documents and figures; they need Ubuntu (M00.1), macOS or Linux.
7. Where a later step says `source .venv/bin/activate`: `.venv\Scripts\Activate.ps1`. Where it names a port `/dev/ttyACM…`: `opengonio bringup` prints the port names on this laptop (`COM…`).

Every `opengonio …` command of the manual is then typed the same way. Lines that say `usbipd`, `usermod` or *Ubuntu window* do not apply: a board is seen as soon as it is plugged in.

**Check**

- `opengonio --help` prints the list of commands.
- `opengonio doctor` shows `ok` for opengonio, Python, numpy, PyYAML, pyserial and OpenCV.
- `opengonio app` prints an address and the page opens (M00.4 from its second line on).

**If it fails**

- `winget` is not recognized: install *App Installer* from the Microsoft Store; or run the installers from python.org (tick *Add python.exe to PATH*) and git-scm.com.
- `Activate.ps1 cannot be loaded because running scripts is disabled on this system`: either type `.venv\Scripts\opengonio` in place of `opengonio` (nothing to change), or allow your own scripts once with `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` (the fix Python's venv documentation gives), then run the activate line again.
- `opengonio` is not recognized: the activate line was not run in this window.
- A command with `$` in it (`opengonio send '$I'`) must keep its single quotes in PowerShell; in the old Command Prompt leave the quotes out.

## How it was checked

| Check | Where it ran | Result |
|---|---|---|
| Software tests | Linux, Python 3.11, 3.12 and 3.13 | 740 pass on 3.13 with CadQuery and numpy-stl installed (11 of them ask the printed parts' geometry and how they lie, and are skipped without); on 3.11, without them, 729 pass and 3 are skipped (those 11 as two, and the string-syntax test below, which needs the tokenizer of 3.12) |
| No Python 3.12-only string syntax in any source file (the oldest declared Python is 3.10, which is not installed here) | a test that walks the tokens of every `.py` file | pass |
| Software tests on Windows, macOS and the oldest declared Python | `platforms` workflow on GitHub, 2026-12-06, commit `ac21697` | macOS (Python 3.12) and Ubuntu (3.10) pass; Windows failed 1 test: the models' packed coordinates differed in the last stored step, because cosines and powers round differently there. The test now allows one step; not yet re-run on Windows. Before that, commit `e29c977` | Windows (Python 3.12): 448 pass. macOS on Apple silicon (3.12): 448 pass. Ubuntu with Python 3.10: 447 pass, 1 skipped (the string-syntax test). This run includes the scan texture, hollow search and `opengonio frame` tests. Earlier runs: `51361ce` 447 on each, `8bcdb64` 425 on each, `0fabc8b` 382 on each |
| The commands a builder types, on Windows and macOS | same run | `controller flash`, `controller settings` and `controller test` as dry runs, `doctor`, `twin params`, a simulated capture, `verify`, `curve`: all end without error through a pipe |
| Same tests on the owner's computer (Linux under Windows, Python 3.12.13), 2026-12-12 | `scripts/update.sh` | 693 of 695 passed; the 2 failures were tests that asserted an exact finish and a resolved highlight on values that sit on a bound and move with the computer's rounding (Material passport, Limits). Fixed in the tests and marked in the passport (`finish.near`); run again there on 2026-12-13 with the fix: all pass, pushed as `bc9b08a` |
| Same tests with an ASCII-only console and file encoding (stand-in for a Windows code page) | Linux | 740 pass; found and fixed: 93 text reads and writes without `encoding="utf-8"`, one command that crashed on `→` |
| Packed app starts, answers and simulates one move with the physics twin | `desktop` workflow on GitHub, commits `0fabc8b`, `8bcdb64`, `51361ce` and `e29c977` | pass on Windows, macOS and Linux (`app answers: sim mirror`; `physics twin: one move simulated, 3.33 s`). Both are now required for the build. On `6bb39be` the macOS job was cancelled after 15 minutes with no machine assigned and no step run; Windows and Linux passed |
| Generated files do not depend on the processor | whole `make build` twice on Linux, the second time with the linear algebra library held to an older instruction set (`OPENBLAS_CORETYPE=Haswell`, AVX-512 off) | every file identical. Found and fixed: at normal incidence the azimuth came out 0° or 180° by rounding noise, which failed the `ci` workflow on `6bb39be` and passed on `51361ce` with the same code; it is now 0° (`ci` passes on `e29c977`) |
| The control app with a result on screen at 1280, 1000 and 393 px wide, light and dark (2026-12-13) | headless Chrome | three columns of 731, 751 and 906 px at 1280 px (before: the third about 2150 px); the result band under them; a Result tab on the phone; no sideways scroll, no script errors |
| The web demo (`docs/app`) with the Active plan and the passport card (2026-12-13) | not opened: the network here refuses the address its Python runtime loads from | Its conditions are tested instead (`software/tests/test_app_passport.py`): the package from the demo's own zip, only numpy and PyYAML importable, threads run inline; an active run of 48 shots and its passport complete. Speed in a browser not measured |
| The site menu (Learn, Build, Use, Project) on all 12 pages at 320, 393, 740 and 1280 px wide | headless Chrome | every menu opens inside the screen; Escape closes it and returns the focus; Tab and Enter work; no sideways scroll; no target under 24 px. The menus are `<details>`: they open without script |
| Every page and the app at 320, 393 and 412 px wide and 740 × 360 (touch, phone user agent) | Chrome device emulation | no sideways scroll; no form field under 16 px; every link and button ≥ 24 px (one hidden file input is reached through its label) |
| Trainer: one finger turns, two fingers zoom, the page does not scroll under the gesture | Chrome touch emulation | pass |
| Website without a network: first visit, reload offline, a page never opened, pages opened before, a page changed on the server, a server that answers after 20 s | Chrome, phone size | saved pages open offline; a changed page is shown new when online; the slow server costs 4 s, not 20 s |
| Phone as a remote (`opengonio app --lan`): unpaired, pairing link, STOP | Chrome, phone sizes, from a second network address | unpaired: "Pair this device"; paired: works, the code leaves the address bar; STOP 88 × 44 px, always in view |
| Web demo when the Python download is blocked | Chrome, here (the download is blocked in the build environment) | says why and what to do; before: "Starting…" for ever |
| Scripts and Makefile against macOS's bash 3.2 and BSD tools | text scan (a test) | one Linux-only option found and replaced (`cp --parents`) |
| Windows and macOS camera path | stand-in camera (tests) | applied exposure recorded (20 ms asked, 15.625 ms applied); a camera that ignores the exposure is refused |
| All 12 pages at 1280 and 447 px wide (the smallest window it allows), the app's connect → home → capture → result flow, phone tabs, first-run tour | WebKitGTK 2.52.6 (Safari's engine family) on Linux | no script errors; no sideways scroll; WebGL 2 views draw. Checkboxes are 12 × 12 px there; their labels make the target larger |
| Safari itself (macOS, iOS) | – | not run |
| Firefox | – | not run: the browser could not be downloaded in the build environment |
| Boards flashed or driven from Windows or macOS | – | not run |

Found and fixed at phone sizes: footer links 22 px high; a 23 px wide link; axis buttons 20 px wide; step numbers of the build book 22 px high; six form fields under 16 px (iOS Safari zooms the page when such a field takes focus); the first page's header 93 px too wide on a phone held sideways; file paths and commands that ran past a 320 px screen; no zoom gesture in the trainer; STOP only 34 px high in the app's phone layout; the pairing code staying in the address bar.

## Known limits

| Limit | Detail |
|---|---|
| iPhone and iPad have no WebXR | The AR and VR buttons stay off; the trainer runs in its on-screen view [@X17]. |
| Browser age | The styles use `color-mix()`: Safari 16.2, Chrome 111, Firefox 113 or newer [@X18]. |
| macOS camera | The software refuses to capture unless the camera confirms manual exposure. OpenCV's macOS capture path is reported to ignore exposure settings ([OpenCV forum](https://forum.opencv.org/t/opencv-cannot-access-to-uvc-camera-properties/24154)), so a Mac is expected to stop with "exposure not applied". Not tried; no work-around yet `[TBD]`. |
| Windows camera | DirectShow takes exposure as a power of two in seconds: the applied value is the nearest one, recorded in the run. |
| Website without a network | Only pages opened once on that device are kept, and only from this site. The web demo of the control app still needs its Python download (cdn.jsdelivr.net, about 20 MB). To clear the copy: the browser's site-data setting. |
| Camera settings the system refuses | Exposure must be confirmed or the capture stops. Gain or white balance that the camera library refuses are recorded in the run (`camera.not_applied`) and `opengonio verify` then answers WARN. |
| Phones do not drive the machine | USB serial and the camera need the laptop or the Raspberry Pi; a phone is a second screen (`--lan`). STOP works from it. |
| Windows without Ubuntu | No `make`: after editing `machine.yaml` run `python tools/grblhal_settings.py`; document rebuilds need Ubuntu, macOS or Linux. |
| Line endings | `.gitattributes` keeps every text file LF on checkout, so Git for Windows does not break the scripts. |
| Unsigned desktop app | Windows SmartScreen and macOS Gatekeeper ask once (README-desktop.txt in the zip). |
