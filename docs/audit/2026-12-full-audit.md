# Full Spectrum Audit: OpenGonio, whole project

**Date**: 2026-12-12 (audit), 2026-12-13 (fixes, build-out and the findings they brought: C8 to C13, R14 to R23)
**Mode**: Repo Health (plus the uncommitted work of rounds 18 to 25)
**Source**: working tree on top of `origin/main` 2f0c03f
**Lenses Run**: 10/10 (the lens checklists are written for a React and Rust desktop app; each was applied to what this repo has: a static website in plain JavaScript, a Python package with a small web app, MicroPython firmware)
**Lenses Skipped**: none

Evidence: every website page (13), the project map and the control app loaded in Chrome at 1280 and 393 px, light and dark (45 loads, full-page screenshots); axe-core through `tools/a11y_audit.py`; a scan of all 1,091 files for damage, stale numbers and open placeholders; the 626 tests. Not run: Safari, Firefox, a screen reader, any hardware.

State column: **fixed** = fixed in round 26 with a test; **open** = not fixed, reason given. The lens reports below describe the project as it was found on 2026-12-12; the tables here and the addendum at the end give the state after the fixes.

---

## Master Verdict: APPROVE WITH CHANGES

The project is consistent and well guarded: one design system on every page, no script errors, no sideways scroll, a hardened local server, 626 passing tests. The changes it needs are about the newest work: the material passport was not connected to the app, the stage list or the first pages; one page opens scrolled under its header on a phone; the passport turned bad input into a confident answer; and the network models do not meet their own accuracy goal yet.

Building the fixes found six more faults of the same kind as C2 (a confident answer the data does not carry) and one in the app that no test could see (C8). After round 26: 12 of 13 critical issues fixed with tests, C7 open; 18 of 23 recommendations fixed, 5 open (R8, R11, R12, R13, R19).

## Verdict by Lens

| # | Lens | Verdict | Critical | Recommendations | Open after round 26 |
|---|------|---------|----------|-----------------|---------------------|
| 1 | Design Engineer | APPROVE WITH CHANGES | 1 (C5) | 6 (R2, R3, R4, R9, R16, R21) | – |
| 2 | UX Engineer | APPROVE WITH CHANGES | 4 (C3, C4, C8, C11) | 5 (R4, R7, R16, R18, R23) | – |
| 3 | Frontend Engineer | APPROVE WITH CHANGES | 2 (C3, C8) | 2 (R1, R10) | – |
| 4 | Backend Engineer | APPROVE WITH CHANGES | 2 (C2, C13) | 2 (R5, R6) | – |
| 5 | Structural Engineer | APPROVE | 0 | 1 (R11) | R11 |
| 6 | Repo Maintainer | APPROVE WITH CHANGES | 2 (C1, C4) | 1 (R23) | – |
| 7 | Production Readiness | APPROVE WITH CHANGES | 7 (C1, C2, C7, C9, C10, C11, C12) | 4 (R6, R13, R19, R22) | C7, R13, R19 |
| 8 | DX Engineer | APPROVE WITH CHANGES | 0 | 6 (R5, R7, R8, R17, R20, R22) | R8 |
| 9 | Performance Engineer | APPROVE | 0 | 1 (R10) | – |
| 10 | Accessibility Engineer | APPROVE WITH CHANGES | 1 (C6) | 5 (R3, R9, R12, R14, R15) | R12 |

Counts are taken from the two tables below: an issue named by two lenses counts for both.

## All Critical Issues (Must Fix)

| # | Issue | Lens(es) | File(s) | Impact | Fix | State |
|---|-------|----------|---------|--------|-----|-------|
| C1 | A scripted edit repeated one paragraph 11,623 times in a wiki page; all tests passed and the damaged page went into the round 24 zip | Repo, Production | `wiki/src/3D-scanning.md` | 16 MB page, 12 MB export | Page restored in round 25. Guard for every text source, not only the wiki | fixed |
| C2 | The passport turns non-finite input (`nan`, `inf` in `curve.csv`) into "Mirror-like surface" with empty numbers | Production, Backend | `passport/ensemble.py`, `passport/passport.py` | A confident wrong answer from bad data | Drop and count such rows; refuse a passport whose numbers are not finite | fixed |
| C3 | `wiring.html` opens 70 px scrolled on a phone; the first line of the title sits under the header | UX, Frontend | `docs/og/wiring-page.js`, `docs/og/build-page.js` | First impression broken on phones | Scroll only the chip row sideways, never the page | fixed |
| C4 | The material passport is reachable only from the command line and one website page: not in the control app, the stage list, the README or the project map's tour | UX, Repo | app, `.github/phases.yml`, `README.md`, `tools/explore_graph.py` | A finished feature nobody finds | Passport card in the app, a milestone in stage 17, README and map entries | fixed |
| C5 | On `network.html` the network picture is wider than its card at desktop width: the output neuron is cut off | Design | `docs/og/network.css` | The picture the page is about needs sideways scrolling | Minimum width only on narrow screens | fixed |
| C6 | `tools/a11y_audit.py` now ends with 8 violations on `inside.html`. All 8 are misreads: axe takes the background of text inside closed `<details>` for the footer's | Accessibility | `tools/a11y_audit.py` | The documented "0 violations" could not be reproduced | Second opinion from the computed colours of the element and its ancestors; a real failure still fails | fixed |
| C7 | The networks miss their own goals on simulated runs: R² of log reflectance about 0.78 (goal 0.99), spread against error about 0.5 (goal 0.6) | Production | `passport/ensemble.py` | Finish and description rest on a model that under-reads highlights | Stated in every output and page. Needs highlight-weighted training and real data | open |
| C8 | Control app: with a finished capture in the session, an earlier run chosen from the list stays on screen for one poll (2 s), then the page puts the last capture back. Seen in Chrome; no test drives the page | UX, Frontend | app `app.js` | The list of earlier runs cannot be used after any capture | Show a finished capture once (`autoShown`), not whenever it is not on screen | fixed |
| C9 | The passport's highlight width (the design's spread of the half angle over the brightest 1 % of directions) reads about 1° whatever the surface: 0.84°, 0.67°, 0.99° for roughness 0.25, 0.30, 0.45, true half-widths 2.3°, 3.3°, 7.7° | Production | `passport/features.py` | A number, and a change-detection signal, that does not follow the surface | Half angle at half height, cut at three lamp-to-camera angles; given only when the run's shots can carry it (8 within 5° of the mirror direction, one inside half the width). Of 45 simulated cases, 18 pass the rule, the furthest 21 % off | fixed |
| C10 | The same run gave "semi-gloss" without a white reference and "satin" with one: the networks trained on values hundreds of times larger | Production | `passport/ensemble.py` | The finish depended on the unit of the input | Every run is brought to a middle value of 0.2 before the logarithm; levels are reported only with a white reference | fixed |
| C11 | A run that looks at one small patch (a mirror sweep, a small in-plane grid) got a finish and a sentence | Production, UX | `passport/passport.py` | A description of the whole surface from one line through it | `coverage`: under 30° of half angle, 20° of difference angle or 30° about the half-way direction gives no finish and says which plan to run | fixed |
| C12 | A passport did not say that its run was simulated; copied out of its folder it read as a measurement | Production | `passport/passport.py`, `passport/card.py` | Against the project's first rule (every number says what it is) | `scan.simulated`; the sentence starts with "Simulated:"; the card says so at the top | fixed |
| C13 | `scan.left_out` counted 0 where 3 of 48 shots had no usable value (empty cells were dropped before the count) | Backend | `passport/ensemble.py` | The passport under-reported what it left out | Count every row without a finite value | fixed |

