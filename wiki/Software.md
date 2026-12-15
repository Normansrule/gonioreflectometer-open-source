<!-- generated from wiki/src/Software.md by tools/refs_bib.py - edit the source -->

# Software

Python package `opengonio` ([software/](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/software)). Motion: grblHAL on the BTT SKR Pico over USB-C (FluidNC ESP32 boards also supported); the ESP32-S3 hub reads keypads and sensors.

``` bash
make setup && source .venv/bin/activate
make sim                                   # simulated machine, ends "ALL PASS"
opengonio check-pose M4=60 M3=30           # angles + collision check
opengonio --sim plastic capture inplane --step 10 --out data/sim/plastic
opengonio curve data/sim/plastic           # reflectance curve
```

- Laptop mode: the laptop runs jobs. Standalone mode: a Pi Zero 2 W runs them; `opengonio pull` + `opengonio verify` bring data back.
- `make all`: rebuild docs, checks, tests.

## Website and app

One look, two places: the website explains the instrument, the app drives it. Both are plain HTML, CSS and JavaScript with no build step, and share one set of design tokens (`docs/og/`).

**Website** ([`docs/`](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/index.html), published with GitHub Pages by `.github/workflows/pages.yml`; turn it on once with `bash scripts/pages.sh`; also opens from a local server). The first screen is a Web Graphics Library (WebGL) render of three samples (white PTFE, a mirror and printed black ABS) under one lamp that circles on its own and follows your pointer or the arrow keys, shaded with the same model the software fits. Scrolling on pins the whole CAD assembly in place and builds it: its parts fly in from an exploded view, then each axis plays in turn and the view swings round behind the fixed camera, with the captions changing as you go (the motion uses the same rotations as the CAD clash check). After that you can drive each axis with a slider, and the big numbers count up. Below that: the machine, how a measurement happens, real outputs of the simulated machine, the evidence table, and the eighteen build stages. [`docs/lab.html`](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/lab.html) keeps the interactive tools: the machine simulator, the BRDF explorer, the calibration lab and the 3D-scan planner. [`docs/render.html`](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/render.html) shows the path to computer graphics: the fitted material on a shader ball or the scanned object, live in WebGL with the same GGX as the fit, measured vs fitted curves, and a `.glb` download (data: `make render`, simulated). Two step-by-step guides: [`docs/wiring.html`](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/wiring.html) (one wire per step) and [`docs/build.html`](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/build.html) (the build book: the CAD parts one step at a time).

**App** (`opengonio app`, stage 14). Connect, home, jog each axis (or drag the lamp in the top view), switch the lamp, grab a camera frame, run a mirror sweep, in-plane grid, isotropic, adaptive or active set, and read `verify`’s verdict, the curve, the material and the [material passport](Material-passport.md) of any run in a band under the controls. A strip under the header shows each device (motion board, camera, lamp, spectral sensor, button hub) as simulated, connected, offline or not built yet; the sensors panel holds a spectral reading (simulator only for now), run-quality figures and a log of the session. STOP (or Esc) is always live; the colour LED bank stays blocked. On the simulated machine everything works; on a real machine it uses the same code as the command line and is **untested**, because no machine has been built yet.

``` bash
make setup && source .venv/bin/activate         # once
opengonio app --sim mirror                       # simulated machine in your browser (materials: mirror, ptfe, matte, paper, plastic)
pip install "./software[desktop]" && opengonio app --sim mirror --window   # the same app in a desktop window (pywebview)
opengonio app                                    # the machine over USB (untested)
pip install "./software[lan]" && opengonio app --lan   # also phones and tablets on this Wi-Fi: scan the QR code under Phone
opengonio render demo                            # measure -> fit -> scan -> .glb + pictures, simulated (data/render_demo/)
opengonio render data/<run> --mesh scan_out/hull_mesh.ply   # your fit on your scan -> .glb for Blender / Unity / Unreal
```

The app listens on `127.0.0.1:8747` only and refuses requests from other web pages and other host names; runs go to `data/app/` (`--data` to change). Each run in the list has a download button (↓): the whole run folder as a zip. Under a run’s curve, **Material** shows its fit on a shader ball (or why it can’t be fitted) and saves it as a `.glb`. With `--lan` it also listens on the Wi-Fi address: a phone or tablet must first open the pairing address (the QR code under **Phone**), which sets a cookie; without it every request is refused, other host names are refused, and STOP works from every paired device. On the phone, Share → Add to Home Screen (iPhone) or Install app (Android) keeps it as an app.

**Desktop app.** Pushing `software/` or a version tag builds `OpenGonio-windows.zip`, `OpenGonio-macos.zip` and `OpenGonio-linux.zip` with PyInstaller (`software/packaging/`); a tag (`bash scripts/release.sh NN`) attaches them to the release. Runs go to `~/OpenGonio/runs`. The apps are not code-signed: Windows asks “More info → Run anyway”, macOS “right-click → Open” the first time. Built on GitHub’s runners; only the Linux build has been run here.

