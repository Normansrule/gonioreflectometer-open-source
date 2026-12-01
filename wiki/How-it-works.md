<!-- generated from wiki/src/How-it-works.md by tools/refs_bib.py - edit the source -->

# How it works

## What is measured

The BRDF $f_r$ is reflected radiance per unit incident irradiance, for one incoming and one outgoing direction (Hanrahan, 2016; Nicodemus et al., 1977):

``` math
f_r(\omega_i\to\omega_r)=\frac{dL_r(\omega_i\to\omega_r)}{dE_i}\;[\mathrm{sr}^{-1}]
```

Isotropic materials need 3 angles; anisotropic ones (brushed metal, satin) need 4 (Ward, 1992).

## Geometry

One zero point; every axis turns about it.

| Axis | Moves                       | Range   |
|------|-----------------------------|---------|
| M4   | light arm around the sample | 20–324° |
| M3   | table (sample yaw)          | ±180°   |
| M2   | sample tilt                 | ±90°    |
| M1   | sample spin                 | ±180°   |

- Measuring camera fixed at 350 mm; light 300 mm from the zero point.
- Light on a horizontal ring: M3 and M2 already turn the sample to every direction an overhead light could reach, so the arm stays low, stiff and out of the light path (Ansari-Asl et al., 2024).
- In-plane, the mirror peak sits at M3 = M4 / 2.
- Light within 20° of the camera is out of reach: pure back-scatter is not measured.

## One measurement

1.  Move to a pose (inverse kinematics from $\theta_i, \theta_r, \Delta\varphi$).
2.  Capture at fixed exposure; several exposures for high dynamic range (HDR) (Debevec & Malik, 1997).
3.  Subtract dark frame, linearise, divide by the white reference ([Calibration](Calibration.md)).
4.  Fit Lambert + GGX microfacet model (Trowbridge & Reitz, 1975; Walter et al., 2007) → game-engine material.

## Which poses

| Plan          | Poses                                                                                                                                                  | Shots                           | Command                                       |
|---------------|--------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------|-----------------------------------------------|
| Mirror sweep  | lamp at $2\theta$, table 3° either side in 0.2° steps                                                                                                  | 31                              | `opengonio capture mirror --theta 30`         |
| In-plane grid | every reachable pair $\theta_i, \theta_r$ in the plane of lamp and camera                                                                              | 78 at 10°                       | `opengonio capture inplane --step 10`         |
| Isotropic     | $\theta_i \le \theta_r$ (reciprocity), $\Delta\varphi$ 0° to 180°                                                                                      | 176 at 15°, 1223 at 7.5°        | `opengonio capture isotropic --step 15`       |
| Adaptive      | the 30° isotropic grid (20 shots), then the midpoint between neighbours whose value differs by more than 20 %, at half the spacing, down to `--finest` | simulator: plastic 27, matte 20 | `opengonio capture adaptive --finest 15`      |
| Spin          | one pose 10° off the mirror angle, sample turned about its normal                                                                                      | 13 at 15°                       | `opengonio capture spin --theta 30 --step 15` |

Every plan adds a reference shot before and after. The adaptive plan is a simple refinement rule on a regular lattice (adaptive acquisition in general: (Dupuy & Jakob, 2018)). On the simulated plastic it gives the full grid’s fit from 27 shots instead of 176; that is a best case, because the simulated material is exactly the model being fitted, and nothing has been measured on a machine. A highlight narrower than 30° that is not on the mirror direction can fall between the first pass’s poses and be missed: use the full grid for tilted or structured surfaces.

Full equations: [Theory](Theory.md).

## References

Ansari-Asl, M., Barbieri, M., Obein, G., & Hardeberg, J. Y. (2024). Optical and electromechanical design and implementation of an advanced multispectral device to capture material appearance. *Journal of Imaging*, *10*(3), 55. <https://doi.org/10.3390/jimaging10030055>

Debevec, P., & Malik, J. (1997). Recovering high dynamic range radiance maps from photographs. *Proc. SIGGRAPH ’97*. <https://pauldebevec.com/Research/HDR/debevec-siggraph97.pdf>

Dupuy, J., & Jakob, W. (2018). *An adaptive parameterization for efficient material acquisition and rendering*. <https://rgl.epfl.ch/publications/Dupuy2018Adaptive>

Hanrahan, P. (2016). *Reflection models I: Ideal materials*.

Nicodemus, F. E., Richmond, J. C., Hsia, J. J., Ginsberg, I. W., & Limperis, T. (1977). Geometrical considerations and nomenclature for reflectance. *NBS Monograph*, *160*. <https://doi.org/10.6028/NBS.MONO.160>

Trowbridge, T. S., & Reitz, K. P. (1975). Average irregularity representation of a rough surface for ray reflection. *Journal of the Optical Society of America*, *65*(5), 531–536. <https://doi.org/10.1364/JOSA.65.000531>

Walter, B., Marschner, S., Li, H., & Torrance, K. (2007). Microfacet models for refraction through rough surfaces. *Eurographics Symposium on Rendering*.

Ward, G. J. (1992). Measuring and modeling anisotropic reflection. *ACM SIGGRAPH Computer Graphics*, *26*(2), 265–272. <https://doi.org/10.1145/142920.134078>
