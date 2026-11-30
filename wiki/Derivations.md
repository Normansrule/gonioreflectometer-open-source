<!-- generated from wiki/src/Derivations.md by tools/refs_bib.py - edit the source -->

# Derivations

Every equation the software uses, derived step by step, with the file that implements it. Summary without the steps: [Theory](Theory.md). Symbols: angles in degrees unless a formula needs radians; unit vectors carry a hat.

| \#  | Result                                            | Used in                               |
|-----|---------------------------------------------------|---------------------------------------|
| 1   | Pose to sample normal and angles                  | `gantry/kinematics.py`, trainer       |
| 2   | Mirror check: M3 = M4 / 2                         | `calibration.py`                      |
| 3   | Camera counts to absolute BRDF                    | `brdf/`, `calibration.py`             |
| 4   | Lambert term ρ/π                                  | `fit.py`                              |
| 5   | GGX distribution and its normalisation            | `fit.py`, renderers                   |
| 6   | Smith shadowing in the form the code uses         | `fit.py`                              |
| 7   | Steps per degree                                  | firmware settings, `gantry/config.py` |
| 8   | Motion profile and move time                      | `twin.py`                             |
| 9   | Stepper torque, stiffness, natural frequency, sag | `twin.py`                             |
| 10  | Reflected inertia and parallel axes               | `twin.py`, `tools/twin_model.py`      |
| 11  | Slip filter                                       | `gantry/slip.py`                      |
| 12  | High Dynamic Range (HDR) merge                    | `hdr/merge.py`                        |
| 13  | Two-point alignment in a headset                  | `docs/og/xr.js`                       |
| 14  | Ray tracing the lobe                              | `docs/og/light.js`                    |

## 1 · Pose to normal and angles (Ansari-Asl et al., 2024)

The sample sits on three nested rotations: table (M3, about z), tilt (M2, about y), spin (M1, about the normal). A vector fixed in the sample is taken to the machine frame by

``` math
R=R_z(M_3)\,R_y(-M_2)\,R_x(M_1)
```

The sample normal is the sample’s x axis. A rotation about x leaves x unchanged, so M1 drops out:

``` math
\hat n=R\,\hat x=R_z(M_3)\,R_y(-M_2)\,\hat x=R_z(M_3)\begin{bmatrix}\cos M_2\\0\\ \sin M_2\end{bmatrix}=\begin{bmatrix}\cos M_3\cos M_2\\ \sin M_3\cos M_2\\ \sin M_2\end{bmatrix}
```

Check: M2 = 90° gives n = (0, 0, 1), the sample facing up. The lamp rides the arm at azimuth M4 and the camera is fixed on +x, both at the height of the zero point:

``` math
\hat l=\begin{bmatrix}\cos M_4\\ \sin M_4\\0\end{bmatrix},\qquad \hat v=\begin{bmatrix}1\\0\\0\end{bmatrix},\qquad \cos\theta_i=\hat n\cdot\hat l,\qquad \cos\theta_r=\hat n\cdot\hat v
```

In the plane (M2 = 0): n·v = cos M3 and n·l = cos M3 cos M4 + sin M3 sin M4 = cos(M4 − M3), so

``` math
\theta_r=|M_3|,\qquad \theta_i=|M_4-M_3|
```

## 2 · Mirror check (Ansari-Asl et al., 2024)

A mirror sends light to r = 2(n·l)n − l. The camera sees it when r = v, which needs v and l on opposite sides of n at equal angles. In the plane that is M3 − 0 = M4 − M3:

``` math
M_3=\tfrac{M_4}{2}
```

The measured peak position minus M4/2 is the table’s angle offset.

## 3 · Camera counts to absolute BRDF (Hanrahan, 2016; Nicodemus et al., 1977)

1.  Definition: f = dL_r / dE_i (reflected radiance per incident irradiance).
2.  A small lamp of intensity I at distance d gives the sample irradiance E = (I / d²) cos θi.
3.  The radiance toward the camera is L = f · E.
4.  A linear camera (dark level subtracted, exposure t) reads S = k · L · t for some constant k.
5.  A white reference of known reflectance ρ_w, Lambertian so f_w = ρ_w / π (section 4), read at incidence θ_w with the same lamp and exposure: S_w = k (ρ_w / π)(I / d²) cos θ_w · t.
6.  Divide. k, I, d and t cancel:

``` math
f=\frac{\rho_w}{\pi}\,\frac{S}{S_w}\,\frac{\cos\theta_w}{\cos\theta_i}
```

Holds only while the lamp output and exposure are the same for both readings; the reference shots at the start and end of a run measure the drift.

## 4 · Lambert term (Hanrahan, 2016)

