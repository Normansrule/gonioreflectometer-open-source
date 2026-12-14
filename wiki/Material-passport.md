<!-- generated from wiki/src/Material-passport.md by tools/refs_bib.py - edit the source -->

# Material passport

Small neural networks, written from scratch with NumPy, turn a run of the machine into a “material passport”: a reflectance model with its uncertainty, a finish level, rendering parameters, one sentence in plain words, the next directions to measure, and the change since an earlier scan. Status: design and simulation; nothing here has been measured on a machine.

The website page [Neural network, step by step](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/network.html) shows the same mathematics by hand: one sample forward, the error back, the weights moved, with every number. [The whole calculation on one page](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/derivation.html) has all 18 equations with their derivation, then three rounds in a row with every number; it prints as a PDF. [From one measurement to a passport, every step](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/pipeline.html) follows one row through every stage below, with numbered equations and every number: the encoding (three to choose from; the package uses half and difference angles), the working scale and logarithm, five networks trained in the browser, forward and backward pass, the decode back to a reflectance, then planner, lobes, finish, parameters, sentence and passport, saying at each stage what is a rule today.

## What is built

| Stage                                                                                              | State                                                                                                       | Where the result comes from today                                                                                                                                                                                            |
|----------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 0 · Encode: direction pair → half and difference angles (Rusinkiewicz, 1998); log(1 + reflectance) | Built, tested                                                                                               | `passport/halfdiff.py`                                                                                                                                                                                                       |
| 1 · Five networks \[3, 8, 6, outputs\], tanh; mean = model, spread = uncertainty                   | Built, tested                                                                                               | `passport/ensemble.py`                                                                                                                                                                                                       |
| 2 · Next-view planner                                                                              | Built; chooses the shots of `opengonio capture active` and of the app’s Active plan. Simulated machine only | `passport/planner.py`, `plans/active.py`                                                                                                                                                                                     |
| 3 · Lobe classifier (diffuse, transition, highlight)                                               | Not trained                                                                                                 | The percentile rule that defines its labels                                                                                                                                                                                  |
| 4 · Material classifier (finish, metallic, substance)                                              | Not trained                                                                                                 | Finish: rule on the share of light in the brightest 1 % of directions. Metallic: the model fit. Substance: empty                                                                                                             |
| 5 · Parameter networks                                                                             | Not trained                                                                                                 | The project’s GGX fit (`opengonio fit`)                                                                                                                                                                                      |
| 6 · Sentence                                                                                       | Built                                                                                                       | Fixed rules, 30 named colours (CIELAB)                                                                                                                                                                                       |
| 7 · Passport                                                                                       | Partly                                                                                                      | `passport.json`, `description.txt`, a printable card (`card.html`), `material.gltf` with Unity and Unreal values, change between two passports; in the app: made, read aloud, printed. No audio file, no QR code, no library |

Stages 3 to 5 learn from the 100 materials of the MERL database (*MERL BRDF Database*, n.d.), which each user downloads; the files are not part of this repository. The network code they need (softmax and sigmoid outputs, cross-entropy, class weights) is written and checked against finite differences.

## The network

| Item              | Choice                                                                                                                                                                    |
|-------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Layers            | Fully connected. Row j of a weight matrix holds every weight into neuron j; column 0 is its bias weight, on a constant input of 1                                         |
| Hidden activation | tanh (default), sigmoid, rectified linear unit (ReLU), leaky ReLU                                                                                                         |
| Outputs           | linear with squared error; softmax with cross-entropy; sigmoid with binary cross-entropy. The error signal that starts the backward pass is output − target for all three |
| Start weights     | Xavier spread for tanh and sigmoid, He spread for the ReLUs; biases 0; same seed, same weights                                                                            |
| Training          | Mini-batch stochastic gradient descent (SGD); shuffle every epoch; early stopping on rows not trained on; the weights of the best epoch are kept                          |
| Files             | Text, 17 significant digits (a double comes back exactly)                                                                                                                 |
| Check             | Backpropagation against finite differences for every activation and every output kind (`tests/test_passport_network.py`)                                                  |

## Changes from the design, and why

