# 16 · Release

<img src="../../docs/assets/steps/16.svg" width="100%" alt="Steps of stage 16">

[Design](design.md)

## M44 · Docs complete

A new builder can finish stage 06 from the docs alone. · 0/3 steps done · ~2.5 h hands-on · ~2 wk

### M44.1 Final 3D files

**Time** 1 h · **Needs** Onshape

#### Do

1. Export final STEP + STL of every part you changed into its `3d/`; `make all`.

#### Verify

- [ ] `make check` four `OK`; `git status` clean after commit.

#### Record

Commit.

### M44.2 Photos

**Time** 1 h · **Needs** phone

#### Do

1. One photo per finished stage as `phases/NN/photo.jpg`; link it at the top of that `design.md`.

#### Verify

- [ ] Every stage 00–15 has a photo (`ls phases/*/photo.jpg | wc -l` ≥ 16).

#### Record

Commit.

### M44.3 Test build

**Time** 30 min (+ 1–4 weeks) · **Needs** a friend

#### Do

1. Give them the repo link; they build stages 00–06 using only the README and issues.

#### Verify

- [ ] They finish without asking you anything.

#### If a check fails

- Each question they ask = a missing line: add it to that step in `.github/phases.yml`.

#### Record

Their notes in phases/16-release/design.md → Results; commit.

## M45 · Public release

Public, certified open hardware. · 0/3 steps done · ~1.7 h hands-on · ~1 wk

### M45.1 Check that everything is public

**Time** 30 min · **Needs** `gh` logged in

#### Do

1. The repository is already public: `gh api repos/Normansrule/gonioreflectometer-open-source --jq .visibility` prints `public`.
2. Check `LICENSE` and `LICENSES/` (CERN-OHL-S-2.0 hardware, GPL-3.0-or-later software, CC BY-SA 4.0 documents).
3. Make the Onshape document public (in its *Share* dialog; button name `[TBD]`).

#### Verify

- [ ] Repo page, website and wiki open in a private browser window (not signed in).
- [ ] The Onshape link opens in the same window.

#### If a check fails

- The command prints `private`: `gh repo edit --visibility public --accept-visibility-change-consequences`.

#### Record

Tick the boxes; `make done id=M45.1`.

### M45.2 OSHWA certification

**Time** 1 h (+ `[TBD]`: the requirements page gives no review time) · **Needs** certification.oshwa.org account [R72] · M45.1 and M45.3 (the public repository and the tagged release are what you certify)

#### Do

1. Read the requirements at certification.oshwa.org first. Certification is self-certification: you declare, through an online licence form, that the project meets the open source hardware definition [H31], and you agree to the rules for using the mark.
2. What you commit to: everything under your control stays open (here: hardware CERN-OHL-S-2.0, software GPL-3.0-or-later, documents CC BY-SA 4.0); third-party parts are told apart from yours; the documentation links stay current; you answer the yearly renewal e-mail; a substantially changed version gets its own registration. Misuse of the mark can lead to notices and, at the end, fines.
3. Tell the third-party parts apart: in `BOM.md` the Electronics and Mechanical tables are bought parts (not ours; each row links its seller page), the Printed parts table is ours, and so is everything in `software/`, `firmware/` and `tools/`. Say so in the form's description.
4. Links to give: the repository, the release `v0.16` from M45.3 (the version you certify), `BOM.md`, `WIRING.md`, the build guide in the wiki, and the 3D files (the zip on that release).
5. Fill the form. Its field names are not recorded here: `[TBD]`.

#### Verify

- [ ] OSHWA issues a UID and the project appears in its list of certified projects.

#### If a check fails

- Unsure whether a bought part blocks certification: it does not. Third-party parts outside your control need not be open; list them as third-party.
- OSHWA asks for a change: make it, tag a new release if files changed, and answer with the new link.
- The yearly renewal e-mail arrives: answer it. Renewal is a condition of keeping the certification.

#### Record

UID in the README title line and in phases/16-release/design.md → Results; commit. Use the mark only as its usage guidelines allow (`[TBD]`: read them before adding the logo anywhere).

### M45.3 Tag the release

**Time** 10 min · **Needs** every stage 16 step before this one ticked · clean `git status` (publish first: `make publish m="..."`) · `gh auth status` shows you logged in

#### Do

1. `make release s=16`. It checks that the tag does not exist and that nothing is uncommitted, runs `make all`, zips every STEP and STL file with the deck map, tags `v0.16`, pushes the tag and creates the GitHub release with the zip.
2. The tag also starts the `desktop` workflow, which adds the Windows, macOS and Linux app zips to the same release when it finishes.
3. To go back to exactly this state later: `git checkout v0.16`; return with `git checkout main`.

