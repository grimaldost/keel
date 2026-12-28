# Glossary

The working vocabulary keel's docs, gates, and templates use. One line each; the mechanism docs
stay the source of truth.

- **Part A / Part B** — the DoR gate's two halves: deterministic well-formedness checks a script
  asserts (A0–A13, R1) vs. correctness externalized to a blind reviewer's recorded certification
  (B1, B2). ADR-0002.
- **program / series / task; wave** — the three nested scopes of `concepts.md`: a *task* is one
  briefed, gated unit of work, inside a series one single-concern PR; a *series* is the governed
  set of tasks under one spec and one gate set, whose Decompose artifact is the series file
  (`series.toml`); a *program* spans several series. *Wave* has two senses in keel's text: the
  batch a task ships with, in the full spec template's optional `Wave` column
  (`src/keel/templates/spec-template.md`; the gate does not read it), and, more often, a whole
  series, as in the Wave/PR DAG (`series.toml`), the wave estimate and wave budget of phase 4 (one
  `[budget]` block per series file) and the three governed waves of doctrine §1.
- **phase** — in this glossary and in `phases-reference.md`, one of the eight lifecycle phases.
  Some keel text also uses *phase* for a larger stretch of work, a series or a stage of a program
  (`src/keel/bindings.py`, `src/keel/survey.py`, and some rows of `docs/backlog.md`).
- **round** — one repetition of a review *pass*. A pass is a named kind of review (the DESIGN
  pass, the SERIES pass); *the round economy* also calls a single run a pass. A DESIGN-pass
  round's artifact is `<spec-stem>.premortem.md` (round 1) or `<spec-stem>.premortem-r<N>.md`
  (round N); the SERIES pass saves `<spec-stem>.series-premortem.md`. How many rounds a pass takes
  is sized by *the round economy*. A *work round* runs a named subset of the phases, declared in
  the spec header's `Phases:` line (doctrine §3, *subset of phases*).
  Among keel's other uses of the word, doctrine §1 calls each of its three governed waves a
  round, meaning a whole series.
- **vocabulary** — the nouns a directory's work units are named with, as `keel vocabulary`
  resolves them in three layers: keel's own nouns (program, series, task, wave, phase and round,
  with *pass* allowed), a user-level `vocabulary.toml` whose additions apply only in a directory
  whose instruction files, or a parent directory's, carry the block described below, and a
  project file `.keel/vocabulary.toml` that replaces both or declares the project not bound.
  `keel vocabulary --write` places the resolved list as a marked block in `AGENTS.md` (and
  `CLAUDE.md` when one exists). The *digest* is a sha256 over exactly what the block renders; the
  block's begin line carries its first 12 hex digits, which `--check` compares. The pre-mortem
  reviewer reads a pasted vocabulary as an advisory lens.
- **work register** — the state of a program's work, in a folder the consuming project chooses:
  which series the program has and how each stands, what was asked of the owner and what the
  answer was. Lessons stay with the memory role. ADR-0021.
- **entry** (of a work register) — one fact about a program's work, in a file of its own, written
  once; a mistake is fixed by a later entry.
- **status page** — the page that shows how a program stands, built from the entries of its work
  register and never edited by hand.
- **legend** (of a work register) — what a code stands for: the name of the series, the question or
  the label behind it.
- **A0…A13, R1, B1, B2, W1…W13** — the individual checks `keel check-ready` runs (the W-letters are
  WARN-only: they report, they never fail the gate); the authoritative list is
  `definition-of-ready.md`'s "Reference: what `check_spec_ready` asserts" block. Every finding the
  gate emits names its check in a field (`Violation.check`, `Warning.check`), never as a message
  prefix — `where` is a coordinate and collides across checks, so a count keyed on it fuses them.
  keel's text writes these codes bare, as "check <code>", or after the gate command that runs
  them (`check-ready` B1/B2), never prefixed with a project or tool name.
- **D1, D2, D3** — the Decompose exit gate's checks, run by `keel decompose-check` at the 3→4
  boundary over the `### Series review` record: D1/D2 are B1/B2's shape applied to the SERIES pass,
  whose subject is the generated series rather than the spec; D3 asks for the recorded run of the
  series' checks on the base (`Base gate run:`). A separate catalogue from the DoR letters because
  it is a separate gate, at a boundary `check-ready` runs before.
  These codes are written the same way as those of the entry above.
