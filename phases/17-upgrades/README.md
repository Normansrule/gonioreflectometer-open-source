# 17 · Upgrades (optional)

<img src="../../docs/assets/steps/17.svg" width="100%" alt="Steps of stage 17">

[Design](design.md)

## M46 · Adaptive sampling

The same fit from fewer photos: measure a coarse grid, then only where neighbours differ. · 0/1 steps done · ~3 h hands-on

### M46.1 Adaptive capture against the full grid

**Time** 3 h · **Needs** tilt axis built (stage 08) · white reference measured (`opengonio calibrate white`) · a glossy plastic sample

#### Do

1. The plan is part of the software (`software/src/opengonio/plans/adaptive.py`): a 30° grid of BRDF angles first, then the midpoint between every pair of neighbours whose value differs by more than 20 %, at half the spacing, down to `--finest`. A simple refinement rule; [R15] is the reference for adaptive acquisition, not this method.
2. On the simulator first: `opengonio --sim plastic --all-axes capture adaptive --out data/sim/plastic_adaptive` (`--all-axes`: the simulated machine gets the tilt axis whatever `machine.yaml` says is built). It prints the shots per pass and what a regular grid at the finest spacing would cost.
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

**Time** 3 h · **Needs** tilt axis built (stage 08) · white reference measured (`opengonio calibrate white`), so the values are absolute · a piece of a material that is in the MERL database [R13] or the RGL material database [R16] · that material's file, downloaded by you: MERL `.binary` (research and academic use: read the database's notice) or RGL `_rgb.bsdf` (read that database's terms)

#### Do

1. Choose a database material you can get a flat piece of (the database's list names them). Your piece is not the one they measured: batch, finish and wear differ, and the result will show it.
2. Put its file in `data/merl/`. A whole file is 34,992,012 bytes (three tables of 90 × 90 × 180 numbers).
3. Measure your piece: `opengonio capture isotropic --step 15 --out data/merl_piece`, then `opengonio verify data/merl_piece`, `opengonio curve data/merl_piece`, `opengonio fit data/merl_piece`.
4. `opengonio compare data/merl_piece data/merl/<material>.binary` reads the published table at your run's own angles, fits it with the same model, and prints both fits, `roughness_ratio` and `agree`. It writes `published.json` and `published.svg` into the run's folder.
5. The file has three colour channels and the camera one grey channel: the default compares with their mean; `--channel g` takes green alone.
6. The RGL material database [R16] works the same way: put the material's `_rgb.bsdf` file in `data/rgl/` and give that file to `opengonio compare`. The spectral files (`_spec.bsdf`) are not read. The reader follows the database authors' loader step by step; it has been run on files written by the tests only, not yet on a file of the database: treat the first result as a check of the reader too.

#### Verify

- [ ] `"agree": true`: the two roughness values are within 20 % of each other (`roughness_ratio` between 0.8 and 1.2).
- [ ] `published.svg`: your points (scaled by one factor) follow the published lines at each lamp angle.

#### If a check fails

- `not a MERL BRDF file`: the download stopped early or the file is something else; compare its size with the number above.
- `neither a MERL BRDF file (.binary) nor an RGL material file`, `cut short`, or `a spectral file`: the wrong or an incomplete download; for RGL take the file whose name ends in `_rgb.bsdf`.
- `only … rows have data`: the run's angles lie where the table is empty (near grazing). Measure with lamp and view angles of 75° or less.
- `"agree": false`: report it as it is. Look at `rms_pct_of_peak` under `measured` and `published`: when the three-number model fits neither curve well, its roughness says little, and `curve_rms_pct_after_scaling` (your curve against theirs, no model) is the number to quote.
- The run was captured without a white reference: roughness can still be compared; base colour cannot.

#### Record

`published.json` and `published.svg` copied into `phases/17-upgrades/`, the material's name and where your piece came from in design.md → Results; commit. Do not commit the `.binary` or `.bsdf` file.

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

## M56 · Material passport

A run becomes a passport: a finish, one sentence, a printable card and the directions to measure next. Five small networks, written from scratch, also choose the shots of a capture. · 0/3 steps done · ~3 h hands-on

### M56.1 Passport of a run

**Time** 30 min · **Needs** a finished run with poses out of the plane of lamp and camera (M46.1 or `opengonio capture isotropic`), or the simulator · white reference measured (`opengonio calibrate white`) for roughness and the glTF file; the finish and the sentence come without it

#### Do

1. What it is (`wiki/Material-passport.md`): five networks of [3, 8, 6, outputs] are trained on the run's rows. Their mean is a model of the surface, their spread says where the run is thin. A rule on the model gives the finish; the lobe and material classifiers of the design are not trained (they need the MERL tables [R13]).
2. Simulator first, no hardware: `opengonio --sim plastic --all-axes capture active --budget 96 --out data/sim/plastic_active`, then `opengonio passport make data/sim/plastic_active`. About 3 s and 1 s on a two-core computer.
3. It writes `data/sim/plastic_active/passport/`: `passport.json`, `card.html` (open it in a browser; print it or save it as PDF), `description.txt` and the five networks in `ensemble/`. With a white reference also `material.gltf`, `unity_material.json` and `unreal_material.json`.
4. On the machine: `opengonio passport make data/plastic_adaptive` (the run of M46.1).
5. In the control app: choose a run under *Earlier runs*, then *Make passport* in the *Result* band. *Read aloud* speaks the sentence with the browser's own voice; *Print card* prints the card alone.
6. Read `passport.json`: `scan` (`simulated`, `relative`, `left_out`), `coverage.enough`, `finish`, `features.highlight_resolved`, and `stages` (what each entry rests on).

#### Verify

- [ ] `passport.json` exists; `scan.samples` plus `scan.left_out` equals the run's shots.
- [ ] Simulator: `scan.simulated` is `true`, the sentence starts with `Simulated:` and the card says `Simulated machine: not a measurement`.
- [ ] A mirror sweep or a small in-plane grid gives `coverage.enough: false` and no finish: expected, the run looks at one small part of the hemisphere.
- [ ] Not yet measured on a machine: whether the finish agrees with a gloss meter or with the eye. Its bounds are design values. Record what you see.

#### If a check fails

- `… rows with a finite reflectance value; a passport needs at least 16`: the run is too small, or most photos were clipped or masked: `opengonio verify` the run.
- `has no curve.csv or measurements.csv`: run `opengonio curve` on the run's folder first (adaptive and active runs write it themselves).
- `"highlight_resolved": false`: too few shots near the mirror direction to tell how wide the highlight is; `highlight_note` gives the count. Capture more there (a larger `--budget` for the active plan).
- `pbr` is empty and `pbr_missing` names the white reference: run `opengonio capture white`, `opengonio calibrate white`, then capture again.

#### Record

The sentence, the finish and `fit.r2_log` in phases/17-upgrades/design.md → Results; `make done id=M56.1`.

### M56.2 Active capture

**Time** 2 h · **Needs** tilt axis built (stage 08) · white reference measured (`opengonio calibrate white`) · a glossy plastic sample · the full grid of M46.1 (`data/plastic_full`) for the comparison

#### Do

1. The plan is part of the software (`software/src/opengonio/plans/active.py`): 32 fixed directions first (12 near the mirror direction, 12 in between, 8 near grazing), then 16 at a time where the five networks, trained on the shots so far, disagree most, until `--budget` shots are spent. [R15] is the reference for choosing shots from what is measured, not this method.
2. On the machine, sample on the table: `opengonio capture active --budget 96 --out data/plastic_active`. Each round is its own run with lamp warm-up and reference shots: `data/plastic_active/pass0`, `pass1` ….
3. The same run from the control app: *Capture* → *Active* → Shots 96 → *Run capture*.
4. `opengonio verify data/plastic_active/pass0 data/plastic_active/pass1` (every pass), then `opengonio fit data/plastic_active` and `opengonio passport make data/plastic_active`.
5. The comparison: `opengonio passport make data/plastic_full`.

#### Verify

- [ ] Every pass verifies `PASS` or `WARN`.
- [ ] `active.json`: `shots` is the budget or less, `stopped_by` is `budget`, and `mean_spread` is lower in the last round than in the first.
- [ ] Design goal, not shown yet: the same R² from 5 times fewer shots than an even grid. One simulated run (satin surface, one seed): 64 shots 0.93 against 0.25; 192 shots 0.96 against 0.80 (`opengonio passport simulate`).
- [ ] Not run on a machine yet. Record both passports' finish and `fit.r2_log`, and both fits.

#### If a check fails

- `active needs the tilt axis`: `installed_phase` in `machine.yaml` is below 8.
- `the loop needs at least 48 shots`: raise `--budget` (32 fixed directions and one chosen round).
- Values without a white reference are relative: the rounds are then chosen on the linear signal. The finish still comes; roughness and the glTF file do not.

#### Record

Shot counts, `mean_spread` per round and both finishes in phases/17-upgrades/design.md → Results; `make done id=M56.2`.

### M56.3 Change between two dates

**Time** 30 min · **Needs** two runs of the same object with the same plan, made at two dates (or before and after sanding or waxing one half of a chip)

#### Do

1. `opengonio passport make` on both runs, then `opengonio passport diff data/chip-jan data/chip-mar`.
2. It prints `delta_gloss`, `delta_roughness`, `delta_highlight_width_deg`, `finish_levels`, `delta_e` (CIE 1976 distance in CIELAB, colour rows only) and a `verdict`.

#### Verify

- [ ] The same run against itself gives `no change found`.
- [ ] Not yet tried on changed samples: the limits (gloss share 0.01, roughness 0.05, colour 2.0) are first guesses. Record what the command says for a changed and an unchanged chip.

#### If a check fails

- `cannot compare`: one run covers too little of the hemisphere for a finish.
- `delta_roughness` empty: one run has no white reference. `delta_highlight_width_deg` empty: the width is not resolved, or there is no highlight, in one run.

#### Record

The command's output for both cases in phases/17-upgrades/design.md → Results; `make done id=M56.3`.

[Sources](../../REFERENCES.md): R15 · G11 · G13 · G15 · G31 · G32 · G46 · G47 · G48 · G51 · T3 · T6 · T7 · T16 · T18 · T23 · T24 · T27 · T28 · T29 · T33 · V6 · V32 · V34 · N5 · N11 · N39 · H12
