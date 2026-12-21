/* docs/light.html: one measurement in slow motion (lamp -> sample -> lobe -> camera -> counts -> BRDF), with the
   numbers of every step, then every derivation from wiki/src/Derivations.md (docs/derive-data.js).
   The reflectance terms equal software/src/opengonio/fit.py ggx (software/tests/test_light.py). */
(function () {
  "use strict";
  const RAD = Math.PI / 180;
  const DEMO = { rho_w: 0.99, white_pose: { M4: 60, M3: 30 }, counts_per_unit: 4000, dark_counts: 12 };   // demo values, not measurements

  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const unit = a => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const deg = x => Math.acos(Math.min(1, Math.max(-1, x))) / RAD;

  /* fit.py ggx() for unit vectors n (normal), l (to the lamp), v (to the eye). m.lambert: an ideal diffuser, rho / pi. */
  function parts(n, l, v, m) {
    const ci = dot(n, l), co = dot(n, v), lit = ci > 1e-9 && co > 1e-9;
    const h = unit([l[0] + v[0], l[1] + v[1], l[2] + v[2]]), ch = dot(n, h), vh = Math.min(1, Math.max(0, dot(l, h)));
    const a = Math.max(m.rough * m.rough, 1e-4), a2 = a * a;
    const D = a2 / (Math.PI * Math.pow(ch * ch * (a2 - 1) + 1, 2));
    const G = lit ? 2 * ci * co / (co * Math.sqrt(ci * ci * (1 - a2) + a2) + ci * Math.sqrt(co * co * (1 - a2) + a2)) : 0;
    const f0 = 0.04 * (1 - m.metal) + m.base * m.metal, F = f0 + (1 - f0) * Math.pow(1 - vh, 5);
    let spec = lit ? D * G * F / (4 * ci * co) : 0, diff = lit ? (1 - m.metal) * (1 - F) * m.base / Math.PI : 0;
    if (m.lambert) { spec = 0; diff = lit ? m.base / Math.PI : 0; }
    return { ci, co, ch, vh, a, a2, D, G, F, f0, spec, diff, f: spec + diff, lit, h };
  }
  /* Machine frame: +Z up, +X toward the eye (camera), origin at the zero point. Azimuth is measured around Z from +X,
     altitude up from the ring plane. Light: azimuth M4, altitude 0. Eye: azimuth 0, altitude 0. Normal: azimuth M3, altitude M2. */
  function geometry(m4, m3, m2) {
    m2 = m2 || 0;
    const l = [Math.cos(m4 * RAD), Math.sin(m4 * RAD), 0], v = [1, 0, 0];
    const n = [Math.cos(m3 * RAD) * Math.cos(m2 * RAD), Math.sin(m3 * RAD) * Math.cos(m2 * RAD), Math.sin(m2 * RAD)];
    const t = [-Math.sin(m3 * RAD), Math.cos(m3 * RAD), 0];                                  /* R y: in the sample face, horizontal */
    const b = [-Math.cos(m3 * RAD) * Math.sin(m2 * RAD), -Math.sin(m3 * RAD) * Math.sin(m2 * RAD), Math.cos(m2 * RAD)];   /* R z */
    const az = w => Math.atan2(dot(w, b), dot(w, t)) / RAD;                                  /* azimuth in the sample's own frame */
    return { l, v, n, t, b, phi_i: az(l), phi_r: az(v), phase: deg(dot(l, v)) };
  }
  function terms(m4, m3, base, rough, metal, m2, lambert) {
    const g = geometry(m4, m3, m2), p = parts(g.n, g.l, g.v, { base, rough, metal, lambert });
    const dphi = Math.abs(((g.phi_r - g.phi_i + 540) % 360) - 180);
    return Object.assign(p, { theta_i: deg(p.ci), theta_r: deg(p.co), theta_h: deg(p.ch), phi_i: g.phi_i, phi_r: g.phi_r, dphi, phase: g.phase,
      mirror_m3: m4 / 2, n: g.n, l: g.l, v: g.v, light: { azimuth: m4, altitude: 0 }, eye: { azimuth: 0, altitude: 0 }, normal: { azimuth: m3, altitude: m2 || 0 } });
  }

  /* What the camera reads, in relative units, and the BRDF recovered from the two readings exactly as derivation 3
     does. I = lamp intensity (1 = the unit). Counts are whole numbers, as on a sensor. */
  function measure(m4, m3, base, rough, metal, m2, lambert, I) {
    I = I === undefined ? 1 : I;
    const t = terms(m4, m3, base, rough, metal, m2, lambert), K = DEMO.counts_per_unit, dark = DEMO.dark_counts;
    const E = t.lit ? I * t.ci : 0, L = t.f * E, S = Math.round(K * L) + dark;
    const cw = Math.cos((DEMO.white_pose.M4 - DEMO.white_pose.M3) * RAD), fw = DEMO.rho_w / Math.PI;
    const Sw = Math.round(K * fw * I * cw) + dark;
    const f_back = t.lit ? fw * ((S - dark) / (Sw - dark)) * (cw / t.ci) : 0;
    return { I, E, L, S, Sw, dark, cw, fw, theta_w: DEMO.white_pose.M4 - DEMO.white_pose.M3, f_back, f: t.f };
  }

  /* ---------- ray tracing: the same lobe from random rays (derivation 14) ---------- */
  function rng(seed) { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) >>> 0; let x = s; x = Math.imul(x ^ (x >>> 15), x | 1); x ^= x + Math.imul(x ^ (x >>> 7), x | 61); return ((x ^ (x >>> 14)) >>> 0) / 4294967296; }; }
  /* Sample frame: normal +Z, light in the XZ plane at theta_i. Returns the tally of n rays:
     bins[k] = estimate of f cos(theta_o) in the plane of incidence at out[k] degrees (negative = the mirror side),
     albedo = fraction of the light that leaves the surface, rays = a few traced directions to draw. */
  function trace(theta_i, m, n, seed, state) {
    const R = rng(seed || 1), ti = theta_i * RAD, l = [Math.sin(ti), 0, Math.cos(ti)], ci = l[2];
    const a = Math.max(m.rough * m.rough, 1e-4), a2 = a * a, f0 = 0.04 * (1 - m.metal) + m.base * m.metal;
    const W = 3, NB = Math.round(180 / W), band = 6 * RAD;
    const st = state || { n: 0, sum: 0, bins: new Float64Array(NB), rays: [] };
    const G2 = (c1, c2) => 2 * c1 * c2 / (c2 * Math.sqrt(c1 * c1 * (1 - a2) + a2) + c1 * Math.sqrt(c2 * c2 * (1 - a2) + a2));
    for (let k = 0; k < n; k++) {
      const u1 = R(), u2 = R(), pick = R();
      let o, w;
      if (m.lambert || pick < 0.5) {                                   /* diffuse: cosine-weighted direction */
        const r = Math.sqrt(u1), ph = 2 * Math.PI * u2; o = [r * Math.cos(ph), r * Math.sin(ph), Math.sqrt(1 - u1)];
        if (m.lambert) w = m.base;
        else { const h = unit([l[0] + o[0], l[1] + o[1], l[2] + o[2]]), F = f0 + (1 - f0) * Math.pow(1 - Math.min(1, Math.max(0, dot(l, h))), 5); w = (1 - m.metal) * (1 - F) * m.base / 0.5; }
      } else {                                                         /* specular: a microfacet normal drawn from GGX, then a mirror bounce */
        const ct = Math.sqrt((1 - u1) / (1 + (a2 - 1) * u1)), sn = Math.sqrt(Math.max(0, 1 - ct * ct)), ph = 2 * Math.PI * u2;
        const h = [sn * Math.cos(ph), sn * Math.sin(ph), ct], lh = dot(l, h);
        o = [2 * lh * h[0] - l[0], 2 * lh * h[1] - l[1], 2 * lh * h[2] - l[2]];
        if (lh <= 0 || o[2] <= 0) w = 0;                               /* bounced into the surface: absorbed */
        else { const F = f0 + (1 - f0) * Math.pow(1 - Math.min(1, lh), 5); w = G2(ci, o[2]) * F * lh / (ci * ct) / 0.5; }
      }
      st.n++;
      if (!(w > 0)) continue;
      st.sum += w;
      if (Math.abs(o[1]) < Math.sin(band)) { const psi = Math.atan2(o[0], o[2]) / RAD, b = Math.floor((psi + 90) / W); if (b >= 0 && b < NB) st.bins[b] += w; }
      if (st.rays.length < 220 && Math.abs(o[1]) < 0.35) st.rays.push([Math.atan2(o[0], o[2]) / RAD, w]);
    }
    const dOmega = (W * RAD) * 2 * Math.sin(band);
    return { state: st, n: st.n, albedo: st.sum / st.n, out: Array.from(st.bins, (_, i) => -90 + (i + 0.5) * W), est: Array.from(st.bins, v => v / (st.n * dOmega)), rays: st.rays, bin_deg: W, band_deg: 6 };
  }
  /* f cos(theta_o) in the plane of incidence at psi degrees from the normal (negative = the mirror side). */
  function inPlane(theta_i, m, psi) {
    const ti = theta_i * RAD, p = psi * RAD, r = parts([0, 0, 1], [Math.sin(ti), 0, Math.cos(ti)], [Math.sin(p), 0, Math.cos(p)], m);
    return r.f * Math.max(0, Math.cos(p));
  }
  /* The formula averaged over one counting bin of the ray tracer: 3 degrees along the plane, 6 degrees to each side of it. */
  function inBand(theta_i, m, psi) {
    const ti = theta_i * RAD, l = [Math.sin(ti), 0, Math.cos(ti)]; let s = 0, w = 0;
    for (let i = 0; i < 6; i++) { const p = (psi - 1.5 + (i + 0.5) * 0.5) * RAD;
      for (let j = 0; j < 12; j++) { const be = (-6 + (j + 0.5)) * RAD, cb = Math.cos(be), o = [cb * Math.sin(p), Math.sin(be), cb * Math.cos(p)];
        if (o[2] > 0) s += parts([0, 0, 1], l, o, m).f * o[2] * cb; w += cb; } }
    return s / w;
  }
  /* Fraction of the light that leaves the surface, by quadrature over the hemisphere (the ray tracer's check). */
  function albedo(theta_i, m) {
    const ti = theta_i * RAD, l = [Math.sin(ti), 0, Math.cos(ti)], NT = 180, NP = 360; let s = 0;
    for (let i = 0; i < NT; i++) { const th = (i + 0.5) / NT * Math.PI / 2, st = Math.sin(th), ct = Math.cos(th);
      for (let j = 0; j < NP; j++) { const ph = (j + 0.5) / NP * 2 * Math.PI; s += parts([0, 0, 1], l, [st * Math.cos(ph), st * Math.sin(ph), ct], m).f * ct * st; } }
    return s * (Math.PI / 2 / NT) * (2 * Math.PI / NP);
  }

  const STAGES = [
    { id: "emit", title: "1 · Light leaves the lamp", say: "The lamp sits on the arm at the angle M4 around the ring and points at the zero point, the centre of the sample." },
    { id: "incident", title: "2 · It lands at an angle", say: "The table has turned the sample's normal to M3. The angle between the light and the normal is the angle of incidence. Tilted light is spread over more surface, so each patch receives less." },
    { id: "lobe", title: "3 · The surface sends it everywhere", say: "A real surface does not reflect in one direction. The curve is the BRDF: how much light leaves in each direction (radius ∝ √f, so the diffuse part stays visible). The dashed line is where a mirror would send it." },
    { id: "view", title: "4 · One direction reaches the camera", say: "The camera never moves. It sees the single direction that points at it, at the viewing angle from the normal. The dot marks that direction on the curve." },
    { id: "sense", title: "5 · The sensor counts", say: "The lens gathers that radiance onto pixels. With the gamma curve removed and the dark frame subtracted, the count is proportional to the radiance." },
    { id: "ratio", title: "6 · A white reference turns counts into a BRDF", say: "The same lamp and exposure read a white tile of known reflectance. Dividing the two readings cancels the lamp power, the distance and the camera gain." },
  ];

  const n = (v, d) => (Math.abs(v) >= 1000 || (Math.abs(v) < 0.001 && v !== 0) ? v.toExponential(2).replace(/e([+-]?\d+)/, "\\times10^{$1}") : v.toFixed(d === undefined ? 3 : d));
  const vec = a => "(" + a.map(x => n(x)).join(",\\ ") + ")";
  function calc(stage, P) {
    const t = terms(P.M4, P.M3, P.base, P.rough, P.metal, P.M2, P.lambert), m = measure(P.M4, P.M3, P.base, P.rough, P.metal, P.M2, P.lambert, P.I);
    if (!t.lit) return [["The light or the eye is behind the surface at this pose (an angle is 90° or more): nothing is measured.", null]];
    switch (STAGES[stage].id) {
      case "emit": return [
        ["Light direction: the unit vector from the sample to the lamp. Azimuth M4 around the ring, altitude 0 (derivation 1):", `\\hat l=(\\cos M_4,\\ \\sin M_4,\\ 0)=${vec(t.l)}`],
        [`Lamp intensity I = ${m.I.toFixed(2)} (1 = the unit) at distance d. Irradiance on a surface facing the lamp:`, `E_0=\\frac{I}{d^2}=${n(m.I)}`]];
      case "incident": return [
        ["Surface normal: azimuth M3 (table), altitude M2 (tilt):", `\\hat n=(\\cos M_3\\cos M_2,\\ \\sin M_3\\cos M_2,\\ \\sin M_2)=${vec(t.n)}`],
        ["Angle of incidence:", `\\cos\\theta_i=\\hat n\\cdot\\hat l=${n(t.ci)}\\ \\Rightarrow\\ \\theta_i=${n(t.theta_i, 1)}^\\circ`],
        ["Irradiance on the tilted sample (the cosine law):", `E=E_0\\cos\\theta_i=${n(m.I)}\\times${n(t.ci)}=${n(m.E)}`]];
      case "lobe": return P.lambert ? [
        ["This material is an ideal diffuser (Lambert): equally bright from every direction (derivation 4):", `f_r=\\frac{\\rho}{\\pi}=\\frac{${n(P.base, 2)}}{\\pi}=${n(t.f)}\\ \\mathrm{sr^{-1}}`],
        ["Mirror direction, for comparison. A diffuser has no highlight there:", `\\hat r=2(\\hat n\\cdot\\hat l)\\hat n-\\hat l`]] : [
        ["Mirror direction, and the table angle that would put it on the eye when the tilt is 0 (derivation 2):", `\\hat r=2(\\hat n\\cdot\\hat l)\\hat n-\\hat l,\\qquad M_3=\\tfrac{M_4}{2}=${n(t.mirror_m3, 1)}^\\circ`],
        ["Half vector between light and eye, and its angle from the normal:", `\\hat h=\\frac{\\hat l+\\hat v}{\\lVert\\hat l+\\hat v\\rVert}=${vec(t.h)},\\qquad \\theta_h=${n(t.theta_h, 1)}^\\circ`],
        ["How many microfacets point along h (GGX, α = roughness² = " + t.a.toFixed(3) + ", derivation 5):", `D=\\frac{\\alpha^2}{\\pi\\left(\\cos^2\\theta_h(\\alpha^2-1)+1\\right)^2}=${n(t.D)}`]];
      case "view": return P.lambert ? [
        ["Eye direction: the unit vector from the sample to the camera, azimuth 0, altitude 0:", `\\hat v=(1,\\ 0,\\ 0),\\qquad \\cos\\theta_r=\\hat n\\cdot\\hat v=${n(t.co)}\\ \\Rightarrow\\ \\theta_r=${n(t.theta_r, 1)}^\\circ`],
        ["The BRDF toward the eye is the same in every direction:", `f_r=${n(t.f)}\\ \\mathrm{sr^{-1}}`]] : [
        ["Eye direction: the unit vector from the sample to the camera, azimuth 0, altitude 0:", `\\hat v=(1,\\ 0,\\ 0),\\qquad \\cos\\theta_r=\\hat n\\cdot\\hat v=${n(t.co)}\\ \\Rightarrow\\ \\theta_r=${n(t.theta_r, 1)}^\\circ`],
        ["Shadowing and masking between facets (derivation 6):", `G=${n(t.G)}`],
        ["Fresnel: more reflection at grazing angles. F₀ = " + t.f0.toFixed(3) + (P.metal >= 0.5 ? " (a metal: F₀ is its colour)" : " (a dielectric: 4 %)") + ":", `F=F_0+(1-F_0)(1-\\hat l\\cdot\\hat h)^5=${n(t.F)}`],
        ["Specular part and diffuse part (m = metallic = " + P.metal.toFixed(2) + ", ρ = base colour = " + P.base.toFixed(2) + "):", `\\frac{D\\,G\\,F}{4\\cos\\theta_i\\cos\\theta_r}=${n(t.spec)},\\qquad (1-m)(1-F)\\frac{\\rho}{\\pi}=${n(t.diff)}`],
        ["The BRDF toward the eye:", `f_r=${n(t.spec)}+${n(t.diff)}=${n(t.f)}\\ \\mathrm{sr^{-1}}`]];
      case "sense": return [
        ["Radiance leaving toward the eye:", `L=f_r\\,E=${n(t.f)}\\times${n(m.E)}=${n(m.L)}`],
        [`Counts. The scale k·t = ${DEMO.counts_per_unit} counts per unit radiance and the dark level ${m.dark} are demo values:`, `S=k\\,L\\,t+S_{\\mathrm{dark}}=${m.S}\\ \\text{counts}`]];
      default: return [
        [`White tile, reflectance ρ_w = ${DEMO.rho_w} (demo value), read at θ_w = ${m.theta_w}° with the same lamp:`, `S_w=k\\,\\frac{\\rho_w}{\\pi}E_0\\cos\\theta_w\\,t+S_{\\mathrm{dark}}=${m.Sw}\\ \\text{counts}`],
        ["Divide (derivation 3). The lamp intensity, distance, gain and exposure cancel: change the intensity slider and this result stays.", `f_r=\\frac{\\rho_w}{\\pi}\\cdot\\frac{S-S_{\\mathrm{dark}}}{S_w-S_{\\mathrm{dark}}}\\cdot\\frac{\\cos\\theta_w}{\\cos\\theta_i}=${n(m.fw)}\\times\\frac{${m.S - m.dark}}{${m.Sw - m.dark}}\\times\\frac{${n(m.cw)}}{${n(t.ci)}}=${n(m.f_back)}\\ \\mathrm{sr^{-1}}`],
        [`The model value was ${n(t.f)}. The difference, ${Math.abs(m.f_back - t.f).toPrecision(2)}, is the rounding of counts to whole numbers.`, null]];
    }
  }
  function kind(P) { return P.lambert ? "ideal diffuser (Lambert): f = ρ/π in every direction" : P.metal >= 0.5 ? "metal: no diffuse part, the highlight takes the base colour" : "dielectric (plastic, paint, paper): diffuse colour plus a 4 % uncoloured highlight"; }
  /* Every angle and material value in use, as rows of [name, value]. */
  function readout(P) {
    const t = terms(P.M4, P.M3, P.base, P.rough, P.metal, P.M2, P.lambert), m = measure(P.M4, P.M3, P.base, P.rough, P.metal, P.M2, P.lambert, P.I), f3 = x => x.toFixed(3), v3 = a => "(" + a.map(f3).join(", ") + ")";
    const rows = [
      ["Geometry", null],
      ["Light direction l", `${v3(t.l)} · azimuth ${P.M4.toFixed(0)}° (M4) · altitude 0°`],
      ["Eye direction v (camera)", `${v3(t.v)} · azimuth 0° · altitude 0°`],
      ["Surface normal n", `${v3(t.n)} · azimuth ${P.M3.toFixed(0)}° (M3) · altitude ${(P.M2 || 0).toFixed(0)}° (M2)`],
      ["Half vector h", v3(t.h)],
      ["Angle of incidence θi", t.theta_i.toFixed(1) + "°"], ["Viewing angle θr", t.theta_r.toFixed(1) + "°"], ["Half angle θh", t.theta_h.toFixed(1) + "°"],
      ["Phase angle (light to eye)", t.phase.toFixed(1) + "°"],
      ["Azimuth in the sample's frame", `light ${t.phi_i.toFixed(1)}°, eye ${t.phi_r.toFixed(1)}°, apart ${t.dphi.toFixed(1)}°`],
      ["Material", null],
      ["Name and type", (P.name || "custom") + " · " + kind(P)],
      ["Base colour ρ", P.base.toFixed(2)], ["Roughness", P.rough.toFixed(2) + " (α = roughness² = " + t.a.toFixed(3) + ")"], ["Metallic m", P.metal.toFixed(2)], ["F₀", t.f0.toFixed(3)],
      ["Reflectance", null]];
    if (!t.lit) rows.push(["At this pose", "not measurable: an angle is 90° or more"]);
    else rows.push(["Facet density D", P.lambert ? "not used" : f3(t.D)], ["Shadowing G", P.lambert ? "not used" : f3(t.G)], ["Fresnel F", P.lambert ? "not used" : f3(t.F)],
      ["Specular part", f3(t.spec) + " sr⁻¹"], ["Diffuse part", f3(t.diff) + " sr⁻¹"], ["BRDF f", f3(t.f) + " sr⁻¹"],
      ["Signal (relative units)", null],
      ["Lamp intensity I", m.I.toFixed(2)], ["Irradiance E = I cos θi", f3(m.E)], ["Radiance L = f E", f3(m.L)],
      ["Counts: sample, white tile", m.S + ", " + m.Sw], ["BRDF recovered from the counts", f3(m.f_back) + " sr⁻¹"]);
    return rows;
  }

  const api = { terms, measure, calc, readout, trace, inPlane, inBand, albedo, parts, geometry, STAGES, DEMO };
  if (typeof module !== "undefined" && module.exports) { module.exports = api; return; }
  window.LightPage = api;
  if (typeof document === "undefined") return;

  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const tex = (s, block) => window.katex ? window.katex.renderToString(s, { displayMode: !!block, throwOnError: false }) : `<code class="rawtex">${esc(s)}</code>`;
  const REDUCE = window.matchMedia("(prefers-reduced-motion: reduce)");
  const css = k => getComputedStyle(document.documentElement).getPropertyValue(k).trim();
  const SLIDERS = { "lt-m4": "°", "lt-m3": "°", "lt-m2": "°", "lt-int": "", "lt-base": "", "lt-rough": "", "lt-metal": "" };

  function start() {
    const cv = $("lt-canvas"), ctx = cv.getContext("2d");
    const S = { stage: 0, p: 1, play: false, t0: 0, lambert: false, name: "plastic" };
    const P = () => ({ M4: +$("lt-m4").value, M3: +$("lt-m3").value, M2: +$("lt-m2").value, I: +$("lt-int").value, base: +$("lt-base").value, rough: +$("lt-rough").value, metal: +$("lt-metal").value, lambert: S.lambert, name: S.name });
    const fit = c => { const dpr = Math.min(2, window.devicePixelRatio || 1), W = c.clientWidth, H = c.clientHeight;
      if (c.width !== Math.round(W * dpr) || c.height !== Math.round(H * dpr)) { c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); }
      const x = c.getContext("2d"); x.setTransform(dpr, 0, 0, dpr, 0, 0); x.clearRect(0, 0, W, H); return [x, W, H]; };

    function draw() {
      const [, W, H] = fit(cv);
      const p = P(), t = terms(p.M4, p.M3, p.base, p.rough, p.metal, p.M2, p.lambert), m = measure(p.M4, p.M3, p.base, p.rough, p.metal, p.M2, p.lambert, p.I);
      const ink = css("--ink"), ink2 = css("--ink-2"), ink3 = css("--ink-3"), light = css("--light-mark") || css("--light"), blue = css("--patch-blue"), rule = css("--rule");
      const cx = W * 0.46, cy = H * 0.54, R = Math.min(W * 0.4, H * 0.44), small = W < 520;
      const at = (deg_, r) => [cx + r * Math.cos(deg_ * RAD), cy - r * Math.sin(deg_ * RAD)];
      const line = (a, b, col, w, dash) => { ctx.beginPath(); ctx.setLineDash(dash || []); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.strokeStyle = col; ctx.lineWidth = w; ctx.stroke(); ctx.setLineDash([]); };
      const notice = s => {                             // along the bottom, on as many lines as the canvas needs
        ctx.font = (small ? "12px " : "13px ") + (css("--font-body") || "system-ui");
        const lines = [""]; s.split(" ").forEach(w => { const t = lines[lines.length - 1] ? lines[lines.length - 1] + " " + w : w;
          if (ctx.measureText(t).width <= W - 32 || !lines[lines.length - 1]) lines[lines.length - 1] = t; else lines.push(w); });
        lines.forEach((t, i) => label(t, [16, H - 16 - 17 * (lines.length - 1 - i)], ink, "left")); };
      const label = (s, pt, col, align) => { ctx.fillStyle = col; ctx.font = (small ? "12px " : "13px ") + (css("--font-body") || "system-ui"); ctx.textAlign = align || "left"; ctx.fillText(s, pt[0], pt[1]); };
      const arc = (from, to, r, col) => { ctx.beginPath(); ctx.arc(cx, cy, r, -from * RAD, -to * RAD, to > from); ctx.strokeStyle = col; ctx.lineWidth = 1.5; ctx.stroke(); };
      const st = S.stage, prog = k => (st > k ? 1 : st === k ? S.p : 0), mat = { base: p.base, rough: p.rough, metal: p.metal, lambert: p.lambert };

      ctx.beginPath(); ctx.arc(cx, cy, R, 0, 2 * Math.PI); ctx.strokeStyle = rule; ctx.lineWidth = 1; ctx.stroke();                       // the ring
      line([cx, cy], at(0, R * 0.3), rule, 1); label("0°", at(0, R * 0.3 + 4), ink2, "left");                                              // azimuth zero
      const cam = at(0, R), lamp = at(p.M4, R);
      ctx.fillStyle = ink2; ctx.fillRect(cam[0] - 4, cam[1] - 11, 22, 22); ctx.fillRect(cam[0] - 12, cam[1] - 6, 8, 12);                     // camera, lens toward the sample
      label(small ? "eye v" : "eye direction v (camera): azimuth 0°, altitude 0°", [Math.min(W - 6, cam[0] + 22), cam[1] - 22], ink2, "right");
      ctx.beginPath(); ctx.arc(lamp[0], lamp[1], 9, 0, 2 * Math.PI); ctx.fillStyle = light; ctx.fill();
      label(small ? "light l, " + p.M4 + "°" : "light direction l: azimuth " + p.M4 + "° (M4), altitude 0°", [lamp[0] + (lamp[0] < cx ? 14 : -14), lamp[1] - 14], ink, lamp[0] < cx ? "left" : "right");
      const half = 46, s0 = at(p.M3 + 90, half), s1 = at(p.M3 - 90, half);
      line(s0, s1, ink, 5);                                                                                                               // the sample, edge on
      const bk = at(p.M3 + 180, 6); line([s0[0] + bk[0] - cx, s0[1] + bk[1] - cy], [s1[0] + bk[0] - cx, s1[1] + bk[1] - cy], ink3, 3);

      const e = prog(0);                                                                                                                  // 1 emit
      if (e > 0) { const tip = [lamp[0] + (cx - lamp[0]) * e, lamp[1] + (cy - lamp[1]) * e]; line(lamp, tip, light, 1.5 + 2 * Math.min(1.5, p.I));
        if (e < 1) { ctx.beginPath(); ctx.arc(tip[0], tip[1], 5, 0, 2 * Math.PI); ctx.fillStyle = light; ctx.fill(); } }
      if (prog(1) > 0) {                                                                                                                  // 2 incidence
        const nl = R * 0.72 * Math.cos(p.M2 * RAD) * prog(1);
        line([cx, cy], at(p.M3, nl), ink2, 1.5, [5, 4]);
        label(small ? "normal n" : "normal n: azimuth " + p.M3 + "° (M3), altitude " + p.M2 + "° (M2)", at(p.M3, Math.max(nl, 60) + 16), ink2, "center");
        if (t.lit && prog(1) === 1) { if (p.M2 === 0) arc(Math.min(p.M3, p.M4), Math.max(p.M3, p.M4), 58, light); label("θi = " + t.theta_i.toFixed(1) + "°", at((p.M3 + p.M4) / 2, 84), light, "center"); }
      }
      if (prog(2) > 0 && t.lit) {                                                                                                         // 3 lobe, cut by the ring plane
        let fmax = 0; const lobe = [];
        for (let d = -180; d < 180; d += 1) { const o = [Math.cos(d * RAD), Math.sin(d * RAD), 0], f = parts(t.n, t.l, o, mat).f; lobe.push([d, f]); fmax = Math.max(fmax, f); }
        ctx.beginPath(); let first = true;
        lobe.forEach(([d, f]) => { if (f <= 0) return; const q = at(d, R * 0.62 * Math.sqrt(f / fmax) * prog(2)); if (first) { ctx.moveTo(cx, cy); first = false; } ctx.lineTo(q[0], q[1]); });
        ctx.closePath(); ctx.fillStyle = css("--light-glow") || "rgba(255,200,120,.18)"; ctx.fill(); ctx.strokeStyle = light; ctx.lineWidth = 1.5; ctx.stroke();
        const nl2 = 2 * t.ci, r = [nl2 * t.n[0] - t.l[0], nl2 * t.n[1] - t.l[1]], rh = Math.hypot(r[0], r[1]), raz = Math.atan2(r[1], r[0]) / RAD;
        line([cx, cy], at(raz, R * 0.9 * rh * prog(2)), ink3, 1.5, [2, 5]);
        if (prog(2) === 1) label(small ? "mirror r" : "mirror direction r", at(raz, R * 0.9 * rh + 14), ink2, "center");
        if (prog(3) > 0) { const q = at(0, R * 0.62 * Math.sqrt(t.f / fmax)); ctx.beginPath(); ctx.arc(q[0], q[1], 5, 0, 2 * Math.PI); ctx.fillStyle = blue; ctx.fill(); }
      }
      const v = prog(3);                                                                                                                  // 4 view
      if (v > 0 && t.lit) { const tip = [cx + (cam[0] - 12 - cx) * v, cy]; line([cx, cy], tip, blue, 3);
        if (v === 1) { if (p.M2 === 0) arc(Math.min(0, p.M3), Math.max(0, p.M3), 40, blue); label("θr = " + t.theta_r.toFixed(1) + "°", [cx + 96, cy + (p.M3 >= 0 ? 18 : -8)], blue, "left"); } }
      const c = prog(4);                                                                                                                  // 5 counts
      if (c > 0 && t.lit) { const bx = 14, by = H - 112, bw = 132, bh = 14, top = Math.max(m.Sw, m.S, 1);
        ctx.strokeStyle = ink3; ctx.lineWidth = 1; ctx.strokeRect(bx, by, bw, bh); ctx.fillStyle = blue; ctx.fillRect(bx, by, bw * Math.min(1, m.S / top) * c, bh);
        label("sample: " + Math.round(m.S * c) + " counts", [bx, by + 30], ink, "left");
        if (prog(5) > 0) { ctx.strokeRect(bx, by + 42, bw, bh); ctx.fillStyle = ink2; ctx.fillRect(bx, by + 42, bw * Math.min(1, m.Sw / top) * prog(5), bh);
          label("white tile: " + Math.round(m.Sw * prog(5)) + " counts", [bx, by + 72], ink, "left");
          if (prog(5) === 1) label("f = " + m.f_back.toFixed(3) + " per sr", [bx, by + 94], light, "left"); } }
      if (!t.lit) notice("Not measurable at this pose: an angle is 90° or more.");
      cv.setAttribute("aria-label", "Top view. " + STAGES[st].title + ". Light direction at azimuth " + p.M4 + " degrees, altitude 0. Surface normal at azimuth " + p.M3 + " degrees, altitude " + p.M2 + " degrees. Eye direction fixed at azimuth 0, altitude 0. " +
        (t.lit ? "Angle of incidence " + t.theta_i.toFixed(1) + " degrees, viewing angle " + t.theta_r.toFixed(1) + " degrees, BRDF " + t.f.toFixed(3) + " per steradian." : "Not measurable at this pose."));
    }

    /* what theory expects when the table sweeps at this lamp angle: f against M3, log scale */
    function curve() {
      const p = P(), W = 640, H = 230, L = 52, Rm = 14, T = 14, B = 34, pts = [];
      for (let a = -89; a <= 89; a += 1) { const t = terms(p.M4, a, p.base, p.rough, p.metal, p.M2, p.lambert); if (t.lit) pts.push([a, t.f]); }
      if (!pts.length) { $("lt-curve").innerHTML = ""; $("lt-curve-say").textContent = "No table angle is lit and seen at this lamp angle."; return; }
      const hi = Math.max(...pts.map(q => q[1])), lo = Math.max(hi / 1e4, Math.min(...pts.map(q => q[1]).filter(x => x > 0)) / 1.5);
      const X = a => L + (a + 90) / 180 * (W - L - Rm), Y = f => T + (1 - (Math.log10(Math.max(f, lo)) - Math.log10(lo)) / (Math.log10(hi * 1.3) - Math.log10(lo))) * (H - T - B);
      let s = `<title id="lt-curve-t">BRDF expected by the model against table angle, for the lamp at ${p.M4} degrees</title>`;
      for (let d = Math.ceil(Math.log10(lo)); d <= Math.floor(Math.log10(hi * 1.3)); d++) s += `<line class="grid" x1="${L}" x2="${W - Rm}" y1="${Y(10 ** d)}" y2="${Y(10 ** d)}"/><text class="tick" x="${L - 6}" y="${Y(10 ** d) + 4}" text-anchor="end">${10 ** d >= 1 ? 10 ** d : (10 ** d).toFixed(-d)}</text>`;
      for (let a = -90; a <= 90; a += 30) s += `<text class="tick" x="${X(a)}" y="${H - 16}" text-anchor="middle">${a}°</text>`;
      s += `<text class="tick" x="${(L + W - Rm) / 2}" y="${H - 2}" text-anchor="middle">table angle M3</text><text class="tick" x="12" y="${T + 4}">f, sr⁻¹</text>`;
      const lam = p.metal < 1 ? p.base * (1 - p.metal) / Math.PI : 0;
      if (lam > lo) s += `<line class="lam" x1="${L}" x2="${W - Rm}" y1="${Y(lam)}" y2="${Y(lam)}"/><text class="tick" x="${W - Rm - 4}" y="${Y(lam) - 5}" text-anchor="end">ρ(1−m)/π: diffuse level</text>`;
      const mir = p.M4 / 2;
      if (mir <= 89 && p.M2 === 0) s += `<line class="mir" x1="${X(mir)}" x2="${X(mir)}" y1="${T}" y2="${H - B}"/><text class="tick" x="${X(mir) + 5}" y="${T + 10}">mirror pose M4/2</text>`;
      s += `<path class="f" d="${pts.map((q, i) => (i ? "L" : "M") + X(q[0]).toFixed(1) + " " + Y(q[1]).toFixed(1)).join(" ")}"/>`;
      const now = terms(p.M4, p.M3, p.base, p.rough, p.metal, p.M2, p.lambert);
      if (now.lit) s += `<circle class="now" cx="${X(p.M3)}" cy="${Y(now.f)}" r="5"/>`;
      $("lt-curve").innerHTML = s;
      const peak = pts.reduce((a, b) => (b[1] > a[1] ? b : a));
      $("lt-curve-say").textContent = p.lambert ? `Theory expects a flat line at ρ/π = ${(p.base / Math.PI).toFixed(3)} sr⁻¹: an ideal diffuser looks the same from every angle.`
        : `Theory expects a peak of ${peak[1].toFixed(2)} sr⁻¹ at M3 = ${peak[0]}°` + (p.M2 === 0 ? ` (the mirror pose is ${mir.toFixed(1)}°; a rough surface peaks a little past it, toward grazing)` : " (with tilt, the mirror direction misses the eye)") +
          `, and ${lam > 0 ? "a diffuse floor near " + lam.toFixed(3) + " sr⁻¹" : "no diffuse floor (a metal)"}. Lower roughness: a higher, narrower peak. The dot is the current pose.`;
    }
    function table() {
      $("lt-read").innerHTML = readout(P()).map(([k, v]) => v === null ? `<tr class="grp"><th scope="colgroup" colspan="2">${esc(k)}</th></tr>` : `<tr><th scope="row">${esc(k)}</th><td>${esc(v)}</td></tr>`).join("");
    }

    /* ---------- ray tracing panel ---------- */
    const rt = { state: null, key: "", seed: 1, quad: null };
    function traceDraw() {
      const c = $("rt-canvas"), [x, W, H] = fit(c), p = P(), t = terms(p.M4, p.M3, p.base, p.rough, p.metal, p.M2, p.lambert), m = { base: p.base, rough: p.rough, metal: p.metal, lambert: p.lambert };
      const ink = css("--ink"), ink2 = css("--ink-2"), light = css("--light-mark") || css("--light"), blue = css("--patch-blue"), rule = css("--rule");
      const cx = W / 2, cy = H - 36, R = Math.min(W * 0.46, H - 70), at = (psi, r) => [cx + r * Math.sin(psi * RAD), cy - r * Math.cos(psi * RAD)];
      const placed = [];                                // labels of this frame: the next one keeps clear of them
      const text = (s, q, col, al) => { x.fillStyle = col; x.font = "13px " + (css("--font-body") || "system-ui"); x.textAlign = "left";
        const w = x.measureText(s).width, left = Math.max(4, Math.min(W - w - 4, al === "right" ? q[0] - w : al === "left" ? q[0] : q[0] - w / 2));
        const hits = y => placed.some(b => left < b.l + b.w + 6 && b.l < left + w + 6 && y - 13 < b.y + 3 && b.y - 13 < y + 3);
        let y = Math.max(14, q[1]);
        for (let n = 1; hits(y) && n <= 8; n++) { const down = q[1] + n * 17, up = q[1] - n * 17; y = !hits(down) && down < H - 4 ? down : !hits(up) && up > 14 ? up : y; }
        placed.push({ l: left, w, y }); x.save(); x.globalAlpha = 0.78; x.fillStyle = css("--ground"); x.fillRect(left - 3, y - 13, w + 6, 17); x.restore();   // a plate: no line runs through a word
        x.fillStyle = col; x.fillText(s, left, y); };
      x.strokeStyle = ink; x.lineWidth = 4; x.beginPath(); x.moveTo(cx - R, cy); x.lineTo(cx + R, cy); x.stroke();
      x.strokeStyle = rule; x.lineWidth = 1; x.beginPath(); x.arc(cx, cy, R, Math.PI, 2 * Math.PI); x.stroke();
      x.setLineDash([5, 4]); x.strokeStyle = ink2; x.beginPath(); x.moveTo(cx, cy); x.lineTo(cx, cy - R * 0.95); x.stroke(); x.setLineDash([]);
      text("normal n", [cx, cy - R * 0.95 - 6], ink2);
      if (!t.lit) { text("Not lit at this pose: nothing to trace.", [cx, cy - R / 2], ink); $("rt-read").innerHTML = ""; return; }
      const ti = t.theta_i, a = at(ti, R);
      x.strokeStyle = light; x.lineWidth = 3; x.beginPath(); x.moveTo(a[0], a[1]); x.lineTo(cx, cy); x.stroke();
      text("light, θi = " + ti.toFixed(1) + "°", [a[0], a[1] - 8], light, a[0] > W - 120 ? "right" : "center");
      const mq = at(-ti, R * 0.95); x.setLineDash([2, 5]); x.strokeStyle = ink2; x.beginPath(); x.moveTo(cx, cy); x.lineTo(mq[0], mq[1]); x.stroke(); x.setLineDash([]);
      text("mirror direction", [mq[0], mq[1] - 8], ink2, mq[0] < 120 ? "left" : "center");
      let fmax = 0; const an = []; for (let s = -88.5; s <= 88.5; s += 1.5) { const f = inBand(ti, m, s); an.push([s, f]); fmax = Math.max(fmax, f); }
      const res = rt.state ? trace(ti, m, 0, 1, rt.state) : null;
      if (res) { x.strokeStyle = blue; x.globalAlpha = 0.22; x.lineWidth = 1;
        res.rays.forEach(([psi]) => { const q = at(psi, R * 0.9); x.beginPath(); x.moveTo(cx, cy); x.lineTo(q[0], q[1]); x.stroke(); }); x.globalAlpha = 1; }
      x.beginPath(); an.forEach(([s, f], i) => { const q = at(s, R * 0.8 * Math.sqrt(f / fmax)); if (i) x.lineTo(q[0], q[1]); else x.moveTo(q[0], q[1]); });
      x.strokeStyle = light; x.lineWidth = 2; x.stroke();
      if (res) { x.fillStyle = blue; res.out.forEach((s, i) => { if (res.est[i] <= 0) return; const q = at(s, R * 0.8 * Math.sqrt(Math.min(res.est[i], fmax * 1.6) / fmax)); x.beginPath(); x.arc(q[0], q[1], 3, 0, 2 * Math.PI); x.fill(); }); }
      if (!rt.quad || rt.quad.key !== rt.key) rt.quad = { key: rt.key, v: albedo(ti, m) };
      const rows = [["Rays traced", res ? res.n.toLocaleString() : "0"], ["Light leaving the surface, by rays", res ? (100 * res.albedo).toFixed(1) + " %" : "–"],
        ["The same, by integrating the formula", (100 * rt.quad.v).toFixed(1) + " %"]];
      if (res) { const big = an.filter(q => q[1] > 0.05 * fmax).map(q => q[0]), lo = Math.min(...big), hi = Math.max(...big); let se = 0, k = 0, pk = 0;
        res.out.forEach((s, i) => { if (s < lo || s > hi) return; const mean = inBand(ti, m, s); se += Math.pow(res.est[i] / mean - 1, 2); k++; if (res.est[i] > res.est[pk]) pk = i; });
        rows.push(["Typical difference from the formula, per 3° bin", k ? (100 * Math.sqrt(se / k)).toFixed(0) + " %" : "–"], ["Brightest bin", `${(-res.out[pk]).toFixed(1)}° past the normal (mirror direction: ${ti.toFixed(1)}°)`]); }
      $("rt-read").innerHTML = rows.map(([k, v]) => `<tr><th scope="row">${esc(k)}</th><td>${esc(v)}</td></tr>`).join("");
      c.setAttribute("aria-label", "Side view of the surface with the light arriving at " + ti.toFixed(1) + " degrees, traced rays leaving, and the model's curve. " + rows.map(r => r[0] + ": " + r[1]).join(". "));
    }
    function traceMore(nr) { const p = P(), t = terms(p.M4, p.M3, p.base, p.rough, p.metal, p.M2, p.lambert); if (!t.lit) return;
      const r = trace(t.theta_i, { base: p.base, rough: p.rough, metal: p.metal, lambert: p.lambert }, nr, rt.seed++, rt.state); rt.state = r.state; traceDraw();
      $("rt-status").textContent = r.n.toLocaleString() + " rays traced. More rays: the dots settle onto the curve (the error falls as 1/√N)."; }
    function traceReset() { const p = P(); rt.key = [p.M4, p.M3, p.M2, p.base, p.rough, p.metal, p.lambert].join(); rt.state = null; rt.seed = 1; traceDraw(); }

    function panel() {
      const st = STAGES[S.stage];
      $("lt-title").textContent = st.title; $("lt-say").textContent = st.say;
      $("lt-calc").innerHTML = calc(S.stage, P()).map(([say, eq]) => `<li><span>${esc(say)}</span>${eq ? `<div class="eq">${tex(eq, true)}</div>` : ""}</li>`).join("");
      $("lt-steps").querySelectorAll("button").forEach((b, i) => { b.setAttribute("aria-pressed", String(i === S.stage)); });
      $("lt-prev").disabled = S.stage === 0; $("lt-next").disabled = S.stage === STAGES.length - 1;
      $("lt-play").textContent = S.play ? "Pause" : (S.stage === STAGES.length - 1 ? "Play again" : "Play slowly");
    }
    const all = () => { panel(); draw(); table(); curve(); traceReset(); };
    function go(i, animate) { S.stage = Math.max(0, Math.min(STAGES.length - 1, i)); S.p = animate && !REDUCE.matches ? 0 : 1; S.t0 = 0; panel(); draw(); }
    const dur = () => 3200 / +$("lt-speed").value;
    function tick(now) {
      if (!S.play) return;
      if (!S.t0) S.t0 = now;
      S.p = Math.min(1, (now - S.t0) / dur());
      draw();
      if (S.once ? S.p >= 1 : now - S.t0 > dur() * 1.6) {                 // hold on the finished stage, then the next
        if (S.once || S.stage === STAGES.length - 1) { S.play = false; S.once = false; panel(); return; }
        go(S.stage + 1, true);
      }
      requestAnimationFrame(tick);
    }
    $("lt-steps").innerHTML = STAGES.map((s, i) => `<button type="button" class="btn" aria-pressed="false" data-i="${i}">${i + 1}<span class="sr-only"> ${esc(s.title.slice(4))}</span></button>`).join("");
    $("lt-steps").addEventListener("click", e => { const b = e.target.closest("button"); if (b) { S.play = false; go(+b.dataset.i, false); } });
    $("lt-prev").addEventListener("click", () => { S.play = false; go(S.stage - 1, false); });
    $("lt-next").addEventListener("click", () => { S.play = false; go(S.stage + 1, true); if (!REDUCE.matches) { S.play = true; S.once = true; requestAnimationFrame(tick); } });
    $("lt-play").addEventListener("click", () => {
      if (S.play) { S.play = false; panel(); return; }
      if (REDUCE.matches) { go(S.stage === STAGES.length - 1 ? 0 : S.stage + 1, false); $("lt-status").textContent = "Reduced motion is on: Play shows one step at a time, without animation."; return; }
      S.play = true; S.once = false; go(S.stage === STAGES.length - 1 ? 0 : S.stage, true); requestAnimationFrame(tick);
    });
    const show = id => { const e = $(id); e.nextElementSibling.textContent = e.value + SLIDERS[id]; };
    Object.keys(SLIDERS).forEach(id => { $(id).addEventListener("input", () => { if (id === "lt-base" || id === "lt-rough" || id === "lt-metal") { S.lambert = false; S.name = "custom"; presets(); } show(id); all(); }); show(id); });
    $("lt-mirror").addEventListener("click", () => { $("lt-m2").value = 0; show("lt-m2"); $("lt-m3").value = Math.round(+$("lt-m4").value / 2); show("lt-m3"); all(); });
    const MATS = (window.DERIVE && window.DERIVE.materials) || [];
    function presets() { $("lt-presets").querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.name === S.name))); }
    $("lt-presets").innerHTML = MATS.map(m => `<button type="button" class="btn" aria-pressed="false" data-name="${esc(m.name)}">${esc(m.label)}</button>`).join("");
    $("lt-presets").addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; const m = MATS.find(q => q.name === b.dataset.name);
      $("lt-base").value = m.base; $("lt-rough").value = m.rough; $("lt-metal").value = m.metal; ["lt-base", "lt-rough", "lt-metal"].forEach(show);
      S.lambert = !!m.lambert; S.name = m.name; presets(); all(); });
    $("rt-go").addEventListener("click", () => traceMore(2000));
    $("rt-more").addEventListener("click", () => traceMore(50000));
    $("rt-reset").addEventListener("click", () => { traceReset(); $("rt-status").textContent = "Cleared."; });
    window.addEventListener("resize", () => { draw(); traceDraw(); });
    new MutationObserver(() => { draw(); traceDraw(); }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { draw(); traceDraw(); });
    presets(); go(0, false); table(); curve(); traceReset();
    derivations();
  }

  function md(s) {
    return esc(s).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>")
      .replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_, t, u) => `<a href="${/^https?:/.test(u) ? u : "https://github.com/Normansrule/gonioreflectometer-open-source/wiki/" + u.replace(/\.md$/, "")}">${t}</a>`)
      .replace(/\[((?:@\w+(?:;\s*)?)+)\]/g, (_, ids) => "[" + ids.split(/;\s*/).map(cite).join(", ") + "]");
  }
  const cite = id => { const k = id.replace("@", ""); return `<a href="https://github.com/Normansrule/gonioreflectometer-open-source/blob/main/REFERENCES.md#:~:text=${k}">${k}</a>`; };
  function derivations() {
    const D = window.DERIVE; if (!D) return;
    $("dv-toc").innerHTML = D.sections.map(s => `<a class="btn" href="#d-${s.n}">${s.n} ${esc(s.title)}</a>`).join("");
    $("dv-list").innerHTML = D.sections.map(s => `<article class="card dv" id="d-${s.n}"><h3>${s.n} · ${esc(s.title)}${s.cites.length ? ` <small>[${s.cites.map(cite).join(", ")}]</small>` : ""}</h3>` + s.blocks.map(b =>
      b.t === "math" ? `<div class="eq" tabindex="0" role="math" aria-label="${esc(b.tex.replace(/\s+/g, " "))}">${tex(b.tex, true)}</div>` :
      b.t === "step" ? `<p class="dv-step"><b>${b.n}.</b> ${md(b.text)}</p>` :
      b.t === "table" ? `<div class="dv-table" tabindex="0" role="region" aria-label="Table: ${esc(s.title)} (scrolls sideways)"><table><thead><tr>${b.head.map(h => `<th scope="col">${md(h)}</th>`).join("")}</tr></thead><tbody>${b.rows.map(r => `<tr>${r.map(c => `<td>${md(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>` :
      b.t === "code" ? `<pre><code>${esc(b.text)}</code></pre>` : `<p>${md(b.text)}</p>`).join("") + "</article>").join("");
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
