# 15 · Standalone (no laptop)

<img src="../../docs/assets/steps/15.svg" width="100%" alt="Steps of stage 15">

Optional kit $71.68 (not in the $630 total)

[Design](design.md) · [Parts list](bom.csv) · [3D files](3d/)

## M40 · Panel screen

OLED shows menu and progress (both modes). · 0/3 steps done · ~1.2 h hands-on · ~1 wk

### M40.1 Order the kit

**Time** 15 min (+ shipping) · **Needs** `PARTS.md` → 15 · Standalone

#### Do

1. Tick and order the STA parts you don't have; mark them `ordered`; print `STA-07a_pi_zero_mount.stl`.

#### Verify

- [ ] Stage 15 has no `agreed` or `suggested` parts left.

#### Record

Commit.

### M40.2 OLED

**Time** 20 min · **Needs** STA-05 OLED · STA-06 jumpers

#### Do

1. OLED SDA → ESP32-S3 J3-4 (GPIO 1), SCL → J3-5 (GPIO 2), VIN → 3V3 lever connector (fed from J1-2), GND → sensor GND lever connector (fed from J3-22). With the AS7341 fitted: plug the OLED into the sensor's second STEMMA QT socket instead (WIRING.md → 8).
2. `opengonio hub install`

#### Verify

- [ ] Screen shows `OpenGonio ready` and the button names.

#### If a check fails

- Blank: address not 0x3C — some boards are 0x3D; change it in `firmware/hub/main.py`.

#### Record

Tick the boxes; `make done id=M40.2`.

### M40.3 Status screen (optional)

**Time** 40 min (+ print 2 h) · **Needs** STA-09 status screen · STA-10 print · FRM-06 M2 screws (4 × 12, 4 × 8) · PWR-20 lever connectors (221-415, 221-413)

#### Do

1. Print `STA-10a_screen_stand` and `STA-10b_screen_bezel`. Before printing, lay the module on the bezel drawing (50 mm window, 4 mm at each short end) and check the display sits inside the window.
2. Module into the stand's pocket, display outward, cable socket through the window behind it; bezel on, 4 × M2 × 8 snug (it presses only the two short ends: stop when the module no longer moves).
3. Stand onto its 4 deck pilots on the NW tile beside the controller tray (M2 × 12), face toward the laptop side; cable out of the open back to the hub.
4. Wire it with the hub add-ons walkthrough (docs/addons.html, WIRING.md → 8): VCC, RST, BL to the 3V3 lever connector; GND to the sensor GND lever connector; CLK J3-6, DIN J3-7, DC J1-11, CS J3-10.
5. `opengonio hub send "SCREEN ON"` (the hub restarts), then `opengonio hub send "SHOW Bench test|line two"`.

#### Verify

- [ ] Screen shows the status lines, and `Bench test` / `line two` after SHOW.
- [ ] Key presses and power changes appear on the screen within 1 s.

#### If a check fails

- Blank, backlight on: CLK / DIN / DC / CS swapped or `SCREEN ON` not sent. Backlight off: BL or VCC not on 3V3.

#### Record

Tick the boxes; `make done id=M40.3`.

## M41 · Pi Zero station set up

Pi drives the SKR Pico over USB and grabs camera frames. · 0/3 steps done · ~1.4 h hands-on · ~1 wk

### M41.1 SD card

**Time** 20 min · **Needs** STA-01 Pi Zero 2 W · STA-02 microSD · Raspberry Pi Imager

#### Do

1. Raspberry Pi Imager → device: Pi Zero 2 W; system: Raspberry Pi OS Lite (64-bit); storage: the microSD.
2. Before writing, edit the settings: hostname `opengonio`; your user name and a password; your WiFi name and password (2.4 GHz: the Pi Zero 2 W has no 5 GHz); SSH on.
3. Write the card, put it in the Pi, power the Pi from a USB charger for this step only (the buck comes in M41.2). The first boot takes about 2 min.
4. Laptop on the same WiFi: `ssh <you>@opengonio.local`.

#### Verify

- [ ] `ssh <you>@opengonio.local` logs in.
- [ ] On the Pi, `date` shows today's date (the Pi has no clock of its own: it takes the time from the network, and job folders are named by it).

#### If a check fails