A surface that reflects the fraction ρ equally in all directions has constant f. Energy leaving, per unit irradiance:

``` math
\rho=\int_{H^2} f\cos\theta\,d\omega=f\int_0^{2\pi}\!\!\int_0^{\pi/2}\cos\theta\sin\theta\,d\theta\,d\varphi=f\cdot2\pi\cdot\tfrac12=\pi f\quad\Rightarrow\quad f=\frac{\rho}{\pi}
```

## 5 · GGX distribution (Trowbridge & Reitz, 1975; Walter et al., 2007)

D(h) is the density of microfacet normals around the surface normal, with α = roughness². With c = n·h:

``` math
D=\frac{\alpha^2}{\pi\left(c^2(\alpha^2-1)+1\right)^2}
```

It must project to unit area: ∫ D c dω = 1. Substitute w = c²(α² − 1) + 1, so c dc = dw / (2(α² − 1)); w runs from 1 (c = 0) to α² (c = 1):

``` math
\int_0^{2\pi}\!\!\int_0^{1}\frac{\alpha^2\,c}{\pi\,(c^2(\alpha^2-1)+1)^2}\,dc\,d\varphi=\frac{\alpha^2}{\alpha^2-1}\int_{1}^{\alpha^2}\frac{dw}{w^2}=\frac{\alpha^2}{\alpha^2-1}\left(1-\frac{1}{\alpha^2}\right)=1
```

The specular term divides by 4 cos θi cos θr: the 4 cos θ comes from changing variables from the half vector to the reflected direction (dω_h = dω_r / (4 ω_r·h)), the remaining cosines from the definition of f in section 3 and the projected facet area.

## 6 · Smith shadowing as coded (Heitz, 2014; Smith, 1967)

For GGX the Smith function of one direction with cosine c is

``` math
\Lambda(c)=\frac{-1+\sqrt{1+\alpha^2\,(1-c^2)/c^2}}{2}=\frac{-1+\sqrt{c^2(1-\alpha^2)+\alpha^2}\,/\,c}{2}
```

The height-correlated form is G₂ = 1 / (1 + Λ(c_i) + Λ(c_o)). The two −1/2 terms cancel the 1:

``` math
1+\Lambda(c_i)+\Lambda(c_o)=\frac{1}{2}\left(\frac{\sqrt{c_i^2(1-\alpha^2)+\alpha^2}}{c_i}+\frac{\sqrt{c_o^2(1-\alpha^2)+\alpha^2}}{c_o}\right)
```

``` math
G_2=\frac{2\,c_i\,c_o}{c_o\sqrt{c_i^2(1-\alpha^2)+\alpha^2}+c_i\sqrt{c_o^2(1-\alpha^2)+\alpha^2}}
```

This is the line in `fit.py`. With the Schlick Fresnel term (Schlick, 1994) and F₀ = 0.04(1 − m) + ρm, the fitted model is the one in [Theory](Theory.md).

## 7 · Steps per degree

A 1.8° motor has 200 full steps per turn. With μ microsteps per step and a reduction G (motor turns per axis turn):

``` math
\text{steps per degree}=\frac{200\,\mu\,G}{360}
```

| Axis | μ   | G                                     | Steps per degree | One microstep |
|------|-----|---------------------------------------|------------------|---------------|
| M4   | 16  | 24 (480-tooth ring / 20-tooth pulley) | 213.333          | 0.0047°       |
| M3   | 16  | 5 (100 / 20)                          | 44.444           | 0.0225°       |
| M2   | 32  | 3 (60 / 20)                           | 53.333           | 0.0188°       |
| M1   | 64  | 1                                     | 35.556           | 0.0281°       |

## 8 · Motion profile

The controller accelerates at a to a rate v, cruises, and decelerates at a. Distance covered while accelerating: v²/(2a); the same while stopping. So a move of length d reaches v only if d ≥ v²/a.

``` math
d\ge\frac{v^2}{a}:\quad t=\underbrace{\frac{v}{a}}_{\text{up}}+\underbrace{\frac{d-v^2/a}{v}}_{\text{cruise}}+\underbrace{\frac{v}{a}}_{\text{down}}=\frac{d}{v}+\frac{v}{a};\qquad d<\frac{v^2}{a}:\quad t=2\sqrt{\frac{d}{a}}
```

Example: M4 through 180° at 10°/s and 30°/s² takes 18 + 0.33 = 18.33 s. For a move of several axes the path length is the Euclidean norm of the angle changes with direction u; the rate and acceleration along the path are limited by the tightest axis: v = min(feed, v_k / \|u_k\|), a = min(a_k / \|u_k\|).

## 9 · Stepper torque, stiffness, natural frequency, sag (Acarnley, 2002)