- **P1…P6** — the checks of a design page (`design-page.md`), run by `keel check-design`: its
  headings, its parts, what changes, what else is the owner's, its options and its saved
  readings (`docs/cli-reference.md`, "The design page"). A separate catalogue, because the page
  is read before there is a spec.
- **DESIGN pass / SERIES pass** — the two blind pre-mortems: the first reads the spec and closes
  Specify (B1/B2), the second reads the GENERATED series against the spec and closes Decompose
  (D1-D3). Same reviewer contract, different artifact.
- **held-out check** — a check of the series written from the spec before the work, kept outside
  the workspace and not shown to the implementer, who is judged by it.
- **dozes** — a verify-when-present check meeting its absent trigger: not skipped by error, asleep
  by design (e.g. A12 with no fold-ledger rows, A13 with no requirements register).
- **verify-when-present vs. deliberate tightening** — the two retro-compatibility classes: a check
  that fires only when its structure exists (B2, A13) vs. one that newly requires structure
  (R1's ledger-on-claimed-fold) and says so.
- **verdict tokens** — `CERTIFIED` · `CONDITIONAL-CERTIFY` (requires a named `Operator:`) ·
  `NEEDS-REVISION`; parsed leading-token, so trailing prose or an identity suffix is inert. An
  Operator-discharged conditional stays `CONDITIONAL-CERTIFY` (the *operator close*,
  `definition-of-ready.md` Part B).
- **fold** — applying a pre-mortem finding's `smallest_fix` back into the spec; a *verified hop*:
  each fix is re-grounded first, and the post-fold re-read hunts the fold's own errors.
- **fold ledger** — one row per folded finding (`finding · target · path:line · confirmed`,
  optional verified snippet) so the post-fold delta is reviewable (A12/R1).
- **certification artifact** — the saved pre-mortem output (`<spec-stem>.premortem.md`; round N at `<spec-stem>.premortem-r<N>.md`) the
  certification names; B2 verifies existence, verdict agreement, and `Spec-hash:` currency.
- **spec-hash** — the canonical hash `keel spec-hash` prints: sha256 of the spec with its
  certification section's lines removed, so recording the certification never invalidates it.
- **the round economy** — the doctrine's sizing rule for pre-mortem arcs: two rounds vs. one pass
  vs. a targeted confirmatory pass (ADR-0014).
- **rising bar** — on round ≥2 a finding blocks only if it corrupts the decision the spec gates;
  nice-to-haves fold as advisories.
- **re-gate / resolution audit** — round ≥2's posture: audit each prior finding
  (RESOLVED / PARTIALLY-RESOLVED / UNRESOLVED) before hunting fold-introduced defects.
- **DC1…DC3, DC4-B** — the grounding axes (doctrine sharpening 5): ground the verification, model
  the mechanical consumers, verify the transformation, and standing cross-artifact consistency.
- **one home (the directives)** — `pre-mortem-prompt.md` carries the pre-mortem directive text and
  the bundled agent reads it at run start; the drift guard that used to pin the two copies together
  retired with the duplication (ADR-0017). What is pinned now is non-duplication.
- **the kit** — the packaged templates `keel init` copies (`src/keel/templates/`); its stamp — the
  spec header's `- **Kit:** X.Y.Z` line, or a legacy `<!-- keel kit X.Y.Z -->` comment — lets
  `check-ready` warn on kit↔gate skew, and on an unstamped spec (W1).
- **finding IDs vs. promotion IDs** — two namespaces in the feedback loop: a report's stable
  `<file-stem>#<n>` findings (what triage cites as evidence) vs. a triage doc's own `T1a`-style
  promotion rows (what statuses track). Don't conflate them.
- **subset of phases** — a round runs a named subset of the 8 phases (`- **Phases:** Decide+Specify
  (Decompose: skipped)`); the unused phases are named-as-skipped, not faked (doctrine §3, A4).
  A round in this sense is a *work round*; see *round*.
- **spec kind** — the header's `Kind: series | single-change` declaration. `single-change` relaxes
  the Part-A structural trio to absent-ok and moves the acceptance-criterion floor to the document;
  a present section is still checked in full, and an unreadable kind relaxes nothing.
- **widen-only** — a gate change that accepts strictly more than before (e.g. B1 learning the
  operator-accepted conditional), so no green spec turns red.
