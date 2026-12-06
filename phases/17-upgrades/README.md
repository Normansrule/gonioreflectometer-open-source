# 17 · Upgrades (optional)

<img src="../../docs/assets/steps/17.svg" width="100%" alt="Steps of stage 17">

[Design](design.md)

## M46 · Adaptive sampling

The same fit from fewer photos: measure a coarse grid, then only where neighbours differ. · 0/1 steps done · ~3 h hands-on

### M46.1 Adaptive capture against the full grid

**Time** 3 h · **Needs** tilt axis built (stage 08) · white reference measured (`opengonio calibrate white`) · a glossy plastic sample

#### Do

1. The plan is part of the software (`software/src/opengonio/plans/adaptive.py`): a 30° grid of BRDF angles first, then the midpoint between every pair of neighbours whose value differs by more than 20 %, at half the spacing, down to `--finest`. A simple refinement rule; [R15] is the reference for adaptive acquisition, not this method.
2. On the simulator first: `opengonio --sim plastic capture adaptive --out data/sim/plastic_adaptive`. It prints the shots per pass and what a regular grid at the finest spacing would cost.
3. On the machine, sample on the table: `opengonio capture adaptive --finest 15 --out data/plastic_adaptive`. Each pass is its own run with lamp warm-up and reference shots: `data/plastic_adaptive/pass0`, `pass1` ….
4. The same run from the control app: *Capture* → *Adaptive* → Finest spacing 15 → *Run capture*. It appears as one run under *Earlier runs*, with the passes inside its folder.
5. `opengonio verify data/plastic_adaptive/pass0 data/plastic_adaptive/pass1`, then `opengonio fit data/plastic_adaptive`.
6. The comparison: `opengonio capture isotropic --step 15 --out data/plastic_full`, `opengonio curve data/plastic_full`, `opengonio fit data/plastic_full`.

#### Verify

- [ ] Every pass verifies `PASS` or `WARN`.
- [ ] Design target, not yet measured on a machine: the three fitted values (base colour, roughness, metallic) within 0.02 of the full-grid fit with at least 3 × fewer shots.
- [ ] Simulator, plastic: 27 shots (20 + 7) against 176, the same fit (0.20, 0.30, 0.00). Best case: the simulated material is exactly the model the fit uses.
- [ ] A matte sample ends after the first pass (20 shots): nothing differs by 20 %.

#### If a check fails

- `adaptive needs the tilt axis`: `installed_phase` in `machine.yaml` is below 8.
- The fit differs from the full grid: a real material is not exactly the model; lower `--ratio` (0.1) or `--finest` (7.5) and compare again. Record both.
- A highlight narrower than 30° that sits between the first pass's poses can be missed. The mirror direction itself (θi = θr, Δφ = 180°) is always on the grid; for an off-mirror highlight (a tilted or structured surface) use the full grid.
- Values without a white reference are relative: the passes are then compared on the linear signal, and `opengonio fit` refuses until `calibrate white` has run.

#### Record

Shot counts and both fits in phases/17-upgrades/design.md → Results; `make done id=M46.1`.

## M47 · Space carving

Concave shapes in the preview. · 0/1 steps done · ~1 h hands-on

### M47.1 Hollows from the surface pattern

**Time** 1 h (+ one scan (M33)) · **Needs** an object with a hollow (a printed bowl) · matte paint in a second colour, or a marker · M33 scan steps

#### Do

1. Why: silhouettes cannot show a hollow; the hull closes a bowl with a lid. A pattern on the surface can: a point on the real surface shows the same piece of pattern in every photo that sees it, a point in the air above the bowl does not.
2. Give the object a matte, irregular pattern: dabs or dots about 1 to 3 mm apart in a second colour. A plain or glossy surface gives nothing to compare, and the step then changes nothing.
3. Scan it as in M33 with `--out scan_bowl` (empty-platter pass first). Leave a dim room light on for both passes, so the hollow never falls to black: the silhouette step takes anything as dark as the empty platter for background.
4. `opengonio scan hull --out scan_bowl --voxel 1 --refine`: the hull as in M34.1, then for every point of its surface a search inward (up to 20 mm; `--max-depth` changes that) for the depth at which the photos agree.
5. It prints `refine` with `points_moved`, `removed_cm3`, `deepest_mm` and `points_without_pattern`. `hull_mesh.ply` and `hull.glb` now carry the hollow; `opengonio scan texture` uses that mesh.
6. Measure the bowl's depth: depth rod of the calipers on the real one; Blender's measure tool on `scan_bowl/hull_mesh.ply` (as in M35.2).

#### Verify

- [ ] Bowl depth in the mesh within 2 mm of the calipers.
- [ ] `make test` passes (`software/tests/test_carve_photo.py`: the same search on a simulated bowl 12 mm deep).

#### If a check fails