1.  A hybrid stepper with N_r = 50 rotor teeth and phase currents i_a, i_b gives the torque T = K_t(−i_a sin N_rθ + i_b cos N_rθ).
2.  A microstepping driver sets i_a = I cos φ, i_b = I sin φ. Then T = K_t I sin(φ − N_rθ): the rotor is pulled to the angle φ / N_r like a spring.
3.  The datasheet holding torque is with both phases at the rated current I_r, a current vector of length √2 I_r: T_h = √2 K_t I_r. (Assumed: the usual convention; the listing does not say.)
4.  The driver is set in RMS per phase, so the vector length is √2 I_rms. The peak torque at the run current is

``` math
T_{\max}=K_t\sqrt2\,I_{\mathrm{rms}}=T_h\,\frac{I_{\mathrm{rms}}}{I_r}\qquad\text{(M4: }0.42\times0.8/1.5=0.224\ \mathrm{N\,m)}
```

5.  With the commanded rotor angle θ_c: T = T_max sin(N_r(θ_c − θ_m)). Near zero error the slope is T_max N_r per radian.
6.  Through a reduction G (θ_m = Gθ) with efficiency η, the torque at the axis is ηG·T and the rotor error is G times the axis error, so the stiffness at the axis is

``` math
k=\eta\,G^2\,T_{\max}\,N_r\qquad\text{(M4: }0.95\times24^2\times0.224\times50=6129\ \mathrm{N\,m/rad)}
```

7.  With the inertia J of section 10 the axis rings at

``` math
f_n=\frac{1}{2\pi}\sqrt{\frac{k}{J}}\qquad\text{(M4: }J=0.0128\ \mathrm{kg\,m^2}\Rightarrow110\ \mathrm{Hz)}
```

8.  A steady load torque τ (gravity on the tilt axis) is held at the error Δθ = τ / k: the static sag.
9.  The torque peaks at a rotor error of 90 electrical degrees = 1.8°. Past 180 electrical degrees (3.6°) the rotor falls to the next stable point, 7.2° away: one lost cycle of four full steps. At the axis that is 7.2° / G.

## 10 · Reflected inertia and parallel axes

Kinetic energy of the rotor (inertia J_r) when the axis turns at ω: ½ J_r (Gω)² = ½ (G² J_r) ω². So the rotor counts as G² J_r at the axis:

``` math
J=J_{\mathrm{load}}+G^2J_r
```

A part of mass m with inertia tensor I_c about its own centre, whose centre is a distance r from the axis û, adds

``` math
J_{\mathrm{part}}=\hat u^\top I_c\,\hat u+m\,r^2
```

Check used in the tests: with the motors off, the tilt group swings about its axis as a compound pendulum, f = (1/2π)√(m g d / J), where d is the distance of its centre of mass from the axis. The simulation matches this within 2 %.

## 11 · Slip filter (Kalman, 1960)

State per axis: d = true − commanded angle, s = creep per degree. A move of a degrees adds a·s to d: x ← F x with F = \[\[1, a\], \[0, 1\]\]. Uncertainty grows with travel: P ← F P Fᵀ + Q, Q = diag(q a, q_s a). A home-switch reference measures y = d + noise of variance r, so H = \[1, 0\] and

``` math
K=\frac{PH^\top}{HPH^\top+r},\qquad \hat x\leftarrow\hat x+K\,(y-\hat d),\qquad P\leftarrow(I-KH)P
```

Between references the bound on the angle error is 2√P_dd. When it passes the budget the axis goes back to its switch.

## 12 · HDR merge (Debevec & Malik, 1997)

A pixel value Z is some unknown increasing function of exposure: Z = f(E·Δt). Take g = ln f⁻¹: g(Z) = ln E + ln Δt. Photographing the same scene at several Δt gives many such equations; least squares, with a smoothness term, recovers g. Each exposure then gives an estimate of ln E, averaged with a weight w that is small near 0 and 255 where the pixel is clipped:

``` math
\ln E_i=\frac{\sum_j w(Z_{ij})\left(g(Z_{ij})-\ln\Delta t_j\right)}{\sum_j w(Z_{ij})}
```

Test: frames encoded with gamma 2.2 come back linear in radiance (log-log slope 1.00 ± 0.08).

## 13 · Two-point alignment in a headset

The user touches the zero point (p₀) and the camera lens (p₁), given by the headset in metres, y up. The machine’s +x axis runs from the zero point to the camera, and its z axis is up. A rotation by ψ about the headset’s y axis takes +x to (cos ψ, 0, −sin ψ). Setting that equal to the horizontal direction (dx, 0, dz) of p₁ − p₀:

