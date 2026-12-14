# 00 · Plan

<img src="../../docs/assets/steps/00.svg" width="100%" alt="Steps of stage 00">

<img src="../../docs/assets/architecture.svg" width="100%" alt="Plan">

$63.96 · total so far $63.96 / $630

[Design](design.md) · [Research](research.md) · [Parts list](bom.csv) · [3D files](3d/)

## M00 · Laptop ready

A Windows laptop with Ubuntu, the project folder and the USB bridge: everything later steps type into. · 0/4 steps done · ~1 h hands-on · ~1 wk

### M00.1 Install Ubuntu on Windows (WSL)

**Time** 20 min · **Needs** Windows 10 or 11 laptop · internet · administrator password

#### Do

1. Press the Windows key, type `PowerShell`, right-click *Windows PowerShell* → *Run as administrator* → *Yes*.
2. Type `wsl --install -d Ubuntu` and press Enter. Wait until it says the installation finished.
3. Restart the laptop when asked.
4. After the restart an *Ubuntu* window opens by itself (if not: Windows key, type `Ubuntu`, Enter). It asks for a new user name: type a short lower-case name, Enter. Then a password twice (nothing shows while you type; that is normal). Write both down.
5. In the Ubuntu window: `sudo apt update && sudo apt install -y git make python3-venv python3-pip usbutils` (asks for the password you just set).
6. Paste into the Ubuntu window with right-click (or Ctrl+Shift+V); copy from it by selecting text and pressing Enter.

#### Verify

- [ ] In PowerShell: `wsl -l -v` lists `Ubuntu` with VERSION `2`.
- [ ] In Ubuntu: `git --version` and `python3 --version` each print a version number.

#### If a check fails

- `wsl` is not recognized: Windows is too old; run Windows Update, restart, try again.
- VERSION shows `1`: PowerShell (admin) `wsl --set-version Ubuntu 2`.
- Error about virtualization: enable *Virtualization* (Intel VT-x / AMD-V) in the laptop's BIOS setup, then repeat.
- macOS or Linux laptop: skip this step and M00.3; use the built-in Terminal; USB devices appear without a bridge. Windows without Ubuntu (PowerShell only): wiki page *Platforms*, section *Windows without Ubuntu*, replaces M00.1 to M00.3.

#### Record

Nothing to record. `make done id=M00.1` works only after M00.2.

### M00.2 Download the project

**Time** 15 min · **Needs** M00.1 · internet

#### Do

1. In the Ubuntu window: `mkdir -p ~/projects && cd ~/projects`
2. `git clone https://github.com/Normansrule/gonioreflectometer-open-source.git`
3. `cd gonioreflectometer-open-source` (every later command is typed in this folder; a new Ubuntu window starts in your home folder, so type `cd ~/projects/gonioreflectometer-open-source` first).
4. `make setup` (downloads the Python packages, with the serial port and the board flashing tools, into the folder `.venv`; 3 to 10 min).
5. `source .venv/bin/activate` (the prompt now starts with `(.venv)`; repeat in every new Ubuntu window).
6. See the folder from Windows: in File Explorer's address bar type `\\wsl$\Ubuntu\home\<your user name>\projects` and press Enter.
7. Your Windows Downloads folder, seen from Ubuntu, is `/mnt/c/Users/<your Windows name>/Downloads`.

#### Verify

- [ ] `ls` shows `README.md`, `Makefile`, `phases`, `software`.
- [ ] `opengonio --help` prints the list of commands.
- [ ] `opengonio doctor` lists the required software as found.

#### If a check fails

- `make setup` fails with `ensurepip`: `sudo apt install -y python3-venv`, then `make setup` again.
- `opengonio: command not found`: `source .venv/bin/activate` was not run in this window.

#### Record

Nothing to record; `make done id=M00.2`.

### M00.3 USB bridge from Windows to Ubuntu

**Time** 15 min · **Needs** M00.1 · PowerShell (administrator)

#### Do

