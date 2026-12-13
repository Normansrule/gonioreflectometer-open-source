<!-- generated from wiki/src/3D-scanning.md by tools/refs_bib.py - edit the source -->

# 3D scanning

The camera never moves; the sample axes turn the object, so every photo’s pose is known.

1.  **Pose from the axes:** camera calibrated once against the turntable (hand-eye, AX = YB) (Shah, 2013).
2.  **Quick shape:** silhouettes → visual hull (Laurentini, 1994).
3.  **Full mesh:** photogrammetry (Griwodz et al., 2021), then screened Poisson reconstruction (Kazhdan & Hoppe, 2013).
4.  **Surface detail (optional LED bank):** photometric stereo from known light directions (Ackermann & Goesele, 2015).
5.  **Colour:** the same photos, averaged per point of the shape into one picture (below).
6.  **Material:** measured BRDF fitted onto the mesh; export to a game engine ([Rendering](Rendering.md)).

Stages [11](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/phases/11-scan-capture) · [12](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/phases/12-scan-mesh) · [13](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/phases/13-object-material). Background: [Appendix C](Appendix-C-Calibration-and-3D.md).

## The calibration board

`opengonio scan board --out charuco_board.svg` writes the ChArUco board (7 × 5 squares of 10 mm, 7 mm markers, dictionary `DICT_4X4_50`) as a drawing in millimetres. The pattern is drawn by OpenCV, the same call the detector’s board comes from, so the print is the board `opengonio scan calibrate` looks for. Print it at 100 %; the bar under the board must measure 50 mm. One print under glass is CAL-04; a second on plain paper is the scan mat SCN-02.

Checked without a printer: the file’s rectangles, drawn into a picture, are found by OpenCV’s ChArUco detector with all 24 inner corners and all 17 markers, each corner within 0.05 mm of its place.

## Hollows (`scan hull --refine`)

Silhouettes close a bowl with a lid. `opengonio scan hull --out <folder> --refine` then looks under the hull’s surface for the depth at which the photos agree (Kutulakos & Seitz, 2000):

| Step    | What happens                                                                                                                                                                                  |
|---------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Points  | every surface voxel of the hull, with its inward direction                                                                                                                                    |
| Squares | 5 × 5 points on a small flat square (at least 3 mm, 2 voxels and 6 photo pixels wide), pushed inward in steps of half a voxel, up to `--max-depth` (20 mm)                                    |
| Compare | each square is looked up in every photo that faces it within 60°; mean and slope are taken out (shading is not a pattern) and the photos are correlated with each other                       |
| Decide  | the depth with the best agreement wins if it is a clear peak (0.15 above the hull’s own depth and above the other depths) and at least half of the facing photos, and 5, show a pattern there |
| Cut     | depths smoothed over neighbouring points (median), then the hull is cut down to them                                                                                                          |

Checked in simulation only (60 mm ball with a bowl 12 mm deep, speckle 4 to 8 mm, the scan’s 72-photo plan with shading and the bowl’s own shadow, 2 mm voxels, photos at 0.38 mm per pixel):

| Check                                 | Result                                                       |
|---------------------------------------|--------------------------------------------------------------|
| Depth on the bowl’s axis              | 17 mm against 18 mm                                          |
| Floor within 12.7 mm of the axis      | median error 1.9 mm, largest 3.4 mm                          |
| False material over the bowl removed  | 69 % (3.0 of 4.3 cm³); near the rim the lid stays            |
| Taken from the real solid             | 0.08 cm³ (10 voxels at the boundary)                         |
| Same object without a pattern         | nothing removed                                              |
| Photos 4 × coarser (1.5 mm per pixel) | bowl found 3 mm too deep on the axis; nothing from the solid |

Limits:

- Needs a matte surface with an irregular pattern the camera resolves. Plain, glossy or transparent surfaces: nothing is cut.
- Steep walls and the region near a hollow’s rim are not recovered: the squares are flat and half the views are blocked there.
- A hollow in deep shadow can be taken for background by the silhouette step and cut out of the hull before this step runs. `scan hull` counts such photos in `silhouette_holes`; `--fill-holes` treats dark regions inside the outline as object (wrong for a ring or a mug handle, right for a bowl). Or keep more room light on for both passes.
- Not run on photos from the machine.

## Colour on the shape

`opengonio scan texture --out <folder>` paints the hull that `scan hull` made, from the scan’s own photos. No other program is needed.

| Step                             | What happens                                                                                                                                                                                                            |
|----------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Layout                           | The hull has no texture coordinates (UV). Every triangle gets its own right-angled patch in the picture, two to a square cell. Wasteful of area; cannot be exported in the wrong frame.                                 |
| Per texel (pixel of the picture) | Its point on the mesh is looked up in every photo where it faces the camera (more than 78° off: skipped), lies inside the picture and is not hidden.                                                                    |
| Hidden                           | Per photo, a depth picture from points on the triangles, at most about 2 camera pixels apart. A texel behind it is skipped; a strip a few pixels wide beside an occluding edge is left out rather than painted wrongly. |
| Average                          | Linear camera values (response from `opengonio calibrate linearity`), weighted by the cosine of the viewing angle.                                                                                                      |
| Never seen                       | The underside on the riser and deep hollows get the average colour. `coverage` is the share of texels some photo saw.                                                                                                   |

