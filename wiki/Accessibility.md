<!-- generated from wiki/src/Accessibility.md by tools/refs_bib.py - edit the source -->

# Accessibility

Target: Web Content Accessibility Guidelines (WCAG) 2.2, level AA, for the website, the control app and the trainer. WCAG level AA is the technical standard normally used to judge Americans with Disabilities Act (ADA) accessibility of web content. This page reports what was tested; it is not a legal certification, and no person using assistive technology has reviewed the project yet.

## Tested

| Check | Tool | Result (2026-11-29) |
|---|---|---|
| 12 pages × light and dark, WCAG 2.2 A and AA rules | axe-core in Chrome (`python tools/a11y_audit.py`) | 0 violations; 1 false positive documented in the tool |
| Words drawn on canvases (charts, the lab's machine view): overlap, cut off, shown under 10 px; at 393, 768 and 1280 px | `python tools/canvas_text_audit.py` in Chrome (2026-12-19) | 0 findings after fixes, at rest and with every slider at its ends and middle (1 653 poses): on a phone the lab's charts had shown 12 px labels at 4 px, the render chart's legend ran into its title, and the light page's ray labels were written over each other at small angles |
| Language, title, one h1, main landmark, skip link, zoom allowed, no duplicate ids, image text, names on every control, slider values | `software/tests/test_accessibility.py` (every `make test`) | pass |
| Text colours against every background, both themes | same test, from the tokens in `docs/og/og.css` | body and secondary text ≥ 4.5:1; marks ≥ 3:1 |
| No sideways scroll at 360, 390, 768, 1280 px | browser, by hand | pass |
| 12 pages and the control app × light and dark × 1280 and 393 px wide, WCAG 2.2 A and AA rules (2026-12-09) | axe-core 4.14.1 in Chrome | 0 violations after the fixes below |
| The same pages and the app's connect → home → capture → result flow in a second browser engine (2026-12-09) | WebKitGTK 2.52.6, the engine family of Safari, on Linux | no script errors, no sideways scroll, 3D views draw. Not Safari itself |
| First-run tour of the app by keyboard: Tab to "Take the tour", Enter, Enter through six steps, Escape | Chrome and WebKitGTK | focus moves to each step's heading; Escape closes and returns the page as it was; the checker finds nothing with the tour open |
| Boxes that scroll (tables, code, logs) reachable by keyboard | `software/tests/test_a11y_scroll.py` (every `make test`) | a box that overflows and holds no link or button gets a tab stop; one that fits gets none |
| 13 pages; the control app with a result on screen (curve, material, passport card, the physics twin's playback) at 1280 px, and its Result tab at 393 px; light and dark (2026-12-13) | axe-core in Chrome (`python tools/a11y_audit.py`) | 0 violations. 17 contrast findings on the Inside page were checked against the page's own colours and contradicted (text that shares its place with a closed fold) |
| The app by keyboard, 1280 px (2026-12-13) | Chrome, Tab from the top | order follows the page: header, step guide, axes, light, camera, plan, run, run list, material, passport, More tools. The plan chooser is one stop; arrows move inside it and pass over plans that are switched off |
| The passport card printed (2026-12-13) | Chrome, print view | the card alone, dark ink on white, no buttons |

Found and fixed in this audit: a slider without a current value (app lamp handle), a duplicate id (Lab), a definition list with wrong children (Render), low-contrast small text (How it works, light theme), tables that scroll sideways but could not be reached by keyboard.

Found and fixed on 2026-12-09: scrolling boxes on the Render, Trainer and Lab pages and the app's device list that the keyboard could not scroll; the app's step guide outside any landmark.

Found and fixed on 2026-12-13: the Wiring page opened scrolled under its header on a phone; small checkboxes and radio buttons (now 20 px); the project map's 10 and 11 px text (now 12 px); five tab stops for one plan choice, with arrows that could land on a switched-off plan; a chosen earlier run that the app replaced with the last capture two seconds later; the audit tool itself, which read the app before any result was on screen and with its tools folded.

Not done: Safari, Firefox, a screen reader, a phone in the hand. The read-aloud button uses the browser's voice and was not listened to here.

## Built in

| Need | How |
|---|---|
| Keyboard only | Every control reachable by Tab; visible focus ring; skip link first; Escape = Stop in the app; arrow keys move the lamp handle, the plan picker and the trainer's view |
| Screen reader | Landmarks and headings; names on all controls; status messages announced (`role="status"`); the 3D views carry a text description and every number shown in 3D is also in a table |
| Low vision | Light and dark themes; text scales with browser zoom to 200 %; no information by colour alone (state patches carry text) |
| Motion sensitivity | With “reduce motion” set in the operating system: no page animation, and the headset lesson starts as a still scene |
| Touch | Main buttons ≥ 44 px (STOP 88 × 44 px in the phone layout); every link and button ≥ 24 px (WCAG 2.2, 2.5.8); form text ≥ 16 px on touch screens so iOS does not zoom the page; two-finger zoom in the trainer ([Platforms](Platforms.md)) |

## Not yet tested

| Gap | Plan |
|---|---|
| A real screen reader (NVDA, VoiceOver, TalkBack) | By hand: roadmap [TBD]. The checks above are automated rules and keyboard walks, not a screen reader |
| Safari on a Mac or iPhone, and Firefox | By hand [TBD]: neither browser could be installed in the build environment |
| Headset accessibility: seated use, one-handed use, text size in the headset | Trainer evaluation, stage 18 |
| The paper PDF (tagged PDF) | [TBD] |
| The physical build: the manual assumes two hands and close vision | Out of scope of WCAG; noted |

Report a barrier: open an issue with the label `accessibility`.
