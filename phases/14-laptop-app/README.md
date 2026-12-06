# 14 · Laptop app

<img src="../../docs/assets/steps/14.svg" width="100%" alt="Steps of stage 14">

[Design](design.md)

## M38 · Control page

Connect, home, jog, see the camera and run a plan from one page in the browser (the app is part of the software: nothing to write). · 0/4 steps done · ~2.3 h hands-on · ~2 wk

### M38.1 Start the app and connect the machine

**Time** 30 min · **Needs** the machine as after stage 07 (homes, mirror test passed) · USB-C to the motor board, camera on USB · M00.4 done once on the simulator

#### Do

1. Status: the hardware side of the app has not been run on a built machine yet (the page says so); every control is tested on the simulator.
2. `opengonio app`. It prints `OpenGonio app on http://127.0.0.1:8747/` and opens the browser (`opengonio app --no-browser` only prints the address; `opengonio app --window` opens its own window and needs `pip install "opengonio[desktop]"`).
3. On the simulator first: *Simulated machine* → *Connect to the simulator*. Try every control of M38.2 to M38.4 there; nothing is powered.
4. *Disconnect* (top bar). Motor power on (e-stop released). *This machine over USB* → *Connect to the machine*.
5. Read the list *What this app talks to*: Motion board, Measuring camera, White lamp, Spectral sensor, Button hub.

#### Verify

- [ ] The *Axes*, *Light* and *Capture* groups appear.
- [ ] `curl http://127.0.0.1:8747/api/state` prints JSON with `"mode": "hardware"`.

#### If a check fails

- Banner *Talking to the machine needs the serial library*: `python -m pip install pyserial`, then *Connect to the machine* again.
- Banner names a port or says nothing answered: close the app, run `opengonio bringup`; it says which board is missing and which manual step fixes it.
- `Address already in use`: an earlier app still runs; close it, or `opengonio app --port 8748`.
- The page stays on *Connect to a machine*: read the banner at the top; it carries the controller's own message.

#### Record

Nothing to record; `make done id=M38.1`.

### M38.2 Home, move and light from the page

**Time** 30 min · **Needs** M38.1 · hands clear of the machine

#### Do

1. *Home all*. Before it, *Move* is refused: the app only trusts positions it has homed.
2. Drag the M4 slider (or type 60 in its number box). The line under the buttons reads `Target: θi …°, θr …°` and warns before anything moves when the machine would refuse the target. *Move*.
3. *Mirror pose* sets the table to half the lamp angle; *Move*.
4. Type 10 for M4 and press *Move*: it is refused.
5. *Light*: switch `white` on, then off. The multispectral line is blocked and says why.
6. Press *Stop* (top bar) once while an axis moves. Then *Home all* again.

#### Verify

- [ ] The pose picture and the four angle tiles (Incidence θi, Reflection θr, Azimuth Δφ, Clearance) follow each move.
- [ ] M4 = 10 is refused with `M4=10.0 outside [20.0, 324.0]` and nothing moves.
- [ ] After *Stop* every move is refused with `M4 is not homed` until *Home all* has run.
- [ ] The lamp follows the switch; after *Stop* it is off.

#### If a check fails

- An axis moves the wrong way or the wrong distance: stop; the settings on the controller differ from the file: `opengonio controller settings`, then `opengonio bringup`.
- Banner `LAMP MAY STILL BE ON`: the controller did not confirm the lamp off; press the e-stop, then find out why (stage 01 wiring).
- *Stop* in the page is a convenience, not the safety function: the e-stop button cuts motor power in hardware.

#### Record

Nothing to record; `make done id=M38.2`.

### M38.3 Camera frame in the page

**Time** 20 min · **Needs** M38.2 · camera in its mount, pointing at the sample

#### Do

1. *Light* → `white` on. Under the pose picture: *Grab frame*.
2. Move the table 2° off the mirror pose, *Grab frame* again.
3. `white` off, *Grab frame* once more.

#### Verify

- [ ] A frame appears with the square of the measured region drawn on it.
- [ ] The frame is brightest at the mirror pose with the mirror on the table.
- [ ] With the lamp off the caption says the frame is dark because the lamp is off.

#### If a check fails

