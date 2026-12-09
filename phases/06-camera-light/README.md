# 06 · Camera and light

<img src="../../docs/assets/steps/06.svg" width="100%" alt="Steps of stage 06">

<img src="../../docs/assets/brdf-lobe.svg" width="100%" alt="Camera and light">

$115.87 · total so far $440.82 / $630

[Design](design.md) · [Parts list](bom.csv) · [3D files](3d/)

## M17 · Camera sees the zero point

Sharp, fixed-exposure image centred on the sample. · 0/5 steps done · ~3 h hands-on · ~2 wk

### M17.1 Camera reaches the software

**Time** 30 min · **Needs** CAM-01 camera · Windows PowerShell (or a Linux laptop)

#### Do

1. WSL's standard kernel has no USB-camera driver, so camera stages run `opengonio` from Windows Python. PowerShell, in the repo folder (`cd \\wsl.localhost\Ubuntu\home\<you>\projects\Gonioreflectometer-Open-Source`):
2. `py -m venv $HOME\og-win; & $HOME\og-win\Scripts\pip install "./software[hw]"`
3. `usbipd detach --busid <SKR Pico busid>` (Windows keeps it as a COM port); set `controller.port: COM5` (your port) in `machine.yaml`.
4. `& $HOME\og-win\Scripts\opengonio status`

#### Verify

- [ ] `status` prints `<Idle|` or `<Alarm|`.
- [ ] `& $HOME\og-win\Scripts\python -c "import cv2; print(cv2.VideoCapture(0).read()[0])"` prints `True`.

#### If a check fails

- `False`: camera index is 1 (laptop webcam is 0); set `camera.index: 1`.
- Linux laptop instead: everything runs natively; `v4l2-ctl --list-devices` shows the camera.

#### Record

Which setup you use in phases/06-camera-light/design.md → Results.

### M17.2 Mount

**Time** 1.25 h (+ print 1 h) · **Needs** CAM-01 camera · CAM-02 lens · CAM-03 prints · TLS-09 utility knife + 400-grit paper

#### Do

1. Order the stage-06 parts ticked in `PARTS.md`, plus CAL-01 PTFE, CAL-02 mirror (stage 07): M17.5–M19 use them. Print `CAM-03a_aperture_stop_f8.stl`, `CAM-03b_camera_plate.stl`, `CAL-06a/b` holders.
2. Camera board on the plate: 4 × M2 × 8 (FRM-06) self-tap into the 6 mm standoffs.
3. Plate on the camera pillar: slide its clamp down to the pilot hole, M2 × 16 self-taps into it; aperture stop in front of the lens.
4. White tile (CAL-01): mark one 100 × 100 mm PTFE sheet into four 50 mm squares (lines at 50 mm both ways); cut each line with the utility knife against a straight edge, 4–6 light passes, never through in one go. Stack 3 squares (9 mm) in the `CAL-06a` holder; sand the top one with 400 grit in circles until evenly matte; blow off the dust, don't touch the face.

#### Verify

- [ ] Tape measure zero point → lens front: 350 ± 2 mm; camera axis level (phone level app on the plate).
- [ ] PTFE stack sits flush with the holder rim; no shiny patches on the top face.

#### Record

Tick the boxes; `make done id=M17.2`.

### M17.3 Focus

**Time** 30 min · **Needs** printed 1 mm grid

#### Do

1. Grid at the zero point, facing the camera, room lights on.
2. `opengonio frame --watch 120 --out data/frames/focus.png` prints `sharpness` once a second for two minutes, then saves one picture. Nothing moves; the motor board is not needed.
3. Turn the lens slowly while the numbers run: `sharpness` rises, peaks and falls. Go back to the peak (the line ends in `best`, or its number is close to `best so far`).
4. Hold the lens and tighten the M12 lock ring; the number must not drop.
5. Open `data/frames/focus.png` at 100 % zoom. To watch the picture itself while turning, use the Windows *Camera* app (or `guvcview` on Linux) first and close it before `opengonio frame`: one program at a time can use the camera.

#### Verify

- [ ] 1 mm lines resolved across the whole image.

#### If a check fails

- `camera: camera 0 did not open`: another program holds the camera, or `camera.index` in `software/config/machine.yaml` is the laptop's own camera (M17.1).
- `camera: exposure not applied …`: the camera kept its automatic exposure; see M17.5.
- `sharpness` hardly changes while you turn: the grid is not in the middle third of the picture.

#### Record

Copy `data/frames/focus.png` to `phases/06-camera-light/focus.png`.

### M17.4 Centre

**Time** 15 min · **Needs** table centre mark

#### Do