| Design                                                           | Built                                                                   | Reason (measured on simulated runs)                                                                                                          |
|------------------------------------------------------------------|-------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------|
| Patience 10, at most 150 epochs                                  | Patience 40, at most 400 epochs, batch 8                                | The design’s numbers assume about 2,000 weight updates per epoch. A run of a few hundred rows gives about 40                                 |
| Targets: log(1 + reflectance)                                    | The same, then standardised like the inputs                             | With raw targets a matte surface (values 0.15 to 0.23) was not learned within the epochs                                                     |
| Validation rows                                                  | The rows a network’s bootstrap resample did not draw                    | No extra split of a small run                                                                                                                |
| Features on the whole hemisphere                                 | Within 75° of the normal                                                | The machine does not go further; beyond it the networks would be guessing                                                                    |
| Finish bounds 10, 25, 50, 85, 97 %                               | 1.4, 2.6, 11, 37.4, 57.5 %                                              | The same bounds carried into the 75° range with the simulated surface model (a test recomputes them). Design values still; not tuned on data |
| Top 16 by score                                                  | Top 16, each pick marking its neighbours down                           | Sixteen shots in one spot teach little                                                                                                       |
| Colour difference CIEDE2000                                      | CIE 1976 distance in CIELAB                                             | Simpler; stated in the output                                                                                                                |
| Highlight width: spread of the half angle over the brightest 1 % | Half angle at half height, given only when the run’s shots can carry it | The design’s number did not follow the surface (Highlight width, below)                                                                      |
| Targets in the run’s own units                                   | Brought to a middle value of 0.2 before the logarithm                   | A run without a white reference (camera signal, hundreds of counts) and the same run with one gave different finishes; now the same          |

## Results so far (simulated surfaces, not measurements)

| Check                                                                                            | Result                                                                                  | Design goal                                            |
|--------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------|--------------------------------------------------------|
| One network, training rows                                                                       | R² 0.998                                                                                | –                                                      |
| Five networks, half of the reachable directions (611), asked about the other half, satin surface | R² of log reflectance about 0.78                                                        | ≥ 0.99: not met                                        |
| Spread against real error, same case                                                             | Rank correlation about 0.5                                                              | ≥ 0.6: not met                                         |
| Loop against evenly spread shots, satin surface, one seed                                        | 64 shots: 0.93 against 0.25. 192 shots: 0.96 against 0.80. 256 shots: 0.90 against 0.77 | Same R² from 5 times fewer shots: not shown by one run |

- A handful of directions (the mirror direction, forward scattering near grazing) carry nearly all of the error. A scan that misses them reads the highlight low, and with it the finish.
- The loop’s first 32 shots include 12 near the mirror direction; the evenly spread plan has almost none. Part of the gap in the last row is that choice, not the loop.
- Reproduce the last row: `opengonio passport simulate --surface 0.3 0.45 0 --budget 256`.
- The numbers in this table were made with targets in the surface’s own units. `passport make` and the capture loop now bring every run to a middle value of 0.2 first (table above); the simulation command does not yet, so it differs from the capture loop in that one step.

## Use

``` bash
opengonio capture active --budget 96 --out data/plastic   # the networks choose the shots (or any other plan)
opengonio passport make data/plastic                # -> data/plastic/passport/
opengonio passport diff data/chip-jan data/chip-mar   # the same object at two dates
opengonio passport simulate                           # the measuring loop on a simulated surface
```