- `Could not resolve hostname opengonio.local`: wait another minute; then look up the Pi's address in the router's device list and use `ssh <you>@<address>` in every later step.
- No device appears in the router's list: the WiFi name or password in the Imager settings is wrong, or the network is 5 GHz only. Write the card again.
- `Permission denied`: the user name or password differs from the Imager settings.
- `date` is wrong: the Pi has no route to the internet. Runs still work; their folder names carry the wrong time.

#### Record

Tick the boxes; `make done id=M41.1`.

### M41.2 Buck and UART

**Time** 45 min · **Needs** STA-03 buck · STA-04 OTG adapter · TLS-05 multimeter · cut jumpers

#### Do

1. Buck input: adapter unplugged first. A thin red / black pair under the jack's `+` / `−` screws beside the wires already there (before the e-stop, so the Pi stays on when the motors stop).
2. Set the output **before anything is on it**: nothing on the buck output, adapter in, meter (DC volts) on the output terminals; turn the trim screw until it reads 5.1 V (it can start near 24 V: many turns). Unplug the adapter.
3. A powered USB hub on the Pi's OTG port (STA-04) carries the camera(s) and the SKR Pico's USB-C cable.
4. Wire buck output, UART and hub power per WIRING.md → 9: buck 5.1 V → Pi pin 2, buck − → Pi pin 14; Pi pin 8 (GPIO14 TX) → hub J3-16 (GPIO 48), Pi pin 10 (GPIO15 RX) ← hub J3-17 (GPIO 47), Pi pin 6 → hub J3-1 (GND), Pi pin 4 (5V) → hub J1-21 (5V); never with the hub's USB in the laptop at the same time.
5. Adapter in: the Pi boots. Meter on the buck output terminals: 5.05–5.15 V (the Verify line).

#### Verify

- [ ] Buck output 5.05–5.15 V under the Pi's load.

#### If a check fails

- Meter stays at the input voltage while you turn the trim screw: keep turning the same way, many turns; if it never moves, the buck is faulty: do not connect the Pi.
- Reading above 5.25 V with the Pi connected: adapter out at once; set the output again with nothing on it.
- Pi does not boot (no green light): adapter out; check + on pin 2 and − on pin 14 (pins 2 and 14 are on the outer row; pin 1 is the corner marked with a square pad).
- Reading below 5.0 V under load: the buck's input wires are loose under the jack screws, or the buck cannot give the current: check its rating against STA-03 in BOM.md.

#### Record

Tick the boxes; `make done id=M41.2`.

### M41.3 Install the station

**Time** 20 min · **Needs** M41.2

#### Do

1. On the laptop, in the repo folder: `bash scripts/station.sh <you>@opengonio.local`. It copies the last commit of this repo (not uncommitted edits), installs it with its service, and turns the Pi's serial port on.
2. It ends with `Installed. Reboot once for the UART`: `ssh <you>@opengonio.local sudo reboot`, wait 1 min.
3. Running it again later updates the station and keeps its own `machine.yaml` and `calibration.yaml` (the previous install stays in `~/opengonio.prev`).

#### Verify

- [ ] `ssh <you>@opengonio.local journalctl -u opengonio-station -n 30` shows `station ready: NEXT chooses a job, START runs it`.
- [ ] OLED shows `> Mirror check 30` and `ready`.

#### If a check fails

- The log shows an error and the service starting again every 5 s: read the last error line. No controller found: the SKR Pico's USB-C cable is not in the Pi's hub, or the hub has no power. A firmware name that does not match: `controller.firmware` in the station's `~/opengonio/software/config/machine.yaml`.
- Log is fine, OLED stays as it was: the two UART wires are swapped (Pi pin 8 goes to hub J3-16, Pi pin 10 to hub J3-17), or the reboot after the install was skipped.
- A camera error in the log: `ssh <you>@opengonio.local v4l2-ctl --list-devices` must list the camera; set `camera.index` in the station's `machine.yaml` to its number.
- `station.sh` stops at `apt-get`: the Pi has no internet; fix the WiFi (M41.1) and run it again. Nothing measured is lost by re-running.

#### Record

Commit.

## M42 · Job with no laptop

Buttons choose and run a job; images saved on the Pi. · 0/2 steps done · ~30 min hands-on · ~1 wk

### M42.1 Mirror job

**Time** 20 min · **Needs** mirror on the table · laptop off

#### Do