## Cross-Cutting Concerns

| Concern | Flagged By | Root Cause | Unified Fix |
|---------|-----------|------------|-------------|
| New work lands without being connected to the places a user starts from | UX, Repo, DX | No checklist for "where does a new feature appear" | `test_integration_map.py`: the README, the start page, the site menu, the project map and its tour, the wiki sidebar, the stage list, the command line and the app all lead to the passport |
| A model answers where the data cannot carry the answer (C2, C9 to C13) | Production, Backend, UX | The networks always return a number; nothing asked whether the run's shots support it | Each output carries its own condition (`coverage.enough`, `highlight_resolved`, `scan.relative`, `scan.simulated`, `scan.left_out`); when it fails the value is empty and a sentence says why |
| What a page does over time is not covered by tests of its text (C8) | Frontend, UX | The app's tests read the script; none run it | Found by driving the page in a browser. The check is recorded (wiki, Accessibility); a harness that runs `app.js` is not built |
| Generated or scripted edits can damage text silently | Repo, Production | Edits by position or by replace, no guard on size or repetition | `test_repo_integrity.py` over all text sources |
| A number written by hand next to a number computed by code drifts | Frontend, Repo | Fallback text in HTML (77 parts, model has 86) | Test ties the fallback to the model |
| Checks that depend on the page layout produce false alarms | Accessibility | axe and closed `<details>` | Verify with computed styles before failing |

## All Recommendations

| # | Recommendation | Lens | File(s) | Fix | State |
|---|---------------|------|---------|-----|-------|
| R1 | Start page says 77 parts until the model loads, then 86 | Frontend | `docs/index.html` | Correct number; test against the model | fixed |
| R2 | Control app at 1280 px with a result shown: columns 731, 751 and about 2150 px tall; the lower two thirds of the left and middle are empty | Design | app `index.html`, `app.css` | Result, material and passport in a band of their own under the columns; a phone gets a Result tab. After: 731, 751, 906 px | fixed |
| R3 | Checkboxes 13 px, radio buttons 20 px, one link 22 px high | Design, A11y | `og.css` | 20 px controls in the lamp colour; link padding | fixed |
| R4 | `network.html` hero has an empty right half; first sample is an edge case (lamp 0.9°, camera 0°) | Design, UX | `docs/network.html`, `nn-math.js` | The path from a run to a passport in four steps, in words (no number to mistake for a result); an ordinary first sample | fixed |
| R5 | Passport errors show raw operating-system text | DX, Backend | `passport/ensemble.py` | Say which file is missing and which command writes it | fixed |
| R6 | `passport.json` is written in place | Production, Backend | `passport/passport.py` | Write to a temporary file, then rename | fixed |
| R7 | The measuring loop exists only as a simulation command | UX, DX | `plans/active.py`, `cli.py`, app | `opengonio capture active`, and the Active plan in the app. Simulated machine: 96 shots in 5 rounds take about 4 s. Not run on a machine | fixed |
| R8 | Stages 3 to 5 cannot be trained by a user who has the MERL files | DX | `passport/` | Not built: labels from the material names, splits by material, a network with several heads and the training commands. They need the tables to train and to be judged; nothing here could check them | open |
| R9 | The project map is a third-party dashboard: dark only, 10 to 11 px text, buttons 19 to 21 px high | Design, A11y | `docs/explore/` | Small override sheet for text size and button height; its look stays its own | fixed (sizes); look open |
| R10 | The app polls its scrolling boxes every 2 s for ever | Performance, Frontend | app `app.js` | Look again only when the device strip or the log changes, and on resize | fixed |
| R11 | `cli.py` holds every command (over 600 lines) | Structural | `cli.py` | Leave; one file per command group would touch every test | open (deliberate) |
| R12 | No Safari, Firefox or screen-reader run | A11y | – | By hand on the owner's machines | open |
| R13 | RGL reader not checked against the database authors' loader or a real file | Production | `rgl.py` | Needs the owner's permission or a real file | open |
| R14 | `tools/a11y_audit.py` read the app before any result was on screen and with its tools folded; it printed "plan playback not audited" on a machine where the twin runs | Accessibility | `tools/a11y_audit.py` | A capture and a passport before the page is read; the fold opened; a second pass at a phone's size on the Result tab | fixed |
| R15 | The plan chooser was five tab stops, and its arrow keys could choose a plan that is switched off (no tilt axis) | Accessibility | app `app.js` | One tab stop; arrows move inside it and pass over such plans | fixed |
| R16 | A run that leaves the plane of lamp and camera was drawn as lines against the reflection angle: many shots share one angle, the lines cross | Design, UX | app `app.js` | Points against the half angle (0° at the mirror direction); the page's formula is tested against the software's | fixed |
| R17 | On the command line the simulated machine has only the axes `machine.yaml` says are built: adaptive, active and isotropic plans could be tried in the app but not there | DX | `cli.py` | `--all-axes` with `--sim`; the refusal says so | fixed |
| R18 | The twin's note under an active run said "an adaptive run is several runs" | UX | app `server.py` | "this run is several passes" | fixed |
| R19 | The web demo (`docs/app`, Python in the browser) was not opened with the new plan and card: this environment's network refuses the address its Python runtime loads from | Production | `docs/app/` | Its conditions are tested instead (the demo's own zip, only numpy and PyYAML importable, threads inline). Open it once after publishing | open |
| R20 | The passport's "no curve.csv" message did not name the command that writes it | DX | `passport/ensemble.py` | Names `opengonio curve` | fixed |
| R21 | The list of earlier runs grows to 50 rows and stretches its column | Design | app `app.css` | Its own scroll above 17.5 rem; on a phone the page scrolls | fixed |
| R22 | The paper was not rebuilt where this audit ran: `biber` was missing, so `make all` skipped the step with one line in its log (PDF dated 2026-12-02). With `biber` installed and the paper's document class missing, `make all` stopped on a LaTeX error | Production, DX | `Makefile` | The step asks for the class and the bibliography package before it starts LaTeX and skips with the install line. Paper rebuilt on 2026-12-13: 13 pages, the same words as the committed PDF | fixed |
| R23 | The README's picture of the app showed it as it was in early November: three plans, no step guide, the curve in a column | Repo, UX | `docs/assets/screens/`, `tools/readme_screens.py` | Retaken with an active run and its passport on screen; the recipe uses the installed Chrome and predicates the app's security policy allows; a test keeps recipe and description in step | fixed |

