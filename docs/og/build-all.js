/* docs/build.html, "Every step, in order": the whole checklist (.github/phases.yml through tools/build_book.py),
   stage by stage: what you need, what to do, how to check it, what to do if it fails. */
(function () {
  "use strict";
  const B = window.BOOK, root = document.getElementById("every-list");
  if (!B || !B.all || !root) return;
  if (/[?&]print\b/.test(location.search)) { document.getElementById("every").hidden = true; return; }
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const list = (title, items, tag, cls) => items.length ? `<div class="ev-part ${cls}"><h5>${title}</h5><${tag}>${items.map(x => `<li>${x}</li>`).join("")}</${tag}></div>` : "";
  const step = s => `<article class="ev-step" id="step-${esc(s.id)}" data-text="${esc((s.id + " " + s.title + " " + s.needs.concat(s.do, s.verify, s.fail).join(" ")).replace(/<[^>]+>/g, " ").toLowerCase())}">
    <h4><a href="#step-${esc(s.id)}">${esc(s.id)}</a> ${esc(s.title)} <small>${esc(s.time)}${s.wait ? " · wait " + esc(s.wait) : ""}</small></h4>
    ${list("You need", s.needs, "ul", "need")}${list("Do", s.do, "ol", "do")}${list("Check", s.verify, "ul", "check")}${list("If it fails", s.fail, "ul", "fail")}
    ${s.record ? `<p class="ev-rec"><b>Then:</b> ${s.record}</p>` : ""}</article>`;
  let total = 0;
  root.innerHTML = B.all.map(st => { const n = st.milestones.reduce((a, m) => a + m.steps.length, 0); total += n;
    return `<details class="ev-stage" id="stage-${esc(st.stage)}"><summary><span class="ev-no">${esc(st.stage.slice(0, 2))}</span> <span class="ev-t">${esc(st.title)}</span> <span class="ev-c">${n} steps</span></summary>
      ${st.safety ? `<p class="ev-safe"><b>Safety:</b> ${st.safety}</p>` : ""}
      ${st.milestones.map(m => `<section class="ev-ms"><h3>${esc(m.id)} · ${esc(m.title)}</h3>${m.goal ? `<p class="ev-goal">${m.goal}</p>` : ""}${m.steps.map(step).join("")}</section>`).join("")}</details>`; }).join("");
  const stages = [...root.querySelectorAll("details")], steps = [...root.querySelectorAll(".ev-step")], out = document.getElementById("every-n");
  out.textContent = total + " steps in " + stages.length + " stages";
  document.getElementById("every-q").addEventListener("input", e => {
    const q = e.target.value.trim().toLowerCase(); let hit = 0;
    steps.forEach(s => { const on = !q || s.dataset.text.includes(q); s.hidden = !on; if (on) hit++; });
    root.querySelectorAll(".ev-ms").forEach(m => { m.hidden = !m.querySelector(".ev-step:not([hidden])"); });
    stages.forEach(d => { const any = !!d.querySelector(".ev-step:not([hidden])"); d.hidden = !any; d.open = !!q && any; });
    out.textContent = q ? hit + " of " + total + " steps match" : total + " steps in " + stages.length + " stages";
  });
  const all = document.getElementById("every-open");
  all.addEventListener("click", () => { const open = all.textContent === "Open all"; stages.forEach(d => { d.open = open; }); all.textContent = open ? "Close all" : "Open all"; });
  function jump() { const m = /^#(step|stage)-[\w.-]+$/.test(location.hash) && document.getElementById(location.hash.slice(1));
    if (m) { const d = m.closest("details") || m; d.open = true; m.scrollIntoView({ block: "start" }); } }
  window.addEventListener("hashchange", jump); jump();
})();
