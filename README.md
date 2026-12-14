<img src="docs/assets/screens/hero.webp" width="100%" alt="The OpenGonio website opening: a warm lamp circles three samples (white PTFE, a mirror and printed black plastic); the mirror flashes at the mirror angle and the printed layer lines catch the grazing light">

# Gonioreflectometer-Open-Source

Measures how materials reflect light — the bidirectional reflectance distribution function (BRDF) — and scans objects in 3D. Four motorised axes turn the sample and a lamp around a fixed camera. Runs from a laptop or on its own. Design after [Ansari-Asl et al. (2024)](https://doi.org/10.3390/jimaging10030055).

<p>
<a href="https://normansrule.github.io/gonioreflectometer-open-source/app/"><img src="docs/assets/buttons/app.svg" height="44" alt="Open the app in your browser (simulated machine)"></a>
<a href="https://normansrule.github.io/gonioreflectometer-open-source/"><img src="docs/assets/buttons/website.svg" height="44" alt="Website"></a>
<a href="https://normansrule.github.io/gonioreflectometer-open-source/build.html"><img src="docs/assets/buttons/manual.svg" height="44" alt="Build manual: 25 assembly pages and every step from laptop setup to first measurement"></a>
<a href="https://normansrule.github.io/gonioreflectometer-open-source/wiring.html"><img src="docs/assets/buttons/wiring.svg" height="44" alt="Wiring guide"></a>
</p>
<p>
<b>Explore:</b>&nbsp;
<a href="https://normansrule.github.io/gonioreflectometer-open-source/xr.html"><img src="docs/assets/buttons/trainer.svg" height="44" alt="AR and VR trainer: axis arcs, light paths and the BRDF lobe, 8 lessons (runs in the browser; not yet run on a headset)"></a>
<a href="https://normansrule.github.io/gonioreflectometer-open-source/light.html"><img src="docs/assets/buttons/light.svg" height="44" alt="Slow motion: one beam from lamp to number, and every equation derived"></a>
<a href="https://normansrule.github.io/gonioreflectometer-open-source/lab.html"><img src="docs/assets/buttons/lab.svg" height="44" alt="Lab: interactive physics of the measurement"></a>
<a href="https://normansrule.github.io/gonioreflectometer-open-source/render.html"><img src="docs/assets/buttons/render.svg" height="44" alt="Render: the fitted material on a scanned object, live"></a>
<a href="https://normansrule.github.io/gonioreflectometer-open-source/machine.html"><img src="docs/assets/buttons/machine.svg" height="44" alt="3D machine: move the four axes"></a>
<a href="https://normansrule.github.io/gonioreflectometer-open-source/inside.html"><img src="docs/assets/buttons/inside.svg" height="44" alt="How it works, step by step"></a>
<a href="https://github.com/Normansrule/gonioreflectometer-open-source/wiki"><img src="docs/assets/buttons/wiki.svg" height="44" alt="Wiki: all the detail"></a>
</p>
<p>
<b>Desktop app:</b>&nbsp;
<a href="https://github.com/Normansrule/gonioreflectometer-open-source/releases/latest/download/OpenGonio-windows.zip"><img src="docs/assets/buttons/windows.svg" height="44" alt="Download for Windows (.zip)"></a>
<a href="https://github.com/Normansrule/gonioreflectometer-open-source/releases/latest/download/OpenGonio-macos.zip"><img src="docs/assets/buttons/macos.svg" height="44" alt="Download for macOS (.zip)"></a>
<a href="https://github.com/Normansrule/gonioreflectometer-open-source/releases/latest/download/OpenGonio-linux.zip"><img src="docs/assets/buttons/linux.svg" height="44" alt="Download for Linux (.zip)"></a>
</p>

- **Printed parts, M2 screws and electronic modules.** No soldering, drilling, sawing or crimping.
- **Every part from Digi-Key, Amazon or Adafruit**, each with a 3D model (STEP + STL) in this repo. Prices checked October 2026.
- **Works without hardware.** A simulated machine runs the whole chain; `make sim` ends `ALL PASS`.
- **Honest numbers.** Every claim says whether it is simulated, modeled or measured ([Status](#status)).

## Start here

| I want to | Open |
|---|---|
| Try it now, no hardware | [the app in the browser](https://normansrule.github.io/gonioreflectometer-open-source/app/) or `make sim` ([Software](#software)) |
| Understand it | [how it works](wiki/How-it-works.md) · [glossary](wiki/Glossary.md) · [project map](docs/explore/index.html) (10-step tour) · [slow motion](https://normansrule.github.io/gonioreflectometer-open-source/light.html) · [a neural network, step by step](https://normansrule.github.io/gonioreflectometer-open-source/network.html) ([all of it on one page](https://normansrule.github.io/gonioreflectometer-open-source/derivation.html), [measurement to passport](https://normansrule.github.io/gonioreflectometer-open-source/pipeline.html)) |
| Build it | [parts](BOM.md) · [your parts list](PARTS.md) · [wiring](WIRING.md) · [build steps](#build) · [build book (PDF)](exports/build-book.pdf) |
| Use the results | [commands](wiki/Commands.md) · [rendering](wiki/Rendering.md) · [material passport](wiki/Material-passport.md) · [3D scanning](wiki/3D-scanning.md) · [AR and VR trainer](wiki/XR-training.md) |
| Check the claims | [Status](#status) · [paper (PDF)](paper/build/opengonio.pdf) · [derivations](wiki/Derivations.md) · [platforms](wiki/Platforms.md) · [accessibility](wiki/Accessibility.md) |
| Contribute or report a flaw | [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [repository map](wiki/Repository-map.md) |
| Everything else | [wiki](wiki/Home.md) · [the four axes moving (animation)](docs/assets/screens/rig.webp) |

## Status

**Design stage: no machine has been built or measured yet.** The software, CAD and build steps exist and are tested on a simulated machine; every hardware claim below is a design value until a built machine's run folder backs it. Full evidence table, uncertainty budget and acceptance tests: [evaluation specification](docs/specification/evaluation.md).

| Capability | Evidence today |
|---|---|
| In-plane and out-of-plane BRDF, white light, flat samples ≤ 50 mm | simulated end to end (`make sim`) |
| Absolute BRDF against a polytetrafluoroethylene (PTFE) reference, camera response, lamp drift checks | simulated; uncertainty not characterized |
| Repeatability ≤ 0.1° per axis | modeled (step size); not measured |
| No part collisions over every axis' travel | modeled (CAD sweep + mixed poses) |
| AS7341 spectral readings (8 visible bands + clear + NIR) | not characterized (firmware untested) |
| Colour LED bank (stage 10) | **blocked**: driver circuit unsafe as designed, do not power |
| 3D scan: visual hull; photometric stereo | simulated; photometric stereo needs the blocked LED bank |
| Material passport: finish, one sentence and the next shots, from five small neural networks | simulated; the networks miss the design's accuracy goals and its material classifiers are not trained ([wiki](wiki/Material-passport.md)) |
| 24 V wall adapter, 3 A: 1.3 A peak draw | modeled from listing values |
| Electrical safety | not certified (only 24 V inside the machine: wall adapter with short-circuit protection per its listing, e-stop, limit switch) |

Try it without hardware: `make setup && source .venv/bin/activate && make sim` ends with `ALL PASS`. Installed from a wheel instead of the repository: `opengonio init` puts an editable `machine.yaml` in `~/.config/opengonio/`.

## Cost

<!-- budget:start -->
| Plan (every core part bought) | Still to buy | Have / ordered | Paid so far | Decided | Tools to buy (kept, separate) |
|---:|---:|---:|---:|---:|---:|
| $504.11 | $236.93 | $267.18 | $0.00 | 24/105 parts | $469.76 |

Optional spectral sensor +\$19.90 · Optional standalone kit +\$71.68 · Optional no-switching camera kit +\$90.10 · Optional colour kit (bands + polarizers) +\$114.62
<!-- budget:end -->

**Cost scope.** "Plan" is every core part for the white-light instrument at listed prices (October 2026), before shipping and tax. It leaves out the tools (bought once, kept), the optional kits on the line above, and the laptop.

### At a glance

| | Choice | To the laptop |
|---|---|---|
| Motion board | BTT SKR Pico V1.0 running grblHAL: 4 × TMC2209 drivers, 4 home inputs, lamp and fan outputs | USB-C |
| Button + sensor hub | ESP32-S3-DevKitC-1 (owned) running MicroPython: 2 keypads, motor-power sense, optional OLED / spectral sensor | USB-C |
| Motors | NEMA 17 17HS4401 5-pack for M4 arm, M3 table, M2 tilt (+2 spare) · 17HS08-1004S pancake for M1 spin (both bought) | — |
| Camera | Arducam 12 MP IMX477 USB camera, 16 mm M12 lens at f/8 | USB |
| Light | Citizen COB, Colour Rendering Index (CRI) ≥ 90, 350 mA constant-current driver switched by the SKR Pico | — |
| Power | 24 V 3 A wall adapter with a screw-terminal jack, latching e-stop in its own box, pre-wired limit switch (over-travel) | — |
| Prints | black ABS (cuts stray reflections), enclosed printer, M2 self-tapping screws | — |

Full tables with pictures, buy links and 3D files: **[BOM.md](BOM.md)**. Every wire, pin by pin: **[WIRING.md](WIRING.md)**.

## Build

<!-- next:start -->
**Next step: [M00.1 Install Ubuntu on Windows (WSL)](phases/00-plan/README.md#m001-install-ubuntu-on-windows-wsl)** · 20 min · 0 of 166 steps done
<!-- next:end -->

Each step: **Time · Needs → Do → Verify → If it fails → Record**. `make next` prints the next step; `make done id=M05.1` ticks it and closes its issue. **Pictures:** [build book](docs/build.html) (every printed and bought part in the order it goes on, in 3D, one step per page; [PDF](exports/build-book.pdf) to print) · [power wiring](docs/power.html) (adapter to motor board, drawn as the parts sit on the bench) · [controller wiring](docs/controller.html) (USB, bench motor, keypads, power sense, with flashing and test commands) · [machine wiring](docs/machine.html) (the other motors, endstops, lamp, camera and fan, ending with a whole-machine test) · [hub add-ons](docs/addons.html) (spectral sensor and the status screen) · [wiring guide](docs/wiring.html) (every wire, one at a time).

<!-- phases:start -->
| # | Stage | Milestones | Hours | Done | Cost |
|---:|---|---|---:|---:|---:|
| 00 | [Plan](phases/00-plan/) | M00 Laptop ready, M01 Read and decide, M02 Software runs on the laptop, M03 CAD and printer ready | 7.7 h | 0/16 | $64 |
| 01 | [Power](phases/01-power/) | M04 Order and check power parts, M05 Wire the power, M06 First power-on | 2.7 h | 0/8 | $67 |
| 02 | [Controller and buttons](phases/02-controller/) | M07 Order controller parts, M08 One motor turns from the laptop, M09 Keypads work with the laptop, M10 Controller box closed | 4.9 h | 0/12 | $71 |
| 03 | [Frame](phases/03-frame/) | M11 Print and join the deck, M12 Assemble the frame | 2.8 h | 0/5 | $22 |
| 04 | [Light arm (M4)](phases/04-light-arm/) | M13 Ring drive built, M14 Light arm homes and repeats | 5.4 h | 0/9 | $77 |
| 05 | [Table (M3)](phases/05-table/) | M15 Table axis built, M16 Table homes and repeats | 3.2 h | 0/7 | $24 |
| 06 | [Camera and light](phases/06-camera-light/) | M17 Camera sees the zero point, M18 Lamp on and safe, M19 Mirror test, M20 First reflectance curves | 8.2 h | 0/13 | $116 |
| 07 | [Calibrate → game material](phases/07-calibrate/) | M21 Dark box, M22 Camera response and angle calibration, M23 Brightness calibration, M24 First game material | 4.8 h | 0/11 | $40 |
| 08 | [Tilt (M2)](phases/08-tilt/) | M25 Tilt yoke built and homed, M26 Full isotropic scan | 3.8 h | 0/8 | $9 |
| 09 | [Spin (M1)](phases/09-spin/) | M27 Spin wired and homed, M28 Anisotropic material measured | 2.3 h | 0/5 | $12 |
| 10 | [Colour add-ons (optional)](phases/10-color/) | M29 Spectral sensor (optional kit), M30 LED bank and polarizers (optional kit) | 5.5 h | 0/8 | — |
| 11 | [3D scan: capture](phases/11-scan-capture/) | M31 Scan hardware, M32 Camera position calibrated, M33 First full scan | 2.8 h | 0/8 | $2 |
| 12 | [3D scan: mesh](phases/12-scan-mesh/) | M34 Quick 3D preview, M35 Full mesh | 2.2 h | 0/6 | — |
| 13 | [Material on the 3D model](phases/13-object-material/) | M36 Textures on the mesh, M37 Object in a game engine | 1.8 h | 0/4 | — |
| 14 | [Laptop app](phases/14-laptop-app/) | M38 Control page, M39 Plans, earlier runs, stopping, phone | 5.3 h | 0/6 | — |
| 15 | [Standalone (no laptop)](phases/15-standalone/) | M40 Panel screen, M41 Pi Zero station set up, M42 Job with no laptop, M43 Laptop collects and verifies | 3.4 h | 0/9 | — |
| 16 | [Release](phases/16-release/) | M44 Docs complete, M45 Public release, M50 Publish | 9.7 h | 0/11 | — |
| 17 | [Upgrades (optional)](phases/17-upgrades/) | M46 Adaptive sampling, M47 Space carving, M48 Compare with MERL / RGL data, M49 Battery power, M56 Material passport | 14.2 h | 0/10 | — |
| 18 | [AR and VR training tool](phases/18-xr-training/) | M51 Trainer in the page, M52 Headset bring-up, M53 Platform comparison, M54 Graphics development, M55 Virtual Reality journal paper | 130.8 h | 0/10 | — |
<!-- phases:end -->

## Software

```bash
make setup && source .venv/bin/activate   # once
make sim                                  # simulated machine, ends "ALL PASS"
make all                                  # docs, checks, tests, paper, exports
make ci                                   # the GitHub checks on a clean clone, before pushing
```

**More:** [commands](wiki/Commands.md) · [theory](wiki/Theory.md) · [machine](wiki/Machine.md) · [CAD](wiki/CAD.md) · [joins without tools](wiki/Tools-and-joins.md) · [test materials](wiki/Test-materials.md) · [extend](wiki/Extend.md) · [repository map](wiki/Repository-map.md) · [other software](exports/README.md) · [references](REFERENCES.md) ([APA](wiki/Bibliography.md))

## Website and app

<img src="docs/assets/screens/app-dark.jpg" width="100%" alt="The control app on the simulated machine. Top: the device strip, the step guide, axis sliders, the lamp switch with the colour LED bank shown as blocked, a top view of the pose, the camera frame, the five capture plans, run quality and earlier runs. Under them the result of an active run: its shots against the half angle, the material on a shader ball, and the passport with a finish, one sentence and the directions to measure next">

```bash
opengonio app --sim mirror            # simulated machine in your browser
opengonio app --sim mirror --window   # the same app in a desktop window: pip install "./software[desktop]"
opengonio app                         # the machine over USB (untested: no machine built yet)
opengonio app --lan                   # also phones on this Wi-Fi: pip install "./software[lan]"
```

Website: <https://normansrule.github.io/gonioreflectometer-open-source/> (turn Pages on once with `bash scripts/pages.sh`). Desktop app: unzip and run `OpenGonio` (simulated machine, no hardware needed); the zips for Windows, macOS and Linux appear under [Releases](https://github.com/Normansrule/gonioreflectometer-open-source/releases) with the first release tag. Detail (security, phone pairing, desktop builds): [wiki](wiki/Software.md#website-and-app). Look and feel: [DESIGN.md](DESIGN.md).

## Licence

Hardware CERN-OHL-S-2.0 · software GPL-3.0-or-later · docs CC BY-SA 4.0 ([LICENSE](LICENSE)). Figures are original.
