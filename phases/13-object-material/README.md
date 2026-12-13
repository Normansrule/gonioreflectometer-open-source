# 13 · Material on the 3D model

<img src="../../docs/assets/steps/13.svg" width="100%" alt="Steps of stage 13">

[Design](design.md)

## M36 · Textures on the mesh

Colour per texel from the scan photos, on the hull the scan made. · 0/2 steps done · ~1 h hands-on · ~2 wk

### M36.1 Colour on the cube's hull

**Time** 30 min · **Needs** M34 hull of the cube (`scan_cube`) · Blender

#### Do

1. Why: every point of the hull is looked up in each photo that shows it; the picture `albedo.png` holds the average. The hull has no texture layout of its own, so the tool makes one: a small patch per triangle.
2. First the tool itself, on a simulated sphere with a known pattern: `make test`. It must end with `passed` and no `failed` (the texture tests are `software/tests/test_texture.py`).
3. `opengonio scan texture --out scan_cube --holdout 10` (reads `scan_cube/hull_mesh.ply` from M34.1 and the 144 photos; every 10th photo is kept out and used as a check; takes a few minutes).
4. It writes into `scan_cube/`: `albedo.png` (the picture), `textured.obj` + `textured.mtl` and `textured.glb` (the hull with the picture on it), `texture.json` (the numbers, also printed).
5. Blender: File → Import → glTF 2.0 (.glb/.gltf) → `scan_cube/textured.glb`. Top right of the 3D view, viewport shading: Material Preview.

#### Verify

- [ ] `coverage` ≥ 0.7 (the face on the riser is in no photo; it gets the average colour).
- [ ] In Blender the cube has the colour of the real cube, and a mark or layer line on a face sits on the same face and the same way round as on the real cube.

#### If a check fails

- `no mesh at scan_cube/hull_mesh.ply`: run M34.1 first.
- `triangles do not fit` or `need a texture larger than 4096 px`: the message names the `--size` to pass, or carve the hull coarser (`opengonio scan hull --out scan_cube --voxel 1`).
- Colour shifted sideways on every face, background colour along the edges: the camera pose is off; repeat `opengonio scan calibrate` (stage 11), then the scan.
- The computer runs out of memory: carve the hull coarser (`opengonio scan hull --out scan_cube --voxel 1`), then this step again.

#### Record

`coverage` and `held_out_error` in phases/13-object-material/design.md → Results; `make done id=M36.1`.

### M36.2 Colour on the car

**Time** 30 min · **Needs** M35.4 car scan (`scan_car`, with its hull)

#### Do

1. `opengonio scan texture --out scan_car --holdout 10`
2. Read `held_out_error`: the mean difference between the photos kept out and what the texture predicts for them, as a share of the photos' brightness (0.10 = 10 %).
3. Open `scan_car/textured.glb` in Blender as in M36.1 and compare with the car from the same side.
4. A texture holds one colour per point. Glossy paint, chrome and glass look different from every direction, so they average to a blur and raise the error: that is the limit of a colour picture, not a fault of the scan.

#### Verify

- [ ] `held_out_error` ≤ 0.10.
- [ ] Lights, windows and wheels sit where they are on the car.

#### If a check fails

- Error above 0.10 on a glossy car: matte spray (as in M35.4) and scan again, or record the value as it is.
- Error above 0.10 on a matte object: room light changed during the scan, or the camera exposure was on automatic (locked in M17.5); repeat M33.
- Blurred or doubled details: the hull is larger than the car in hollows (it cannot see them), so photos disagree there; expected between the wheels and under the bumpers.

#### Record

`held_out_error` and `coverage` in phases/13-object-material/design.md → Results; commit.

## M37 · Object in a game engine

The scanned object looks real. · 0/2 steps done · ~45 min hands-on · ~1 wk

### M37.1 The .glb for a game engine

**Time** 15 min · **Needs** M36.2 · a fit of a flat sample close to the car's surface (M24 or M26)

#### Do

1. `textured.glb` from M36.2 already holds the hull and the colour picture; its roughness (0.5) and metallic (0) are placeholders.
2. Put measured values in: `opengonio scan texture --out scan_car --fit data/swatch` (the swatch of M24; or your own run folder that holds `fit.json`, the one closest to the car's surface). It bakes again, a few minutes.
3. `texture.json` → `material` now names the fit the two values came from.
4. Gloss that differs from place to place: `opengonio scan texture --out scan_car --gloss --fit data/swatch --holdout 10`. `texture.json` → `gloss` gives `measured_pct` (the share of the surface whose highlight the photos caught), the lowest and highest roughness found, and `held_out_error` with and without the highlights. `roughness.png` is red where a value was measured.
5. More of the surface in that map: scan again into a new folder with `opengonio scan run --background --out scan_car2 --gloss`, then `opengonio scan run --out scan_car2` (216 photos each instead of 144: two extra rings put highlights on the top and the widest part), and repeat the hull and texture commands on `scan_car2`. First run `opengonio scan plan --gloss --sight`: it checks against the CAD model that no part stands between camera, lamp and object, and must end without an error. Then open one photo of each extra ring (`img_0144.jpg`, `img_0180.jpg`): the object must be in full view and lit. Simulated only so far.
6. Open https://gltf.report and drop `scan_car/textured.glb` on the page.

#### Verify

- [ ] https://gltf.report shows 0 errors.
- [ ] The model shows its colours there, right side up.

#### If a check fails

- `no fit at …/fit.json`: run `opengonio fit` on that run folder first (M24).

#### Record

Tick the boxes; `make done id=M37.1`.

### M37.2 Side by side

**Time** 30 min · **Needs** Unreal, Unity or Blender

#### Do

1. Import the .glb; light it like the photo (one light, same angle).

#### Verify

- [ ] Next to the photo: shape, colour and highlight match by eye.

#### Record

Screenshot `phases/13-object-material/engine.png`; commit.

[Sources](../../REFERENCES.md): S15 · G4 · T40 · T44 · T45 · T47 · T48 · T51 · V9 · V47 · V56 · V57 · V58 · N22 · N28 · N29