In the control app: run any plan, then **Make passport** in the Result band ([layout](Commands.md#control-app-laptop-desktop-phone-website)).

| File in `passport/`                                            | Holds                                                                                            |
|----------------------------------------------------------------|--------------------------------------------------------------------------------------------------|
| `passport.json`                                                | Every result, and under `stages` what each rests on                                              |
| `card.html`                                                    | The passport as one printable page: no script, nothing fetched. Print it, or save it as PDF      |
| `description.txt`                                              | The sentence                                                                                     |
| `material.gltf`, `unity_material.json`, `unreal_material.json` | Base colour, metallic, roughness from the GGX fit. Written only for a run with a white reference |
| `ensemble/net-511.txt` … `net-515.txt`                         | The five networks                                                                                |

Input: the run’s `curve.csv` (one channel), or a `measurements.csv` with `theta_in, phi_in, theta_out, phi_out` in radians and `red, green, blue` in 1/sr. Colour names need the second.

What the passport says about its own run (`scan`, `coverage`):

| Entry                         | Meaning                                                                                                                                                                                                                   |
|-------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `scan.simulated`              | `true`: made on the simulated machine, so nothing in the file is a measurement. The sentence then starts with “Simulated:” and the card says so at the top. `null`: the folder does not say                               |
| `scan.relative`               | `true`: no white reference. Shapes and ratios (finish, gloss share) are given; levels (peak, base, roughness, metallic, the glTF file) are not                                                                            |
| `scan.left_out`               | Rows without a usable value (clipped, masked, not a number): counted, not used                                                                                                                                            |
| `coverage.enough`             | `false`: the rows span less than 30° of half angle, 20° of difference angle or 30° of the angle about the half-way direction (a mirror sweep, a small in-plane grid). No finish is given; `diff` answers “cannot compare” |
| `features.highlight_resolved` | `false`: the run’s shots cannot carry the highlight’s width (table below); `highlight_width_deg` is then empty                                                                                                            |

## Highlight width

The design’s width is the spread of the half angle over the brightest 1 % of directions. On the standard grid that set is a fixed share of the grid, and the number read about 1° for every glossy surface tried (0.84°, 0.67°, 0.99° for roughness 0.25, 0.30, 0.45). It is replaced by the half angle at which the highlight falls to half its height above the floor: cut in the plane of incidence at lamp-to-camera angles of 30°, 60° and 90°, the median of the three.

Simulated surfaces, three noise seeds each (degrees; not measurements):

| Roughness      | True                    | All 1223 reachable directions (40 within 5° of the mirror direction) | Every third (11 within 5°) | Every eighth (5 within 5°) |
|----------------|-------------------------|----------------------------------------------------------------------|----------------------------|----------------------------|
| 0.20           | 1.48                    | 1.2 to 1.3                                                           | 3.7 to 4.6                 | 9.3 to 13.3                |
| 0.25           | 2.31                    | 2.1 to 2.2                                                           | 2.3 to 2.7                 | 6.6 to 7.7                 |
| 0.30           | 3.34                    | 3.1 to 3.4                                                           | 3.0 to 3.4                 | 3.7 to 4.0                 |
| 0.45           | 7.68                    | 6.0 to 6.9                                                           | 7.2 to 7.6                 | 6.7 to 7.7                 |
| 0.60           | 13.89                   | 11.8 to 13.9                                                         | 12.0 to 12.6               | 12.2 to 14.1               |
| 0.75 and above | no highlight stands out | none                                                                 | none                       | none                       |

- A highlight narrower than the gap between the mirror direction and the nearest shot off it is drawn by guesswork: too wide in the table above, and 0.3° for a 3.3° highlight in one active run of 96 shots.
- Rule: the width is given only when the run has 8 shots within 5° of the mirror direction and one of them, off the mirror direction, inside half the width. Otherwise `highlight_width_deg` is empty, `highlight_width_raw_deg` keeps the networks’ reading, and `highlight_note` says why. Of the 45 cases in the table (roughness 0.20 to 0.60), 18 pass the rule, the furthest of them 21 % from the true width; 9 are withheld and off by more than 25 %; 18 are withheld although within 25 %.
- `passport diff` compares widths only when both runs pass the rule.

## Milestones

| Milestone                                                                     | State                                                                                          |
|-------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------|
| Network, softmax, sigmoid, cross-entropy, gradient checks                     | Done                                                                                           |
| Half and difference angles                                                    | Done                                                                                           |
| Stage 1 single network and ensemble with uncertainty                          | Done; goals not met on small simulated runs                                                    |
| Scan simulator and planner in simulation                                      | Done (noise only; no angle jitter, no calibration error yet)                                   |
| Planner in a capture loop (`opengonio capture active`, the app’s Active plan) | Done on the simulated machine: 96 shots in 5 rounds take about 4 s there. Not run on a machine |
| Descriptions                                                                  | Text done; read aloud by the browser in the app. No audio file                                 |
| MERL loader, labels, material splits; stages 3, 4, 5 trained                  | Not started: needs the MERL files                                                              |
| glTF, Unity and Unreal export                                                 | Base colour, metallic, roughness only (no clearcoat, sheen or specular extension)              |
| Serial protocol, live loop, filament library, inference on the hub            | Not started: needs the machine                                                                 |
| Change detection                                                              | Command built; not tried on changed samples                                                    |
| Passport card                                                                 | `card.html`, printable; printed from the app. No QR code                                       |
| Passport in the control app                                                   | Done: make, read aloud, print, next directions                                                 |
| Library catalogue, accessibility session                                      | Not started                                                                                    |

## Limits

- One channel from the machine’s camera: no colour name without colour rows.
- A highlight narrower than the candidate spacing (7.5°) is under-read, and its width is not given unless the run’s shots can carry it (Highlight width, above). `passport.json` reports the rows within 5° of the mirror direction.
- Without a white reference the finish still holds (the networks work at one level for every run: the middle value is brought to 0.2), but no level, roughness or glTF file is given.
- The finish bounds are design values, not tuned on measured samples; no gloss units, no haze.
- The same run does not give exactly the same passport on every computer. Training amplifies rounding: with the inputs of a simulated run changed by one part in 10^12 (eight fits each), the top-1 % share of a satin surface from every second direction ranged from 0.089 to 0.129 (bound between satin and semi-gloss: 0.11), of a shiny surface from 0.192 to 0.240, its peak from 22 to 32 per steradian and its highlight width from 2.01° to 2.18°. So a share within 20 % of a bound is marked: `finish.near` names the step on the other side, and the sentence and the card say “close to”. Found when two tests passed on one computer and failed on another (2026-12-12).
- Surfaces that look different when turned under the light are out of scope: the three angles assume they do not.
- Translucent and retroreflective surfaces are not detected.

## References

*MERL BRDF database*. (n.d.). Retrieved <https://www.merl.com/brdf/>

Rusinkiewicz, S. (1998). A new change of variables for efficient BRDF representation. *Rendering Techniques ’98*. <https://doi.org/10.1007/978-3-7091-6453-2_2>
