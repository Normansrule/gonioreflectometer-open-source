# 11 · 3D scan: capture

<img src="../../docs/assets/steps/11.svg" width="100%" alt="Steps of stage 11">

<img src="../../docs/assets/scanner.svg" width="100%" alt="3D scan: capture">

$2.33 · total so far $504.11 / $630

[Design](design.md) · [Parts list](bom.csv) · [3D files](3d/) · [Tests](test.csv)

## M31 · Scan hardware

Scan camera fixed at 650 mm, object held securely; nothing on the measuring side moves. · 0/4 steps done · ~1.5 h hands-on · ~1 wk

### M31.1 Print risers and scan plate

**Time** 10 min (+ print 3 h) · **Needs** SCN-03 prints

#### Do

1. Slice with the printer profile from M03 (black ABS, enclosed). Print the three risers `SCN-03a`, `SCN-03b`, `SCN-03c` (STL files in `phases/11-scan-capture/3d/`), flat side down.
2. Print `SCN-03d_scan_camera_plate_15.stl` with its clamp channel upright.
3. Print a second `CAM-03a_aperture_stop_f8.stl` (the scan lens gets its own f/8 stop).
4. Pick the riser that puts the middle of your object at the zero point: support surface below the zero point = 60 mm − riser height. Write that number into `scan.platter_offset_mm` in `software/config/machine.yaml`.

#### Verify

- [ ] Risers sit flat on the platter.
- [ ] Scan plate: its face leans 15° to its clamp channel (phone level app: 75° on the face with the channel vertical).

#### If a check fails

- Riser rocks: elephant's foot on the first layer; scrape the edge flat with a knife or reprint with the bed 5 °C cooler.
- Plate angle off by more than 1°: it warped; reprint with a brim.

#### Record

Tick the boxes; `make done id=M31.1`.

### M31.2 Mount the scan camera

**Time** 45 min · **Needs** scan post at x = 674.4 (M12.1) · 4 × M2 × 8 + 1 × M2 × 16 (FRM-06) · CAM-04 camera + CAM-05 lens (optional kit), or the measuring camera moved here

#### Do

1. The scan post stands on the outrigger at x = 674.4 mm since M12.1 (lens 650 mm from the zero point, 15° down).
2. Camera board on the scan plate's standoffs (4 × M2 × 8); plate on the post, M2 × 16 into its pilot: lens centre 168 mm above the zero point (318 mm above the deck), looking 15° down.
3. Focus on the zero point (M17.3 method) and lock the lens; aperture stop on.
4. Plug it in; `machine.yaml` → `scan.camera_index` = its index (usually 1); `opengonio scan plan`.

#### Verify

- [ ] `scan plan` prints `two_cameras: true` and both clearances > 0.
- [ ] Scan camera image: zero point within ±15 px of centre; the measuring camera is not in the picture.
- [ ] 1 mm grid resolved at the zero point.

#### If a check fails

- Measuring camera visible at the bottom edge: raise the scan camera (bigger `scan.camera_elevation_deg`, re-check with `scan plan`).
- One-camera option (no CAM-04/05): move the measuring camera to this post, refocus, set `scan.camera_index` = `camera.index`; move it back and redo M17.3–M17.5 before measuring BRDFs.

#### Record

Index, height and the clearance numbers in phases/11-scan-capture/design.md → Results.

### M31.3 Putty hold (S3)

**Time** 20 min · **Needs** SCN-01 putty · 100 g object · SCN-02 ChArUco mat: a print of `charuco_board.svg` (`opengonio scan board --out charuco_board.svg`; print at 100 % on matte paper)

#### Do

1. Press a pea-sized ball of putty (SCN-01) onto the riser, press the object onto it, and lay the ChArUco mat (SCN-02) flat on the platter at the object's foot.
2. `opengonio home`, then `opengonio move M2=80` (the steepest tilt the scan uses is 85).
3. Spin three turns: `opengonio move M1=180`, `opengonio move M1=-180`, three times.
4. Compare a picture after turn 1 with one after turn 3 at the same pose (control app, `opengonio app` → *Frame*): look at where the mat's corners sit.

#### Verify

- [ ] Mat corners move ≤ 1 px between turn 1 and turn 3.

#### If a check fails

- Corners moved: more putty, or a lower object; anything over `scan.object_max_radius_mm` (55 mm) or 100 g is outside what this step tests.

#### Record

S3 in `phases/11-scan-capture/test.csv`.

### M31.4 Practice the scan in simulation (no hardware)

**Time** 15 min · **Needs** laptop with the software (M02.1)

#### Do

1. `opengonio scan plan`: read the plan. 144 views in 5 rings (camera 20°, 35°, 50°, 65°, 80° above the platter: 36 + 36 + 36 + 24 + 12 pictures); the lamp stays at M4 = 30; the object turns on M1 and tilts on M2 (first view M2 = 85, last M2 = 25).
2. `opengonio scan demo --out data/sim/scan_demo`: a simulated 30 mm ball is photographed, carved into a visual hull and its surface directions found by photometric stereo.
3. Open `data/sim/scan_demo/visual_hull.ply` in Blender (File → Import → Stanford PLY) or drag it onto the Render page's viewer.