1. PowerShell (administrator): `winget install --interactive --exact dorssel.usbipd-win` and click through the installer.
2. `wsl --update`
3. Close PowerShell and open a new administrator PowerShell (so it finds the new command).
4. `usbipd list`
5. How it is used later, for each board (M08.1, M09.1): `usbipd list` → find the board's BUSID (looks like `2-3`) → `usbipd bind --busid 2-3` (once per board) → `usbipd attach --wsl --busid 2-3` (again after every unplug, reset or flash). An Ubuntu window must be open while you attach.

#### Verify

- [ ] `usbipd list` prints a table with the columns BUSID, VID:PID, DEVICE, STATE.
- [ ] In Ubuntu: `lsusb` prints at least one line.

#### If a check fails

- `winget` is not recognized: install *App Installer* from the Microsoft Store, or download the `.msi` from the usbipd-win releases page on GitHub (dorssel/usbipd-win) and run it.
- `usbipd` is not recognized after installing: the PowerShell window is older than the install; open a new one.

#### Record

Nothing to record; `make done id=M00.3`.

### M00.4 Open the control app (no hardware)

**Time** 10 min · **Needs** M00.2

#### Do

1. In Ubuntu, in the project folder with `(.venv)` showing: `opengonio app`
2. It prints an address starting `http://127.0.0.1:`. Hold Ctrl and click it, or copy it into Chrome or Edge on Windows.
3. In the page: *Simulated machine* → *Connect to the simulator* → *Home all* → drag an axis slider or type a target → *Move*.
4. Stop the app: click the Ubuntu window and press Ctrl+C.

#### Verify

- [ ] The *Axes*, *Light* and *Capture* groups appear and the pose picture follows the move.
- [ ] After Ctrl+C the Ubuntu prompt is back.

#### If a check fails

- Page does not load: the app is not running (the Ubuntu window must stay open) or the address was mistyped.
- `Address already in use`: an earlier app is still running; close its window, or `opengonio app --port 8748`.

#### Record

Nothing to record; `make done id=M00.4`.

## M01 · Read and decide

Know what you are building, why, and what to buy. · 0/4 steps done · ~3.6 h hands-on · ~1 wk

### M01.1 Get the papers

**Time** 20 min · **Needs** laptop with Ubuntu (WSL) · browser

#### Do

1. `bash scripts/get_papers.sh`
2. For each line under *Blocked for scripts*: open it in your browser, save the PDF to Downloads.
3. `bash scripts/get_papers.sh --from /mnt/c/Users/<you>/Downloads`

#### Verify

- [ ] Second run prints only `have` / `took` lines and no *Blocked* list.
- [ ] `ls papers/open | grep R1` shows the R1 PDF.

#### If a check fails

- `took` missing for a file: the saved name differs; check `papers/papers.tsv` → `browser_name`.
- PDF opens as an HTML page: the publisher served a login page; download again from the article page.

#### Record

Nothing to record. Tick the boxes; `make done id=M01.1`.

### M01.2 Read R1

**Time** 2 h · **Needs** papers/open/R1_*.pdf

#### Do

1. Read R1 sections 2 (device), 3 (calibration), 4 (results).
2. Close the paper. In `phases/00-plan/design.md` → Results, answer in one line each: (1) which axes turn the sample, (2) why the camera never moves, (3) what the mirror test calibrates, (4) why a 5° minimum light–camera angle.

#### Verify

- [ ] Your four answers match README → *The machine* and *Theory and equations* (open them only now).

#### If a check fails

- An answer is wrong: re-read that part of R1 section 2 or 3 and correct the line.

#### Record

The four answers in phases/00-plan/design.md → Results; commit.

### M01.3 Explore the simulator

**Time** 30 min · **Needs** docs/lab.html in a browser

#### Do

1. Open `docs/lab.html`. Drag to orbit; scroll to zoom; double-click to reset.
2. Press ▶ Demo. Drag *Build stage* from 1 to 17 and watch parts appear.
3. Set M4 = 60, M3 = 30. Then M4 = 60, M3 = 25.
4. Calibration lab: hidden table error +0.8°; press *Run calibrate mirror*; then drag *lamp drift* to 0.2 %.

#### Verify