1. Table centre mark in view at the zero point, room lights on.
2. `opengonio frame --out data/frames/centre.png`
3. Open `data/frames/centre_centre.png`: the middle 201 × 201 pixels of the picture, magnified 4 ×. The square reaches 15 px (0.5 mm) to each side of the image centre; the four lines point at it.

#### Verify

- [ ] The middle of the mark lies inside the square (within ±15 px of the image centre = ±0.5 mm).

#### If a check fails

- Outside the square: shim the camera board on its standoffs (paper or tape layers), or move the plate's clamp on the pillar; then a new picture (`opengonio frame --out data/frames/centre.png --overwrite`).
- Mark not in the crop at all: it is more than 100 px (3 mm) off; find it in `data/frames/centre.png`.

#### Record

Offset (px) in design.md: in the crop, 4 pixels are 1 camera pixel.

### M17.5 Lock exposure and colour

**Time** 30 min · **Needs** CAL-01 PTFE in its holder (or CAL-07 grey card if you bought it)

#### Do

1. Why: a camera on automatic changes its own brightness, and then no two pictures can be compared. The software sets the exposure (`camera.exposure_ms` in `software/config/machine.yaml`), gain 0 and white balance 5000 K before every picture, and reads them back from the camera.
2. PTFE tile at the zero point under steady room light (no sun on it).
3. `opengonio frame --out data/frames/lock1.png`; wait 60 s; `opengonio frame --out data/frames/lock2.png`.
4. Each prints `camera` (the values the camera reports back), `centre_mean` (brightness of the middle third, 0 to 255) and `saturated_pct`.
5. On Windows the camera takes exposure in steps of a factor 2 (… 7.8, 15.6, 31.3 ms): `camera` → `exposure_ms` is the one applied. Write that value into `machine.yaml`.

#### Verify

- [ ] `centre_mean` of the two pictures differs < 1 %.
- [ ] Neither command ends in `camera: …`.

#### If a check fails

- Drifts on Linux: auto exposure still on; `v4l2-ctl -l` and set `auto_exposure=1`.
- `camera: exposure not applied …` (Windows) or `camera: … could not set manual exposure/gain` (Linux): this camera does not take a manual exposure through this system. On a Mac that is expected (wiki page Platforms).
- `camera` lists `not_applied` with white balance or gain: brightness still compares; colour may shift. Note which.

#### Record

Locked values into `machine.yaml` → `camera:` (`exposure_ms`); commit.

## M18 · Lamp on and safe

Light switches from the laptop, stays cool and steady. · 0/3 steps done · ~1.6 h hands-on · ~1 wk

### M18.1 Lamp assembly

**Time** 1 h (+ print 2 h) · **Needs** LSR-01 COB · LSR-06 holder · LSR-02 driver · LSR-03 heatsink · LSR-04 tape (3M 8810; the Wakefield heatsink comes without it) · LSR-05 print · PWR-15 18 AWG offcuts (2 × 15 cm) · PWR-20 lever connectors · TLS-04 stripper

#### Do

1. Print `LSR-05a_lamp_tube`, `LSR-05b_lamp_cap`. Strip one end of a 15 cm red and a 15 cm black 18 AWG lead (PWR-15) to the length in the holder's instruction sheet; push red into the holder's `+` poke-in, black into `−`.
2. Holder face-down in the body's round seat, wire entries toward the lead groove (the side away from the clamp), leads along the groove. COB into the holder's square seat, light-emitting face down through the window. Thermal tape (LSR-04) on the COB's back; heatsink on top, fins out. Cap on with 4 × M2 × 12, leads through its slot; tighten evenly until the heatsink no longer turns.
3. Lamp clamp onto the arm bar's outer pilot (M2 × 16), aperture facing the zero point.
4. E-stop pressed, adapter unplugged (HE `+` carries motor-power voltage). Driver (LSR-02, NLDD-350HW) into the short frame on the controller tray (double-sided tape). Read which lead colour is which on its label. +Vin lead (bare 5 mm end) under the SKR Pico HE `+` screw (terminal marked 12/24V); −Vin lead under HE `−` (terminal marked IO23; output port from M08.2, normally `M62 P4`).
5. Driver +Vo / −Vo leads → one lever connector each on the tray → two chains of 5 male–female jumpers along the arm (slack for 20–324°) → lever connectors at the lamp → the holder's red (+) / black (−) lead. Jumper ends into lever connectors: plug cut off, stripped 11 mm, folded double. DIM lead alone in a 2-way lever connector (open = on; never tie it to −Vin).

#### Verify

- [ ] Each lead holds when tugged (poke-in locked, levers closed).
- [ ] Polarity checked with the meter before power: +Vo lead → holder red lead beeps.

#### Record

Tick the boxes; `make done id=M18.1`.

### M18.2 Switch and heat

