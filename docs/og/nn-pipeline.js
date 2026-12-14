/* pipeline.html: one row of a run followed through the whole model. Angles -> the chosen encoding -> five small
   networks (forward, backward, training) -> the logarithm undone -> a reflectance, then every later stage of the
   cascade up to the passport. Same equations and settings as software/src/opengonio/passport (ensemble.py,
   features.py, planner.py); the tests feed these weights to the Python package and compare. The random draws differ
   from numpy's, so the trained weights are this page's own. OGPIPE.build() and OGPIPE.html() need no page.
   SPDX-License-Identifier: GPL-3.0-or-later */
(function (root) {
  "use strict";
  const N = root.OGNN, D = root.OGDERIVE, PI = Math.PI, DEG = 180 / PI, RAD = PI / 180;
  const SEEDS = [511, 512, 513, 514, 515], HIDDEN = [8, 6], RATE = 0.05, EPOCHS = 400, PATIENCE = 40, BATCH = 8;      // ensemble.py
  const LEVELS = ["flat", "eggshell", "satin", "semi-gloss", "gloss", "mirror"], BOUNDS = [0.014, 0.026, 0.11, 0.374, 0.575];   // features.py
  const RANGE_DEG = 75, CUTS_DEG = [15, 30, 45], NEAR_BOUND = 0.2, STANDS_OUT = 1.25, NEAR_DEG = 5, NEAR_ROWS = 8;
  const HIGHLIGHT = 1.0, HIGHLIGHT_DEG = 15.0;                                                                             // planner.py
  const ADJECTIVE = { flat: "flat", eggshell: "eggshell", satin: "satin", "semi-gloss": "semi-gloss", gloss: "glossy", mirror: "mirror-like" };
  const ENCODINGS = [
    { id: "halfdiff", name: "Half and difference angles", project: true, inputs: ["θh", "θd", "φd"],
      say: "The project's encoding. The highlight of every surface sits at θh = 0, whatever the lamp angle, so the network has one place to learn it." },
    { id: "machine", name: "Angles as the machine sets them", project: false, inputs: ["θi", "θo", "Δφ"],
      say: "No change of variables. The highlight then lies along a line (θo = θi, Δφ = 180°) the network has to find by itself." },
    { id: "halfdiff_cs", name: "Half and difference angles, φd as cosine and sine", project: false, inputs: ["θh", "θd", "cos 2φd", "sin 2φd"],
      say: "φd repeats after 180°. Written as cos 2φd and sin 2φd, 0° and 180° become the same input instead of the two ends of a scale." },
  ];
  const clamp = v => Math.min(1, Math.max(-1, v));
  const vec = (t, p) => [Math.sin(t) * Math.cos(p), Math.sin(t) * Math.sin(p), Math.cos(t)];
  const ang = v => [Math.acos(clamp(v[2])), Math.atan2(v[1], v[0])];
  const mean = a => a.reduce((s, v) => s + v, 0) / a.length;
  const std = a => { const m = mean(a); return Math.sqrt(mean(a.map(v => (v - m) * (v - m)))); };

  /* ---- stage 0: encodings ------------------------------------------------------------------------------ */
  function hdSteps(r) {                                       // halfdiff.py encode(), with every intermediate value kept
    const wi = vec(r.ti, r.pi), wo = vec(r.to, r.po), sum = [0, 1, 2].map(k => wi[k] + wo[k]), len = Math.hypot(sum[0], sum[1], sum[2]);
    const h = sum.map(v => v / len), th = Math.acos(clamp(h[2])), ph = Math.atan2(h[1], h[0]);
    let c = Math.cos(-ph), s = Math.sin(-ph);
    const x = c * wi[0] - s * wi[1], y = s * wi[0] + c * wi[1], z = wi[2];
    c = Math.cos(-th); s = Math.sin(-th);
    const d = [c * x + s * z, y, -s * x + c * z];
    let pd = Math.atan2(d[1], d[0]);
    if (pd < 0) pd += PI;
    return { wi: wi, wo: wo, sum: sum, len: len, h: h, th: th, ph: ph, d: d, td: Math.acos(clamp(d[2])), pd: pd % PI };
  }
  function encode(id, r) {
    if (id === "machine") return [r.ti, r.to, Math.abs(((r.po - r.pi + PI) % (2 * PI) + 2 * PI) % (2 * PI) - PI)];
    const s = hdSteps(r);
    return id === "halfdiff_cs" ? [s.th, s.td, Math.cos(2 * s.pd), Math.sin(2 * s.pd)] : [s.th, s.td, s.pd];
  }
  function decode(th, td, pd) {                               // halfdiff.py decode(): one lamp and camera direction for the three angles
    const d = vec(td, pd), c = Math.cos(th), s = Math.sin(th);
    const wi = [c * d[0] + s * d[2], d[1], -s * d[0] + c * d[2]], h = [s, 0, c], dot = 2 * (wi[0] * h[0] + wi[1] * h[1] + wi[2] * h[2]);
    return { wi: wi, wo: [0, 1, 2].map(k => dot * h[k] - wi[k]) };
  }
  function workingScale(values) {                             // ensemble.py working_scale(): the middle value goes to 0.2
    const v = values.filter(x => x > 0).sort((a, b) => a - b);
    if (!v.length) return 1;
    return 0.2 / (v.length % 2 ? v[(v.length - 1) / 2] : (v[v.length / 2 - 1] + v[v.length / 2]) / 2);
  }

  /* ---- stage 1: five networks -------------------------------------------------------------------------- */
  function fitOne(seed, X, U) {
    const rnd = N.rng(seed), n = X.length, draw = X.map(() => Math.floor(rnd() * n)), inDraw = new Set(draw);
    let out = X.map((_, i) => i).filter(i => !inDraw.has(i));
    if (out.length < 4) out = draw;
    const k = X[0].length, inMean = [], inStd = [];
    for (let j = 0; j < k; j++) { const c = draw.map(i => X[i][j]); inMean.push(mean(c)); inStd.push(Math.max(std(c), 1e-6)); }
    const tc = draw.map(i => U[i]), tMean = mean(tc), tStd = Math.max(std(tc), 1e-6);
    const z = i => X[i].map((v, j) => (v - inMean[j]) / inStd[j]), t = i => [(U[i] - tMean) / tStd];
    const Xd = draw.map(z), Td = draw.map(t), Xo = out.map(z), To = out.map(t);
    let W = N.init([k].concat(HIDDEN, [1]), "tanh", seed), best = W, bestError = Infinity, bestEpoch = 0, since = 0, stopped = "epochs";
    const log = { training: [], validation: [] };
    for (let e = 1; e <= EPOCHS; e++) {
      const r = N.trainEpoch(W, Xd, Td, RATE, BATCH, "tanh", rnd);
      W = r.weights;
      const v = N.meanError(W, Xo, To, "tanh");
      log.training.push(r.error); log.validation.push(v);
      if (v < bestError) { bestError = v; best = W; bestEpoch = e; since = 0; } else if (++since >= PATIENCE) { stopped = "patience"; break; }
    }
    return { seed: seed, W: best, inMean: inMean, inStd: inStd, tMean: tMean, tStd: tStd, log: log, bestEpoch: bestEpoch, bestError: bestError,
             stopped: stopped, drawn: inDraw.size, out: out, first: { z: Xd[0], t: Td[0], row: draw[0] } };
  }
  function predictor(id, nets) {                              // Ensemble.predict(): mean and spread of log(1 + s f)
    return r => {
      const x = encode(id, r), u = nets.map(n => N.forward(n.W, x.map((v, j) => (v - n.inMean[j]) / n.inStd[j]), "tanh").y[0] * n.tStd + n.tMean);
      return { mean: mean(u), spread: std(u), u: u };
    };
  }

  /* ---- stages 2 to 4: fixed formulas (features.py, planner.py) ----------------------------------------- */
  function percentile(sorted, q) { const p = (sorted.length - 1) * q, lo = Math.floor(p); return sorted[lo] + (sorted[Math.min(lo + 1, sorted.length - 1)] - sorted[lo]) * (p - lo); }
  function finish(share) {
    let level = 0;
    while (level < BOUNDS.length && BOUNDS[level] <= share) level++;
    const gaps = BOUNDS.map(b => Math.abs(share / b - 1));
    let k = 0;
    gaps.forEach((g, i) => { if (g < gaps[k]) k = i; });
    return { class: LEVELS[level], level: level, near: gaps[k] <= NEAR_BOUND && (level === k || level === k + 1) ? LEVELS[level === k ? k + 1 : k] : null, bound: BOUNDS[k] };
  }
  function row4(wi, wo) { const a = ang(wi), b = ang(wo); return { ti: a[0], pi: a[1], to: b[0], po: b[1] }; }
  function halfWidth(reflect) {
    const got = [];
    CUTS_DEG.forEach(cut => {
      const count = Math.ceil((RANGE_DEG - cut + 0.05) / 0.1 - 1e-9), th = [], v = [];
      for (let i = 0; i < count; i++) { const dd = decode(i * 0.1 * RAD, cut * RAD, PI / 2); th.push(i * 0.1 * RAD); v.push(reflect(row4(dd.wi, dd.wo))); }
      const floor = Math.min.apply(null, v);
      if (v[0] < STANDS_OUT * floor) return;
      const half = floor + (v[0] - floor) / 2, k = v.findIndex(x => x <= half);
      got.push({ cut: cut, floor: floor, top: v[0], half: half, width: th[k - 1] + (v[k - 1] - half) / Math.max(v[k - 1] - v[k], 1e-12) * (th[k] - th[k - 1]) });
    });
    if (!got.length) return { width: null, cuts: got };
    const w = got.map(g => g.width).sort((a, b) => a - b), med = w.length % 2 ? w[(w.length - 1) / 2] : (w[w.length / 2 - 1] + w[w.length / 2]) / 2;
    return { width: Math.round(med * DEG * 100) / 100, cuts: got };
  }
  function summary(predict, scale, rows) {
    const n = 32, v = [], td = [], spreads = [];
    for (let a = 0; a < n; a++) for (let b = 0; b < n; b++) for (let c = 0; c < n; c++) {
      const i = (a + 0.5) / n, j = (b + 0.5) / n, k = (c + 0.5) / n, dd = decode(i * i * PI / 2, j * PI / 2, k * PI);
      if (!(dd.wi[2] > 0.02 && dd.wo[2] > 0.02)) continue;
      const r = row4(dd.wi, dd.wo);
      if (r.ti > RANGE_DEG * RAD || r.to > RANGE_DEG * RAD) continue;
      const p = predict(r);
      v.push(Math.max(Math.expm1(p.mean), 0) / scale); td.push(j * PI / 2); spreads.push(p.spread);
    }
    const sorted = v.slice().sort((x, y) => x - y), p90 = percentile(sorted, 0.9), p99 = percentile(sorted, 0.99), total = Math.max(sorted.reduce((s, x) => s + x, 0), 1e-12);
    const k = Math.max(1, Math.floor(v.length / 100)), top1 = sorted.slice(-k).reduce((s, x) => s + x, 0) / total;
    const lobes = { diffuse: 0, transition: 0, specular: 0 };
    v.forEach(x => { lobes[x < p90 ? "diffuse" : x >= p99 ? "specular" : "transition"] += x / total; });
    const hw = halfWidth(r => Math.max(Math.expm1(predict(r).mean), 0) / scale), ths = rows.map(r => hdSteps(r).th * DEG);
    const near = ths.filter(t => t < NEAR_DEG).length, off = ths.filter(t => t > 0.25), first = off.length ? Math.min.apply(null, off) : null;
    return { directions: v.length, top1: top1, brightest: k, p90: p90, p99: p99, peak: sorted[sorted.length - 1], lobes: lobes, finish: finish(top1), width: hw.width, cuts: hw.cuts,
             resolved: hw.width === null ? null : near >= NEAR_ROWS && first !== null && first <= hw.width / 2, nearRows: near, firstOff: first, meanSpread: mean(spreads) };
  }
  function plan(predict, rows) {                              // next_directions(): the score only, on a small example pool
    const pool = [];
    [15, 30, 45, 60].forEach(ti => [0, 15, 30, 45, 60, 75].forEach(to => [180, 135, 90].forEach(po => pool.push({ ti: ti * RAD, pi: 0, to: to * RAD, po: po * RAD }))));
    return pool.map(r => { const p = predict(r), th = hdSteps(r).th; return { row: r, th: th, spread: p.spread, boost: 1 + HIGHLIGHT * Math.exp(-Math.pow(th * DEG / HIGHLIGHT_DEG, 2)) }; })
      .map(c => Object.assign(c, { score: c.spread * c.boost })).sort((a, b) => b.score - a.score);
  }

  /* ---- everything, once per encoding ------------------------------------------------------------------- */
  const cache = {};
  function build(o) {
    const enc = ENCODINGS.filter(e => e.id === (o && o.encoding))[0] || ENCODINGS[0];
    if (cache[enc.id]) return cache[enc.id];
    const rows = N.dataset(240, 7).raw, scale = workingScale(rows.map(r => r.f));
    const X = rows.map(r => encode(enc.id, r)), U = rows.map(r => Math.log1p(Math.max(r.f, 0) * scale));
    const nets = SEEDS.map(seed => fitOne(seed, X, U)), predict = predictor(enc.id, nets);
    const held = rows.map(() => 0), seen = rows.map(() => 0);
    nets.forEach(n => n.out.forEach(i => { held[i] += N.forward(n.W, X[i].map((v, j) => (v - n.inMean[j]) / n.inStd[j]), "tanh").y[0] * n.tStd + n.tMean; seen[i]++; }));
    const ok = rows.map((_, i) => i).filter(i => seen[i] > 0), truth = ok.map(i => U[i]), tm = mean(truth);
    const r2 = ok.length >= 4 ? 1 - ok.reduce((s, i) => s + Math.pow(held[i] / seen[i] - U[i], 2), 0) / Math.max(truth.reduce((s, t) => s + (t - tm) * (t - tm), 0), 1e-12) : null;
    const raw = rows[0], p = predict(raw), n0 = nets[0], x = X[0], z = x.map((v, j) => (v - n0.inMean[j]) / n0.inStd[j]), t = [(U[0] - n0.tMean) / n0.tStd];
    const f = N.forward(n0.W, z, "tanh"), b = N.backward(n0.W, f, t, "tanh");
    const sample = { raw: raw, steps: hdSteps(raw), x: x, z: z, u: U[0], t: t[0], f: f, b: b, after: N.step(n0.W, b.grads, RATE),
                     perNet: nets.map((n, i) => ({ seed: n.seed, y: (p.u[i] - n.tMean) / n.tStd, u: p.u[i] })), mean: p.mean, spread: p.spread,
                     reflectance: Math.max(Math.expm1(p.mean), 0) / scale };
    nets.forEach(n => { delete n.out; });
    return (cache[enc.id] = { encoding: enc.id, enc: enc, names: enc.inputs, scale: scale, rows: rows, median: 0.2 / scale, nets: nets, r2: r2, sample: sample,
                              features: summary(predict, scale, rows), plan: plan(predict, rows).slice(0, 5) });
  }
  function compare() { return ENCODINGS.map(e => { const m = build({ encoding: e.id }); return { id: e.id, name: e.name, r2: m.r2, top1: m.features.top1, finish: m.features.finish.class, sample: m.sample.reflectance, spread: m.features.meanSpread }; }); }

  /* ---- writing ------------------------------------------------------------------------------------------ */
  function html(m) {
    const w = D.write, n3 = w.n3, pn = w.pn, sym = w.sym, op = w.op, mat = w.mat, col = w.col, rowv = w.rowv, why = w.why, lines = w.lines, L = w.L, sub = w.sub, S = w.S;
    let count = 0;
    const eq = (...parts) => w.eq.apply(null, [++count].concat(parts)), last = () => "(" + count + ")";
    const deg = v => (v * DEG).toFixed(1) + "°", f4 = v => v.toFixed(4), s = m.sample, r = s.raw, n0 = m.nets[0], W = n0.W, Ly = s.f.layers, G = s.b.grads, Dl = s.b.deltas, F = m.features, k = m.names.length;
    const sec = (id, stage, title, body) => '<section class="pp-stage" id="' + id + '"><p class="pp-tag">' + stage + "</p><h2>" + title + "</h2>" + body + "</section>";
    const table = (head, rows, label) => '<div class="dv-table" role="region" aria-label="' + label + ' (scrolls sideways)" tabindex="0"><table class="pp-table"><thead><tr>' + head.map(h => "<th>" + h + "</th>").join("") +
      "</tr></thead><tbody>" + rows.map(c => "<tr>" + c.map((v, i) => (i ? "<td>" : "<th>") + v + (i ? "</td>" : "</th>")).join("") + "</tr>").join("") + "</tbody></table></div>";
    const v3 = a => "(" + a.map(n3).join(", ") + ")", h = [];

    /* the run */
    h.push(sec("p-data", "Input", "The run: rows of angles and a reflectance",
      '<p class="sub">Simulated surface (' + N.dataset(1, 7).surface.name + "), no measurement: 240 rows, half of them near the mirror direction. A row is what the machine records for one shot: " +
      "where the lamp was (θi from the surface normal, φi around it), where the camera was (θo, φo), and the reflectance f it worked out, per steradian. One row is followed down this page: <b>row 1</b>.</p>" +
      table(["Row", "θi", "φi", "θo", "φo", "f (1/sr)"], m.rows.slice(0, 5).map((q, i) => [i + 1, deg(q.ti), deg(q.pi), deg(q.to), deg(q.po), f4(q.f)]), "The first five rows of the run") +
      '<p class="nn-small">Rows 6 to 240 look the same. The model never sees a picture, only these five numbers per shot.</p>'));

    /* stage 0 */
    const st = s.steps, e = [];
    if (m.encoding === "machine") {
      e.push(eq(sym("x = (θi, θo, Δφ)"), op("with"), sym("Δφ = |φo − φi|, folded into 0° … 180°")), why("The turn between lamp and camera is all that matters for a surface that looks the same when turned. Row 1: Δφ = |" + deg(r.po) + " − " + deg(r.pi) + "| = " + deg(s.x[2]) + "."),
        eq(sym("x ="), col(s.x), op("radians, that is"), sym("(" + s.x.map(deg).join(", ") + ")")));
    } else {
      e.push(eq(sym("ω = (sin θ cos φ, sin θ sin φ, cos θ)")), why("An angle pair as an arrow of length 1. Lamp: " + sym("ωi = " + v3(st.wi)) + ". Camera: " + sym("ωo = " + v3(st.wo)) + "."),
        eq(sym("h = (ωi + ωo) / ‖ωi + ωo‖ ="), sym(v3(st.sum) + " / " + n3(st.len) + " = " + v3(st.h))), why("The half-way direction: the way a tiny mirror would have to face to send the lamp's light into the camera."),
        eq(sym("θh = arccos h<sub>z</sub> ="), sym("arccos " + n3(st.h[2]) + " = " + n3(st.th) + " = " + deg(st.th)), op("and"), sym("φh = atan2(h<sub>y</sub>, h<sub>x</sub>) = " + deg(st.ph))), why("How far that mirror is tipped from the surface. 0° is the mirror direction itself: the highlight of any surface is there."),
        eq(sym("d = R<sub>y</sub>(−θh) R<sub>z</sub>(−φh) ωi ="), sym(v3(st.d))), why("Turn everything so that h points straight up; d is where the lamp is then."),
        eq(sym("θd = arccos d<sub>z</sub> = " + deg(st.td)), op("and"), sym("φd = atan2(d<sub>y</sub>, d<sub>x</sub>) = " + deg(st.pd) + ", folded into 0° … 180°")), why("θd is half the angle between lamp and camera; φd is the lamp's turn around h. Exchanging lamp and camera changes φd by 180°, and nothing else, so it is folded."));
      if (m.encoding === "halfdiff_cs") e.push(eq(sym("x = (θh, θd, cos 2φd, sin 2φd) ="), col(s.x)), why("cos 2φd = " + n3(s.x[2]) + ", sin 2φd = " + n3(s.x[3]) + ". Both come back to the same values after 180°."));
      else e.push(eq(sym("x = (θh, θd, φd) ="), col(s.x), op("radians")));
    }
    h.push(sec("p-encode", "Stage 0 · Encode", "From four angles to the network's inputs: " + m.enc.name.toLowerCase(),
      '<p class="sub">' + m.enc.say + (m.enc.project ? "" : " <b>Not what the project uses</b>: the Python package encodes with half and difference angles. Shown so the choice can be compared.") + "</p>" + e.join("")));

    /* scale, logarithm, standardise */
    const nScale = count + 1, nLog = count + 2;
    h.push(sec("p-scale", "Stage 0 · Scale", "The logarithm, and numbers of a size a network can use",
      eq(sym("s = 0.2 / median(f) ="), sym("0.2 / " + f4(m.median) + " = " + n3(m.scale))) + why("The working scale. It brings the run's middle value to 0.2, so a run without a white reference (raw camera signal) is treated like a calibrated one.") +
      eq(sym("u = ln(1 + s · f) ="), sym("ln(1 + " + n3(m.scale) + " · " + f4(r.f) + ") = " + n3(s.u))) + why("A highlight can be a thousand times brighter than the rest. The logarithm squeezes that range so the network does not spend all its effort on a few bright rows. The 1 keeps a reflectance of 0 at u = 0.") +
      eq(sym("x′<sub>j</sub> = (x<sub>j</sub> − mean<sub>j</sub>) / spread<sub>j</sub> ="), col(s.x), op("−"), col(n0.inMean), op("÷"), col(n0.inStd), op("="), col(s.z)) +
      why("Each input minus its mean, divided by its spread (standard deviation), both taken from the rows network 1 trains on. All inputs then have about the same size.") +
      eq(sym("t = (u − mean<sub>u</sub>) / spread<sub>u</sub> ="), sym("(" + n3(s.u) + " − " + pn(n0.tMean) + ") / " + n3(n0.tStd) + " = <b>" + n3(s.t) + "</b>")) + why("The target gets the same treatment. This t is what network 1 should answer for row 1.")));

    /* forward */
    const sums = (Wm, xb, z, layer) => lines(Wm.map((row, j) => sym(sub("z", j + 1) + L(layer)) + " = " + row.map((v, i) => (i ? " + " : "") + pn(v) + " · " + (i ? pn(xb[i]) : "1")).join("") + " = <b>" + n3(z[j]) + "</b>"));
    h.push(sec("p-forward", "Stage 1 · Forward pass", "Through network 1: " + k + " inputs, 8 neurons, 6 neurons, 1 answer",
      '<p class="sub">Network 1 of five, with the weights it has after training (below). Row j of a weight matrix holds the weights into neuron j; the shaded column is the bias, which multiplies a constant 1. ' +
      'Where each equation comes from: <a href="derivation.html#general">the whole calculation on one page</a>.</p>' +
      eq(sym(S.z(1) + " = " + S.W(1) + " [1, x′]" + S.T + " ="), mat(W[0], true), op("·"), col(Ly[0].xb), op("="), col(Ly[0].z)) + sums(W[0], Ly[0].xb, Ly[0].z, 1) +
      eq(sym(S.a(1) + " = tanh(" + S.z(1) + ") ="), col(Ly[0].a)) + why("tanh squeezes each sum into −1 … 1. Without it, three layers would be no more than one matrix.") +
      eq(sym(S.z(2) + " = " + S.W(2) + " [1, " + S.a(1) + "]" + S.T + " ="), mat(W[1], true), op("·"), col(Ly[1].xb), op("="), col(Ly[1].z)) +
      eq(sym(S.a(2) + " = tanh(" + S.z(2) + ") ="), col(Ly[1].a)) +
      eq(sym("ŷ = " + S.W(3) + " [1, " + S.a(2) + "]" + S.T + " ="), mat(W[2], true), op("·"), col(Ly[2].xb), op("="), "<b>" + n3(s.f.y[0]) + "</b>") +
      why("The output neuron has no tanh: it must be able to give any number. Target for this row: " + n3(s.t) + ".")));

    /* backward */
    h.push(sec("p-backward", "Stage 1 · Backward pass", "How wrong, and which way each weight should move",
      eq(sym("E = ½ (ŷ − t)² ="), "½ · (" + n3(s.f.y[0]) + " − " + pn(s.t) + ")² = <b>" + n3(s.b.error) + "</b>") +
      eq(sym(S.d(3) + " = ŷ − t ="), "<b>" + n3(Dl[2][0]) + "</b>") + why("The error signal: how much E changes when the output changes.") +
      eq(sym(S.g(3) + " = " + S.d(3) + " [1, " + S.a(2) + "]" + S.T + " ="), mat(G[2], true)) +
      eq(sym(S.d(2) + " = ( " + S.Wb(3) + S.T + " " + S.d(3) + " ) ⊙ (1 − " + S.a(2) + "²) ="), col(Dl[1])) + why("The signal carried back through the weights, times the slope of tanh at each neuron (1 − a²).") +
      eq(sym(S.g(2) + " = " + S.d(2) + " [1, " + S.a(1) + "]" + S.T + " ="), mat(G[1], true)) +
      eq(sym(S.d(1) + " = ( " + S.Wb(2) + S.T + " " + S.d(2) + " ) ⊙ (1 − " + S.a(1) + "²) ="), col(Dl[0])) +
      eq(sym(S.g(1) + " = " + S.d(1) + " [1, x′]" + S.T + " ="), mat(G[0], true)) +
      eq(sym(S.W("k") + " ← " + S.W("k") + " − η " + S.g("k")), op("with η = " + RATE)) +
      why("One step with this row alone would change, for example, the first weight of " + sym(S.W(1)) + " from " + n3(W[0][0][1]) + " to " + n3(s.after[0][0][1]) + ". These weights are already trained, so the gradients are small.")));

    /* training */
    const lg = n0.log, pick = [1, 2, 5, 10, 20, 50, 100, 200, 400].filter(x => x <= lg.validation.length);
    if (pick.indexOf(n0.bestEpoch) < 0) pick.push(n0.bestEpoch);
    if (pick.indexOf(lg.validation.length) < 0) pick.push(lg.validation.length);
    pick.sort((a, b) => a - b);
    h.push(sec("p-train", "Stage 1 · Training", "The same two passes, thousands of times",
      '<p class="sub">Network 1 draws 240 rows from the run with replacement (a bootstrap): ' + n0.drawn + " different rows land in its training set, the other " + (240 - n0.drawn) + " are kept to judge it. Batches of " + BATCH + " rows; an epoch is one pass through the training set.</p>" +
      eq(sym("∂E/∂W = (1/" + BATCH + ") Σ<sub>rows of the batch</sub> ∂E<sub>r</sub>/∂W")) + why("Stochastic gradient descent: the average gradient of " + BATCH + " rows, then one step " + "(" + (count - 1) + "). 240 rows give 30 steps per epoch.") +
      eq(sym("V = mean over the kept rows of ½ (ŷ − t)²")) + why("After every epoch: the error on rows the network did not train on.") +
      eq(sym("keep W of the epoch with the lowest V; stop after " + PATIENCE + " epochs without a new lowest, or after " + EPOCHS)) +
      table(["Epoch", "Error on training rows", "Error on kept rows (V)", ""], pick.map(ep => [ep, n3(lg.training[ep - 1]), n3(lg.validation[ep - 1]), ep === n0.bestEpoch ? "lowest: these weights are kept" : ep === lg.validation.length ? "training stops" : ""]), "Training of network 1") +
      '<p class="nn-small">Stopped by ' + (n0.stopped === "patience" ? "no new lowest value for " + PATIENCE + " epochs" : "the limit of " + EPOCHS + " epochs") + ". The forward and backward pass above use the kept weights.</p>"));

    /* ensemble */
    h.push(sec("p-ensemble", "Stage 1 · Five networks", "Five answers to the same question",
      '<p class="sub">Four more networks are trained the same way, each on its own draw of rows and from its own start weights. Where they agree the model knows; where they differ it is guessing.</p>' +
      eq(sym("u<sub>k</sub> = ŷ<sub>k</sub> · spread<sub>u,k</sub> + mean<sub>u,k</sub>")) + why("Each network's answer taken back out of its own standardised scale, into ln(1 + s · f).") +
      table(["Network (seed)", "Kept epoch", "V at that epoch", "ŷ for row 1", "u for row 1"], m.nets.map((n, i) => [(i + 1) + " (" + n.seed + ")", n.bestEpoch, n3(n.bestError), n3(s.perNet[i].y), n3(s.perNet[i].u)]), "The five networks") +
      eq(sym("ū = (1/5) Σ u<sub>k</sub> ="), "(" + s.perNet.map(p => pn(p.u)).join(" + ") + ") / 5 = <b>" + n3(s.mean) + "</b>") +
      eq(sym("σ = √( (1/5) Σ (u<sub>k</sub> − ū)² ) ="), "<b>" + n3(s.spread) + "</b>") + why("The spread of the five: the model's uncertainty for this direction, in the logarithm's units.") +
      eq(sym("R² = 1 − Σ (ū<sub>kept</sub> − u)² / Σ (u − mean(u))² ="), "<b>" + n3(m.r2) + "</b>") +
      why("How well rows are predicted by the networks that did not train on them: 1 is perfect, 0 is no better than always answering the mean. The design's goal is 0.99: " + (m.r2 >= 0.99 ? "reached here, on a simulated surface without noise." : "not reached here.") + " The package's own small runs reach about 0.78.")));

    /* decode */
    h.push(sec("p-decode", "Stage 1 · Decode", "Out of the logarithm: a reflectance again",
      eq(sym("f̂ = max(e<sup>ū</sup> − 1, 0) / s ="), "(e<sup>" + n3(s.mean) + "</sup> − 1) / " + n3(m.scale) + " = " + n3(Math.expm1(s.mean)) + " / " + n3(m.scale) + " = <b>" + f4(s.reflectance) + "</b> per steradian") +
      why("Equations (" + nScale + ") and (" + nLog + ") undone in reverse order: the exponential undoes the logarithm, the division undoes the working scale. Nothing below zero is passed on.") +
      table(["", "Reflectance (1/sr)"], [["Row 1 as recorded", f4(r.f)], ["Row 1 from the five networks", f4(s.reflectance)], ["Ratio", n3(s.reflectance / r.f)]], "Row 1, recorded and modelled") +
      '<p class="nn-small">The model can now be asked for any direction, also ones that were never shot. Every later stage asks it, and only it.</p>'));

    /* planner */
    h.push(sec("p-planner", "Stage 2 · Next-view planner", "Where to shoot next",
      eq(sym("score = σ · (1 + " + HIGHLIGHT + " · e<sup>−(θh / " + HIGHLIGHT_DEG + "°)²</sup>)")) +
      why("Shoot where the five networks disagree most, counted up to double near the mirror direction, where a narrow highlight is easy to miss. The planner in the package also subtracts the motors' travel and halves the score next to a direction it has just picked.") +
      table(["Lamp θi", "Camera θo", "Turn Δφ", "θh", "σ", "Factor", "Score"], m.plan.map(c => [deg(c.row.ti), deg(c.row.to), deg(c.row.po), deg(c.th), n3(c.spread), n3(c.boost), n3(c.score)]), "The five best of an example pool") +
      '<p class="nn-small">Example pool of 72 directions in 15° steps; the machine\'s own pool has 7.5° steps. Simulated machine only so far.</p>'));

    /* lobes */
    h.push(sec("p-lobes", "Stage 3 · Lobes", "Which part of the light is highlight",
      '<p class="sub">The model is read on a fixed grid of 32 × 32 × 32 directions (θh, θd, φd), the same for every material; ' + F.directions + " of them lie within the machine's 75° and above the surface. That gives one f̂ per direction, by equations up to " + last() + ".</p>" +
      eq(sym("label = diffuse if f̂ &lt; P90; highlight if f̂ ≥ P99; else transition")) + why("P90 and P99 are the values below which 90 % and 99 % of the directions lie: here " + f4(F.p90) + " and " + f4(F.p99) + " per steradian.") +
      table(["Lobe", "Share of all light on the grid"], [["Diffuse", n3(F.lobes.diffuse)], ["Transition", n3(F.lobes.transition)], ["Highlight", n3(F.lobes.specular)]], "Lobe shares") +
      "<p><b>The classifier of this stage is not trained</b> (it needs the MERL database, which each user downloads). The rule above defines its labels and stands in for it. The network that will take its place ends in three outputs, one per lobe (a softmax output):</p>" +
      eq(sym("p<sub>c</sub> = e<sup>z<sub>c</sub></sup> / Σ<sub>j</sub> e<sup>z<sub>j</sub></sup>")) + why("Softmax: three numbers turned into three shares that add up to 1.") +
      eq(sym("E = − Σ<sub>c</sub> t<sub>c</sub> ln p<sub>c</sub>")) + why("Cross-entropy: t is 1 for the true lobe and 0 for the others, so E is −ln of the share given to the true one.") +
      eq(sym("δ = p − t")) + why("The error signal that starts the backward pass: the same form as ŷ − t above. Everything before the last layer is unchanged. No numbers here: an untrained network's answers would mean nothing.")));

    /* finish */
    const fin = F.finish, wide = F.cuts.map(c => (c.width * DEG).toFixed(2) + "° at θd = " + c.cut + "°").join(", ");
    h.push(sec("p-finish", "Stage 4 · Finish", "From flat to mirror",
      eq(sym("share = Σ f̂ over the brightest 1 % of directions / Σ f̂ over all ="), "<b>" + n3(F.top1) + "</b>") + why("The brightest 1 % are " + F.brightest + " of " + F.directions + " directions. Near 0 for chalk, near 1 for a mirror.") +
      eq(sym("level = number of bounds (" + BOUNDS.join(", ") + ") that share has reached ="), "<b>" + fin.level + ": " + fin.class + "</b>") +
      why("Levels: " + LEVELS.join(", ") + ". The bounds are design values, not tuned on measured samples." + (fin.near ? " The share is within " + NEAR_BOUND * 100 + " % of the bound " + fin.bound + ", so the passport adds: close to " + fin.near + "; another fit of the same run could give either." : "")) +
      eq(sym("width = θh at which f̂ has fallen half-way from its top to its floor")) +
      why(F.width === null ? "No highlight stands out of this model (under " + STANDS_OUT + " times the floor at the mirror direction), so no width." :
        "Read on three cuts through the highlight: " + wide + ". The middle one counts: " + F.width.toFixed(2) + "°. " + (F.resolved ? "The run has " + F.nearRows + " shots within " + NEAR_DEG + "° of the mirror direction and one inside half the width, so the width is given."
          : "Not given in the passport: the run has " + F.nearRows + " shots within " + NEAR_DEG + "° of the mirror direction and the nearest off it is at " + (F.firstOff === null ? "none" : F.firstOff.toFixed(2) + "°") + "; these shots cannot tell how wide the highlight is.")) +
      "<p><b>The material classifier of this stage is not trained</b> either. Finish comes from the rule above; whether the surface is a metal comes from stage 5; its substance (plastic, wood, …) stays empty.</p>"));

    /* parameters */
    h.push(sec("p-params", "Stage 5 · Parameters", "The numbers a renderer needs",
      '<p class="sub"><b>The parameter networks are not trained.</b> Today the package fits a surface model to the run instead (<code>opengonio fit</code>), the same model this page\'s simulated rows were made with:</p>' +
      eq(sym("f = (1 − m) (1 − F) · c / π + D · G · F / (4 cos θi cos θo)")) +
      why("A matte part (base colour c, spread evenly) plus a highlight. D says how many tiny mirrors face along h and depends on the roughness α; G is their shadowing; F is how much a surface reflects at that angle (F = F0 + (1 − F0)(1 − cos θd)⁵, F0 = 0.04 for a non-metal); m is 1 for a metal.") +
      eq(sym("D = α² / (π ((cos θh)² (α² − 1) + 1)²)"), op("with"), sym("α = roughness²")) +
      table(["Parameter", "Value these rows were made with"], [["Base colour c", N.dataset(1, 7).surface.base], ["Roughness", N.dataset(1, 7).surface.rough], ["Metallic m", N.dataset(1, 7).surface.metal]], "The simulated surface") +
      '<p class="nn-small">The fit itself runs in the Python package, not on this page, so no fitted values are shown here. Without a white reference no levels are given at all.</p>'));

    /* sentence + passport */
    const text = ADJECTIVE[fin.class] + " surface (colour not measured: one-channel camera; substance not classified)." + (fin.near ? " Finish close to " + fin.near + ": another fit of the same run could give either." : "");
    h.push(sec("p-sentence", "Stage 6 · Sentence", "Words from numbers",
      '<p class="sub">No network: fixed rules. The finish gives the adjective; a colour name needs colour rows (30 named colours, nearest in CIELAB); the substance needs stage 4.</p>' +
      '<p class="dv-check">' + text.charAt(0).toUpperCase() + text.slice(1) + "</p>"));
    h.push(sec("p-passport", "Stage 7 · Passport", "Everything this page computed, in one place",
      table(["Entry", "Value", "From"], [
        ["Encoding", m.enc.name, "stage 0" + (m.enc.project ? "" : " (the package always uses half and difference angles)")],
        ["Rows", m.rows.length + ", simulated", "the run"],
        ["Working scale s", n3(m.scale), "stage 0"],
        ["R² on kept rows (logarithm)", n3(m.r2), "stage 1"],
        ["Mean spread σ on the grid", n3(F.meanSpread), "stage 1"],
        ["Peak on the grid", f4(F.peak) + " per steradian", "stage 1"],
        ["Lobes: diffuse / transition / highlight", [F.lobes.diffuse, F.lobes.transition, F.lobes.specular].map(n3).join(" / "), "stage 3 rule"],
        ["Top-1 % share", n3(F.top1), "stage 4 rule"],
        ["Finish", fin.class + (fin.near ? " (close to " + fin.near + ")" : ""), "stage 4 rule"],
        ["Highlight width", F.width === null ? "none" : F.width.toFixed(2) + "°" + (F.resolved ? "" : " (not resolved: withheld)"), "stage 4 rule"],
        ["Roughness, metallic, base colour", "not on this page", "stage 5: <code>opengonio fit</code>"],
      ], "The passport's entries") +
      '<p class="nn-small">In the package: <code>opengonio passport make &lt;run&gt;</code> writes these into <code>passport.json</code> with a printable card. Its numbers will differ from this page\'s: the random draws differ, and so does every computer\'s rounding (wiki, Material passport, Limits).</p>'));
    return h.join("");
  }

  const api = { ENCODINGS: ENCODINGS, encode: encode, decode: decode, workingScale: workingScale, finish: finish, build: build, compare: compare, html: html };
  root.OGPIPE = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;

  /* ---- the page ------------------------------------------------------------------------------------------ */
  if (typeof document === "undefined" || !document.getElementById("pp-out")) return;
  const $ = id => document.getElementById(id);
  function draw() {
    const id = $("pp-encoding").value;
    $("pp-status").textContent = "Training five networks…";
    setTimeout(() => {
      const m = build({ encoding: id }), n3 = D.write.n3;
      $("pp-out").innerHTML = html(m);
      D.scrollers($("pp-out"));
      $("pp-status").textContent = m.enc.name + ": five networks trained in your browser, R² " + n3(m.r2) + " on rows they did not train on, finish " + m.features.finish.class + ".";
    }, 30);
  }
  function drawCompare() {
    const n3 = D.write.n3, rows = compare();
    $("pp-compare").innerHTML = '<table class="pp-table"><thead><tr><th>Encoding</th><th>R² on kept rows</th><th>Mean spread σ</th><th>Row 1, f̂ (1/sr)</th><th>Top-1 % share</th><th>Finish</th></tr></thead><tbody>' +
      rows.map(c => "<tr><th>" + c.name + (c.id === "halfdiff" ? " (the project's)" : "") + "</th><td>" + n3(c.r2) + "</td><td>" + n3(c.spread) + "</td><td>" + c.sample.toFixed(4) + "</td><td>" + n3(c.top1) + "</td><td>" + c.finish + "</td></tr>").join("") + "</tbody></table>";
    $("pp-compare-btn").hidden = true;
  }
  function start() {
    $("pp-encoding").innerHTML = ENCODINGS.map(e => '<option value="' + e.id + '">' + e.name + (e.project ? " (the project's)" : "") + "</option>").join("");
    $("pp-encoding").addEventListener("change", draw);
    $("pp-print").addEventListener("click", () => window.print());
    $("pp-compare-btn").addEventListener("click", () => { $("pp-compare-btn").textContent = "Training…"; setTimeout(drawCompare, 30); });
    draw();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})(typeof window !== "undefined" ? window : globalThis);