---

# Lens Reports

---

## 1. Design Engineer

**Verdict**: APPROVE WITH CHANGES

**Files reviewed**

| File | Visual Role | Risk |
|------|-------------|------|
| `docs/og/og.css`, `nav.css`, `lab.css` | Tokens and shared parts for all pages and the app | Low |
| `docs/og/network.css`, `docs/network.html` | The newest page | Medium |
| app `index.html`, `app.css` | Control app | Medium |
| `docs/explore/` | Project map (third-party bundle) | Medium |

**Critical**: C5 (network picture cut off at desktop width).

**Recommendations**: R2 (app columns unbalanced), R3 (small form controls), R4 (empty hero half), R9 (project map sizes).

**Found while fixing (2026-12-13)**: R16 (out-of-plane runs drawn as crossing lines), R21 (run list stretches its column).

**Design System Compliance**: one token set (`--ground…`, `--ink…`, `--light`, `--patch-*`, `--s-*`, `--step-*`) on all 13 pages and in the app; the new stylesheet uses tokens only, no raw colours. The project map is the one place outside the system.

**Visual State Coverage**

| Component/Element | Hover | Focus | Active | Disabled | Loading | Empty | Error | Dark Mode |
|-------------------|-------|-------|--------|----------|---------|-------|-------|-----------|
| Site header, menus, footer | yes | yes | yes | – | – | – | – | yes |
| Buttons (`.btn`, `.btn-light`) | yes | yes | yes | yes | – | – | – | yes |
| Network walk-through | yes | yes | yes | yes (Back, Next at the ends) | text shown until the script runs | "Train to see the error fall" | script failure leaves the no-script text | yes |
| App step guide, device strip | yes | yes | yes | yes | "Not connected" | yes | `last_error` line | yes |
| App passport card | – | – | – | – | – | – | – | missing before round 26 |
| Project map | own | own | own | own | own | own | own | dark only |

**Verdict Details**
- Design Token Fidelity: PASS
- Visual State Coverage: PASS
- Dark Mode Parity: PASS (project map excepted)
- Animation Quality: PASS (reduced motion honoured; checked with the setting on)
- Visual Consistency: CONCERNS (app column balance, project map)

---

## 2. UX Engineer

**Verdict**: APPROVE WITH CHANGES

**User Journey Map** (a newcomer who wants a material passport)

| Step | Trigger → Action → Feedback | Mark |
|------|------------------------------|------|
| 1 | Opens the start page → reads "try the app", "build book", "how light reflects" | WARN: nothing about the networks or the passport |
| 2 | Opens the app → connects the simulated machine → homes → runs a capture | OK: the step guide says what is next |
| 3 | Looks for the passport of that run | FAIL: not in the app; only `opengonio passport make` in a terminal |
| 4 | Finds `network.html` in the Learn menu → follows twelve steps | OK |
| 5 | Wants the machine to choose the next shots itself | FAIL: `passport simulate` only; no capture plan |
| 6 | Opens the wiring page on a phone at the bench | FAIL: title under the header (C3) |

**Critical**: C3, C4.

**Recommendations**: R4 (first sample), R7 (loop as a capture plan), a "what is this" line where the passport first appears.

