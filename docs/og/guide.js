/* OGGUIDE: the guide's arithmetic, with nothing hidden and no library.
   1. A small network of any depth (input, hidden layers, output) with the activation function of your choice,
      its forward pass, its loss, its backward pass and one step of training: every intermediate kept, so a page
      can print the matrices. Used for the XOR problem and its relatives.
   2. The reader: the same network with a softmax output, trained to tell which passage of the project's own
      documentation a question is about. It quotes; it never writes sentences of its own.
   3. The agent: a fixed loop around the reader and two calculators, which records what was in its context and
      why it chose each step.
   Runs in the browser and in Node (the tests run this very file). */
(function (w) {
  "use strict";

  /* ---------- numbers ---------- */
  function rng(seed) { let s = seed >>> 0; return function () { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

  /* Activation functions: f(z), and f'(z) written with z and a = f(z). */
  const ACT = {
    tanh: { name: "tanh", formula: "tanh z", slope: "1 − a²", f: z => Math.tanh(z), d: (z, a) => 1 - a * a, init: "xavier",
      note: "Between −1 and 1, centred on 0. Slope falls toward 0 when |z| is large (it saturates)." },
    sigmoid: { name: "sigmoid", formula: "1 / (1 + e^(−z))", slope: "a (1 − a)", f: z => 1 / (1 + Math.exp(-z)), d: (z, a) => a * (1 - a), init: "xavier",
      note: "Between 0 and 1, not centred. Its slope is at most 0.25, so through several layers the gradient shrinks." },
    relu: { name: "ReLU", formula: "max(0, z)", slope: "1 if z > 0, else 0", f: z => (z > 0 ? z : 0), d: z => (z > 0 ? 1 : 0), init: "he",
      note: "Passes positive values unchanged, blocks the rest. A unit whose z is negative for every example learns nothing (a dead unit)." },
    leaky: { name: "leaky ReLU", formula: "z if z > 0, else 0.1 z", slope: "1 if z > 0, else 0.1", f: z => (z > 0 ? z : 0.1 * z), d: z => (z > 0 ? 1 : 0.1), init: "he",
      note: "As ReLU, but a small slope remains below 0, so no unit dies." },
    softplus: { name: "softplus", formula: "ln(1 + e^z)", slope: "1 / (1 + e^(−z))", f: z => (z > 30 ? z : Math.log(1 + Math.exp(z))), d: z => 1 / (1 + Math.exp(-z)), init: "he",
      note: "A smooth ReLU: never exactly 0, slope between 0 and 1." },
    linear: { name: "none (linear)", formula: "z", slope: "1", f: z => z, d: () => 1, init: "xavier",
      note: "No bend at all. Any number of such layers is one matrix: it cannot solve XOR, which is why activations exist." },
  };

  /* A network: sizes [n0, n1, ..., nL]; W[l] has sizes[l+1] rows and sizes[l] columns, stored row after row. */
  function make(sizes, act, out, seed) {
    const r = rng(seed == null ? 1 : seed), W = [], b = [];
    for (let l = 0; l < sizes.length - 1; l++) {
      const nin = sizes[l], nout = sizes[l + 1], last = l === sizes.length - 2;
      const lim = (!last && ACT[act].init === "he") ? Math.sqrt(6 / nin) : Math.sqrt(6 / (nin + nout));   // He or Xavier, uniform
      const m = new Float64Array(nin * nout); for (let i = 0; i < m.length; i++) m[i] = (2 * r() - 1) * lim;
      W.push(m); b.push(new Float64Array(nout));
    }
    return { sizes: sizes.slice(), act, out, W, b };
  }

  /* Forward. x is a plain array, or a sparse list of [index, value] pairs (the reader's word vector). */
  function forward(net, x) {
    const L = net.sizes.length - 1, a = [x], z = [null], f = ACT[net.act].f;
    for (let l = 0; l < L; l++) {
      const nin = net.sizes[l], nout = net.sizes[l + 1], Wl = net.W[l], zl = new Float64Array(nout), prev = a[l];
      for (let i = 0; i < nout; i++) zl[i] = net.b[l][i];
      if (l === 0 && prev.length && Array.isArray(prev[0])) { for (const [j, v] of prev) for (let i = 0; i < nout; i++) zl[i] += Wl[i * nin + j] * v; }
      else for (let i = 0; i < nout; i++) { let s = 0; const o = i * nin; for (let j = 0; j < nin; j++) s += Wl[o + j] * prev[j]; zl[i] += s; }
      let al;
      if (l < L - 1) { al = new Float64Array(nout); for (let i = 0; i < nout; i++) al[i] = f(zl[i]); }
      else if (net.out === "sigmoid") { al = new Float64Array(nout); for (let i = 0; i < nout; i++) al[i] = 1 / (1 + Math.exp(-zl[i])); }
      else if (net.out === "softmax") { let m = -Infinity; for (let i = 0; i < nout; i++) if (zl[i] > m) m = zl[i];
        let s = 0; for (let i = 0; i < nout; i++) s += Math.exp(zl[i] - m); const lse = m + Math.log(s);
        al = new Float64Array(nout); for (let i = 0; i < nout; i++) al[i] = zl[i] - lse; }              // log-probabilities: the log-based output
      else al = Float64Array.from(zl);
      z.push(zl); a.push(al);
    }
    return { a, z };
  }

  /* Loss of one example. sigmoid: cross-entropy with y in {0, 1}; softmax: −log p of class y; linear: half the squared error. */
  function loss(net, pass, y) {
    const o = pass.a[pass.a.length - 1];
    if (net.out === "softmax") return -o[y];
    let s = 0;
    for (let i = 0; i < o.length; i++) {
      const t = Array.isArray(y) || y.length ? y[i] : y;
      if (net.out === "sigmoid") { const p = Math.min(1 - 1e-12, Math.max(1e-12, o[i])); s += -(t * Math.log(p) + (1 - t) * Math.log(1 - p)); }
      else s += 0.5 * (o[i] - t) * (o[i] - t);
    }
    return s;
  }

  /* Backward: delta[l] = dLoss/dz[l]; gW[l] = delta[l+1] · a[l]ᵀ; gb[l] = delta[l+1]. */
  function backward(net, pass, y) {
    const L = net.sizes.length - 1, d = ACT[net.act].d, delta = new Array(L + 1), gW = [], gb = [];
    const o = pass.a[L], dl = new Float64Array(o.length);
    for (let i = 0; i < o.length; i++) {
      if (net.out === "softmax") dl[i] = Math.exp(o[i]) - (i === y ? 1 : 0);                             // p − y
      else dl[i] = o[i] - (Array.isArray(y) || y.length ? y[i] : y);                                     // also p − y, and a − y
    }
    delta[L] = dl;
    for (let l = L - 1; l >= 1; l--) {
      const n = net.sizes[l], nn = net.sizes[l + 1], Wn = net.W[l], v = new Float64Array(n);
      for (let j = 0; j < n; j++) { let s = 0; for (let i = 0; i < nn; i++) s += Wn[i * n + j] * delta[l + 1][i]; v[j] = s * d(pass.z[l][j], pass.a[l][j]); }
      delta[l] = v;
    }
    for (let l = 0; l < L; l++) {
      const nin = net.sizes[l], nout = net.sizes[l + 1], prev = pass.a[l], sparse = l === 0 && prev.length && Array.isArray(prev[0]);
      if (sparse) gW.push({ sparse: prev, delta: delta[1] });
      else { const g = new Float64Array(nin * nout); for (let i = 0; i < nout; i++) for (let j = 0; j < nin; j++) g[i * nin + j] = delta[l + 1][i] * prev[j]; gW.push(g); }
      gb.push(delta[l + 1]);
    }
    return { delta, gW, gb };
  }

  function apply(net, g, rate, scale) {
    const k = rate * (scale == null ? 1 : scale);
    for (let l = 0; l < net.W.length; l++) {
      const Wl = net.W[l], nin = net.sizes[l];
      if (g.gW[l].sparse) { for (const [j, v] of g.gW[l].sparse) for (let i = 0; i < g.gW[l].delta.length; i++) Wl[i * nin + j] -= k * g.gW[l].delta[i] * v; }
      else for (let i = 0; i < Wl.length; i++) Wl[i] -= k * g.gW[l][i];
      for (let i = 0; i < net.b[l].length; i++) net.b[l][i] -= k * g.gb[l][i];
    }
  }

  /* One pass over the data with the summed gradient (gradient descent on the mean loss). Returns the mean loss before the step. */
  function epoch(net, data, rate) {
    let total = 0; const sum = { gW: net.W.map(m => new Float64Array(m.length)), gb: net.b.map(v => new Float64Array(v.length)) };
    for (const [x, y] of data) { const p = forward(net, x); total += loss(net, p, y); const g = backward(net, p, y);
      for (let l = 0; l < net.W.length; l++) { for (let i = 0; i < sum.gW[l].length; i++) sum.gW[l][i] += g.gW[l][i]; for (let i = 0; i < sum.gb[l].length; i++) sum.gb[l][i] += g.gb[l][i]; } }
    apply(net, sum, rate, 1 / data.length);
    return total / data.length;
  }
  function meanLoss(net, data) { let t = 0; for (const [x, y] of data) t += loss(net, forward(net, x), y); return t / data.length; }

  /* The backward pass checked against the definition of a derivative: nudge one weight, see how the loss moves. */
  function gradcheck(net, x, y) {
    const g = backward(net, forward(net, x), y), h = 1e-6; let worst = 0;
    for (let l = 0; l < net.W.length; l++) for (let i = 0; i < net.W[l].length; i += Math.max(1, Math.floor(net.W[l].length / 12))) {
      const keep = net.W[l][i]; net.W[l][i] = keep + h; const up = loss(net, forward(net, x), y); net.W[l][i] = keep - h; const dn = loss(net, forward(net, x), y); net.W[l][i] = keep;
      worst = Math.max(worst, Math.abs((up - dn) / (2 * h) - g.gW[l][i]));
    }
    return worst;
  }

  /* ---------- problems for the small network ---------- */
  function cloud(n, seed, inside) { const r = rng(seed), out = []; for (let i = 0; i < n; i++) { const x = 2 * r() - 1, y = 2 * r() - 1; out.push([[x, y], inside(x, y) ? 1 : 0]); } return out; }
  const TASKS = {
    xor: { name: "XOR", out: "sigmoid", say: "1 when exactly one input is 1. No single straight line separates the 1s from the 0s, so a network without a hidden layer cannot learn it.",
      data: () => [[[0, 0], 0], [[0, 1], 1], [[1, 0], 1], [[1, 1], 0]], box: [-0.25, 1.25] },
    and: { name: "AND", out: "sigmoid", say: "1 only when both inputs are 1. One straight line separates it: even a network with no bend can learn it.",
      data: () => [[[0, 0], 0], [[0, 1], 0], [[1, 0], 0], [[1, 1], 1]], box: [-0.25, 1.25] },
    circle: { name: "inside a circle", out: "sigmoid", say: "1 for the 80 points inside a circle of radius 0.6. The boundary is curved and closed.",
      data: () => cloud(80, 7, (x, y) => x * x + y * y < 0.36), box: [-1.1, 1.1] },
    stripes: { name: "three stripes", out: "sigmoid", say: "1 in the middle stripe (|x| < 0.33) of 80 points. Two parallel boundaries.",
      data: () => cloud(80, 11, x => Math.abs(x) < 0.33), box: [-1.1, 1.1] },
  };

  function train(o) {
    const task = TASKS[o.task], data = task.data(), sizes = [2].concat(o.hidden || [4]).concat([1]);
    const net = make(sizes, o.act, task.out, o.seed), curve = [];
    for (let e = 0; e < (o.epochs || 2000); e++) curve.push(epoch(net, data, o.rate || 0.5));
    curve.push(meanLoss(net, data));
    const right = data.filter(([x, y]) => (forward(net, x).a[sizes.length - 1][0] > 0.5 ? 1 : 0) === y).length;
    return { net, curve, data, accuracy: right / data.length, final: curve[curve.length - 1] };
  }

  /* Every activation on one problem, from several starting points: how often it gets every point right, and how fast. */
  function compare(o) {
    const acts = o.acts || ["tanh", "sigmoid", "relu", "leaky", "softplus", "linear"], seeds = o.seeds || [1, 2, 3, 4, 5], rows = [];
    for (const act of acts) {
      const runs = seeds.map(seed => train(Object.assign({}, o, { act, seed })));
      const reach = runs.map(r => { const i = r.curve.findIndex(v => v < 0.1); return i < 0 ? null : i; });
      const sorted = runs.map(r => r.final).sort((a, b) => a - b), got = reach.filter(v => v != null).sort((a, b) => a - b);
      rows.push({ act, name: ACT[act].name, solved: runs.filter(r => r.accuracy === 1).length, of: seeds.length, median_loss: sorted[Math.floor(sorted.length / 2)],
        median_epochs: got.length > seeds.length / 2 ? got[Math.floor(got.length / 2)] : null, curves: runs.map(r => r.curve) });
    }
    return rows;
  }

  /* ---------- the reader ---------- */
  const STOP = new Set("a an the of to in on at for and or is are was be been it its this that these those with as by from into than then so do does did what which who how why when where can i you we my me your about there here not no yes if but have has had will would should could may might also any some each per one two tell explain mean means meaning".split(" "));
  function stem(t) { if (t.length > 5 && t.endsWith("ing")) t = t.slice(0, -3); else if (t.length > 4 && t.endsWith("ed")) t = t.slice(0, -2);
    if (t.length > 3 && t.endsWith("es") && !t.endsWith("ses")) t = t.slice(0, -1); if (t.length > 3 && t.endsWith("s") && !t.endsWith("ss")) t = t.slice(0, -1); return t; }
  function words(text) { return (String(text).toLowerCase().match(/[a-zα-ωθφ0-9]+/g) || []); }
  function tokens(text) { return words(text).filter(t => !STOP.has(t) && (t.length > 1 || /[0-9θφ]/.test(t))).map(stem); }

  const ENCODINGS = {
    tfidf: { name: "Weighted words", say: "One input per known word; a word that few passages use counts for more (tf-idf). The vector is scaled to length 1." },
    binary: { name: "Words present", say: "One input per known word: 1 if the question has it. Every word counts the same. Scaled to length 1." },
    trigram: { name: "Letter triples, hashed", say: "Each run of three letters is hashed into one of 512 inputs, so a misspelt or unseen word still shares most inputs with its neighbours. Scaled to length 1." },
  };
  function hash(s) { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }

  function encoder(passages, kind) {
    const docs = passages.map(p => tokens(p.title + " " + p.text));
    if (kind === "trigram") return { kind, size: 512, vocab: null, idf: null,
      encode(text) { const m = new Map(), used = []; for (const t of tokens(text)) { const s = "^" + t + "$"; for (let i = 0; i + 3 <= s.length; i++) { const k = hash(s.slice(i, i + 3)) % 512; m.set(k, (m.get(k) || 0) + 1); } used.push({ token: t, known: true, weight: 1 }); }
        return finish(m, used); } };
    const df = new Map(); docs.forEach(d => new Set(d).forEach(t => df.set(t, (df.get(t) || 0) + 1)));
    const vocab = [...df.keys()].sort(), index = new Map(vocab.map((t, i) => [t, i]));
    const idf = vocab.map(t => (kind === "tfidf" ? Math.log((1 + passages.length) / (1 + df.get(t))) + 1 : 1));
    return { kind, size: vocab.length, vocab, idf,
      encode(text) { const m = new Map(), used = []; for (const t of tokens(text)) { const i = index.get(t); used.push({ token: t, known: i != null, weight: i == null ? 0 : idf[i] });
          if (i != null) m.set(i, kind === "tfidf" ? (m.get(i) || 0) + idf[i] : 1); } return finish(m, used); } };
  }
  function finish(m, used) { let n = 0; m.forEach(v => { n += v * v; }); n = Math.sqrt(n) || 1; const x = [...m.entries()].sort((a, b) => a[0] - b[0]).map(([i, v]) => [i, v / n]); return { x, used, length: n }; }

  /* What the reader practises on: each passage's own title, its text, the pieces of its text, and its text with words
     left out at random. Nothing is written by hand, so nothing can be learned that the documentation does not say. */
  function examples(passages, seed) {
    const r = rng(seed), out = [];
    passages.forEach((p, y) => {
      const all = p.title + " " + p.text; out.push([p.title, y], [all, y]);
      p.text.split(/[.;:] /).filter(s => tokens(s).length >= 3).slice(0, 4).forEach(s => out.push([p.title + " " + s, y]));
      for (let k = 0; k < 3; k++) { const kept = words(all).filter(() => r() < 0.5).join(" "); if (tokens(kept).length >= 2) out.push([kept, y]); }
    });
    return out;
  }

  /* Build and train the reader. o.onEpoch(e, loss) is called after each pass; o.epochs passes, one example at a time. */
  function reader(passages, o) {
    o = o || {}; const enc = encoder(passages, o.encoding || "tfidf"), hidden = o.hidden || [24], act = o.act || "tanh";
    const net = make([enc.size].concat(hidden).concat([passages.length]), act, "softmax", o.seed == null ? 5 : o.seed);
    const set = examples(passages, 9).map(([t, y]) => [enc.encode(t).x, y]).filter(([x]) => x.length), order = set.map((_, i) => i), r = rng(3), curve = [];
    const rate = o.rate || (act === "sigmoid" ? 1.0 : 0.3);
    const model = { passages, enc, net, curve, set, act, hidden, encoding: enc.kind, rate, epochs: 0 };
    model.step = function () {
      for (let i = order.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)), t = order[i]; order[i] = order[j]; order[j] = t; }
      let total = 0; for (const i of order) { const [x, y] = set[i], p = forward(net, x); total += loss(net, p, y); apply(net, backward(net, p, y), rate); }
      curve.push(total / set.length); model.epochs++; return curve[curve.length - 1];
    };
    for (let e = 0; e < (o.epochs == null ? 12 : o.epochs); e++) { const l = model.step(); if (o.onEpoch) o.onEpoch(e, l); }
    return model;
  }
  function score(model, seed) {                                                                            // on word-dropped copies it never practised on
    const r = rng(seed || 77); let top1 = 0, top3 = 0, n = 0;
    model.passages.forEach((p, y) => { const kept = words(p.title + " " + p.text).filter(() => r() < 0.5).join(" "), x = model.enc.encode(kept).x; if (x.length < 2) return;
      const lp = forward(model.net, x).a[model.net.sizes.length - 1], rank = [...lp.keys()].sort((a, b) => lp[b] - lp[a]); n++; if (rank[0] === y) top1++; if (rank.slice(0, 3).includes(y)) top3++; });
    return { n, top1: top1 / n, top3: top3 / n };
  }

  const SURE = 0.35;          // under this probability the reader says it is not sure, and shows what came closest
  function read(model, question) {
    const e = model.enc.encode(question), known = e.used.filter(u => u.known).length;
    const out = { question, tokens: e.used, x: e.x, length: e.length, known, layers: [], top: [], sure: false };
    if (!e.x.length) return out;
    const pass = forward(model.net, e.x), L = model.net.sizes.length - 1, lp = pass.a[L];
    for (let l = 1; l < L; l++) out.layers.push({ z: Array.from(pass.z[l]), a: Array.from(pass.a[l]) });
    out.z = pass.z[L]; out.logp = lp;
    out.top = [...lp.keys()].sort((a, b) => lp[b] - lp[a]).slice(0, 5).map(i => ({ id: i, z: pass.z[L][i], logp: lp[i], p: Math.exp(lp[i]), passage: model.passages[i] }));
    out.sure = out.top[0].p >= SURE;
    return out;
  }

  /* ---------- the agent ---------- */
  const RULES = [
    "Answer only from the project's documentation or from a calculation shown in full.",
    "If the reader is not sure, say so and show what came closest. Do not guess.",
    "Say which tool was used and why, and give the source of every quoted passage.",
    "Nothing here has been measured on a machine: a calculation is geometry, a passage is what the documentation says.",
  ];
  const TOOLS = [
    { name: "angles", when: "the question gives the table angle M3 and the arm angle M4", does: "works out the incidence and reflection angles, the half angle, and where the mirror peak must sit" },
    { name: "brightness", when: "the question gives a reflectance value in 1/sr", does: "compares it with a perfect matte white surface (1/π per steradian)" },
    { name: "lookup", when: "anything else", does: "asks the reader which passage of the documentation the question is about, and quotes it" },
  ];
  const num = "(-?\\d+(?:\\.\\d+)?)";
  function grab(q, name) { const m = new RegExp("\\b" + name + "\\b\\s*(?:=|is|of|at|to)?\\s*" + num, "i").exec(q); return m ? +m[1] : null; }

  function angles(m3, m4) {
    const ti = Math.abs(m4 - m3), tr = Math.abs(m3), th = Math.abs(m3 - m4 / 2), ok = ti < 90 && tr < 90;
    return { M3: m3, M4: m4, theta_i: ti, theta_r: tr, theta_h: th, mirror_M3: m4 / 2, measurable: ok, mirror: ok && Math.abs(ti - tr) < 1e-9,
      steps: [["θi = |M4 − M3|", "|" + m4 + " − " + m3 + "| = " + ti + "°", "the light against the surface normal"],
        ["θr = |M3|", "|" + m3 + "| = " + tr + "°", "the camera against the surface normal (the camera does not move)"],
        ["θh = |M3 − M4 / 2|", "|" + m3 + " − " + m4 / 2 + "| = " + th + "°", "the normal against the direction halfway between light and camera"],
        ["mirror peak at M3 = M4 / 2", m4 + " / 2 = " + m4 / 2 + "°", "where θi = θr"]] };
  }
  function brightness(f) {
    const white = 1 / Math.PI, ratio = f / white;
    const words_ = f < 0 ? "not a reflectance: it cannot be negative" : ratio < 0.06 ? "very dark: under 6 % of a perfect matte white" : ratio < 0.5 ? "a dark to mid grey, seen from here" :
      ratio <= 1.05 ? "about as bright as a matte white surface" : ratio < 10 ? "brighter than any matte surface can be: this direction is inside a highlight" : "far inside a highlight: a glossy or mirror-like surface, seen near its mirror direction";
    return { f, white, ratio, words: words_, steps: [["perfect matte white", "f = 1 / π = " + white.toFixed(4) + " per sr", "it sends the same radiance in every direction and absorbs nothing"],
      ["this value against it", f + " / " + white.toFixed(4) + " = " + ratio.toFixed(2), "the reflectance a matte surface would need to look this bright from here (π f)"]] };
  }

  function ask(model, question) {
    const q = String(question || "").trim(), steps = [], context = [{ part: "rules", words: RULES.join(" ").split(" ").length, text: RULES },
      { part: "tools", words: TOOLS.map(t => t.name + " " + t.when + " " + t.does).join(" ").split(" ").length, text: TOOLS.map(t => t.name + ": " + t.does) },
      { part: "question", words: q.split(/\s+/).filter(Boolean).length, text: [q] }];
    const m3 = grab(q, "m3"), m4 = grab(q, "m4"), sr = new RegExp(num + "\\s*(?:per\\s*sr|/\\s*sr|sr\\s*(?:-1|⁻¹)|1/sr)", "i").exec(q);
    steps.push({ name: "Read the question", say: "Looked for numbers a calculator can use: M3 " + (m3 == null ? "not given" : "= " + m3 + "°") + ", M4 " + (m4 == null ? "not given" : "= " + m4 + "°") +
      ", a value per steradian " + (sr ? "= " + sr[1] : "not given") + "." });
    let tool, result, answer, sources = [];
    if (m3 != null && m4 != null) tool = "angles"; else if (sr) tool = "brightness"; else tool = "lookup";
    steps.push({ name: "Choose a tool", say: "Chose “" + tool + "” because " + TOOLS.find(t => t.name === tool).when + ". This choice is a fixed rule, not something learned." });
    if (tool === "angles") { result = angles(m3, m4);
      answer = result.measurable ? "With the table at M3 = " + m3 + "° and the arm at M4 = " + m4 + "°: the light arrives " + result.theta_i + "° from the surface normal and the camera looks from " + result.theta_r + "°. " +
        (result.mirror ? "The two are equal, so this is the mirror direction: a glossy surface shows its highlight here." : "The mirror direction would need M3 = " + result.mirror_M3 + "°; here the surface normal is " + result.theta_h + "° from the half direction.") + " (In the plane, tilt M2 = 0.)"
        : "Not measurable at this pose: an angle is 90° or more (θi = " + result.theta_i + "°, θr = " + result.theta_r + "°), so the light or the camera is behind the surface."; }
    else if (tool === "brightness") { result = brightness(+sr[1]); answer = "A reflectance of " + result.f + " per steradian is " + result.words + ". A perfect matte white is 1/π ≈ " + result.white.toFixed(3) + " per steradian; this is " + result.ratio.toFixed(2) + " times that."; }
    else { result = read(model, q);
      if (!result.x.length) answer = "I do not know any word of that question, so I cannot place it. Try the words the documentation uses (for example: mirror check, white reference, half angle, visual hull).";
      else if (!result.sure) { answer = "I am not sure which passage that is about (best match " + Math.round(100 * result.top[0].p) + " %, under the " + Math.round(100 * SURE) + " % I ask for). The closest passages are listed; I will not guess."; sources = result.top.slice(0, 3).map(t => t.passage); }
      else { const p = result.top[0].passage; answer = p.title + ": " + p.text; sources = [p]; } }
    steps.push({ name: "Run the tool", say: tool === "lookup" ? (result.x.length ? "The reader turned " + result.known + " known word(s) into " + result.x.length + " inputs and gave every passage a probability." : "No known word: the reader was not run.")
      : "Calculated with the formulas shown; no model was involved." });
    context.push({ part: "tool result", words: answer.split(/\s+/).length, text: [answer] });
    steps.push({ name: "Answer", say: sources.length ? "Quoted " + (sources.length === 1 ? "the passage" : "the closest passages") + " with " + (sources.length === 1 ? "its source" : "their sources") + "." : "Stated the result of the calculation in words." });
    return { question: q, tool, steps, result, answer, sources, context, rules: RULES, tools: TOOLS };
  }

  w.OGGUIDE = { ACT, TASKS, ENCODINGS, RULES, TOOLS, SURE, rng, make, forward, loss, backward, apply, epoch, meanLoss, gradcheck, train, compare,
    tokens, stem, encoder, examples, reader, score, read, angles, brightness, ask };
})(typeof window !== "undefined" ? window : globalThis);
