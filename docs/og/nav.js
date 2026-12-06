/* Site menus (tools/site_nav.py). They open and close as plain HTML; this only adds: Escape closes and gives the
   focus back, a click or a Tab outside closes, one menu open at a time in browsers without the `name` attribute,
   and the bar's height for the row of page sections under it. SPDX-License-Identifier: GPL-3.0-or-later */
(function () {
  "use strict";
  const menus = () => Array.from(document.querySelectorAll(".sn details"));
  const closeAll = except => menus().forEach(d => { if (d !== except) d.open = false; });
  document.addEventListener("toggle", e => { if (e.target.matches && e.target.matches(".sn details") && e.target.open) closeAll(e.target); }, true);
  document.addEventListener("click", e => { if (!e.target.closest || !e.target.closest(".sn details")) closeAll(null); });
  document.addEventListener("focusin", e => { if (!e.target.closest || !e.target.closest(".sn details")) closeAll(null); });
  document.addEventListener("keydown", e => {
    if (e.key !== "Escape") return;
    const open = menus().find(d => d.open); if (!open) return;
    open.open = false; open.querySelector("summary").focus();
  });
  const bar = document.querySelector("header.bar");
  if (bar && typeof ResizeObserver === "function") new ResizeObserver(() => document.documentElement.style.setProperty("--bar-h", bar.offsetHeight + "px")).observe(bar);
})();