``` math
\psi=\mathrm{atan2}(-dz,\,dx),\qquad M=T(p_0)\,R_y(\psi)\,R_x(-90^\circ)\,S(0.001)\,T(0,0,-z_0)
```

R_x(−90°) turns the machine’s z-up into the headset’s y-up, S converts millimetres to metres, and the last translation puts the zero point (height z₀ = 150 mm) at p₀. The residual ‖p₁ − p₀‖ − 0.350 m is logged: it is the error of the two touches along the camera axis.

## 14 · Ray tracing the lobe (Walter et al., 2007)

The formula of sections 5 and 6 can be checked without evaluating it: follow random rays. Each ray meets one microfacet; draw the facet’s normal h at random, bounce the ray off it like a mirror, and count where the rays leave.

1.  Facets are drawn with the probability density p(h) = D(h) cos θh per solid angle (it integrates to 1: section 5). With two random numbers u₁, u₂ in \[0, 1):

``` math
\cos\theta_h=\sqrt{\frac{1-u_1}{1+(\alpha^2-1)\,u_1}},\qquad \varphi_h=2\pi u_2
```

2.  The bounce is ô = 2(l̂·ĥ)ĥ − l̂. Changing variables from ĥ to ô stretches solid angle by 4(ô·ĥ), so the density of outgoing directions is

``` math
p(\hat o)=\frac{D\cos\theta_h}{4\,(\hat o\cdot\hat h)}
```

3.  Each ray carries the weight (specular BRDF × cos θo) / p. The D cancels, which is why this sampling suits shiny surfaces:

``` math
w=\frac{D\,G\,F}{4\cos\theta_i\cos\theta_o}\cdot\cos\theta_o\cdot\frac{4\,(\hat o\cdot\hat h)}{D\cos\theta_h}=\frac{G\,F\,(\hat o\cdot\hat h)}{\cos\theta_i\cos\theta_h}
```

4.  Diffuse rays are drawn with p(ô) = cos θo / π, so their weight is (diffuse BRDF × cos θo) / p = (1 − m)(1 − F)ρ.
5.  Half the rays are specular and half diffuse; each weight is divided by ½. A ray that bounces into the surface gets weight 0.
6.  The mean weight of all rays estimates the fraction of light that leaves the surface, ∫ f cos θo dω. The mean weight per unit solid angle in a small bin estimates f cos θo there. The error falls as 1/√N.

Check (in the tests, 200 000 rays, roughness 0.6, θi = 40°): the fraction leaving is 0.2259 by rays and 0.2258 by integrating the formula; every 3° bin of the lobe agrees within 10 % with the formula averaged over the same bin.

## References

Acarnley, P. P. (2002). *Stepping motors: A guide to theory and practice* (4th ed.).

Ansari-Asl, M., Barbieri, M., Obein, G., & Hardeberg, J. Y. (2024). Optical and electromechanical design and implementation of an advanced multispectral device to capture material appearance. *Journal of Imaging*, *10*(3), 55. <https://doi.org/10.3390/jimaging10030055>

Debevec, P., & Malik, J. (1997). Recovering high dynamic range radiance maps from photographs. *Proc. SIGGRAPH ’97*. <https://pauldebevec.com/Research/HDR/debevec-siggraph97.pdf>

Hanrahan, P. (2016). *Reflection models I: Ideal materials*.

Heitz, E. (2014). Understanding the masking-shadowing function in microfacet-based BRDFs. *Journal of Computer Graphics Techniques*, *3*(2), 48–107. <https://jcgt.org/published/0003/02/03/paper.pdf>

Kalman, R. E. (1960). A new approach to linear filtering and prediction problems. *Journal of Basic Engineering*, *82*(1), 35–45. <https://doi.org/10.1115/1.3662552>

Nicodemus, F. E., Richmond, J. C., Hsia, J. J., Ginsberg, I. W., & Limperis, T. (1977). Geometrical considerations and nomenclature for reflectance. *NBS Monograph*, *160*. <https://doi.org/10.6028/NBS.MONO.160>

Schlick, C. (1994). An inexpensive BRDF model for physically-based rendering. *Computer Graphics Forum*, *13*(3).

Smith, B. G. (1967). Geometrical shadowing of a random rough surface. *IEEE Transactions on Antennas and Propagation*, *15*(5), 668–671. <https://ui.adsabs.harvard.edu/abs/1967ITAP...15..668S/abstract>

Trowbridge, T. S., & Reitz, K. P. (1975). Average irregularity representation of a rough surface for ray reflection. *Journal of the Optical Society of America*, *65*(5), 531–536. <https://doi.org/10.1364/JOSA.65.000531>

Walter, B., Marschner, S., Li, H., & Torrance, K. (2007). Microfacet models for refraction through rough surfaces. *Eurographics Symposium on Rendering*.