#### Verify

- [ ] GitHub → Releases shows `v0.16` with `opengonio-v0.16-3d.zip`.
- [ ] After the `desktop` workflow ends (GitHub → Actions): three more zips on the same release.

#### If a check fails

- `uncommitted changes`: `make publish m="..."`, then `make release s=16` again.
- `the build changed files`: `make all` rewrote a generated file. Publish it and release again; no tag was made.
- `tag v0.16 already exists`: the stage is already released. A release is not made twice; fix forward and tag the next stage.
- The tag was pushed but no release appeared (`gh` missing or logged out): the script prints where it left the zip; upload it on GitHub → Releases → `v0.16`.
- The `desktop` workflow failed: GitHub → Actions → that run → *Re-run failed jobs*. The release and its 3D zip are unaffected.

#### Record

Release link in phases/16-release/design.md → Results; commit.

## M50 · Publish

Preprint, peer-reviewed hardware article and software paper, each pointing to an archived copy with a DOI. · 0/5 steps done · ~5.5 h hands-on · ~4 wk

### M50.1 Archive with a DOI

**Time** 30 min · **Needs** public repo (M45.1) · zenodo.org account (sign in with GitHub)

#### Do

1. Zenodo → GitHub: switch the repository on; then `make release s=16` (M45.3) makes Zenodo archive that release.
2. Copy the DOI into `paper/submission.yaml` → `archive.zenodo_doi`; set `author.orcid`.

#### Verify

- [ ] `make paper-check`: no "archive DOI" blocker; the specifications table shows the DOI.

#### Record

DOI in `paper/submission.yaml`; commit.

### M50.2 Fill the validation table

**Time** 1 h · **Needs** records of M18.3, M19.1, M20.1, M21.2, M22.1, M22.2, M23.2, M23.3, M24.2, M24.3, M25.4, M26.3, M35.2, M44.3

#### Do

1. For each row of `paper/results.yaml`, copy the measured value from that step's record (design.md → Results). Never type a value that was not measured.
2. Replace the red [TBD]s in `paper/opengonio.tex` (abstract numbers, application figure, acknowledgements, email, AI declaration scope).

#### Verify

- [ ] `make paper-check` prints "Validation: 14 of 14 measured" and no [TBD] blocker.
- [ ] A second reader checks every number in Table 3 against its step record.

#### If a check fails

- A row fails its criterion: report it as measured and say why in "Capabilities and limitations"; do not drop the row.

#### Record

Commit `paper/results.yaml` and `paper/opengonio.tex`.

### M50.3 Preprint on arXiv

**Time** 1 h (+ endorsement, moderation 1–3 days) · **Needs** arXiv account; endorser for physics.ins-det if you have no earlier arXiv paper there

#### Do

1. `make paper-submit`; upload `paper/build/submission/opengonio-source.zip`; category physics.ins-det (cross-list cs.GR).

#### Verify

- [ ] arXiv's compiled PDF matches `paper/build/submission/opengonio-hardwarex.pdf` (references resolved, tables present).

#### Record

arXiv ID in phases/16-release/design.md → Results; commit.

### M50.4 Submit to HardwareX

**Time** 2 h (+ review 1–3 months) · **Needs** Editorial Manager account (HardwareX)

#### Do

1. Re-read the current HardwareX guide for authors against `paper/submission.yaml`; update it if the guide changed.
2. Upload `opengonio-source.zip` (LaTeX) with `opengonio-hardwarex.pdf` and `graphical_abstract.png` from `paper/build/submission/`; give the Zenodo DOI where the form asks for data/code availability.

#### Verify

- [ ] Submission confirmation e-mail with a manuscript number.

#### If a check fails

- Desk rejection for missing validation: finish M50.2 rows the editor names, then resubmit.

#### Record

Manuscript number and dates in phases/16-release/design.md → Results; commit.

### M50.5 Submit the software paper to JOSS

**Time** 1 h (+ review in a public GitHub issue) · **Needs** real measurements published (M50.2) for the research impact statement

#### Do

1. Write the "Research impact statement" in `paper/joss/paper.md` from real results; preview it (command printed by `make paper-submit`).
2. Submit at joss.theoj.org with the repository URL and the Zenodo DOI.

#### Verify

- [ ] `make paper-check`: no joss blocker; JOSS opens a pre-review issue.

#### Record

JOSS review issue link in phases/16-release/design.md → Results; commit.

[Sources](../../REFERENCES.md): T50 · T51 · N50 · H31 · H32 · H33 · H34 · H35 · H36 · H45
