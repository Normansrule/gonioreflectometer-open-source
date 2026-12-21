/* guide.html: draws what OGGUIDE computes. No number on the page is typed in: each comes from the functions the
   tests run (docs/og/guide.js). */
(function () {
  "use strict";
  const G = window.OGGUIDE, $ = id => document.getElementById(id), still = window.matchMedia("(prefers-reduced-motion: reduce)");
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const n3 = v => (Math.abs(v) < 0.0005 ? "0.000" : v.toFixed(3)).replace("-", "−");
  const mat = (rows, label) => `<span class="gd-m" role="img" aria-label="${esc(label)}: ${rows.map(r => r.map(n3).join(", ")).join("; ")}"><table aria-hidden="true">${rows.map(r => "<tr>" + r.map(v => `<td>${n3(v)}</td>`).join("") + "</tr>").join("")}</table></span>`;
  const col = v => v.map ? Array.from(v).map(x => [x]) : [[v]];
  const rowsOf = (W, nin) => { const out = []; for (let i = 0; i < W.length / nin; i++) out.push(Array.from(W.slice(i * nin, (i + 1) * nin))); return out; };
  const sub = (s, k) => `${s}<sub>${k}</sub>`, sup = (s, k) => `${s}<sup>(${k})</sup>`;
  const line = (n, html, why) => `<div class="dv-eq gd-eq" tabindex="0"><span class="dv-n">(${n})</span><div class="dv-x">${html}</div></div>${why ? `<p class="dv-why">${why}</p>` : ""}`;
  const K = () => window.OG.tokens();
  const SHADES = ["blue", "light", "green", "red", "ink2", "ink"], DASH = [[], [6, 3], [2, 3], [8, 3, 2, 3], [1, 2], [12, 4]];

  /* A canvas laid out in screen pixels at the width it is shown (see DESIGN.md: never drawn wide and shrunk). */
  function fit(cv, aspect, least) { const dpr = Math.min(2, window.devicePixelRatio || 1), W = cv.clientWidth || 320, H = Math.max(least || 160, Math.round(W * aspect));
    if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
    const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H); return [g, W, H]; }

  function curves(cv, sets, names) {                       // loss against passes, logarithmic upward
    const [g, W, H] = fit(cv, 0.5, 200), k = K(), L = 44, R = 10, T = 12, B = 30;
    const all = sets.flat().filter(v => v > 0), lo = Math.log10(Math.max(1e-4, Math.min(...all))), hi = Math.log10(Math.max(...all, 1)), n = Math.max(...sets.map(s => s.length)) - 1 || 1;
    const X = i => L + i / n * (W - L - R), Y = v => T + (hi - Math.log10(Math.max(v, 1e-4))) / ((hi - lo) || 1) * (H - T - B);
    g.font = "12px " + k.text; g.fillStyle = k.ink2; g.strokeStyle = k.rule; g.lineWidth = 1;
    for (let e = Math.ceil(lo); e <= Math.floor(hi); e++) { const y = Y(Math.pow(10, e)); g.beginPath(); g.moveTo(L, y); g.lineTo(W - R, y); g.stroke(); g.fillText(e === 0 ? "1" : "10" + (e === -1 ? "⁻¹" : e === -2 ? "⁻²" : e === -3 ? "⁻³" : "⁻⁴"), 6, y + 4); }
    g.textAlign = "center"; g.fillText("0", L, H - 10); g.fillText(String(n), W - R - 10, H - 10); g.fillText("passes over the data", L + (W - L - R) / 2, H - 10); g.textAlign = "left";
    sets.forEach((s, j) => { g.strokeStyle = k[SHADES[j % 6]]; g.lineWidth = 2; g.setLineDash(DASH[j % 6]); g.beginPath(); s.forEach((v, i) => (i ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v)))); g.stroke(); });
    g.setLineDash([]);
    cv.setAttribute("aria-label", "Loss against passes over the data, logarithmic. " + sets.map((s, j) => (names ? names[j] + ": " : "") + "from " + s[0].toFixed(3) + " to " + s[s.length - 1].toFixed(4)).join("; ") + ".");
  }

  /* ================= 1. the small network ================= */
  const S = { net: null, data: null, curve: [], playing: 0, pick: 0 };
  const opts = () => ({ task: $("gd-task").value, act: $("gd-act").value, hidden: Array(+$("gd-layers").value).fill(+$("gd-width").value), rate: +$("gd-rate").value, seed: +$("gd-seed").value });
  function reset() { const o = opts(), t = G.TASKS[o.task]; cancelAnimationFrame(S.playing); S.playing = 0; S.data = t.data(); S.net = G.make([2].concat(o.hidden, [1]), o.act, t.out, o.seed); S.curve = [G.meanLoss(S.net, S.data)]; S.pick = Math.min(S.pick, S.data.length - 1);
    $("gd-task-say").textContent = t.say; $("gd-act-say").innerHTML = `<b>${esc(G.ACT[o.act].name)}:</b> f(z) = ${esc(G.ACT[o.act].formula)}, slope f′(z) = ${esc(G.ACT[o.act].slope)}. ${esc(G.ACT[o.act].note)}`;
    $("gd-sample").innerHTML = S.data.slice(0, 8).map(([x, y], i) => `<option value="${i}">x = (${x.map(v => +v.toFixed(2)).join(", ")}), target ${y}</option>`).join(""); $("gd-sample").value = String(S.pick); $("gd-play").textContent = "Train"; draw(); }
  function passes(k) { const o = opts(); for (let i = 0; i < k; i++) { G.epoch(S.net, S.data, o.rate); S.curve.push(G.meanLoss(S.net, S.data)); } }
  function play() { if (S.playing) { cancelAnimationFrame(S.playing); S.playing = 0; $("gd-play").textContent = "Train"; return; }
    if (still.matches) { passes(2000); draw(); return; }
    $("gd-play").textContent = "Pause";
    const tick = () => { passes(S.curve.length < 200 ? 4 : 25); draw(); if (S.curve.length < 4000 && S.curve[S.curve.length - 1] > 0.002) S.playing = requestAnimationFrame(tick); else { S.playing = 0; $("gd-play").textContent = "Train"; } };
    S.playing = requestAnimationFrame(tick); }

  function surface() {                                    // what the network answers at every point of the plane
    const cv = $("gd-surface"), [g, W, H] = fit(cv, 1, 200), k = K(), box = G.TASKS[opts().task].box, n = 36, L = S.net.sizes.length - 1, c = W / n, r = H / n;
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { const x = box[0] + (i + 0.5) / n * (box[1] - box[0]), y = box[1] - (j + 0.5) / n * (box[1] - box[0]), p = G.forward(S.net, [x, y]).a[L][0];
      g.fillStyle = window.OG.alpha(p > 0.5 ? k.light : k.blue, 0.12 + 0.7 * Math.abs(p - 0.5) * 2); g.fillRect(i * c, j * r, c + 0.5, r + 0.5); }
    const X = x => (x - box[0]) / (box[1] - box[0]) * W, Y = y => (box[1] - y) / (box[1] - box[0]) * H;
    S.data.forEach(([x, y], i) => { g.beginPath(); if (y) g.arc(X(x[0]), Y(x[1]), 6, 0, 7); else g.rect(X(x[0]) - 5, Y(x[1]) - 5, 10, 10);         // target 1: disc; target 0: square
      g.fillStyle = y ? k.light : k.blue; g.fill(); g.lineWidth = i === S.pick ? 3 : 1.5; g.strokeStyle = k.ink; g.stroke(); });
    const right = S.data.filter(([x, y]) => (G.forward(S.net, x).a[L][0] > 0.5 ? 1 : 0) === y).length;
    cv.setAttribute("aria-label", `The network's answer over the plane after ${S.curve.length - 1} passes: ${right} of ${S.data.length} points on the right side. Discs are targets of 1, squares targets of 0.`);
    $("gd-state").textContent = `After ${S.curve.length - 1} passes: loss ${S.curve[S.curve.length - 1].toFixed(4)}, ${right} of ${S.data.length} points right.`;
  }

  function diagram(pass) {                                // units as circles filled by their activation; weights as lines (dashed: negative)
    const sz = S.net.sizes, W = 560, H = 220, x = l => 40 + l * (W - 80) / (sz.length - 1), y = (l, i) => H / 2 + (i - (sz[l] - 1) / 2) * Math.min(48, (H - 40) / sz[l]);
    let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-labelledby="gd-dia-t"><title id="gd-dia-t">The network for the chosen example: ${sz.join(", ")} units from input to output. Line width is the size of a weight, dashed lines are negative weights, a unit's fill is its activation.</title>`;
    for (let l = 0; l < sz.length - 1; l++) { const Wl = S.net.W[l], big = Math.max(...Array.from(Wl).map(Math.abs), 1e-9);
      for (let i = 0; i < sz[l + 1]; i++) for (let j = 0; j < sz[l]; j++) { const w = Wl[i * sz[l] + j]; s += `<line x1="${x(l)}" y1="${y(l, j)}" x2="${x(l + 1)}" y2="${y(l + 1, i)}" stroke="var(--ink-2)" stroke-width="${(0.4 + 3 * Math.abs(w) / big).toFixed(2)}"${w < 0 ? ' stroke-dasharray="4 3"' : ""}/>`; } }
    for (let l = 0; l < sz.length; l++) for (let i = 0; i < sz[l]; i++) { const a = pass.a[l][i], f = Math.max(0, Math.min(1, Math.abs(a)));
      s += `<circle cx="${x(l)}" cy="${y(l, i)}" r="15" fill="var(--light)" fill-opacity="${(0.08 + 0.8 * f).toFixed(2)}" stroke="var(--ink)" stroke-width="1.5"/><text x="${x(l)}" y="${y(l, i) + 4}" text-anchor="middle" font-size="10" fill="var(--ink)">${n3(a).slice(0, 6)}</text>`; }
    return s + "</svg>";
  }

  function algebra() {                                    // one example through every layer and back, with the numbers the network holds now
    const [x, y] = S.data[S.pick], net = S.net, L = net.sizes.length - 1, pass = G.forward(net, x), g = G.backward(net, pass, y), act = G.ACT[net.act], rate = opts().rate; let n = 0, h = "";
    h += `<h4>Forward: input to output</h4>` + line(++n, `<span class="dv-s">${sup("a", 0)} = x =</span> ${mat(col(x), "input")}`, "The example as a column of numbers.");
    for (let l = 1; l <= L; l++) { const last = l === L;
      h += line(++n, `<span class="dv-s">${sup("z", l)} = ${sup("W", l)} ${sup("a", l - 1)} + ${sup("b", l)} =</span> ${mat(rowsOf(net.W[l - 1], net.sizes[l - 1]), "weights of layer " + l)} ${mat(col(pass.a[l - 1]), "activations of layer " + (l - 1))} <span class="op">+</span> ${mat(col(net.b[l - 1]), "biases of layer " + l)} <span class="op">=</span> ${mat(col(pass.z[l]), "z of layer " + l)}`,
        `Each row of ${sup("W", l)} is one unit: it multiplies every input by a weight, adds them up, adds its bias. ${net.sizes[l]} row(s) by ${net.sizes[l - 1]} column(s).`);
      h += line(++n, `<span class="dv-s">${sup("a", l)} = ${last ? "σ" : "f"}(${sup("z", l)}) =</span> ${mat(col(pass.a[l]), "activations of layer " + l)}`,
        last ? "Output layer: the sigmoid σ(z) = 1 / (1 + e<sup>−z</sup>) turns z into a probability between 0 and 1." : `Hidden layer ${l}: ${esc(act.name)}, f(z) = ${esc(act.formula)}, applied to each number on its own.`); }
    const p = pass.a[L][0], lossv = G.loss(net, pass, y);
    h += `<h4>Loss: how wrong</h4>` + line(++n, `<span class="dv-s">ℓ = −[ y ln p + (1 − y) ln(1 − p) ] = −[ ${y} · ln ${n3(p)} + ${1 - y} · ln ${n3(1 - p)} ] = ${n3(lossv)}</span>`, "Cross-entropy: 0 when the probability of the right answer is 1, and growing without limit as that probability goes to 0. A logarithm, because being confidently wrong should cost far more than being unsure.");
    h += `<h4>Backward: output to input</h4>` + line(++n, `<span class="dv-s">${sup("δ", L)} = ∂ℓ/∂${sup("z", L)} = p − y = ${n3(p)} − ${y} =</span> ${mat(col(g.delta[L]), "delta of the output layer")}`,
      "Derivation: ∂ℓ/∂p = (p − y) / (p (1 − p)) and ∂p/∂z = p (1 − p). Their product is p − y: the sigmoid's slope cancels the loss's denominator.");
    for (let l = L - 1; l >= 1; l--) h += line(++n, `<span class="dv-s">${sup("δ", l)} = (${sup("W", l + 1)}<sup>ᵀ</sup> ${sup("δ", l + 1)}) ⊙ f′(${sup("z", l)}) =</span> ${mat(col(g.delta[l]), "delta of layer " + l)}`,
      `Chain rule. ${sup("W", l + 1)}<sup>ᵀ</sup> sends each later unit's blame back along the weights it used; f′ = ${esc(act.slope)} is how much this unit's output moves when its z moves. ⊙ multiplies number by number.`);
    for (let l = L; l >= 1; l--) h += line(++n, `<span class="dv-s">∂ℓ/∂${sup("W", l)} = ${sup("δ", l)} ${sup("a", l - 1)}<sup>ᵀ</sup> =</span> ${mat(rowsOf(g.gW[l - 1], net.sizes[l - 1]), "gradient of the weights of layer " + l)}<span class="dv-s">, &nbsp; ∂ℓ/∂${sup("b", l)} = ${sup("δ", l)}</span>`,
      `Because ${sup("z", l)} = ${sup("W", l)} ${sup("a", l - 1)} + ${sup("b", l)}: the weight from unit j to unit i changes ${sub("z", "i")} by ${sub("a", "j")}, the bias by 1.`);
    h += `<h4>Update: one step downhill</h4>` + line(++n, `<span class="dv-s">W ← W − η · (mean of ∂ℓ/∂W over the examples), &nbsp; η = ${rate}</span>`, `Every weight moves against its gradient, by the learning rate η. “Step one pass” does exactly this once, with all ${S.data.length} examples.`);
    const worst = G.gradcheck(net, x, y);
    h += `<p class="dv-check">Check, done now in your browser: each of these gradients compared with the definition of a derivative (move one weight by 0.000001, see how the loss moves). Largest difference: ${worst.toExponential(1)}.</p>`;
    $("gd-algebra").innerHTML = h; $("gd-diagram").innerHTML = diagram(pass);
  }
  function draw() { surface(); curves($("gd-loss"), [S.curve]); algebra(); }

  function compare() {
    const o = opts(), rows = G.compare({ task: o.task, hidden: o.hidden, rate: o.rate, epochs: 2000 });
    curves($("gd-cmp"), rows.map(r => r.curves[0]), rows.map(r => r.name));
    $("gd-cmp-table").innerHTML = `<table class="tbl"><caption>${esc(G.TASKS[o.task].name)}, ${o.hidden.length} hidden layer(s) of ${o.hidden[0]}, learning rate ${o.rate}, 2000 passes, 5 starting points each. The lines in the chart are the first starting point.</caption><thead><tr><th scope="col">Activation</th><th scope="col">Line</th><th scope="col">Every point right</th><th scope="col">Passes to a loss under 0.1 (median)</th><th scope="col">Final loss (median)</th></tr></thead><tbody>` +
      rows.map((r, j) => `<tr><th scope="row">${esc(r.name)}</th><td><svg width="44" height="10" aria-hidden="true"><line x1="0" y1="5" x2="44" y2="5" stroke="var(--${["patch-blue", "light", "patch-green", "patch-red", "ink-2", "ink"][j]})" stroke-width="2.5" stroke-dasharray="${DASH[j].join(" ")}"/></svg></td><td>${r.solved} of ${r.of}</td><td>${r.median_epochs == null ? "not reached" : r.median_epochs}</td><td>${r.median_loss.toFixed(4)}</td></tr>`).join("") + "</tbody></table>";
    const best = rows.filter(r => r.solved === r.of && r.median_epochs != null).sort((a, b) => a.median_epochs - b.median_epochs)[0];
    $("gd-cmp-say").textContent = best ? `On this problem with these settings, ${best.name} got every point right from all 5 starts and was fastest (${best.median_epochs} passes). That is a statement about this problem and these settings only.` : "On this problem with these settings, no activation got every point right from all 5 starts.";
  }

  /* ================= 2. the reader, 3. the agent ================= */
  let model = null;
  function build() {
    const o = { encoding: $("gd-enc").value, act: $("gd-ract").value, hidden: Array(+$("gd-rlayers").value).fill(24), epochs: 0 }, P = window.OGGUIDE_DATA.passages;
    $("gd-enc-say").textContent = G.ENCODINGS[o.encoding].say; $("gd-rstatus").textContent = "Training the reader in your browser…"; $("gd-ask").disabled = true;
    model = G.reader(P, o); let e = 0; const total = 12;
    const go = () => { model.step(); e++; curves($("gd-rloss"), [model.curve]); $("gd-rstatus").textContent = `Pass ${e} of ${total}: mean loss ${model.curve[e - 1].toFixed(3)}.`;
      if (e < total) setTimeout(go, 0); else { const s = G.score(model);
        $("gd-rstatus").textContent = `Trained: ${P.length} passages, ${model.enc.size} inputs, ${o.hidden.length} hidden layer(s) of 24 (${G.ACT[o.act].name}), ${model.set.length} practice lines, ${total} passes. On ${s.n} passages with half their words removed at random (not practised on): right passage first ${Math.round(100 * s.top1)} %, in the first three ${Math.round(100 * s.top3)} %.`;
        $("gd-ask").disabled = false; answer(); } };
    setTimeout(go, 30);
  }

  function answer() {
    if (!model) return; const a = G.ask(model, $("gd-q").value), r = a.result; let n = 0, h = "";
    $("gd-answer").innerHTML = `<p class="gd-say">${esc(a.answer)}</p>` + (a.sources.length ? `<ul class="gd-src">${a.sources.map(p => `<li><a href="${esc(p.url)}">${esc(p.title)}</a> <span class="nn-small">(wiki: ${esc(p.page)})</span>${a.sources.length > 1 ? "<br>" + esc(p.text) : ""}</li>`).join("")}</ul>` : "");
    $("gd-steps").innerHTML = a.steps.map(s => `<li><b>${esc(s.name)}</b> ${esc(s.say)}</li>`).join("");
    $("gd-context").innerHTML = a.context.map(c => `<tr><th scope="row">${esc(c.part)}</th><td>${c.words}</td><td>${c.text.map(esc).join("<br>")}</td></tr>`).join("");
    $("gd-tool").textContent = a.tool;
    if (a.tool !== "lookup") h = `<h3>The calculation</h3>` + r.steps.map(s => line(++n, `<span class="dv-s">${esc(s[0])}: &nbsp; ${esc(s[1])}</span>`, esc(s[2]))).join("");
    else if (!r.x.length) h = `<p class="dv-check">No word of the question is in the reader's vocabulary, so there is no input vector and nothing was computed.</p>`;
    else {
      const net = model.net, L = net.sizes.length - 1, V = model.enc.vocab;
      h += `<h3>1 · Words</h3><table class="tbl"><thead><tr><th scope="col">Word kept (after dropping filler words and endings)</th><th scope="col">Known</th><th scope="col">Weight</th></tr></thead><tbody>${r.tokens.map(t => `<tr><td>${esc(t.token)}</td><td>${t.known ? "yes" : "no: ignored"}</td><td>${t.known ? t.weight.toFixed(3) : ""}</td></tr>`).join("")}</tbody></table>`;
      h += `<h3>2 · Encoding</h3>` + line(++n, `<span class="dv-s">x has ${model.enc.size} entries; ${r.x.length} are not 0: ${r.x.slice(0, 8).map(([i, v]) => `${sub("x", V ? esc(V[i]) : i)} = ${n3(v)}`).join(", ")}${r.x.length > 8 ? ", …" : ""}</span>`,
        esc(G.ENCODINGS[model.encoding].say) + (model.encoding === "tfidf" ? ` Weight of a word = ln((1 + ${model.passages.length}) / (1 + passages that use it)) + 1; the vector is divided by its length ${n3(r.length)}.` : ""));
      r.layers.forEach((ly, l) => { h += `<h3>3 · Hidden layer ${l + 1}</h3>` + line(++n, `<span class="dv-s">${sup("a", l + 1)} = f(${sup("W", l + 1)} ${sup("a", l)} + ${sup("b", l + 1)}), &nbsp; f = ${esc(G.ACT[model.act].name)}; first 8 of ${ly.a.length}: ${ly.a.slice(0, 8).map(n3).join(", ")}</span>`,
        `${sup("W", l + 1)} has ${net.sizes[l + 1]} rows and ${net.sizes[l]} columns. The same arithmetic as in the small network above, with more numbers.`) +
        `<div class="gd-bars" role="img" aria-label="The ${ly.a.length} activations of hidden layer ${l + 1}: ${ly.a.map(v => v.toFixed(2)).join(", ")}">${ly.a.map(v => `<span style="height:${Math.round(4 + 30 * Math.min(1, Math.abs(v)))}px" class="${v < 0 ? "neg" : ""}"></span>`).join("")}</div>`; });
      const m = Math.max(...Array.from(r.z)), lse = m + Math.log(Array.from(r.z).reduce((s, v) => s + Math.exp(v - m), 0));
      h += `<h3>4 · Output: a score, then a log-probability, for each of ${model.passages.length} passages</h3>` + line(++n, `<span class="dv-s">${sub("ln p", "k")} = ${sub("z", "k")} − ln Σ<sub>j</sub> e<sup>${sub("z", "j")}</sup> = ${sub("z", "k")} − ${n3(lse)}</span>`,
        "Log-softmax. Subtracting the same number from every score makes the probabilities add up to 1. Working in logarithms keeps the arithmetic exact when a probability is tiny, and makes the loss simply −ln p of the right passage.") +
        `<table class="tbl"><caption>The five most probable passages</caption><thead><tr><th scope="col">Passage</th><th scope="col">Score z</th><th scope="col">ln p</th><th scope="col">p = e<sup>ln p</sup></th></tr></thead><tbody>${r.top.map(t => `<tr><th scope="row">${esc(t.passage.title)} <span class="nn-small">(${esc(t.passage.page)})</span></th><td>${n3(t.z)}</td><td>${n3(t.logp)}</td><td>${(100 * t.p).toFixed(1)} %</td></tr>`).join("")}</tbody></table>`;
      h += `<h3>5 · Decode</h3>` + line(++n, `<span class="dv-s">p = e<sup>ln p</sup> = e<sup>${n3(r.top[0].logp)}</sup> = ${n3(r.top[0].p)} ${r.sure ? "≥" : "<"} ${G.SURE}</span>`,
        r.sure ? "The largest probability is over the threshold, so that passage is quoted, word for word, with its source." : "The largest probability is under the threshold, so the agent says it is not sure and lists the closest passages instead of quoting one.");
      h += `<h3>6 · How it learned (one practice line)</h3>` + line(++n, `<span class="dv-s">ℓ = −${sub("ln p", "y")}, &nbsp; ${sup("δ", L)} = p − onehot(y), &nbsp; ${sup("δ", "l")} = (${sup("W", "l+1")}<sup>ᵀ</sup> ${sup("δ", "l+1")}) ⊙ f′(${sup("z", "l")}), &nbsp; W ← W − ${model.rate} · δ aᵀ</span>`,
        `The same backward pass as in the small network; only the first line differs: for a softmax output, ∂ℓ/∂${sub("z", "k")} = ${sub("p", "k")} − 1 for the right passage and ${sub("p", "k")} for every other. If this question's first passage were the right one, its entry would be ${n3(r.top[0].p - 1)}.`);
    }
    $("gd-maths").innerHTML = h;
  }

  function start() {
    const fill = (id, obj, key) => { $(id).innerHTML = Object.keys(obj).map(k => `<option value="${k}">${esc(obj[k][key])}</option>`).join(""); };
    fill("gd-task", G.TASKS, "name"); fill("gd-act", G.ACT, "name"); fill("gd-ract", G.ACT, "name"); fill("gd-enc", G.ENCODINGS, "name");
    ["gd-task", "gd-act", "gd-layers", "gd-width", "gd-rate", "gd-seed"].forEach(id => $(id).addEventListener("change", reset));
    $("gd-sample").addEventListener("change", e => { S.pick = +e.target.value; draw(); });
    $("gd-play").addEventListener("click", play); $("gd-step").addEventListener("click", () => { passes(1); draw(); }); $("gd-reset").addEventListener("click", reset);
    $("gd-compare").addEventListener("click", compare);
    ["gd-enc", "gd-ract", "gd-rlayers"].forEach(id => $(id).addEventListener("change", build));
    $("gd-form").addEventListener("submit", e => { e.preventDefault(); answer(); });
    document.querySelectorAll("[data-q]").forEach(b => b.addEventListener("click", () => { $("gd-q").value = b.dataset.q; answer(); $("gd-answer").scrollIntoView({ block: "nearest" }); }));
    $("gd-rules").innerHTML = G.RULES.map(r => `<li>${esc(r)}</li>`).join(""); $("gd-tools").innerHTML = G.TOOLS.map(t => `<tr><th scope="row">${esc(t.name)}</th><td>${esc(t.when)}</td><td>${esc(t.does)}</td></tr>`).join("");
    $("gd-acts").innerHTML = Object.keys(G.ACT).map(k => `<tr><th scope="row">${esc(G.ACT[k].name)}</th><td>${esc(G.ACT[k].formula)}</td><td>${esc(G.ACT[k].slope)}</td><td>${esc(G.ACT[k].note)}</td></tr>`).join("");
    window.addEventListener("og:theme", () => { draw(); if (model) curves($("gd-rloss"), [model.curve]); });
    let wide = $("gd-surface").clientWidth; new ResizeObserver(() => { if ($("gd-surface").clientWidth !== wide) { wide = $("gd-surface").clientWidth; draw(); } }).observe($("gd-surface").parentElement);
    reset(); compare(); build();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
