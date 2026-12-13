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
  /* Keyboard access to boxes that scroll sideways (WCAG 2.1.1): while such a box overflows and holds nothing focusable,
     it takes a tab stop itself; arrow keys then scroll it. The tab stop goes again when the box fits. */
  function scrollFocus(boxes) {
    boxes.forEach(b => {
      const mine = b.dataset.scrollFocus === "1", over = b.scrollWidth > b.clientWidth + 1 || b.scrollHeight > b.clientHeight + 1;
      if (over && !b.hasAttribute("tabindex") && !b.querySelector("a[href], button, input, select, textarea, summary, [tabindex]")) { b.setAttribute("tabindex", "0"); b.dataset.scrollFocus = "1"; }
      else if (mine && !over) { b.removeAttribute("tabindex"); delete b.dataset.scrollFocus; }
    });
  }
  const SCROLLERS = ".scrollx, .eq, .eq p, pre, .dv-table, .in-table-wrap, .sheet-scroll, .xr-log";
  const scan = () => scrollFocus([...document.querySelectorAll(SCROLLERS)]);
  let scanT = 0; const later = () => { clearTimeout(scanT); scanT = setTimeout(scan, 150); };
  if (document.readyState === "complete") scan(); else window.addEventListener("load", () => { scrollFocus([...document.querySelectorAll(SCROLLERS)]); setTimeout(scan, 1500); });   /* again once equations are typeset */
  window.addEventListener("resize", later);
  const bar = document.querySelector("header.bar");
  if (bar && typeof ResizeObserver === "function") new ResizeObserver(() => document.documentElement.style.setProperty("--bar-h", bar.offsetHeight + "px")).observe(bar);
})();
