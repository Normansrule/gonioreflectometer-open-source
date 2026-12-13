/* AR / VR training view (docs/xr.html): the axis arcs with their travel limits, the light path and the BRDF lobe, drawn
   over the real machine in a headset (WebXR "immersive-ar"), around a ghost of the CAD model ("immersive-vr"), or in
   this page. One code path for every device, so two headsets can be compared on the same content.
   Geometry: og/model/rig.js (axes, travel, lamp and camera points; machine millimetres, z up).
   Pose: R = Rz(M3) Ry(-M2) Rx(M1), sample normal = R e_x (opengonio/gantry/kinematics.py, tools/cad/poses.py).
   BRDF: Lambert + GGX, metallic-roughness, F0 0.04 (opengonio/fit.py ggx(); tests/test_xr.py compares the two).
   Not yet run on a headset: see wiki/src/XR-training.md.
   SPDX-License-Identifier: GPL-3.0-or-later */
(function () {
  "use strict";
  const D2R = Math.PI / 180;
  const LESSONS = [
    { id: "arcs", title: "Arcs and limits", text: "Each axis draws its travel. Solid: where it can go. Red: where it must not (the lamp arm stops before the camera)." },
    { id: "incident", title: "Incident light", text: "Light leaves the lamp and reaches the sample. θi is the angle between the ray and the sample normal." },
    { id: "reflect", title: "Reflection", text: "The mirror direction leaves at the same angle on the other side of the normal. The camera sits at θr; it sees the highlight only when it is near the mirror direction." },
    { id: "lobe", title: "BRDF lobe", text: "The surface sends light in every direction. The lobe's radius is the BRDF times cos θr for the lamp where it is now (square-root scale). Rough: wide and low. Smooth: narrow and tall." },
    { id: "scan", title: "Measure", text: "The lamp sweeps its arc. Each bar is what the camera reads at that lamp angle: one row of the measurement." },
    { id: "materials", title: "Materials for games", text: "One ball per material, lit by the machine's lamp with the model the machine fits. A game engine's standard material takes the same three numbers: base colour, roughness, metallic. The marked ball is on the sample: watch its lobe." },
    { id: "apply", title: "Dress a model", text: "A car or a robot character stands in front of the balls. Give each part a material from the gallery: in the page with the lists under Materials, in a headset by pinching at a part. One material per part, three numbers each: that is what a game engine stores for the model." },
    { id: "hold", title: "Hold it", text: "A scanned object at its real size: the mug from the simulated scan, or your own replica file. In a headset, pinch at it and keep the pinch: it follows your hand, and stays where you let go. In Augmented Reality it is lit by the room's light where the headset reports it. Here in the page, turn and tilt it with the sliders under Materials." },
  ];

  /* ---------- vectors and 4 x 4 matrices (column-major, like WebGL) ---------- */
  const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const mulS = (a, s) => [a[0] * s, a[1] * s, a[2] * s], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const len = a => Math.hypot(a[0], a[1], a[2]), norm = a => { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const I4 = () => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  function mul(a, b) { const o = new Array(16).fill(0);
    for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; }
  const T = t => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, t[0], t[1], t[2], 1];
  const S = s => [s, 0, 0, 0, 0, s, 0, 0, 0, 0, s, 0, 0, 0, 0, 1];
  function rot(d, deg) { const a = deg * D2R, c = Math.cos(a), s = Math.sin(a), C = 1 - c, [x, y, z] = d;
    return [c + x * x * C, y * x * C + z * s, z * x * C - y * s, 0, x * y * C - z * s, c + y * y * C, z * y * C + x * s, 0,
            x * z * C + y * s, y * z * C - x * s, c + z * z * C, 0, 0, 0, 0, 1]; }
  const rotAbout = (p, d, deg) => mul(T(p), mul(rot(d, deg), T(mulS(p, -1))));
  const apply = (m, v) => [0, 1, 2].map(r => m[r] * v[0] + m[4 + r] * v[1] + m[8 + r] * v[2] + m[12 + r]);
  const applyDir = (m, v) => [0, 1, 2].map(r => m[r] * v[0] + m[4 + r] * v[1] + m[8 + r] * v[2]);
  function lookAt(eye, at, up) { const z = norm(sub(eye, at)), x = norm(cross(up, z)), y = cross(z, x);
    return [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, eye), -dot(y, eye), -dot(z, eye), 1]; }
  function persp(fov, asp, n, f) { const t = 1 / Math.tan(fov / 2);
    return [t / asp, 0, 0, 0, 0, t, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0]; }

  /* ---------- the physics the lessons show ---------- */
  /** fit.py ggx(): BRDF in 1/sr for unit vectors n (normal), l (to the lamp), v (to the camera). */
  function brdf(n, l, v, m) {
    const ci = dot(n, l), co = dot(n, v);
    if (ci <= 0 || co <= 0) return 0;
    const h = norm(add(l, v)), a = Math.max(m.rough * m.rough, 1e-4), a2 = a * a, ch = dot(n, h);
    const d = a2 / (Math.PI * Math.pow(ch * ch * (a2 - 1) + 1, 2));
    const g = 2 * ci * co / (co * Math.sqrt(ci * ci * (1 - a2) + a2) + ci * Math.sqrt(co * co * (1 - a2) + a2));
    const f0 = 0.04 * (1 - m.metal) + m.base * m.metal;
    const f = f0 + (1 - f0) * Math.pow(1 - Math.min(Math.max(dot(l, h), 0), 1), 5);
    return d * g * f / (4 * ci * co) + (1 - m.metal) * (1 - f) * m.base / Math.PI;
  }
  /** Sample frame for a pose: columns of R = Rz(M3) Ry(-M2) Rx(M1). n is the normal, t and b lie in the sample face. */
  function frame(p) {
    const R = mul(rot([0, 0, 1], p.M3), mul(rot([0, 1, 0], -p.M2), rot([1, 0, 0], p.M1)));
    return { n: applyDir(R, [1, 0, 0]), t: applyDir(R, [0, 1, 0]), b: applyDir(R, [0, 0, 1]) };
  }
  /** Everything a lesson needs for one pose (machine millimetres, z up). */
  function optics(R, p, m) {
    const O = [0, 0, R.zero_z], rl = Math.hypot(R.lamp[0], R.lamp[1]);
    const lamp = [rl * Math.cos(p.M4 * D2R), rl * Math.sin(p.M4 * D2R), R.lamp[2]];
    const f = frame(p), l = norm(sub(lamp, O)), v = norm(sub(R.camera, O));
    const ci = dot(f.n, l), co = dot(f.n, v), mirror = norm(sub(mulS(f.n, 2 * ci), l));
    const deg = x => Math.acos(Math.min(1, Math.max(-1, x))) / D2R;
    const value = brdf(f.n, l, v, m);
    return { O, lamp, cam: R.camera, n: f.n, t: f.t, b: f.b, l, v, mirror, ti: deg(ci), tr: deg(co),
             off: deg(dot(mirror, v)), brdf: value, reading: value * Math.max(ci, 0), lit: ci > 0, seen: co > 0 };
  }
  /** Placement of the machine in headset space (metres, y up) from two touched points: the zero point and the camera lens. */
  function place(R, p0, p1) {
    const dx = p1[0] - p0[0], dz = p1[2] - p0[2], yaw = Math.atan2(-dz, dx) / D2R;
    const want = len(sub(R.camera, [0, 0, R.zero_z])) / 1000, got = len(sub(p1, p0));
    return { matrix: mul(T(p0), mul(rot([0, 1, 0], yaw), mul(rot([1, 0, 0], -90), mul(S(0.001), T([0, 0, -R.zero_z]))))),
             residual_mm: (got - want) * 1000, yaw_deg: yaw };
  }
  /** The third alignment point: the deck corner far from the camera, on the deck's top (machine millimetres). */
  function checkPoint(R) { return [R.bbox[0][0], R.bbox[0][1], 0]; }
  /** How far a touch at a known point (headset metres) lies from where the placement puts that point. The two alignment
      pinches fix position and heading; their logged residual only sees an error along the line between them. A touch
      at a third point off that line sees the heading too. heading_deg: the heading error that alone would explain it. */
  function registrationError(R, placement, touch, point) {
    const c = point || checkPoint(R), w = apply(placement.matrix, c), error = len(sub(touch, w)) * 1000, lever = Math.hypot(c[0], c[1]);
    return { point_mm: c, error_mm: error, lever_mm: lever, heading_deg: 2 * Math.asin(Math.min(1, error / (2 * lever))) / D2R };
  }
  /** Eight questions on what the lessons teach. Every number is computed from the same functions the lessons draw
      with, so the right answer is the model's answer. [{id, lesson, q, options, answer (index), why}] */
  function quiz(R) {
    const mat = { base: 0.2, rough: 0.3, metal: 0 }, r1 = x => Math.round(x * 10) / 10;
    const a = optics(R, { M4: 80, M3: 25, M2: 0, M1: 0 }, mat);
    const on = optics(R, { M4: 80, M3: 40, M2: 0, M1: 0 }, mat), offp = optics(R, { M4: 80, M3: 20, M2: 0, M1: 0 }, mat);
    const ratio = Math.round(on.brdf / offp.brdf), white = Math.round(0.99 / Math.PI * 1000) / 1000, lo = R.ranges.M4[0];
    const tilt = optics(R, { M4: 80, M3: 40, M2: 30, M1: 0 }, mat);
    const qs = [
      { id: "theta_i", lesson: "incident", q: "The lamp is at M4 = 80° and the table at M3 = 25°, no tilt. What is the angle of incidence θi?",
        right: r1(a.ti) + "°", wrong: ["80°", "25°", "105°"], why: "θi is the angle between the light and the sample's normal: 80° − 25°." },
      { id: "mirror_pose", lesson: "reflect", q: "The lamp is at M4 = 80°. At which table angle does a mirror send it straight into the camera?",
        right: "40°", wrong: ["80°", "20°", "160°"], why: "The normal must sit halfway between the lamp and the camera: M3 = M4 / 2." },
      { id: "fixed_part", lesson: "arcs", q: "Which part never moves during a measurement?",
        right: "The camera", wrong: ["The lamp", "The sample table", "The tilt yoke"], why: "The camera is fixed on +x; every angle comes from the motors turning the lamp and the sample." },
      { id: "lamp_limit", lesson: "arcs", q: `Why can the lamp arm not go below M4 = ${lo}°?`,
        right: "It would run into the camera", wrong: ["The cable is too short", "The motor loses steps there", "The lamp overheats there"], why: "The camera sits at 0°; the red part of the arc is the keep-out zone around it." },
      { id: "roughness", lesson: "lobe", q: "You lower the roughness of the material. What happens to the reflection lobe?",
        right: "It gets narrower and taller", wrong: ["It gets wider and lower", "It turns toward the lamp", "Nothing changes"], why: "A smoother surface has its microfacets better aligned, so the light concentrates near the mirror direction." },
      { id: "specular_ratio", lesson: "scan", q: "Plastic (roughness 0.3), lamp at 80°. How much brighter does the camera see the mirror pose (M3 = 40°) than a pose 20° away (M3 = 20°)?",
        right: "About " + ratio + " times", wrong: ["About 2 times", "The same", "About " + ratio * 10 + " times"], why: `The model gives ${on.brdf.toFixed(2)} sr⁻¹ at the mirror pose and ${offp.brdf.toFixed(3)} sr⁻¹ off it.` },
      { id: "white_tile", lesson: "scan", q: "An ideal matte white tile reflects 99 % of the light. What is its BRDF?",
        right: white + " sr⁻¹", wrong: ["0.99 sr⁻¹", "1 sr⁻¹", "3.11 sr⁻¹"], why: "A perfect diffuser spreads the light evenly over the hemisphere: ρ / π." },
      { id: "tilt", lesson: "reflect", q: "From the mirror pose (M4 = 80°, M3 = 40°) you tilt the sample by M2 = 30°. Does the camera still see the highlight?",
        right: `No: the mirror direction now misses the camera by ${Math.round(tilt.off)}°`, wrong: ["Yes: tilt does not move the mirror direction", "Yes, but dimmer by half", "No: the lamp no longer lights the sample"], why: "Tilting turns the normal out of the plane; the mirror direction follows it and leaves the plane the camera sits in." },
    ];
    return qs.map((x, i) => { const k = (i * 3 + 1) % 4, options = x.wrong.slice(); options.splice(k, 0, x.right);       // fixed, different position per question
      return { id: x.id, lesson: x.lesson, q: x.q, options, answer: k, why: x.why }; });
  }
  /** Frame-time summary for the platform comparison (milliseconds between frames). */
  /* Page view, two fingers: the distance factor after their gap went from d0 to d1 px (apart = closer), within the
     wheel's limits. A gap of 0 px at the start changes nothing. */
  /* ---------- materials for games (lesson 6): og/materials.js, written from opengonio/render/gallery.py ---------- */
  let fitBall = null;                                        // a run's fit, shown after the examples (setFit)
  const gallery = () => { const g = (typeof window !== "undefined" && window.OG_MATERIALS) || []; return fitBall && g.length ? g.concat([fitBall]) : g; };
  function setFit(entry) { fitBall = entry; }
  /* The engine lines for a material the page did not get from Python (a loaded fit). Same text as gallery.py snippets();
     tests/test_xr.py compares the two for every gallery material. */
  const num = v => String(+(+v).toPrecision(6));
  function srgb(c) { c = Math.min(Math.max(+c, 0), 1); return Math.round((c <= 0.0031308 ? 12.92 * c : 1.055 * Math.pow(c, 1 / 2.4) - 0.055) * 1e4) / 1e4; }
  function snippets(m) {
    const [r, g, b] = m.base_color.map(num), [sr, sg, sb] = m.base_color.map(c => num(srgb(c))), ro = num(m.roughness), me = num(m.metallic);
    return {
      "Unity (URP Lit, C#)": "var m = GetComponent<Renderer>().material;            // Universal Render Pipeline, Lit shader\n" +
        `m.SetColor("_BaseColor", new Color(${sr}f, ${sg}f, ${sb}f));   // sRGB of linear (${r}, ${g}, ${b})\n` +
        `m.SetFloat("_Smoothness", ${num(+(1 - m.roughness).toFixed(4))}f);                   // 1 - roughness\n` +
        `m.SetFloat("_Metallic", ${me}f);`,
      "Unreal (C++)": "// a Material whose BaseColor, Roughness and Metallic inputs are parameters with these names\n" +
        "UMaterialInstanceDynamic* M = Mesh->CreateDynamicMaterialInstance(0);\n" +
        `M->SetVectorParameterValue(TEXT("BaseColor"), FLinearColor(${r}f, ${g}f, ${b}f));   // linear\n` +
        `M->SetScalarParameterValue(TEXT("Roughness"), ${ro}f);\n` +
        `M->SetScalarParameterValue(TEXT("Metallic"), ${me}f);`,
      "Godot 4 (GDScript)": "var m := StandardMaterial3D.new()\n" +
        `m.albedo_color = Color(${sr}, ${sg}, ${sb})   # sRGB of linear (${r}, ${g}, ${b})\n` +
        `m.roughness = ${ro}\n` + `m.metallic = ${me}\n` + "$MeshInstance3D.material_override = m",
      "three.js": "const m = new THREE.MeshStandardMaterial({               // r152 or newer: setRGB takes linear values\n" +
        `  color: new THREE.Color().setRGB(${r}, ${g}, ${b}), roughness: ${ro}, metalness: ${me} });`,
      "glTF 2.0": "{\n" + ` "name": ${JSON.stringify(m.name)},\n` +
        ` "pbrMetallicRoughness": { "baseColorFactor": [${r}, ${g}, ${b}, 1], "metallicFactor": ${me}, "roughnessFactor": ${ro} }\n` + "}",
    };
  }
  /** fit.json (`opengonio fit`) -> { base, rough, metal, relative, rms }. Throws with the reason if it is not one. */
  function parseFit(text) {
    let j; try { j = JSON.parse(text); } catch (e) { throw new Error("not a fit.json: the file is not JSON"); }
    const ok = v => typeof v === "number" && isFinite(v) && v >= 0 && v <= 1;
    if (!j || !ok(j.base_color) || !ok(j.roughness) || !ok(j.metallic)) throw new Error("not a fit.json from `opengonio fit`: it needs base_color, roughness and metallic, each between 0 and 1");
    return { base: j.base_color, rough: j.roughness, metal: j.metallic, relative: !!(j.provenance && j.provenance.relative_only), rms: typeof j.rms_pct_of_peak === "number" ? j.rms_pct_of_peak : null,
      corr: (j.correction && j.correction.used && Array.isArray(j.correction.coef) && j.correction.coef.length === 12 && j.correction.range_deg) ? j.correction : null };   /* fit.py learn_correction, if it was kept */
  }
  /** A fit as a gallery entry: the measured (or simulated) surface on a ball beside the examples. */
  function fitEntry(f, label, simulated) {
    const from = "fit of " + label + (simulated ? " (a simulated run, not a measurement)" : "");
    const m = { id: "fit", name: simulated ? "Simulated run's fit" : "Your fit", base_color: [f.base, f.base, f.base], roughness: f.rough, metallic: f.metal,
      base_source: from + "; grey, because the fit uses one camera channel" + (f.relative ? "; fitted to relative values, so not absolute" : ""),
      roughness_source: from + (f.rms != null ? "; the model misses the data by " + f.rms + " % of the peak (root mean square)" : "")
        + (f.corr ? "; drawn with the learned correction to the lamp light (error on unseen rows " + ((f.corr.holdout_rms_pct || {}).model) + " % -> " + ((f.corr.holdout_rms_pct || {}).corrected) + " % of the peak), which a game engine does not get" : ""),
      games: simulated ? "What the machine's software returns for the simulated plastic sample. Load your own fit.json to put a measured surface here."
                       : "The surface you measured, beside the examples: these three numbers are what the engine needs." };
    if (f.corr) m.corr = f.corr;
    m.srgb = m.base_color.map(srgb); m.snippets = snippets(m); return m;
  }
  const GALLERY_POSE = { M1: 0, M2: 0, M3: -30, M4: 300 };   // the lamp on the balls' side, the sample at the mirror pose for the camera
  /** Centres (machine millimetres) and radius of `n` balls in a row on the bench, in front of the machine. */
  function gallerySpots(R, n) {
    const x0 = R.bbox[0][0] + 50, x1 = R.bbox[1][0] - 50, r = Math.min(45, (x1 - x0) / Math.max(n - 1, 1) / 2 - 3), y = R.bbox[0][1] - r - 65;
    return { r, at: Array.from({ length: n }, (_, i) => [n > 1 ? x0 + (x1 - x0) * i / (n - 1) : (x0 + x1) / 2, y, r + 12]) };
  }
  /** Put gallery material `i` on the sample. The lobe is grey (one camera channel): the mean of the base colour. */
  function useMaterial(s, i) {
    const G = gallery(); if (!G.length) return null;
    s.gallery = ((i % G.length) + G.length) % G.length;
    const m = G[s.gallery], base = (m.base_color[0] + m.base_color[1] + m.base_color[2]) / 3;
    s.mat = { base, rough: m.roughness, metal: m.metallic }; return base;
  }
  /** The ball shader's lamp term for one pixel, per colour channel: brdf() times cos θi. BALL_F is this in GLSL. */
  function ballDirect(n, l, v, m) { return m.rgb.map(c => brdf(n, l, v, { base: c, rough: m.rough, metal: m.metal }) * Math.max(dot(n, l), 0)); }
  /* ---------- dress a model (lesson 7): og/props.js, written from opengonio/render/props.py ---------- */
  const props = () => (typeof window !== "undefined" && window.OG_PROPS) || [];
  const det3 = (p, q, r) => p[0] * (q[1] * r[2] - q[2] * r[1]) - p[1] * (q[0] * r[2] - q[2] * r[0]) + p[2] * (q[0] * r[1] - q[1] * r[0]);
  /** Where the model stands (machine millimetres): in front of the ball row, with room to turn. */
  function propSpot(R) { const sp = gallerySpots(R, Math.max(gallery().length, 2)); return [(R.bbox[0][0] + R.bbox[1][0]) / 2, sp.at[0][1] - sp.r - 265, 0]; }
  /** Choose model `i` with its default material on every part. */
  function useProp(s, i) {
    const P = props(); if (!P.length) return null;
    const k = ((i % P.length) + P.length) % P.length, parts = {}; P[k].parts.forEach(q => { parts[q.id] = q.default; });
    s.prop = { model: k, yaw: 0, last: null, parts }; return s.prop;
  }
  const propCache = new Map();
  function propMesh(P) {                                     // positions in 0.1 mm (16-bit), normals as signed bytes, 16-bit indices
    if (!propCache.has(P.id)) { const bin = t => Uint8Array.from(atob(t), ch => ch.charCodeAt(0)).buffer;
      propCache.set(P.id, { pos: new Int16Array(bin(P.pos)), nrm: new Int8Array(bin(P.nrm)), idx: new Uint16Array(bin(P.idx)) }); }
    return propCache.get(P.id);
  }
  /** The part whose surface is nearest the point `p` (machine millimetres), if within `reach`; else null. */
  function pickPart(P, at, yaw, p, reach) {
    const M = propMesh(P), c = Math.cos(yaw * D2R), sn = Math.sin(yaw * D2R), dx = p[0] - at[0], dy = p[1] - at[1];
    const lx = c * dx + sn * dy, ly = -sn * dx + c * dy, lz = p[2] - at[2];
    let best = null, bd = reach * reach;
    P.parts.forEach(q => { for (let i = q.first; i < q.first + q.count; i++) { const v = 3 * M.idx[i];
      const ex = M.pos[v] * 0.1 - lx, ey = M.pos[v + 1] * 0.1 - ly, ez = M.pos[v + 2] * 0.1 - lz, d = ex * ex + ey * ey + ez * ez; if (d < bd) { bd = d; best = q.id; } } });
    return best;
  }
  function nextMaterial(id) { const ids = gallery().map(m => m.id); return ids[(ids.indexOf(id) + 1) % ids.length]; }
  /** A pinch at `p`: the part there takes the next gallery material. Returns the part's id, or null if nothing was near. */
  function touchProp(s, at, p) {
    const P = props()[s.prop.model], part = pickPart(P, at, s.prop.yaw, p, 80); if (!part) return null;
    s.prop.parts[part] = nextMaterial(s.prop.parts[part]); s.prop.last = part; return part;
  }
  /** A point of the headset's space in machine millimetres: the placement matrix undone. */
  function toMachine(m, w) {
    const col = k => [m[4 * k], m[4 * k + 1], m[4 * k + 2]], d = det3(col(0), col(1), col(2)), rhs = [w[0] - m[12], w[1] - m[13], w[2] - m[14]];
    return [det3(rhs, col(1), col(2)) / d, det3(col(0), rhs, col(2)) / d, det3(col(0), col(1), rhs) / d];
  }
  /* ---------- hold it (lesson 8): a scanned object in the hand ---------- */
  /** Inverse of a 4x4 made of a rotation, a scale and a move (column-major, as WebGL and WebXR give it). */
  function invAffine(m) {
    const a = [m[0], m[1], m[2]], b = [m[4], m[5], m[6]], c = [m[8], m[9], m[10]], d = det3(a, b, c), t = [m[12], m[13], m[14]];
    const r = [cross(b, c), cross(c, a), cross(a, b)].map(v => mulS(v, 1 / d));
    return [r[0][0], r[1][0], r[2][0], 0, r[0][1], r[1][1], r[2][1], 0, r[0][2], r[1][2], r[2][2], 0, -dot(r[0], t), -dot(r[1], t), -dot(r[2], t), 1];
  }
  /** A hand's pose from the headset (metres) as a matrix in machine millimetres. Its scale cancels in grab and carry. */
  function handInMachine(placement, world) { return mul(invAffine(placement), Array.from(world)); }
  /** Take the object if the hand is within `reach` millimetres of its middle. From then on carry() moves it with the hand. */
  function grab(s, hand, reach) {
    const h = s.held, p = h.pose, c = h.centre, mid = [0, 1, 2].map(r => p[r] * c[0] + p[4 + r] * c[1] + p[8 + r] * c[2] + p[12 + r]);
    if (len(sub([hand[12], hand[13], hand[14]], mid)) > reach) return false;
    h.grab = mul(invAffine(hand), p); return true;           // the object as the hand sees it: kept fixed while carried
  }
  function carry(s, hand) { if (s.held.grab) s.held.pose = mul(Array.from(hand), s.held.grab); }
  function release(s) { s.held.grab = null; }
  /** The room's main light as the headset estimates it (WebXR light estimation): direction in machine axes, colour at the
      level of the machine's lamp, and the colour of the fill light. null when there is no estimate: the lamp is used. */
  function roomLight(est, placement) {
    if (!est || !est.primaryLightDirection || !est.primaryLightIntensity) return null;
    const I = [est.primaryLightIntensity.x, est.primaryLightIntensity.y, est.primaryLightIntensity.z], mx = Math.max(I[0], I[1], I[2]);
    if (!(mx > 0)) return null;
    const inv = invAffine(placement), d = est.primaryLightDirection;
    const dir = norm([0, 1, 2].map(r => inv[r] * d.x + inv[4 + r] * d.y + inv[8 + r] * d.z));
    const sh = est.sphericalHarmonicsCoefficients, a = sh ? [Math.max(sh[0], 0), Math.max(sh[1], 0), Math.max(sh[2], 0)] : [1, 1, 1], am = Math.max(a[0], a[1], a[2]);
    return { dir, rgb: I.map(v => 3 * v / mx), amb: am > 0 ? a.map(v => v / am) : [1, 1, 1] };
  }
  /** Where a mesh rests: on the bench in front of the balls, its lowest point on the surface. Returns { pose, centre }. */
  function restPose(R, mesh) {
    const p = mesh.positions, lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < p.length; i += 3) for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], p[i + k]); hi[k] = Math.max(hi[k], p[i + k]); }
    const c = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2], at = propSpot(R);
    return { pose: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, at[0] - c[0], at[1] - c[1], -lo[2], 1], centre: c, size: sub(hi, lo) };
  }
  /** Where the camera is, from its view-projection matrix: the point whose clip x, y and w are all zero. */
  function eyeOf(VP) {
    const row = r => [VP[r], VP[4 + r], VP[8 + r], VP[12 + r]], a = row(0), b = row(1), c = row(3);
    const det = (p, q, r) => p[0] * (q[1] * r[2] - q[2] * r[1]) - p[1] * (q[0] * r[2] - q[2] * r[0]) + p[2] * (q[0] * r[1] - q[1] * r[0]);
    const col = k => [a[k], b[k], c[k]], d = det(col(0), col(1), col(2)), rhs = [-a[3], -b[3], -c[3]];
    return [det(rhs, col(1), col(2)) / d, det(col(0), rhs, col(2)) / d, det(col(0), col(1), rhs) / d];
  }

  function pinchZoom(zoom, d0, d1) { return d0 > 0 && d1 > 0 ? Math.max(0.4, Math.min(2.5, zoom * d0 / d1)) : zoom; }
  function summary(dts) {
    if (!dts.length) return { frames: 0 };
    const s = dts.slice().sort((a, b) => a - b), q = f => s[Math.min(s.length - 1, Math.floor(f * s.length))];
    const mean = dts.reduce((a, b) => a + b, 0) / dts.length, med = q(0.5);
    return { frames: dts.length, mean_ms: +mean.toFixed(3), median_ms: +med.toFixed(3), p95_ms: +q(0.95).toFixed(3), p99_ms: +q(0.99).toFixed(3),
             fps: +(1000 / mean).toFixed(2), late_frames: dts.filter(d => d > 1.5 * med).length };
  }

  /** Run data, rows of [theta_i, phi_i, theta_r, phi_r, BRDF] in the sample frame (curve.csv), placed on the lobe for the
      lamp direction of `o`: the rows whose theta_i is nearest the current one, if within `tol` degrees. */
  function dataPoints(o, rows, tol) {
    const lp = sub(o.l, mulS(o.n, dot(o.n, o.l))), have = [...new Set(rows.filter(r => r[4] != null).map(r => r[0]))].sort((a, b) => a - b);
    if (!o.lit || len(lp) < 1e-6 || !have.length) return { theta_i: null, have, pts: [] };
    const best = have.reduce((a, b) => Math.abs(b - o.ti) < Math.abs(a - o.ti) ? b : a);
    if (Math.abs(best - o.ti) > tol) return { theta_i: null, have, pts: [] };
    const el = norm(lp), ep = cross(o.n, el), pts = [];
    rows.forEach(r => { if (r[4] == null || r[0] !== best) return;
      const th = r[2] * D2R, ph = (r[3] - r[1]) * D2R;                 // azimuth measured from the lamp's side of the normal
      pts.push({ dir: add(mulS(o.n, Math.cos(th)), add(mulS(el, Math.sin(th) * Math.cos(ph)), mulS(ep, Math.sin(th) * Math.sin(ph)))),
                 value: r[4] * Math.cos(th) }); });
    return { theta_i: best, have, pts };
  }
  /** curve.csv text to rows of [theta_i, phi_i, theta_r, phi_r, BRDF]; throws if a column is missing. */
  function parseCurve(text) {
    const lines = text.split(/\r?\n/).filter(l => l.trim()), head = lines[0].split(",").map(h => h.trim());
    const idx = ["theta_i", "phi_i", "theta_r", "phi_r", "brdf_per_sr"].map(k => { const i = head.indexOf(k); if (i < 0) throw new Error("no column " + k); return i; });
    return lines.slice(1).map(l => { const c = l.split(","); return idx.map(i => c[i] === undefined || c[i].trim() === "" ? null : +c[i]); })
      .filter(r => r.slice(0, 4).every(v => v !== null && Number.isFinite(v)) && (r[4] === null || Number.isFinite(r[4])));
  }

  /* ---------- overlay geometry: triangles only, so lines keep their width in a headset ---------- */
  function builder() {
    const pos = [], col = [];
    const tri = (a, b, c, k) => { pos.push(...a, ...b, ...c); col.push(...k, ...k, ...k); };
    function tube(a, b, w, k) {                              // two crossed ribbons from a to b, w wide
      const d = sub(b, a); if (len(d) < 1e-6) return;
      let u = cross(d, [0, 0, 1]); if (len(u) < 1e-6) u = [1, 0, 0];
      u = mulS(norm(u), w / 2); const q = mulS(norm(cross(d, u)), w / 2);
      [u, q].forEach(e => { const a0 = sub(a, e), a1 = add(a, e), b0 = sub(b, e), b1 = add(b, e); tri(a0, a1, b1, k); tri(a0, b1, b0, k); });
    }
    function path(pts, w, k, dashed) { for (let i = 0; i + 1 < pts.length; i++) if (!dashed || i % 2 === 0) tube(pts[i], pts[i + 1], w, k); }
    function blob(p, r, k) {                                 // octahedron
      const e = [[r, 0, 0], [-r, 0, 0], [0, r, 0], [0, -r, 0], [0, 0, r], [0, 0, -r]].map(o => add(p, o));
      [[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]].forEach(f => tri(e[f[0]], e[f[1]], e[f[2]], k));
    }
    return { tri, tube, path, blob, data: () => ({ pos: new Float32Array(pos), col: new Float32Array(col), n: pos.length / 3 }) };
  }
  const circle = (c, u, w, r, a0, a1, step) => { const out = [];
    for (let a = a0; a <= a1 + 1e-6; a += step) out.push(add(c, add(mulS(u, r * Math.cos(a * D2R)), mulS(w, r * Math.sin(a * D2R))))); return out; };
  const C = { m4: [0.16, 0.78, 0.62], m3: [0.95, 0.66, 0.20], m2: [0.62, 0.52, 0.95], m1: [0.33, 0.62, 0.98], stop: [0.92, 0.26, 0.24],
              ray: [1.0, 0.80, 0.42], mirror: [1.0, 0.95, 0.80], view: [0.72, 0.76, 0.84], normal: [0.95, 0.95, 0.97], lobe: [1.0, 0.62, 0.22], data: [0.40, 0.90, 1.0] };
  const rgba = (c, a) => [c[0], c[1], c[2], a];

  /** The overlay for one frame. `s` is the state (pose, mat, lesson, clock, sweep), `R` the rig. */
  function scene(R, s) {
    const g = builder(), o = optics(R, s.pose, s.mat), L = s.lesson, dim = L === 0 ? 1 : 0.4, O = o.O;
    const rl = Math.hypot(R.lamp[0], R.lamp[1]), X = [1, 0, 0], Y = [0, 1, 0];
    // M4: the lamp's arc, its allowed travel and the gap it must not enter
    const [a0, a1] = R.ranges.M4;
    g.path(circle(O, X, Y, rl, a0, a1, 4), 5, rgba(C.m4, dim));
    g.path(circle(O, X, Y, rl, a1, a0 + 360, 4), 5, rgba(C.stop, dim), true);
    [a0, a1].forEach(a => { const p = circle(O, X, Y, rl, a, a, 1)[0]; g.tube(add(p, [0, 0, -22]), add(p, [0, 0, 22]), 6, rgba(C.stop, dim)); });
    // M3: the table ring; a spoke shows where it points
    const base = [0, 0, 6], rt = 140;
    g.path(circle(base, X, Y, rt, 0, 360, 6), 4, rgba(C.m3, dim));
    g.tube(base, add(base, [rt * Math.cos(s.pose.M3 * D2R), rt * Math.sin(s.pose.M3 * D2R), 0]), 4, rgba(C.m3, dim));
    // M2: the path of the sample normal as the cradle tilts
    const [t0, t1] = R.ranges.M2, tilt = [];
    for (let a = t0; a <= t1 + 1e-6; a += 5) tilt.push(add(O, mulS(frame({ M1: 0, M2: a, M3: s.pose.M3 }).n, 92)));
    g.path(tilt, 4, rgba(C.m2, dim));
    [tilt[0], tilt[tilt.length - 1]].forEach(p => g.blob(p, 6, rgba(C.stop, dim)));
    // M1: the spin, drawn round the normal
    const hub = add(O, mulS(o.n, 62));
    g.path(circle(hub, o.t, o.b, 26, 0, 360, 12), 3, rgba(C.m1, dim));
    g.blob(add(hub, mulS(o.t, 26)), 5, rgba(C.m1, dim));
    if (s.align && s.align.check) {                          // the third alignment point: a cross and a post at the deck corner
      const c = checkPoint(R), k = rgba(C.stop, 1);
      g.tube(add(c, [-30, 0, 0]), add(c, [30, 0, 0]), 5, k); g.tube(add(c, [0, -30, 0]), add(c, [0, 30, 0]), 5, k); g.tube(c, add(c, [0, 0, 70]), 4, k); g.blob(add(c, [0, 0, 70]), 8, k);
    }
    // the things every lesson needs: normal, lamp, camera
    g.tube(O, add(O, mulS(o.n, 118)), 4, rgba(C.normal, 0.95));
    g.blob(o.lamp, 13, rgba(C.ray, 1)); g.blob(o.cam, 11, rgba(C.view, 1));
    if (L >= 1) {                                            // incident ray, photons, θi
      g.tube(o.lamp, O, 5, rgba(C.ray, o.lit ? 0.95 : 0.25));
      if (o.lit) for (let i = 0; i < 4; i++) { const k = (s.clock * 0.6 + i / 4) % 1; g.blob(add(o.lamp, mulS(sub(O, o.lamp), k)), 7, rgba(C.ray, 1)); }
      const ax = norm(cross(o.n, o.l)); if (len(cross(o.n, o.l)) > 1e-4) g.path(circle(O, o.n, cross(ax, o.n), 48, 0, o.ti, 4), 3, rgba(C.ray, 0.9));
    }
    if (L >= 2 && o.lit) {                                   // mirror direction, view ray, θr
      g.tube(O, add(O, mulS(o.mirror, 270)), 5, rgba(C.mirror, 0.9));
      for (let i = 0; i < 3; i++) { const k = (s.clock * 0.6 + i / 3) % 1; g.blob(add(O, mulS(o.mirror, 270 * k)), 6, rgba(C.mirror, 1)); }
      g.tube(O, o.cam, 4, rgba(C.view, o.seen ? 0.9 : 0.25));
      const ax = norm(cross(o.n, o.v)); if (len(cross(o.n, o.v)) > 1e-4) g.path(circle(O, o.n, cross(ax, o.n), 62, 0, o.tr, 4), 3, rgba(C.view, 0.9));
    }
    if (L >= 3 && o.lit) {                                   // the lobe: radius = sqrt(f cos θr), capped
      const rad = d => 150 * Math.min(Math.sqrt(brdf(o.n, o.l, d, s.mat) * Math.max(dot(o.n, d), 0)), 1.35);
      const NT = 14, NP = 28, dir = (i, j) => { const th = (i / NT) * 88 * D2R, ph = (j / NP) * 2 * Math.PI;
        return add(mulS(o.n, Math.cos(th)), add(mulS(o.t, Math.sin(th) * Math.cos(ph)), mulS(o.b, Math.sin(th) * Math.sin(ph)))); };
      const P = []; for (let i = 0; i <= NT; i++) { P.push([]); for (let j = 0; j <= NP; j++) { const d = dir(i, j); P[i].push(add(O, mulS(d, rad(d)))); } }
      for (let i = 0; i < NT; i++) for (let j = 0; j < NP; j++) {
        const k = rgba(C.lobe, (i + j) % 2 ? 0.34 : 0.22);
        g.tri(P[i][j], P[i + 1][j], P[i + 1][j + 1], k); g.tri(P[i][j], P[i + 1][j + 1], P[i][j + 1], k);
      }
      if (o.seen) g.blob(add(O, mulS(o.v, rad(o.v))), 8, rgba(C.normal, 1));   // where the camera samples the lobe
    }
    let data = null;
    if (L >= 3 && L !== 5 && s.data && s.showData) {        // (not in the gallery: the run is of another material)                   // run data on the same scale as the lobe
      data = dataPoints(o, s.data.rows, 5);
      data.pts.forEach(q => g.blob(add(O, mulS(q.dir, 150 * Math.min(Math.sqrt(Math.max(q.value, 0)), 1.35))), 6, rgba(C.data, 1)));
    }
    if (L >= 4) {                                            // the sweep: one bar per lamp angle already visited
      for (let a = a0; a <= Math.min(s.sweep, a1) + 1e-6; a += 4) {
        const q = optics(R, Object.assign({}, s.pose, { M4: a }), s.mat), h = 170 * Math.min(Math.sqrt(q.reading), 1.35);
        const p = add(O, [(rl + 26) * Math.cos(a * D2R), (rl + 26) * Math.sin(a * D2R), 0]);
        if (h > 0.5) g.tube(p, add(p, [0, 0, h]), 7, rgba(C.lobe, 0.9));
      }
    }
    if (L === 5 && gallery().length) {                        // the gallery: a ring under the ball that is on the sample
      const sp = gallerySpots(R, gallery().length), c = sp.at[s.gallery || 0], foot = [c[0], c[1], 2];
      g.path(circle(foot, X, Y, sp.r + 12, 0, 360, 12), 5, rgba(C.lobe, 1));
      g.tube(add(c, [0, 0, sp.r + 6]), add(c, [0, 0, sp.r + 112]), 3, rgba(C.lobe, 0.8));       // to its name tag
    }
    if (L === 6 && props().length) g.path(circle(add(propSpot(R), [0, 0, 2]), X, Y, 240, 0, 360, 10), 4, rgba(C.lobe, 0.8));   // the model's turntable
    return { geo: g.data(), optics: o, data };
  }

  /* ---------- pose of each CAD group (tools/cad/poses.py) ---------- */
  function groupMatrices(R, pose) {
    const ang = { M1: pose.M1 - R.shown.M1, M2: R.shown.M2 - pose.M2, M3: pose.M3 - R.shown.M3, M4: pose.M4 - R.shown.M4 };
    return R.groups.map(g => { let M = I4();
      R.order.forEach(k => { const ax = R.axes[k]; if (ax.moves.includes(g) && Math.abs(ang[k]) > 1e-9) M = mul(rotAbout(ax.point, ax.dir, ang[k]), M); });
      return M; });
  }
  /** What the lessons do on their own (headset, or "Play" in the page): t in seconds. */
  const REDUCE = typeof matchMedia === "function" ? matchMedia("(prefers-reduced-motion: reduce)") : { matches: false };
  function animate(R, s, t) {
    const tri = (period, lo, hi) => { const k = (t % period) / period; return lo + (hi - lo) * (k < 0.5 ? 2 * k : 2 - 2 * k); };
    const [a0, a1] = R.ranges.M4, p = { M1: 0, M2: 90, M3: 0, M4: 90 };
    if (s.lesson === 0) { const k = Math.floor(t / 8) % 4;
      if (k === 0) p.M4 = tri(8, a0, a1); if (k === 1) p.M3 = tri(8, -90, 90); if (k === 2) p.M2 = tri(8, 20, 90); if (k === 3) p.M1 = tri(8, -180, 180); }
    else if (s.lesson === 4) { p.M2 = 0; p.M3 = 45; s.sweep = a0 + ((t % 14) / 14) * (a1 - a0); p.M4 = s.sweep; }
    else if (s.lesson === 7) Object.assign(p, GALLERY_POSE);                                              // the object is moved by the hand, not by the clock
    else if (s.lesson === 6) { Object.assign(p, GALLERY_POSE); if (s.prop) s.prop.yaw = (t * 24) % 360; }       // the model turns in the lamp's light
    else if (s.lesson === 5) { Object.assign(p, GALLERY_POSE); useMaterial(s, Math.floor(t / 4)); }        // a still pose: only the material changes
    else { p.M2 = 0; p.M3 = 45; p.M4 = tri(12, 50, 130); }
    if (s.lesson !== 4) s.sweep = a1;
    s.pose = p;
  }

  /* ---------- WebGL ---------- */
  const MESH_V = `attribute vec3 aPos; attribute vec3 aNrm; attribute float aGroup;
uniform mat4 uVP; uniform mat4 uG[5]; uniform float uScale; varying vec3 vN; varying vec3 vW;
mat4 pick(float g){ if (g < 0.5) return uG[0]; if (g < 1.5) return uG[1]; if (g < 2.5) return uG[2]; if (g < 3.5) return uG[3]; return uG[4]; }
void main(){ mat4 M = pick(aGroup); vec4 w = M * vec4(aPos * uScale, 1.0); vW = w.xyz; vN = normalize(mat3(M) * aNrm); gl_Position = uVP * w; }`;
  const MESH_F = `precision mediump float; varying vec3 vN; varying vec3 vW; uniform vec3 uLamp; uniform float uAlpha; uniform vec3 uTint;
void main(){ vec3 n = normalize(vN); vec3 l = normalize(uLamp - vW); float d = abs(dot(n, l));
  gl_FragColor = vec4(uTint * (0.30 + 0.70 * d), uAlpha); }`;
  const OVER_V = `attribute vec3 aPos; attribute vec4 aCol; uniform mat4 uVP; varying vec4 vC; void main(){ vC = aCol; gl_Position = uVP * vec4(aPos, 1.0); }`;
  const OVER_F = `precision mediump float; varying vec4 vC; void main(){ gl_FragColor = vec4(vC.rgb * vC.a, vC.a); }`;

  /* The gallery balls: the lesson's brdf() for the machine's lamp (ballDirect is the same lines in JavaScript, and
     is the one tests/test_xr.py checks), plus a plain two-tone surrounding so a metal has something to reflect.
     The surrounding is a drawing aid, not a measured environment; the render page (og/render-gl.js) has the fuller light. */
  const BALL_V = `attribute vec3 aPos; uniform mat4 uVP; uniform vec3 uAt; uniform float uR; varying vec3 vN; varying vec3 vW;
void main(){ vN = aPos; vW = uAt + aPos * uR; gl_Position = uVP * vec4(vW, 1.0); }`;
  /* the learned correction's shader text lives in render-gl.js (loaded first on the page); without it the factor is 1 */
  const CORR = (window.OGRender && window.OGRender.CORR_GLSL) || "float corrFactor(vec3 n, vec3 l, vec3 v) { return 1.0; }\n";
  const BALL_F = `#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
varying vec3 vN; varying vec3 vW; uniform vec3 uLamp; uniform vec3 uEye; uniform vec3 uBase; uniform float uRough; uniform float uMetal;
uniform vec3 uLight; uniform vec3 uAmb; uniform float uDir;   /* the lamp (a point, radiance 3) or the room's light (a direction, its colour) */
const float PI = 3.14159265;
${CORR}vec3 around(vec3 d){ return mix(vec3(0.10, 0.095, 0.09), vec3(0.86, 0.89, 0.93), smoothstep(-0.25, 0.75, d.z)); }
void main(){
  vec3 n = normalize(vN), v = normalize(uEye - vW), l = uDir > 0.5 ? normalize(uLamp) : normalize(uLamp - vW);
  float co = max(dot(n, v), 1e-3), ci = max(dot(n, l), 0.0);
  float a = max(uRough * uRough, 1e-4), a2 = a * a;
  vec3 f0 = mix(vec3(0.04), uBase, uMetal), col = vec3(0.0);
  if (ci > 0.0) {
    vec3 h = normalize(l + v); float ch = max(dot(n, h), 0.0);
    float t = ch * ch * (a2 - 1.0) + 1.0, d = a2 / (PI * t * t);
    float g = 2.0 * ci * co / (co * sqrt(ci * ci * (1.0 - a2) + a2) + ci * sqrt(co * co * (1.0 - a2) + a2));
    vec3 f = f0 + (1.0 - f0) * pow(1.0 - clamp(dot(l, h), 0.0, 1.0), 5.0);
    col += (d * g * f / (4.0 * ci * co) + (1.0 - uMetal) * (1.0 - f) * uBase / PI) * corrFactor(n, l, v) * ci * uLight;
  }
  vec3 fe = f0 + (max(vec3(1.0 - uRough), f0) - f0) * pow(1.0 - co, 5.0);
  col += uAmb * ((1.0 - uMetal) * (1.0 - fe) * uBase * around(n) + fe * around(normalize(mix(reflect(-v, n), n, a))));
  col = vec3(1.0) - exp(-1.6 * col);
  gl_FragColor = vec4(pow(col, vec3(1.0 / 2.2)), 1.0);
}`;
  const PROP_V = `attribute vec3 aPos; attribute vec3 aNrm; uniform mat4 uVP; uniform vec3 uAt; uniform vec2 uYaw; varying vec3 vN; varying vec3 vW;
void main(){ vec3 p = aPos * 0.1;
  vN = vec3(uYaw.x * aNrm.x - uYaw.y * aNrm.y, uYaw.y * aNrm.x + uYaw.x * aNrm.y, aNrm.z);
  vW = uAt + vec3(uYaw.x * p.x - uYaw.y * p.y, uYaw.y * p.x + uYaw.x * p.y, p.z); gl_Position = uVP * vec4(vW, 1.0); }`;
  /* The held object: the same light, with the scan's colour picture (sRGB) multiplied into the base colour. */
  const HELD_V = `attribute vec3 aPos; attribute vec3 aNrm; attribute vec2 aUV; uniform mat4 uVP; uniform mat4 uModel; varying vec3 vN; varying vec3 vW; varying vec2 vUV;
void main(){ vec4 w = uModel * vec4(aPos, 1.0); vN = mat3(uModel) * aNrm; vW = w.xyz; vUV = aUV; gl_Position = uVP * w; }`;
  const HELD_F = (() => { const k = BALL_F.indexOf("void main(){"), head = BALL_F.slice(0, k), body = BALL_F.slice(k + 12);
    return head + "varying vec2 vUV; uniform sampler2D uTex; uniform float uHasTex; uniform sampler2D uGloss; uniform float uHasGloss;\nvoid main(){ vec3 base = uBase * mix(vec3(1.0), pow(texture2D(uTex, vUV).rgb, vec3(2.2)), uHasTex);"
      + " float rough = uRough * mix(1.0, texture2D(uGloss, vUV).g, uHasGloss);" + body.replace(/uBase/g, "base").replace(/uRough/g, "rough"); })();   /* roughness per texel, if the file has it */
  const TAG_V = `attribute vec2 aUV; uniform mat4 uVP; uniform vec3 uAt; uniform vec3 uRight; uniform vec2 uSize; varying vec2 vUV;
void main(){ vUV = aUV + 0.5; gl_Position = uVP * vec4(uAt + uRight * aUV.x * uSize.x + vec3(0.0, 0.0, 1.0) * aUV.y * uSize.y, 1.0); }`;
  const TAG_F = `precision mediump float; varying vec2 vUV; uniform sampler2D uTex; void main(){ gl_FragColor = texture2D(uTex, vUV); }`;
  function ballMesh(nu, nv) {
    const pos = [], idx = [];
    for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) { const th = Math.PI * j / nv, ph = 2 * Math.PI * i / nu;
      pos.push(Math.sin(th) * Math.cos(ph), Math.sin(th) * Math.sin(ph), Math.cos(th)); }
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const a = j * (nu + 1) + i, b = a + nu + 1; idx.push(a, b, a + 1, a + 1, b, b + 1); }
    return { pos: new Float32Array(pos), idx: new Uint16Array(idx) };
  }
  /** The name tag of a material, drawn once into a 2D canvas (light text: it must read on see-through displays too). */
  function tagCanvas(lines) {
    const c = document.createElement("canvas"); c.width = 640; c.height = 192; const x = c.getContext("2d");
    x.fillStyle = "rgba(10,12,16,0.78)"; x.fillRect(0, 0, c.width, c.height);
    x.fillStyle = "#fff"; x.textBaseline = "top"; x.font = "600 54px system-ui, sans-serif"; x.fillText(lines[0], 22, 14, 596);
    x.font = "34px system-ui, sans-serif"; x.fillText(lines[1] || "", 22, 86, 596); x.fillText(lines[2] || "", 22, 134, 596);
    return c;
  }
  const tagLines = m => [m.name, "roughness " + m.roughness + " · metallic " + m.metallic, "base colour " + m.base_color.join(", ")];

  async function inflate(b64) {
    const bin = Uint8Array.from(atob(b64), ch => ch.charCodeAt(0));
    return new Uint8Array(await new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream("deflate"))).arrayBuffer());
  }

  async function start() {
    const R = window.RIG, canvas = document.getElementById("xr-gl"), $ = id => document.getElementById(id);
    const status = t => { $("xr-status").textContent = t; };
    const gl = canvas.getContext("webgl", { antialias: true, alpha: true, xrCompatible: true, premultipliedAlpha: true });
    if (!gl || !R) { $("xr-nogl").hidden = false; status("No WebGL: the 3D view is off."); return; }
    const sh = (t, src) => { const x = gl.createShader(t); gl.shaderSource(x, src); gl.compileShader(x);
      if (!gl.getShaderParameter(x, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(x)); return x; };
    const prog = (v, f) => { const p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, v)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, f));
      gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p)); return p; };
    const PM = prog(MESH_V, MESH_F), PO = prog(OVER_V, OVER_F), U = (p, n) => gl.getUniformLocation(p, n);
    let G = gallery(); const PB = prog(BALL_V, BALL_F), PT = prog(TAG_V, TAG_F), bm = ballMesh(40, 24);
    const bvb = gl.createBuffer(), bib = gl.createBuffer(), tvb = gl.createBuffer(), tagTex = gl.createTexture(); let tagFor = "";
    const PP = prog(PROP_V, BALL_F), propBuf = new Map();
    gl.bindBuffer(gl.ARRAY_BUFFER, bvb); gl.bufferData(gl.ARRAY_BUFFER, bm.pos, gl.STATIC_DRAW);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, bib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, bm.idx, gl.STATIC_DRAW);
    gl.bindBuffer(gl.ARRAY_BUFFER, tvb); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-0.5, -0.5, 0.5, -0.5, -0.5, 0.5, -0.5, 0.5, 0.5, -0.5, 0.5, 0.5]), gl.STATIC_DRAW);
    /** Lesson 6: one lit ball per gallery material and the name tag of the one on the sample. */
    /** A name tag facing the viewer, its middle at `at`. The picture is redrawn only when its text changes. */
    function drawTag(VP, eye, at, lines, wide) {
      const to = sub(eye, at), right = norm([-to[1], to[0], 0]), u = gl.getAttribLocation(PT, "aUV"), key = lines.join("|");
      gl.useProgram(PT); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tagTex);
      if (tagFor !== key) { tagFor = key;
        gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, tagCanvas(lines));
        gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); }
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.bindBuffer(gl.ARRAY_BUFFER, tvb); gl.enableVertexAttribArray(u); gl.vertexAttribPointer(u, 2, gl.FLOAT, false, 0, 0);
      gl.uniformMatrix4fv(U(PT, "uVP"), false, VP); gl.uniform3fv(U(PT, "uAt"), at); gl.uniform3fv(U(PT, "uRight"), right);
      gl.uniform2f(U(PT, "uSize"), wide || 230, (wide || 230) * 0.3); gl.uniform1i(U(PT, "uTex"), 0); gl.drawArrays(gl.TRIANGLES, 0, 6);
      gl.disableVertexAttribArray(u); gl.disable(gl.BLEND);
    }
    /** The light of the lit shapes: the room's (Augmented Reality, when the headset estimates it) or the machine's lamp. */
    /** A fit's learned correction for the next draw of program P; off for every other material. */
    function useCorr(P, corr) { if (window.OGRender && window.OGRender.setCorr) window.OGRender.setCorr(gl, n => U(P, n), corr); }
    function useLight(P, lamp) { const r = s.xr && s.room;
      gl.uniform3fv(U(P, "uLamp"), r ? r.dir : lamp); gl.uniform1f(U(P, "uDir"), r ? 1 : 0); gl.uniform3fv(U(P, "uLight"), r ? r.rgb : [3, 3, 3]); gl.uniform3fv(U(P, "uAmb"), r ? r.amb : [1, 1, 1]); }
    const PH = prog(HELD_V, HELD_F), heldTex = gl.createTexture(), heldGloss = gl.createTexture(), uint32 = !!gl.getExtension("OES_element_index_uint");
    /** Make `mesh` (OGRender.parseGLB: millimetres, z up) the held object. Returns false if this browser cannot draw it. */
    function setHeld(mesh, material, label) {
      const nv = mesh.positions.length / 3; if (nv > 65535 && !uint32) return false;
      const b = { p: gl.createBuffer(), n: gl.createBuffer(), u: gl.createBuffer(), i: gl.createBuffer(), count: mesh.indices.length, type: nv > 65535 ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT, tex: false };
      gl.bindBuffer(gl.ARRAY_BUFFER, b.p); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(mesh.positions), gl.STATIC_DRAW);
      gl.bindBuffer(gl.ARRAY_BUFFER, b.n); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(mesh.normals), gl.STATIC_DRAW);
      gl.bindBuffer(gl.ARRAY_BUFFER, b.u); gl.bufferData(gl.ARRAY_BUFFER, mesh.uvs ? new Float32Array(mesh.uvs) : new Float32Array(nv * 2), gl.STATIC_DRAW);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b.i); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, nv > 65535 ? new Uint32Array(mesh.indices) : new Uint16Array(mesh.indices), gl.STATIC_DRAW);
      const rest = restPose(R, mesh);
      s.held = { pose: rest.pose.slice(), rest: rest.pose, centre: rest.centre, size: rest.size, grab: null, buf: b, file: material || { base: [0.5, 0.5, 0.5], rough: 0.5, metal: 0 }, use: "file", label, turn: 0, tilt: 0 };
      if (mesh.picture && mesh.uvs) createImageBitmap(new Blob([mesh.picture.bytes], { type: mesh.picture.mime })).then(img => {
        gl.bindTexture(gl.TEXTURE_2D, heldTex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        b.tex = true; }).catch(() => {});
      if (mesh.gloss && mesh.uvs) createImageBitmap(new Blob([mesh.gloss.bytes], { type: mesh.gloss.mime })).then(img => {
        gl.bindTexture(gl.TEXTURE_2D, heldGloss); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        b.gloss = true; }).catch(() => {});
      return true;
    }
    function heldMaterial() { const h = s.held, g = h.use !== "file" && G.find(m => m.id === h.use);
      return g ? { base: g.base_color, rough: g.roughness, metal: g.metallic, name: g.name, corr: g.corr } : { base: h.file.base, rough: h.file.rough, metal: h.file.metal, name: h.file.name || "the file's material", corr: h.file.corr }; }
    /** Lesson 8: the scanned object, where the hand (or the page's sliders) put it. */
    function drawHeld(VP, lamp) {
      const h = s.held, b = h.buf, m = heldMaterial(), eye = eyeOf(VP), A = n => gl.getAttribLocation(PH, n), ap = A("aPos"), an = A("aNrm"), au = A("aUV");
      gl.useProgram(PH); gl.disable(gl.BLEND); gl.depthMask(true); gl.disable(gl.CULL_FACE);
      gl.bindBuffer(gl.ARRAY_BUFFER, b.p); gl.enableVertexAttribArray(ap); gl.vertexAttribPointer(ap, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, b.n); gl.enableVertexAttribArray(an); gl.vertexAttribPointer(an, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, b.u); gl.enableVertexAttribArray(au); gl.vertexAttribPointer(au, 2, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b.i);
      gl.uniformMatrix4fv(U(PH, "uVP"), false, VP); gl.uniformMatrix4fv(U(PH, "uModel"), false, new Float32Array(h.pose)); useLight(PH, lamp); gl.uniform3fv(U(PH, "uEye"), eye);
      gl.uniform3fv(U(PH, "uBase"), m.base); gl.uniform1f(U(PH, "uRough"), m.rough); gl.uniform1f(U(PH, "uMetal"), m.metal); useCorr(PH, m.corr);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, heldTex); gl.uniform1i(U(PH, "uTex"), 0); gl.uniform1f(U(PH, "uHasTex"), b.tex && h.use === "file" ? 1 : 0);
      gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, heldGloss); gl.uniform1i(U(PH, "uGloss"), 1); gl.uniform1f(U(PH, "uHasGloss"), b.gloss && h.use === "file" ? 1 : 0); gl.activeTexture(gl.TEXTURE0);
      gl.drawElements(gl.TRIANGLES, b.count, b.type, 0);
      gl.disableVertexAttribArray(ap); gl.disableVertexAttribArray(an); gl.disableVertexAttribArray(au);
      if (!h.grab) drawTag(VP, eye, [h.pose[12] + h.centre[0], h.pose[13] + h.centre[1], h.pose[14] + h.size[2] + 34], [h.label, m.name, s.xr ? "Pinch and keep the pinch: carry it" : (b.gloss && h.use === "file" ? "roughness per point" : "roughness " + m.rough) + " · metallic " + m.metal], 120);
    }
    const matOf = id => G.find(m => m.id === id) || G[0];
    /** Lesson 7: the chosen model, each part with its material, and a tag naming the part changed last. */
    function drawProp(VP, lamp) {
      const P = props()[s.prop.model], at = propSpot(R), eye = eyeOf(VP), yaw = s.prop.yaw * D2R;
      if (!propBuf.has(P.id)) { const M = propMesh(P), b = { p: gl.createBuffer(), n: gl.createBuffer(), i: gl.createBuffer() };
        gl.bindBuffer(gl.ARRAY_BUFFER, b.p); gl.bufferData(gl.ARRAY_BUFFER, M.pos, gl.STATIC_DRAW);
        gl.bindBuffer(gl.ARRAY_BUFFER, b.n); gl.bufferData(gl.ARRAY_BUFFER, M.nrm, gl.STATIC_DRAW);
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b.i); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, M.idx, gl.STATIC_DRAW); propBuf.set(P.id, b); }
      const b = propBuf.get(P.id), a = gl.getAttribLocation(PP, "aPos"), n = gl.getAttribLocation(PP, "aNrm");
      gl.useProgram(PP); gl.disable(gl.BLEND); gl.depthMask(true); gl.enable(gl.CULL_FACE);
      gl.bindBuffer(gl.ARRAY_BUFFER, b.p); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 3, gl.SHORT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, b.n); gl.enableVertexAttribArray(n); gl.vertexAttribPointer(n, 3, gl.BYTE, true, 0, 0);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b.i);
      gl.uniformMatrix4fv(U(PP, "uVP"), false, VP); useLight(PP, lamp); gl.uniform3fv(U(PP, "uEye"), eye);
      gl.uniform3fv(U(PP, "uAt"), at); gl.uniform2f(U(PP, "uYaw"), Math.cos(yaw), Math.sin(yaw));
      P.parts.forEach(q => { const m = matOf(s.prop.parts[q.id]); gl.uniform3fv(U(PP, "uBase"), m.base_color);
        gl.uniform1f(U(PP, "uRough"), m.roughness); gl.uniform1f(U(PP, "uMetal"), m.metallic); useCorr(PP, m.corr); gl.drawElements(gl.TRIANGLES, q.count, gl.UNSIGNED_SHORT, 2 * q.first); });
      gl.disableVertexAttribArray(a); gl.disableVertexAttribArray(n); gl.disable(gl.CULL_FACE);
      const last = P.parts.find(q => q.id === s.prop.last), lm = last && matOf(s.prop.parts[last.id]);
      drawTag(VP, eye, add(at, [0, 0, P.height + 95]), last ? [last.name + ": " + lm.name, "roughness " + lm.roughness + " · metallic " + lm.metallic, "base colour " + lm.base_color.join(", ")]
        : [P.name, s.xr ? "Pinch at a part: it takes" : "Give each part a material", s.xr ? "the next material" : "in the lists under Materials"]);
    }
    function drawGallery(VP, lamp, withTag) {
      const sp = gallerySpots(R, G.length), eye = eyeOf(VP), a = gl.getAttribLocation(PB, "aPos");
      gl.useProgram(PB); gl.disable(gl.BLEND); gl.depthMask(true); gl.enable(gl.CULL_FACE);
      gl.bindBuffer(gl.ARRAY_BUFFER, bvb); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, bib);
      gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 3, gl.FLOAT, false, 0, 0);
      gl.uniformMatrix4fv(U(PB, "uVP"), false, VP); useLight(PB, lamp); gl.uniform3fv(U(PB, "uEye"), eye); gl.uniform1f(U(PB, "uR"), sp.r);
      G.forEach((m, i) => { gl.uniform3fv(U(PB, "uAt"), sp.at[i]); gl.uniform3fv(U(PB, "uBase"), m.base_color);
        gl.uniform1f(U(PB, "uRough"), m.roughness); gl.uniform1f(U(PB, "uMetal"), m.metallic); useCorr(PB, m.corr); gl.drawElements(gl.TRIANGLES, bm.idx.length, gl.UNSIGNED_SHORT, 0); });
      gl.disableVertexAttribArray(a); gl.disable(gl.CULL_FACE);
      const k = s.gallery || 0; if (withTag) drawTag(VP, eye, add(sp.at[k], [0, 0, sp.r + 150]), tagLines(G[k]));
    }

    // the CAD model, as a ghost (optional: it needs a 32-bit index buffer and DecompressionStream)
    let mesh = null;
    if (typeof DecompressionStream !== "undefined" && gl.getExtension("OES_element_index_uint")) {
      const raw = await inflate(R.data), ST = R.stride || 12, vbytes = R.vertices * ST;
      const vb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vb); gl.bufferData(gl.ARRAY_BUFFER, raw.subarray(0, vbytes), gl.STATIC_DRAW);
      const ib = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(raw.buffer.slice(raw.byteOffset + vbytes, raw.byteOffset + raw.byteLength)), gl.STATIC_DRAW);
      mesh = { vb, ib, ST, n: (raw.byteLength - vbytes) / 4 };
    }
    const ob = gl.createBuffer(), oc = gl.createBuffer();

    const s = { pose: { M1: 0, M2: 0, M3: 45, M4: 120 }, mat: { base: 0.8, rough: 0.35, metal: 0 }, lesson: 0, clock: 0, sweep: R.ranges.M4[1],
                play: false, ghost: true, occlude: true, showData: true, data: null, view: { yaw: -58, pitch: 26, zoom: 1 }, xr: null, placement: null, align: null, logs: [] };

    /** Build the overlay once per frame (not once per eye) and upload it. */
    function prepare() {
      const sc = scene(R, s);
      gl.bindBuffer(gl.ARRAY_BUFFER, ob); gl.bufferData(gl.ARRAY_BUFFER, sc.geo.pos, gl.DYNAMIC_DRAW);
      gl.bindBuffer(gl.ARRAY_BUFFER, oc); gl.bufferData(gl.ARRAY_BUFFER, sc.geo.col, gl.DYNAMIC_DRAW);
      return sc;
    }
    function draw(VP, mode, sc) {
      const o = sc.optics;
      gl.enable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE);
      const ghost = mode === "immersive-ar" ? 0 : (s.ghost ? (mode ? 0.55 : 1) : 0);
      const depthOnly = mode === "immersive-ar" && s.occlude;   // AR: the model writes depth only, so real parts hide lines behind them
      if (mesh && (ghost > 0 || depthOnly)) {
        gl.useProgram(PM); gl.bindBuffer(gl.ARRAY_BUFFER, mesh.vb); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, mesh.ib);
        const A = { pos: gl.getAttribLocation(PM, "aPos"), nrm: gl.getAttribLocation(PM, "aNrm"), grp: gl.getAttribLocation(PM, "aGroup") };
        gl.enableVertexAttribArray(A.pos); gl.vertexAttribPointer(A.pos, 3, gl.SHORT, false, mesh.ST, 0);
        gl.enableVertexAttribArray(A.nrm); gl.vertexAttribPointer(A.nrm, 3, gl.BYTE, true, mesh.ST, 6);
        gl.enableVertexAttribArray(A.grp); gl.vertexAttribPointer(A.grp, 1, gl.BYTE, false, mesh.ST, 9);
        gl.uniformMatrix4fv(U(PM, "uVP"), false, VP); gl.uniformMatrix4fv(U(PM, "uG"), false, groupMatrices(R, s.pose).flat());
        gl.uniform1f(U(PM, "uScale"), R.scale); gl.uniform3fv(U(PM, "uLamp"), o.lamp); gl.uniform1f(U(PM, "uAlpha"), 1);
        gl.uniform3f(U(PM, "uTint"), 0.30 * ghost, 0.31 * ghost, 0.34 * ghost);
        if (ghost <= 0) gl.colorMask(false, false, false, false);
        gl.disable(gl.BLEND); gl.depthMask(true); gl.drawElements(gl.TRIANGLES, mesh.n, gl.UNSIGNED_INT, 0);
        gl.colorMask(true, true, true, true);
        [A.pos, A.nrm, A.grp].forEach(a => gl.disableVertexAttribArray(a));
      }
      if (s.lesson >= 5 && G.length) drawGallery(VP, o.lamp, s.lesson === 5);
      if (s.lesson === 6 && G.length && s.prop) drawProp(VP, o.lamp);
      if (s.lesson === 7 && s.held) drawHeld(VP, o.lamp);
      gl.useProgram(PO); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
      const p = gl.getAttribLocation(PO, "aPos"), c = gl.getAttribLocation(PO, "aCol");
      gl.bindBuffer(gl.ARRAY_BUFFER, ob); gl.enableVertexAttribArray(p); gl.vertexAttribPointer(p, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, oc); gl.enableVertexAttribArray(c); gl.vertexAttribPointer(c, 4, gl.FLOAT, false, 0, 0);
      gl.uniformMatrix4fv(U(PO, "uVP"), false, VP); gl.drawArrays(gl.TRIANGLES, 0, sc.geo.n);
      gl.disableVertexAttribArray(p); gl.disableVertexAttribArray(c); gl.depthMask(true); gl.disable(gl.BLEND);
      o.data = sc.data; return o;
    }

    /* ----- the page view ----- */
    function readout(o) {
      $("xr-ti").textContent = o.lit ? o.ti.toFixed(1) + "°" : "behind";
      $("xr-tr").textContent = o.seen ? o.tr.toFixed(1) + "°" : "behind";
      $("xr-off").textContent = o.lit && o.seen ? o.off.toFixed(1) + "°" : "–";
      $("xr-f").textContent = o.brdf.toFixed(3) + " /sr";
      const d = o.data, n = $("xr-data-note");
      if (!s.data) n.textContent = "No run data loaded.";
      else if (!s.showData) n.textContent = s.data.label + ": hidden.";
      else if (s.lesson < 3) n.textContent = s.data.label + ": shown from lesson 4.";
      else if (d && d.pts.length) n.textContent = s.data.label + ": " + d.pts.length + " points at θi = " + d.theta_i + "°.";
      else n.textContent = s.data.label + ": no rows within 5° of this θi. Rows exist at θi = " + (d ? d.have.join("°, ") + "°" : "–") + ".";
    }
    let rec = null;                                          // a page recording: the same log a headset session writes
    function pageFrame(t) {
      if (s.xr) return;
      s.clock = t / 1000;
      if (rec) {
        if (rec.last) rec.log.dts.push(t - rec.last); rec.last = t;
        if (!rec.log.lessons_seen.includes(LESSONS[s.lesson].id)) rec.log.lessons_seen.push(LESSONS[s.lesson].id);
        if (t - rec.t0 >= rec.ms) finishRecording();
      }
      if (s.play) { animate(R, s, s.clock); syncSliders(); } else if (s.lesson === 4) s.sweep = s.pose.M4;
      if (s.lesson === 7 && s.held && s.play && !s.held.grab) { s.held.turn = Math.round((s.clock * 30) % 360); const e = $("xr-hold-turn"); if (e) { e.value = s.held.turn; e.nextElementSibling.textContent = s.held.turn + "°"; } poseFromSliders(); }
      if (s.prop && propYaw) { if (s.play && s.lesson === 6) { propYaw.value = Math.round(s.prop.yaw); propYaw.nextElementSibling.textContent = propYaw.value + "°"; }
        if (propShown !== propKey()) showProp(); }                                                  // a part changed, or the gallery did
      if (s.lesson >= 5 && G.length && shownMat !== (s.gallery || 0)) pickMat(s.gallery || 0);      // Play walks the gallery: the panel follows
      const dpr = Math.min(window.devicePixelRatio || 1, 2), w = Math.round(canvas.clientWidth * dpr), h = Math.round(canvas.clientHeight * dpr);
      if (w && h) {
        if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
        gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, w, h);
        const bg = window.OG ? OG.rgb(OG.tokens().ground) : [0.05, 0.05, 0.05];
        gl.clearColor(bg[0], bg[1], bg[2], 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        const wide = s.lesson >= 5 && G.length, model = s.lesson === 6, hold = s.lesson === 7 && s.held;      // gallery and model stand in front of the machine: frame them
        const yaw = s.view.yaw * D2R, pit = s.view.pitch * D2R, dist = (hold ? 330 : model ? 1950 : wide ? 1500 : 1150) * s.view.zoom / Math.min(1, (w / h) / 1.2);
        const at = hold ? [s.held.rest[12] + s.held.centre[0], s.held.rest[13] + s.held.centre[1], s.held.size[2] * 0.6] : model ? [200, -330, 90] : wide ? [200, -170, 90] : [40, 0, 150];
        const eye = [at[0] + dist * Math.cos(pit) * Math.cos(yaw), at[1] + dist * Math.cos(pit) * Math.sin(yaw), at[2] + dist * Math.sin(pit)];
        readout(draw(mul(persp(0.62, w / h, 10, 8000), lookAt(eye, at, [0, 0, 1])), null, prepare()));
      }
      requestAnimationFrame(pageFrame);
    }

    function finishRecording() {
      const log = rec.log, dts = log.dts; delete log.dts; rec = null;
      log.ended = new Date().toISOString(); log.framebuffer = [canvas.width, canvas.height]; log.frame_times = summary(dts); s.logs.push(log);
      s.play = $("xr-play").checked; $("xr-rec").disabled = false;
      $("xr-log").textContent = JSON.stringify(log, null, 1); $("xr-save").disabled = false;
      status("Page recording ended: " + log.frame_times.frames + " frames, " + (log.frame_times.fps || 0) + " frames per second.");
    }
    /* ----- controls ----- */
    const sliders = { M4: $("xr-m4"), M3: $("xr-m3"), M2: $("xr-m2"), M1: $("xr-m1") };
    Object.keys(sliders).forEach(k => { const e = sliders[k]; e.min = R.ranges[k][0]; e.max = R.ranges[k][1]; e.step = 1; e.value = s.pose[k];
      e.addEventListener("input", () => { s.pose[k] = +e.value; s.play = false; $("xr-play").checked = false; e.nextElementSibling.textContent = e.value + "°"; }); });
    function syncSliders() { Object.keys(sliders).forEach(k => { sliders[k].value = s.pose[k]; sliders[k].nextElementSibling.textContent = Math.round(s.pose[k]) + "°"; }); }
    [["xr-rough", "rough"], ["xr-metal", "metal"], ["xr-base", "base"]].forEach(([id, k]) => { const e = $(id); e.value = s.mat[k]; e.nextElementSibling.textContent = (+e.value).toFixed(2);
      e.addEventListener("input", () => { s.mat[k] = +e.value; e.nextElementSibling.textContent = (+e.value).toFixed(2); }); });
    function setLesson(i) { s.lesson = (i + LESSONS.length) % LESSONS.length; s.sweep = s.lesson === 4 && !s.play ? s.pose.M4 : R.ranges.M4[1];
      document.querySelectorAll("#xr-lessons button").forEach((b, j) => b.setAttribute("aria-checked", String(j === s.lesson)));
      $("xr-lesson-title").textContent = (s.lesson + 1) + ". " + LESSONS[s.lesson].title; $("xr-lesson-text").textContent = LESSONS[s.lesson].text;
      document.querySelectorAll(".xr-panel").forEach(p => { p.hidden = !p.getAttribute("data-for").split(" ").includes(String(s.lesson)); });   // only this lesson's controls
      if (s.lesson >= 5 && gallery().length) { useMaterial(s, s.gallery || 0); shownMat = -1; if (!s.play) { s.pose = Object.assign({}, GALLERY_POSE); syncSliders(); } }
      if (s.lesson === 6 && !s.prop) useProp(s, 0);
      if (s.lesson === 7 && !s.held) loadMug(); }      // the marked ball's material goes on the sample
    LESSONS.forEach((l, i) => { const b = document.createElement("button"); b.type = "button"; b.setAttribute("role", "radio"); b.textContent = (i + 1) + " " + l.title;
      b.addEventListener("click", () => setLesson(i)); $("xr-lessons").appendChild(b); });
    $("xr-play").addEventListener("change", e => { s.play = e.target.checked; });
    $("xr-ghost").addEventListener("change", e => { s.ghost = e.target.checked; });
    $("xr-occlude").addEventListener("change", e => { s.occlude = e.target.checked; });
    $("xr-data").addEventListener("change", e => { s.showData = e.target.checked; });
    const setMat = m => { [["xr-rough", "rough"], ["xr-metal", "metal"], ["xr-base", "base"]].forEach(([id, k]) => { s.mat[k] = m[k]; const e = $(id); e.value = m[k]; e.nextElementSibling.textContent = (+m[k]).toFixed(2); }); };
    const ex = window.SIM_EXAMPLES && window.SIM_EXAMPLES.plastic;
    if (ex) s.data = { rows: ex.rows, label: "Simulated run, not a measurement", fit: { base: ex.fit.base_color, rough: ex.fit.roughness, metal: ex.fit.metallic } };
    if (ex && G.length) { setFit(fitEntry(s.data.fit, "the simulated run shipped with the page", true)); G = gallery(); }     // the eleventh ball
    /* ----- materials for games: the gallery panel (lesson 6) ----- */
    const matBox = $("xr-mats"), engBox = $("xr-mat-engines"); let engine = G.length ? Object.keys(G[0].snippets)[0] : null, shownMat = -1;
    function showMat() {
      const k = s.gallery || 0, m = G[k]; if (!m || !matBox) return; shownMat = k;
      matBox.querySelectorAll("button").forEach((b, j) => b.setAttribute("aria-pressed", String(j === k)));
      engBox.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", String(b.textContent === engine)));
      $("xr-mat-name").textContent = m.name; $("xr-mat-games").textContent = m.games;
      $("xr-mat-base").textContent = m.base_color.join(", "); $("xr-mat-srgb").textContent = m.srgb.join(", ");
      $("xr-mat-rough").textContent = m.roughness; $("xr-mat-metal").textContent = m.metallic; $("xr-mat-smooth").textContent = +(1 - m.roughness).toFixed(4);
      $("xr-mat-src").textContent = ("Base colour: " + m.base_source + ". Roughness: " + m.roughness_source + ".").replace(/ \[[A-Z]\d+\]/g, "");
      $("xr-mat-code").textContent = m.snippets[engine]; $("xr-mat-status").textContent = "";
    }
    function pickMat(i) { useMaterial(s, i); setMat(s.mat); showMat(); }
    function buildMats() {                                   // the gallery changed (a fit loaded or dropped): new buttons, new name tag
      G = gallery(); tagFor = ""; matBox.textContent = ""; if ((s.gallery || 0) >= G.length) s.gallery = 0;
      G.forEach((m, i) => { const b = document.createElement("button"); b.type = "button"; b.setAttribute("aria-pressed", "false");
        const sw = document.createElement("span"); sw.className = "sw"; sw.setAttribute("aria-hidden", "true");
        sw.style.background = "rgb(" + m.srgb.map(c => Math.round(c * 255)).join(",") + ")"; b.appendChild(sw); b.appendChild(document.createTextNode(m.name));
        b.addEventListener("click", () => { s.play = false; $("xr-play").checked = false; if (s.lesson !== 5) setLesson(5); pickMat(i); }); matBox.appendChild(b); });
    }
    if (matBox && G.length) {
      buildMats();
      Object.keys(G[0].snippets).forEach(name => { const b = document.createElement("button"); b.type = "button"; b.textContent = name; b.setAttribute("aria-pressed", "false");
        b.addEventListener("click", () => { engine = name; showMat(); }); engBox.appendChild(b); });
      $("xr-mat-copy").addEventListener("click", () => { const text = $("xr-mat-code").textContent;
        (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject(new Error("no clipboard"))).then(
          () => { $("xr-mat-status").textContent = "Copied."; }, () => { $("xr-mat-status").textContent = "Could not copy: select the lines and copy them by hand."; }); });
      s.gallery = 0; showMat();
    }
    /* ----- dress a model (lesson 7): model, one list per part, turn ----- */
    const propYaw = $("xr-prop-yaw"), propKey = () => s.prop ? s.prop.model + "|" + JSON.stringify(s.prop.parts) + "|" + G.length : "";
    let propShown = "";
    function showProp() {
      const P = props()[s.prop.model], box = $("xr-prop-parts"); propShown = propKey();
      $("xr-prop-models").querySelectorAll("button").forEach((b, j) => b.setAttribute("aria-pressed", String(j === s.prop.model)));
      $("xr-prop-about").textContent = P.about; box.textContent = "";
      P.parts.forEach(q => { if (!G.some(m => m.id === s.prop.parts[q.id])) s.prop.parts[q.id] = q.default;      // its material left the gallery
        const lab = document.createElement("label"), sel = document.createElement("select"); lab.textContent = q.name + " ";
        G.forEach(m => { const o = document.createElement("option"); o.value = m.id; o.textContent = m.name; sel.appendChild(o); });
        sel.value = s.prop.parts[q.id]; sel.addEventListener("change", () => { s.prop.parts[q.id] = sel.value; s.prop.last = q.id; if (s.lesson !== 6) setLesson(6); showProp(); });
        lab.appendChild(sel); box.appendChild(lab); });
      $("xr-prop-out").textContent = P.parts.map(q => { const m = matOf(s.prop.parts[q.id]);
        return q.name + ": " + m.name + " (base colour " + m.base_color.join(", ") + "; roughness " + m.roughness + "; metallic " + m.metallic + ")"; }).join("\n");
    }
    if (propYaw && props().length && G.length) {
      useProp(s, 0);
      props().forEach((P, i) => { const b = document.createElement("button"); b.type = "button"; b.textContent = P.name; b.setAttribute("aria-pressed", "false");
        b.addEventListener("click", () => { useProp(s, i); propYaw.value = 0; if (s.lesson !== 6) setLesson(6); showProp(); }); $("xr-prop-models").appendChild(b); });
      propYaw.addEventListener("input", () => { s.play = false; $("xr-play").checked = false; s.prop.yaw = +propYaw.value; propYaw.nextElementSibling.textContent = propYaw.value + "°"; if (s.lesson !== 6) setLesson(6); });
      $("xr-prop-reset").addEventListener("click", () => { useProp(s, s.prop.model); propYaw.value = 0; showProp(); });
      showProp();
    }
    /* ----- hold it (lesson 8): the scanned mug or a file; turn and tilt in the page ----- */
    const holdStatus = t => { const e = $("xr-hold-status"); if (e) e.textContent = t; };
    function poseFromSliders() { const h = s.held; if (!h || h.grab) return;
      const c = h.centre, cz = Math.cos(h.turn * D2R), sz = Math.sin(h.turn * D2R), cx = Math.cos(h.tilt * D2R), sx = Math.sin(h.tilt * D2R);
      const T = v => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, v[0], v[1], v[2], 1], Rz = [cz, sz, 0, 0, -sz, cz, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], Rx = [1, 0, 0, 0, 0, cx, sx, 0, 0, -sx, cx, 0, 0, 0, 0, 1];
      h.pose = mul(mul(mul(mul(h.rest, T(c)), Rz), Rx), T(mulS(c, -1))); }
    function showHeld(note) { const h = s.held, sel = $("xr-hold-mat"); if (!h || !sel) return;
      sel.textContent = ""; [{ id: "file", name: "From the file" }].concat(G).forEach(m => { const o = document.createElement("option"); o.value = m.id; o.textContent = m.name; sel.appendChild(o); });
      sel.value = h.use; $("xr-hold-turn").value = h.turn; $("xr-hold-tilt").value = h.tilt;
      holdStatus((note || "") + h.label + ": " + h.size.map(v => Math.round(v)).join(" × ") + " mm, shown at real size."); }
    let mugAsked = false;
    function loadMug() { if (mugAsked) return; mugAsked = true;
      if (!window.OGRender) { holdStatus("The file reader did not load."); return; }
      fetch("assets/render/mug_hull.glb").then(r => { if (!r.ok) throw new Error("mug_hull.glb not found"); return r.arrayBuffer(); }).then(buf => {
        const r = window.OGRender.parseGLB(buf); if (s.held) return;
        if (setHeld(r.mesh, r.material, "Mug from the simulated scan")) showHeld("Not a measurement. "); }).catch(e => holdStatus("Could not load the mug: " + e.message + "."));
    }
    if ($("xr-hold-file")) {
      $("xr-hold-file").addEventListener("change", async e => { const f = e.target.files[0]; if (!f) return;
        try { const r = window.OGRender.parseGLB(await f.arrayBuffer());
          if (!setHeld(r.mesh, r.material, f.name)) throw new Error("it has more than 65,535 points and this browser cannot draw that many here");
          if (s.lesson !== 7) setLesson(7); showHeld((r.mesh.picture ? "" : "No colour picture in this file: one colour. ") + (r.mesh.gloss ? "Roughness per point from the file. " : "")); }
        catch (err) { holdStatus("Could not read " + f.name + ": " + err.message + "."); }
        e.target.value = ""; });
      [["xr-hold-turn", "turn"], ["xr-hold-tilt", "tilt"]].forEach(([id, key]) => $(id).addEventListener("input", () => { if (!s.held) return; s.play = false; $("xr-play").checked = false;
        s.held[key] = +$(id).value; $(id).nextElementSibling.textContent = $(id).value + "°"; if (s.lesson !== 7) setLesson(7); poseFromSliders(); }));
      $("xr-hold-mat").addEventListener("change", () => { if (s.held) { s.held.use = $("xr-hold-mat").value; if (s.lesson !== 7) setLesson(7); } });
      $("xr-hold-rest").addEventListener("click", () => { if (!s.held) return; s.held.grab = null; s.held.turn = 0; s.held.tilt = 0; s.held.pose = s.held.rest.slice(); showHeld(""); });
    }
    document.querySelectorAll("button[data-lesson]").forEach(b => b.addEventListener("click", () => { setLesson(+b.dataset.lesson); $("xr-lessons").scrollIntoView({ block: "start" }); }));
    $("xr-fit").disabled = !(s.data && s.data.fit);
    $("xr-fit").addEventListener("click", () => { if (s.data && s.data.fit) setMat(s.data.fit); });
    $("xr-file").addEventListener("change", async e => { const f = e.target.files[0]; if (!f) return;
      if (/\.json$/i.test(f.name)) {                          // a fit: the eleventh ball, and the material on the sample
        try { const fit = parseFit(await f.text()); if (s.data) s.data.fit = fit; $("xr-fit").disabled = !s.data;
          if (matBox && window.OG_MATERIALS) { setFit(fitEntry(fit, f.name, false)); buildMats(); s.play = false; $("xr-play").checked = false; setLesson(5); pickMat(G.length - 1); }
          else setMat(fit);
          status("Loaded " + f.name + ": your fit is the last ball in the gallery."); }
        catch (err) { status("Could not read " + f.name + ": " + err.message + "."); }
        e.target.value = ""; return; }
      try { const rows = parseCurve(await f.text()); if (!rows.length) throw new Error("no rows");
        s.data = { rows, label: "Loaded " + f.name + " (" + rows.length + " rows)", fit: null }; $("xr-fit").disabled = true; status("Loaded " + f.name + ".");
        if (matBox && fitBall) { setFit(null); buildMats(); if (s.lesson === 5) pickMat(s.gallery || 0); else showMat(); } }   // the old run's fit goes with it
      catch (err) { status("Could not read " + f.name + ": " + err.message + ". Expected a run's curve.csv."); } });
    let drag = null; const fingers = new Map();              // one pointer orbits; two zoom (a phone has no wheel)
    canvas.addEventListener("pointerdown", e => { fingers.set(e.pointerId, [e.clientX, e.clientY]); drag = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener("pointermove", e => {
      if (!fingers.has(e.pointerId)) return;
      const prev = fingers.get(e.pointerId); fingers.set(e.pointerId, [e.clientX, e.clientY]);
      if (fingers.size === 2) { const other = [...fingers.entries()].find(([k]) => k !== e.pointerId)[1];
        s.view.zoom = pinchZoom(s.view.zoom, Math.hypot(prev[0] - other[0], prev[1] - other[1]), Math.hypot(e.clientX - other[0], e.clientY - other[1])); return; }
      if (!drag) return; s.view.yaw -= (e.clientX - drag[0]) * 0.4; s.view.pitch = Math.max(-5, Math.min(85, s.view.pitch + (e.clientY - drag[1]) * 0.3)); drag = [e.clientX, e.clientY]; });
    const lift = e => { fingers.delete(e.pointerId); drag = fingers.size === 1 ? [...fingers.values()][0].slice() : null; };
    canvas.addEventListener("pointerup", lift); canvas.addEventListener("pointercancel", lift);
    canvas.addEventListener("wheel", e => { e.preventDefault(); s.view.zoom = Math.max(0.4, Math.min(2.5, s.view.zoom * (e.deltaY > 0 ? 1.08 : 0.93))); }, { passive: false });
    canvas.addEventListener("keydown", e => { const k = e.key;
      if (k === "ArrowLeft") s.view.yaw += 6; else if (k === "ArrowRight") s.view.yaw -= 6; else if (k === "ArrowUp") s.view.pitch = Math.min(85, s.view.pitch + 4);
      else if (k === "ArrowDown") s.view.pitch = Math.max(-5, s.view.pitch - 4); else if (k === "+" || k === "=") s.view.zoom = Math.max(0.4, s.view.zoom * 0.93);
      else if (k === "-") s.view.zoom = Math.min(2.5, s.view.zoom * 1.08); else return; e.preventDefault(); });
    setLesson(0); syncSliders();

    /* ----- headset sessions ----- */
    function pointer(frame, src, ref) {                      // fingertip if the headset tracks hands, else the controller grip
      if (src.hand && frame.getJointPose) { const j = src.hand.get("index-finger-tip"), p = j && frame.getJointPose(j, ref); if (p) return [p.transform.position.x, p.transform.position.y, p.transform.position.z]; }
      const sp = src.gripSpace || src.targetRaySpace, p = sp && frame.getPose(sp, ref);
      return p ? [p.transform.position.x, p.transform.position.y, p.transform.position.z] : null;
    }
    async function enter(mode) {
      let session;
      try { session = await navigator.xr.requestSession(mode, { optionalFeatures: ["local-floor", "hand-tracking", "light-estimation"] }); }
      catch (e) { status("The headset refused the " + mode + " session: " + e.message); return; }
      let ref, floor = true;
      try {
        await gl.makeXRCompatible();
        session.updateRenderState({ baseLayer: new XRWebGLLayer(session, gl) });
        try { ref = await session.requestReferenceSpace("local-floor"); } catch (e) { ref = await session.requestReferenceSpace("local"); floor = false; }
      } catch (e) { status("The headset session could not be set up: " + e.message); session.end(); return; }
      const front = [0, floor ? 0.75 : -0.45, -0.75];        // no alignment: the zero point 0.75 m ahead, at bench height
      s.placement = place(R, front, add(front, [0.35, 0, 0]));
      s.align = mode === "immersive-ar" && $("xr-align").checked ? { pts: [], src: null } : null;
      s.xr = session; s.play = !REDUCE.matches; setLesson(0);   /* reduced motion: a still scene; pinch still steps the lessons */
      const log = { mode, reduced_motion: REDUCE.matches, started: new Date().toISOString(), user_agent: navigator.userAgent, reference_space: floor ? "local-floor" : "local",
                    views: 0, framebuffer: null, alignment: null, occlusion: mode === "immersive-ar" && s.occlude, lessons_seen: [], dts: [] };
      let last = 0, t0 = 0, pending = null;
      let hold = null, probe = null;                        // lesson 8: the hand that is pinching, and the room's light (AR)
      session.addEventListener("select", ev => { if (!(hold && hold.has)) pending = ev.inputSource; });      // a carry is not a "next lesson"
      session.addEventListener("selectstart", ev => { if (s.lesson === 7 && s.held && !s.align) hold = { src: ev.inputSource, tried: false, has: false }; });
      session.addEventListener("selectend", ev => { if (hold && hold.src === ev.inputSource) { release(s); hold = null; } });
      s.room = null;
      if (mode === "immersive-ar" && session.requestLightProbe) session.requestLightProbe().then(p => { probe = p; }).catch(() => {});
      session.addEventListener("end", () => {
        s.xr = null; s.play = $("xr-play").checked; const dts = log.dts; delete log.dts;
        log.ended = new Date().toISOString(); log.frame_times = summary(dts); s.logs.push(log);
        $("xr-log").textContent = JSON.stringify(log, null, 1); $("xr-save").disabled = false;
        status("Session ended: " + log.frame_times.frames + " frames, " + (log.frame_times.fps || 0) + " frames per second."); requestAnimationFrame(pageFrame);
      });
      session.requestAnimationFrame(function tick(t, frame) {
        if (s.xr !== session) return;
        session.requestAnimationFrame(tick);
        if (!t0) t0 = t; if (last) { if (log.dts.length < 60000) log.dts.push(t - last); } last = t;
        const pose = frame.getViewerPose(ref); if (!pose) return;
        if (probe && frame.getLightEstimate) { s.room = roomLight(frame.getLightEstimate(probe), s.placement.matrix); if (s.room) log.light_estimation = true; }
        if (hold && s.held) {                                // lesson 8: take the object on the first frame of the pinch, then carry it
          const sp = hold.src.gripSpace || hold.src.targetRaySpace, hp = sp && frame.getPose(sp, ref);
          if (hp) { const hm = handInMachine(s.placement.matrix, hp.transform.matrix);
            if (!hold.tried) { hold.tried = true; hold.has = grab(s, hm, 150); if (hold.has) log.carries = (log.carries || 0) + 1; } else if (hold.has) carry(s, hm); } }
        if (pending) {                                       // a pinch or trigger: align first, then step through the lessons
          const p = pointer(frame, pending, ref);
          if (s.align && p && s.align.check) {              // third pinch: the real deck corner, where the marker is drawn
            const e = registrationError(R, s.placement, p);
            log.alignment.check = { point: "deck corner, far from the camera", point_mm: e.point_mm, error_mm: +e.error_mm.toFixed(1), lever_mm: +e.lever_mm.toFixed(0), heading_deg: +e.heading_deg.toFixed(2) };
            s.align = null; }
          else if (s.align && p) { s.align.pts.push(p);
            if (s.align.pts.length === 2) { s.placement = place(R, s.align.pts[0], s.align.pts[1]);
              log.alignment = { method: "two points: zero point, camera lens", residual_mm: +s.placement.residual_mm.toFixed(1), yaw_deg: +s.placement.yaw_deg.toFixed(1) };
              s.align = $("xr-check") && $("xr-check").checked ? { check: true } : null; } }
          else if (!s.align) {                               // lesson 7: a pinch at the model changes that part; anywhere else, the next lesson
            const part = s.lesson === 6 && p && s.prop ? touchProp(s, propSpot(R), toMachine(s.placement.matrix, p)) : null;
            if (part) log.model_touches = (log.model_touches || 0) + 1; else setLesson(s.lesson + 1); }
          pending = null;
        }
        s.clock = (t - t0) / 1000; if (s.play) animate(R, s, s.clock);
        if (!log.lessons_seen.includes(LESSONS[s.lesson].id)) log.lessons_seen.push(LESSONS[s.lesson].id);
        const layer = session.renderState.baseLayer;
        gl.bindFramebuffer(gl.FRAMEBUFFER, layer.framebuffer);
        gl.clearColor(0, 0, 0, mode === "immersive-ar" ? 0 : 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        log.views = pose.views.length; log.framebuffer = [layer.framebufferWidth, layer.framebufferHeight];
        const sc = prepare();
        for (const view of pose.views) {
          const vp = layer.getViewport(view); gl.viewport(vp.x, vp.y, vp.width, vp.height);
          draw(mul(Array.from(view.projectionMatrix), mul(Array.from(view.transform.inverse.matrix), s.placement.matrix)), mode, sc);
        }
      });
      status(mode === "immersive-ar" && s.align ? "In the headset: pinch at the sample centre, then at the camera lens" + ($("xr-check") && $("xr-check").checked ? ", then at the real deck corner where the red marker stands." : ".") : "In the headset: pinch or pull the trigger for the next lesson.");
    }
    async function offer(mode, btn, note) {
      const ok = navigator.xr && await navigator.xr.isSessionSupported(mode).catch(() => false);
      btn.disabled = !ok; note.textContent = ok ? "available on this device" : "not offered by this browser";
      if (ok) btn.addEventListener("click", () => { if (s.xr) s.xr.end(); else enter(mode); });
    }
    await offer("immersive-ar", $("xr-ar"), $("xr-ar-note")); await offer("immersive-vr", $("xr-vr"), $("xr-vr-note"));
    $("xr-rec").addEventListener("click", () => {          // no headset needed: record the page view for 10 s
      if (rec || s.xr) return;
      rec = { t0: performance.now(), ms: 10000, last: 0, log: { mode: "page", started: new Date().toISOString(), user_agent: navigator.userAgent,
              reference_space: null, views: 1, framebuffer: null, alignment: null, occlusion: false, lessons_seen: [], dts: [] } };
      s.play = true; $("xr-rec").disabled = true; status("Recording the page view for 10 seconds…");
    });
    /* quiz: eight questions, graded here, the result added to the session log */
    const esc = v => String(v).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    const Q = quiz(R), form = $("xr-quiz");
    if (form) {
      form.querySelector("#xr-quiz-list").innerHTML = Q.map((x, i) => `<fieldset class="xr-q" id="xr-q-${i}"><legend>${i + 1}. ${esc(x.q)}</legend>` +
        x.options.map((o, j) => `<label class="check"><input type="radio" name="q${i}" value="${j}"> ${esc(o)}</label>`).join("") + `<p class="xr-why" id="xr-why-${i}" hidden></p></fieldset>`).join("");
      const t0 = performance.now();
      form.addEventListener("submit", e => { e.preventDefault();
        const picked = Q.map((x, i) => { const c = form.querySelector(`input[name=q${i}]:checked`); return c ? +c.value : null; });
        const missing = picked.findIndex(v => v === null);
        if (missing >= 0) { $("xr-quiz-out").textContent = `Question ${missing + 1} has no answer yet.`; form.querySelector(`#xr-q-${missing} input`).focus(); return; }
        let score = 0;
        Q.forEach((x, i) => { const ok = picked[i] === x.answer; if (ok) score++; const w = $("xr-why-" + i);
          w.hidden = false; w.className = "xr-why " + (ok ? "ok" : "bad"); w.textContent = (ok ? "Right. " : "Not this one. The answer is: " + x.options[x.answer] + ". ") + x.why; });
        const entry = { mode: "quiz", started: new Date().toISOString(), seconds: Math.round((performance.now() - t0) / 1000), score, of: Q.length,
          answers: Q.map((x, i) => ({ id: x.id, lesson: x.lesson, correct: picked[i] === x.answer })), lessons_seen_before: s.logs.flatMap(l => l.lessons_seen || []).filter((v, i, a) => a.indexOf(v) === i) };
        s.logs.push(entry); $("xr-log").textContent = JSON.stringify(entry, null, 1); $("xr-save").disabled = false;
        $("xr-quiz-out").textContent = `${score} of ${Q.length} right. The result is in the session log; download it with the log button.`;
      });
    }
    $("xr-save").addEventListener("click", () => { const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([JSON.stringify(s.logs, null, 1)], { type: "application/json" })); a.download = "opengonio-xr-log.json"; a.click(); URL.revokeObjectURL(a.href); });
    status(navigator.xr ? "Ready. Headset buttons are enabled where the browser offers them." : "Ready. This browser has no WebXR: the page view works; open the page in a headset browser for AR or VR.");
    requestAnimationFrame(pageFrame);
  }

  window.XRTrain = { LESSONS, brdf, frame, optics, place, checkPoint, registrationError, summary, quiz, pinchZoom, dataPoints, parseCurve, scene, animate, start,
                     gallerySpots, useMaterial, ballDirect, eyeOf, mat: { mul, persp, lookAt }, gallery, setFit, srgb, snippets, parseFit, fitEntry,
                     propSpot, useProp, pickPart, touchProp, toMachine,
                     invAffine, handInMachine, grab, carry, release, roomLight, restPose };
  if (typeof document !== "undefined" && document.getElementById("xr-gl")) start().catch(e => { const n = document.getElementById("xr-status"); if (n) n.textContent = "Could not start: " + e.message; });
})();
