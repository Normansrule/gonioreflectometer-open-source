/* The arithmetic of the "learn the network" page (network.html). Same mathematics as
   software/src/opengonio/passport/network.py; software/tests/test_network_page.py compares the two.

   A weight matrix has one row per neuron. Column 0 is the neuron's bias weight: it multiplies a constant input 1.
       z = W [1, x]      a = f(z)      (the last layer has no f: its output is z)
   SPDX-License-Identifier: GPL-3.0-or-later */
(function (root) {
  "use strict";
  const LEAK = 0.01;

  function rng(seed) {                       // small seeded generator (mulberry32): same seed, same numbers
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function normal(rnd) {                     // Box-Muller: two even random numbers -> one bell-curve number
    return Math.sqrt(-2 * Math.log(1 - rnd())) * Math.cos(2 * Math.PI * rnd());
  }

  function act(z, name) {
    if (name === "tanh") return Math.tanh(z);
    if (name === "sigmoid") return 1 / (1 + Math.exp(-z));
    if (name === "relu") return Math.max(z, 0);
    return z > 0 ? z : LEAK * z;
  }
  function slope(a, name) {                  // f'(z), written with the output a = f(z)
    if (name === "tanh") return 1 - a * a;
    if (name === "sigmoid") return a * (1 - a);
    return a > 0 ? 1 : (name === "relu" ? 0 : LEAK);
  }

  function init(sizes, activation, seed) {   // Xavier spread for tanh and sigmoid, He for the ReLUs; biases start at 0
    const rnd = rng(seed), out = [];
    for (let k = 0; k + 1 < sizes.length; k++) {
      const nin = sizes[k], nout = sizes[k + 1];
      const spread = /relu/.test(activation) ? Math.sqrt(2 / nin) : Math.sqrt(2 / (nin + nout));
      out.push(Array.from({ length: nout }, () => [0].concat(Array.from({ length: nin }, () => spread * normal(rnd)))));
    }
    return out;
  }

  function forward(W, x, activation) {
    const layers = [];
    let a = x.slice();
    W.forEach((w, k) => {
      const xb = [1].concat(a);
      const z = w.map(row => row.reduce((s, v, j) => s + v * xb[j], 0));
      a = k < W.length - 1 ? z.map(v => act(v, activation)) : z.slice();
      layers.push({ xb: xb, z: z, a: a });
    });
    return { layers: layers, y: a };
  }

  function backward(W, f, t, activation) {
    const n = W.length, deltas = new Array(n), grads = new Array(n);
    let delta = f.y.map((y, j) => y - t[j]);
    const error = 0.5 * delta.reduce((s, d) => s + d * d, 0);
    for (let k = n - 1; k >= 0; k--) {
      deltas[k] = delta;
      grads[k] = delta.map(d => f.layers[k].xb.map(x => d * x));
      if (k > 0) {
        const before = f.layers[k - 1].a;
        delta = before.map((a, i) => W[k].reduce((s, row, j) => s + row[i + 1] * deltas[k][j], 0) * slope(a, activation));
      }
    }
    return { error: error, deltas: deltas, grads: grads };
  }

  function step(W, grads, rate) {
    return W.map((w, k) => w.map((row, j) => row.map((v, i) => v - rate * grads[k][j][i])));
  }

  function batchGradients(W, X, T, activation) {
    let sum = null, error = 0;
    X.forEach((x, r) => {
      const b = backward(W, forward(W, x, activation), T[r], activation);
      error += b.error;
      sum = sum ? sum.map((g, k) => g.map((row, j) => row.map((v, i) => v + b.grads[k][j][i]))) : b.grads;
    });
    return { grads: sum.map(g => g.map(row => row.map(v => v / X.length))), error: error / X.length };
  }

  function meanError(W, X, T, activation) {
    return X.reduce((s, x, r) => s + backward(W, forward(W, x, activation), T[r], activation).error, 0) / X.length;
  }

  function trainEpoch(W, X, T, rate, batch, activation, rnd) {
    const order = X.map((_, i) => i);
    for (let i = order.length - 1; i > 0; i--) {             // shuffle
      const j = Math.floor(rnd() * (i + 1));
      [order[i], order[j]] = [order[j], order[i]];
    }
    let total = 0, steps = 0;
    for (let at = 0; at < order.length; at += batch) {
      const rows = order.slice(at, at + batch);
      const g = batchGradients(W, rows.map(i => X[i]), rows.map(i => T[i]), activation);
      W = step(W, g.grads, rate);
      total += g.error;
      steps += 1;
    }
    return { weights: W, error: total / steps, steps: steps };
  }

  /* ---- the surface and the three angles ---------------------------------------------------------------- */
  function vec(theta, phi) { return [Math.sin(theta) * Math.cos(phi), Math.sin(theta) * Math.sin(phi), Math.cos(theta)]; }

  function halfdiff(ti, pi, to, po) {
    const wi = vec(ti, pi), wo = vec(to, po);
    let h = [wi[0] + wo[0], wi[1] + wo[1], wi[2] + wo[2]];
    const len = Math.hypot(h[0], h[1], h[2]);
    h = h.map(v => v / len);
    const th = Math.acos(Math.min(1, Math.max(-1, h[2]))), ph = Math.atan2(h[1], h[0]);
    let c = Math.cos(-ph), s = Math.sin(-ph);
    const x = c * wi[0] - s * wi[1], y = s * wi[0] + c * wi[1], z = wi[2];
    c = Math.cos(-th); s = Math.sin(-th);
    const dx = c * x + s * z, dz = -s * x + c * z;
    let pd = Math.atan2(y, dx);
    if (pd < 0) pd += Math.PI;
    return [th, Math.acos(Math.min(1, Math.max(-1, dz))), pd % Math.PI];
  }

  function ggx(wi, wo, base, rough, metal) {                 // the simulated machine's surface model (fit.py)
    const ci = wi[2], co = wo[2];
    if (ci <= 0 || co <= 0) return 0;
    let h = [wi[0] + wo[0], wi[1] + wo[1], wi[2] + wo[2]];
    const len = Math.hypot(h[0], h[1], h[2]);
    h = h.map(v => v / len);
    const a = Math.max(rough * rough, 1e-4), a2 = a * a, ch = h[2];
    const d = a2 / (Math.PI * Math.pow(ch * ch * (a2 - 1) + 1, 2));
    const g = 2 * ci * co / (co * Math.sqrt(ci * ci * (1 - a2) + a2) + ci * Math.sqrt(co * co * (1 - a2) + a2));
    const f0 = 0.04 * (1 - metal) + base * metal;
    const vh = Math.min(1, Math.max(0, wi[0] * h[0] + wi[1] * h[1] + wi[2] * h[2]));
    const f = f0 + (1 - f0) * Math.pow(1 - vh, 5);
    return d * g * f / (4 * ci * co) + (1 - metal) * (1 - f) * base / Math.PI;
  }

  function dataset(n, seed) {
    const rnd = rng(seed), surface = { base: 0.3, rough: 0.45, metal: 0, name: "simulated satin plastic" };
    const max = 75 * Math.PI / 180, raw = [];
    for (let k = 0; k < n; k++) {
      let ti = rnd() * max, to, po;
      if (k === 0) {                                         // the sample a reader meets first: an ordinary pair near the highlight
        ti = 30 * Math.PI / 180; to = 40 * Math.PI / 180; po = 170 * Math.PI / 180;
      } else if (k % 2 === 0) {                                     // every other sample near the mirror direction: that is where the highlight is
        to = Math.min(max, Math.max(0, ti + (rnd() - 0.5) * 0.5));
        po = Math.PI + (rnd() - 0.5) * 0.7;
      } else {
        to = rnd() * max;
        po = rnd() * Math.PI;
      }
      const hd = halfdiff(ti, 0, to, po);
      raw.push({ ti: ti, pi: 0, to: to, po: po, th: hd[0], td: hd[1], pd: hd[2], f: ggx(vec(ti, 0), vec(to, po), surface.base, surface.rough, surface.metal) });
    }
    const cut = Math.round(0.75 * n), keys = ["th", "td", "pd"];
    const tr = raw.slice(0, cut);
    const mean = keys.map(k => tr.reduce((s, r) => s + r[k], 0) / cut);
    const std = keys.map((k, i) => Math.sqrt(tr.reduce((s, r) => s + Math.pow(r[k] - mean[i], 2), 0) / cut));
    const logs = tr.map(r => Math.log1p(r.f));
    const tmean = logs.reduce((s, v) => s + v, 0) / cut;
    const tstd = Math.sqrt(logs.reduce((s, v) => s + (v - tmean) * (v - tmean), 0) / cut);
    const part = (from, to) => {
      const rows = [];
      for (let i = from; i < to; i++) rows.push(i);
      return { rows: rows, X: rows.map(i => keys.map((k, j) => (raw[i][k] - mean[j]) / std[j])), T: rows.map(i => [(Math.log1p(raw[i].f) - tmean) / tstd]) };
    };
    return { surface: surface, raw: raw, mean: mean, std: std, tmean: tmean, tstd: tstd, train: part(0, cut), valid: part(cut, n) };
  }

  const api = { LEAK: LEAK, rng: rng, act: act, slope: slope, init: init, forward: forward, backward: backward, step: step,
                batchGradients: batchGradients, meanError: meanError, trainEpoch: trainEpoch, halfdiff: halfdiff, ggx: ggx, dataset: dataset };
  root.OGNN = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
