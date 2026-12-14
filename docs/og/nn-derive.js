/* derivation.html: the whole calculation of a small network on one page. First every equation once, with symbols and
   where it comes from; then the same equations with numbers, for several rounds in a row, each round starting from
   the weights the round before ended with. The arithmetic is nn-math.js (tested against the Python network);
   this file writes it out. OGDERIVE.rounds() and OGDERIVE.html() need no page, so the tests run them in Node.
   SPDX-License-Identifier: GPL-3.0-or-later */
(function (root) {
  "use strict";
  const N = root.OGNN, SIZES = [3, 4, 3, 1], DEG = 180 / Math.PI, EQUATIONS = 18;
  const FN = {
    tanh: { name: "tanh", f: "tanh(z)", d: "1 − a²", say: "It squeezes any number into −1 … 1." },
    sigmoid: { name: "sigmoid", f: "1 / (1 + e<sup>−z</sup>)", d: "a · (1 − a)", say: "It squeezes any number into 0 … 1." },
    relu: { name: "ReLU", f: "z if z &gt; 0, else 0", d: "1 if z &gt; 0, else 0", say: "It lets positive numbers through and blocks the rest." },
    leaky_relu: { name: "leaky ReLU", f: "z if z &gt; 0, else 0.01 · z", d: "1 if z &gt; 0, else 0.01", say: "Like ReLU, but a blocked neuron still leaks a little." },
  };
  const NAMES = ["A", "B"];

  /* ---- the numbers ---------------------------------------------------------------------------------- */
  function rounds(o) {
    const act = FN[o.activation] ? o.activation : "tanh", rate = +o.rate > 0 ? +o.rate : 0.1;
    const count = Math.min(4, Math.max(2, Math.round(+o.count || 3)));
    const data = N.dataset(240, 7), out = [];
    let W = N.init(SIZES, act, 3);
    for (let k = 0; k < count; k++) {
      const s = k % 2, x = data.train.X[s], t = data.train.T[s];
      const f = N.forward(W, x, act), b = N.backward(W, f, t, act), after = N.step(W, b.grads, rate);
      const again = N.forward(after, x, act);
      out.push({ round: k + 1, sample: s, raw: data.raw[data.train.rows[s]], x: x, t: t, W: W, f: f, b: b, after: after,
                 yAfter: again.y[0], errorAfter: N.backward(after, again, t, act).error, activation: act, rate: rate });
      W = after;
    }
    return out;
  }

  /* The same two samples, taken in turn for many more rounds: their mean error after 0, 2, 10, 50 and 200 steps. */
  function longRun(o) {
    const R = rounds({ activation: o.activation, rate: o.rate, count: 2 }), act = R[0].activation, rate = R[0].rate;
    const X = [R[0].x, R[1].x], T = [R[0].t, R[1].t], out = [];
    let W = R[0].W;
    for (let k = 0; k <= 200; k++) {
      if ([0, 2, 10, 50, 200].indexOf(k) >= 0) out.push({ rounds: k, error: N.meanError(W, X, T, act), answers: X.map(x => N.forward(W, x, act).y[0]) });
      W = N.step(W, N.backward(W, N.forward(W, X[k % 2], act), T[k % 2], act).grads, rate);
    }
    return out;
  }

  /* ---- writing ---------------------------------------------------------------------------------------- */
  const n3 = v => (Math.abs(v) < 0.0005 ? "0.000" : v.toFixed(3)).replace("-", "−");
  const pn = v => (v < -0.0005 ? "(" + n3(v) + ")" : n3(v));
  const L = k => "<sup>(" + k + ")</sup>";
  const sub = (s, i) => s + "<sub>" + i + "</sub>";
  const S = { W: k => "W" + L(k), Wb: k => "W̄" + L(k), z: k => "z" + L(k), a: k => "a" + L(k), at: k => "ã" + L(k), d: k => "δ" + L(k),
              g: k => "∂E/∂W" + L(k), x: "x̃", y: "ŷ", T: "<sup>T</sup>" };
  const sym = s => '<span class="dv-s">' + s + "</span>";
  const op = s => '<span class="op">' + s + "</span>";
  function mat(rows, bias) {
    return '<table class="nn-m' + (bias ? " bias" : "") + '"><tbody>' + rows.map(r => "<tr>" + r.map((v, i) =>
      "<td" + (bias && i === 0 ? ' class="b"' : "") + ">" + (typeof v === "number" ? n3(v) : v) + "</td>").join("") + "</tr>").join("") + "</tbody></table>";
  }
  const col = v => mat(v.map(a => [a]));
  const rowv = v => mat([v]);
  const eq = (n, ...parts) => '<div class="dv-eq"><span class="dv-n">(' + n + ')</span><div class="dv-x">' + parts.join("") + "</div></div>";
  const why = s => '<p class="dv-why">' + s + "</p>";
  const lines = a => '<ol class="nn-lines dv-lines">' + a.map(s => "<li>" + s + "</li>").join("") + "</ol>";
  const nobias = W => W.map(r => r.slice(1));
  const transpose = M => M[0].map((_, i) => M.map(r => r[i]));

  function general(act) {
    const fn = FN[act], h = [];
    h.push('<section id="general"><h2>Every equation, once</h2>',
      '<p class="sub">Symbols first, numbers after. The network has 3 inputs, a hidden layer of 4 neurons, a hidden layer of 3 and 1 output. ' +
      "A number in brackets above a letter says which layer it belongs to: " + sym(S.W(1)) + " are the weights into hidden layer 1.</p>",
      '<table class="nn-t dv-key"><caption>What each letter is</caption><tbody>' +
      "<tr><th>" + sym("x") + "</th><td>the 3 inputs: the angles θh, θd, φd of one direction pair, each minus its mean and divided by its spread</td></tr>" +
      "<tr><th>" + sym("t") + "</th><td>the target: log(1 + reflectance) of that pair, minus its mean, divided by its spread</td></tr>" +
      "<tr><th>" + sym(S.W(1)) + ", " + sym(S.W(2)) + ", " + sym(S.W(3)) + "</th><td>weight matrices: 4 × 4, 3 × 5 and 1 × 4 numbers. One row per neuron; the first column (shaded) is the neuron's bias</td></tr>" +
      "<tr><th>" + sym("z") + ", " + sym("a") + "</th><td>a neuron's weighted sum, and its output after the activation function " + sym("f") + "</td></tr>" +
      "<tr><th>" + sym("x̃") + ", " + sym("ã") + "</th><td>the same list with a 1 put on top, so that the bias is one more weight (the bias multiplies that 1)</td></tr>" +
      "<tr><th>" + sym("W̄") + "</th><td>a weight matrix without its bias column</td></tr>" +
      "<tr><th>" + sym("ŷ") + ", " + sym("E") + "</th><td>the network's answer, and how wrong it is</td></tr>" +
      "<tr><th>" + sym("δ") + "</th><td>how much the error changes when one neuron's weighted sum changes: " + sym("δ = ∂E/∂z") + "</td></tr>" +
      "<tr><th>" + sym("η") + "</th><td>the learning rate: how far one step moves the weights</td></tr>" +
      "<tr><th>⊙</th><td>multiply two lists entry by entry</td></tr></tbody></table>",
      '<p class="sub">Activation function chosen: <b>' + fn.name + "</b>, " + sym("f(z) = " + fn.f) + ". " + fn.say + " Its slope, written with the output " +
      sym("a = f(z)") + ": " + sym("f′(z) = " + fn.d) + ".</p>");

    h.push("<h3>Forward pass: from the inputs to the answer</h3>",
      eq(1, sym(S.x + " = [1, x<sub>1</sub>, x<sub>2</sub>, x<sub>3</sub>]" + S.T)), why("Put a 1 on top of the inputs. Every bias weight multiplies this 1."),
      eq(2, sym(S.z(1) + " = " + S.W(1) + " " + S.x)), why("Hidden layer 1, weighted sums. Row j of the product is neuron j: " +
        sym(sub("z", "j") + L(1) + " = " + sub("W", "j0") + L(1) + " · 1 + " + sub("W", "j1") + L(1) + " " + sub("x", 1) + " + " + sub("W", "j2") + L(1) + " " + sub("x", 2) + " + " + sub("W", "j3") + L(1) + " " + sub("x", 3)) + "."),
      eq(3, sym(S.a(1) + " = f(" + S.z(1) + ")")), why("The activation function, applied to each of the 4 sums on its own."),
      eq(4, sym(S.z(2) + " = " + S.W(2) + " " + S.at(1)), op("with"), sym(S.at(1) + " = [1, " + S.a(1) + "]" + S.T)), why("Hidden layer 2 does to the outputs of layer 1 what layer 1 did to the inputs."),
      eq(5, sym(S.a(2) + " = f(" + S.z(2) + ")")),
      eq(6, sym(S.y + " = " + S.z(3) + " = " + S.W(3) + " " + S.at(2)), op("with"), sym(S.at(2) + " = [1, " + S.a(2) + "]" + S.T)), why("The output neuron has no activation function: it must be able to give any number."),
      eq(7, sym(S.y + " = " + S.W(3) + " [1, f( " + S.W(2) + " [1, f( " + S.W(1) + " " + S.x + " )]" + S.T + " )]" + S.T)),
      why("All in one: equations (2) to (6) put inside each other. This is the whole network: three matrix products with " + sym("f") + " between them."));

    h.push("<h3>The error</h3>",
      eq(8, sym("E = ½ (" + S.y + " − t)²")), why("Zero when the answer is exactly right; the square makes too high and too low count the same. The ½ is there so that the 2 from the square cancels in (9)."));

    h.push("<h3>Backward pass: which way should each weight move?</h3>",
      '<p class="sub">We want ' + sym("∂E/∂W") + " for every weight: how much the error changes when that weight changes a little. " +
      "A weight acts on the error only through the neurons after it, so the <b>chain rule</b> multiplies the links of that chain. " +
      "Start at the output, where the error is, and walk back.</p>",
      eq(9, sym(S.d(3) + " = ∂E/∂" + S.z(3) + " = " + S.y + " − t")), why("From (8) with " + sym(S.y + " = " + S.z(3)) + ": the derivative of ½ (z − t)² with respect to z is z − t."),
      eq(10, sym(S.g(3) + " = " + S.d(3) + " " + S.at(2) + S.T)), why("From (6), " + sym(S.z(3) + " = Σ<sub>i</sub> " + sub("W", "i") + L(3) + " " + sub("ã", "i") + L(2)) +
        ", so " + sym("∂" + S.z(3) + "/∂" + sub("W", "i") + L(3) + " = " + sub("ã", "i") + L(2)) + ". Chain rule: " + sym("∂E/∂" + sub("W", "i") + L(3) + " = " + S.d(3) + " · " + sub("ã", "i") + L(2)) +
        ". A weight's gradient is the δ of the neuron it feeds times the value that entered it. For the bias that value is 1."),
      eq(11, sym("∂E/∂" + S.a(2) + " = " + S.Wb(3) + S.T + " " + S.d(3))), why("One step further back. Output i of layer 2 reaches the error through weight " + sym(sub("W", "i") + L(3)) +
        ", so " + sym("∂E/∂" + sub("a", "i") + L(2) + " = " + sub("W", "i") + L(3) + " · " + S.d(3)) + ". The bias column is left out: the constant 1 is not an output of any neuron."),
      eq(12, sym(S.d(2) + " = ∂E/∂" + S.z(2) + " = ( " + S.Wb(3) + S.T + " " + S.d(3) + " ) ⊙ f′(" + S.z(2) + ")")), why("From (5), " + sym("∂" + S.a(2) + "/∂" + S.z(2) + " = f′(" + S.z(2) + ")") +
        ": the slope of the activation function. Chain rule: (11) times that slope, neuron by neuron."),
      eq(13, sym(S.g(2) + " = " + S.d(2) + " " + S.at(1) + S.T)), why("The same reasoning as (10), one layer earlier: δ of the neuron fed, times the value that entered. A column times a row gives the whole 3 × 5 table at once."),
      eq(14, sym(S.d(1) + " = ( " + S.Wb(2) + S.T + " " + S.d(2) + " ) ⊙ f′(" + S.z(1) + ")")), why("The same reasoning as (11) and (12). Neuron i of layer 1 feeds all 3 neurons of layer 2, so its share of the error is a sum over them: " +
        sym("Σ<sub>j</sub> " + sub("W", "ji") + L(2) + " " + sub("δ", "j") + L(2)) + ". That sum is what the transposed matrix does."),
      eq(15, sym(S.g(1) + " = " + S.d(1) + " " + S.x + S.T)),
      eq(16, sym(S.g(1) + " = [ ( " + S.Wb(2) + S.T + " ( ( " + S.Wb(3) + S.T + " (" + S.y + " − t) ) ⊙ f′(" + S.z(2) + ") ) ) ⊙ f′(" + S.z(1) + ") ] " + S.x + S.T)),
      why("All in one: (9), (12) and (14) put into (15). Read from the inside out it is the walk back: the error, through " + sym(S.W(3)) +
        ", through the slope of layer 2, through " + sym(S.W(2)) + ", through the slope of layer 1, to the inputs. This is backpropagation; nothing else is in it."));

    h.push("<h3>The step</h3>",
      eq(17, sym(S.W("k") + " ← " + S.W("k") + " − η " + S.g("k")), op("for k = 1, 2, 3")), why("Gradient descent. The gradient points the way the error grows, so each weight moves a little the other way."),
      eq(18, sym("∂E/∂W = (1/B) Σ<sub>r = 1…B</sub> ∂E<sub>r</sub>/∂W")), why("Stochastic gradient descent: draw B samples at random, average their gradients, take one step (17), draw again."),
      "</section>");
    return h.join("");
  }

  function sums(W, xb, z, k, inName) {
    return lines(W.map((r, j) => sym(sub("z", j + 1) + L(k)) + " = " + r.map((w, i) => (i ? " + " : "") + pn(w) + " · " + (i ? pn(xb[i]) : "1")).join("") + " = <b>" + n3(z[j]) + "</b>")) +
      '<p class="nn-small">Each line: bias · 1, then weight · ' + inName + ", added up.</p>";
  }
  function acts(z, a, k, fn) {
    return lines(z.map((v, j) => sym(sub("a", j + 1) + L(k)) + " = f(" + n3(v) + ") = <b>" + n3(a[j]) + "</b>"));
  }
  function slopes(a, k, act) {
    return a.map(v => N.slope(v, act));
  }

  function round(r, first) {
    const fn = FN[r.activation], W = r.W, Ly = r.f.layers, D = r.b.deltas, G = r.b.grads, y = r.f.y[0], t = r.t[0], h = [];
    const name = NAMES[r.sample], raw = r.raw;
    h.push('<section class="dv-round" id="round-' + r.round + '"><h2>Round ' + r.round + ": sample " + name + (r.round > 2 ? " again" : "") + "</h2>",
      '<p class="sub">Sample ' + name + " (simulated surface): lamp " + (raw.ti * DEG).toFixed(1) + "° and camera " + (raw.to * DEG).toFixed(1) + "° from the surface normal, " +
      (raw.po * DEG).toFixed(1) + "° of turn between them; reflectance " + raw.f.toFixed(4) + " per steradian. As the network sees it: " +
      sym("x") + " = [" + r.x.map(n3).join(", ") + "], target " + sym("t") + " = " + n3(t) + ". " +
      (first ? "The weights are random numbers to begin with (biases 0)." : "The weights are the ones round " + (r.round - 1) + " ended with.") + "</p>",
      '<div class="dv-x dv-start">' + [1, 2, 3].map(k => '<span class="dv-g">' + sym(S.W(k) + " =") + mat(W[k - 1], true) + "</span>").join("") + "</div>");

    h.push("<h3>Forward</h3>",
      eq(1, sym(S.x + " ="), col(Ly[0].xb)),
      eq(2, sym(S.z(1) + " = " + S.W(1) + " " + S.x + " ="), mat(W[0], true), op("·"), col(Ly[0].xb), op("="), col(Ly[0].z)), sums(W[0], Ly[0].xb, Ly[0].z, 1, "input"),
      eq(3, sym(S.a(1) + " = f(" + S.z(1) + ") ="), col(Ly[0].a)), acts(Ly[0].z, Ly[0].a, 1, fn),
      eq(4, sym(S.z(2) + " = " + S.W(2) + " " + S.at(1) + " ="), mat(W[1], true), op("·"), col(Ly[1].xb), op("="), col(Ly[1].z)), sums(W[1], Ly[1].xb, Ly[1].z, 2, "output of layer 1"),
      eq(5, sym(S.a(2) + " = f(" + S.z(2) + ") ="), col(Ly[1].a)), acts(Ly[1].z, Ly[1].a, 2, fn),
      eq(6, sym(S.y + " = " + S.W(3) + " " + S.at(2) + " ="), mat(W[2], true), op("·"), col(Ly[2].xb), op("="), "<b>" + n3(y) + "</b>"),
      lines([sym(S.y) + " = " + W[2][0].map((w, i) => (i ? " + " : "") + pn(w) + " · " + (i ? pn(Ly[2].xb[i]) : "1")).join("") + " = <b>" + n3(y) + "</b>"]),
      "<h3>Error</h3>",
      eq(8, sym("E = ½ (" + S.y + " − t)² ="), "½ · (" + n3(y) + " − " + pn(t) + ")² = ½ · " + pn(y - t) + "² = <b>" + n3(r.b.error) + "</b>"));

    const back2 = transpose(nobias(W[2])).map(rw => rw.reduce((s, w, j) => s + w * D[2][j], 0));
    const back1 = transpose(nobias(W[1])).map(rw => rw.reduce((s, w, j) => s + w * D[1][j], 0));
    const s2 = slopes(Ly[1].a, 2, r.activation), s1 = slopes(Ly[0].a, 1, r.activation);
    h.push("<h3>Backward</h3>",
      eq(9, sym(S.d(3) + " = " + S.y + " − t ="), n3(y) + " − " + pn(t) + " = <b>" + n3(D[2][0]) + "</b>"),
      eq(10, sym(S.g(3) + " = " + S.d(3) + " " + S.at(2) + S.T + " ="), n3(D[2][0]), op("·"), rowv(Ly[2].xb), op("="), mat(G[2], true)),
      eq(11, sym(S.Wb(3) + S.T + " " + S.d(3) + " ="), col(nobias(W[2])[0]), op("·"), pn(D[2][0]), op("="), col(back2)),
      eq(12, sym(S.d(2) + " = (11) ⊙ f′(" + S.z(2) + ") ="), col(back2), op("⊙"), col(s2), op("="), col(D[1])),
      lines(s2.map((v, j) => sym("f′(" + sub("z", j + 1) + L(2) + ")") + " = " + fn.d + " with a = " + n3(Ly[1].a[j]) + " → " + n3(v) + "; " +
        sym(sub("δ", j + 1) + L(2)) + " = " + pn(back2[j]) + " · " + pn(v) + " = <b>" + n3(D[1][j]) + "</b>")),
      eq(13, sym(S.g(2) + " = " + S.d(2) + " " + S.at(1) + S.T + " ="), col(D[1]), op("·"), rowv(Ly[1].xb), op("="), mat(G[1], true)),
      '<p class="nn-small">Every entry is one product: row j, column i is ' + sym(sub("δ", "j") + L(2) + " · " + sub("ã", "i") + L(1)) + ". Top left: " +
        pn(D[1][0]) + " · 1 = " + n3(G[1][0][0]) + "; next to it: " + pn(D[1][0]) + " · " + pn(Ly[1].xb[1]) + " = " + n3(G[1][0][1]) + ".</p>",
      eq(14, sym(S.d(1) + " = ( " + S.Wb(2) + S.T + " " + S.d(2) + " ) ⊙ f′(" + S.z(1) + ") ="), mat(transpose(nobias(W[1]))), op("·"), col(D[1]), op("="), col(back1), op("⊙"), col(s1), op("="), col(D[0])),
      lines(s1.map((v, j) => sym(sub("δ", j + 1) + L(1)) + " = ( " + transpose(nobias(W[1]))[j].map((w, i) => (i ? " + " : "") + pn(w) + " · " + pn(D[1][i])).join("") + " ) · " + pn(v) +
        " = " + pn(back1[j]) + " · " + pn(v) + " = <b>" + n3(D[0][j]) + "</b>")),
      eq(15, sym(S.g(1) + " = " + S.d(1) + " " + S.x + S.T + " ="), col(D[0]), op("·"), rowv(Ly[0].xb), op("="), mat(G[0], true)),
      eq(16, sym(S.g(1) + " = [ ("), mat(transpose(nobias(W[1]))), op("· ( ("), col(nobias(W[2])[0]), op("·"), pn(y - t), op(") ⊙"), col(s2), op(") ) ⊙"), col(s1), op("] ·"), rowv(Ly[0].xb)),
      why("The same table as (15), written as one expression: every number in it came from the forward pass above."));

    h.push("<h3>Step</h3>" + '<p class="sub">Learning rate ' + sym("η") + " = " + r.rate + ". Equation (17), once for each matrix.</p>",
      [1, 2, 3].map(k => eq(17, sym(S.W(k) + " − η " + S.g(k) + " ="), mat(W[k - 1], true), op("− " + r.rate + " ·"), mat(G[k - 1], true), op("="), mat(r.after[k - 1], true))).join(""),
      lines([sym(sub("W", "11") + L(1)) + ": " + n3(W[0][0][1]) + " − " + r.rate + " · " + pn(G[0][0][1]) + " = <b>" + n3(r.after[0][0][1]) + "</b> (first neuron, first input; every other weight the same way)"]),
      '<p class="dv-check"><b>Check.</b> Sample ' + name + " asked again with the new weights, equations (2) to (8): " + sym(S.y) + " = " + n3(r.yAfter) + " (was " + n3(y) + ", target " + n3(t) +
      "), " + sym("E") + " = " + n3(r.errorAfter) + " (was " + n3(r.b.error) + ")." + (r.errorAfter < r.b.error ? " One step made this sample less wrong." : " The step was too long for this sample: a smaller learning rate helps.") + "</p></section>");
    return h.join("");
  }

  function summary(R) {
    const first = R[0], back = R.filter(r => r.sample === 0 && r.round > 1)[0], long = longRun({ activation: first.activation, rate: first.rate });
    return '<section id="summary"><h2>The rounds side by side</h2><div class="dv-table" role="region" aria-label="The rounds side by side (scrolls sideways)" tabindex="0"><table class="pp-table"><thead><tr>' +
      "<th>Round</th><th>Sample</th><th>Answer ŷ</th><th>Target t</th><th>Error E before the step</th><th>E for the same sample after it</th></tr></thead><tbody>" +
      R.map(r => "<tr><th>" + r.round + "</th><td>" + NAMES[r.sample] + "</td><td>" + n3(r.f.y[0]) + "</td><td>" + n3(r.t[0]) + "</td><td>" + n3(r.b.error) + "</td><td>" + n3(r.errorAfter) + "</td></tr>").join("") +
      "</tbody></table></div>" +
      (back ? "<p>Sample A met the network twice. In round 1 its error was " + n3(first.b.error) + "; in round " + back.round + ", after " + (back.round - 1) + " steps, " + n3(back.b.error) +
        (back.b.error < first.b.error ? ". The weights that came out of each round went into the next, and the answer moved toward the target."
          : ". Here the steps in between (for sample B) pushed it the other way: a step that helps one sample moves weights the other sample also uses. One sample at a time is a noisy guide, which is what averaging in (18) is for.") + "</p>" : "") +
      "<h3>If the rounds go on</h3><p class=\"sub\">The same two samples, A and B in turn, for 200 rounds; equations (2) to (17) each time, nothing else.</p>" +
      '<div class="dv-table" role="region" aria-label="Error after many rounds (scrolls sideways)" tabindex="0"><table class="pp-table"><thead><tr><th>Rounds done</th><th>Answer for A (target ' + n3(R[0].t[0]) +
      ")</th><th>Answer for B (target " + n3(R[1].t[0]) + ")</th><th>Mean error of A and B</th></tr></thead><tbody>" +
      long.map(r => "<tr><th>" + r.rounds + "</th><td>" + n3(r.answers[0]) + "</td><td>" + n3(r.answers[1]) + "</td><td>" + (r.error < 0.0005 && r.error > 0 ? r.error.toExponential(1).replace("-", "−") : n3(r.error)) + "</td></tr>").join("") +
      "</tbody></table></div><p>" + (long[4].error >= long[0].error ? "The error did not fall: this learning rate is too large for these samples."
        : long[4].error < 0.0005 ? "The error falls: the network now gives these two answers."
        : "The error falls, but after 200 rounds the answers are still off their targets: with this activation function and learning rate the weights move slowly, or some neurons have stopped passing anything on.") +
      " That is all it has learned. A network that has seen two samples knows two samples; the project trains on every row of a run, and judges the result on rows it was not shown.</p></section>";
  }

  function batch(R) {
    const a = R[0], act = a.activation, W = a.W, data = [R[0], R[1]];
    const g = N.batchGradients(W, data.map(r => r.x), data.map(r => r.t), act), fb = N.backward(W, N.forward(W, R[1].x, act), R[1].t, act);
    const after = N.step(W, g.grads, a.rate);
    const e = N.meanError(after, data.map(r => r.x), data.map(r => r.t), act);
    return '<section id="batch"><h2>Two samples in one step</h2>' +
      '<p class="sub">Rounds 1 and 2 took one step per sample. Equation (18) instead averages the gradients of several samples, all computed with the <b>same</b> weights, and takes one step. ' +
      "Here with the starting weights and the batch {A, B}: the gradient of A is the one from round 1; the gradient of B is computed again, with the starting weights this time.</p>" +
      [3, 2, 1].map(k => eq(18, sym(S.g(k) + " = ½ ("), mat(a.b.grads[k - 1], true), op("+"), mat(fb.grads[k - 1], true), op(") ="), mat(g.grads[k - 1], true))).join("") +
      [1, 2, 3].map(k => eq(17, sym(S.W(k) + " ←"), mat(W[k - 1], true), op("− " + a.rate + " ·"), mat(g.grads[k - 1], true), op("="), mat(after[k - 1], true))).join("") +
      "<p>Mean error of A and B before this step: " + n3(g.error) + "; after it: " + n3(e) + ". Training repeats exactly this: shuffle the samples, cut them into batches, " +
      "and for every batch run (2) to (6), (8), (9) to (15), (18), (17). One pass through all samples is an epoch.</p></section>";
  }

  function html(o) {
    const R = rounds(o);
    return general(R[0].activation) + R.map((r, k) => round(r, k === 0)).join("") + summary(R) + batch(R);
  }

  const api = { rounds: rounds, longRun: longRun, html: html, EQUATIONS: EQUATIONS,
                write: { n3: n3, pn: pn, L: L, sub: sub, S: S, sym: sym, op: op, mat: mat, col: col, rowv: rowv, eq: eq, why: why, lines: lines } };   // nn-pipeline.js writes with the same pieces
  root.OGDERIVE = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;

  /* ---- the page --------------------------------------------------------------------------------------- */
  function scrollers(box) {                                   // what scrolls sideways can be reached and scrolled with the keyboard
    box.querySelectorAll(".dv-eq, .dv-start, .dv-lines").forEach(el => {
      if (el.scrollWidth <= el.clientWidth + 1) return;
      el.tabIndex = 0;
      if (el.tagName !== "OL") el.setAttribute("role", "group");             // a list stays a list
      el.setAttribute("aria-label", (el.tagName === "OL" ? "The sums, line by line" : "Equation") + " (scrolls sideways)");
    });
  }
  api.scrollers = scrollers;
  if (typeof document === "undefined" || !document.getElementById("dv-out")) return;
  const $ = id => document.getElementById(id);
  function draw() {
    const o = { activation: $("dv-activation").value, rate: $("dv-rate").value, count: $("dv-count").value };
    $("dv-out").innerHTML = html(o);
    scrollers($("dv-out"));
    const R = rounds(o);
    $("dv-status").textContent = R.length + " rounds written out, " + FN[R[0].activation].name + ", learning rate " + R[0].rate + ".";
  }
  function start() {
    ["dv-activation", "dv-rate", "dv-count"].forEach(id => $(id).addEventListener("change", draw));
    $("dv-print").addEventListener("click", () => window.print());
    draw();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})(typeof window !== "undefined" ? window : globalThis);
