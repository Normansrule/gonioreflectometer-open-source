/* OpenGonio control app. Talks to opengonio/app/server.py; every number shown comes from the server.
   SPDX-License-Identifier: GPL-3.0-or-later */
(function () {
  const $ = id => document.getElementById(id);
  /* A phone pairs with /?pair=<code>; the server has set the cookie by now. Take the code out of the address bar
     (a screenshot or the share sheet would pass it on); the rest of the address stays. */
  const withoutPair = (search, path, hash) => { const q = new URLSearchParams(search); q.delete("pair"); const s = q.toString(); return path + (s ? "?" + s : "") + hash; };
  if (new URLSearchParams(location.search).has("pair")) history.replaceState(null, "", withoutPair(location.search, location.pathname, location.hash));
  const ORDER = ["M4", "M3", "M2", "M1"];
  const NAMES = { M4: "Lamp arm", M3: "Table", M2: "Tilt", M1: "Spin" };
  const PLAN_INFO = {
    mirror: { label: "Mirror sweep", param: "Specular angle θ", min: 10, max: 80, value: 40, step: 1,
              help: "Holds the lamp at 2θ and sweeps the table 3° either side in 0.2° steps: 31 shots, plus a reference shot before and after. The peak shows the table's real zero." },
    inplane: { label: "In-plane grid", param: "Step", min: 5, max: 40, value: 10, step: 5,
               help: "Every reachable pair of incidence and reflection angles from 0° to 80° in the plane of the lamp and camera." },
    isotropic: { label: "Isotropic", param: "Step", min: 10, max: 45, value: 15, step: 5, tilt: true,
                 help: "Out-of-plane poses for materials that look the same turned any way. Needs the tilt axis." },
    adaptive: { label: "Adaptive", param: "Finest spacing", min: 7.5, max: 30, value: 15, step: 7.5, tilt: true,
                help: "The isotropic poses every 30° first, then extra poses at 15° and 7.5° only between neighbours whose values differ by more than a fifth. The number of shots is known pass by pass. Needs the tilt axis." },
    active: { label: "Active", param: "Shots", unit: "", min: 48, max: 256, value: 96, step: 16, tilt: true,
              help: "32 fixed directions first. Then five small networks, trained on the shots so far, choose 16 more at a time where they disagree most, until the shots are spent. Tried on the simulated machine only. Needs the tilt axis." },
  };
  let S = null, target = {}, dirty = new Set(), plan = "mirror", shownRun = null, offline = false, poll = 0, lastJob = null;
  const shown = { M4: 90, M3: 0 };                      // the drawn pose eases toward the reported one
  const springs = { M4: OG.spring(90, 160, 25), M3: OG.spring(0, 160, 25) };

  async function api(path, body) {
    const opt = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
    let r;
    try { r = await fetch(path, opt); } catch (e) { offline = true; render(); throw e; }
    offline = false;
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { const err = new Error(j.error || r.statusText); err.kind = j.kind; throw err; }
    return j;
  }
  let dismissed = "";
  function say(msg) { $("banner-text").innerHTML = codeify(msg || ""); $("banner").hidden = !msg; }
  const codeify = t => esc(t).replace(/`([^`]+)`/g, "<code>$1</code>");
  const ACT_NAMES = { "/api/home": "Home all", "/api/move": "Move", "/api/stop": "STOP", "/api/light": "Light",
    "/api/connect": "Connect", "/api/disconnect": "Disconnect", "/api/run": "Capture", "/api/spectral": "Spectral reading",
    "/api/fit": "Material fitted", "/api/reference": "Reference check", "/api/simslip": "Simulated slip" };
  async function act(path, body, after) {
    const what = ACT_NAMES[path] || path;
    try { const r = await api(path, body); say(""); log(describe(path, body), "ok"); if (after) after(r); }
    catch (e) { if (!offline) { say(e.message); log(`${what} refused: ${e.message}`, "block"); } }
    await refresh();
  }
  function describe(path, body) {
    if (path === "/api/move") return "Moved to " + Object.entries(body.pose).map(([k, v]) => `${k} ${(+v).toFixed(1)}°`).join(", ");
    if (path === "/api/light") return `${body.name === "white" ? "White lamp" : body.name} ${body.on ? "on" : "off"}`;
    if (path === "/api/connect") return body.mode === "sim" ? `Connected to the simulator (${body.material})` : "Connected over USB";
    if (path === "/api/simslip") return body.lost_deg ? `Simulator: the table will lose ${Math.abs(body.lost_deg)}° on its next move`
      : body.creep_pct ? `Simulator: belts creep ${body.creep_pct} % of travel` : "Simulator: slip off";
    if (path === "/api/run") return `Capture started: ${PLAN_INFO[body.plan].label.toLowerCase()}`;
    return ACT_NAMES[path] || path;
  }

  /* ---------- session log: what happened, newest first (this browser only) ---------- */
  const events = [];
  function log(text, kind = "open") {
    events.unshift({ t: new Date(), text, kind }); events.length = Math.min(events.length, 40);
    const ol = $("log"); if (!ol) return;
    ol.innerHTML = events.map(e => `<li><time>${e.t.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}</time>` +
      `<span class="patch ${e.kind}" aria-hidden="true"></span><span>${codeify(e.text)}</span></li>`).join("");
    scanScroll();
  }

  /* ---------- state ---------- */
  async function refresh() {
    try { S = await api("/api/state"); } catch (e) { S = S || null; }
    render();
    const sig = S ? JSON.stringify([S.mode, S.devices]) : "";
    if (sig !== scrollSig) { scrollSig = sig; scanScroll(); }
    clearTimeout(poll);
    poll = setTimeout(refresh, S && S.job && S.job.status === "running" ? 400 : 2000);
  }

  function render() {
    $("app").setAttribute("aria-busy", "false");
    $("loading").hidden = !!S || offline;
    if (offline) {
      $("loading").hidden = false; $("loading").textContent = "The app's server isn't answering. Restart it with: opengonio app";
      setConn("block", "Server stopped"); return;
    }
    if (!S) return;
    const on = S.mode !== "disconnected", running = S.job && S.job.status === "running";
    $("connect").hidden = on; $("controls").hidden = !on; $("exhibit").hidden = !on; $("runs").hidden = !on; $("results").hidden = !on;
    $("sensors").hidden = !on; $("devices").hidden = !on;
    $("disconnect").hidden = !on; $("tabbar").hidden = !on;
    if (on) document.body.dataset.tab = tab; else delete document.body.dataset.tab;       // phones: one section at a time (app.css)
    guide(on, running);
    document.body.classList.toggle("busy", !!running);
    renderDevices();
    if (!on) { setConn("open", "Not connected"); fillMaterials(); return; }
    setConn(running ? "lamp live" : S.mode === "sim" ? "sim" : "ok",
      (S.mode === "sim" ? `Simulated machine · ${S.material}` : "Machine over USB · untested") + (running ? " · capturing" : ""));
    if (S.last_error && S.last_error !== dismissed && $("banner").hidden) say(S.last_error);
    renderAxes(running); renderLights(running); renderPose(); renderAngles(); renderRun(running); renderSensors(running); renderTrust(running);
    trackJob();
  }

  /* ---------- what to do next: Connect, Home, Capture, Result ---------- */
  let tab = "move";
  /* Keyboard access to boxes that scroll sideways (WCAG 2.1.1): while such a box overflows and holds nothing focusable,
     it takes a tab stop itself; arrow keys then scroll it. The tab stop goes again when the box fits. */
  function scrollFocus(boxes) {
    boxes.forEach(b => {
      const mine = b.dataset.scrollFocus === "1", over = b.scrollWidth > b.clientWidth + 1 || b.scrollHeight > b.clientHeight + 1;
      if (over && !b.hasAttribute("tabindex") && !b.querySelector("a[href], button, input, select, textarea, summary, [tabindex]")) { b.setAttribute("tabindex", "0"); b.dataset.scrollFocus = "1"; }
      else if (mine && !over) { b.removeAttribute("tabindex"); delete b.dataset.scrollFocus; }
    });
  }
  function scanScroll() { scrollFocus([...document.querySelectorAll(".devices, .scrollx, pre, .log")]); }   // a declaration: callable from log() above
  window.addEventListener("resize", () => { clearTimeout(scanScroll.t); scanScroll.t = setTimeout(scanScroll, 150); });
  let scrollSig = "";                            /* the device strip fills in after the first status: look again when it changes */
  function showTab(name) { tab = name; document.body.dataset.tab = name; if (name === "result") delete $("tabbar").querySelector('[data-tab="result"]').dataset.new;
    $("tabbar").querySelectorAll("button").forEach(b => b.setAttribute("aria-current", String(b.dataset.tab === name))); }
  $("tabbar").addEventListener("click", e => { const b = e.target.closest("button[data-tab]"); if (b) { showTab(b.dataset.tab); window.scrollTo(0, 0); } });
  function reveal(id, name) { showTab(name); const el = $(id); el.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); el.focus({ preventScroll: true }); }
  let nextDo = null, since = null;
  $("next-go").addEventListener("click", () => { if (nextDo) nextDo(); });
  /* ---- first-run tour: names each panel; offered once, never opened by itself ---- */
  const TOUR = [
    { target: "devices", tab: null, title: "What is connected",
      text: "One tile per device: motion board, camera, lamp, sensor, button hub. Each says its state in words, such as Simulated, Connected or Not built yet. Stop in the header, or Esc, ends motion and the run at once." },
    { target: "guide", tab: null, title: "What to do next",
      text: "Four steps: Connect, Home, Capture, Result. The sentence says what comes next and the button beside it does it. You can ignore it and use the panels directly." },
    { target: "controls", tab: "move", title: "Move and light",
      text: "A slider per axis moves it once the axes are homed. Home all sends each axis to its switch. The lamp switch is here; the colour bank is shown as blocked and cannot be switched." },
    { target: "exhibit", tab: "view", title: "Where it points",
      text: "The top view shows the lamp arm, the sample and the camera at the current pose, with the angles the measurement uses. The camera frame is beside it." },
    { target: "runs", tab: "capture", title: "Capture",
      text: "Choose a plan and run it: the app moves to every pose itself. Run quality reads the last capture, and every capture stays in the list of earlier runs." },
    { target: "results", tab: "result", title: "Result",
      text: "What the chosen run gave: its curve with a PASS, WARN or FAIL verdict, the fitted material, and a passport that names the finish and says which directions to measure next." },
    { target: "sensors", tab: "more", title: "More tools",
      text: "Folded away until you need them: how far the position can be trusted, the physics twin, the spectral sensor and the session log." },
  ];
  let tourAt = 0, tourWas = null;                             // the tab and the More fold as they were before the tour
  const tourSeen = () => { try { return localStorage.getItem("opengonio-tour") === "seen"; } catch (e) { return true; } };   // private window: do not nag
  function tourOffer() {                                      // called when a machine is connected: an offer, not the tour itself
    $("tour-open").hidden = false;
    $("tour-offer").hidden = tourSeen();
  }
  function tourMark(id) { document.querySelectorAll(".tour-on").forEach(e => e.classList.remove("tour-on")); if (id) $(id).classList.add("tour-on"); }
  function tourShow(i) {
    tourAt = Math.max(0, Math.min(TOUR.length - 1, i));
    if (!$("tour").open) tourWas = { tab, more: $("more").open };
    const st = TOUR[tourAt], el = $(st.target);
    if (st.tab) showTab(st.tab);
    if (st.target === "sensors") $("more").open = true;
    tourMark(st.target);
    el.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    $("tour-n").textContent = `Step ${tourAt + 1} of ${TOUR.length}`;
    $("tour-h").textContent = st.title; $("tour-text").textContent = st.text;
    $("tour-back").disabled = tourAt === 0;
    $("tour-next").textContent = tourAt === TOUR.length - 1 ? "Done" : "Next";
    if (!$("tour").open) $("tour").showModal();
    $("tour-h").focus();                                      // read out on every step
  }
  $("tour-start").addEventListener("click", () => tourShow(0));
  $("tour-open").addEventListener("click", () => tourShow(0));
  $("tour-dismiss").addEventListener("click", () => { try { localStorage.setItem("opengonio-tour", "seen"); } catch (e) { /* not kept */ } $("tour-offer").hidden = true; $("tour-open").focus(); });
  $("tour-back").addEventListener("click", () => tourShow(tourAt - 1));
  $("tour-next").addEventListener("click", () => { if (tourAt === TOUR.length - 1) $("tour").close(); else tourShow(tourAt + 1); });
  $("tour-close").addEventListener("click", () => $("tour").close());
  $("tour").addEventListener("close", () => {                 // Done, Skip and Esc all end here
    tourMark(null); try { localStorage.setItem("opengonio-tour", "seen"); } catch (e) { /* not kept */ }
    if (tourWas) { $("more").open = tourWas.more; showTab(tourWas.tab); tourWas = null; window.scrollTo(0, 0); }   // leave the page as it was found
    $("tour-offer").hidden = true; $("tour-open").focus();
  });

  function guide(on, running) {
    $("guide").hidden = false;
    const axes = on ? Object.values(S.axes).filter(a => a.installed) : [], homed = axes.length > 0 && axes.every(a => a.homed);
    if (on) tourOffer(); else { $("tour-open").hidden = true; $("tour-offer").hidden = true; }
    if (!on) since = null; else if (since === null) since = Date.now() / 1000 - 2;          // a run from before this connection is not "your result"
    const ran = on && S.job && S.job.status === "finished" && S.job.started >= since;
    const at = !on ? "connect" : !homed ? "home" : !ran ? "capture" : "result", order = ["connect", "home", "capture", "result"];
    $("steps").querySelectorAll("li").forEach(li => { const k = order.indexOf(li.dataset.step), here = li.dataset.step === at;
      li.classList.toggle("done", k < order.indexOf(at)); if (here) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current"); });
    let text, label = "";
    if (at === "connect") text = "Start here: choose the simulated machine to try everything, or this machine over USB.";
    else if (running) text = `Capturing: ${S.job.done} of ${S.job.total} shots. STOP ends it at once.`;
    else if (at === "home") { text = "Next: home the axes. Each one moves to its switch, so the app knows where it is. Keep hands clear."; label = "Home all"; nextDo = () => $("home").click(); }
    else if (at === "capture") { text = "Next: choose a plan and run it. The app moves to every pose itself; there is nothing to set first."; label = "Go to Capture"; nextDo = () => reveal("run", "capture"); }
    else { text = "Done: the curve, the material and the passport are under Result. Run another plan, or open an earlier run."; label = "See the result"; nextDo = () => reveal("h-results", "result"); }
    if ($("next").textContent !== text) $("next").textContent = text;                    // a status region: say it once, not every poll
    $("next-go").hidden = !label || !!running; if (label) $("next-go").textContent = label;
  }
  try { $("more").open = localStorage.getItem("opengonio-more") === "1"; } catch (e) { /* private window: closed */ }
  $("more").addEventListener("toggle", () => { try { localStorage.setItem("opengonio-more", $("more").open ? "1" : "0"); } catch (e) { /* not kept */ } });

  /* ---------- devices: what the app talks to, from the server (simulated / connected / not built) ---------- */
  const STATUS = { simulated: ["sim", "Simulated"], connected: ["ok", "Connected"], standby: ["open", "Standby"], offline: ["open", "Offline"],
    not_built: ["open", "Not built yet"], not_in_app: ["open", "Not in the app yet"] };
  function renderDevices() {
    const d = S.devices || [], key = JSON.stringify(d); if (renderDevices.key === key) return; renderDevices.key = key;
    $("devices").innerHTML = d.map(x => { const [k, w] = STATUS[x.status] || ["open", x.status];
      return `<div class="dev ${x.status}"><span class="dev-name">${esc(x.name)}</span><span class="dev-part">${esc(x.part)}</span>` +
        `<span class="dev-st"><span class="patch ${k}" aria-hidden="true"></span>${w}${x.detail ? `<span class="dev-d"> · ${codeify(x.detail)}</span>` : ""}</span></div>`; }).join("");
    $("dev-list").innerHTML = d.map(x => `<li><span class="dev-name">${esc(x.name)}</span><span class="dev-part">${esc(x.part)}</span>` +
      `<span class="dev-stage">stage ${String(x.stage).padStart(2, "0")}</span></li>`).join("");
  }

  /* ---------- sensors and run quality ---------- */
  const NM = [415, 445, 480, 515, 555, 590, 630, 680];
  function nmColour(nm) {                                  // a muted hue per AS7341 band (the band's own wavelength)
    const hue = nm < 440 ? 265 : nm < 490 ? 265 - (nm - 440) * 1.9 : nm < 580 ? 170 - (nm - 490) * 1.25 : Math.max(0, 58 - (nm - 580) * 0.55);
    return `hsl(${hue.toFixed(0)} 52% 58%)`;
  }
  function renderSensors(running) {
    const sp = S.spectral, homed = ORDER.every(k => !S.axes[k].installed || S.axes[k].homed), dev = (S.devices || []).find(d => d.id === "spectral") || {};
    $("spec-read").disabled = !!running || S.mode !== "sim" || !homed;
    $("spec-note").innerHTML = S.mode !== "sim" ? `Not read by the app yet: the AS7341 sits on the button hub (${esc(dev.detail || "stage 10")}).`
      : !homed ? "Home the axes first: a reading is tied to a trusted pose."
      : sp ? `Simulated reading at M4 ${(+sp.pose.M4).toFixed(1)}°, M3 ${(+sp.pose.M3).toFixed(1)}°. Raw counts, 0–65535.`
      : "One reading of the 8 colour bands, clear and near-infrared at this pose. Simulated: the lamp must be on for counts.";
    const box = $("spec-bars"), names = sp ? sp.channels : ["F1 415", "F2 445", "F3 480", "F4 515", "F5 555", "F6 590", "F7 630", "F8 680", "Clear", "NIR"];
    const max = sp ? Math.max(...sp.counts, 1) : 1;
    box.innerHTML = names.map((n, i) => { const v = sp ? sp.counts[i] : null, h = v == null ? 0 : Math.max(0.02, v / max);
      const col = i < 8 ? nmColour(NM[i]) : i === 8 ? "var(--ink-2)" : "hsl(0 30% 42%)";
      return `<div class="sbar"><span class="v num">${v == null ? "–" : v}</span><span class="col"><i style="transform:scaleY(${h.toFixed(3)});background:${col}"></i></span>` +
        `<span class="n">${esc(n.split(" ")[0])}</span><span class="nm">${esc(n.split(" ")[1] || "")}</span></div>`; }).join("");
    box.classList.toggle("empty", !sp);
    box.setAttribute("aria-label", sp ? "Spectral reading: " + names.map((n, i) => `${n} ${sp.counts[i]}`).join(", ") : "No spectral reading yet");
    const r = (S.job && S.job.result) || {};
    const fmt = (v, u, d = 2) => v == null ? "–" : `${v > 0 && u === "°" ? "+" : ""}${(+v).toFixed(d)}${u === "°" ? u : `<small>${u}</small>`}`;
    $("q-drift").innerHTML = fmt(r.lamp_drift_pct, "%", 2); $("q-peak").innerHTML = fmt(r.mirror_peak_error_deg, "°", 2);
    $("q-drift-n").textContent = r.lamp_drift_pct == null ? "needs a run with a white reference" : "over the last run";
    $("q-peak-n").textContent = r.mirror_peak_error_deg == null ? "from a mirror sweep" : "from the expected angle";
    $("q-exp").innerHTML = S.camera ? `${S.camera.exposure_ms}<small>ms</small>` : "–";
    const inst = ORDER.filter(k => S.axes[k].installed), h = inst.filter(k => S.axes[k].homed);
    $("q-homed").textContent = `${h.length} / ${inst.length}`; $("q-homed-n").textContent = h.length === inst.length ? "every axis trusted" : "home before moving";
  }
  /* ---------- position trust: the slip model's error bound per axis (opengonio/gantry/slip.py) ---------- */
  function renderTrust(running) {
    const T = S.trust || {}, sl = S.slip || {}, on = sl.mode && sl.mode !== "off";
    const homed = ORDER.filter(k => S.axes[k].installed && S.axes[k].homed && T[k]);
    $("trust-check").disabled = !!running || !on || !homed.length;
    $("simslip-wrap").hidden = S.mode !== "sim"; $("simslip").disabled = !!running;
    if (document.activeElement !== $("simslip")) $("simslip").value = String((sl.sim || {}).creep_pct || 0);
    $("trust-note").innerHTML = !on ? "The slip model is off (`slip.mode: off` in machine.yaml): axis drift is neither bounded nor corrected.".replace(/`([^`]+)`/g, "<code>$1</code>")
      : `The motors have no encoders, so each axis carries an error bound that grows with travel. Past the budget it goes back to its home switch before the next shot` +
        (sl.measures ? ", measures how far it drifted and learns the belt's creep." : ".") + (S.mode === "sim" ? " Simulated: slip here is injected, not measured." : " Nominal parameters until M19.2.");
    $("trust-grid").innerHTML = ORDER.map(k => {
      const a = S.axes[k], t = T[k];
      if (!a.installed || !t || !on) return `<div class="tcell off"><div class="top"><span class="ax">${k}<small>${NAMES[k]}</small></span></div><div class="tg"><i class="zero"></i></div><p class="meta">${!a.installed ? `built in stage ${String(a.stage).padStart(2, "0")}` : "model off"}</p></div>`;
      const span = 1.5 * t.budget_deg, band = Math.min(1, t.bound_deg / span);
      const state = !a.homed ? ["open", "not homed: no bound"] : t.due ? ["lamp", "due: re-references before the next shot"] : ["ok", "inside the budget"];
      return `<div class="tcell${a.homed && t.due ? " due" : ""}${a.homed ? "" : " off"}" role="group" aria-label="${k} ${NAMES[k]}: ${a.homed ? `error bound ${t.bound_deg.toFixed(3)} of ${t.budget_deg} degrees` : "not homed"}">` +
        `<div class="top"><span class="ax">${k}<small>${NAMES[k]}</small></span><span class="bound num">${a.homed ? "±" + t.bound_deg.toFixed(3) + "°" : "–"}<small>of ${t.budget_deg}°</small></span></div>` +
        `<div class="tg" aria-hidden="true"><i class="zero"></i><i class="band" style="transform:scaleX(${(a.homed ? band : 0).toFixed(4)})"></i></div>` +
        `<p class="meta"><span class="patch ${state[0]}" aria-hidden="true"></span>${state[1]}<br>${t.travel_deg.toFixed(0)}° since the switch · corrected ${t.offset_deg >= 0 ? "+" : "−"}${Math.abs(t.offset_deg).toFixed(3)}°<br>` +
        `creep ${t.creep_pct >= 0 ? "+" : "−"}${Math.abs(t.creep_pct).toFixed(3)} % ± ${t.creep_sd_pct.toFixed(3)} · ${t.checks} reference${t.checks === 1 ? "" : "s"}${t.events ? ` · <b>${t.events} lost-step event${t.events === 1 ? "" : "s"}</b>` : ""}</p></div>`;
    }).join("");
  }
  $("trust-check").addEventListener("click", () => act("/api/reference", {}, r => (r.checks || []).forEach(c =>
    log(`${c.axis}: ` + (c.measured_deg == null ? "re-homed (edge learned, nothing to compare yet)" : `drift ${c.measured_deg > 0 ? "+" : ""}${c.measured_deg.toFixed(3)}° (predicted ${c.predicted_deg.toFixed(3)}°)` + (c.event ? `, ${c.event}` : "")), c.event ? "lamp" : "ok"))));
  $("simslip").addEventListener("change", e => { const v = e.target.value;
    act("/api/simslip", v === "lost" ? { creep_pct: (S.slip.sim || {}).creep_pct || 0, lost_deg: -0.5 } : { creep_pct: +v }); if (v === "lost") e.target.value = String((S.slip.sim || {}).creep_pct || 0); });
  let jobSeen = "";
  function trackJob() {
    const j = S.job; if (!j) return; const key = j.name + j.status; if (key === jobSeen) return;
    if (jobSeen && j.status !== "running") log(j.status === "finished" ? `Capture finished: ${j.name}, ${j.done} shots` + (j.result && j.result.result ? `, verify ${j.result.result}` : "")
      : `Capture ${j.status}: ${j.error || j.name}`, j.status === "finished" ? (j.result && j.result.result === "FAIL" ? "block" : "ok") : "block");
    jobSeen = key;
  }
  function setConn(kind, text) {
    $("conn").querySelector(".patch").className = "patch " + kind; $("conn-text").textContent = text;
  }
  function fillMaterials() {
    const sel = $("material"); if (sel.options.length) return;
    S.materials.forEach(m => sel.add(new Option(m[0].toUpperCase() + m.slice(1) + (m === "ptfe" ? " (PTFE white reference)" : ""), m)));
  }

  /* ---------- axes ---------- */
  function renderAxes(running) {
    const box = $("axes"), homedAll = ORDER.every(k => !S.axes[k].installed || S.axes[k].homed);
    if (!box.children.length) {
      box.innerHTML = ORDER.map(k => { const a = S.axes[k];
        return `<div class="axis" id="ax-${k}"><label for="r-${k}" title="${NAMES[k]}">${k}</label>` +
          `<input type="range" id="r-${k}" min="${a.min}" max="${a.max}" step="0.5" aria-describedby="act-${k}">` +
          `<input type="number" id="n-${k}" min="${a.min}" max="${a.max}" step="0.1" aria-label="${k} target, degrees">` +
          `<span class="act" id="act-${k}"></span></div>`; }).join("");
      ORDER.forEach(k => {
        const r = $("r-" + k), n = $("n-" + k);
        const set = v => { target[k] = +v; dirty.add(k); r.value = v; n.value = (+v).toFixed(1); renderPose(); check(); };
        r.addEventListener("input", () => set(r.value)); n.addEventListener("change", () => set(n.value));
      });
    }
    ORDER.forEach(k => {
      const a = S.axes[k], row = $("ax-" + k), r = $("r-" + k), n = $("n-" + k);
      if (!dirty.has(k) || target[k] == null) target[k] = S.position[k] ?? (k === "M4" ? 90 : 0);   // follow the machine until edited
      if (document.activeElement !== r && document.activeElement !== n) {
        r.value = target[k]; n.value = a.homed ? (+target[k]).toFixed(1) : "";   // no number until the machine has reported one
        n.placeholder = "–";
      }
      const usable = a.installed && a.homed && !running;
      r.disabled = n.disabled = !usable; row.classList.toggle("off", !a.installed);
      $("act-" + k).textContent = !a.installed ? `${NAMES[k]}: built in stage ${String(a.stage).padStart(2, "0")}`
        : !a.homed ? `${NAMES[k]}: not homed` : `${NAMES[k]} at ${(+S.position[k]).toFixed(2)}°`;
    });
    $("homenote").hidden = homedAll;
    $("home").disabled = !!running;
    $("move").disabled = $("specular").disabled = !homedAll || !!running;
  }
  let checkT = 0;
  function check() {
    clearTimeout(checkT);
    checkT = setTimeout(async () => {
      const pose = pick(target);
      try { const c = await api("/api/check", { pose });
        $("check").textContent = `Target: θi ${c.theta_i.toFixed(1)}°, θr ${c.theta_r.toFixed(1)}°` +
          (c.safe ? "" : " · outside the keep-out: the machine will refuse this") + (c.measurable ? "" : " · light or camera behind the sample");
      } catch (e) { $("check").textContent = ""; }
    }, 120);
  }
  const pick = t => Object.fromEntries(ORDER.filter(k => S.axes[k].installed && t[k] != null).map(k => [k, +t[k]]));

  /* ---------- lights ---------- */
  function renderLights(running) {
    const box = $("lights"), key = S.lights.map(l => l.name).join();
    if (box.dataset.key === key) {                      // built: only update state, so focus and open details survive
      S.lights.forEach(l => { const b = box.querySelector(`[data-light="${l.name}"]`);
        b.setAttribute("aria-checked", String(l.on)); b.disabled = !!(l.blocked || !l.installed || running); });
      return;
    }
    box.dataset.key = key;
    box.innerHTML = S.lights.map(l => {
      const label = l.name === "white" ? "White lamp, 3000 K" : l.name === "multispectral" ? "Colour LED bank" : l.name;
      const why = l.blocked ? `<details><summary><span class="patch block" aria-hidden="true"></span> Blocked: driver circuit unsafe as designed, never switched on</summary><p>${esc(l.blocked)}</p></details>`
        : !l.installed ? "<p>Not installed yet.</p>" : "";
      return `<div class="light"><span id="lt-${l.name}">${label}</span><button class="switch" type="button" role="switch" aria-labelledby="lt-${l.name}"` +
        ` aria-checked="${l.on}" data-light="${l.name}" ${l.blocked || !l.installed || running ? "disabled" : ""}></button>${why}</div>`;
    }).join("");
    renderLights(running);
    box.querySelectorAll("[data-light]").forEach(b => b.addEventListener("click", () =>
      act("/api/light", { name: b.dataset.light, on: b.getAttribute("aria-checked") !== "true" }, grabSoon)));
  }
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  /* ---------- the pose exhibit ---------- */
  const P = (deg, r) => [r * Math.cos(deg * Math.PI / 180), -r * Math.sin(deg * Math.PI / 180)];
  (function ticks() {
    let h = "";
    for (let a = 0; a < 360; a += 10) { const major = a % 90 === 0, mid = a % 30 === 0;
      const [x1, y1] = P(a, 150), [x2, y2] = P(a, major ? 166 : mid ? 160 : 155);
      h += `<line class="tick${major ? " major" : mid ? "" : " minor"}" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>`;
      if (major && a) { const [tx, ty] = P(a, 180); h += `<text class="tick-lbl" x="${tx}" y="${ty + 4}" text-anchor="middle">${a}°</text>`; } }
    const [t0x, t0y] = P(20, 141), [t1x, t1y] = P(324, 141);           // the lamp's travel, 20..324 deg
    h += `<path class="travel" d="M${t0x} ${t0y} A141 141 0 1 0 ${t1x} ${t1y}"/>`;
    $("ticks").innerHTML = h;
  })();
  function arc(el, a0, a1, r) {
    const [x0, y0] = P(a0, r), [x1, y1] = P(a1, r), large = Math.abs(a1 - a0) > 180 ? 1 : 0, sweep = a1 > a0 ? 0 : 1;
    el.setAttribute("d", `M${x0} ${y0} A${r} ${r} 0 ${large} ${sweep} ${x1} ${y1}`);
  }
  function drawPose() {
    const m4 = shown.M4, m3 = shown.M3, [lx, ly] = P(m4, 150);
    $("lamp").setAttribute("cx", lx); $("lamp").setAttribute("cy", ly);
    $("lamp-halo").setAttribute("cx", lx); $("lamp-halo").setAttribute("cy", ly);
    $("ray-in").setAttribute("x1", lx); $("ray-in").setAttribute("y1", ly); $("ray-in").setAttribute("x2", 0); $("ray-in").setAttribute("y2", 0);
    $("sample").setAttribute("transform", `rotate(${-m3})`);
    const short = d => ((d % 360) + 540) % 360 - 180;            // the smaller way round
    arc($("arc-in"), m3, m3 + short(m4 - m3), 56); arc($("arc-out"), 0, short(m3), 84);
    if (S) {
      const tm4 = target.M4 ?? m4, tm3 = target.M3 ?? m3, [gx, gy] = P(tm4, 150);
      $("ghost-lamp").setAttribute("cx", gx); $("ghost-lamp").setAttribute("cy", gy);
      $("ghost-sample").setAttribute("transform", `rotate(${-tm3})`);
      $("ghost").classList.toggle("same", Math.abs(tm4 - (S.position.M4 ?? tm4)) < 0.05 && Math.abs(tm3 - (S.position.M3 ?? tm3)) < 0.05);
      $("pose").classList.toggle("lamp-off", !(S.lights.find(l => l.name === "white") || {}).on);
      $("pose").classList.toggle("unknown", !S.axes.M4.homed || !S.axes.M3.homed);
      $("lamp").setAttribute("aria-valuenow", (target.M4 ?? m4).toFixed(1));
      $("lamp").setAttribute("aria-valuetext", `target ${(target.M4 ?? m4).toFixed(1)} degrees`);
    }
  }
  let raf = 0, last = 0;
  function renderPose() {
    if (!S) return;
    springs.M4.target = S.position.M4 ?? 90; springs.M3.target = S.position.M3 ?? 0;
    if (OG.reduced) { shown.M4 = springs.M4.x = springs.M4.target; shown.M3 = springs.M3.x = springs.M3.target; drawPose(); return; }
    if (!raf) { last = performance.now(); raf = requestAnimationFrame(tick); }
  }
  function tick(now) {
    const dt = Math.min((now - last) / 1000, 1 / 30); last = now;
    const a = springs.M4.step(dt), b = springs.M3.step(dt);
    shown.M4 = springs.M4.x; shown.M3 = springs.M3.x; drawPose();
    raf = a || b ? requestAnimationFrame(tick) : 0;
  }
  function setM4(v) {
    const a = S.axes.M4; v = Math.max(a.min, Math.min(a.max, v));
    target.M4 = +v.toFixed(1); dirty.add("M4"); $("r-M4").value = target.M4; $("n-M4").value = target.M4.toFixed(1); drawPose(); check();
  }
  (function dragLamp() {
    const svg = $("pose"), lamp = $("lamp"); let drag = false;
    const angle = e => { const r = svg.getBoundingClientRect(), x = (e.clientX - r.left) / r.width * 400 - 200, y = (e.clientY - r.top) / r.height * 400 - 200;
      let a = Math.atan2(-y, x) * 180 / Math.PI; return a < 0 ? a + 360 : a; };
    lamp.addEventListener("pointerdown", e => { if ($("r-M4").disabled) return; drag = true; lamp.setPointerCapture(e.pointerId); });
    lamp.addEventListener("pointermove", e => { if (drag) setM4(angle(e)); });
    lamp.addEventListener("pointerup", () => { drag = false; });
    lamp.addEventListener("keydown", e => {
      if ($("r-M4").disabled) return;
      const d = e.shiftKey ? 10 : 1;
      if (e.key === "ArrowRight" || e.key === "ArrowUp") setM4((target.M4 ?? 90) + d);
      else if (e.key === "ArrowLeft" || e.key === "ArrowDown") setM4((target.M4 ?? 90) - d);
      else if (e.key === "Enter") move(); else return;
      e.preventDefault();
    });
  })();
  function renderAngles() {
    const a = S.angles;
    $("a-ti").textContent = a ? a.theta_i.toFixed(1) + "°" : "–"; $("a-tr").textContent = a ? a.theta_r.toFixed(1) + "°" : "–";
    $("a-dp").textContent = a ? a.delta_phi.toFixed(0) + "°" : "–"; $("a-cl").innerHTML = a ? `${a.clearance_mm.toFixed(0)}<small>mm</small>` : "–";
  }
  async function grab() {
    try {
      const r = await fetch("/api/frame.png"); if (!r.ok) throw new Error((await r.json()).error);
      let img = $("frame");
      if (!img) { img = new Image(64, 48); img.id = "frame"; img.alt = "Latest camera frame"; $("frame-box").prepend(img); }
      const url = URL.createObjectURL(await r.blob()), old = img.src;
      img.src = url; $("frame-empty").hidden = true; if (old && old.startsWith("blob:")) URL.revokeObjectURL(old);
      const lit = (S.lights.find(l => l.name === "white") || {}).on;
      $("frame-cap").textContent = (S.mode === "sim" ? "Simulated camera, 64 × 48 px" : "Camera (untested)") + (lit ? "" : ". The lamp is off, so the frame is dark.");
    } catch (e) { $("frame-empty").hidden = false; $("frame-empty").textContent = e.message || "No frame"; }
  }
  let grabT = 0; const grabSoon = () => { clearTimeout(grabT); grabT = setTimeout(grab, 150); };

  /* ---------- physics twin: simulate the next move (opengonio/twin.py); nothing moves ---------- */
  const TWIN_COL = { M4: "#29c79e", M3: "#f2a833", M2: "#9e85f2", M1: "#549efa" };
  function twinDraw(r) {
    const W = Math.max(280, Math.round($("twin-chart").clientWidth || 640)), H = W < 480 ? 150 : 180;    // real pixels: labels stay 11 px on a phone
    $("twin-chart").setAttribute("viewBox", `0 0 ${W} ${H}`);
    const L = 46, Rm = 10, T = 12, B = 26, t = r.t, tmax = t[t.length - 1] || 1;
    const all = r.moving.flatMap(k => r.lag_deg[k]), lim = Math.max(0.03, ...all.map(Math.abs)) * 1.15;
    const x = v => L + (W - L - Rm) * v / tmax, y = v => T + (H - T - B) * (0.5 - v / (2 * lim));
    let s = `<title id="twin-chart-t">Simulated position error during the move</title>`;
    s += `<rect class="band" x="${L}" y="${y(0.02)}" width="${W - L - Rm}" height="${y(-0.02) - y(0.02)}"/>`;
    s += `<line class="axis" x1="${L}" y1="${y(0)}" x2="${W - Rm}" y2="${y(0)}"/><line class="axis" x1="${x(r.metrics.move_s)}" y1="${T}" x2="${x(r.metrics.move_s)}" y2="${H - B}"/>`;
    s += `<text x="${L - 6}" y="${y(lim / 1.15) + 4}" text-anchor="end">+${(lim / 1.15).toFixed(2)}°</text><text x="${L - 6}" y="${y(0) + 4}" text-anchor="end">0</text>`;
    s += `<text x="${L - 6}" y="${y(-lim / 1.15) + 4}" text-anchor="end">−${(lim / 1.15).toFixed(2)}°</text>`;
    s += `<text x="${L}" y="${H - 8}">0 s</text><text x="${W - Rm}" y="${H - 8}" text-anchor="end">${tmax.toFixed(1)} s</text>`;
    s += `<text x="${x(r.metrics.move_s) - 4}" y="${T + 10}" text-anchor="end">move ends</text>`;
    r.moving.forEach(k => { s += `<path stroke="${TWIN_COL[k]}" d="${r.lag_deg[k].map((v, i) => (i ? "L" : "M") + x(t[i]).toFixed(1) + " " + y(v).toFixed(1)).join("")}"/>`; });
    $("twin-chart").innerHTML = s;
    $("twin-grid").innerHTML = r.moving.map(k => { const m = r.metrics.axes[k], e = m.final_error_deg;
      return `<div class="tcell${m.lost_cycles ? " due" : ""}" role="group" aria-label="${k} ${NAMES[k]}, simulated">` +
        `<div class="top"><span class="ax" style="color:${TWIN_COL[k]}">${k}<small>${NAMES[k]}</small></span>` +
        `<span class="bound num">${m.lost_cycles ? "lost steps" : (e >= 0 ? "+" : "−") + Math.abs(e).toFixed(3) + "°"}<small>at rest</small></span></div>` +
        `<p class="meta">lags up to ${m.peak_lag_deg.toFixed(3)}° while moving<br>uses ${Math.round(m.peak_torque_fraction * 100)} % of the motor's torque<br>` +
        `${m.settle_after_move_s > 0.01 ? "settles " + m.settle_after_move_s.toFixed(2) + " s after the move" : "inside ±0.02° when the move ends"}</p></div>`; }).join("");
  }
  $("twin-run").addEventListener("click", async () => {
    const note = $("twin-note"); $("twin-run").disabled = true; note.textContent = "Simulating…";
    try {
      const r = await api("/api/twin", { pose: pick(target) });
      if (!r.available) { $("twin-out").hidden = true; note.textContent = "The physics twin is not installed here: " + r.reason; return; }
      if (!r.moving.length) { $("twin-out").hidden = true; note.textContent = "The target equals the current pose: change an axis above, then simulate."; return; }
      $("twin-out").hidden = false; twinDraw(r);
      note.textContent = `${r.note} Move of ${r.metrics.path_deg.toFixed(1)}° takes ${r.metrics.move_s.toFixed(2)} s. Lines: simulated minus commanded angle; grey band ±0.02°. ` +
        `${r.assumed.length} of ${r.parameters} model parameters are assumed, not measured.`;
    } catch (e) { $("twin-out").hidden = true; note.textContent = "Could not simulate: " + (e.message || e); }
    finally { $("twin-run").disabled = false; }
  });

  /* ---------- physics twin: every move of the plan, with playback on the CAD model (og/rigview.js) ---------- */
  const TP = { r: null, t: 0, playing: false, last: 0, rv: null, view: { yaw: -58, pitch: 26, zoom: 0.75 }, loading: null };
  function twinPoseAt(r, t) {                                    // linear between keyframes
    const T = r.t; let lo = 0, hi = T.length - 1;
    if (t <= T[0]) hi = 0; else if (t >= T[hi]) lo = hi; else while (hi - lo > 1) { const m = (lo + hi) >> 1; if (T[m] <= t) lo = m; else hi = m; }
    const f = hi === lo ? 0 : (t - T[lo]) / (T[hi] - T[lo]), p = {};
    ORDER.forEach(k => { p[k] = r.pose[k][lo] + (r.pose[k][hi] - r.pose[k][lo]) * f; });
    return p;
  }
  function twinMoveAt(r, t) { const B = r.boundaries; let i = 0; while (i < B.length - 2 && t >= B[i + 1]) i++; return i; }
  function twinLoad() {                                          // the 3D view and the model: only when a plan is played
    if (TP.loading) return TP.loading;
    const base = (document.querySelector('script[src*="og/og.js"]') || {}).src.replace(/og\.js.*$/, "");
    const add = src => new Promise((ok, bad) => { const s = document.createElement("script"); s.src = base + src; s.onload = ok; s.onerror = bad; document.head.appendChild(s); });
    TP.loading = (window.RigView ? Promise.resolve() : add("rigview.js")).then(() => window.RIG && window.RIG.data ? null : add("model/rig.js"))
      .then(() => window.RigView.make($("twin-3d"), window.RIG)).then(rv => { TP.rv = rv; if (!rv) throw new Error("no WebGL"); })
      .catch(() => { $("twin-3d").hidden = true; const n = $("twin-3d-note"); n.hidden = false; n.textContent = "This browser can't draw the 3D model. The pose and the numbers below are the same."; });
    return TP.loading;
  }
  function twinShow() {
    const r = TP.r; if (!r) return;
    const end = r.t[r.t.length - 1], t = Math.max(0, Math.min(end, TP.t)), p = twinPoseAt(r, t), i = twinMoveAt(r, t), m = r.moves[i];
    if (TP.rv && !$("twin-3d").hidden) TP.rv.draw(p, TP.view, {});
    $("twin-scrub").value = Math.round(1000 * t / end);
    $("twin-scrub").setAttribute("aria-valuetext", `${t.toFixed(0)} seconds of ${end.toFixed(0)}`);
    $("twin-pose").textContent = `${t.toFixed(1)} s of ${end.toFixed(0)} s · move ${i + 1} of ${r.moves.length} · ` + ORDER.map(k => `${k} ${p[k].toFixed(1)}°`).join("  ") +
      (m ? ` · this move uses ${Math.round(m.torque * 100)} % of the motor torque${m.lost ? ", LOSES STEPS" : ""}` : "");
    const cur = $("twin-strip").querySelector(".cursor"); if (cur) { const x = 8 + ((TP.W || 640) - 16) * t / end; cur.setAttribute("x1", x); cur.setAttribute("x2", x); }
  }
  function twinTick(now) {
    if (!TP.playing) return;
    const r = TP.r, end = r.t[r.t.length - 1];
    TP.t += Math.min(0.1, (now - TP.last) / 1000) * +$("twin-speed").value; TP.last = now;
    if (TP.t >= end) { TP.t = end; twinPlay(false); }
    twinShow();
    if (TP.playing) requestAnimationFrame(twinTick);
  }
  function twinPlay(on) {
    TP.playing = on; $("twin-play").textContent = on ? "Pause" : "Play";
    if (on) { const end = TP.r.t[TP.r.t.length - 1]; if (TP.t >= end) TP.t = 0; TP.last = performance.now(); requestAnimationFrame(twinTick); }
  }
  function twinStep(d) {                                         // to the start of the next or the previous move
    const r = TP.r, B = r.boundaries, i = twinMoveAt(r, TP.t);
    twinPlay(false); TP.t = d > 0 ? B[Math.min(B.length - 1, i + 1)] : (TP.t - B[i] > 0.05 ? B[i] : B[Math.max(0, i - 1)]); twinShow();
  }
  function twinPlanDraw(r, state) {
    TP.r = r; TP.t = 0; twinPlay(false);
    $("twin-plan-out").hidden = false;                             // shown first: the chart is sized to its real width
    const s = r.summary, v = r.verdict, kind = { ok: "ok", warn: "lamp", fail: "block" }[v.level], word = { ok: "OK", warn: "Check", fail: "Problem" }[v.level];
    $("twin-verdict").innerHTML = `<span class="patch ${kind}" aria-hidden="true"></span>twin: ${word}`;
    $("twin-reasons").textContent = v.reasons.length ? v.reasons.join(". ") + "." : "No lost steps; torque and rest error inside the margins.";
    const max = o => Object.entries(o).reduce((a, b) => (b[1] > a[1] ? b : a));
    const tq = max(s.peak_torque_fraction), lag = max(s.peak_lag_deg), rest = max(s.worst_final_error_deg);
    const tiles = [["Moves", s.moves + (state === "stopped" ? " (stopped early)" : "")], ["Motion time", s.motion_s >= 90 ? (s.motion_s / 60).toFixed(1) + " min" : s.motion_s.toFixed(1) + " s"],
      ["Peak motor torque", `${Math.round(tq[1] * 100)} % (${tq[0]})`], ["Largest lag", `${lag[1].toFixed(3)}° (${lag[0]})`],
      ["Largest rest error", `${rest[1].toFixed(3)}° (${rest[0]})`], ["Lost steps", s.lost_steps ? `in ${s.lost_moves.length} moves` : "none"]];
    $("twin-sum").innerHTML = tiles.map(([k, x]) => `<div><dt>${esc(k)}</dt><dd class="num">${esc(x)}</dd></div>`).join("");
    const W = Math.max(280, Math.round($("twin-plan-out").clientWidth || 640)), H = 84, L = 8, T = 8, Bm = 18;     // real pixels: labels stay 11 px
    $("twin-strip").setAttribute("viewBox", `0 0 ${W} ${H}`); TP.W = W;
    const end = r.t[r.t.length - 1], top = Math.max(1, ...r.moves.map(m => m.torque)) * 1.05;
    const x = t => L + (W - 2 * L) * t / end, y = f => T + (H - T - Bm) * (1 - f / top);
    let g = `<title id="twin-strip-t">Motor torque used by each move of the plan, as a fraction of the torque at which the motor slips</title>`;
    r.moves.forEach((m, i) => { const x0 = x(r.boundaries[i]), w = Math.max(1, x(r.boundaries[i + 1]) - x0 - 0.5);
      g += `<rect class="${m.lost || m.torque >= r.margins.torque_fail ? "bad" : m.torque >= r.margins.torque_warn ? "warn" : "ok"}" x="${x0.toFixed(1)}" y="${y(m.torque).toFixed(1)}" width="${w.toFixed(1)}" height="${(y(0) - y(m.torque)).toFixed(1)}"/>`; });
    [["torque_warn", "margin"], ["torque_fail", "limit"]].forEach(([k, name]) => { if (r.margins[k] <= top) g += `<line class="lim" x1="${L}" x2="${W - L}" y1="${y(r.margins[k])}" y2="${y(r.margins[k])}"/><text x="${W - L}" y="${y(r.margins[k]) - 3}" text-anchor="end">${name} ${Math.round(r.margins[k] * 100)} %</text>`; });
    g += `<text x="${L}" y="${H - 4}">0 s</text><text x="${W - L}" y="${H - 4}" text-anchor="end">${end.toFixed(0)} s</text><text x="${W / 2}" y="${H - 4}" text-anchor="middle">torque per move</text>`;
    g += `<line class="cursor" x1="${L}" x2="${L}" y1="${T}" y2="${H - Bm}"/>`;
    $("twin-strip").innerHTML = g;
    $("twin-play").disabled = OG.reduced;                         // reduced motion: step with the arrows or drag the slider
    twinShow(); twinLoad().then(twinShow);
  }
  async function twinPlanPoll() {
    let s;
    try { s = await api("/api/twin/plan"); } catch (e) { $("twin-plan-text").textContent = "Could not reach the app: " + (e.message || e); $("twin-plan-run").disabled = false; return; }
    const running = s.state === "running";
    $("twin-plan-progress").hidden = s.state === "idle"; $("twin-plan-stop").hidden = !running; $("twin-plan-run").disabled = running;
    $("twin-plan-fill").style.transform = `scaleX(${s.of ? s.done / s.of : 0})`;
    $("twin-plan-text").textContent = running ? `Simulating move ${s.done} of ${s.of}…` : s.state === "error" ? "The simulation failed: " + s.error :
      s.state === "idle" ? "" : `${s.state === "stopped" ? "Stopped after" : "Simulated"} ${s.done} of ${s.of} moves. ${s.result ? s.result.note + ` ${s.result.assumed.length} of ${s.result.parameters} model parameters are assumed.` : ""}`;
    if (running) { setTimeout(twinPlanPoll, 300); return; }
    if (s.result && s.result.moves.length) twinPlanDraw(s.result, s.state);
  }
  $("twin-plan-run").addEventListener("click", async () => {
    const v = +$("param").value, note = $("twin-plan-note");
    $("twin-plan-run").disabled = true;
    try {
      const s = await api("/api/twin/plan", { plan, theta: v, step: v, budget: v });
      if (s.available === false) { note.textContent = "The physics twin is not installed here: " + s.reason; $("twin-plan-run").disabled = false; return; }
      note.textContent = plan === "adaptive" ? "Plan: adaptive, first pass only (every 30°), from the home pose: the later passes depend on what is measured. Nothing moves."
        : plan === "active" ? "Plan: active, the 32 fixed directions only, from the home pose: the networks choose the rest from what is measured. Nothing moves."
        : `Plan: ${plan}, ${plan === "mirror" ? "θ" : "step"} ${v}°, from the home pose. Nothing moves.`;
      twinPlanPoll();
    } catch (e) { note.textContent = "Could not start: " + (e.message || e); $("twin-plan-run").disabled = false; }
  });
  $("twin-plan-stop").addEventListener("click", () => { api("/api/twin/plan/stop", {}).catch(() => {}); });
  $("twin-play").addEventListener("click", () => twinPlay(!TP.playing));
  $("twin-prev").addEventListener("click", () => twinStep(-1));
  $("twin-next").addEventListener("click", () => twinStep(1));
  $("twin-scrub").addEventListener("input", e => { if (!TP.r) return; twinPlay(false); TP.t = TP.r.t[TP.r.t.length - 1] * e.target.value / 1000; twinShow(); });
  (function twinOrbit() {
    const c = $("twin-3d"); let drag = null;
    c.addEventListener("pointerdown", e => { drag = [e.clientX, e.clientY]; c.setPointerCapture(e.pointerId); });
    c.addEventListener("pointermove", e => { if (!drag) return; TP.view.yaw -= (e.clientX - drag[0]) * 0.4; TP.view.pitch = Math.max(5, Math.min(85, TP.view.pitch + (e.clientY - drag[1]) * 0.3)); drag = [e.clientX, e.clientY]; if (!TP.playing) twinShow(); });
    ["pointerup", "pointercancel"].forEach(n => c.addEventListener(n, () => { drag = null; }));
    c.addEventListener("keydown", e => { const k = { ArrowLeft: [-6, 0], ArrowRight: [6, 0], ArrowUp: [0, 4], ArrowDown: [0, -4] }[e.key]; if (!k) return;
      e.preventDefault(); TP.view.yaw += k[0]; TP.view.pitch = Math.max(5, Math.min(85, TP.view.pitch + k[1])); if (!TP.playing) twinShow(); });
    window.addEventListener("resize", () => { if (TP.r && !TP.playing) twinShow(); });
  })();
  async function twinVsRun(name) {                                 // a finished run's recorded move times against the twin
    const el = $("twin-vs-run"); el.hidden = true;
    let c; try { c = await api("/api/twin/compare?run=" + encodeURIComponent(name)); } catch (e) { return; }
    if (c.available === false || shownRun !== name) return;
    el.hidden = false;
    el.textContent = c.comparable ? `Physics twin against this run (${c.moves} moves, from the ${c.method}): move times differ by ${c.rms_mismatch_s.toFixed(2)} s RMS, worst ${c.worst_mismatch_s.toFixed(2)} s, after removing a constant ${c.overhead_s.toFixed(2)} s.` +
      (c.skipped_after_rehome ? ` ${c.skipped_after_rehome} moves after a re-home left out.` : "") : "Physics twin: not compared. " + c.reason.charAt(0).toUpperCase() + c.reason.slice(1) + ".";
  }

  /* ---------- moves ---------- */
  function move() { act("/api/move", { pose: pick(target) }, () => { dirty.clear(); grabSoon(); }); }
  $("move").addEventListener("click", move);
  $("specular").addEventListener("click", () => {
    const m4 = target.M4 ?? S.position.M4 ?? 90, m3 = m4 <= 180 ? m4 / 2 : m4 / 2 - 180;
    target.M3 = +m3.toFixed(1); dirty.add("M3"); $("r-M3").value = target.M3; $("n-M3").value = target.M3.toFixed(1); drawPose(); check();
  });
  $("home").addEventListener("click", () => act("/api/home", {}, () => {
    dirty.clear();                       // tilt and spin home at their switches: offer a level sample as the next target
    ["M2", "M1"].forEach(k => { if (S.axes[k].installed) { target[k] = 0; dirty.add(k); } });
    grabSoon();
  }));
  $("grab").addEventListener("click", grab);
  $("spec-read").addEventListener("click", () => act("/api/spectral", {}));
  $("stop").addEventListener("click", () => act("/api/stop", {}, () => say("Stopped. The controller was reset: home the axes before moving again.")));
  document.addEventListener("keydown", e => { if (e.key === "Escape" && !e.defaultPrevented) $("stop").click(); });
  const reset = () => { target = {}; dirty.clear(); $("axes").innerHTML = ""; };
  $("disconnect").addEventListener("click", () => act("/api/disconnect", {}, reset));
  $("banner-close").addEventListener("click", () => { dismissed = (S && S.last_error) || $("banner-text").textContent; say(""); });
  $("f-sim").addEventListener("submit", e => { e.preventDefault(); reset();
    setConn("lamp live", "Connecting…"); act("/api/connect", { mode: "sim", material: $("material").value }); });
  $("f-hw").addEventListener("submit", e => { e.preventDefault(); reset();
    setConn("lamp live", "Connecting…"); act("/api/connect", { mode: "hardware" }); });

  /* ---------- capture ---------- */
  let choosePlan = null;                                 // set below: the passport card can pick the active plan
  (function plans() {
    const box = $("plans");
    box.innerHTML = Object.entries(PLAN_INFO).map(([k, p]) => `<button type="button" role="radio" data-plan="${k}" aria-checked="${k === plan}">${p.label}</button>`).join("");
    const choose = k => { plan = k; box.querySelectorAll("button").forEach(b => { b.setAttribute("aria-checked", String(b.dataset.plan === k)); b.tabIndex = b.dataset.plan === k ? 0 : -1; });
      const p = PLAN_INFO[k], inp = $("param"); $("param-label").textContent = p.param; $("param-unit").textContent = p.unit === undefined ? "°" : p.unit;
      Object.assign(inp, { min: p.min, max: p.max, step: p.step, value: p.value }); $("plan-help").textContent = p.help; };
    choosePlan = choose;
    box.addEventListener("click", e => { const b = e.target.closest("[data-plan]"); if (b && !b.disabled) choose(b.dataset.plan); });
    box.addEventListener("keydown", e => {                // a radio group: one tab stop, the arrows move inside it, past any plan that is off
      const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0; if (!step) return;
      e.preventDefault();
      const all = [...box.querySelectorAll("button")], on = all.filter(b => !b.disabled || b.dataset.plan === plan), i = on.findIndex(b => b.dataset.plan === plan);
      const b = on[(i + step + on.length) % on.length]; if (b && !b.disabled) { choose(b.dataset.plan); b.focus(); } });
    choose(plan);
  })();
  $("run").addEventListener("click", () => {
    const v = +$("param").value;
    act("/api/run", { plan, theta: v, step: v, budget: v }, r => { lastJob = r.job.name; });
  });
  function renderRun(running) {
    const j = S.job, homed = ORDER.every(k => !S.axes[k].installed || S.axes[k].homed);
    $("plans").querySelectorAll("button").forEach(b => b.disabled = !!running || (PLAN_INFO[b.dataset.plan].tilt && !S.axes.M2.installed));
    $("run").disabled = !!running || !homed;
    $("run").textContent = running ? "Capturing…" : homed ? "Run capture" : "Home first to capture";
    $("progress").hidden = !j;
    if (j) {
      const f = Math.min(j.done / Math.max(j.total, 1), 1);
      $("fill").style.transform = `scaleX(${f})`;
      $("progress-text").textContent = j.status === "running" ? `${j.name}: ${j.done} of ${j.total} shots` + (j.note ? ` so far (${j.note}; what follows is decided from these)` : "") :
        j.status === "finished" ? `${j.name}: finished, ${j.done} shots` : `${j.name}: ${j.status}${j.error ? " (" + j.error + ")" : ""}`;
      if (j.status === "finished" && autoShown !== j.name) { autoShown = j.name; dirty.clear(); showRun(j.name, j.result); }
    }
    $("datadir").textContent = `Runs are saved in ${S.data_dir}`;
    loadRuns();
  }
  let runsKey = "", autoShown = null;                    // autoShown: the finished capture already put on screen, once
  async function loadRuns() {
    const key = S.job ? S.job.name + S.job.status : "none"; if (key === runsKey) return; runsKey = key;
    try {
      const { runs } = await api("/api/runs"), ul = $("runlist");
      if (!runs.length) { ul.innerHTML = '<li class="empty small">No runs yet. Each capture is listed here; choose one to see its result.</li>'; return; }
      ul.innerHTML = runs.map(r => `<li><button type="button" data-run="${esc(r.name)}" ${r.curve ? "" : "disabled"} aria-current="${r.name === shownRun}">` +
        `<span>${esc(r.name)}</span><span>${r.simulated ? "simulated · " : ""}${r.shots} shots · ${esc(r.status)}</span></button>` +
        `<button type="button" class="dl" data-dl="${esc(r.name)}" aria-label="Download ${esc(r.name)} (zip)" title="Download the run (zip)">↓</button></li>`).join("");
      ul.querySelectorAll("[data-run]").forEach(b => b.addEventListener("click", () => showRun(b.dataset.run, null, true)));
      ul.querySelectorAll("[data-dl]").forEach(b => b.addEventListener("click", () => download(b.dataset.dl)));
    } catch (e) { /* the banner already says why */ }
  }
  async function download(name) {        // fetch + blob, so the in-browser demo (docs/app) can answer it too
    try {
      const r = await fetch("/api/download?run=" + encodeURIComponent(name));
      if (!r.ok) { const j = await r.json().catch(() => ({})); throw new Error(j.error || r.statusText); }
      const url = URL.createObjectURL(await r.blob()), a = document.createElement("a");
      a.href = url; a.download = name + ".zip"; document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
      log(`Downloaded ${name}.zip`, "ok");
    } catch (e) { say(`Download failed: ${e.message}`); }
  }

  /* ---------- phones and tablets: pairing (this computer only; opengonio app --lan) ---------- */
  async function setupPhone() {
    let p; try { p = await api("/api/pairing"); } catch (e) { return; }      // phones and the web demo: no button
    $("phone").hidden = false;
    $("phone").addEventListener("click", () => {
      $("pair-body").innerHTML = p.lan
        ? `<p>Scan with the phone's camera, on the same Wi-Fi. Only devices that scan this can see or control the machine; STOP always works.</p>` +
          (p.svg ? `<img class="qr" alt="QR code for ${esc(p.url)}" src="${p.svg}">` : "") + `<p class="small"><code>${esc(p.url)}</code></p>` +
          `<p class="small">Then Share → Add to Home Screen (iPhone) or ⋮ → Install app (Android) to open it like an app.</p>`
        : `<p>${codeify(p.hint)}</p>`;
      $("phone-dlg").showModal();
    });
  }
  setupPhone();

  const ENDED = { budget: "the shots were spent", uncertainty: "the networks agreed closely enough", "too few values": "too few shots gave a value",
    "no candidates left": "no direction was left to choose" };
  async function showRun(name, result, byUser) {
    shownRun = name;
    if (!result && S && S.job && S.job.name === name) result = S.job.result;          // this session's capture keeps its verdict
    let c; try { c = await api("/api/curve?run=" + encodeURIComponent(name)); } catch (e) { say(e.message); return; }
    if (shownRun !== name) return;                                                    // another run was chosen meanwhile
    $("results-empty").hidden = true; $("result").hidden = false; $("result-title").textContent = (c.simulated ? "Simulated · " : "") + name;
    const v = result && result.result, kind = v === "PASS" ? "ok" : v === "WARN" ? "lamp" : v === "FAIL" ? "block" : "open";
    $("verdict").innerHTML = v ? `<span class="patch ${kind}" aria-hidden="true"></span>verify: ${v}` : "";
    const notes = result ? [...(result.problems || []), ...(result.notes || [])] : [];
    if (result && result.mirror_peak_error_deg != null) notes.unshift(`Mirror peak ${result.mirror_peak_error_deg > 0 ? "+" : ""}${result.mirror_peak_error_deg}° from the expected angle`);
    if (result && result.lamp_drift_pct != null) notes.push(`Lamp drift over the run: ${result.lamp_drift_pct} %`);
    if (result && result.passes) notes.unshift(`Adaptive: ${result.shots} shots in ${result.passes.length} ${result.passes.length === 1 ? "pass" : "passes"} (` +
      result.passes.map(p => `${p.shots} at ${p.step}°`).join(", ") + `). A regular grid every ${result.full_grid_step}° is ${result.full_grid_shots} shots.` +
      (result.no_value ? ` ${result.no_value} gave no value (clipped or masked).` : ""));
    if (result && result.rounds) { const r = result.rounds, sp = r.map(x => x.mean_spread).filter(x => x != null);
      notes.unshift(`Active: ${result.shots} shots in ${r.length} ${r.length === 1 ? "round" : "rounds"} (${r.map(x => x.shots).join(", ")}); ended because ${ENDED[result.stopped_by] || result.stopped_by}.` +
        (sp.length > 1 ? ` The five networks' disagreement went from ${sp[0].toFixed(2)} to ${sp[sp.length - 1].toFixed(2)} (log of reflectance).` : "") +
        (result.no_value ? ` ${result.no_value} gave no value (clipped or masked).` : "")); }
    if (!result) notes.push("Opened from the list: its verdict is not kept by the app. Check it again with `opengonio verify` and the run's folder.");
    $("notes").innerHTML = notes.map(n => `<li>${codeify(n)}</li>`).join("");
    curveRows = c.rows; drawCurve(); runsKey = "";
    showMaterial(name);
    showPhotos(name);
    showPassport(name);
    twinVsRun(name);
    loadRuns();
    if (byUser) reveal("h-results", "result");                                        // asked for: go there
    else if (tab !== "result") $("tabbar").querySelector('[data-tab="result"]').dataset.new = "1";   // a capture ended: mark the tab, move nothing
  }
  /* ---------- material: the run's fit on a shader ball (opengonio/render; og/render-gl.js draws the same GGX) ---------- */
  let matViewer = null, matRun = null;
  /* Photo check: every photo of the run looked at by opengonio.vision; one bar per photo, clipped ones marked. */
  let photoRun = null, photoData = null, photoAt = 0;
  async function showPhotos(name) {
    photoRun = name;
    let p; try { p = await api("/api/photos?run=" + encodeURIComponent(name)); } catch (e) { $("run-photos").hidden = true; return; }
    if (photoRun !== name) return;
    $("run-photos").hidden = !p.photos;
    if (!p.photos) return;
    photoData = p;
    const k = $("photo-kind"); k.className = "verdict " + (p.verdict === "ok" ? "ok" : "lamp"); k.textContent = p.verdict === "ok" ? "None clipped" : "Check";
    const widths = p.rows.filter(r => r.width_px).map(r => r.width_px).sort((a, b) => a - b);
    const tile = (dt, dd, note) => `<div><dt>${esc(dt)}</dt><dd>${esc(String(dd))}</dd>${note ? `<dd class="note">${esc(note)}</dd>` : ""}</div>`;
    $("photo-vals").innerHTML = tile("Photos", p.photos) + tile("With a highlight", p.with_highlight) + tile("Clipped", p.clipped, p.clipped ? "brightest part lost" : "") +
      tile("Narrowest highlight", widths.length ? widths[0].toFixed(0) + " px" : "none", widths.length ? "full width at half height" : "");
    $("photo-say").textContent = p.say;
    const firstClipped = p.rows.findIndex(r => r.clipped_percent > 0.5);       // open on what needs a look
    $("photo-pick").max = String(p.rows.length);
    pickPhoto(firstClipped >= 0 ? firstClipped : 0);
  }
  /* The photo behind one bar: the picture, a ring on the highlight the check found, and the same in words. */
  function pickPhoto(i) {
    const p = photoData; if (!p || !p.rows.length) return;
    photoAt = Math.max(0, Math.min(p.rows.length - 1, i));
    const row = p.rows[photoAt], img = $("photo-img"), mark = $("photo-mark");
    $("photo-pick").value = String(photoAt + 1);
    $("photo-n").textContent = `${photoAt + 1} of ${p.rows.length}`;
    const clip = row.clipped_percent > 0.5;
    const read = row.unreadable ? "cannot be read" :
      `brightest value ${row.peak} of 255, ` + (row.found ? `highlight ${row.width_px ? row.width_px.toFixed(0) + " px wide" : "found"}` : "no highlight found") +
      (clip ? `, clipped (${row.clipped_percent.toFixed(1)} % of the picture at the top of the scale)` : ", not clipped");
    $("photo-one").textContent = `${row.name}: ${read}.`;
    $("photo-pick").setAttribute("aria-valuetext", `${row.name}, ${read}`);
    img.alt = `Photo ${row.name} of run ${p.run}: ${read}`;
    img.hidden = !!row.unreadable;
    const url = "/api/photo?run=" + encodeURIComponent(p.run) + "&name=" + encodeURIComponent(row.name);
    if (!row.unreadable) img.src = url + "&size=640";                          // a preview: a camera photo is megabytes
    const full = $("photo-full"); full.hidden = !!row.unreadable || !(Math.max(row.w || 0, row.h || 0) > 640);
    full.href = url; full.textContent = `Open the full photo (${row.w} × ${row.h} px)`;
    mark.hidden = !(row.found && row.w && row.h && !row.unreadable);
    if (!mark.hidden) { mark.style.left = (100 * (row.x + 0.5) / row.w) + "%"; mark.style.top = (100 * (row.y + 0.5) / row.h) + "%";
      mark.classList.toggle("clip", clip); }
    drawPhotos();
  }
  function drawPhotos() {
    const c = $("photo-strip"), p = photoData;
    if (!p || $("run-photos").hidden) return;
    const css = getComputedStyle(document.documentElement), col = n => css.getPropertyValue(n).trim();
    const w = c.clientWidth, h = 96, r = window.devicePixelRatio || 1;
    c.width = Math.round(w * r); c.height = Math.round(h * r); c.style.height = h + "px";
    const g = c.getContext("2d"); g.setTransform(r, 0, 0, r, 0, 0); g.clearRect(0, 0, w, h);
    const n = p.rows.length, gap = n > 80 ? 0 : 2, bw = Math.max(1, (w - gap * (n - 1)) / n), top = 10, base = h - 4;
    g.strokeStyle = col("--ink-2"); g.setLineDash([4, 4]); g.lineWidth = 1; g.beginPath(); g.moveTo(0, top + 0.5); g.lineTo(w, top + 0.5); g.stroke(); g.setLineDash([]);
    p.rows.forEach((row, i) => {
      const x = i * (bw + gap), bh = Math.max(1, (row.peak / 255) * (base - top)), clip = row.clipped_percent > 0.5;
      g.fillStyle = clip ? col("--light") : col("--ink");
      g.globalAlpha = clip ? 1 : 0.55; g.fillRect(x, base - bh, bw, bh); g.globalAlpha = 1;
      if (clip) { g.fillRect(x, 0, bw, 4); }                                  // a tab above the line: not colour alone
      if (i === photoAt) { g.fillStyle = col("--ink"); g.fillRect(x + bw / 2 - 1, base + 1, 2, 3);           // the photo shown below
        g.strokeStyle = col("--ink"); g.lineWidth = 1; g.strokeRect(x - 0.5, top - 3.5, bw + 1, base - top + 4); }
    });
  }
  async function showMaterial(name) {
    matRun = name;
    let m; try { m = await api("/api/material?run=" + encodeURIComponent(name)); } catch (e) { $("run-mat").hidden = true; return; }
    if (matRun !== name) return;
    const src = m.material || m.preview;
    $("run-mat").hidden = !(src || m.kind === "fittable");
    $("mat-fit").hidden = m.kind !== "fittable"; $("mat-glb").hidden = !src;
    const kind = m.kind === "fit" ? ["ok", "Fitted"] : m.kind === "fittable" ? ["lamp", "Not fitted yet"] : ["open", "Preview: simulated truth"];
    $("mat-kind").className = "verdict " + kind[0]; $("mat-kind").textContent = kind[1];
    const notes = [];
    if (m.kind === "fit") { notes.push(`Fit RMS ${m.rms_pct_of_peak} % of peak over ${m.rows} rows`);
      if (m.holdout) notes.push(`holdout ${m.holdout.rms_pct_of_peak} %`); }
    else notes.push(m.why);
    if (src) (src.notes || []).forEach(n => notes.push(n));
    $("mat-note").innerHTML = codeify(notes.join(" · "));
    $("mat-vals").innerHTML = src ? [["Base colour", src.base_color[0]], ["Roughness", src.roughness], ["Metallic", src.metallic],
      ["Unity smoothness", (1 - src.roughness).toFixed(3)]].map(([k, v]) => `<div><dt>${k}</dt><dd>${(+v).toFixed(3)}</dd></div>`).join("") : "";
    if (!src || !window.OGRender || !OGRender.webgl2()) return;
    if (!matViewer) { matViewer = OGRender.create($("mat-gl"), { state: { camEl: 18 } }); if (!matViewer) return; matViewer.setMesh(OGRender.shaderBall()); }
    matViewer.setMaterial({ base: src.base_color, rough: src.roughness, metal: src.metallic });
  }
  $("mat-fit").addEventListener("click", () => act("/api/fit", { run: matRun }, () => showMaterial(matRun)));
  $("mat-glb").addEventListener("click", async () => {
    try { const r = await fetch("/api/glb?run=" + encodeURIComponent(matRun));
      if (!r.ok) throw new Error((await r.json()).error || r.statusText);
      const a = document.createElement("a"); a.href = URL.createObjectURL(await r.blob()); a.download = `${matRun}_material.glb`; a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 4000); log(`Material saved: ${matRun}_material.glb`, "ok");
    } catch (e) { say(e.message); }
  });

  /* ---------- passport: five small networks trained on the run say what the surface is like (opengonio/passport) ---------- */
  let passRun = null, passNow = null, passBusy = false;
  const canSpeak = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
  function hush() { if (canSpeak) window.speechSynthesis.cancel(); $("pass-say").setAttribute("aria-pressed", "false"); $("pass-say").textContent = "Read aloud"; }
  async function showPassport(name) {
    passRun = name; hush();
    let r; try { r = await api("/api/passport?run=" + encodeURIComponent(name)); } catch (e) { $("run-pass").hidden = true; return; }
    if (passRun === name) drawPassport(r);
  }
  function deg(v) { return isFinite(+v) ? `${+(+v).toFixed(2)}°` : "–"; }       // a number from a file on disk: shown as a number or not at all
  function drawPassport(r) {
    const p = passNow = r.passport, sim = r.simulated ? "Simulated machine: not a measurement. " : "";
    $("run-pass").hidden = false; $("pass-body").hidden = !p; $("pass-run").textContent = "OpenGonio material passport · " + (r.simulated ? "simulated · " : "") + r.run;
    $("pass-make").hidden = !r.can_make; $("pass-make").disabled = passBusy; $("pass-make").textContent = passBusy ? "Making…" : p ? "Make again" : "Make passport";
    $("pass-make").className = "btn " + (p ? "ghost" : "btn-light");
    $("pass-say").hidden = !p || !canSpeak; $("pass-print").hidden = !p; $("pass-active").hidden = !p || !(S && S.axes.M2.installed);
    $("pass-kind").hidden = !p;
    if (!p) {
      $("pass-note").innerHTML = r.can_make
        ? codeify(`${sim}Five small networks are trained on this run's ${r.rows} values. They give a finish, one sentence about the surface and the directions worth measuring next. Takes a few seconds; nothing moves.`)
        : codeify(`No passport for this run: ${r.why || "it has no values"}.`);
      return;
    }
    const f = p.finish, feat = p.features, sc = p.scan, n = v => v == null ? "–" : v;
    $("pass-kind").className = "verdict " + (f ? "ok" : "lamp"); $("pass-kind").textContent = f ? "Finish from a rule" : "Too narrow for a finish";
    $("pass-finish").textContent = f ? f.class : "No finish";
    const steps = (f && f.scale) || [];
    $("pass-level").textContent = f ? `step ${f.level + 1} of ${steps.length}, dull to mirror` : "the run covers too little of the hemisphere";
    $("pass-scale").hidden = $("pass-ends").hidden = !f;
    $("pass-scale").innerHTML = steps.map((_, k) => `<li class="${k === f.level ? "on" : k < f.level ? "under" : ""}"></li>`).join("");
    if (f) { const ends = $("pass-ends").children; ends[0].textContent = steps[0]; ends[1].textContent = steps[steps.length - 1]; }
    $("pass-text").textContent = p.description;
    const tiles = [["Gloss share", feat.top1_share == null ? "–" : (100 * feat.top1_share).toFixed(1) + "<small>%</small>", "of the light, in the brightest 1 % of directions"],
      ["Highlight half-width", feat.highlight_width_deg == null ? "–" : (+feat.highlight_width_deg).toFixed(1) + "°",
        feat.highlight_width_deg != null ? "from the mirror direction to half its height"
          : feat.highlight_resolved === false ? "not resolved: too few shots near the mirror direction to tell" : "no highlight stands out of the base level"],
      ["Fit", p.fit.r2_log == null ? "–" : (+p.fit.r2_log).toFixed(2), "R² of log reflectance, on rows not trained on"],
      ["Directions", esc(String(n(sc.samples))), sc.left_out ? `${sc.left_out} more gave no value` : `${n(sc.near_mirror)} within 5° of the mirror direction`]];
    $("pass-vals").innerHTML = tiles.map(([k, v, note]) => `<div><dt>${k}</dt><dd>${v}</dd><dd class="note">${esc(note)}</dd></div>`).join("");
    const next = (p.next_directions || []).slice(0, 5);
    $("pass-next-h").hidden = $("pass-next").hidden = $("pass-next-note").hidden = !next.length;
    $("pass-next-rows").innerHTML = next.map(d => `<tr><td>${deg(d.theta_i)}</td><td>${deg(d.theta_r)}</td><td>${deg(d.delta_phi)}</td></tr>`).join("");
    $("pass-next-note").textContent = `The first ${next.length} of ${(p.next_directions || []).length} directions where the five networks disagree most; angles from the surface normal. The active plan chooses such directions itself.`;
    const rests = [sim.trim(), f && f.near ? `The finish is close to ${f.near}: another fit of the same run could give either.` : "", sc.relative ? "No white reference: shapes and ratios hold, levels do not." : "",
      "The finish is a rule on the networks' output; the design's classifiers are not trained (they need the MERL tables)."];
    $("pass-rests").textContent = rests.filter(Boolean).join(" ");
    $("pass-note").textContent = "";
  }
  $("pass-make").addEventListener("click", async () => {
    const name = passRun; passBusy = true; hush();
    $("pass-make").disabled = true; $("pass-make").textContent = "Making…"; $("run-pass").setAttribute("aria-busy", "true");
    $("pass-note").textContent = "Training five small networks on this run…";
    try { const r = await api("/api/passport", { run: name }); say(""); log(`Passport made: ${name}`, "ok"); passBusy = false;
      if (passRun === name) drawPassport(r); else if (passRun) showPassport(passRun); }           // another run was opened meanwhile: give its card its button back
    catch (e) { passBusy = false; if (!offline) { say(e.message); log(`Passport refused: ${e.message}`, "block"); }
      if (passRun === name) showPassport(name); else if (passRun) showPassport(passRun); }
    $("run-pass").setAttribute("aria-busy", "false");
  });
  $("pass-say").addEventListener("click", () => {               // the browser's own voice: nothing is sent anywhere
    if (!canSpeak || !passNow) return;
    if ($("pass-say").getAttribute("aria-pressed") === "true") { hush(); return; }
    const f = passNow.finish, u = new SpeechSynthesisUtterance((f ? `Finish: ${f.class}. ` : "") + passNow.description);
    u.lang = "en"; u.onend = u.onerror = hush;
    window.speechSynthesis.cancel(); window.speechSynthesis.speak(u);
    $("pass-say").setAttribute("aria-pressed", "true"); $("pass-say").textContent = "Stop reading";
  });
  $("pass-print").addEventListener("click", () => window.print());     // app.css prints this card alone, dark ink on white
  $("pass-active").addEventListener("click", () => { if (choosePlan) choosePlan("active"); reveal("run", "capture"); });

  let curveRows = null;
  function halfAngle(ti, tr, dphi) {                      // degrees in and out: the surface normal against the direction halfway between lamp and camera
    const d = Math.PI / 180, ci = Math.cos(ti * d), cr = Math.cos(tr * d), dot = Math.sin(ti * d) * Math.sin(tr * d) * Math.cos(dphi * d) + ci * cr;
    return Math.acos(Math.min(1, (ci + cr) / Math.sqrt(Math.max(2 + 2 * dot, 1e-12)))) / d;
  }
  function drawCurve() {
    if (!curveRows) return;
    const cv = $("curve"), dpr = Math.min(devicePixelRatio || 1, 2), W = cv.clientWidth, H = Math.round(W * +cv.dataset.aspect);
    if (!W) return;
    cv.style.height = H + "px"; cv.width = W * dpr; cv.height = H * dpr;
    const g = cv.getContext("2d"), K = OG.tokens(); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.font = `12px ${K.text}`;
    const mirror = curveRows.every(r => r.M4 === curveRows[0].M4);
    const absolute = !mirror && curveRows.some(r => r.brdf_per_sr);       // BRDF in 1/sr needs a white reference
    const yv = r => absolute ? (r.brdf_per_sr === "" ? null : +r.brdf_per_sr) : (r.linear_mean === "" ? null : +r.linear_mean);
    // out of the plane many shots share one reflection angle: those runs are points against the half angle, where a highlight is a peak
    const outOfPlane = !mirror && curveRows.some(r => { const p = Math.abs(+r.delta_phi) % 180; return p > 1 && p < 179; });
    const pts = curveRows.filter(r => r.valid !== "no").map(r => mirror ? [+r.M3, yv(r), 0]
      : outOfPlane ? [halfAngle(+r.theta_i, +r.theta_r, +r.delta_phi), yv(r), 0] : [+r.theta_r, yv(r), +r.theta_i])
      .filter(p => p[1] != null && isFinite(p[1]) && isFinite(p[0]));
    if (!pts.length) return;
    const L = 40, R = 10, T = 30, B = outOfPlane ? 50 : 34, xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);   // T: room above the plot for the axis words; B: the x axis title
    const x0 = outOfPlane ? 0 : Math.min(...xs), x1 = Math.max(...xs), y1 = Math.max(...ys) * 1.08 || 1;
    const X = x => L + (x - x0) / ((x1 - x0) || 1) * (W - L - R), Y = y => H - B - y / y1 * (H - T - B);
    g.strokeStyle = K.rule; g.fillStyle = K.ink2; g.lineWidth = 1;
    for (let i = 0; i <= 4; i++) { const y = y1 * i / 4; g.beginPath(); g.moveTo(L, Y(y)); g.lineTo(W - R, Y(y)); g.stroke(); g.fillText(y1 < 10 ? y.toFixed(2) : y.toFixed(0), 2, Y(y) + 4); }
    g.fillText((absolute ? "BRDF, per sr" : "brightness, relative") + (mirror ? " · against table angle M3" : outOfPlane ? " · against the half angle" : " · against reflection angle θr"), 2, 14);
    if (outOfPlane) { const t = "half angle from the mirror direction"; g.fillText(t, Math.max(L, (L + W - R - g.measureText(t).width) / 2), H - 8); }
    g.textAlign = "center";
    for (let i = 0; i <= 4; i++) { const x = x0 + (x1 - x0) * i / 4; g.fillText(x.toFixed(x1 - x0 < 10 ? 1 : 0) + "°", X(x), H - B + 16); }
    g.textAlign = "left";
    const groups = {}; pts.forEach(p => (groups[p[2]] = groups[p[2]] || []).push(p));
    const keys = Object.keys(groups).sort((a, b) => a - b);
    keys.forEach((k, i) => {
      const t = keys.length > 1 ? i / (keys.length - 1) : 1;
      g.strokeStyle = keys.length > 1 ? OG.alpha(K.blue, 0.35 + 0.65 * t) : K.blue; g.fillStyle = g.strokeStyle; g.lineWidth = 1.75;
      const s = groups[k].sort((a, b) => a[0] - b[0]);
      if (outOfPlane) {                                              // a cloud, not a curve: points only
        g.fillStyle = OG.alpha(K.blue, 0.75); s.forEach(([x, y]) => { g.beginPath(); g.arc(X(x), Y(y), 2.75, 0, 7); g.fill(); }); return;
      }
      if (keys.length === 1) {                                       // one curve: a soft fill under it
        const grd = g.createLinearGradient(0, T, 0, H - B); grd.addColorStop(0, OG.alpha(K.blue, 0.28)); grd.addColorStop(1, OG.alpha(K.blue, 0));
        g.fillStyle = grd; g.beginPath(); g.moveTo(X(s[0][0]), Y(0)); s.forEach(([x, y]) => g.lineTo(X(x), Y(y))); g.lineTo(X(s[s.length - 1][0]), Y(0)); g.fill();
        g.fillStyle = g.strokeStyle;
      }
      g.beginPath(); s.forEach(([x, y], j) => j ? g.lineTo(X(x), Y(y)) : g.moveTo(X(x), Y(y))); g.stroke();
      s.forEach(([x, y]) => { g.beginPath(); g.arc(X(x), Y(y), 2.5, 0, 7); g.fill(); });
    });
    if (mirror) {                                                    // the peak: where the table really faces the camera
      const pk = pts.reduce((a, b) => (b[1] > a[1] ? b : a));
      g.strokeStyle = K.ink2; g.setLineDash([3, 4]); g.beginPath(); g.moveTo(X(pk[0]), T); g.lineTo(X(pk[0]), H - B); g.stroke(); g.setLineDash([]);
      g.fillStyle = K.ink; g.textAlign = X(pk[0]) > W - 110 ? "right" : "left";
      g.fillText(`peak ${pk[0].toFixed(1)}°`, X(pk[0]) + (g.textAlign === "right" ? -6 : 6), T + 12); g.textAlign = "left";
    }
    const top = pts.reduce((a, b) => (b[1] > a[1] ? b : a));
    cv.setAttribute("aria-label", mirror ? `Brightness against table angle, ${pts.length} shots`
      : outOfPlane ? `${absolute ? "BRDF" : "Brightness"} against the half angle, ${pts.length} shots; the highest is ${top[0].toFixed(1)}° from the mirror direction`
      : `BRDF against reflection angle for ${keys.length} incidence angles`);
  }
  window.addEventListener("og:theme", () => { drawCurve(); drawPose(); });
  if ("ResizeObserver" in window) { let w = 0; new ResizeObserver(() => { const now = $("curve").clientWidth; if (now !== w) { w = now; drawCurve(); } }).observe($("result"));
    new ResizeObserver(() => drawPhotos()).observe($("run-photos"));
    $("photo-pick").addEventListener("input", e => pickPhoto(Number(e.target.value) - 1));
    $("photo-strip").addEventListener("click", e => { if (!photoData) return;
      const b = e.currentTarget.getBoundingClientRect(); pickPhoto(Math.floor((e.clientX - b.left) / b.width * photoData.rows.length)); }); }
  window.addEventListener("resize", () => { clearTimeout(drawCurve.t); drawCurve.t = setTimeout(drawCurve, 120); });

  refresh().then(() => { if (S && S.mode !== "disconnected") grab(); });
})();