**Time** 20 min · **Needs** TLS-05 temperature probe · `installed_phase: 6`

#### Do

1. Why: the lamp is switched by the motor board's heater output. This checks the switch, and that the LED stays cool enough on its heatsink.
2. Temperature probe on the COB's case, as close to the LED as it reaches.
3. `opengonio light on` (the command returns at once; the lamp stays on).
4. Wait 10 min, read the temperature, `opengonio light off`.
5. Then on and off 5 ×, a few seconds apart.

#### Verify

- [ ] Lamp follows every command.
- [ ] COB case ≤ 70 °C after 10 min.

#### If a check fails

- Lamp always on: driver −Vin on GND instead of HE `−` (the terminal marked IO23). Never lights: −Vin on HE `+`, or +Vo / −Vo swapped.
- Above 70 °C: switch off. Thermal tape (LSR-04) missing or not pressed flat between COB and heatsink (M18.1).

#### Record

Temperature in phases/06-camera-light/design.md → Results.

### M18.3 Warm-up time

**Time** 15 min (+ 10 min run) · **Needs** PTFE tile or grey card · room dark

#### Do

1. Why: an LED dims a little as it heats. The software waits `warmup_s` after switching the lamp on before it measures; this finds that time.
2. Lamp cold (off for 10 min). PTFE tile or grey card at the zero point, room dark.
3. `opengonio capture warmup --minutes 10 --out data/warmup`: it homes, moves to 45:0 (lamp 45° from the camera, sample facing the camera), switches the lamp on, takes a picture every 10 s for 10 min and switches the lamp off.
4. It prints `settle_s` (from this time on every picture stays within 0.5 % of the last one), `change_pct` (first picture against the last) and the line to set.
5. Set `lights.white.warmup_s` in `software/config/machine.yaml` to the value in the printed `set` line.
6. Then one picture with the lamp on (the machine is still at 45:0): `opengonio light on`, wait `warmup_s`, `opengonio frame --out data/frames/ptfe_lamp.png`, `opengonio light off`.

#### Verify

- [ ] `settle_s` ≤ 300.
- [ ] `saturated_pct` is 0 on the lamp picture: a clipped white tile cannot be the white reference (M23.1).

#### If a check fails

- Longer: thermal pad missing or driver current too high (check LSR-02 is the 350 mA part).
- `saturated_pct` above 0: halve `camera.exposure_ms` and take the lamp picture again. Every calibration of stage 07 must use the final value.

#### Record

`settle_s`, `change_pct` in design.md; commit.

## M19 · Mirror test

First real data proves the angles are right. · 0/3 steps done · ~3 h hands-on · ~1 wk

### M19.1 Mirror sweeps

**Time** 30 min · **Needs** CAL-02 mirror · CAL-06b holder (print)

#### Do

1. Mirror in `CAL-06b_mirror_holder`, clamped on the table.
2. `opengonio capture mirror --theta 20`, then `--theta 40`, then `--theta 60`.
3. `opengonio verify data/mirror_20 data/mirror_40 data/mirror_60`
4. `opengonio curve data/mirror_40`; open `data/mirror_40/curve.svg`.

#### Verify

- [ ] Each `mirror_peak_error_deg` between −0.5 and +0.5.
- [ ] The chart's peak sits within one dot of the orange line.

#### If a check fails

- Same sign every time: table zero offset — fixed in M22.2.
- No clear peak: mirror not facing the camera at M3 = 0; reseat the holder.

#### Record

Three errors in phases/06-camera-light/design.md → Results; commit.

### M19.2 Slip check

**Time** 30 min · **Needs** M19.1 passed · grblHAL controller (the probe reads the home-switch pins)

#### Do

1. `opengonio slip M4`, then `opengonio slip M3` (5 rounds each: 360° of travel, then the home switch is found again).
2. Copy `creep_pct` and the spread of `measured_deg` into `slip:` in `software/config/machine.yaml` (`creep_sd` = 2 × the larger |creep| ÷ 100; `switch_sd_deg` = spread with the belt off load, at least 0.02); `make build`.
3. Set `slip.mode: probe`.

#### Verify

- [ ] No round reports `"event"`; the command exits 0.
- [ ] `measured_deg` of every round within ±0.1.

#### If a check fails

- `step loss`: tension the belt, tighten the pulley set screw, lower that axis's acceleration in `tools/grblhal_settings.py` (`make build`, `opengonio controller settings`); repeat.
- `switch not found`: the probe search is `pulloff_deg + max_correct_deg`; check `$27` = 2 and the flag still enters the switch.
- FluidNC board: keep `slip.mode: rehome` (no probe); skip the measurement and note it in design.md.

#### Record

Both JSON reports in phases/06-camera-light/design.md → Results; commit.