- [ ] M4 60 / M3 30 shows *Specular geometry ✓*; M3 25 does not.
- [ ] Calibration lab: −0.80° WARN before, 0.00° PASS after calibrate; drift 0.2 % → FAIL.
- [ ] Without notes, sketch the machine: M1–M4, light, camera, zero point.

#### If a check fails

- Page blank: open it with Chrome or Firefox (not a preview pane).

#### Record

Optional: sketch photo as `phases/00-plan/sketch.jpg`. Tick the boxes; `make done id=M01.3`.

### M01.4 Decide the parts

**Time** 45 min · **Needs** `PARTS.md` (on GitHub: open it → ✏️)

#### Do

1. Read each part's *why* line in `PARTS.md`.
2. Tick `[x]` the parts you agree with; `status: have` for ones you own; `status: swap` + `note:` for ones you want changed; `status: skip` for ones you won't use.
3. Tools: tick the TLS rows (00 · Plan) you will buy (they have their own total); `have` only for ones you really own. Optional kits: tick the SPC rows (spectral, +$17), MSK rows (colour bands + polarizers, +$30), CAM-04/05 (second camera: no camera moves, +$81), CAL-03 (chrome balls, +$10), ENC-01/03 (drape, only if M21.2 fails) and STA rows (standalone, +$38) only if you want them.
4. Commit (*Commit changes* on GitHub, or `make publish m="M01.4 parts decided"` locally).

#### Verify

- [ ] Stages 01–03 headings in `PARTS.md` read `N/N decided` (nothing left `suggested`).
- [ ] Summary table: *Still to buy* core ≤ the cap (`HARD_CAP` in `tools/bom_check.py`, $630); `make check` prints four `OK`.

#### If a check fails

- A line stays `suggested` after ticking: the box must read `[x]` with no space inside.
- `swap` parts: tell me the replacement, or add it with `python tools/new.py part …`, then `skip` the old one.

#### Record

`PARTS.md` committed. Tick the boxes; `make done id=M01.4`.

## M02 · Software runs on the laptop

Tests, dry runs and the simulated machine work before any hardware. · 0/4 steps done · ~1.3 h hands-on · ~1 wk

### M02.1 Install

**Time** 20 min · **Needs** M00.2 · internet

#### Do

1. Open Ubuntu; `cd ~/projects/gonioreflectometer-open-source`; `source .venv/bin/activate` (M00.2 made both).
2. `git pull` (gets the newest version of the project).
3. `make setup` (again only if `git pull` changed something).
4. `make all` (builds the documents and runs every test: 5 to 15 min).

#### Verify

- [ ] `make all` ends with `passed` and no `failed`, after four `OK` lines from the check.

#### If a check fails

- `python3-venv` missing: `sudo apt install -y python3-venv`, then `make setup`.
- `ERR` lines: each names a file; `make build` then `make check` again.

#### Record

Tick the boxes; `make done id=M02.1`.

### M02.2 Dry run

**Time** 10 min · **Needs** M02.1

#### Do

1. `opengonio check-pose M4=60 M3=30`
2. `opengonio --dry-run move M4=80 M3=25`
3. `opengonio check-pose M4=10 M3=0`

#### Verify

- [ ] First: `"safe": true`, `theta_i` = `theta_r` = 30.0.
- [ ] Second prints `G53 G1 X60.0000 Y205.0000 F600` (grblHAL counts from each home switch: M4 80 − 20, M3 25 + 180).
- [ ] Third: `"safe": false` (light would hit the camera) and exit code 2.

#### If a check fails

- `command not found`: run `source .venv/bin/activate` first.

#### Record

Tick the boxes; `make done id=M02.2`.

### M02.3 Simulated machine

**Time** 20 min · **Needs** M02.1

#### Do

1. `make sim`
2. `opengonio --cal data/sim/try.yaml --sim mirror --sim-error M3=0.8 capture mirror --theta 30 --out data/sim/a`
3. `opengonio --cal data/sim/try.yaml verify data/sim/a`; `opengonio --cal data/sim/try.yaml curve data/sim/a`
4. Open `data/sim/a/curve.svg` in a browser.
5. `opengonio --cal data/sim/try.yaml calibrate mirror data/sim/a`
6. Capture again with `--out data/sim/b` (same `--sim-error`), then verify `data/sim/b`.

