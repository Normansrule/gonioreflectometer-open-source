# 10 · Colour add-ons (optional)

<img src="../../docs/assets/steps/10.svg" width="100%" alt="Steps of stage 10">

[Design](design.md) · [Parts list](bom.csv) · [3D files](3d/)

## M29 · Spectral sensor (optional kit)

Colour spectrum of the spot at the zero point; camera stays for images. · 0/4 steps done · ~1.8 h hands-on · ~1 wk

### M29.1 Mount

**Time** 30 min (+ print 1 h) · **Needs** SPC-01 AS7341 · SPC-03 print · 2 × M2 × 8 + 3 × M2 × 16

#### Do

1. Print `SPC-03a_spectral_tube.stl`; screw the AS7341 to it (2 × M2 × 8).
2. Clamp it on the camera pillar just above the camera (M2 × 16 into the z 181 pilot); aim at the zero point.

#### Verify

- [ ] Looking down the tube: the zero point is centred.

#### Record

Tick the boxes; `make done id=M29.1`.

### M29.2 Wire and read

**Time** 20 min · **Needs** SPC-02 cable

#### Do

1. SPC-02 cable: SDA (blue) → ESP32-S3 J3-4 (GPIO 1), SCL (yellow) → J3-5 (GPIO 2), VIN (red) → 3V3 lever connector (fed from J1-2), GND (black) → sensor GND lever connector (fed from J3-22) (same bus as the OLED: README → Wiring → 8).
2. `opengonio hub install`; `python -m serial.tools.miniterm /dev/ttyACM1 115200` (the hub's port); type `SPEC?`.

#### Verify

- [ ] Reply `SPEC` + 10 numbers; covering the tube drops all to < 5 % of uncovered.

#### If a check fails

- `ERR`: SDA/SCL swapped, or no 3V3.

#### Record

Wiring check in phases/10-color/design.md → Results.

### M29.3 Aim angle

**Time** 10 min · **Needs** ruler

#### Do

1. Why: the sensor sits above the camera and so looks at the sample from a little higher. The software needs that angle to give each reading its view direction.
2. Measure the height h of the tube axis above the camera axis, at the pillar (mm).
3. Set `spectral.elevation_deg` in `software/config/machine.yaml` to atan(h / 350) in degrees (h = 45 mm gives 7.3; the file ships with 7.0).
4. `make test`

#### Verify

- [ ] `make test` passes.

#### Record

h and the angle in design.md.

### M29.4 Spectral curves

**Time** 45 min · **Needs** PTFE · red paper · blue paper

#### Do

1. `opengonio capture inplane --step 10 --spectral --out data/ptfe_spec`; same for `red_spec`, `blue_spec`.
2. `opengonio curve data/ptfe_spec data/red_spec data/blue_spec`

#### Verify

- [ ] PTFE repeated twice: F1–F8 within 3 %.
- [ ] Red ÷ PTFE highest in F7–F8; blue ÷ PTFE highest in F2–F3.

#### Record

Ratios in design.md; commit.

## M30 · LED bank and polarizers (optional kit)

Polarizers: shine separated from colour. **LED bank BLOCKED**: its driver circuit is unsafe as designed (stage 10 design.md); do not wire or power MSK-01…03 - mark M30.1–M30.3 n/a. Without the bank scans leave out the photometric set. · 0/4 steps done · ~3.8 h hands-on · ~2 wk

### M30.1 Print and fit LEDs

**Time** 2 h (+ print 3 h) · **Needs** MSK-01 LEDs · MSK-04 heatsink · MSK-06 prints

#### Do

1. Print `MSK-06a_led_ring.stl`, `MSK-06b_led_mast.stl`.
2. 7 pre-wired LED stars in slots 1–7 of the ring (slot 8 spare), thermal pad, wavelength written next to each.

#### Verify

- [ ] Ring on the mast at 40° elevation (angle gauge).

#### Record

Tick the boxes; `make done id=M30.1`.

### M30.2 Driver wiring

**Time** 1 h · **Needs** MSK-02 driver · 2 × MSK-03 MOSFET modules · TLS-09 double-sided tape

#### Do

1. **STOP - blocked (stage 10 design.md): skip this step and M30.3; tick them n/a.** The text below is kept for the reviewed design.
2. Both MOSFET modules on the deck beside the controller tray (M2 into spare pilots, or double-sided tape); driver MSK-02 pins up beside them, female jumper ends on its pins.
3. Each LED's + lead → driver +Vo (lever connector); its − lead → one module OUT terminal (screw). Module DC+ / DC− ← driver +Vo / −Vo. Inputs ← ESP32-S3 GPIO 8–14 and 21, input GND ← ESP32-S3 GND. Driver supply switched by the SKR Pico HB output (`M62 P3`).

#### Verify

- [ ] Continuity: each GP pin → its module input; each OUT terminal → one LED cathode.

#### Record

Tick the boxes; `make done id=M30.2`.

### M30.3 Band test

**Time** 15 min · **Needs** `installed_phase: 10` · `lights.multispectral.built: true`

#### Do

1. One band at a time: `opengonio hub send "BAND 0"`, then 1, 2 … up to `opengonio hub send "BAND 7"`; each prints the hub's reply. Then `opengonio hub send "BAND OFF"`.
2. Write down which LED lights for which number and its wavelength (written next to it in M30.1).
3. `opengonio check-pose M4=60 M3=30` (nothing moves).

#### Verify

- [ ] Exactly one LED per command.
- [ ] `"safe": true` with the mast fitted.

#### If a check fails

- `Hub not found`: the cable is in the UART socket, or the hub is not plugged in (the message says which socket).

#### Record

Band → wavelength table in phases/10-color/design.md → Results.

### M30.4 Polarizers

**Time** 30 min · **Needs** MSK-05 film · mirror

#### Do

1. Why: light mirrored off a surface keeps its polarisation; light scattered inside the material loses it. Two crossed polarisers take the mirrored part out, which shows how much of a sample's brightness is surface gloss.
2. Film in the lamp slot; film disc on the lens. Room dark.
3. Mirror at the mirror pose: `opengonio move M4=60 M3=30`; `opengonio light on`.
4. `opengonio frame --exposure-ms 2 --watch 120 --out data/frames/pol_crossed.png`: turn the lens disc until `mean` is lowest and leave it there; the picture is saved when the two minutes end. Note `centre_linear`.
5. Turn the disc 90°: `opengonio frame --exposure-ms 2 --out data/frames/pol_parallel.png`. Note `centre_linear` and `saturated_pct`. `opengonio light off`.
6. `centre_linear` is brightness in proportion to light (dark level removed, camera response undone); `centre_mean` is the raw count and must not be used for the ratio.

#### Verify

- [ ] Crossed ÷ parallel `centre_linear` ≤ 1/20.
- [ ] `saturated_pct` is 0 in the parallel picture.

#### If a check fails

- Parallel picture clipped (`saturated_pct` above 0): a mirror throws the whole lamp into the camera; halve `--exposure-ms` for both pictures.
- Ratio worse than 1/20: film creased, or the disc not at the darkest point; repeat the turn with `--watch`.

#### Record

Both values in design.md; commit.

[Sources](../../REFERENCES.md): R1 · G17 · G28 · G37 · G41 · G42 · G45 · T30 · T52 · T53 · T54 · T55 · V9 · V49 · V50 · V51 · V52 · N9 · N13 · N15 · N16 · N17 · N18 · N19 · N20 · N21 · N22 · N23 · N27 · N37 · N38 · N39 · N40 · N41 · N42 · N43 · N44 · N47 · H10 · H40 · H42 · H59 · L4 · L28 · E8
