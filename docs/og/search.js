/* Site search (tools/site_nav.py writes the header's button and dialog, and the list in site-index.js).
   Type words: pages, their sections and build steps that hold every word are listed, names before text. "/" opens it from anywhere,
   the arrow keys move, Enter opens, Escape closes. OGSEARCH.find() needs no page, so the tests run it in Node.
   SPDX-License-Identifier: GPL-3.0-or-later */
(function (root) {
  "use strict";
  const MOST = 12;
  function find(index, query) {
    const words = String(query || "").toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) return [];
    const scored = [];
    index.forEach((row, at) => {
      const title = row.t.toLowerCase(), names = title + " " + (row.p || "").toLowerCase() + " " + row.g.toLowerCase(), all = names + " " + (row.x || "").toLowerCase();
      if (!words.every(w => all.indexOf(w) >= 0)) return;
      let score = row.k === "page" ? 0 : 10;                                 // pages before their sections
      if (!words.every(w => title.indexOf(w) >= 0)) score += 5;              // found only through the page's or the menu's name
      if (!words.every(w => names.indexOf(w) >= 0)) score += 20;             // found only in the text: after everything found by name
      if (title.indexOf(words[0]) !== 0) score += 2;                         // titles that start with the first word come first
      scored.push([score, at, row]);
    });
    return scored.sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, MOST).map(s => s[2]);
  }
  root.OGSEARCH = { find: find, MOST: MOST };
  if (typeof module !== "undefined" && module.exports) module.exports = root.OGSEARCH;

  if (typeof document === "undefined") return;
  const dialog = document.getElementById("sn-search");
  if (!dialog || typeof dialog.showModal !== "function") return;
  const input = document.getElementById("sn-q"), list = document.getElementById("sn-results"), status = document.getElementById("sn-status");
  let rows = [], at = -1;
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  function mark(i) {
    at = i;
    list.querySelectorAll("[role=option]").forEach((o, k) => o.setAttribute("aria-selected", k === i ? "true" : "false"));
    if (i >= 0) { input.setAttribute("aria-activedescendant", "sn-o" + i); list.children[i].scrollIntoView({ block: "nearest" }); }
    else input.removeAttribute("aria-activedescendant");
  }
  function draw() {
    rows = find(root.OG_INDEX || [], input.value);
    list.innerHTML = rows.map((r, i) => '<li role="presentation"><a id="sn-o' + i + '" role="option" aria-selected="false" href="' + esc(r.u) + '" tabindex="-1"><b>' + esc(r.t) + "</b><span>" +
      esc(r.k === "page" ? r.g + " · page" : r.u.indexOf("#step-") > 0 ? r.p : r.p + " · section") + "</span></a></li>").join("");
    status.textContent = !input.value.trim() ? "" : rows.length ? rows.length + (rows.length === 1 ? " result" : " results") : "Nothing found. The search looks at pages, their sections and the build steps: try one word, for example wiring, bearing or passport.";
    mark(rows.length ? 0 : -1);
  }
  function open() { document.querySelectorAll(".sn details[open]").forEach(d => { d.open = false; }); input.value = ""; draw(); dialog.showModal(); input.focus(); }
  document.querySelectorAll("[data-search]").forEach(b => b.addEventListener("click", open));
  document.addEventListener("keydown", e => {
    const t = e.target, typing = t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));
    if (e.key === "/" && !typing && !e.ctrlKey && !e.metaKey && !e.altKey && !dialog.open) { e.preventDefault(); open(); }
  });
  input.addEventListener("input", draw);
  input.addEventListener("keydown", e => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); if (rows.length) mark((at + (e.key === "ArrowDown" ? 1 : rows.length - 1)) % rows.length); }
    else if (e.key === "Enter") { e.preventDefault(); if (at >= 0) { dialog.close(); location.href = rows[at].u; } }
    else if (e.key === "Escape") { e.preventDefault(); dialog.close(); }       // a search field would first only empty itself
  });
  list.addEventListener("click", e => { if (e.target.closest("a")) dialog.close(); });
  dialog.addEventListener("click", e => { if (e.target === dialog) dialog.close(); });                  // a click on the dimmed page closes
})(typeof window !== "undefined" ? window : globalThis);
