<!-- generated from wiki/src/Accessibility.md by tools/refs_bib.py - edit the source -->

# Accessibility

Target: Web Content Accessibility Guidelines (WCAG) 2.2, level AA, for the website, the control app and the trainer. WCAG level AA is the technical standard normally used to judge Americans with Disabilities Act (ADA) accessibility of web content. This page reports what was tested; it is not a legal certification, and no person using assistive technology has reviewed the project yet.

## Tested

| Check | Tool | Result (2026-11-29) |
|---|---|---|
| 12 pages × light and dark, WCAG 2.2 A and AA rules | axe-core in Chrome (`python tools/a11y_audit.py`) | 0 violations; 1 false positive documented in the tool |
| Language, title, one h1, main landmark, skip link, zoom allowed, no duplicate ids, image text, names on every control, slider values | `software/tests/test_accessibility.py` (every `make test`) | pass |
| Text colours against every background, both themes | same test, from the tokens in `docs/og/og.css` | body and secondary text ≥ 4.5:1; marks ≥ 3:1 |
| No sideways scroll at 360, 390, 768, 1280 px | browser, by hand | pass |

Found and fixed in this audit: a slider without a current value (app lamp handle), a duplicate id (Lab), a definition list with wrong children (Render), low-contrast small text (How it works, light theme), tables that scroll sideways but could not be reached by keyboard.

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
| A real screen reader (NVDA, VoiceOver, TalkBack) | By hand: roadmap [TBD] |
| Headset accessibility: seated use, one-handed use, text size in the headset | Trainer evaluation, stage 18 |
| The paper PDF (tagged PDF) | [TBD] |
| The physical build: the manual assumes two hands and close vision | Out of scope of WCAG; noted |

Report a barrier: open an issue with the label `accessibility`.
