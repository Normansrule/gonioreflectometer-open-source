<!-- generated from wiki/src/XR-training.md by tools/refs_bib.py - edit the source -->

# XR training

Augmented Reality (AR) and Virtual Reality (VR) training for the gonioreflectometer: the axis arcs and their limits, the light path, and the Bidirectional Reflectance Distribution Function (BRDF) lobe, over the real machine or around its CAD model. Extended Reality (XR) covers both.

Status: runs in a desktop browser. **Not yet run on a headset.** Every headset number below is `[TBD]` until measured (roadmap milestones M51–M55, stage 18).

|             |                                                                                                                                                                  |
|-------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Page        | [AR and VR](https://normansrule.github.io/gonioreflectometer-open-source/xr.html) (`docs/xr.html`, `docs/og/xr.js`)                                              |
| Test        | `software/tests/test_xr.py`: the page’s JavaScript against `fit.py` and `kinematics.py`                                                                          |
| Paper draft | [paper/xr/opengonio-xr.tex](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/paper/xr/opengonio-xr.tex), for Springer’s *Virtual Reality* |
| Headsets    | Microsoft HoloLens 2, Meta Quest (lab equipment; not in the parts list)                                                                                          |

## Lessons

| \#  | Lesson              | Shows                                                                                                         |
|-----|---------------------|---------------------------------------------------------------------------------------------------------------|
| 1   | Arcs and limits     | Travel of M4 (20°–324°), M3, M2, M1 from `machine.yaml`; red where an axis must not go                        |
| 2   | Incident light      | Ray from the lamp to the sample; θi                                                                           |
| 3   | Reflection          | Mirror direction, camera ray, θr, angle between camera and mirror direction                                   |
| 4   | BRDF lobe           | Lambert + GGX lobe (Walter et al., 2007) for the current lamp angle, radius √(f·cos θr)                       |
| 5   | Measure             | The lamp sweeps; one bar per lamp angle is the camera reading                                                 |
| 6   | Materials for games | One lit ball per material beside the machine; the marked one is on the sample and its lobe is drawn           |
| 7   | Dress a model       | A car or a robot character in front of the balls; each part takes a gallery material                          |
| 8   | Hold it             | A scanned object at its real size: pinch and keep the pinch to carry it; in AR it takes the room’s main light |

## How it is built

| Part           | Choice                                                                                                                                | Why                                                                                                         |
|----------------|---------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------|
| Delivery       | One web page, WebXR Device API (W3C Immersive Web Working Group, n.d.-b) with the AR module (W3C Immersive Web Working Group, n.d.-a) | Same code and content on both headsets: differences measured are differences of the platforms               |
| Rendering      | Plain WebGL, one draw per eye, no engine                                                                                              | Nothing to install; the page’s other 3D views work the same way                                             |
| Geometry       | `docs/og/model/rig.js`, written by `make cad`                                                                                         | Axes, travel, lamp and camera points come from the CAD and `machine.yaml`; `make check` fails if they drift |
| BRDF           | Same formula as `fit.py`                                                                                                              | One model in the fit, the three renderers and the trainer                                                   |
| Lines          | Two crossed ribbons, width in millimetres                                                                                             | One-pixel lines are hard to see in a headset                                                                |
| Frame cost     | Overlay rebuilt once per frame (about 2,000 triangles), drawn once per eye                                                            | Measured on a desktop processor: about 2 ms to rebuild; headset figure \[TBD\]                              |
| Alignment (AR) | Two points: pinch at the sample centre, then at the camera lens                                                                       | No markers, no camera access; gives position and heading, height from gravity                               |
| Log            | Frame times, views, framebuffer size, alignment residual, occlusion on or off, as JSON                                                | The raw data of the comparison                                                                              |

Terms follow Milgram and Kishino (Milgram & Kishino, 1994); registration and the two display types follow Azuma (Azuma, 1997).

## Platforms

|                  | HoloLens 2                                                                                                                        | Meta Quest                                         |
|------------------|-----------------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------|
| Display          | optical see-through                                                                                                               | video passthrough                                  |
| AR through WebXR | listed as supported in Edge (Microsoft, n.d.); users report periods where sessions did not start (Microsoft Tech Community, 2023) | `immersive-ar` passthrough in Browser (Meta, n.d.) |
| Vendor status    | out of production; updates until 31 December 2027 (UploadVR, 2024)                                                                | in production                                      |
| Fallback         | native build (M54.3)                                                                                                              | native build (M54.3)                               |

Risk: if Edge on the lab’s HoloLens 2 does not start an AR session, the web build cannot be compared on that device. M52.1 records what happens; M54.3 is the fallback.

## Comparison protocol

| Measure                               | Method                                                                                         | Unit              | HoloLens 2 | Meta Quest |
|---------------------------------------|------------------------------------------------------------------------------------------------|-------------------|------------|------------|
| AR session starts                     | Enter AR on the page                                                                           | yes / no          | \[TBD\]    | \[TBD\]    |
| Frame rate                            | session log, mean                                                                              | frames per second | \[TBD\]    | \[TBD\]    |
| Frame time, 95th percentile           | session log                                                                                    | ms                | \[TBD\]    | \[TBD\]    |
| Alignment residual                    | session log: distance between the two pinches minus 350 mm                                     | mm                | \[TBD\]    | \[TBD\]    |
| Registration error at the third point | session log `alignment.check.error_mm`: pinch at the real deck corner against the drawn marker | mm                | \[TBD\]    | \[TBD\]    |
| Drift                                 | ruler at the 20° stop after one walk round the bench, 5 repeats                                | mm                | \[TBD\]    | \[TBD\]    |
| Arc in view                           | fraction of the M4 arc visible at 0.75 m without moving the head                               | %                 | \[TBD\]    | \[TBD\]    |
| Legibility                            | rating 1–5, lab lights on with lamp on, and lights off                                         | score             | \[TBD\]    | \[TBD\]    |
| Learning gain                         | post-quiz minus pre-quiz                                                                       | points            | \[TBD\]    | \[TBD\]    |
| Usability                             | System Usability Scale (Brooke, 1996)                                                          | 0–100             | \[TBD\]    | \[TBD\]    |
| Workload                              | NASA Task Load Index (Hart & Staveland, 1988)                                                  | 0–100             | \[TBD\]    | \[TBD\]    |
| Discomfort                            | Simulator Sickness Questionnaire (Kennedy et al., 1993)                                        | score             | \[TBD\]    | \[TBD\]    |

The last four rows need participants and ethics approval (M53.2). Without approval they stay out of the paper. Related work on AR for learning: (Ibáñez & Delgado-Kloos, 2018; Radu, 2014). Closest found so far (first search, 2026-11-29): a HoloLens 2 environment over an undergraduate light-polarization experiment, piloted with 73 students (Schlummer et al., 2023), and an AR application that draws computed light rays through a virtual lens (Wozniak et al., 2015).

### What to expect from the alignment

| Fact                                                                       | Value                                          | Source                                                                 |
|----------------------------------------------------------------------------|------------------------------------------------|------------------------------------------------------------------------|
| Mid-air touch error on these headsets                                      | about 15 mm (HoloLens 2), 16 mm (Oculus Quest) | (Schneider et al., 2021)                                               |
| One pinch off by 15 mm across the 350 mm baseline                          | overlay turned by atan(15/350) = 2.5°          | geometry; `test_touch_error_of_15_mm_turns_the_overlay_by_2_5_degrees` |
| Effect on the lamp arc (radius 300 mm)                                     | 13 mm                                          | geometry                                                               |
| Effect on the logged residual                                              | 0.3 mm: the residual does not see it           | geometry                                                               |
| Effect at the third point (deck corner, 424 mm from the sample’s vertical) | 18 mm                                          | `test_third_point_measures_the_heading_error_the_residual_cannot_see`  |

So the residual alone cannot say whether the overlay is turned. The third pinch (deck corner, at the red marker) measures it. All of this is an expectation from published touch accuracy; nothing is measured on this system.

## Materials for games

A game engine’s standard material takes three numbers per surface: base colour, roughness, metallic (Karis, 2013; Khronos Group, n.d.). `opengonio fit` returns the same three from a measurement. Lesson 6 shows what they do.

| Part         | What it does                                                                                                                                                                                                                                                                                                                                               |
|--------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Gallery      | Ten example balls in a row in front of the machine, in the page, in AR and in VR, and an eleventh for a run’s fit. Source: `software/src/opengonio/render/gallery.py` → `docs/og/materials.js` (`make build`)                                                                                                                                              |
| Shading      | The lesson’s BRDF (Lambert + GGX) for the machine’s lamp, per colour channel, plus a plain two-tone surrounding so a metal has something to reflect                                                                                                                                                                                                        |
| Choosing     | Page: click a material. Headset: lesson 6 walks the gallery, 4 s each. The chosen material goes on the sample; lobe, sweep bars and the BRDF readout follow                                                                                                                                                                                                |
| A run’s fit  | The eleventh ball. As shipped: the fit of the simulated plastic run (not a measurement). *Load curve.csv or fit.json* replaces it with the fit of your run (`fit.json` from `opengonio fit`), named *Your fit*, with its own engine lines; loading another `curve.csv` removes it. `opengonio xr export --material <run>` writes it as `materials/fit.glb` |
| Name tag     | Name, roughness, metallic and base colour above the marked ball (light text: readable on see-through displays)                                                                                                                                                                                                                                             |
| Engine lines | Per material: Unity (Universal Render Pipeline Lit, C#), Unreal (C++), Godot 4 (GDScript), three.js, glTF 2.0. Unity takes smoothness = 1 − roughness; Unity and Godot colour fields take sRGB, Unreal, three.js and glTF take linear values                                                                                                               |

| Material        | Base colour (linear) | Roughness | Metallic | Unity smoothness | Base colour from   | In a game                                                                                                   |
|-----------------|----------------------|-----------|----------|------------------|--------------------|-------------------------------------------------------------------------------------------------------------|
| Glossy plastic  | 0.2, 0.2, 0.2        | 0.3       | 0        | 0.7              | sim.py             | Props, casings, toys, interface panels: a clear highlight on a coloured body.                               |
| Paper           | 0.8, 0.8, 0.8        | 0.9       | 0        | 0.1              | sim.py             | Posters, books, cardboard: almost no highlight, so the texture carries the look.                            |
| Matte grey      | 0.5, 0.5, 0.5        | 1         | 0        | 0                | sim.py             | A neutral ball for checking a scene’s lighting and exposure before the art goes in.                         |
| Gold            | 1, 0.766, 0.336      | 0.25      | 1        | 0.75             | (Epic Games, n.d.) | Coins, jewellery, trim: the colour is in the reflection, there is no diffuse part.                          |
| Copper          | 0.955, 0.637, 0.538  | 0.35      | 1        | 0.65             | (Epic Games, n.d.) | Pipes, wiring, cookware; raise the roughness and darken the base colour for an aged surface.                |
| Iron            | 0.56, 0.57, 0.58     | 0.5       | 1        | 0.5              | (Epic Games, n.d.) | Weapons, tools, machinery: a broad, soft highlight.                                                         |
| Aluminium       | 0.913, 0.921, 0.925  | 0.3       | 1        | 0.7              | (Epic Games, n.d.) | Vehicle and aircraft panels, laptop bodies.                                                                 |
| Polished chrome | 0.55, 0.556, 0.554   | 0.08      | 1        | 0.92             | (Epic Games, n.d.) | Car trim, taps, mirror balls: needs reflections of the scene (probes or ray tracing) to read as metal.      |
| Fresh concrete  | 0.51, 0.51, 0.51     | 0.9       | 0        | 0.1              | (Epic Games, n.d.) | Buildings, pavements: large rough surfaces that set a level’s overall brightness.                           |
| Charcoal        | 0.02, 0.02, 0.02     | 1         | 0        | 0                | (Epic Games, n.d.) | The darkest base colour a real surface has: a floor for dark materials, below it they stop receiving light. |

### Dress a model

| Part          | What it does                                                                                                                                                                                                                                           |
|---------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Models        | Car (420 mm long: body paint, windows, bumpers, wheel rims, tyres, headlights) and robot character (310 mm: shell, arms and legs, joints and hands, visor, feet). Source: `software/src/opengonio/render/props.py` → `docs/og/props.js` (`make build`) |
| Page          | Under *Materials for games* → *Dress a model*: choose the model, one list per part, a *Turn* slider, the numbers of every part as text                                                                                                                 |
| Headset       | Pinch at a part: it takes the next gallery material and the tag names it. A pinch more than 80 mm from the model goes to the next lesson. With *Play*, the model turns under the lamp. The session log counts the pinches that hit (`model_touches`)   |
| A run’s fit   | *Your fit* is in every part’s list once a `fit.json` is loaded: a measured surface on the car’s body or the robot’s shell                                                                                                                              |
| Other engines | `opengonio xr export` writes `props/car.glb` and `props/robot.glb`: one mesh, one material slot per part, set to the default material                                                                                                                  |

Limits of the models: simple shapes made for this page, not game assets; no textures; windows are opaque, because the fitted model has no transparency; untested on a headset, so whether an 80 mm reach suits a hand is not known.

### Hold a scanned object

The aim: an object measured by the machine and the scanner, held in the hand in a headset, hard to tell from the real one. Lesson 8 is the first step, and `opengonio replica` the file that feeds it.

| Part         | What it does                                                                                                                                                                                                                                                              |
|--------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| The object   | As shipped: the mug from the simulated scan (`docs/assets/render/mug_hull.glb`, 52 × 36 × 45 mm, not a measurement). *Load your scan (.glb)* replaces it with any glTF binary, shown at its real size, with its colour picture                                            |
| In a headset | Pinch within 150 mm of it and keep the pinch: it follows the hand in position and rotation. Let go: it stays. A short pinch elsewhere: next lesson. The log counts `carries`                                                                                              |
| Room light   | Augmented Reality (AR) only, where the browser offers WebXR light estimation: the balls, the models and the held object take the direction and colour of the room’s main light and the colour of its fill. Otherwise the machine’s lamp. The log notes `light_estimation` |
| In the page  | *Turn* and *Tilt* sliders, a material list (the file’s own, or any gallery material), *Put it back*                                                                                                                                                                       |
| Your object  | `opengonio scan texture` (shape, colour picture) + `opengonio fit` (roughness, metallic) → `opengonio replica <scan> --fit <run> --out <folder>` → `replica.glb` and `replica.json`                                                                                       |

What `replica.json` holds: the colour error on photos kept out of the bake, the gloss error on poses kept out of the fit, the limits of the model, and what to do next. Its verdict is always “not measured against the real object”: nothing here compares the replica with the real thing under one light.

How far this is from “hard to tell apart”, most important first:

| Gap                                                                             | State                                                                                                                                                                                                                                                                                                                                                                                                                         |
|---------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Light: the object must be lit by the real room, in every direction              | main light and fill colour from the headset’s estimate, where offered; reflections of the room are drawn, not captured                                                                                                                                                                                                                                                                                                        |
| Shape: hollows, thin handles, sharp rims                                        | silhouettes plus the hollow search (`scan hull --refine`); simulation-checked only                                                                                                                                                                                                                                                                                                                                            |
| Gloss that varies over the surface (a worn rim, a matte base)                   | built: `opengonio scan texture --gloss` measures a roughness per texel where the photos show a highlight; `scan run --gloss` adds two rings that put highlights on the top and the widest part (simulated: 39 % → 56 % of a sphere; sight lines checked against the CAD model); `replica.glb` and lesson 8 use it. Simulation-checked only; in simulation 38 % of a sphere got a value ([3D scanning](3D-scanning.md))        |
| Reflectance the model cannot follow (two-layer glazes, sheen, brushed metal)    | partly built: `opengonio fit` learns a correction to the fitted model, trained on 4 of every 5 measured rows and kept only if it lowers the error on the rest ([Rendering](Rendering.md)). `opengonio render`, the Render page and this trainer draw it once a `fit.json` with a kept correction is loaded; game engines still draw Lambert + GGX. Not tried in a headset. Brushed metal (direction-dependent) is not covered |
| Transparency and light inside the material (glass, liquid, wax, thin porcelain) | not in this model                                                                                                                                                                                                                                                                                                                                                                                                             |
| The display itself: resolution, focus, brightness, latency of the headset       | outside this project                                                                                                                                                                                                                                                                                                                                                                                                          |
| Proof: a side-by-side test of replica and real object                           | not automated; no headset or real object has been used                                                                                                                                                                                                                                                                                                                                                                        |

Limits of the gallery:

- Roughness of every material that is not a simulated sample is an example value, not a measurement. Measure the surface and use the fitted value.
- The engine lines are written from each engine’s documentation. None has been run in its engine.
- The surrounding the balls reflect is drawn, not captured: in AR the balls do not reflect the real room.
- The fit is grey (one camera channel). The lobe uses the mean of the base colour; only the balls show colour.
- Not in this model: cloth sheen, clear coat, skin and other light that travels inside the surface, brushed (anisotropic) metal.

## Graphics development

| Item                                                                                            | State                                                                                       |
|-------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------|
| BRDF lobe from the fitted model, in stereo                                                      | built                                                                                       |
| Ribbon lines with premultiplied alpha (correct on additive and on video displays)               | built                                                                                       |
| CAD model as a ghost in VR, hidden in AR                                                        | built                                                                                       |
| Run data as points on the lobe, with a `curve.csv` loader (M54.1)                               | built; the shipped data is a simulated run, a real run needs stage 07                       |
| Occlusion in AR: the CAD model drawn depth-only at the aligned pose (M54.2)                     | built; untested on a headset; its cost is logged per session                                |
| Material gallery: balls lit with the fitted model, name tag, engine lines (lesson 6)            | built; checked in headless Chrome only; untested on a headset                               |
| A scanned object held in the hand, with its colour picture and the room’s main light (lesson 8) | built; carrying and light tested in Node, drawing in headless Chrome; untested on a headset |
| Car and robot with a material per part, changed by a pinch (lesson 7)                           | built; picking tested in Node, drawing in headless Chrome; untested on a headset            |
| Sample lit with the fitted material in the headset (M54.2)                                      | planned                                                                                     |
| Native OpenXR build with the same lessons (M54.3)                                               | planned                                                                                     |

## Journal rules (Springer *Virtual Reality*)

Read from the journal’s submission guidelines on 2026-11-25; re-read before submitting.

| Item         | Rule                                                                                                         |
|--------------|--------------------------------------------------------------------------------------------------------------|
| Review       | single-blind                                                                                                 |
| Abstract     | 150–250 words, no undefined abbreviations, no references                                                     |
| Keywords     | 4–6                                                                                                          |
| Format       | Word, or LaTeX with the Springer Nature template; editable source files required                             |
| Headings     | decimal numbering, at most three levels                                                                      |
| Citations    | author and year in parentheses; reference list alphabetical                                                  |
| Figures      | vector preferred; line art ≥ 1200 dpi, halftones ≥ 300 dpi; Helvetica or Arial 8–12 pt; captions in the text |
| Declarations | funding, competing interests, ethics approval, consent, data availability; author contributions recommended  |
| AI tools     | a language model cannot be an author; its use is described in Methods                                        |
| Length       | no limit stated                                                                                              |

## Limits

- No headset has run the page. Nothing here is a result.
- Occlusion by the real machine is only as good as the alignment, and costs one extra draw of the model per eye.
- Two-point alignment assumes a level bench and gives no tilt correction.
- The lobe is the fitted model on a square-root scale. The points shipped with the page are simulated, not measured.

## Quiz

Eight multiple-choice questions on lessons 1 to 5 (`docs/xr.html#quiz`). Each keyed answer is computed by the lesson’s own functions and tested against the Python kinematics and fit model. The result (`mode: "quiz"`, score, per-question right or wrong, lessons seen before) is added to the session log.

Use for the platform comparison: same quiz after the page, after AR and after VR. Status: no participant has taken it; whether it measures learning is untested, and a study with people needs your institution’s ethics approval first.

## Other headsets and engines

The web trainer is the only viewer that exists. For anything else, one command writes the same scene in a form any engine can load:

    opengonio xr export M4=60 M3=30 --out xr_bundle              # simulated plastic
    opengonio xr export --material data/my_run --out xr_bundle   # a run's fitted material

| File                                         | Holds                                                                                                                                                                                                                                   |
|----------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `scene.json` (schema `opengonio.xr-scene/1`) | Frame, zero point, camera, lamp, each axis with its travel limits, the pose and its angles, the material (with the values to type into Unity, Unreal and Blender), the two alignment points, lesson ids, and the axis conversions below |
| `lobe.glb`                                   | The BRDF lobe for that pose, glTF 2.0                                                                                                                                                                                                   |
| `materials/<id>.glb`                         | Lesson 6: each gallery material on a 50 mm ball, glTF 2.0. Drag one into Unity, Unreal, Godot or Blender: the importer sets base colour, roughness and metallic. `scene.json` lists them under `gallery`, with the engine lines         |
| `props/car.glb`, `props/robot.glb`           | Lesson 7: the models, one material slot per part (listed under `props` in `scene.json`)                                                                                                                                                 |

| Target                                                 | Path                                         | Frame conversion from the machine (x, y, z in mm) | Status                                              |
|--------------------------------------------------------|----------------------------------------------|---------------------------------------------------|-----------------------------------------------------|
| WebXR browsers: Meta Quest Browser, Edge on HoloLens 2 | `docs/xr.html`                               | built in                                          | Runs in a desktop browser; not yet run on a headset |
| three.js, Babylon.js, Godot, visionOS (RealityKit)     | load `lobe.glb`; draw arcs from `scene.json` | (x, z, −y) × 0.001 m                              | Export tested; no loader written                    |
| Unity (Mixed Reality Toolkit, Meta XR SDK)             | same files; glTF importer                    | (x, z, y) × 0.001 m                               | Export tested; no loader written                    |
| Unreal                                                 | same files; glTF importer                    | (x, −y, z) × 0.1 cm                               | Export tested; no loader written                    |
| Apple Quick Look (USDZ)                                | convert `lobe.glb` with a glTF-to-USD tool   | as glTF                                           | \[TBD\] not tried                                   |

Rule for a new viewer: read numbers from `scene.json`; never retype a limit or a distance. A viewer is done when it reproduces θi and θr from `scene.json` for three poses and its alignment residual is logged like the web trainer’s.

## References

Azuma, R. T. (1997). A survey of augmented reality. *Presence: Teleoperators and Virtual Environments*, *6*(4), 355–385. <https://doi.org/10.1162/pres.1997.6.4.355>

Brooke, J. (1996). SUS: A ’quick and dirty’ usability scale. In *Usability evaluation in industry* (pp. 189–194). Taylor & Francis.

Epic Games. (n.d.). *Physically based materials in Unreal engine*. Retrieved <https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine>

Hart, S. G., & Staveland, L. E. (1988). Development of NASA-TLX (task load index): Results of empirical and theoretical research. *Advances in Psychology*, *52*, 139–183. <https://doi.org/10.1016/S0166-4115(08>

Ibáñez, M.-B., & Delgado-Kloos, C. (2018). Augmented reality for STEM learning: A systematic review. *Computers & Education*, *123*, 109–123. <https://doi.org/10.1016/j.compedu.2018.05.002>

Karis, B. (2013). Real shading in Unreal engine 4. *Physically Based Shading in Theory and Practice*. <https://cdn2.unrealengine.com/Resources/files/2013SiggraphPresentationsNotes-26915738.pdf>

Kennedy, R. S., Lane, N. E., Berbaum, K. S., & Lilienthal, M. G. (1993). Simulator sickness questionnaire: An enhanced method for quantifying simulator sickness. *The International Journal of Aviation Psychology*, *3*(3), 203–220. <https://doi.org/10.1207/s15327108ijap0303_3>

Khronos Group. (n.d.). *glTF 2.0 specification*. Retrieved <https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#metallic-roughness-material>

Meta. (n.d.). *Mixed reality support in browser*. Retrieved <https://developers.meta.com/horizon/documentation/web/webxr-mixed-reality/>

Microsoft. (n.d.). *WebXR overview*. Retrieved <https://learn.microsoft.com/windows/mixed-reality/develop/javascript/webxr-overview>

Microsoft Tech Community. (2023). *Hololens 2 - edge - WebXR & immersive-ar mode*. <https://techcommunity.microsoft.com/t5/mixed-reality-general/hololens-2-edge-webxr-amp-immersive-ar-mode/m-p/3865166>

Milgram, P., & Kishino, F. (1994). A taxonomy of mixed reality visual displays. *IEICE Transactions on Information and Systems*, *12*.

Radu, I. (2014). Augmented reality in education: A meta-review and cross-media analysis. *Personal and Ubiquitous Computing*, *18*(6), 1533–1543. <https://doi.org/10.1007/s00779-013-0747-y>

Schlummer, P., Abazi, A., Borkamp, R., Lauströer, J., Schulz-Schaeffer, R., Schuck, C., Pernice, W., Heusler, S., & Laumann, D. (2023). Seeing the unseen – enhancing and evaluating undergraduate polarization experiments with interactive mixed-reality technology. *European Journal of Physics*, *44*(6), 065701. <https://doi.org/10.1088/1361-6404/acf0a7>

Schneider, D., Biener, V., Otte, A., Gesslein, T., Gagel, P., Campos, C., Čopič Pucihar, K., Kljun, M., Ofek, E., Pahud, M., Kristensson, P. O., & Grubert, J. (2021). *Accuracy evaluation of touch tasks in commodity virtual and augmented reality head-mounted displays*. <https://arxiv.org/abs/2109.10607>

UploadVR. (2024). *Microsoft is discontinuing HoloLens 2, with no replacement*. <https://www.uploadvr.com/microsoft-discontinuing-hololens-2/>

W3C Immersive Web Working Group. (n.d.-a). *WebXR augmented reality module - level 1*. Retrieved <https://www.w3.org/TR/webxr-ar-module-1/>

W3C Immersive Web Working Group. (n.d.-b). *WebXR device API*. Retrieved <https://www.w3.org/TR/webxr/>

Walter, B., Marschner, S., Li, H., & Torrance, K. (2007). Microfacet models for refraction through rough surfaces. *Eurographics Symposium on Rendering*.

Wozniak, P., Vauderwange, O., Curticapean, D., Javahiraly, N., & Israel, K. (2015). Perform light and optic experiments in augmented reality. *Proceedings of SPIE*. <https://doi.org/10.1117/12.2223069>