| File (in the scan folder)      | Holds                                                                                                                                                   |
|--------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------|
| `albedo.png`                   | the picture, sRGB                                                                                                                                       |
| `textured.glb`                 | hull + picture, glTF 2.0: Blender, Unity, Unreal, three.js, the [Render page](https://normansrule.github.io/gonioreflectometer-open-source/render.html) |
| `textured.obj`, `textured.mtl` | the same as Wavefront OBJ                                                                                                                               |
| `texture.json`                 | `coverage`, `held_out_error`, `cell_px`, `frame_check`, `material`, `gloss` (with `--gloss`)                                                            |
| `roughness.png`                | with `--gloss`: green = roughness, blue = 255 (metallic factor passes through), red = 255 where measured, 0 where it is the fallback                    |

| Option             | Does                                                                                                                              |
|--------------------|-----------------------------------------------------------------------------------------------------------------------------------|
| `--holdout 10`     | keeps every 10th photo out and reports how well the texture predicts it (`held_out_error`, 0.10 = 10 % of the photos’ brightness) |
| `--fit data/<run>` | roughness and metallic of the `.glb` from that run’s `fit.json` (default: placeholders 0.5 and 0)                                 |
| `--gloss`          | also measures a roughness per texel from the highlights in the photos: `roughness.png`, inside the `.glb` (below)                 |
| `--unshade`        | divides the white lamp’s cosine term out (matte surfaces; highlights stay in)                                                     |
| `--mesh file`      | another mesh in the scan’s frame: OBJ with its own UVs (used as they are), OBJ without, or PLY (unwrapped as above)               |
| `--size 2048`      | picture size; default: the smallest power of two that gives each pair of triangles a 10 px cell, up to 4096                       |

### Gloss that varies over the surface (`--gloss`)

A worn rim, a matte base and a glazed wall do not share one roughness. During the scan every point is photographed under many angles between its normal and the half-way direction of lamp and camera; a glossy point is bright only when the two line up, and how fast that brightness falls off is its roughness.

| Step        | What happens                                                                                                                                                                                                                                                                                       |
|-------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Per texel   | For each roughness from 0.30 to 1.00 (steps of 0.05) the bake fits `signal = A · cos(lamp angle) + B · highlight(roughness)` to the texel’s photos, `A` and `B` not negative. The roughness with the smallest error wins. Only the highlight’s shape decides, so no absolute calibration is needed |
| Evidence    | A texel gets its own value only with 12 or more photos, the half-way direction within 10° of its normal at least once, an error at least 4 times smaller than a matte surface’s, and a highlight that stands 10 % out of the matte level                                                           |
| No evidence | The texel takes the fallback: `--fit`’s roughness, else the median of the measured texels                                                                                                                                                                                                          |
| Check       | With `--holdout N`: `gloss.held_out_error` compares the photos kept out with the fit, once with its highlights and once as the best matte surface                                                                                                                                                  |

Simulated result (sphere, one side roughness 0.4, the other 0.6, lamp and camera above, 144 photos; not a measurement):

| Quantity                                          | Value                                                |
|---------------------------------------------------|------------------------------------------------------|
| Surface with a measured roughness                 | 38 % (the part facing up; nothing below the equator) |
| Error of the measured roughness, root mean square | 0.012 (side 0.4), 0.020 (side 0.6)                   |
| Error on photos kept out, brightness              | 1.1 % with the highlights, 2.6 % as a matte surface  |

#### More of the surface: extra rings (`scan run --gloss`)

A highlight shows where a surface faces half-way between camera and lamp. While the object spins, that direction keeps one angle from the object’s top, so each ring lights one band of the surface. Moving only the lamp arm does not move the band (simulated: the measured share stayed the same for every lamp angle tried). Turning the table and changing the tilt does.

`opengonio scan run --gloss` adds the rings of `scan.gloss_rings` in `machine.yaml` after the standard five; `opengonio scan plan --gloss` prints the count. The empty-platter pass repeats whatever the scan’s first pass used.

| Extra ring | Table (M3) | Tilt (M2) | Photos | Adds highlights on                                                                                                                                                                                                |
|------------|------------|-----------|--------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Side       | −175°      | 75°       | 36     | surfaces around and just under the widest part (80° to 110° from the top). The table is turned half round, so the tilt leans away from the camera: the view a tilt of 105° would give, past that axis’s 90° limit |
| Top        | 15°        | 20°       | 36     | the top (0° to 15°)                                                                                                                                                                                               |

Simulated result (glossy sphere through the texture bake; not a measurement):

| Quantity                          | 5 rings, 144 photos | 7 rings, 216 photos |
|-----------------------------------|---------------------|---------------------|
| Surface with a measured roughness | 39 %                | 56 %                |
| Within 12° of the top             | 0 %                 | 83 %                |
| 92° to 108° from the top          | 0 %                 | 83 %                |

Sight lines, from the computer-aided design (CAD) model (`opengonio scan plan --gloss --sight`; geometry only, not a measurement):

| Ring          | Camera reaches | Highlight patch reachable | Lamp reaches | In the lamp’s way                          |
|---------------|----------------|---------------------------|--------------|--------------------------------------------|
| Standard five | 100 %          | 100 %                     | 88 % to 94 % | the lamp arm’s own upright bar (`LAR-08f`) |
| Side          | 100 %          | 100 %                     | 83 %         | the same bar                               |
| Top           | 97 %           | 100 %                     | 87 %         | the same bar                               |

- Camera and lamp columns: share of the upper half of a 55 mm sphere (`scan.object_max_radius_mm`) that faces them and has a free line. Highlight patch: on a ball of half that size resting on the platter, the surface within 20° of the half-way direction, reached by both.
- The command fails when the camera or the highlight column of a ring is under 90 %, and names the parts in the way.
- The side ring shipped first (table −90°, tilt 40°) fails it: camera 48 %, highlight patch 0 %, behind the tilt yoke (`TLT-07a`). Its simulated coverage had not asked whether a part was in the way.
- The upright bar stands 135 mm from the centre, 26 mm to 46 mm beside the lamp’s line. It shades the far edge of objects wider than about 46 mm radius, at a grazing angle that never carries a highlight. Smaller objects are not shaded.
- Not in the model: cables, the object’s own shape, the riser. The first photos of each extra ring remain the final check.

Limits:

- Photos every 5° move the half-way direction about 4° per photo: a highlight narrower than that is not resolved. A texel at 0.30 means “0.30 or glossier”.
- With the five standard rings, only surfaces facing about 13° to 87° from the object’s top show a highlight. The extra rings below add the top and the band to about 110°. Surfaces facing further down stay unmeasured: the platter hides them.
- Faint highlights of rough non-metals do not stand out of the matte level. In simulation about half of such texels got a value.
- Shadows and light bounced between parts of the object are not modelled; near them a value can be wrong.
- Simulation-checked only. Not run on photos from the machine.

Checked in simulation only (a 60 mm sphere with a known pattern, photos rendered by the test; no camera, no machine):

| Check                                                                         | Result                                                                                                                                                              |
|-------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Sphere with its own UVs, 72 photos                                            | pattern recovered: median error 0.13 %, 95th percentile 1.3 %; with `--unshade` 0.17 % and 1.2 %                                                                    |
| Photos → `scan hull` (1.5 mm voxels, 14 576 triangles) → texture on that hull | photos kept out predicted within 2.8 %; against the pattern: median 0.9 %, 95th percentile 3.0 %                                                                    |
| `textured.glb`                                                                | Khronos glTF Validator 2.0.0-dev.3.10: 0 errors, 0 warnings                                                                                                         |
| Size of the job                                                               | 76 832 triangles (a 40 mm cube at 0.5 mm voxels), 2048 px picture, 12-megapixel photos: 19 s + 1.4 s per photo, 2.2 GB of memory at the peak, on one cloud computer |

Limits:

- Values are the camera’s signal with the lamp’s shading in it: the object as photographed, not absolute reflectance.
- One colour per point. Gloss, chrome and glass look different from every direction, so they average to a blur and raise `held_out_error`.
- The hull fills hollows; there the photos disagree and details double.
- A mesh from another program must be in the scan’s frame (millimetres, Z up). `frame_check` compares its bounding box with the hull’s and says `MISMATCH` when it is not. From Blender: export OBJ with Forward Axis Y, Up Axis Z, no move or scale.
- Binary PLY (what photogrammetry writes) is read from the format’s description; no file from COLMAP itself was at hand to try.
- More than about 500 000 triangles: reduce the mesh first (the message says how).

## References

Ackermann, J., & Goesele, M. (2015). A survey of photometric stereo techniques. *Foundations and Trends in Computer Graphics and Vision*, *9*. <https://doi.org/10.1561/0600000065>

Griwodz, C. et al. (2021). AliceVision meshroom: An open-source 3D reconstruction pipeline. *Proc. ACM MMSys*. <https://doi.org/10.1145/3458305.3478443>

Kazhdan, M., & Hoppe, H. (2013). Screened Poisson surface reconstruction. *ACM Transactions on Graphics*, *32*(3), 29. <https://doi.org/10.1145/2487228.2487237>

Kutulakos, K. N., & Seitz, S. M. (2000). A theory of shape by space carving. *International Journal of Computer Vision*. <https://doi.org/10.1023/A:1008191222954>

Laurentini, A. (1994). The visual hull concept for silhouette-based image understanding. *IEEE Transactions on Pattern Analysis and Machine Intelligence*, *16*(2). <https://doi.org/10.1109/34.273735>

Shah, M. (2013). Solving the robot-world/hand-eye calibration problem using the Kronecker product. *Journal of Mechanisms and Robotics*, *5*(3), 031007. <https://doi.org/10.1115/1.4024473>