- The frame box shows a message instead of a picture: that is the camera's own error. `exposure not applied` means the camera did not confirm manual exposure (stage 06; on a Mac see the wiki page *Platforms*).
- Wrong camera (the laptop's own): set `camera.index` in `software/config/machine.yaml` (0 is the first camera the system lists), restart the app.

#### Record

Nothing to record; `make done id=M38.3`.

### M38.4 Run a plan and read the result

**Time** 1 h · **Needs** M38.3 · first-surface mirror on the table

#### Do

1. *Home all*. *Capture* → *Mirror sweep* → Specular angle θ = 30 → *Run capture*.
2. Watch the progress line: `<run name>: n of 33 shots` (31 poses, plus a reference shot before and after).
3. When it ends, *Result* shows the verdict and the curve, *Material* the fitted look, *Earlier runs* the run. The line at the bottom says where the runs are saved (`data/app/` unless the app was started with `--data`).
4. In the terminal: `opengonio verify data/app/<run name>`.

#### Verify

- [ ] The verdict in the page and the `"result"` of `opengonio verify` agree.
- [ ] The run folder holds `manifest.json`, `img_0000.png` to `img_0030.png`, `ref_start.png`, `ref_end.png`, `curve.csv`, `curve.json`, `curve.svg`.
- [ ] The peak error shown equals the one from the command-line mirror test of stage 07 within 0.2° (design target, not yet measured).
- [ ] On the simulator the same run ends `PASS` with a peak error of −0.4°: the error hidden in the simulated table.

#### If a check fails

- *Run capture* answers `home first: … not homed`: *Home all*.
- Verdict `WARN` with *saturated* or *dark*: change `camera.exposure_ms` in `machine.yaml`, restart the app, run again.
- Verdict `FAIL`: read the list under the curve; each line is one reason (missing shots, a file changed, the run not finished).

#### Record

Screenshot of the page with the result as `phases/14-laptop-app/page.png`; peak error in the stage results; `make done id=M38.4`.

## M39 · Plans, earlier runs, stopping, phone

Every plan from the page; a stopped run is kept and marked; a phone on the bench as a second screen. · 0/2 steps done · ~3 h hands-on · ~1 wk

### M39.1 Every plan the page offers

**Time** 2 h · **Needs** M38.4 · PTFE reference on the table

#### Do

1. *Capture* → *In-plane grid* → Step 10 → *Run capture*. It takes every reachable pair of incidence and reflection angles from 0° to 80° in the plane of lamp and camera.
2. *Capture* → *Isotropic* → Step 15 → *Run capture*: out-of-plane poses; needs the tilt axis (stage 08).
3. Click a run under *Earlier runs*: its curve, verdict and material come back.
4. *Material* → *Download .glb*; open the file on the website's Render page or in Blender.
5. *Capture* → *Adaptive* → Finest spacing 15 → *Run capture*: the isotropic poses every 30° first, then extra poses only where neighbouring values differ by more than a fifth. The shot count grows pass by pass; the result line gives the total and what a regular grid would cost. Needs the tilt axis and, to decide from the BRDF and not the raw signal, the white reference.
6. Plans the page does not offer (dark, white, linearity, spin) run from the command line: `opengonio capture white --out data/white`.

#### Verify

- [ ] Each run ends with a verdict; `opengonio verify data/app/<run name>` agrees with it.
- [ ] Before the tilt axis is installed the isotropic plan is refused with `isotropic needs the tilt axis (stage 08)`.
- [ ] *Earlier runs* lists the runs, newest first.

#### If a check fails

- *Fit material* stays hidden and the note says `relative values only (no white reference)`: `opengonio capture white --out data/white`, `opengonio calibrate white data/white`, then capture again.

#### Record

Verdicts of the two runs in the stage results; `make done id=M39.1`.

### M39.2 Stop a run; phone as a second screen

**Time** 1 h · **Needs** M39.1 · phone on the same Wi-Fi

#### Do

1. Start *In-plane grid*, Step 5. After about 20 shots press *Stop*.
2. The progress line reads `<run name>: aborted (STOP pressed in the app)`. The folder is kept with the shots taken so far.
3. `opengonio verify data/app/<run name>` answers `FAIL`: `run not finished (status aborted: STOP pressed in the app; …)`. Nothing resumes: *Home all*, then run the plan again from the start.
4. Close the app (Ctrl+C). `opengonio app --lan`. In the page: *Phone* → scan the code with the phone's camera.
5. On the phone, while the laptop runs a plan: *Home all* is refused with `a capture is running (<run name>): wait for it or press STOP`; *Stop* always works. iPhone: Share → *Add to Home Screen*; Android: ⋮ → *Install app*.

#### Verify

- [ ] After *Stop*: lamp off, moves refused until *Home all*, and the stopped run is listed under *Earlier runs*.
- [ ] A phone that has not scanned the code gets the page *Pair this device* and nothing else.
- [ ] On the phone *Stop* is 88 × 44 px and stays at the top while scrolling.

#### If a check fails

- No *Phone* button: the page is open on the phone itself or in the web demo; the button exists only on the laptop that runs the app.
- The dialog says `Start the app with opengonio app --lan`: the app was started without `--lan`.
- The phone cannot reach the address: phone and laptop are on different networks (guest Wi-Fi), or the laptop's firewall blocks port 8747.
- Phone mode uses plain HTTP on the local network: use it on a network you trust (SECURITY.md).

#### Record

Nothing to record; `make done id=M39.2`.

[Sources](../../REFERENCES.md): G52 · T18 · T19 · T20 · T39 · T55 · V47 · V55 · H15 · H27 · H46 · H50
