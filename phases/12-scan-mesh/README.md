# 12 · 3D scan: mesh

<img src="../../docs/assets/steps/12.svg" width="100%" alt="Steps of stage 12">

[Design](design.md) · [Research](research.md) · [Tests](test.csv)

## M34 · Quick 3D preview

Shape from silhouettes in minutes. · 0/2 steps done · ~30 min hands-on · ~1 wk

### M34.1 Visual hull

**Time** 15 min · **Needs** scan_cube from M33

#### Do

1. `opengonio scan hull --out scan_cube --voxel 0.5` (carves away every 0.5 mm block of space that any picture shows as background; writes `scan_cube/hull.ply` and prints the size).
2. If the riser is included in the result, cut it off: add `--clip-below <height in mm>` (object frame).

#### Verify

- [ ] `size_mm` each 40 ± 1 (S4).

#### If a check fails

- Too big: background moved between passes → redo M33.1. Too small: threshold — dark faces vanish; light the cube more.
- The result prints `silhouette_holes`: in how many photos a dark region inside the outline counted as background, and how large (in % of the outline). Above 0 on a solid object: shadows or dark marks are being carved away. `opengonio scan hull --out scan_cube --voxel 0.5 --fill-holes` treats them as object (not for an object with an opening right through it, such as a ring or a mug handle).

#### Record

S4 in `phases/12-scan-mesh/test.csv`.

### M34.2 Look at it

**Time** 15 min · **Needs** Blender

#### Do

1. Blender: File → Import → Stanford (.ply) → `scan_cube/hull.ply`. From Windows the file is under `\\wsl$\Ubuntu\home\<you>\projects\gonioreflectometer-open-source\scan_cube`.
2. Press Numpad . to frame it; orbit with the middle mouse button.
3. A hull cannot show hollows (a cup's inside stays filled): that is expected; the full mesh of M35 recovers them.

#### Verify

- [ ] A cube with flat faces; no holes.

#### If a check fails

- Holes or missing corners: those faces were as dark as the background. Holes inside the outline: `--fill-holes` (M34.1). Missing corners or edges: add light or a lighter background and redo M33.

#### Record

Screenshot `phases/12-scan-mesh/hull.png`; commit.

## M35 · Full mesh

Accurate, detailed 3D model. · 0/4 steps done · ~1.7 h hands-on · ~1 wk

### M35.1 COLMAP mesh

**Time** 20 min (+ ~1 h compute) · **Needs** COLMAP (NVIDIA GPU) or Meshroom

#### Do

1. If `scan_cube/run_colmap.sh` is not there yet: `opengonio scan export-colmap --out scan_cube` (writes the known camera position of every picture, so COLMAP does not have to guess them, and the script).
2. With an NVIDIA graphics card: `cd scan_cube && bash run_colmap.sh`.
3. Without one: open Meshroom, drag the `scan_cube/images/` folder in, press Start.
4. Result: `scan_cube/dense/meshed-poisson.ply` (COLMAP).

#### Verify

- [ ] `dense/meshed-poisson.ply` exists and opens in Blender.

#### If a check fails

- COLMAP says no CUDA: dense reconstruction needs an NVIDIA card; use Meshroom, or keep the hull of M34.
- Few points on plain surfaces: untextured objects give photogrammetry nothing to match; the hull and photometric stereo (M35.3) are the fallback.

#### Record

Tick the boxes; `make done id=M35.1`.

### M35.2 Measure the cube (S5)

**Time** 20 min · **Needs** Blender measure tool

#### Do

1. Measure all 12 edges of the mesh.

#### Verify

- [ ] Every edge 40.0 ± 0.5 mm.

#### Record

S5 in `test.csv`.

### M35.3 Photometric sphere (S6, optional kit)

**Time** 30 min · **Needs** ping-pong ball, matte spray · LED bank (M30, optional: without it mark S6 n/a and tick this step)

#### Do

1. Ball on the riser: `opengonio scan run --out scan_ball`
2. `opengonio scan ps --out scan_ball --sphere`

#### Verify

- [ ] `sphere_median_normal_error_deg` ≤ 5.

#### If a check fails

- Large: wrong `gamma` (M22.1) or LED bank angle not 40° (M30.1).

#### Record

S6 in `test.csv`; `normals_st00.png` into `phases/12-scan-mesh/`.

### M35.4 Scan a model car (S7)

**Time** 30 min (+ ~2 h) · **Needs** 1:43 model car

#### Do

1. Car on the riser with putty, wheels blocked so it cannot roll at M2 = 85.
2. Background pass (M33.1) with `--out scan_car`, then the scan (M33.2), then the hull (M34.1) and the mesh (M35.1).
3. Import into Blender; Mesh → Clean Up → Merge by Distance.
4. To put the measured material on it: `opengonio render` (see the wiki page Rendering) writes a `.glb` that Blender, Unity, Unreal and headsets open.

#### Verify

- [ ] Opens without repair (Mesh → Clean Up finds nothing).

#### If a check fails

- Windows and chrome come out as holes: glass and mirror surfaces do not scan; matte spray, or accept the hull there.

#### Record

S7; commit.

[Sources](../../REFERENCES.md): R1 · R2 · S1 · S2 · S3 · S4 · S5 · S6 · S8 · S9 · S10 · S11 · S14 · S16 · S17 · S18 · V9 · V10 · V11 · V15 · V25 · V26 · V27 · V28 · V29 · V30 · V31 · V33 · V35 · V36 · V37 · V38 · V39 · V40 · V41 · V42 · V43 · V44 · V45 · V46 · V47
