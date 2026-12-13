<!-- generated from wiki/src/Glossary.md by tools/refs_bib.py - edit the source -->

# Glossary

The words this project uses, in one line each. Longer explanations: [How it works](How-it-works.md), [Theory](Theory.md).

## Evidence words

Every claim in this project carries one of these.

| Word                   | Meaning                                                                                                                            |
|------------------------|------------------------------------------------------------------------------------------------------------------------------------|
| **Simulated**          | Produced by the software running against the simulated machine. Shows the software chain works; says nothing about a real machine. |
| **Modeled**            | Worked out from the design: the CAD model, a datasheet value or a formula. Not run, not measured.                                  |
| **Measured**           | Taken from a built machine, with a run folder to back it. Nothing is measured yet.                                                 |
| **Blocked**            | Must not be built or powered as designed (the colour LED bank).                                                                    |
| **Held-out error**     | Error on photos kept out of a fit, so the fit cannot have memorized them.                                                          |
| **Learned correction** | A factor fitted to what the three-number material gets wrong, kept only if it lowers the held-out error.                           |

## Light and materials

| Term                                 | Meaning                                                                                                                                                           |
|--------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **BRDF**                             | Bidirectional reflectance distribution function: how much of the light arriving from one direction leaves toward each other direction.                            |
| **Gonioreflectometer**               | An instrument that measures a BRDF by moving a light and a detector (here the sample and a lamp) through many angles.                                             |
| **Incidence angle** $\theta_i$       | Angle between the incoming light and the sample’s normal.                                                                                                         |
| **Reflection angle** $\theta_r$      | Angle between the view direction (the camera) and the sample’s normal.                                                                                            |
| **Normal**                           | The direction pointing straight out of the sample’s surface.                                                                                                      |
| **In-plane**                         | Light, normal and camera lie in one plane. Out of plane: they do not (needs the tilt axis).                                                                       |
| **Specular**                         | Mirror-like reflection, concentrated near the mirror angle ($\theta_r = \theta_i$).                                                                               |
| **Diffuse**                          | Reflection spread evenly in all directions, like chalk.                                                                                                           |
| **Lobe**                             | The shape of the reflected light around the mirror direction: narrow for glossy, wide for rough.                                                                  |
| **Isotropic**                        | Looks the same when the sample is turned about its normal. Anisotropic: it does not (brushed metal, fabric).                                                      |
| **GGX**                              | The microfacet reflectance model the software fits (Walter et al., 2007), also called Trowbridge-Reitz (Trowbridge & Reitz, 1975). Game engines use the same one. |
| **Base colour, roughness, metallic** | The three numbers of a game-engine material: its colour, how wide its lobe is, and whether it reflects like a metal.                                              |
| **PTFE**                             | Polytetrafluoroethylene: a white plastic that reflects almost evenly, used as the brightness reference.                                                           |
| **CRI**                              | Colour Rendering Index: how faithfully a lamp shows colours, out of 100.                                                                                          |
| **COB**                              | Chip-on-board: many LED chips on one small plate, the lamp used here.                                                                                             |

## Machine

| Term              | Meaning                                                                                                  |
|-------------------|----------------------------------------------------------------------------------------------------------|
| **M1 to M4**      | The four motors: M4 swings the lamp arm, M3 turns the table, M2 tilts the sample, M1 spins it.           |
| **Stepper motor** | A motor that turns in small fixed steps, so position is known by counting. NEMA 17 is its mounting size. |
| **Homing**        | Driving an axis to its home switch so the software knows where it is.                                    |
| **Endstop**       | A home switch. Limit switch: a switch that cuts motor power past the end of travel.                      |
| **E-stop**        | Emergency stop: a latching button that cuts motor power.                                                 |
| **grblHAL**       | The motion firmware on the motor board (BTT SKR Pico).                                                   |
| **Hub**           | The ESP32-S3 board that reads the keypads and sensors.                                                   |
| **BOM**           | Bill of materials: the parts list.                                                                       |
| **STEP, STL**     | 3D file formats: STEP for CAD (computer-aided design) programs, STL for 3D printers.                     |

## Software and graphics

| Term                   | Meaning                                                                                                |
|------------------------|--------------------------------------------------------------------------------------------------------|
| **Run**                | One measurement: a folder with the photos, their angles and a manifest.                                |
| **Plan**               | The list of poses a run visits (mirror sweep, in-plane grid, isotropic, spin, adaptive).               |
| **Fit**                | Finding the base colour, roughness and metallic whose model curve best matches a run.                  |
| **CSV**                | Comma-separated values: a plain-text table.                                                            |
| **glTF, GLB**          | The 3D file format game engines and Blender read; GLB is its single-file form.                         |
| **Visual hull**        | A 3D shape carved from an object’s outlines seen from many sides.                                      |
| **Photometric stereo** | Finding surface direction at each pixel from photos under different lights.                            |
| **Physics twin**       | A rigid-body simulation of the four axes (in the MuJoCo engine) for move times, lag and torque margin. |
| **AR, VR, XR**         | Augmented reality, virtual reality, and both together (extended reality).                              |
| **WebGL, WebXR**       | Browser features for 3D graphics and for headsets.                                                     |
| **WCAG**               | Web Content Accessibility Guidelines.                                                                  |

## References

Trowbridge, T. S., & Reitz, K. P. (1975). Average irregularity representation of a rough surface for ray reflection. *Journal of the Optical Society of America*, *65*(5), 531–536. <https://doi.org/10.1364/JOSA.65.000531>

Walter, B., Marschner, S., Li, H., & Torrance, K. (2007). Microfacet models for refraction through rough surfaces. *Eurographics Symposium on Rendering*.