**Found while fixing (2026-12-13)**: C8 (a chosen earlier run is replaced by the last capture), C11 (a finish from a run that looks at one small patch), R16, R18 (the twin's note names the wrong plan).

**Interaction Consistency Check**: step walk-throughs use the same Back / numbered steps / Next bar on the light, wiring, build and network pages. The network page adds a link to a step (`#step-9`), which the others have as `#step=`; both work, the spelling differs.

**Verdict Details**
- Discoverability: CONCERNS (passport)
- Flow Completeness: CONCERNS (no path from a run to its passport in the app)
- Error Recovery: PASS
- Feedback & Status: PASS
- Consistency: PASS

---

## 3. Frontend Engineer

**Verdict**: APPROVE WITH CHANGES

**Files reviewed**: `docs/og/*.js` (27 scripts, all pass `node --check`), app `app.js` (769 lines), `nn-math.js`, `nn-page.js`.

**Critical**: C3 (`scrollIntoView` on load moves the page).

**Recommendations**: R1 (hand-written fallback number), R10 (polling).

**Found while fixing (2026-12-13)**: C8. The app's tests read `app.js` as text; nothing runs it, so a fault in what the page does over time passes them.

**Render Path Analysis**: no framework. Each page script draws from one state object on an event; the app redraws from `/api/state` every 2 s (0.4 s during a capture) and writes a status text only when it changes. The network page recomputes one forward and one backward pass per redraw (35 weights) and trains 25 epochs in one call (4,500 training and 1,500 validation passes; 18 to 51 ms in Node.js here, the first call the slowest).

**Type Safety Assessment**: plain JavaScript, no types. The guard is behaviour: page arithmetic is tested against the Python implementation in Node (`test_network_page.py`, `test_correction_web.py`), and the network page's script is run through all 48 step and activation combinations.

**Verdict Details**
- Component Architecture: PASS
- State Management: PASS
- Type Safety: PASS (by tests)
- Rendering Performance: PASS
- Bundle Impact: PASS (largest files: CAD model 0.97 MB, loaded when the 3D view is near; project map bundle 2.3 MB)

---

## 4. Backend Engineer

**Verdict**: APPROVE on 2026-12-12; APPROVE WITH CHANGES with C13

**Files reviewed**: `app/server.py` (928 lines), `passport/*.py`, `published.py`, `rgl.py`, `station.py`.

**Critical**: none of its own (C2 shared with Production).

**Recommendations**: R5, R6.

**Found while fixing (2026-12-13)**: C13 (rows without a value dropped before they were counted).

**Error Path Analysis**: commands catch `OSError` and `ValueError`, print `command: reason` to standard error and return 2. The server answers API errors as JSON with the reason; the app shows `last_error`. Gap found: the passport passed non-finite numbers through (C2).

**Resource Lifecycle Audit**

| Resource | Allocated In | Cleaned Up In | Error Path Cleanup | Risk |
|----------|-------------|---------------|-------------------|------|
| Serial ports, camera | `App.connect` | `App.disconnect`, STOP | yes | Low |
| Capture thread | `App.run` | ends with the job; STOP sets a flag | yes | Low |
| Temporary zip in a release | `scripts/release.sh` | `trap … EXIT` | yes | Low |
| `passport.json` | `passport.make` | – | partial file on a crash (R6) | Low |

**Verdict Details**
- Error Handling: PASS after C2
- Concurrency Safety: PASS (one job at a time; state under a lock)
- Resource Management: PASS
- IPC Correctness: PASS (Host check, Origin check on POST, pairing code for other devices, `SameSite=Strict` cookie)
- File System Safety: PASS (run names resolved and required to stay inside the data folder)

---

## 5. Structural Engineer

**Verdict**: APPROVE

**Dependency Map**

```
cli ──► plans ──► gantry (config, kinematics, collision)
 │        ▲
 │        └── passport.planner (reuses the plans' reachable poses)
 ├──► fit ◄── passport.passport, passport.planner (surface model, GGX fit)
 ├──► passport: network ◄ train ◄ ensemble ◄ features ◄ passport ; halfdiff ◄ ensemble, features, planner ; describe ◄ passport
 ├──► scan ──► scan.sight ──► app/static/og/model/rig.js (the CAD model the app shows)
 └──► app.server ──► everything above through the same functions the commands call
docs/og/nn-math.js  ═ tested equal to ═  passport/network.py
```

No cycles. `passport` depends on `fit`, `plans` and `gantry`; nothing depends on `passport` except `cli` (and, from round 26, the app).

**Boundary Crossing Analysis**

| Crossing | From → To | Clean? | Notes |
|----------|-----------|--------|-------|
| Website ↔ Python | `nn-math.js` ↔ `network.py` | yes | Same numbers by test, not by shared code |
| Software ↔ CAD | `scan/sight.py` → `rig.js` | yes | Reads the packaged model; a test ties part names |
| Run folder ↔ passport | `curve.csv` or `measurements.csv` → `passport/` | yes | Two input shapes, one reader |

**Recommendations**: R11; keep the finish bounds in one place (`features.BOUNDS`, recomputed by a test).

**Verdict Details**
- Dependency Direction: PASS
- Module Coupling: PASS
- Cohesion: PASS
- Layer Boundaries: PASS
- Change Propagation: PASS

---

## 6. Repo Maintainer

**Verdict**: APPROVE WITH CHANGES

**Critical**: C1, C4 (shared with UX).

**Convention Compliance Checklist** (the repo's own rules, `CLAUDE.md`)

| Convention | Status | Notes |
|-----------|--------|-------|
| Sources of truth edited, generated files rebuilt | PASS | CI replay "generated files up to date" passes |
| New page in `GROUPS` and `PATH`, section links in `nav.onpage` | PASS | `network.html` |
| Wiki page in the sidebar | PASS | `Material-passport.md` |
| README at most 150 lines, only what a builder needs first | PASS | but no pointer to the passport (C4) |
| Parts only from the three stores, no soldering | PASS | no part added since round 17 |
| Unknowns marked `[TBD]` | PASS | 136 markers, most in the trainer and release pages |
| Acronyms written out once | PASS on the pages read |
| No invented results | PASS | simulated numbers are labelled; goals not met are stated |
| Steps in `.github/phases.yml` | CONCERNS | no step for the passport (C4) |
| Guard against damaged text | CONCERNS | wiki only (C1) |

**Reuse Opportunities**: the planner already reuses `plans.adaptive.poses_for`; the passport's rendering parameters reuse `fit.fit`. The description's colour table could feed the Render page's swatches later.

**Verdict Details**
- File Organization: PASS
- Naming Consistency: PASS
- Import Hygiene: PASS
- Code Reuse: PASS
- Lint Compliance: PASS (`make check`)

---

## 7. Production Readiness

**Verdict**: APPROVE WITH CHANGES

**Critical**: C1 (shared with Repo), C2, C7 (open).

**Found while fixing (2026-12-13)**: C9 (highlight width does not follow the surface), C10 (finish depends on the unit of the input), C11, C12 (a passport that does not say it is simulated), R19 (web demo not opened with the new work).

**Failure Mode Analysis**

| Scenario | What Fails | User Impact | Recovery | Handled? |
|----------|-----------|-------------|----------|----------|
| `curve.csv` holds `nan` or `inf` | passport numbers | wrong sentence, no warning | – | no → fixed (C2) |
| Fewer than 16 rows | passport | clear message, exit 2 | measure more | yes |
| Run folder without `curve.csv` | passport | raw system text | – | weak → fixed (R5) |
| Crash while writing `passport.json` | file cut short | next `diff` fails on JSON | make again | weak → fixed (R6) |
| Highlight narrower than the candidate spacing | finish reads low | wrong finish level | more shots near the mirror direction | reported (`near_mirror`), not solved |
| Wiki text damaged by an edit | docs, exports | 16 MB page shipped once | restore | guard added (C1) |
| Colour LED driver | – | blocked in software, never switched | – | yes (existing interlock) |
| Another website calls the local app | – | refused (Host and Origin checks) | – | yes |

**Environment Checklist**

| Concern | Dev | Prod | Gap? |
|---------|-----|------|------|
| File paths | repo folder | installed package | no: model and config are read through package resources |
| Network | none needed | none needed | no |
| Permissions | user folder | user folder | no |
| Config | `machine.yaml` | `opengonio init` writes one | no |
| Build output | `make all` | wheel job in CI installs and runs `sim-demo` | no |
| Python | 3.13 here | 3.11 to 3.13 | 3.12 runs on GitHub only |
| Console encoding | UTF-8 | Windows code page | no: suite passes with an ASCII console |

**Recommendations**: R6, R13, and a hardware run of everything marked "simulated".

**Verdict Details**
- E2E Flow: PASS on the simulated machine; no hardware evidence
- Error Recovery: PASS after C2
- Data Integrity: PASS after R6
- Environment Parity: PASS
- Observability: PASS (station log lines, `last_error`, run manifests)

---

## 8. DX Engineer

**Verdict**: APPROVE WITH CHANGES

**Error Message Audit**

| Error Scenario | Message before | What is needed | Message after |
|---------------|----------------|----------------|---------------|
| Passport of a folder without a curve | `passport: [Errno 2] No such file or directory: '…/curve.csv'` | which file, which command makes it | `passport: <folder> has no curve.csv or measurements.csv; capture a run or give the run's folder` |
| Bad numbers in the curve | none | how many rows, what happens | `3 rows without a finite value were left out`; refusal when too few remain |
| Fewer than 16 rows | `<run>: 9 rows with a reflectance value; a passport needs at least 16` | fine | unchanged |
| Blocked sight line | names the ring, the share and the parts in the way | fine | unchanged |
| Published file of neither database | names both formats | fine | unchanged |

**Developer Journey**: first use is `opengonio --sim mirror sim-demo`, then `opengonio app --sim mirror`; the grouped `--help` lists every command. Daily use is `capture`, `fit`, `compare`, `passport`. Friction: the loop that chooses its own shots could not be run (R7); training stages 3 to 5 had no command (R8).

**Recommendations**: R5, R7, R8.

**Found while fixing (2026-12-13)**: R17 (the command line's simulator cannot try the tilt-axis plans), R20 (the missing-file message does not name `opengonio curve`).

**Verdict Details**
- Error Quality: PASS after R5
- Defaults & Config: PASS
- Keyboard Experience: PASS
- Discoverability: CONCERNS before C4
- Workflow Integration: PASS (JSON on standard output, exit codes 0 and 2)

---

## 9. Performance Engineer

**Verdict**: APPROVE

**Resource Budget**

| Resource | Now | Concern? |
|----------|-----|----------|
| App requests | 1 state request every 2 s, every 0.4 s during a capture | no |
| App timers | state poll; a 2 s scan of scrolling boxes that never stops (R10) | minor |
| Memory growth | run list and log are bounded by the session; no growing caches | no |
| Passport of 612 rows | 3.8 s (five networks, at most 400 epochs each); 91 rows: about 1 s; 1,223 rows: 4.5 s | no |
| Planner, 1,223 candidates, 16 picks | about 0.01 s | no |
| Active capture, simulated machine, 96 shots in 5 rounds | 3 to 4.5 s | no |
| Sight-line check, 7 rings | about 3 s | no |
| Test suite | 626 tests in about 200 s | no |
| Largest downloads | CAD model 0.97 MB (lazy), project map 2.3 MB | no |

**Hot Path Analysis**: the capture loop is bound by the motors and the camera, not by software. In the browser the hot paths are the 3D views (drawn only when visible; still frame with reduced motion) and the state poll.

**Recommendations**: R10; keep the standard grid cached (it is).

**Verdict Details**
- Memory Management: PASS
- IPC Efficiency: PASS
- I/O Patterns: PASS
- Startup Impact: PASS
- Long-Session Stability: PASS

---

## 10. Accessibility Engineer

**Verdict**: APPROVE WITH CHANGES

**Critical**: C6.

**Keyboard Navigation Walkthrough** (`network.html`)

| Step | Action | Expected Focus | Expected Announcement | Handled? |
|------|--------|---------------|----------------------|----------|
| 1 | Tab from the address bar | "Skip to the content" | link | yes |
| 2 | Tab through the header | menus, theme button | names | yes |
| 3 | Tab to the controls | activation, learning rate, next sample, new weights | labels | yes |
| 4 | Tab to the step bar | Back, 1 to 12, Next | "3 · Hidden layer 1: the weighted sum", current step marked | yes |
| 5 | Enter on Next | stays on Next | status: "Step 4 of 12 …" | yes |
| 6 | Tab into the panel | "Take this step", batch size, train buttons when shown | names | yes |

**ARIA Checklist**

| Element | Role | Label | States | Keyboard | Notes |
|---------|------|-------|--------|----------|-------|
| Network picture | `img` | fixed label and a title with the current step | – | scroll region gets a tab stop when it overflows | every number is also in the panel as text |
| Step buttons | button group | each step's title | `aria-current="step"` | Tab, Enter | – |
| Step panel | `region` | its heading | – | – | – |
| Status line | `status` | – | text changes once per action | – | – |
| Error chart | `img` | start and end values in the label | – | – | – |

**Recommendations**: R3, R9, R12.

**Found while fixing (2026-12-13)**: R14 (the audit tool read the app with no result on screen and its tools folded), R15 (five tab stops for one choice; arrows reach switched-off plans).

**Verdict Details**
- Screen Reader Compatibility: PASS by rules; no screen reader used
- Keyboard Navigation: PASS
- Focus Management: PASS (tour dialog returns the page as it was)
- Color Contrast: PASS (axe's contrast findings on the Inside page, 8 on 2026-12-12 and 17 on 2026-12-13, are contradicted by the computed colours; the footer text measures 7.6:1)
- Motion Sensitivity: PASS

---

# Addendum: what round 26 changed and how it was checked

| Area | Change | Check |
|------|--------|-------|
| Control app layout | Capture, run quality and earlier runs in the right column; curve, material and passport in a Result band under the three columns; a fifth tab (Result) on a phone | Chrome at 1280, 1000 and 393 px, light and dark: columns 731, 751, 906 px at 1280 px; no sideways scroll; no script errors |
| Control app, passport card | Make, read aloud (the browser's voice), print (the card alone), next directions, a step to the Active plan | `software/tests/test_app_passport.py` (24 tests); axe: 0 violations; print view looked at |
| Control app, Active plan | `plans/active.py` as a capture: 32 fixed directions, then 16 at a time | Simulated machine: 96 shots, 5 rounds, 3 to 4.5 s; a stop in the middle is listed as stopped |
| Passport | Conditions on every answer (C9 to C13); a printable card; Unity and Unreal values; the passport request holds no machine lock | `software/tests/test_passport.py` (26 tests) |
| Command line | `capture active`, `--all-axes` for the simulated machine | `software/tests/test_active.py` (6 tests); run by hand: capture 3.1 s, passport 1.1 s |
| Website | Start page panel, network page first screen and tables, README, project map idea and tour step, stage 17 milestone M56 with three steps | `software/tests/test_integration_map.py` (7 tests); the two pages looked at in Chrome |
| Audit tool | Reads the app with a result on screen, its tools unfolded, and at a phone's size | 13 pages and the app, light and dark: 0 violations |

Tests: 626 before round 26, 695 after.

### Round 27 (2026-12-13)

| Part | What changed | Check |
|---|---|---|
| Two tests failed on the owner's computer (Python 3.12.13) and passed here | Cause: training amplifies rounding, and both tests asserted an exact class on a value that sits on a decision bound (share 0.089 to 0.129 against 0.11; width 2.01° to 2.18° against 2.008°; inputs changed by one part in 10^12, eight fits). The tests now assert what holds on any computer; a finish within 20 % of a bound names its neighbour (`finish.near`, sentence, card, app) | `software/tests/test_passport.py` (28 tests); wiki Material passport, Limits |
| Website | `derivation.html`: 18 numbered equations with their derivation, then 2 to 4 rounds in a row with every number, a table of 200 rounds, one step with two samples; prints as a PDF | `software/tests/test_derivation_page.py` (10 tests: every round equals the Python network); axe: 0 violations, light and dark; looked at in Chrome at 1280 and 393 px and as a print |

Tests: 710 after round 27.

### Round 28 (2026-12-13)

| Part | What changed | Check |
|---|---|---|
| Website | `pipeline.html`: one row followed through every stage (encode with a choice of three encodings, scale and logarithm, forward, backward, training, five networks, decode, planner, lobes, finish, parameters, sentence, passport), 39 or more numbered equations, a table comparing the three encodings. Stages 3 to 5 are shown as the rules they are today | `software/tests/test_pipeline_page.py` (7 tests): the page's weights fed to the Python package give the same answer for the followed row and the same lobes, share, finish and width; looked at in Chrome at 1280 and 393 px and as a print (17 pages) |
| Audit tool | Waits until a page that draws itself is drawn; reads the three calculation pages at a phone's width too. Found and fixed: a scrolling list was given the role group (8 list items without a list, both calculation pages, phone only) | 14 pages, 3 of them also at phone width, and the app, light and dark: 0 violations |

| First prints | Coupon (PLAN-01) grown from 100 × 60 to 100 × 88 mm: a third row settles the M8 bore, the M8 hex trap and the M2 clearance hole in the same print (new constant `M8_BORE`). Deck tiles: the bed-side outer edge is cut back 0.4 mm at 45° so the first layer's flare cannot hold a seam open. `cad/PRINT.md` has a print order, bottom up, with a check after each batch | `software/tests/test_cad_first_prints.py` (5 tests, need CadQuery): geometry asked point by point; `make parts`, `make cad`: only the coupon and the nine tiles changed. Not printed: no fit is confirmed until the coupon is |

Tests: 726 after round 28 (5 need CadQuery).

### Round 29 (2026-12-14): print audit

Tests: 740 after round 29 (11 need CadQuery or numpy-stl).

| # | Finding | Severity | What was done | Check |
|---|---|---|---|---|
| P1 | The STL files lay as the parts sit in the machine, not as they print, while the print list said "print in the orientation of the STL, no supports". Worst: the spin platter, 53 cm² of downward surface off the bed as exported, 0.2 cm² turned over | Critical for whoever prints | `tools/cad/orient.py` measures the six axis directions and lays every STL the best way on z = 0 after export (a new way must save 1 cm² and keep a 4 cm² foot); STEP files stay as modelled | `software/tests/test_print_orientation.py` (6 tests): no STL has a better way up |
| P2 | 21 of 58 parts still have 1 cm² or more of downward surface off the bed in their best orientation (largest: scan camera plate 33, LED mast 25, camera plate 21, lamp tube 18, risers 12.5 each). Some of it is bridges and hole tops; not told apart | Open | The print list has the columns *Unsupported cm²* and *Supports*; those parts are marked *yes*. The coupon, the nine deck tiles, the power plate, the controller tray and the button panel are marked *none*. The scan camera plate has no flat face on the bed at all | `cad/PRINT.md`. Not checked in a slicer; no part redrawn for it yet |
| P3 | The coupon's results had to be typed into the parts' source in five places | Recommendation | `cad/fit.yaml` holds them; `make fit m2_tap=… length=…` checks each against the coupon's stations, writes the file and prints the shrinkage to set in the slicer | `software/tests/test_cad_fit.py` (9 tests); `make parts` with the unchanged values redraws identical STEP files |

On this page's simulated rows (240, no noise, half near the mirror direction): R² on kept rows 0.990 with half and difference angles, 0.960 with the machine's angles, 0.966 with the cosine and sine form. One surface: not a result about encodings in general.

Not fixed: the spread itself. The passport's numbers still differ between computers by the amounts above; only the finish says so.

Not built: training of stages 3 to 5 (R8); a QR code on the card; an audio file; a passport library. Not run: any hardware; Safari, Firefox, a screen reader (R12); the web demo with the new work (R19); the RGL reader against the authors' loader (R13).

### Round 30 (2026-12-14): computer vision

| Part | What changed | Check |
|---|---|---|
| `opengonio/vision.py` | Outline of the object in a photo (Otsu's threshold, specks removed), highlight (sub-pixel centre, full width at half height, clipped part), detail shared by two scan photos (ORB, RANSAC). OpenCV where installed; outline and highlight also on NumPy | `software/tests/test_vision.py` (13 tests): known answers on synthetic pictures; both backends agree |
| Commands | `opengonio vision info / outline / highlight / match`; `opengonio scan hull --auto-threshold` | The hull of the synthetic 40 mm sphere is within 3 mm either way |
| Control app | Photos card in the result band: one bar per photo of the run, clipped ones marked by colour and a tab, four tiles, one sentence. On a simulated in-plane run it marks the photos that `opengonio verify` also reports as saturated | `software/tests/test_app_photos.py` (4 tests); looked at in Chrome at 1280 and 393 px; axe: 0 violations, light and dark |
| Found on the way | An evenly overexposed photo has no highlight and was counted as not clipped | Counted now by the share of the whole picture at the top of the scale |

Tests: 758 after round 30.

Not done: no photo from the machine has been through these functions; `match` has no NumPy path; the Photos card does not show the photos themselves.

### Round 31 (2026-12-15): what is seen and what is printed

| # | Finding | Severity | What was done | Check |
|---|---|---|---|---|
| V1 | Start page: on screens from about 1650 px the headline lost its last letters ("gonioreflectome"); between 1000 and 1100 px the last letter was shaved | Critical: the first thing a visitor reads | The headline's size follows its column (`cqi`), the column may grow to 740 px | Measured in Chrome at 14 widths from 320 to 2560 px: no cut |
| V2 | Start page on a phone: panel texts cut after four lines, up to seven lines hidden | Recommendation | Clamp removed | Scan at 393 px: nothing cut |
| V3 | App: a run's name shortened to "20261215-06…", so two runs of one minute looked the same; device lines shortened | Recommendation | Names and device lines wrap and are shown whole | Scan of the app at six widths: nothing cut, nothing overlapping |
| V4 | App: the Photos card found no photos in runs made in several passes (active, adaptive) | Recommendation | It reads the pass folders too | `software/tests/test_site_readable.py` |
| N1 | No way to look for a word across the site | Feature | Search in every page's header: pages, 84 sections and the 25 build steps by name and text; `/` opens it | `software/tests/test_site_search.py` (3 tests, matching run in Node); axe with the dialog open: 0 violations; Escape closes and the focus returns to the button |
| P4 | Table drum: the upper bearing seat (22.2 mm) lay under a 20 mm opening: the upper 608 could not be pressed in | Critical: the part was unusable as drawn | The hole above the seat is as wide as the seat | `software/tests/test_cad_first_prints.py`: nothing in the bearing's way; assembly check passes. [TBD on the bench: the spanner's ring end must fit the 22.8 mm hole] |
| P5 | Bridges were counted as overhangs | Recommendation | `orient.hanging()` tells flat ceiling held at both ends (up to 30 mm: a bridge) from ledges and slopes; the print list shows both | 21 parts marked for supports before, fewer now (see `cad/PRINT.md`); the drum's lower seat and upper flange were redrawn and it needs none |

Tests: 770 after round 31.

### Round 32 (2026-12-16): printed parts that needed supports

| # | Finding | Severity | What was done | Check |
|---|---|---|---|---|
| P6 | Print check: the solid test sampled at the ceiling's own height, so on an unsupported plate scattered cells read as resting on material (0.56 cm² of a 36 cm² plate counted as bridged) | Recommendation: the list understated supports | The level is 0.02 to 0.12 mm under the ceiling | `software/tests/test_print_orientation.py` |
| P7 | Print check: the top of a sideways round hole (a motor's 22 mm boss hole in a standing plate) counted as an overhang; it is an arch held on both sides | Recommendation: two brackets marked for supports they do not need | Ceilings flatter than 45° held at both ends within 30 mm count as bridged; the walk is done on arrays | same file (arch test); LAR-08b and TLT-07a no longer marked |
| P8 | Belt rim LAR-08a (print 7) and arm segment LAR-08c: the belt band's underside hung 2.1 mm flat | Recommendation | Band on a 50° wedge that stays inside the radius the pinion's flange reaches; the band's outer 1 mm starts 0.3 mm higher (belt backed on 5.7 of 6 mm there) | `software/tests/test_cad_first_prints.py` (flange zone empty, belt backed) |
| P9 | Arm segment LAR-08c: the turned upright socket overhung the rim body at its lower corners | Recommendation | Corners cut back at 50° from the body's edges | same file (bar hole whole, floor 4 mm) |
| P10 | Tilt pulley TLT-07b: upper flange hung 2 mm flat | Recommendation | Flange 1.5 mm proud on a 0.5 mm fillet, as on the drum | same file |
| P11 | Table motor bracket TBL-07c: prints standing on its rails' ends; the square foot ends hung 5 mm over the bed | Recommendation | Feet run the rail's length at the rail and narrow outward at 50°; slots unchanged | same file; clash check 0 |
| P12 | Scan risers SCN-03a/b/c: the top's underside spanned 44 mm | Recommendation | A cross of two 3 mm walls: spans of at most 21 mm | same file |

Marked for supports after round 32: 6 of 58 parts (13 before): CAM-03b, LSR-05a, SCN-03d, and the optional MSK-06b, SPC-03a, STA-10a.

Not done: no part has been printed, so none of this is confirmed on a printer or in a slicer; the wedge under the belt band is drawn from the pinion's nominal 16 mm flange, not a measured one; camera plate, lamp tube and scan camera plate still need supports (their ceilings are inside optical or clamping features and need a design decision, not a chamfer).

Tests: 780 after round 32.

### Round 33 (2026-12-16): the camera plates

| # | Finding | Severity | What was done | Check |
|---|---|---|---|---|
| P13 | Camera plate CAM-03b: the 50 mm plate overhung its 30 x 40 mm clamp block by 10 mm all round (11.5 cm² to support) | Recommendation | 50° gussets from 12 mm below the plate; screw heads in pockets on the block's side faces | `software/tests/test_cad_first_prints.py` (prints without supports; channel, screw path and back wall as before); clash check 0 |
| P14 | Scan camera plate SCN-03d: no flat face to stand on (tilted block), 23 cm² to support | Recommendation | Block filled out to a flat base parallel to the plate; same gussets | same tests; clash check 0 |

Marked for supports after round 33: 4 of 58 parts: the lamp tube LSR-05a and the optional MSK-06b, SPC-03a, STA-10a.

Not done: the lamp tube. Its heatsink pocket's ceiling spans 40.6 mm (the heatsink fills the space below, the holder seat the space above), and the tube above the 1.2 mm polarizer slot hangs from one side; both need a design decision with the bought parts in hand. No part has been printed.

Tests: 784 after round 33.

### Round 34 (2026-12-16): the photo behind the bar

| # | Finding | Severity | What was done | Check |
|---|---|---|---|---|
| N2 | App, Photos card: bars said which photos were clipped, but the photos could not be seen (open since round 30) | Feature | Slider and click on the strip pick a photo; it is shown with a ring on the highlight and the reading in words; opens on the first clipped one | `software/tests/test_app_photos.py` (3 new); Chrome at 1280 and 393 px: no page errors, arrow keys and click move the selection, axe 0 violations on the card, no text overlapping or cut |
| S1 | A new route that sends files from the data folder | Security review | `/api/photo` looks the name up in the photo check's own list (never joins it to a path); `nosniff`; pairing and host checks as for every route | Test: manifest, `../`, backslash, absolute path, unknown name and another folder are refused |

Not done: tried on simulated photos only (160 x 120 px); a full-size camera photo is sent whole, not scaled down, so a run of large photos loads slowly over a phone link.

Tests: 787 after round 34.

### Round 35 (2026-12-17): previews

| # | Finding | Severity | What was done | Check |
|---|---|---|---|---|
| N3 | App, Photos card: each photo was sent whole; a camera photo is megabytes, slow over a phone link (open since round 34) | Recommendation | `/api/photo?size=` sends at most that many px on the long side (160 to 1600; blocks of pixels averaged; PNG); the card asks for 640 and links to the full photo; the last 48 previews are kept and follow the file when it is written again | `software/tests/test_app_photos.py` (4 new): 1200 x 900 comes as 600 x 450, under half the bytes, spot at the same place, mean brightness within 1 level; Chrome at 1280 and 393 px: preview 600 x 450 loaded, link shown, axe 0 violations |
| V5 | Round 34 left open whether a click on the strip works at phone width | Check | It does: with the strip in view, clicks at 90 % and 10 % of its width pick photos 22 and 3 of 24 at both widths (the earlier miss was the test clicking where the top bar covered the strip) | Chrome, both widths |

Not done: a preview is made by reading the whole photo on the computer running the app (once per photo and size); not timed on real camera photos. JPEG photos get PNG previews, which can be larger than a JPEG of the same size would be.

Tests: 791 after round 35.

### Round 36 (2026-12-19): matching without OpenCV

| # | Finding | Severity | What was done | Check |
|---|---|---|---|---|
| N4 | `opengonio vision match` stopped with "install OpenCV" on a computer without it (open since round 30) | Feature | A numpy path: Harris corners, a 13 x 13 px brightness patch each (mean and contrast taken out), best match both ways with a ratio test, RANSAC on the fundamental matrix written on arrays; `--backend` chooses | `software/tests/test_vision.py`: same shifted surface matched on both paths (shift 15.2 px found by both); two different surfaces refused by both; a darker second photo and a 1280 x 960 photo pass on numpy |

Measured on the test pictures (320 x 240, synthetic): numpy 480 corners, 418 kept, 0.05 s; OpenCV 1 322 corners, 790 kept, 0.02 s. Two different surfaces: numpy keeps 8 of 10 (any 8 pairs fit some camera move, so 8 is the floor, far under the 30 wanted), OpenCV 0.

Not done: no photo from the machine or a camera has been through either path. The numpy patches are not turned or scaled with the picture: for photos turned against each other by more than a few degrees, or taken from different distances, install OpenCV. No test turns the picture.

Tests: 795 after round 36.

### Round 37 (2026-12-19): words drawn on canvases

Open since round 31: the overlap scans read the page's elements and the SVG pictures, not what scripts draw on a canvas. A scan now records every `fillText` (hooked before the page's scripts run) and judges each canvas's last frame.

| # | Finding | Severity | What was done | Check |
|---|---|---|---|---|
| R6 | Lab page, phone: five canvases drawn 900 px wide and shrunk to 305 px showed 12 to 15 px labels at 4 to 5 px | Important: unreadable | Mirror and lamp charts are laid out in screen pixels at the shown width (title wraps, hover tip and line label kept inside); machine view and lobe keep their coordinates, labels grow by the shrink | Scan: smallest text 11.2 px at 393 px (4.1 px before) |
| R7 | Lab page, machine view, phone: the grown labels ran into each other and lines of the drawing ran through them | Recommendation | A label steps below or above one already placed; all are written last on a plate of the ground colour | Scan 0 overlaps; pictures looked at, both modes |
| R8 | Render page, phone: the chart's legend ran into its title, and the fourth legend entry left the canvas | Important: overlap | Under 520 px the title has a row of its own, the legend is set closer, the chart is at least 230 px high | Scan 0 at 393 px (3 overlaps, 1 cut before) |
| T1 | The scan itself first reported 17 findings in the app's curve that were not there: a resized canvas kept the labels of its earlier, wider frame | Tool | Resizing starts a new frame, as clearing does | `software/tests/test_canvas_text_tool.py` |

Scan after the fixes, 393, 768 and 1280 px: start page, lab, light, render, build, XR pages and the app with a result: 0 findings, smallest text 11.0 px (start page charts on a phone).

Not done: the scan sees a canvas's last frame at rest; labels that appear only while something is dragged or hovered (the mirror chart's hover tip, the machine view at other poses) were looked at by hand at two poses only. WebGL views draw no text. Safari and Firefox not run.

Tests: 802 after round 37.

### Round 38 (2026-12-20): canvases while they move

Round 37 judged each canvas at rest. The scan now also sets every slider on the page to its ends and middle and moves the pointer across each canvas, judging after each step: 1 653 poses over six pages and three widths.

| # | Finding | Severity | What was done | Check |
|---|---|---|---|---|
| R9 | Light page, ray panel, every width: with the light within about 10° of the normal, "normal n", "light, θi" and "mirror direction" were written on top of each other | Important: overlap | A label steps below or above one already placed, stays on the canvas, and stands on a plate of the ground colour | Scan 0 (8 overlaps before, at slider ends); picture looked at |
| R10 | Light page, top view, phone: the notice "Not measurable at this pose: an angle is 90° or more." ran off the canvas | Recommendation | The notice wraps to the canvas's width | Scan 0; picture looked at |
| T2 | The scan stopped on a canvas without an id | Tool | Such canvases are judged at rest and skipped by the pointer pass | Run to the end on all pages |

Lab page (79 poses a width), render page and the app's curve: 0 findings in every pose.

Not done: sliders are stepped one at a time from the page's starting state, not in combination; buttons that change a drawing's mode (the lab's scan view, build stages chosen by button) are not pressed by the scan; Safari and Firefox not run.

Tests: 803 after round 38.

### Round 39 (2026-12-21): the guide

New page `docs/guide.html`: a network shown whole on XOR (activation, depth and width to choose; full matrix algebra forward and backward; activations compared), a reader that tells which passage of the wiki a question is about (encoding to choose; log-softmax; decoded to a quote), and the agent around it (rules, tools, context, steps).

| Check | Result |
|---|---|
| `software/tests/test_guide_page.py` (21, run `docs/og/guide.js` in Node) | Backward pass against a numeric derivative for six activations, three hidden layers, sigmoid and softmax outputs: differences under 1e-6. XOR: no activation ("linear") stays at ln 2 from five starts; tanh and leaky ReLU solve it from all five. Reader: loss 5.3 to under 0.3 in 12 passes; on passages with half their words removed, right passage first over 90 %. Probabilities add up to 1. Unknown words and off-topic questions are refused. Angles and reflectance values are calculated |
| Every passage's title and opening words stand in its wiki page | Yes, all passages |
| Chrome, 1280 and 393 px | Ready in about 4 s; no page errors; axe 0 violations; no sideways scroll; canvas text scan 0 findings |

Found while building: the first cut of the reading matter held rows of numbers from tables ("0.20: 1.48; 1.2 to 1.3"), which the reader then quoted as answers. Rows without at least six words are left out; a test checks every passage.

Not done: no attention layers (a transformer) yet; the reader ignores word order. The reader sometimes prefers a table row over the glossary line of the same name ("simulated"). Safari, Firefox and a screen reader not run. The control app and the command line do not have the guide.

Tests: 824 after round 39.

Browser scans are run by hand (they need Chrome): text boxes compared pairwise on every page at six widths, sticky bars and screen-reader text left out. Canvas drawings are not covered by it.

