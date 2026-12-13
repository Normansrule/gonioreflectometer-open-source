<!-- generated from wiki/src/Rendering.md by tools/refs_bib.py - edit the source -->

# Rendering

What the machine measures, on a real shape: the fitted material and the scanned object as computer graphics.

| Step                                                                   | Command                                                                                                                   | File                             |
|------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------|----------------------------------|
| 1\. Measure the Bidirectional Reflectance Distribution Function (BRDF) | `opengonio capture inplane` (after `calibrate white`)                                                                     | `curve.csv`                      |
| 2\. Fit base colour, roughness, metallic                               | `opengonio fit data/<run>`                                                                                                | `fit.json`, `fit.svg`            |
| 3\. Scan the object                                                    | `opengonio scan run`, `opengonio scan hull`                                                                               | `hull_mesh.ply`, `hull.glb`      |
| 3b. Its colours (optional)                                             | `opengonio scan texture --out scan_out` ([3D scanning](3D-scanning.md))                                                   | `albedo.png`, `textured.glb`     |
| 4\. Combine shape + material                                           | `opengonio render data/<run> --mesh scan_out/hull_mesh.ply`                                                               | `hull_mesh.glb`, `hull_mesh.png` |
| 5\. Render                                                             | [Render page](https://normansrule.github.io/gonioreflectometer-open-source/render.html), Blender, Unity, Unreal, three.js | pixels                           |

Without hardware: `opengonio render demo` runs all five on simulated data (`data/render_demo/`).

## One model everywhere

The fit is Lambert + GGX with metallic-roughness parameters (Walter et al., 2007) (Khronos Group, n.d.), the model glTF, Blender, Unreal (Karis, 2013) and Unity use. Three renderers draw it with the same formula:

| Renderer                         | Where            | Use                                                |
|----------------------------------|------------------|----------------------------------------------------|
| `opengonio.render.raster`        | numpy, CPU       | pictures in scripts and tests; no GPU              |
| `docs/og/render-gl.js`           | WebGL 2, browser | Render page and the control app’s material preview |
| Blender, Unity, Unreal, three.js | the `.glb`       | production                                         |

`tests/test_render.py` checks that the renderer’s BRDF equals `fit.py`’s, and that a lit white sphere has the brightness the formula predicts.

## The `.glb`

- glTF 2.0 binary (Khronos Group, n.d.): one mesh, one metallic-roughness material, provenance (run, holdout, notes) in `extras`.
- Geometry stays in the scanner’s millimetres, Z up; the node’s scale (0.001) and rotation make it metres, Y up.
- Unity: smoothness = 1 − roughness (URP Lit).

## Lighting

- Lamp: the fitted model, exactly.
- Studio (sky gradient + two softboxes): approximate. A fitted curve lights the shadowed sides (Karis, 2014); it is not measured.
- Tone: ACES filmic (Narkowicz, 2016), then sRGB.

## Scan → mesh

The visual hull’s boundary voxels become triangles, then λ/μ smoothing removes the voxel steps without shrinking (Taubin, 1995). It is still the visual hull: cavities come out filled (the demo mug: hull 43 cm³ against 17 cm³ real).

## Learned correction (`fit.json` → `correction`)

Some surfaces do not follow Lambert + GGX: a haze around the highlight, velvet-like brightening toward grazing views, rough matte layers. `opengonio fit` now also learns a correction and keeps it only if it helps on rows it never saw.

| Part     | What it is                                                                                                                                                                                                                                                                                                                                                       |
|----------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Form     | measured ≈ model × factor. The factor is the exponential of a ridge regression on 12 smooth terms of two angles: the half angle (normal to the half-way direction of lamp and camera) and the difference angle (lamp to that direction). A factor cannot make reflectance negative                                                                               |
| Training | 4 of every 5 rows of the curve, the same split as `holdout`. The stiffness of the regression is chosen by cross-validation inside those rows                                                                                                                                                                                                                     |
| Verdict  | The other rows score it. `used: true` only if their error falls to 0.8 of the model’s or lower, with 40 or more training rows. Otherwise `used: false` with the reason and both errors                                                                                                                                                                           |
| Use      | Three places multiply the lamp light by the factor and leave sky light alone: `opengonio render`, the website’s Render page (open the `fit.json` or the `.glb`) and the AR and VR trainer (load the `fit.json`: the fit’s ball, a model dressed in it, a held object wearing it). The `.glb` carries it under `extras`. Game engines draw the three numbers only |
| Bounds   | factor held between 0.25 and 4; outside the measured angles the edge value is held                                                                                                                                                                                                                                                                               |

Simulated check (11 synthetic surfaces, 3 noise draws of 2 % each, 142 rows; not a measurement):

| Surface                                                                      | Kept    | Error on unseen rows, % of peak (model → corrected) |
|------------------------------------------------------------------------------|---------|-----------------------------------------------------|
| Rough matte layer under a weak gloss                                         | 3 of 3  | 2.3 to 2.6 → 0.4 to 0.9                             |
| Brighter toward grazing views                                                | 3 of 3  | 1.9 to 2.1 → 0.9 to 1.0                             |
| Highlight of another shape (Beckmann-like)                                   | 3 of 3  | 7.3 to 7.8 → 3.7 to 4.4                             |
| Tight highlight with a wide haze                                             | 3 of 3  | 2.6 to 3.1 → 1.1 to 1.8                             |
| The same, weaker haze                                                        | 2 of 3  | 0.8 to 1.5 → 0.6 to 1.2                             |
| Four materials the model draws exactly, two with another surface reflectance | 0 of 18 | unchanged within 0.05                               |

Limits of the correction:

- A highlight narrower than the view step (5°) has a handful of rows on its peak. The verdict then depends on the noise; one more draw rejected the haze case above. `opengonio capture adaptive` puts more rows there.
- Isotropic: brushed metal and fabric need the angle about the normal, which is not a term.
- It does not reach a game engine: Unity, Unreal, Godot and Blender read the three numbers and ignore `extras`.
- In the browser the factor’s arithmetic is tested against `fit.py`; the drawing was checked in headless Chrome only (shaders compile, the picture changes). Not checked in a headset.
- Simulation-checked only. Not run on a curve from the machine.

## Limits

- Grey: one camera channel. A colour tint is typed by hand (`--color R G B`).
- `opengonio render` puts one material on the whole object. Colour per point comes from `opengonio scan texture`; roughness and metallic stay one value for the object.
- Isotropic only.
- Between and beyond the measured angles the picture is the model’s guess: check the holdout in `fit.json`.

## In the control app

Under a run’s curve: **Material**. With a fit it shows it; with absolute values it offers **Fit material**; a relative-only run says why it can’t be fitted, and a simulated run previews the simulator’s true material. **Download .glb** saves it on a shader ball.

## References

Karis, B. (2013). Real shading in Unreal engine 4. *Physically Based Shading in Theory and Practice*. <https://cdn2.unrealengine.com/Resources/files/2013SiggraphPresentationsNotes-26915738.pdf>

Karis, B. (2014). *Physically based shading on mobile*.

Khronos Group. (n.d.). *glTF 2.0 specification*. Retrieved <https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#metallic-roughness-material>

Narkowicz, K. (2016). *ACES filmic tone mapping curve*.

Taubin, G. (1995). A signal processing approach to fair surface design. *SIGGRAPH*.

Walter, B., Marschner, S., Li, H., & Torrance, K. (2007). Microfacet models for refraction through rough surfaces. *Eurographics Symposium on Rendering*.