#### Verify

- [ ] `make sim` ends with `"result": "ALL PASS"`.
- [ ] First verify: `mirror_peak_error_deg` = −0.8, `result` WARN; the chart peak sits left of the orange line.
- [ ] Second verify: `mirror_peak_error_deg` within ±0.1, `result` PASS.

#### If a check fails

- `ALL PASS` missing: `data/sim/summary.json` → `checks` shows which one is false; run `make test`.

#### Record

Nothing to commit (`data/sim/` is ignored). Tick the boxes; `make done id=M02.3`.

### M02.4 Practice a full measurement

**Time** 30 min · **Needs** M02.3

#### Do

1. `C="--cal data/sim/p.yaml"; G="--sim-gamma 2.2"`
2. `opengonio $C --sim ptfe $G capture dark --out data/sim/dark && opengonio $C calibrate dark data/sim/dark`
3. `opengonio $C --sim ptfe $G capture linearity --out data/sim/lin && opengonio $C calibrate linearity data/sim/lin`
4. `opengonio $C --sim ptfe $G capture white --out data/sim/white && opengonio $C calibrate white data/sim/white`
5. `opengonio $C --sim plastic $G capture inplane --step 10 --out data/sim/plastic`
6. `opengonio $C curve data/sim/plastic && opengonio $C fit data/sim/plastic`; open `fit.svg`.

#### Verify

- [ ] `calibrate linearity` prints `gamma` 2.2 ± 0.1.
- [ ] `fit` prints base_color 0.20 ± 0.02, roughness 0.30 ± 0.02, metallic ≤ 0.05 (the simulated plastic).
- [ ] In `fit.svg` the lines pass through the dots.

#### If a check fails

- `brdf_per_sr` blank / fit error: a calibrate step was skipped; `opengonio $C calibrate show` lists what is missing.

#### Record

This is exactly stage 07 on real hardware. Tick the boxes; `make done id=M02.4`.

## M03 · CAD and printer ready

Printed parts fit first time. · 0/4 steps done · ~1.8 h hands-on · ~1 wk

### M03.1 Order the printer, filament and first tools

**Time** 30 min (+ shipping 3–10 days) · **Needs** `PARTS.md` → 00 · Plan

#### Do

1. Order TLS-01 (enclosed printer for ABS), FIL-01 (black ABS, 4 × 1 kg), TLS-03 hex keys, TLS-06 calipers, plus FRM-06 (M2 screws) and FRM-08 (608 bearings) for the fit test; set them `ordered` with `paid:` in `PARTS.md`.
2. No printer? Skip TLS-01 and send the STL files to a print service or makerspace in black ABS; tell them the settings in M03.3.

#### Verify

- [ ] `python tools/bom_check.py` shows the tools total; TLS-01, FIL-01, TLS-03, TLS-06, FRM-06, FRM-08 are `ordered`.

#### Record

Commit the dated BOM.

### M03.2 Onshape document

**Time** 30 min · **Needs** free Onshape account

#### Do

1. Create document **OpenGonio**; add Variable Studio `OG globals` with the values in `phases/00-plan/design.md` → Onshape set-up.
2. Insert → Import `phases/00-plan/3d/PLAN-01_tolerance_coupon.step`.
3. Import `cad/assembly/opengonio_assembly.step` (whole machine, every part has a model; `cad/README.md` lists them). Real vendor models: `bash scripts/get_cad.sh` → `cad/vendor/`.

#### Verify

- [ ] Coupon imports as one solid (Parts list: 1 part, not a mesh).
- [ ] The assembly opens with the printed deck, lazy Susan, arm, table and both cameras in place.

#### If a check fails

- Imported as a mesh: you picked the .stl; import the .step.

#### Record

Onshape link under Onshape set-up in `phases/00-plan/design.md`; commit.

### M03.3 Print the coupon

**Time** 15 min (+ print 1.5 h) · **Needs** TLS-01 enclosed printer · FIL-01 black ABS · a ventilated room

#### Do