1. Mirror on the table, room dark, laptop closed or away. Motion power on (e-stop released).
2. OLED shows `> Mirror check 30`. If it shows another job, press NEXT until it does.
3. Press START. The machine homes if it has not yet, the lamp comes on, and the OLED counts down `lamp warm-up` from 60 s.
4. It then counts the shots (`1/31` … `31/31`) and ends on `done 31 shots` with the lamp off.

#### Verify

- [ ] OLED shows `lamp warm-up`, then counts shots, then `done 31 shots`.
- [ ] `ssh <you>@opengonio.local journalctl -u opengonio-station -n 30` shows `station: finished Mirror check 30: 31 shots -> ` and the run's folder.

#### If a check fails

- OLED shows an error straight after START and the log line names homing: an axis did not reach its switch. Fix it with the laptop as in M14.1, then press HOME on the keypad (`home failed` there means the same).
- The job stops and the OLED shows the start of an error (it has room for 21 characters): the whole message is in the log, on the line `station: error Mirror check 30: ...`, with the run's folder.
- OLED shows `e-stop: motion power` during a job: motion power dropped. The run is recorded as aborted. Restore power, press HOME, then START.
- Nothing happens on START: the keypad wiring (M09.2) or the hub is off; the log shows no `station: start` line.

#### Record

Tick the boxes; `make done id=M42.1`.

### M42.2 Stop and restart

**Time** 10 min · **Needs** M42.1

#### Do

1. Press START. After the warm-up, when the OLED counts shots, press STOP: the machine stops, the lamp goes off, and the OLED shows `stopped`.
2. Press START again and let it finish. Nothing resumes: the second press starts a new run in a new folder.
3. On the laptop: `ssh <you>@opengonio.local 'grep -H -e aborted -e finished ~/opengonio-data/*/manifest.json'`.

#### Verify

- [ ] One folder's `manifest.json` has `"aborted": "stopped"` and `"finished": false`; a later one has `"finished": true`.
- [ ] The lamp was off between the two runs.

#### If a check fails

- The lamp stays on after STOP: e-stop, then find out why before running unattended again (`cleanup_errors` in that run's `manifest.json` holds any error the lamp switch returned).
- `grep` prints nothing: the station keeps its runs elsewhere; `data_dir` under `station:` in its `~/opengonio/software/config/machine.yaml` names the folder.
- OLED shows `stop failed`: the controller did not answer the stop. Use the e-stop, then check the SKR Pico's USB cable.

#### Record

Tick the boxes; `make done id=M42.2`.

## M43 · Laptop collects and verifies

Laptop only pulls and checks data. · 0/1 steps done · ~15 min hands-on · ~1 wk

### M43.1 Pull and verify

**Time** 15 min · **Needs** M42 folders on the Pi

#### Do

1. Laptop on the Pi's WiFi, in the repo folder: `opengonio pull <you>@opengonio.local` copies every job folder into `data/` (it uses `rsync` when the laptop has it, otherwise `scp`; folders already copied are skipped by `rsync`).
2. `opengonio verify data/*` prints one verdict per folder.
3. `opengonio curve data/<mirror job>` (the folder whose name contains `Mirror_check_30` and whose manifest says finished) writes `curve.csv` and the chart.

#### Verify

- [ ] Mirror job: `"result": "PASS"`, `mirror_peak_error_deg` within ±0.5; chart peak on the orange line.
- [ ] The aborted folder of M42.2 is reported as not finished, with `aborted: stopped`: that is the right answer for it.

#### If a check fails

- `pull` asks for a password every time: `ssh-copy-id <you>@opengonio.local` once.
- `pull` copies nothing: the station's `data_dir` in its `machine.yaml` differs from the laptop's; both must say `~/opengonio-data`.
- A run ended early with `No space left on device` in the log: the SD card is full. `ssh <you>@opengonio.local df -h ~` shows the free space; delete old job folders on the Pi after pulling them.
- `mirror_peak_error_deg` beyond ±0.5 here but within it from the laptop (M19): check first whether the station's `calibration.yaml` is the laptop's. Copy the laptop's `software/config/calibration.yaml` to `~/opengonio/software/config/` on the Pi and restart: `ssh <you>@opengonio.local sudo systemctl restart opengonio-station`.

#### Record

Verify output in phases/15-standalone/design.md → Results; commit.

[Sources](../../REFERENCES.md): H51 · H52 · H53 · H55 · C7 · L30