#### Verify

- [ ] `scan plan` prints `"views": 144`, `"two_cameras": true` and both clearances above 0.
- [ ] `scan demo` prints `visual_hull_equiv_radius_mm` within 1 mm of `sphere_radius_mm` (30.0).
- [ ] The file opens as a ball.

#### If a check fails

- Clearance ≤ 0: `scan.camera_elevation_deg` in `software/config/machine.yaml` was changed; the scan camera's picture would include the measuring camera.
- `command not found`: `source .venv/bin/activate` first.

#### Record

Nothing to record; `make done id=M31.4`.

## M32 · Camera position calibrated

Every photo's pose known to 0.3 mm. · 0/2 steps done · ~50 min hands-on · ~1 wk

### M32.1 ChArUco board

**Time** 20 min · **Needs** CAL-04 print + glass

#### Do

1. `opengonio scan board --out charuco_board.svg` writes the board the calibration looks for (7 × 5 squares of 10 mm, 7 mm markers) as a drawing in millimetres.
2. Open `charuco_board.svg` in a browser and print it on matte paper at 100 % (scale *100* or *Actual size*, never *Fit to page*).
3. Calipers: the bar under the board is 50.0 mm, one square 10.0 mm.
4. Glue the print flat under the picture-frame glass (CAL-04): no bubbles, no curl.

#### Verify

- [ ] Square size = 10.0 ± 0.1 mm (calipers).

#### If a check fails

- Bar not 50 mm: the printer scaled the page. Set the scale to 100 % and print again; do not correct it in software.

#### Record

Tick the boxes; `make done id=M32.1`.

### M32.2 Calibrate

**Time** 30 min · **Needs** board on the platter

#### Do

1. Why: the scan needs to know where the camera sits relative to the platter, more exactly than the drawing says. The board gives that: its corners are known to 0.1 mm.
2. Board on the platter, flat, pattern up; even room light, no glare on the glass.
3. `opengonio scan calibrate --out scan_cal`: it homes, moves through 12 poses of the scan plan and takes one picture at each.
4. It prints one line: `reprojection RMS … px; pose fit … deg / … mm over … views -> scan_cal/scan_calibration.yaml`.
5. Set `scan.calibration` in `software/config/machine.yaml` to `scan_cal/scan_calibration.yaml`.

#### Verify

- [ ] S1 reprojection RMS ≤ 0.5 px; S2 ≤ 0.2° and ≤ 0.3 mm (both printed).

#### If a check fails

- S1 high: blurry board → refocus; board not flat → re-glue.
- `only … usable board views (need >= 6)`: the board is not seen whole in enough poses; more light, no glare, board in the middle of the platter.

#### Record

S1, S2 in `test.csv`; commit.

## M33 · First full scan

144 photos (plus the photometric set with the optional LED bank), unattended. · 0/2 steps done · ~25 min hands-on · ~1 wk

### M33.1 Background pass

**Time** 10 min (+ ~15 min) · **Needs** empty platter with the riser

#### Do

1. Why: the software finds the object's outline by comparing each picture with the same view of the empty platter.
2. Riser on the platter, no object, room lights as they will be for the scan. Lamp warmed up (60 s).
3. `opengonio home`
4. `opengonio scan run --background --out scan_cube` (144 pictures: the machine tilts and turns through all 5 rings with the lamp at M4 = 30).
5. Do not touch the riser, the lamp or the room lights between this pass and M33.2.

#### Verify

- [ ] `ls scan_cube/background | wc -l` prints 144.

#### If a check fails

- Fewer than 144 files: the run stopped; read the last line it printed, fix it, and run again with `--overwrite`.
- Move refused as unsafe: the tilt axis is not homed, or `scan.rings` asks for a view below the tilt limit.

#### Record

Tick the boxes; `make done id=M33.1`.

### M33.2 Cube scan

**Time** 15 min (+ ~20 min) · **Needs** printed 40 mm cube · putty

#### Do

1. Cube on the riser with putty, one face toward M1 = 0, centred by eye on the platter's axis.
2. `opengonio scan run --out scan_cube` (same 144 views, now with the object; pictures go to `scan_cube/images/`).
3. When it ends, open three pictures from different rings at 100 % zoom.

#### Verify

- [ ] `ls scan_cube/images | wc -l` prints 144; with the LED bank (M30), `scan_cube/ps/` has the photometric set.
- [ ] No image blurred at 100 % zoom.

#### If a check fails

- Blurred pictures: the object wobbles after each move; more putty, a lower riser, or a lighter object.
- Object leaves the picture in the top ring: it is taller than the riser choice allows; use a shorter riser and update `scan.platter_offset_mm`.
- Bright glints on the cube: glossy objects need the matte spray of M35.3 for the shape pass.

#### Record

Folder name in phases/11-scan-capture/design.md → Results.

[Sources](../../REFERENCES.md): S9 · S12 · S14 · S20 · G4 · G39 · V7 · V8 · V9 · V10 · V11 · V12 · V13 · V14 · V15 · V16 · V17 · V18 · V25 · V27 · V30 · V48 · V50 · V51 · V53 · V54 · V55 · H49 · K1 · K2 · K5
