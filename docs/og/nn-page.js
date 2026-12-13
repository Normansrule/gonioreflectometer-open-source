/* network.html: one sample through a small network, step by step, with every number shown.
   The arithmetic is in nn-math.js (tested against the Python network); this file only draws it.
   SPDX-License-Identifier: GPL-3.0-or-later */
(function () {
  "use strict";
  const N = window.OGNN, SIZES = [3, 4, 3, 1], $ = id => document.getElementById(id);
  const IN = ["θh", "θd", "φd"], DEG = 180 / Math.PI;
  const FN = {
    tanh: { name: "tanh", f: "f(z) = tanh(z)", d: "f′(z) = 1 − a²", say: "squeezes any number into −1 … 1; zero stays zero" },
    sigmoid: { name: "sigmoid", f: "f(z) = 1 / (1 + e⁻ᶻ)", d: "f′(z) = a · (1 − a)", say: "squeezes any number into 0 … 1" },
    relu: { name: "ReLU", f: "f(z) = z if z > 0, else 0", d: "f′(z) = 1 if z > 0, else 0", say: "lets positive numbers through and blocks the rest; a blocked neuron passes no error back" },
    leaky_relu: { name: "leaky ReLU", f: "f(z) = z if z > 0, else 0.01 · z", d: "f′(z) = 1 if z > 0, else 0.01", say: "like ReLU, but a blocked neuron still leaks a little, so it can recover" },
  };
  const STEPS = [
    { id: "inputs", title: "1 · The question: three numbers in, one number out" },
    { id: "weights", title: "2 · Weights and biases: what the network is made of" },
    { id: "sum1", title: "3 · Hidden layer 1: the weighted sum" },
    { id: "activation", title: "4 · Hidden layer 1: the activation function" },
    { id: "layer2", title: "5 · Hidden layer 2: the same two moves again" },
    { id: "output", title: "6 · The output" },
    { id: "error", title: "7 · The error: how wrong was it?" },
    { id: "back-output", title: "8 · Backward pass: the output layer" },
    { id: "back-hidden2", title: "9 · Backward pass: hidden layer 2" },
    { id: "back-hidden1", title: "10 · Backward pass: hidden layer 1" },
    { id: "descent", title: "11 · Gradient descent: one small step downhill" },
    { id: "sgd", title: "12 · Stochastic gradient descent: thousands of steps" },
  ];
  const S = { step: 0, sample: 0, activation: "tanh", rate: 0.1, seed: 3, W: null, data: N.dataset(240, 7), log: [], epochs: 0, best: null, rnd: N.rng(11) };
  S.W = N.init(SIZES, S.activation, S.seed);

  const n3 = v => (Math.abs(v) < 0.0005 ? "0.000" : v.toFixed(3)).replace("-", "−");
  const pn = v => (v < -0.0005 ? "(" + n3(v) + ")" : n3(v));       // a negative number inside a product gets brackets
  const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  const row = () => S.data.raw[S.data.train.rows[S.sample]];
  const x = () => S.data.train.X[S.sample], t = () => S.data.train.T[S.sample];
  const sub = (s, i) => s + "<sub>" + i + "</sub>";

  function matrix(rows, cls) {
    return '<table class="nn-m ' + (cls || "") + '"><tbody>' + rows.map(r => "<tr>" + r.map((v, i) =>
      '<td' + (i === 0 && cls === "bias" ? ' class="b"' : "") + ">" + (typeof v === "number" ? n3(v) : v) + "</td>").join("") + "</tr>").join("") + "</tbody></table>";
  }
  const col = v => matrix(v.map(a => [a]));
  const eq = (...parts) => '<div class="nn-eq">' + parts.join("") + "</div>";
  const op = s => '<span class="op">' + s + "</span>";
  const say = s => "<p>" + s + "</p>";
  const formula = s => '<p class="nn-f">' + s + "</p>";

  function sums(W, xb, z, name, inName) {           // every neuron's weighted sum, written out
    return '<ol class="nn-lines">' + W.map((r, j) => "<li>" + sub(name, j + 1) + " = " + r.map((w, i) =>
      (i ? " + " : "") + pn(w) + " · " + (i ? pn(xb[i]) : "1")).join("") + " = <b>" + n3(z[j]) + "</b></li>").join("") + "</ol>" +
      '<p class="nn-small">Each line: bias weight · 1, then weight · ' + inName + " for every input, all added up.</p>";
  }

  function content(f, b) {
    const r = row(), d = S.data, fn = FN[S.activation], L = f.layers, id = STEPS[S.step].id;
    if (id === "inputs") {
      const raw = [r.th, r.td, r.pd];
      return say("The network answers one question: <b>how bright is the surface for this pair of directions?</b> A direction pair is first turned into three angles, " +
        "because the highlight then always sits at θh = 0 (the half-way direction between lamp and camera, measured from the surface normal).") +
        '<table class="nn-t"><caption>This sample (simulated surface)</caption><tbody>' +
        "<tr><th>Lamp from the normal</th><td>" + (r.ti * DEG).toFixed(1) + "°</td><th>Camera from the normal</th><td>" + (r.to * DEG).toFixed(1) + "°</td><th>Turn between them</th><td>" + (r.po * DEG).toFixed(1) + "°</td></tr></tbody></table>" +
        '<table class="nn-t"><caption>Inputs: subtract the average, divide by the spread (so all three are about the same size)</caption><thead><tr><th>Input</th><th>Angle</th><th>Average</th><th>Spread</th><th>x = (angle − average) / spread</th></tr></thead><tbody>' +
        IN.map((nm, i) => "<tr><th>" + sub("x", i + 1) + " (" + nm + ")</th><td>" + (raw[i] * DEG).toFixed(1) + "°</td><td>" + (d.mean[i] * DEG).toFixed(1) + "°</td><td>" + (d.std[i] * DEG).toFixed(1) + "°</td><td><b>" + n3(x()[i]) + "</b></td></tr>").join("") + "</tbody></table>" +
        say("The answer it should give (the <b>target</b> t): reflectance " + r.f.toFixed(4) + " per steradian → log(1 + reflectance) = " + Math.log1p(r.f).toFixed(4) +
          " → standardised the same way: <b>t = " + n3(t()[0]) + "</b>. The logarithm keeps a dull direction and a highlight, which can differ a thousandfold, in reach of one network.");
    }
    if (id === "weights") {
      return say("A <b>neuron</b> adds up its inputs, each multiplied by a <b>weight</b>, plus a <b>bias</b>: a number of its own that shifts the sum. Here the bias is written as one more weight, on a constant input of 1 (first column, shaded). " +
        "In the picture a green line is a positive weight, a red line a negative one; thicker means larger.") +
        '<div class="nn-row"><div><p class="nn-cap">W¹: 4 neurons × (1 + 3)</p>' + matrix(S.W[0], "bias") + '</div><div><p class="nn-cap">W²: 3 neurons × (1 + 4)</p>' + matrix(S.W[1], "bias") +
        '</div><div><p class="nn-cap">W³: 1 neuron × (1 + 3)</p>' + matrix(S.W[2], "bias") + "</div></div>" +
        say("That is 16 + 15 + 4 = <b>35 numbers</b>. They are all the network knows. They start random (small, with a spread chosen so signals neither blow up nor die out from layer to layer; biases start at 0), so the first answer is a guess. Learning means changing these 35 numbers.");
    }
    if (id === "sum1") {
      return formula("z¹ = W¹ · [1, x]") + eq(matrix(S.W[0], "bias"), op("·"), col(L[0].xb), op("="), col(L[0].z)) +
        say("A matrix times a column: each row of W¹ is one neuron. Multiply the row's numbers with the column's, one by one, and add.") + sums(S.W[0], L[0].xb, L[0].z, "z¹", "x");
    }
    if (id === "activation") {
      return say("Sums alone would make the whole network one straight-line formula, however many layers it has. So each neuron bends its sum with an <b>activation function</b>. Choose one above the picture and watch the numbers change.") +
        formula(fn.f) + say("<b>" + fn.name + "</b> " + fn.say + ". Its slope, needed later for learning: " + fn.d + ".") +
        '<div class="nn-row">' + plot(S.activation, L[0].z) + '<table class="nn-t"><thead><tr><th>Neuron</th><th>z¹</th><th>a¹ = f(z¹)</th></tr></thead><tbody>' +
        L[0].z.map((z, j) => "<tr><th>" + (j + 1) + "</th><td>" + n3(z) + "</td><td><b>" + n3(L[0].a[j]) + "</b></td></tr>").join("") + "</tbody></table></div>";
    }
    if (id === "layer2") {
      return say("The outputs a¹ of layer 1 are the inputs of layer 2. Same two moves: weighted sum, then the activation.") +
        formula("z² = W² · [1, a¹] &nbsp;&nbsp; a² = f(z²)") + eq(matrix(S.W[1], "bias"), op("·"), col(L[1].xb), op("="), col(L[1].z), op("→ f →"), col(L[1].a)) + sums(S.W[1], L[1].xb, L[1].z, "z²", "a¹");
    }
    if (id === "output") {
      const log = f.y[0] * d.tstd + d.tmean;
      return say("The last neuron only adds: no activation, because the answer is a free number, not something squeezed into a range.") +
        formula("y = W³ · [1, a²]") + eq(matrix(S.W[2], "bias"), op("·"), col(L[2].xb), op("="), "<b>" + n3(f.y[0]) + "</b>") + sums(S.W[2], L[2].xb, L[2].z, "y", "a²") +
        say("Undo the standardising and the logarithm to read it as a reflectance: " + n3(f.y[0]) + " · " + d.tstd.toFixed(3) + " + " + d.tmean.toFixed(3) + " = " + log.toFixed(4) +
          ", and e<sup>" + log.toFixed(4) + "</sup> − 1 = <b>" + Math.expm1(log).toFixed(4) + "</b> per steradian. The surface's real value: " + r.f.toFixed(4) + ". This was the <b>forward pass</b>.");
    }
    if (id === "error") {
      return formula("E = ½ · (y − t)²") + say("y − t = " + n3(f.y[0]) + " − (" + n3(t()[0]) + ") = " + n3(f.y[0] - t()[0]) + ", squared and halved: <b>E = " + b.error.toFixed(5) + "</b>.") +
        say("The square makes every miss positive and punishes big misses more. The ½ is there so the slope of E comes out as simply (y − t). <b>E is one number that says how wrong all 35 weights are together</b> for this sample. Learning = making E smaller.");
    }
    if (id === "back-output") {
      return say("Now the question is turned around: <b>if one weight grew a little, how much would E grow?</b> That number is the weight's <b>gradient</b>. The <b>chain rule</b> gives it as a product of simple slopes along the path from the weight to E.") +
        formula("δ³ = ∂E/∂y = y − t = <b>" + n3(b.deltas[2][0]) + "</b>") +
        say("δ (“delta”) is the neuron's <b>error signal</b>. For a weight of the output neuron, E changes by δ³ times the input that weight multiplies:") +
        formula("∂E/∂W³ = δ³ · [1, a²]") + eq("<b>" + n3(b.deltas[2][0]) + "</b>", op("·"), matrix([L[2].xb]), op("="), matrix(b.grads[2], "bias")) +
        say("First entry: the bias (its input is 1, so its gradient is δ³ itself). A positive gradient means: making this weight larger makes the error larger.");
    }
    if (id === "back-hidden2" || id === "back-hidden1") {
      const k = id === "back-hidden2" ? 1 : 0, up = k + 1;
      return say("A hidden neuron has no target of its own. Its error signal is what it <b>caused</b> further on: the next layer's error signals, each sent back through the weight it travelled forward on, times the slope of this neuron's activation.") +
        formula("δ" + sup(k + 1) + " = (W" + sup(up + 1) + " without its bias column)ᵀ · δ" + sup(up + 1) + " × f′(z" + sup(k + 1) + ")") +
        '<ol class="nn-lines">' + b.deltas[k].map((dv, i) => "<li>" + sub("δ" + sup(k + 1), i + 1) + " = (" + S.W[up].map((rw, j) => (j ? " + " : "") + pn(rw[i + 1]) + " · " + pn(b.deltas[up][j])).join("") +
          ") × " + n3(N.slope(L[k].a[i], S.activation)) + " = <b>" + n3(dv) + "</b></li>").join("") + "</ol>" +
        '<p class="nn-small">In the brackets: weight from this neuron to each neuron of the next layer · the δ of that neuron. After ×: ' + fn.d + " with this neuron's a.</p>" +
        formula("∂E/∂W" + sup(k + 1) + " = δ" + sup(k + 1) + " · [1, " + (k ? "a¹" : "x") + "]ᵀ") + eq(col(b.deltas[k]), op("·"), matrix([L[k].xb]), op("="), matrix(b.grads[k], "bias")) +
        say(k ? "Every entry: this neuron's δ times the input on that weight." : "That was the last layer. Every one of the 35 weights now has its gradient: this was <b>backpropagation</b>, the chain rule applied layer by layer from the output back to the input.");
    }
    if (id === "descent") {
      const W2 = N.step(S.W, b.grads, S.rate), after = N.backward(W2, N.forward(W2, x(), S.activation), t(), S.activation).error;
      return formula("new weight = old weight − learning rate · gradient") +
        say("The gradient points uphill (towards more error), so every weight moves the other way. The <b>learning rate</b> η = " + S.rate + " (change it above) sets the size of the step: too small and learning crawls, too large and it overshoots.") +
        '<p class="nn-cap">W³ as an example</p>' + eq(matrix(S.W[2], "bias"), op("− " + S.rate + " ·"), matrix(b.grads[2], "bias"), op("="), matrix(W2[2], "bias")) +
        '<div class="nn-row"><div><p class="nn-cap">new W¹</p>' + matrix(W2[0], "bias") + '</div><div><p class="nn-cap">new W²</p>' + matrix(W2[1], "bias") + "</div></div>" +
        say("Error on this sample before: " + b.error.toFixed(5) + ". With the new weights: <b>" + after.toFixed(5) + "</b>" + (after < b.error ? " (smaller)." : " (not smaller: the step was too large; try a smaller learning rate).")) +
        '<p><button class="btn btn-light" type="button" id="nn-apply">Take this step</button></p>';
    }
    const tr = S.log.length ? S.log[S.log.length - 1] : null;
    return say("One step on one sample helps that sample and may hurt others. So the steps are taken on <b>many samples, in random order</b>:") +
      '<ol class="nn-list"><li><b>Shuffle</b> the training samples (' + S.data.train.X.length + " here).</li><li>Cut them into <b>mini-batches</b>. For each batch: forward pass and backward pass for every sample in it, <b>average</b> the gradients, take one step.</li>" +
      "<li>All batches done = one <b>epoch</b>. Then measure the error on <b>validation</b> samples (" + S.data.valid.X.length + " here) the network never learns from.</li>" +
      "<li>Repeat. Keep the weights of the epoch with the lowest validation error; stop when it has not improved for a while (<b>early stopping</b>), because from there on the network memorises its samples instead of learning the surface.</li></ol>" +
      say("“Stochastic” means random: each batch is a random handful, so each step is a slightly noisy guess of the true downhill direction. Many cheap noisy steps beat a few exact ones.") +
      '<p class="nn-ctl"><label>Batch size <select id="nn-batch"><option>1</option><option selected>8</option><option>32</option><option value="180">all 180</option></select></label> ' +
      '<button class="btn btn-light" type="button" id="nn-epoch1">Train 1 epoch</button> <button class="btn btn-light" type="button" id="nn-epoch25">Train 25 epochs</button></p>' + chart() +
      '<p class="nn-small" id="nn-train-say">' + (tr ? "Epoch " + S.epochs + ": training error " + tr.train.toFixed(4) + ", validation error " + tr.valid.toFixed(4) + ". Lowest validation error so far: epoch " + S.best.epoch + " (" + S.best.valid.toFixed(4) + ")."
        : "Not trained yet: validation error " + N.meanError(S.W, S.data.valid.X, S.data.valid.T, S.activation).toFixed(4) + ".") + "</p>";
  }
  const sup = k => ["", "¹", "²", "³"][k];

  function plot(name, zs) {                         // the activation's curve with this layer's sums marked
    const X = z => 110 + z * 30, Y = a => 70 - a * (name === "tanh" || name === "sigmoid" ? 50 : 16);
    let path = "";
    for (let z = -3.5; z <= 3.5; z += 0.1) path += (path ? "L" : "M") + X(z).toFixed(1) + " " + Y(N.act(z, name)).toFixed(1);
    return '<svg class="nn-plot" viewBox="0 0 220 140" role="img" aria-label="Curve of ' + FN[name].name + ' with this layer\'s four sums marked"><path class="ax" d="M5 70H215M110 5V135"/>' +
      '<path class="cv" d="' + path + '"/>' + zs.map(z => '<circle cx="' + X(Math.max(-3.5, Math.min(3.5, z))).toFixed(1) + '" cy="' + Y(N.act(Math.max(-3.5, Math.min(3.5, z)), name)).toFixed(1) + '" r="4"/>').join("") +
      '<text x="212" y="84" text-anchor="end">z</text><text x="116" y="14">f(z)</text></svg>';
  }

  function chart() {
    if (!S.log.length) return '<svg class="nn-chart" viewBox="0 0 600 180" role="img" aria-label="Error per epoch: nothing trained yet"><path class="ax" d="M40 150H590M40 10V150"/><text x="315" y="85" text-anchor="middle">Train to see the error fall</text></svg>';
    const top = Math.max(...S.log.map(l => Math.max(l.train, l.valid))), X = i => 40 + 550 * (S.log.length > 1 ? i / (S.log.length - 1) : 0), Y = v => 150 - 140 * v / top;
    const line = k => S.log.map((l, i) => (i ? "L" : "M") + X(i).toFixed(1) + " " + Y(l[k]).toFixed(1)).join("");
    return '<svg class="nn-chart" viewBox="0 0 600 180" role="img" aria-label="Error per epoch. Training error fell from ' + S.log[0].train.toFixed(3) + " to " + S.log[S.log.length - 1].train.toFixed(3) +
      "; validation error from " + S.log[0].valid.toFixed(3) + " to " + S.log[S.log.length - 1].valid.toFixed(3) + '"><path class="ax" d="M40 150H590M40 10V150"/><path class="tr" d="' + line("train") + '"/><path class="va" d="' + line("valid") +
      '"/><circle cx="' + X(S.best.epoch - 1).toFixed(1) + '" cy="' + Y(S.best.valid).toFixed(1) + '" r="5"/><text x="44" y="20">error ' + top.toFixed(2) + '</text><text x="590" y="170" text-anchor="end">epoch ' + S.epochs +
      '</text><text x="330" y="170" text-anchor="middle">solid: training · dashed: validation · dot: best epoch</text></svg>';
  }

  function graph(f, b) {
    const id = STEPS[S.step].id, order = STEPS.findIndex(s => s.id === id);
    const known = [true, order >= 3, order >= 4, order >= 5];           // which layers' values exist at this step
    const focus = { inputs: [0], weights: [0, 1, 2, 3], sum1: [0, 1], activation: [1], layer2: [1, 2], output: [2, 3], error: [3], "back-output": [2, 3], "back-hidden2": [1, 2], "back-hidden1": [0, 1], descent: [0, 1, 2, 3], sgd: [0, 1, 2, 3] }[id];
    const back = order >= 7 && order <= 9;
    const xs = [150, 310, 470, 620], ys = n => Array.from({ length: n }, (_, i) => 235 + (i - (n - 1) / 2) * 84);
    const pos = SIZES.map((n, k) => ys(n).map(y => [xs[k], y]));
    const vals = [x(), f.layers[0].a, f.layers[1].a, f.y];
    let s = "<title>The network: 3 inputs, 4 and 3 hidden neurons, 1 output. " + STEPS[S.step].title + "</title>";
    S.W.forEach((w, k) => {
      const on = focus.includes(k) && focus.includes(k + 1), bx = xs[k] + 26, by = 36;
      w.forEach((rw, j) => rw.forEach((v, i) => {
        const p = i ? pos[k][i - 1] : [bx, by], q = pos[k + 1][j];
        s += '<line class="' + (v >= 0 ? "pos" : "neg") + (on ? "" : " dim") + '" x1="' + p[0] + '" y1="' + p[1] + '" x2="' + q[0] + '" y2="' + q[1] + '" stroke-width="' + Math.min(6, 0.6 + 3 * Math.abs(v)).toFixed(1) + '"/>';
      }));
      s += '<g class="bias' + (on ? "" : " dim") + '"><rect x="' + (bx - 16) + '" y="' + (by - 16) + '" width="32" height="32" rx="3"/><text x="' + bx + '" y="' + (by + 5) + '">1</text></g>';
    });
    const names = [IN.map((n, i) => "x" + (i + 1) + " " + n), ["", "", "", ""], ["", "", ""], ["y"]], heads = ["inputs", "hidden layer 1", "hidden layer 2", "output"];
    pos.forEach((ps, k) => {
      s += '<text class="head" x="' + xs[k] + '" y="452">' + heads[k] + "</text>";
      ps.forEach((p, j) => {
        const isDelta = back && k > 0, show = isDelta ? n3(b.deltas[k - 1][j]) : (known[k] ? n3(vals[k][j]) : "?");
        s += '<g class="node' + (focus.includes(k) ? "" : " dim") + (isDelta && focus.includes(k) ? " err" : "") + '"><circle cx="' + p[0] + '" cy="' + p[1] + '" r="34"/>' +
          (isDelta ? '<text class="tiny" x="' + p[0] + '" y="' + (p[1] - 12) + '">δ</text>' : "") + '<text x="' + p[0] + '" y="' + (p[1] + (isDelta ? 8 : 5)) + '">' + show + "</text>" +
          (names[k][j] ? '<text class="lab" x="' + (p[0] + (k ? 44 : -42)) + '" y="' + (p[1] + 5) + '" text-anchor="' + (k ? "start" : "end") + '">' + names[k][j] + "</text>" : "") + "</g>";
      });
    });
    if (order >= 6) s += '<text class="lab" x="620" y="300" text-anchor="middle">target t ' + n3(t()[0]) + '</text><text class="lab" x="620" y="322" text-anchor="middle">E ' + b.error.toFixed(4) + "</text>";
    return s;
  }

  function render(msg) {
    const f = N.forward(S.W, x(), S.activation), b = N.backward(S.W, f, t(), S.activation);
    $("nn-graph").innerHTML = graph(f, b);
    $("nn-title").textContent = STEPS[S.step].title;
    $("nn-body").innerHTML = content(f, b);
    $("nn-steps").querySelectorAll("button").forEach((bt, i) => { if (i === S.step) bt.setAttribute("aria-current", "step"); else bt.removeAttribute("aria-current"); });
    $("nn-prev").disabled = S.step === 0;
    $("nn-next").disabled = S.step === STEPS.length - 1;
    $("nn-status").textContent = msg || ("Step " + (S.step + 1) + " of " + STEPS.length + ". Sample " + (S.sample + 1) + " of " + S.data.train.X.length + ", activation " + FN[S.activation].name + ". Error on this sample: " + b.error.toFixed(5) + ".");
    const ap = $("nn-apply");
    if (ap) ap.onclick = () => { S.W = N.step(S.W, b.grads, S.rate); render("Step taken: all 35 weights moved. Go back to step 3 to follow the new numbers, or take the step again."); };
    const train = n => () => {
      const batch = +$("nn-batch").value;
      for (let k = 0; k < n; k++) {
        const e = N.trainEpoch(S.W, S.data.train.X, S.data.train.T, S.rate, batch, S.activation, S.rnd);
        S.W = e.weights;
        S.epochs += 1;
        const v = N.meanError(S.W, S.data.valid.X, S.data.valid.T, S.activation);
        S.log.push({ train: e.error, valid: v });
        if (!S.best || v < S.best.valid) S.best = { epoch: S.epochs, valid: v };
      }
      const keep = batch;
      render("Trained " + n + " epoch" + (n > 1 ? "s" : "") + ": " + n * Math.ceil(S.data.train.X.length / batch) + " steps of gradient descent.");
      $("nn-batch").value = keep;
    };
    if ($("nn-epoch1")) { $("nn-epoch1").onclick = train(1); $("nn-epoch25").onclick = train(25); }
  }

  function reset(msg) {
    S.W = N.init(SIZES, S.activation, S.seed);
    S.log = []; S.epochs = 0; S.best = null;
    render(msg);
  }

  document.addEventListener("DOMContentLoaded", () => {
    $("nn-steps").innerHTML = STEPS.map((s, i) => '<button type="button" aria-label="' + esc(s.title) + '">' + (i + 1) + "</button>").join("");
    $("nn-steps").querySelectorAll("button").forEach((bt, i) => bt.addEventListener("click", () => { S.step = i; render(); }));
    $("nn-prev").addEventListener("click", () => { S.step = Math.max(0, S.step - 1); render(); });
    $("nn-next").addEventListener("click", () => { S.step = Math.min(STEPS.length - 1, S.step + 1); render(); });
    $("nn-activation").addEventListener("change", e => { S.activation = e.target.value; reset("Activation: " + FN[S.activation].name + ". New random weights with the spread that suits it."); });
    $("nn-rate").addEventListener("change", e => { S.rate = Math.min(1, Math.max(0.001, +e.target.value || 0.1)); e.target.value = S.rate; render(); });
    $("nn-sample").addEventListener("click", () => { S.sample = (S.sample + 1) % S.data.train.X.length; render(); });
    $("nn-new").addEventListener("click", () => { S.seed += 1; reset("New random weights: the network has forgotten everything."); });
    const at = /^#step-(\d+)$/.exec(location.hash);                  // network.html#step-8 opens at step 8
    if (at) S.step = Math.min(STEPS.length, Math.max(1, +at[1])) - 1;
    render();
    if (at) $("learn").scrollIntoView();
  });
})();