- `points_moved` is 0 and `points_without_pattern` is close to `points`: the camera sees no pattern; make it coarser or stronger in contrast.
- A pit or hole in `hull_mesh.ply` where the hollow should be, and `silhouette_holes` above 0: a shadow in the hollow was taken for background. Add `--fill-holes`, or more room light for both passes and scan again.
- The hollow is found in the middle but not near its rim: expected on steep walls (the squares compared are flat); a finer `--voxel` narrows the squares.

#### Record

Both depths and the `refine` numbers in phases/17-upgrades/design.md → Results.

## M48 · Compare with MERL / RGL data

Check against published measurements. · 0/1 steps done · ~3 h hands-on

### M48.1 Compare

**Time** 3 h · **Needs** a material that exists in MERL or RGL [R13][R16]

#### Do

1. Measure it (`capture isotropic`); `opengonio fit`.
2. Fit the published data with the same model (`opengonio.fit.fit`).

#### Verify

- [ ] Fitted roughness within 20 % of the published fit.

#### Record

Both fits + a plot in `phases/17-upgrades/`.

## M49 · Battery power

Run without the wall socket, from a USB-C power bank or a 24 V pack charged over USB-C. · 0/4 steps done · ~4.2 h hands-on · ~1 wk

### M49.1 Power monitor

**Time** 45 min · **Needs** stage 01 power and the ESP32-S3 hub working · INA219 (BAT-05) + STEMMA QT cable (BAT-05b)

#### Do

1. Power off: adapter unplugged. Move the red lead that runs from the jack `+` to the e-stop: jack `+` → INA219 `VIN+`, INA219 `VIN−` → e-stop (lever connector). Now it reads every source.
2. Chain it on the hub's first I²C pair: hub → AS7341 (SPC-02) → INA219 (BAT-05b) → OLED. Female jumper from a hub GND pin to the 24 V `−` lever connector (the INA219 reads bus volts against the hub ground).
3. `opengonio hub install` (copies the new firmware); `python -m serial.tools.miniterm /dev/ttyACM1 115200` (the hub's port); type `SOURCE WALL`, then `BATT?`.

#### Verify

- [ ] `BATT WALL` reads 24.0 ± 0.3 V, about 0.03 A with the motors asleep, `OK` (design.md → Battery power).

#### Record

Idle and homing volts and amps in phases/17-upgrades/design.md → Results.

### M49.2 USB-C bank straight in (Level 1)

**Time** 30 min · **Needs** M49.1 · PD trigger (BAT-02), plug lead (BAT-06), a USB-C bank with a 20 V profile, ≥ 45 W

#### Do

1. Set the trigger's DIP switch to 20 V; plug in the bank; its display must read 20 V (not 5 V).
2. Plug lead into the trigger's screw terminals: red `+`, black `−`. Meter on the plug (T-B1): centre `+`, 20.0 V.
3. E-stop pressed. Adapter out, plug lead into the jack, then release the e-stop. Send `SOURCE USBC <bank Wh>` (the Wh printed on the bank).

#### Verify

- [ ] Home, then one mirror sweep finishes; `BATT USBC` reads 19.5–20.5 V throughout.

#### Record

Bank model, Wh, and the sweep's Wh used in design.md → Results.

### M49.3 24 V pack, charged over USB-C (Level 2)

**Time** 2 h · **Needs** M49.2 · pack (BAT-01), charging module (BAT-03), fuse holder + fuse (BAT-04)

#### Do

1. Pack on arrival (T-B2): 21–25.2 V on its leads; read its label for the protections; note balancing and a thermistor if listed.
2. Charging module, pack **not** connected: trigger out → module in; set output 24.00 V and current limit 1.000 A (its manual); check the LCD (T-B3).
3. Fuse holder on the pack `+`. Lever connectors: node `+` = fuse lead + module out `+` + plug lead `+`; node `−` = pack `−` + module out `−` + plug lead `−`. Never use the pack's own 25.2 V charger.
4. Charge until the module's current falls below 0.1 A at 24.0 V. Then e-stop pressed, plug lead into the jack, release. Send `SOURCE PACK`.

#### Verify

- [ ] Charging stops at 24.0 V (T-B3); `BATT PACK` reads 23.8–24.1 V full; a mirror sweep runs with USB-C both plugged in and unplugged.

#### Record

Charge time from empty, pack volts full and after one sweep, in design.md → Results.

### M49.4 Runtime and warnings

**Time** 1 h · **Needs** M49.3

#### Do

1. T-B4: from full, run mirror sweeps back to back (USB-C unplugged) until the OLED shows CRIT.
2. T-B5: check that CRIT appeared on the OLED and in the app log, and that the run paused after its pose.

#### Verify

- [ ] CRIT at 20.3–20.5 V; the run paused; hours and Wh replace the estimates in design.md.

#### Record

Hours, Wh used and the volts curve (from `BATT?` every minute) in design.md → Results.

[Sources](../../REFERENCES.md): R15 · G11 · G13 · G15 · G31 · G32 · G46 · G47 · G48 · G51 · T3 · T6 · T7 · T16 · T18 · T23 · T24 · T27 · T28 · T29 · T33 · V6 · V32 · V34 · N5 · N11 · N39 · H12