1. Slice `phases/00-plan/3d/PLAN-01_tolerance_coupon.stl`: ABS, nozzle 250 °C, bed 100 °C, door closed, fan ≤ 20 %, 0.2 mm layers, 4 walls, 25 % infill, no supports.
2. Print; let it cool in the closed printer for 10 min (ABS warps if cooled fast).

#### Verify

- [ ] Corners flat on the bed (no lifting); holes round; calipers: coupon length 100.0 ± 0.3 mm.

#### If a check fails

- Short (ABS shrinks ~0.5–0.8 %): set the slicer's XY shrinkage compensation to 100 × 100 / measured length %, reprint.
- Corners lift: clean the bed, add a 5 mm brim, keep the door shut.
- Bottom flare: elephant-foot compensation 0.2 mm.

#### Record

Tick the boxes; `make done id=M03.3`.

### M03.4 Set clearances

**Time** 30 min · **Needs** 5 × M2 × 10 and 1 M2 nut from FRM-06 · FRM-08 608 bearings (3) · 1 M8 bolt with its nut (TBL-05 or TLT-05), if in hand · TLS-03 hex key 1.5 mm · TLS-06 calipers

#### Do

1. Row 1: drive one M2 × 10 into each of the 5 small holes (1.5 → 1.9 mm, one to five units of notch length) with the hex key, slowly, until the head touches; back it out.
2. Pick the smallest hole where the screw goes all the way without splitting the coupon and holds when you pull on it → `m2_tap` (every printed pilot in the machine uses it).
3. Row 2: push a 608 into each of the 3 pockets by thumb. Pick the pocket where it presses in and does not fall out upside down → `pocket`.
4. Row 3, the three holes with a hexagon on top (8.0 / 8.2 / 8.4 mm under 13.0 / 13.3 / 13.6 mm; 1, 2, 3 notches on the edge): push the M8 bolt through each. Smallest hole it turns in freely → `m8_bore`. Drop the M8 nut into each hexagon: smallest one it drops into without force and cannot turn in → `m8_nut`.
5. Row 3, the three small holes between them (2.2 / 2.4 / 2.6 mm): smallest one an M2 screw drops through under its own weight → `m2`.
6. No M8 bolt yet: leave `m8_bore` and `m8_nut` out and do this step again when it arrives, before printing the table post (TBL-07d).
7. Measure the coupon's long side (100 mm as drawn). Enter everything in one line, leaving out what you did not test: `make fit m2_tap=1.7 pocket=22.2 m8_bore=8.2 m8_nut=13.3 m2=2.4 length=99.6`. It refuses a value the coupon does not have and prints the shrinkage to set in the slicer.
8. Once: `.venv/bin/pip install cadquery numpy-stl matplotlib`; then `make parts`.

#### Verify

- [ ] `git status` lists changed `.step` / `.stl` files in `phases/*/3d/`.
- [ ] `make check` prints four `OK`.

#### If a check fails

- Every screw spins loose: print 10 °C hotter (better layer bonding) and reprint the coupon.
- `make parts` import error: the cadquery install failed; re-run the pip line and read its last error.

#### Record

Commit: `make publish m="M03.4 clearances set"`.

> **Safety:** ABS gives off fumes (styrene) while printing: enclosed printer, door shut, in a ventilated room you don't sleep in; open the door only after it cools.

[Sources](../../REFERENCES.md): R1 · R2 · R5 · R6 · R7 · R8 · R47 · R50 · R63 · R64 · R68 · R69 · R79 · R80 · R85 · S3 · S18 · S20 · G1 · G2 · G6 · G7 · G33 · G35 · G36 · G38 · T1 · T4 · T11 · T17 · T35 · T38 · T40 · V19 · V20 · N6 · N12 · N14 · N50 · H28 · H29 · H35 · H44 · H56 · H57 · H58 · H60 · P1 · P15 · P17 · P23 · P31 · P32 · P49 · P53 · P54 · P55 · P57 · P59 · P60 · P61 · P62 · C3 · C12 · K1 · K5 · K19 · L1 · L4 · L9 · L18 · L21 · L22 · L23 · F9 · F10 · F11 · F14 · F15 · F17 · E5
