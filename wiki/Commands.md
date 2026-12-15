<!-- generated from wiki/src/Commands.md by tools/refs_bib.py - edit the source -->

# Commands

`opengonio --help` lists every command in six groups (start here, set up the boards, move and look, measure, 3D and rendering, standalone station), one line each. A command followed by `--help`, for example `opengonio capture --help`, gives that command's options.

### Try without hardware

```bash
make setup && source .venv/bin/activate     # once; `source …` again in every new terminal
make all                                     # build + check + tests
make ci                                      # replay the GitHub checks on a clean clone (before pushing)
make sim                                     # simulated machine: mirror → calibrate → dark → gamma → white → matte → drift → fit; ends "ALL PASS"
opengonio check-pose M4=60 M3=30             # angles + collision check for one pose
opengonio --sim plastic capture inplane --step 10 --out data/sim/plastic && opengonio curve data/sim/plastic
opengonio scan demo --out demo               # 3D scan pipeline on a synthetic object
```

`--sim MATERIAL` (mirror, ptfe, matte, paper, plastic) runs any `capture` on a simulated machine; `--sim-error M3=0.8` hides an angle error in it, `--sim-drift 0.3` dims its lamp 0.3 % per shot and `--sim-gamma 2.2` makes its camera non-linear, so you can watch `verify` and `calibrate` find them. The [Calibration lab](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/lab.html#calibrate) shows the same thing interactively.

### Measure and calibrate

![Measuring loop: capture, verify, calibrate, curve, fit](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/assets/measure.svg?raw=true)

```bash
opengonio frame --out data/frames/a.png      # stage 06: one picture with the locked camera settings -> brightness (counts and linear), sharpness, a_centre.png (centre, 4 x, ±15 px square); nothing moves
opengonio frame --watch 120                  # the same after printing sharpness and brightness once a second for 2 min (focus the lens; turn a polariser to the darkest)
opengonio frame --exposure-ms 2 --out b.png  # one picture at another exposure (a mirror needs far less than a white tile)
opengonio capture warmup --minutes 10        # stage 06: lamp settle time -> lights.white.warmup_s
opengonio capture mirror --theta 40          # mirror sweep -> data/mirror_40/ (images + manifest.json)
opengonio verify data/mirror_40              # PASS / WARN / FAIL: missing images, angles, lamp drift, saturation
opengonio slip M3                            # axis drift: travel 360°, find the home switch again, 5 rounds (grblHAL; --sim plastic --creep 0.0008 to try)
opengonio vision info                        # which computer-vision functions use OpenCV here and which run on NumPy
opengonio vision highlight data/mirror_40/img_0000.png   # where the highlight sits (sub-pixel), its width, how much is clipped
opengonio vision outline photo.png --background empty.png --out mask.png   # the object's outline: threshold by Otsu's method, specks removed
opengonio vision match scan_car/images/img_0000.jpg scan_car/images/img_0001.jpg   # detail two scan photos share (OpenCV): will photogrammetry hold?
opengonio scan hull --out scan_car --auto-threshold   # the hull with each photo's own outline threshold
opengonio doctor                             # which software is installed: OpenCV (ArUco, HDR), pyserial, COLMAP, LaTeX; versions and gaps
opengonio bringup                            # first connection: are both boards on USB, do they answer, are the settings right (read-only: nothing moves)
opengonio twin move M4=200 --from M4=20      # physics twin: simulate a move (time, lag, torque margin); also: params, plan (whole plan + verdict), compare RUN (needs MuJoCo)
opengonio replica data/scan --fit data/run --out data/replica   # a scanned object for AR / VR: replica.glb + replica.json (what limits how real it looks)
opengonio xr export M4=60 M3=30 --out xr_bundle   # trainer scene for other engines: scene.json + lobe.glb + materials/*.glb + props/*.glb (Unity, Unreal, Godot, three.js)
opengonio curve data/mirror_40               # curve.csv + curve.svg (picture of the run)
opengonio calibrate mirror data/mirror_*     # angle offset -> software/config/calibration.yaml
opengonio capture dark      && opengonio calibrate dark data/dark            # lamp-off level
opengonio capture linearity && opengonio calibrate linearity data/linearity  # camera response (gamma)
opengonio capture white     && opengonio calibrate white data/white          # PTFE at 45:0 -> absolute units
opengonio capture inplane --step 10 --out data/paper && opengonio curve data/paper   # brdf_per_sr column
opengonio fit data/paper                     # base colour, roughness, metallic -> fit.json (+ Blender/Unreal/Unity values), fit.svg
opengonio compare data/paper data/merl/material.binary   # the same fit on a published MERL file, read at this run's angles -> published.json, published.svg
opengonio compare data/paper data/rgl/material_rgb.bsdf    # the same against a file of the RGL material database
opengonio passport make data/paper                       # five small neural networks on the run: model, uncertainty, finish, sentence, next directions, printable card
opengonio passport diff data/chip-jan data/chip-mar       # the same object at two dates
opengonio passport simulate                               # the measuring loop on a simulated surface
opengonio render data/paper                  # that material on a shader ball -> material.glb + material.png (see Rendering)
opengonio render data/paper --mesh scan_out/hull_mesh.ply   # on your scanned object -> hull_mesh.glb
opengonio render demo                        # the whole path on simulated data -> data/render_demo/
opengonio capture isotropic --step 15        # stage 08: out-of-plane set from BRDF angles (inverse kinematics)
opengonio capture adaptive --finest 15       # stage 17: 30° grid, then only between neighbours that differ > 20 % (pass0/, pass1/ …, one curve.csv)
opengonio capture active --budget 96         # stage 17: 32 fixed directions, then 16 at a time where five small networks disagree most (simulated machine only so far)
opengonio capture spin --theta 30            # stage 09: sample spun 0–180° (brushed metal)
opengonio scan hull --out scan_cube --voxel 0.5   # stage 12: silhouettes -> hull.ply + object size
opengonio scan ps --out scan_ball --sphere        # stage 12: photometric stereo -> normals, error on a sphere
opengonio scan hull --out scan_cube --fill-holes   # dark regions inside the outline are object, not background (the result's silhouette_holes says when that matters)
opengonio scan hull --out scan_bowl --voxel 1 --refine   # stage 17: the hull, then hollows cut where the surface pattern agrees between photos (matte, patterned objects)
opengonio scan board --out charuco_board.svg      # stage 11: the ChArUco board (7 x 5, 10 mm squares) as a drawing in mm: print at 100 %, check the 50 mm bar
opengonio scan plan --gloss                  # the scan's photo count with the two extra rings for the roughness map (216 instead of 144)
opengonio scan plan --gloss --sight          # + per ring: can camera and lamp reach the object, and which part is in the way (from the CAD model)
opengonio scan texture --out scan_car --gloss --fit data/swatch --holdout 10   # + a roughness per texel where the photos show a highlight (roughness.png)
opengonio scan texture --out scan_car --holdout 10   # stage 13: the photos onto the hull -> albedo.png, textured.glb; every 10th photo kept out as the check
opengonio calibrate show                     # every value, its date, and what is stale or not measured yet
```

| Mirror run before calibration (`curve.svg`) | Material fit (`fit.svg`) |
|---|---|
| ![Mirror sweep: peak 0.4 degrees left of M3 = M4/2](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/assets/example-mirror.svg?raw=true) | ![Fitted GGX curves through measured points](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/assets/example-fit.svg?raw=true) |

Both from the simulated machine (`make build` regenerates them): the mirror peak sits 0.4° left of the orange line until `calibrate mirror` runs; the fit recovers the simulated plastic (base 0.2, roughness 0.3).

Every run shoots its first pose again at the end (`ref_start.png`, `ref_end.png`); `verify` fails the run if the lamp changed by more than `drift_limit_pct` (2 %). Every `manifest.json` carries `schema`, units and the calibration used, so old data can be re-processed later.

### Flash and move the motors

Full steps (incl. WSL USB): [firmware.md](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/phases/02-controller/design.md). The same commands on Windows, macOS and Linux ([Platforms](Platforms.md)); `bash scripts/controller.sh …` and `bash scripts/hub.sh …` install the tools and call them.

```bash
opengonio controller flash                # how to put grblHAL on the SKR Pico (Web Builder .uf2, drag and drop)
opengonio controller settings             # send firmware/grblhal/settings.txt over USB-C, then list them back
opengonio controller pins                 # output port numbers for machine.yaml lights
opengonio controller test                 # info, home, move, motors off
opengonio hub flash oct                   # MicroPython onto the ESP32-S3 (oct = N8R8/N16R8 module, else plain)
opengonio hub install                     # button hub firmware: copy main.py, restart, PING
opengonio hub send "SCREEN ON"            # one line to the hub, print its reply
opengonio bringup                         # read-only check of both boards
```

### Control app: laptop, desktop, phone, website

```bash
opengonio app --sim mirror                      # browser, simulated machine
                                                # plans on the page: mirror sweep, in-plane grid, isotropic, adaptive, active
opengonio app --window                          # desktop window (pip install "./software[desktop]")
opengonio app --lan                             # + phones and tablets on this Wi-Fi: scan the QR code under Phone (pip install "./software[lan]")
bash scripts/pages.sh                           # once: the website on GitHub Pages (asks before making the repo public)
python software/packaging/build.py              # desktop app for this computer -> dist/OpenGonio-<os>.zip (GitHub builds all three)
```

Layout of the app's page (first visit: "Take the tour" walks through it in seven steps; "Tour" in the header starts it again):

| Where | What |
|---|---|
| Under the header | Four steps (Connect, Home, Capture, Result), one sentence saying what to do next, and one button that does it |
| Three columns | Axes and light; the pose and the camera; Capture, run quality and the list of earlier runs |
| *Result*, a band under the columns | The chosen run: its curve with `verify`'s verdict, its material, its passport. A run that leaves the plane of lamp and camera is drawn as points against the half angle |
| *More tools*, at the bottom | Position trust, physics twin, spectral sensor, session log: closed until opened, and remembered |
| Phone (760 px and narrower) | One section at a time, chosen on the bar at the bottom: Move, View, Capture, Result, More. STOP stays in the header. A capture that ends while another section is open marks the Result tab; the page does not move |

Passport card in the app (under *Result*):

| Button | Does |
|---|---|
| Make passport | Trains five small networks on the run (here, on two processor cores: about 1 s for 91 rows, 1.7 s for 408); nothing moves, and the machine stays free |
| Read aloud | The browser's own voice reads the finish and the sentence; nothing is sent anywhere. Not shown where the browser has no voice |
| Print card | Prints the card alone, dark ink on white. The same card is `passport/card.html` in the run's folder and in its zip |
| Use active plan | Chooses the active plan under Capture |


Each run in the app's list downloads as a zip (↓). The [web version](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/app/index.html) runs the same Python in the browser (Pyodide) on the simulated machine. The optional status screen on the hub shows the machine's state without any app: `SCREEN ON` on the hub's serial port ([hub add-ons](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/addons.html)).

### Standalone mode (no laptop)

[Wiring and setup](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/phases/15-standalone/design.md).

```bash
bash scripts/station.sh aleks@opengonio.local     # once: installs the station on the Pi Zero 2 W
# on the machine: NEXT = choose job, START = run, STOP = abort
opengonio pull aleks@opengonio.local              # later, on the laptop
opengonio verify data/*                           # PASS / WARN / FAIL per job
```

The OLED has room for 21 characters. The station writes one full line per event to its log: `station: start`, `finished`, `aborted` or `error`, each with the job, the reason and the run's folder. Read it with `ssh aleks@opengonio.local journalctl -u opengonio-station -n 30`.

### Publish and update the GitHub repo (Ubuntu)

```bash
# 1. Tools
sudo apt update && sudo apt install -y git python3-venv unzip curl
sudo mkdir -p -m 755 /etc/apt/keyrings
curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg | sudo tee /etc/apt/keyrings/githubcli-archive-keyring.gpg >/dev/null
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" | sudo tee /etc/apt/sources.list.d/github-cli.list >/dev/null
sudo apt update && sudo apt install -y gh

# 2. Log in (workflow scope lets the CI file push)
gh auth login --hostname github.com --git-protocol https --web --scopes workflow
gh auth setup-git

# 3. Unzip (WSL: /mnt/c/Users/<you>/Downloads)
mkdir -p ~/projects && cd ~/projects
unzip -q ~/Downloads/Gonioreflectometer-Open-Source.zip
cd Gonioreflectometer-Open-Source

# 4. Private repo, push, milestones, issues
bash scripts/publish.sh

# 5. Check
gh repo view --web
```

Other account over SSH: `OWNER=<user> REMOTE=git@<host-alias>:<user>/Gonioreflectometer-Open-Source.git bash scripts/publish.sh`

**Every update after that** (pushes, then syncs milestones and issues with `.github/phases.yml`):

```bash
cd ~/projects/Gonioreflectometer-Open-Source

# your own edits (same as: make publish m="…")
bash scripts/update.sh "M05.1 done"

# a new zip (keeps your history; replaces repo files with the zip's)
bash scripts/update.sh "update from new zip" /mnt/c/Users/<you>/Downloads/Gonioreflectometer-Open-Source.zip
# every zip carries the time it was built (.github/build-stamp): one older than the build already here is refused,
# because it would undo the newer work; the same one again is applied with a note. FORCE=1 in front applies an older one anyway.

# make such a zip from this folder (tracked and new files, no data/):
python tools/pack.py pack ~/Gonioreflectometer-Open-Source.zip "what changed"
bash scripts/get_papers.sh
```