### M19.3 Physics twin against the machine

**Time** 2 h · **Needs** `pip install "opengonio[twin]"` · kitchen scale (1 g) · the machine homed, stage 07 done

#### Do

1. `opengonio twin params`: note the ASSUMED lines.
2. Weigh the bought parts that ride on moving axes (tilt motor, spin motor, lamp head). Put the grams in `MEASURED_G` in `tools/twin_model.py`; `make cad`.
3. App → *More tools* (bottom of the page; the *More* tab on a phone) → Physics twin → *Simulate the whole plan* for the in-plane plan: note the verdict, the motion time and the peak torque. (Command line: `opengonio twin plan --plan inplane`.)
4. Capture the same plan on the machine: `opengonio capture inplane --step 10 --out data/twin_check`. The run's record stores how long each move took (`move_s`).
5. `opengonio twin compare data/twin_check` (or open the run in the app: the line under the curve).
6. Set the twin's lost-step prediction for that plan against the events found in M19.2.

#### Verify

- [ ] Move-time mismatch ≤ 0.3 s RMS after the overhead is removed (design target, not yet measured).
- [ ] The twin predicts lost steps if and only if M19.2 found lost-step events.

#### If a check fails

- `Not compared: … simulated machine`: the capture ran with `--sim` or in the app's simulated mode; capture on the hardware.
- `Not compared: no timing`: the run was recorded by an older version; capture again.
- Large mismatch: check the firmware rates and accelerations still equal `twin.yaml` (`make test`).
- Twin says no lost steps but M19.2 found some: belt tension or a loose pulley; the twin has no belt model.

#### Record

Mismatch, weighed masses and the comparison in the stage results; commit.

## M20 · First reflectance curves

Two real materials measured and pictured. · 0/2 steps done · ~40 min hands-on · ~1 wk

### M20.1 Paper

**Time** 20 min · **Needs** matte printer paper

#### Do

1. Clamp the paper flat on the table, room dark, lamp warmed up.
2. `opengonio home`
3. `opengonio capture inplane --step 10 --out data/paper` (moves through the in-plane poses and takes a picture at each; do not touch the machine).
4. `opengonio verify data/paper`
5. `opengonio curve data/paper`; open `data/paper/curve.svg` in a browser (from Windows: `\\wsl$\Ubuntu\home\<you>\projects\gonioreflectometer-open-source\data\paper`).
6. Before the run you can see what the physics twin expects for the motion: `opengonio twin plan --plan inplane`.

#### Verify

- [ ] verify: `lamp_drift_pct` within ±2, `result` PASS.
- [ ] Chart: flat-ish curves; centre_mean ÷ cos(θr) varies < 15 % for θr ≤ 60° at a fixed θi (from `curve.csv`).

#### If a check fails

- Drift FAIL: raise `warmup_s`; check the lamp heatsink.

#### Record

`curve.csv` + `curve.svg` → `phases/06-camera-light/paper_*`.

### M20.2 Glossy plastic

**Time** 20 min (+ 7 min run) · **Needs** acrylic sheet or flat LEGO plate

#### Do

1. Clamp the acrylic sheet or LEGO plate flat on the table, room dark.
2. `opengonio plan inplane --step 10` prints what the run will do: 78 poses, 6.5 min at 5 s per pose.
3. `opengonio capture inplane --step 10 --out data/plastic` (do not touch the machine until it has finished).
4. `opengonio verify data/plastic`
5. `opengonio curve data/plastic`; open `data/plastic/curve.svg`.
6. A glossy surface throws a narrow bright spot toward the mirror direction: each curve has a peak where paper (M20.1) was flat.

#### Verify

- [ ] Each θi curve peaks at θr = θi ± 10° (chart).
- [ ] `lamp_drift_pct` within ±2.

#### If a check fails

- `result` WARN with `saturated` shots: the peak clips at this exposure. Those rows read `clipped` in the `valid` column of `curve.csv` and carry no value; the peak position still shows.
- `refused: data/plastic already holds a run`: choose another `--out`, or add `--overwrite` (the old run is moved aside).

#### Record

`curve.csv` + `curve.svg` → `phases/06-camera-light/plastic_*`; commit.

> **Safety:** Don't stare into the lamp. Before touching a motor plug or a screw terminal: press the e-stop and unplug the adapter.

[Sources](../../REFERENCES.md): R1 · G12 · T32 · V1 · V2 · V3 · V4 · V5 · V7 · V8 · V9 · N3 · N11 · N24 · N25 · N45 · N46 · N47 · H13 · H14 · H15 · H49 · K1 · K2 · K3 · K4 · K5 · K6 · L6 · L21 · L22 · L23 · L25 · L26 · L27 · L28 · L29