**On the machine itself:** the optional 2 in status screen on the ESP32-S3 hub shows motor power, keys, supply, the laptop link and the run lines without any app ([hub add-ons](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/addons.html)). Its application programming interface (API) is a few JavaScript Object Notation (JSON) endpoints, listed at the top of [`software/src/opengonio/app/server.py`](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/software/src/opengonio/app/server.py).

## Other software this project uses

`opengonio doctor` lists what is installed, with versions, and what is missing.

| Software                                                    | Needed for                                                                                                                                                                                                 | Install                            | Without it                                                                                                  |
|-------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------|-------------------------------------------------------------------------------------------------------------|
| NumPy, PyYAML                                               | everything                                                                                                                                                                                                 | with `pip install opengonio`       | does not run                                                                                                |
| OpenCV (Open Source Computer Vision Library)                | USB camera control, High Dynamic Range (HDR) merge, ChArUco marker calibration, image files other than PNG; faster and cleaner outlines and highlight checks (`opengonio vision`), matching of scan photos | `pip install "opengonio[hw]"`      | simulator and PNG still work; outlines and highlight checks run on NumPy; no real camera, no photo matching |
| pyserial                                                    | USB link to the motor board and the hub                                                                                                                                                                    | `pip install "opengonio[hw]"`      | simulator only                                                                                              |
| pywebview                                                   | control app in its own window                                                                                                                                                                              | `pip install "opengonio[desktop]"` | the app opens in the browser                                                                                |
| segno                                                       | QR code to pair a phone                                                                                                                                                                                    | `pip install "opengonio[lan]"`     | type the address by hand                                                                                    |
| MuJoCo                                                      | physics twin: rigid bodies and stepper drives (`opengonio twin`, the app’s Physics twin panel)                                                                                                             | `pip install "opengonio[twin]"`    | no twin; everything else works                                                                              |
| COLMAP                                                      | dense 3D reconstruction from the scan photos                                                                                                                                                               | from colmap.github.io              | visual hull only                                                                                            |
| CadQuery                                                    | regenerating the printed parts                                                                                                                                                                             | `pip install cadquery`             | use the STEP and STL files in the repository                                                                |
| LaTeX (latexmk, biber), pandoc                              | paper PDF, Word and wiki exports                                                                                                                                                                           | system packages                    | `make paper` and `make export` are skipped                                                                  |
| Node.js                                                     | tests of the website’s JavaScript (offline copy, AR / VR page, the render page’s file handling)                                                                                                            | nodejs.org                         | those tests are skipped                                                                                     |
| GitHub Actions                                              | the automated checks, the website, the wiki and the desktop app builds on every push                                                                                                                       | runs on GitHub; nothing to install | run `make all` and `make ci` by hand                                                                        |
| A WebXR browser (Edge on HoloLens 2, Browser on Meta Quest) | AR and VR training in a headset                                                                                                                                                                            | on the headset                     | the trainer runs in the page                                                                                |

OpenCV is checked by `software/tests/test_opencv.py` on synthetic images: the HDR merge returns linear radiance from gamma-encoded frames, a rendered ChArUco board calibrates a camera, and image files keep RGB order. The camera itself needs the hardware.

## Computer vision on the photos

`software/src/opengonio/vision.py`; every function is tested on synthetic pictures with a known answer (`software/tests/test_vision.py`), and where OpenCV and NumPy both run they must agree.

| Task                                                                                | With OpenCV                                                                                                                         | Without                                                                          | Used by                                                                               |
|-------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------|---------------------------------------------------------------------------------------|
| Outline of the object in a photo                                                    | difference from the empty-backdrop photo, Gaussian blur, Otsu’s threshold (Otsu, 1979), opening and closing, connected parts        | 5 × 5 mean, the same threshold, connected parts in Python (slow on large photos) | `opengonio vision outline`, `opengonio scan hull --auto-threshold`                    |
| Highlight: centre to a fraction of a pixel, full width at half height, clipped part | blur, brightest point, the part around it above half height, image moments                                                          | the same on arrays                                                               | `opengonio vision highlight`; the control app’s Photos card, for every photo of a run |
| Detail shared by two scan photos                                                    | ORB corners (Rublee et al., 2011), ratio test, RANSAC on the fundamental matrix; under 30 kept matches photogrammetry will struggle | not available                                                                    | `opengonio vision match`                                                              |

Limits: synthetic pictures only so far, no photo from the machine. The outline needs the object to differ from the backdrop by more than 8 grey levels. A clipped highlight still gives a centre, not a height. The Photos card reads at most 400 photos of a run.

## References

Otsu, N. (1979). A threshold selection method from gray-level histograms. *IEEE Transactions on Systems, Man, and Cybernetics*, *9*(1). <https://doi.org/10.1109/TSMC.1979.4310076>

Rublee, E., Rabaud, V., Konolige, K., & Bradski, G. (2011). ORB: An efficient alternative to SIFT or SURF. *Proceedings of the IEEE International Conference on Computer Vision*. <https://doi.org/10.1109/ICCV.2011.6126544>
