<!-- generated from wiki/src/CAD.md by tools/refs_bib.py - edit the source -->

# 3D files and making parts

![All printed parts](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/assets/parts.png?raw=true)

**Every part has a 3D model in the repo** — list and status per part: [cad/README.md](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/cad/README.md).

| Folder | What |
|---|---|
| `phases/NN/3d/` | printed parts: **STEP** (Onshape: Insert → Import, editable solid) and **STL** (slicer) |
| [`cad/bought/`](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/cad/bought) | dummy models of every bought part at true size (motors, boards, bearings, belts, camera, lens…) |
| [`cad/open/`](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/cad/open) | real open-licence models (Adafruit MIT, KiCad CC-BY-SA + exception) |
| [`cad/assembly/opengonio_assembly.step`](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/cad/assembly) | the whole machine, one STEP: import this into Onshape to start |
| `cad/vendor/` (not committed) | real vendor models: `bash scripts/get_cad.sh` |
| [`cad/PRINT.md`](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/cad/PRINT.md) | print list: how many of each, size vs build volume, ≈ grams of ABS (core ≈ 2.7 kg, deck tiles ≈ 1.4 kg) |

**Putting it together:** the [build book](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/docs/build.html) shows every modelled part in order, one step per page ([PDF](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/exports/build-book.pdf)); the order is `docs/assembly.yaml`, the words come from the stage checklists.

`make cad` regenerates dummies + assembly and runs `make cad-check` (no collisions across every axis' travel, clear sight lines from both cameras and the lamp to the sample); `make cad-zip` packs every STEP into `dist/opengonio-cad.zip` (one Onshape import).


- **Starter geometry, generated:** `python tools/cad/parts.py` (CadQuery; parameters at the top). Print the [tolerance coupon](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/phases/00-plan/3d/PLAN-01_tolerance_coupon.stl) first and set `CLEAR` / `M2_TAP`.
- **Vendor models:** `bash scripts/get_cad.sh` → `cad/vendor/` (not committed); browser-only downloads: `bash scripts/get_cad.sh --from /mnt/c/Users/aleks/Downloads`.
- **Deck:** [deck map](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/phases/03-frame/deck-map.svg) (tiles and every pilot; `PLACE` in `tools/cad/parts.py` is the source) · [frame design](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/phases/03-frame/design.md).
- **Wiring:** [power netlist](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/phases/01-power/design.md) · [controller pins](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/phases/02-controller/design.md) · [standalone wiring](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/phases/15-standalone/design.md).
- **Onshape:** [set-up steps](https://github.com/Normansrule/Gonioreflectometer-Open-Source/blob/main/phases/00-plan/design.md#onshape-set-up) — import the STEP files, edit, export STEP + STL back.

## From drawing to print

`cad/fit.yaml` holds what the fit coupon showed (`make fit m2_tap=… pocket=… m8_bore=… m8_nut=… m2=… length=…`, step M03.4); every part is drawn with those values. After export, `tools/cad/orient.py` lays each STL the way it prints (least downward surface off the bed, at least 4 cm² on it); the STEP file stays as the part sits in the machine. `cad/PRINT.md` lists what is left unsupported and which parts need supports. A ceiling held at both ends of a span of at most 30 mm counts as printable: a flat bridge, or an arch such as the top of a motor's boss hole in a standing plate. Parts are drawn to stay under the mark where their function allows: undersides on 50° wedges (belt rim, pulley and drum flanges, arm socket, motor-bracket feet), gussets under the two camera plates (the scan camera's clamp block also got a flat base to stand on) and walls under wide ceilings (scan risers). The lamp tube LSR-05a is the one core part still printed with supports: in its heatsink pocket and its 1.2 mm polarizer slot.
