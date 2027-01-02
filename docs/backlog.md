# keel improvement backlog

- **Opened:** 2026-08-11, against the 0.13.1 tree.
- **Status:** in progress. Items land through the normal loop (CONTRIBUTING §The loop) and are
  recorded in `CHANGELOG.md` when they ship. Each item below carries its own **Status** line once
  worked; an item with none is untouched.

## Triage of 2026-12-25 — fourteen rows being built, none waiting, the rest deferred

- **Opened:** 2026-12-25, against the 0.27.1 tree (`0e4339c`). Row ids are those of the
  feedback triage of that day, which is maintainer-local and not published (ADR-0012).
- **Status:** the fourteen rows below are being built in six pull requests; each is recorded in
  `CHANGELOG.md` under its id when it ships, except SW87a, which is tests only and has no entry.

| id | change | home |
|---|---|---|
| SW86c | `keel save-premortem --as <bare filename>` writes beside the spec and prints the absolute path | `src/keel/cli.py`, `skills/apply-method/SKILL.md` |
| SW86a | B1's and D1's messages do not read as an authorship check | `src/keel/check_ready.py`, `src/keel/decompose_check.py` |
| SW86b | a refused `keel init` points `AGENTS.md` only at a bindings file that exists | `src/keel/cli.py` |
| SW87a | one table test crosses the anchor shapes with their positions | `tests/test_check_ready.py` |
| SW92a | a change on a credential, permission or trust boundary gets a reviewer who attacks it | `src/keel/templates/definition-of-done.md` |
| SW73a | at series close every blocking check runs once on the commit that merges | `src/keel/templates/definition-of-done.md`, `skills/apply-method/SKILL.md`, `docs/cli-reference.md` |
| SW69b | the amendment has a scaffold that states the grammar the gate parses | `src/keel/templates/spec-template.md`, `docs/cli-reference.md`, `CONTRIBUTING.md` |
| SW58a | a premise another section depends on is measured, cited or marked unmeasured | `src/keel/templates/spec-template.md` |
| SW53b | the fold-ledger note says which cells are held current and which are records | `src/keel/templates/spec-template.md` and its `core/` copy |

**Three questions, answered by the maintainer on 2026-12-25:**

- **K1** (SW85a, SW85b): one dispatch that does both the DESIGN and the SERIES pass does not count as
  the series review.
- **K2** (SW70b): a saved CERTIFIED amendment review with the current hash clears W5 and W7 only.
- **K3** (KEEL-B09): the wait ends, and new pre-mortem directive text enters by displacement.

| id | change | home |
|---|---|---|
| SW85a | D1 fails when the series artifact and the certification artifact are the same file | `src/keel/decompose_check.py` |
| SW85b | the text says the series review is a dispatch of its own | `docs/doctrine.md`, `src/keel/templates/spec-template.md`, `skills/apply-method/SKILL.md`, `docs/cli-reference.md`, `docs/getting-started.md`, `docs/plugin-reference.md` |
| SW70b | a saved CERTIFIED amendment review with the current hash clears W5 and W7 | `src/keel/check_ready.py`, `src/keel/templates/definition-of-ready.md` and its `core/` copy, `docs/cli-reference.md`, `docs/adr/0014-certification-artifact-and-round-economy.md` |
| SW96a | new pre-mortem directive text enters by displacement, not after the ablation | `CONTRIBUTING.md`, `docs/backlog.md` |
| SW72a | the SERIES-pass checklist asks that a held-out check accept every build the spec allows | `src/keel/templates/pre-mortem-prompt.md`, `docs/doctrine.md` |

**Deferred, each with its reason in the triage:** SW4, SW28, SW51b, SW54c, SW62a, SW66b, SW86d,
SW89a, SW90a, SW91a, SW93a, SW95a.

## Wave 4 — 2026-08-28, branches `wave4/*` (released as 0.17.0)

The delivery wave, and the first one authored under the method's own full ceremony end to end: a
spec gated by `keel check-ready`, certified — or rather NOT certified — by two blind rounds of the
bundled reviewer, folded, and only then built. It shipped six of the rows the post-0.15.0 triage
opened: **KEEL-B47** (the rest of the gate's messages, via a different route), **KEEL-B49** (the
fold ledger's identity), **KEEL-B51** (the declared amendment), **KEEL-B52** (what a gate must
observe), **KEEL-B53** (the phase-boundary sweep) and **KEEL-B55** (cross-repo anchors), plus
**KEEL-B17**'s bindings gate and the `Profile:` axis that **KEEL-B11**'s data-pipeline profile
needed before it could be dispatched at all.

Everything in it attacks the same structural cause the triage named, from two sides: text the
method dispatches but cannot show you, and machines the method assumes it has and never built.

**The pre-mortem is what makes this wave worth reading.** Thirty-two findings across two rounds —
six of them BLOCKER — against a spec its author thought was ready. Five would have shipped defects:

- §2's downgrade would have retired the ONLY producer of the drift-delta cause key, reddening two
  pinned tests and leaving 0.15.0's report unit as dead code.
- §3's first design compared two literals the author types, which proves nothing and *lowers* the
  forgery cost below today's W5.
- §4's bindings rule was inverted on both sheets that exist: it would have failed the blank
  scaffold and PASSED the one real record with three admittedly unbound slots.
- §5's A0 widening would have fired a check with a zero denominator and satisfied its
  positive-control obligation vacuously through an existing mutant.
- §6's premise was simply false — sibling anchors already resolve; the defect was the other branch.

And the round-2 re-gate found a **live BLOCKER in code that had already been pushed** (FM-22): W6
moved the census's signature case onto a path where `Probe.causes` degenerates to `fired`, so a
uniform multi-row drift silently stopped reporting as one cause. Silently, because the only
uniform-drift fixture uses out-of-range rows that stay violations. It was reproduced, fixed and
pinned before the record was written.

**One thing this wave got wrong, recorded rather than smoothed over.** §1 was built and pushed to
an open PR *before* the spec was certified — a gate-order slip against the method this repo binds.
Three things bound it: nothing was merged, the round-2 reviewer re-grounded against the tree and
therefore reviewed §1 **as built**, and what it found there was that the implementation was
*stronger* than the spec described. The certification record says so, and the spec's verdict stays
NEEDS-REVISION: the author does not certify their own spec.

**Nothing was added to the pre-mortem directive**, again. It is unchanged at 2,005 of 2,050 words.
**KEEL-B50** — four hits in four rounds with no false fire — is still held behind KEEL-B09's
pending adjudication, which remains the single highest-value unblocking action available and is a
reading task rather than a build.

## Wave 3 — 2026-08-28, branch `backlog/wave-3` (released as 0.16.0)

The conformance wave, opened by a delta triage of fifteen field reports (2026-08-11 → 08-28)
against the post-0.13.1 baseline. Three items shipped, all of them promotions this round's
evidence cleared outright: **KEEL-B46** (the requirements ledger and the DEVIATED state),
**KEEL-B47** (the gate's failure path names the form it accepts) and **KEEL-B48** (the invocation
becomes a resolved binding). Ten further rows are opened below and not taken; the gates are named
on each.

The round's own reading, which decided what was worth building:

- **The method reaches a session through the CLI, and almost nowhere else.** A periodic post-hoc
  telemetry pass over the window's session transcripts records 52 of 53 keel invocations as CLI
  runs across ten sessions, against a single invocation of the skill that carries the method in
  129 sessions. The count is a floor, not a total — it sees what an agent invoked, never what the
  operator ran in their own terminal — and it has no control arm, so it sizes nothing. It is
  enough for one negative inference: a prescription placed where nobody looks is prose.
- **Three field asks turned out to be already shipped, and re-asked anyway.** The round-≥2 re-gate
  posture ships at `pre-mortem-prompt.md:129` and was hand-typed into each round's mandate; the
  one-verdict-per-artifact idiom ships in the spec template's `Certification artifact:` field and
  was discovered by violating it, twice; the module-form invocation recipe has shipped in
  `docs/installation.md` since 0.12.0 and was hunted for anyway. Not absences — deliveries that
  never arrive. That is what KEEL-B47 and KEEL-B48 attack, and it is why the remaining
  message-quality rows are ranked above several higher-severity ones.
- **Nothing was added to the pre-mortem directive.** It stands at 2,005 words against its 2,050
  cap, and CONTRIBUTING holds net-new directive prose behind KEEL-B09's pending adjudication.
  Eight of this round's proposals want a line in that body; the strongest of them (KEEL-B50, four
  hits in four rounds with no false fire) is opened and held rather than smuggled in under the
  headroom.

## Wave 2 — 2026-08-12, branch `feat/gate-empiricism` (released as 0.15.0)

The gate-empiricism wave. **KEEL-B07** shipped whole (the hit-rate ledger in three states, plus the
finding-identity work it turned out to need first), and three further rows moved without being
finished: **KEEL-B10** and **KEEL-B12** landed their kit half (`pre-mortem-profiles.md` and the DoR
items that moved into it) and left their pre-mortem-prompt half held behind KEEL-B09;
**KEEL-B33** landed in the form its cross-review note asked for — nothing cut, the delegation made
explicit — because two sibling projects now point at those files by reference. **KEEL-B25/W8** and
**KEEL-B26** were recorded in the wave's own commits and are unchanged here.

Two measurements were bought and both are recorded honestly rather than as verdicts:

- **The kit-core ablation, stage 1 of two.** 24 of 48 trials, $9.7572, saturation gate passed,
  stage 2 unbought. It does not license the cut it was bought to license, so nothing is cut — the
  candidate bodies ship as measurement assets `keel init` cannot reach. The reading is in
  `CHANGELOG.md` 0.15.0 §Measured; the short version is *two underpowered signals in opposite
  directions*, which is an instrument without power, not a null.
- **The pre-mortem directive ablation (KEEL-B09).** Run, read, and **gated** — see its Status row.
  Until the adjudication it waits on lands, the item still holds net-new directive prose.

Deliberately not taken here: everything the wave-1 table above still holds, plus **KEEL-B13**,
**KEEL-B21** and **KEEL-B23**, none of which had a reason to ride this branch's files.

## Wave 1 — 2026-08-11, branch `backlog/wave-1`

Nine items, chosen as those gated on neither a re-run of the suite's eval harness nor a sibling
project moving first: **KEEL-B02** (fold the pre-mortem directives to one source, ADR-0017),
**KEEL-B06** (body budgets), **KEEL-B01** (declared spec kind), **KEEL-B03** (one field parser),
**KEEL-B04** (the reviewer's own anchor form), **KEEL-B29** (delete the empty `hooks.json`),
**KEEL-B05** (the pre-commit half + the enforcement statement), **KEEL-B08** (changelog currency +
release tags), **KEEL-B36** (`.remember/` cleared).

Two things the wave leaves for the operator, both deliberate:

- **No release was cut.** `origin/dev/agent-agnostic-surface` already carries a
  `release: keel 0.14.0` commit, unmerged, so this branch must not claim that number. The wave's
  changes are therefore unrecorded in `CHANGELOG.md` — which KEEL-B08's own new CI job will fail
  on when this branch is opened as a PR. That is the gate working: the release entry and the
  version bump are the merge step, and they have to reconcile with the in-flight 0.14.0 first.
  *Reconciled:* the wave merged as **0.14.0** on main (PR #17), claiming the number on main's line;
  the unmerged branch renumbers when it lands. *Closed:* it never landed — ADR-0019 folded its one
  lasting result (the equivalence verdict) into the record and closed the branch, and it was
  deleted from origin on 2026-09-19.
- **Tags are local.** v0.11.1, v0.12.0, v0.13.0 and v0.13.1 were created at their release commits
  on main; `git push --tags` publishes them.

Deliberately **not** taken in this wave, each with the gate that holds it:

| Item | Gate |
|---|---|
| KEEL-B09 | has to be built as a bank on the eval harness (its cross-review note) rather than as a bespoke three-arm run. **KEEL-B07 no longer waits on it** — the hit-rate question turned out to need no agent at all, and shipped (below) |
| KEEL-B28 | the skills collection's CRAF-B29 holdout finding; only the specificity half is keel's either way |
| KEEL-B31 | the research runner's MANT-B01/B02 — deleting `scripts/external_review/` before those land replaces a working client with one that aborts |
| KEEL-B30, KEEL-B32 (series-skeleton half) | the bound orchestrator's live measurement window (CONV-B18/CONV-B33): editing the skeleton mid-window would make a near-zero reading a record of our own edit |
| KEEL-B32, KEEL-B33, KEEL-B34 | two sibling projects are about to point at this kit by reference (FATH-B37, MANT-B48); `review-checklist.md` and `definition-of-done.md`'s gate commands must not be cut before those consumers move |

`.remember/` was archived to the operator's session scratchpad before removal (it is gitignored, so
nothing in git recorded it); the `.gitignore` entry stays, because the enclosing tool can recreate
the directory and an ignored path keeps `git status` honest about the repo's own files.

This is the leverage-ordered successor to ADR-0013's deferred-call list, which is now fully
discharged (see "Reconciliation" below). It merges three inputs:

| Source tag | Input |
|---|---|
| `[triage]` | the 2026-08-11 field triage of the dogfooding corpus (maintainer-local, unpublished) |
| `[review]` | a feature-by-feature audit of the surface against the current harness baseline |
| `[research]` | two 2026-08-11 briefs: the native-capability/skills-evidence brief and the competitive-landscape brief (maintainer-local, unpublished) |
| `[cross-review]` | a 2026-08-11 consistency review of this backlog against the four sibling backlogs in the same suite (maintainer-local, unpublished) |

## How to read it

- **Now** — highest leverage; take these before anything else, roughly in order.
- **Next** — real, grounded, but sequenced behind a Now item or behind a measurement.
- **Later** — carried watches, low-severity residuals, and work that needs accumulated data first.
- **Retire / fold candidates** — features the audit sentenced. Each names its replacement.
- **Declined** — proposals decided against, recorded so they are not relitigated.

Items are not a queue: an item's ID is stable, its section is not.

## Citation convention

Per ADR-0012, a published document does not cite a gitignored path as if it resolved. Field
evidence below is cited by **report stem**, labelled as maintainer-local and unpublished, with the
consumer project's name redacted to `…` — the corpus is dogfooding history against real consumer
projects and an environment-scoped internal tool, and the stems carry that detail. Committed paths
(`src/keel/check_ready.py:820`) are cited normally and resolve in a fresh clone.

The same rule covers the `[cross-review]` rows added later in this pass. A sibling project's
backlog row is cited by its stable ID (`FATH-`, `CONV-`, `MANT-`, `CRAF-`) and nothing else: those
backlogs are maintainer-local and unpublished, and none of them resolves from a fresh clone of this
repo. The sibling tool itself is named by its role — the eval harness, the bound series
orchestrator, the research runner, the skills collection — as the rest of this document already
does.

---

## Reconciliation

### ADR-0013's four deferred calls — all discharged

| ADR-0013 item | Outcome | Residual carried here |
|---|---|---|
| 1. B2 artifact-backed certification | **Shipped** 0.12.0 (certification artifact + `Spec-hash` agreement) | The block records what was owed, never what was paid → **KEEL-B15** |
| 2. Read-only agent carrying executable mandates | **Decided** ADR-0014: `unverified-offline` generalized to every execution-requiring directive, with an `Unverified-offline: <N>` count | Nothing consumes `N` → **KEEL-B14** |
| 3. A4 vs the subset-of-phases doctrine | **Shipped** ADR-0014's `Phases: … (Decompose: skipped)` relaxation | It reaches `_check_manifest` only (`check_ready.py:577`), so the rest of the structural trio is still unconditional → **KEEL-B01** |
| 4. Run or retire the validation experiment | **Discharged** ADR-0015 (retired, unmeasured), pinned by `tests/test_claim_currency.py` | The same standard was never turned inward on keel's own most expensive artifact → **KEEL-B07**, **KEEL-B09** |

No other roadmap, backlog or plan document exists in the tree; `docs/design/` holds per-release
specs, not forward plans.

### Field asks already shipped — do not re-propose

Grounding the 2026-08-11 triage against the 0.13.1 tree closed fourteen field requests as
already-shipped. Four of them a CHANGELOG-only reconciliation would have missed, so they are
recorded here explicitly. `[triage]`

- Shared text segmentation (`_mask_inline_spans` / `_split_cells`) — 0.13.0 §1.
- The operator close for an accepted CONDITIONAL-CERTIFY — 0.13.0 §4; validated five times in the
  field this round.
- `reflection-triage.md` lands-and-sweeps — 0.13.0 §5.
- The `consumed_input` findings field — 0.13.0 §6.
- The CHANGELOG heading-chain test, including the absorption signature — 0.13.0 §2.
- The `# Triage —` H1 detection convention — 0.12.0 §7.
- The `Phases:` / ADR-0014 manifest relaxation — 0.12.0 §11.
- The kit-skew WARN — 0.12.0 §9 (silent when no stamp exists at all; that residual is **KEEL-B17**).
- The fold-ledger verified snippet — 0.12.0 §8.
- The pre-mortem finding schema is pinned, drift-marker paired (`agents/pre-mortem-review.md:77-86`).
- "A `smallest_fix` is a hypothesis, not an instruction" ships at `agents/pre-mortem-review.md:104`.
- The pending-verdict / never-pre-filled discipline, with placeholder and verdict-token checks.
- "Re-read the reused component" ships at `src/keel/templates/pre-mortem-prompt.md:35`.
- The plugin-cache and Windows invocation recipes ship (`docs/installation.md:43-48`,
  `commands/keel-check-ready.md:9-12`); the residual is discoverability only (watch W7, **KEEL-B25**).

---

## Now

### KEEL-B01 — A declared spec kind relaxes the Part-A structural trio, so the legitimate small or foreign spec stops needing an operator override

- **Cause / evidence:** the Part-A structural contract is unconditional — check-ready assumes it
  scaffolded the spec it gates, so the decomposition trio (`## Numbered sections`, the PR↔section
  manifest, the concept→module map) is hard-required regardless of spec kind or origin. Five field
  reports; a hard gate was operator-overridden three consecutive times on one artifact
  (`2026-07-17-…-premortem-checkready-host-repo`, `2026-07-23-design-round-checkready-bindings-drift`,
  `2026-07-17-…-curve-freshness-regate`, `2026-07-17-…-curve-freshness-r6r7`,
  `2026-07-23-…-v113-spec-gate`; maintainer-local, unpublished). Grounded: no spec-kind concept
  exists, and the 0.12.0 relaxation reaches `_check_manifest` (`check_ready.py:577`) only.
  `[research]` corroborates the shape — a vendor shipped the same concession as Quick Spec, and a
  method with no cheap path is abandoned on small work first and large work second.
- **Change:** a declared kind in the spec header (`series` | `single-change`) widens the shipped
  `Phases:` mechanism rather than adding a second one; a trio section that *is* present is still
  checked in full; the missing-section violation names the exact sections missing rather than the
  generic requirement. Homes: `check_ready.py` + `spec-template.md` header +
  `definition-of-ready.md` Part A reference + tests.
- **Status:** **shipped** 2026-08-11 (wave 1). `Kind: series | single-change` in the header;
  `single-change` relaxes all three trio sections to absent-ok and moves the
  acceptance-criterion floor to the document; a present section is still checked in full; an
  unknown kind fails naming the offending token; the three absence violations now name the
  exact heading and the declaration that relaxes it.
- **Effort:** M · **Source:** `[triage Q1a]` `[research]`

### KEEL-B02 — Fold the pre-mortem directives to one source before anything else edits them

- **Cause / evidence:** the directive text lives in two files that are ~90% identical
  (`agents/pre-mortem-review.md`, ~2,300 words; `src/keel/templates/pre-mortem-prompt.md`, ~2,500
  words), held together by a drift-guard test pinning a 34-marker tuple that is bumped on every
  release. The pair has only ever grown, across ADR-0004/0007/0008/0009/0010/0016 — the growth
  failure the doctrine forbids. Feature review; `[research]` names duplication and body bloat as the
  dominant defects in skill corpora and reports that compression improved functional quality.
- **Change:** make the agent body a thin identity + output-contract wrapper that Reads
  `${CLAUDE_PLUGIN_ROOT}/src/keel/templates/pre-mortem-prompt.md` at run start and applies every
  directive; the template survives because it is the copy that reaches consumers running the method
  without the plugin. Delete the drift guard with the duplication it exists to hold together (keep
  `test_agent_preserves_frontmatter` and the version-identity assertion). Then compress the
  directive block itself: feasibility / power / defeatability / side-channel are four parenthetical
  asides that fit one four-row table.
- **Disagreement:** the triage assumes the pair persists — Q3b and Q6a are both written as
  drift-marker-paired edits landing twice. The audit sentences the duplication. Resolved by
  ordering, not by choosing: fold first, then those edits land once against one file.
- **Status:** **shipped** 2026-08-11 (wave 1), recorded as ADR-0017. The template is the single
  home; the agent is a thin identity + dispatch + output-contract wrapper that Reads it; the
  34-marker drift guard is retired and replaced by a test pinning the arrangement
  (delegation, non-duplication, identity); the four eval/experiment probes' parentheticals
  became one table.
- **Effort:** M · **Source:** `[review]` `[research]`

### KEEL-B03 — One shared field-extraction parser for Part A, and violations that name the offending token

- **Cause / evidence:** Part-A field extraction consumes more text than the field it names, and a
  violation names the row rather than the token that broke it. This is post-fix recurrence one layer
  below 0.13.0 §1: masking was fixed, field extraction was not. Five reports
  (`2026-07-17-…-curve-freshness-r6r7`, `…-curve-freshness-regate`,
  `2026-07-17-…-premortem-checkready-host-repo`, `2026-07-23-…-v113-spec-gate`,
  `2026-07-11-…-mock-consumers`; maintainer-local, unpublished). Grounded: `_check_fold_ledger`
  reads `cells[2]` positionally (`check_ready.py:820`); `_check_certification_artifact`
  (`check_ready.py:1040`) strips backticks from the whole value and resolves the remainder as a path.
- **Change:** (a) one shared leading-path-token parser for path-valued fields — take the first
  backticked-or-bare path token, ignore trailing prose — applied to `Certification artifact:` and
  any path field added later, with the template showing where prior-round artifacts go; (b) A12
  resolves a row's anchor from the cell that *is* an `artifact:line`, any column, and names the
  offending token and the cell it read on failure; (c) the `§N` resolver skips a References section
  and a `(§N)` riding a cross-doc citation. Escalate to the parser; do not re-prose the template.
- **Status:** **shipped** 2026-08-11 (wave 1). `_first_path_token` is the one home for
  path-valued fields (applied to `Certification artifact:`); A12 reads the anchor from
  whichever cell IS one and names the cell it read on failure, with the column-break
  diagnostic promoted ahead of the search so it survives the widening; A8 skips a References
  section and no longer loses a cross-doc cue to an intervening `(`.
- **Effort:** M · **Source:** `[triage Q2a/b/c]`

### KEEL-B04 — Accept the anchor form keel's own reviewer emits

- **Cause / evidence:** the pre-mortem agent returns shorthand anchors, folding them into the spec
  is the natural next move, and check-ready then hard-fails each one — while already computing the
  correct resolution and offering it only as a hint (`_unique_basename_match`,
  `check_ready.py:407`; the hint at 425+). Three reports (`2026-07-17-…-curve-freshness-regate`,
  `2026-07-17-…-premortem-checkready-host-repo`, `2026-07-23-…-v113-spec-gate`; maintainer-local,
  unpublished). A prose fix for this already shipped once (2026-06-19 round); the recurrence
  justifies the mechanical rung.
- **Change:** `_resolve_anchor` accepts a unique basename match with a WARN naming the expansion,
  and fails only on ambiguity or no match — applying the resolution it already computes. Paired:
  the agent's output contract requires repo-root-relative anchors in `evidence:` and in every cited
  line, so the fold stops manufacturing gate failures.
- **Ordering:** the output-contract half lands after KEEL-B02, as a single-file edit.
- **Status:** **shipped** 2026-08-11 (wave 1). `_resolve_anchor` applies the unique-basename
  resolution with a WARN naming the expansion (W3) and still verifies the line range and any
  snippet against the file it found; ambiguity fails naming the candidates. The paired
  output-contract half landed once, in the template (ADR-0017's one home).
- **Effort:** S · **Source:** `[triage Q3a/b]`

### KEEL-B05 — Turn A10's predicate on the repo itself and close the four enforcement gaps

- **Cause / evidence:** A10 fails a spec whose prose claims an invariant enforced while its own
  status table marks it planned or absent. The repo carries exactly that failure class four times:
  `hooks/hooks.json` ships `{"hooks": {}}` while the doctrine names hooks as one of the two
  deterministic machines; `.pre-commit-config.yaml` is declared but no hook is installed in this
  checkout, and it covers two of the four Definition-of-Done gates; `keel bind-check` and
  `keel budget-drift` are documented in `docs/cli-reference.md` and always exit 2, deferred across
  thirteen releases. Feature review and operator observation. ADR-0011 is titled "the enforcement
  gap"; this is the same predicate unapplied to its author.
- **Change:** build or delete each one, and state the result in CONTRIBUTING so the claim matches
  the machine. Dispositions proposed here: `hooks.json` → **KEEL-B29**; `budget-drift` →
  **KEEL-B30**; `bind-check` → build, **KEEL-B17**; pre-commit → either install and widen to a fast
  subset of the four gates, or delete the file and name CI as the sole gate.
- **Cross-review note:** the pre-commit half of that disposition assumes a normal install, and this
  machine is not one. Application control blocks the bare shim here: a directly-invoked `pre-commit`
  binary fails, while git-invoked hooks run fine — so "no hook is installed in this checkout" is
  partly an environment fact and not only a neglected step, and a plain `pre-commit install` would
  leave the claim in CONTRIBUTING as untrue as it is now. The working form is already recorded
  elsewhere in the suite: the research runner's MANT-B11 installs the hook as a `core.hooksPath`
  script that invokes the module rather than the shim, and the operator's exemption list, which
  names a compensating control per blocked hook, is CRAF-B26. Read both before choosing between
  installing and deleting — "install" here means the hooksPath form, and if that is judged too
  house-specific to carry in a consumer-agnostic kit, then delete and name CI is the honest branch.
- **Status:** **partly shipped** 2026-08-11 (wave 1). Two of the four gaps closed:
  `hooks.json` deleted (KEEL-B29), and the pre-commit hook installed in the `core.hooksPath` +
  `uv run python -m pre_commit` form the cross-review note names, widened to three of the four
  DoD gates. CONTRIBUTING now carries an enforcement-status table — A10's predicate turned on
  its author — stating all four. A10 itself was retired on 2026-10-19 (`docs/evidence.md`); the
  table stays. The remaining two are `bind-check` (KEEL-B17) and
  `budget-drift` (KEEL-B30), both still documented stubs that exit 2.
- **Effort:** M · **Source:** `[review]` `[research]` `[cross-review]`

### KEEL-B06 — Give the two bodies that only grow an explicit budget

- **Cause / evidence:** the operator's stated rule is that a promotion adding prose names what it
  displaces. It is visibly failing: the marker count went 33 → 34 in ADR-0016 (one clause per
  finding), and the pre-mortem pair and the spec template's contract notes have only ever grown —
  the template carries roughly 60 italic gate-contract lines out of 185, and ADR-0016 deliberately
  chose to carry guidance in both the gate message and the template without giving that choice a
  budget. Feature review, which names this the single highest-leverage process change available.
- **Change:** record in CONTRIBUTING a word cap for the pre-mortem directive text and for the
  spec-template contract notes, and the rule that a new directive or note names the one it replaces
  or merges into. A budget is what makes KEEL-B02's compression hold rather than refill.
- **Status:** **shipped** 2026-08-11 (wave 1). Caps recorded in CONTRIBUTING ("Body budgets")
  and enforced by `tests/test_body_budgets.py`, which also asserts the doc and the suite carry
  the same numbers: directive block 2,050 · spec-template contract notes 925 · agent wrapper
  550. New directive text enters by displacement (KEEL-B09, closed).
- **Effort:** S · **Source:** `[review]` `[research]`

### KEEL-B07 — Instrument gate hit-rate so "is this check sharp or decayed ritual?" is answerable

- **Cause / evidence:** CONTRIBUTING §Gate health item 3 states that a gate firing zero times across
  N series is a triage input, and admits no hit-rate ledger exists in the tree. Without it, every
  keep verdict on the twelve Part-A checks rests on design reasoning rather than data. Feature
  review; `[research]` Gate 4 makes measurement the deciding test and names absence of evidence as
  "probably inert", not "probably fine". This is the cheapest instrumentation in the surface.
- **Change:** `check_spec_ready` appends one line per run (spec stem, date, check ids that fired,
  verdict) to a local, gitignored ledger. After ~20 real runs, cut or sharpen any check with zero
  fires and record the outcome in the CHANGELOG.
- **Status:** **shipped**. Three corrections the build made to the item as written: (a) a finding
  had no stable id — `where` collides across checks — so `Violation.check`, a `Warning` type and a
  closed catalogue came first, or nothing was countable; (b) two states are not enough, because a
  zero-fire count cannot tell *inert* from *never had an opportunity*, so each check reports a
  `Probe(candidates, fired, causes)`; (c) the spec is identified by a digest, not a stem — stems
  name the project's roadmap. `keel gate-health` reads it back, `docs/evidence.md` carries the
  pre-registration written before any data arrived, and the "cut a zero-fire check" instruction is
  superseded by the standing three-part bar (opportunity, a positive control, no open defeat).
- **Effort:** S · **Source:** `[review]` `[research]`

### KEEL-B08 — Machine-enforce CONTRIBUTING step 4, and tag released versions

- **Cause / evidence:** keel's release loop has no machine layer for "record in CHANGELOG and bump":
  the version lock proves the eight version sites agree, never that any of them moved, so a shipped
  kit or doctrine promotion can merge CI-green with no CHANGELOG entry and no bump. Grounded this
  pass: the newest git tag is `v0.9.0` while 0.10.0 through 0.13.1 shipped, and
  `.github/workflows/ci.yml` carries no CHANGELOG or tag assertion
  (`2026-07-15-unrecorded-promotions`; maintainer-local, unpublished). A singleton promoted with
  justification: a real in-repo defect with a mechanical signature and the narrowest complement of
  an existing lock. `[research]` sharpens it — "count the promotions that shipped" is the question
  the reflection loop's defensibility rests on, and an unrecorded promotion is uncountable.
- **Change:** (a) a diff touching a shipped-kit path (`src/keel/templates/**`, `docs/doctrine.md`,
  `agents/**`, `skills/**`, `commands/**`) with `CHANGELOG.md` unchanged fails CI; (b) a
  release-flow assertion that every released version carries a tag, plus a recorded decision on the
  untagged releases.
- **Status:** **shipped** 2026-08-11 (wave 1). `scripts/changelog_currency.py` + CI's
  `changelog-currency` job hold (a); `tests/test_release_flow.py` holds (b), and v0.11.1,
  v0.12.0, v0.13.0, v0.13.1 were tagged retroactively at their release commits on main
  (0.2.0/0.2.1/0.3.0 are pre-publication history with no commit to tag — recorded in
  CONTRIBUTING §Release discipline).
- **Effort:** S · **Source:** `[triage Q9a/b]` `[research]`

---

### KEEL-B46 — The requirements ledger: the owner's order becomes an artifact a gate can point at

- **Cause / evidence:** a programme's opening instruction ("the sources are abstracted via the
  config layer") was replaced by hand-rolled readers as an unlabelled design decision. Three later
  specs certified Ready and four blind pre-mortems returned ~70 real findings; none could see the
  substitution, because each attacked the spec against the code and the data contracts and the
  order existed nowhere a reviewer could open (`2026-08-24-…-corrective-wave` BLOCKER;
  maintainer-local, unpublished). Routed in from the skills collection's cross-cutting pass as its
  own `meta-requirements#1` [HIGH], whose dependency — a verbatim-orders slot in the session anchor
  that survives compaction — landed there first. Independently validated by hand: two specs in the
  same estate carried a Requirements ledger citing the order verbatim, at ~15 lines each, and it is
  what let a post-compaction resume re-derive scope without relitigating it
  (`2026-08-25-wave-ab-specs`). Grounded: no requirements concept existed anywhere in the tree.
- **Change:** a `requirements-register.md` kit template (orders verbatim, stable `RR-<n>` ids, in
  the programme's own repo); a `- **Requirements:**` spec-header field naming it; a
  `## Requirements ledger` section disposing each entry to a §N, `DEFERRED — <trigger>`,
  `OUT-OF-SCOPE`, or `DEVIATED`; and A13 failing a spec that leaves an entry unaccounted or
  ratifies its own deviation.
- **Status:** **shipped** 2026-08-28 (wave 3, 0.16.0). Three calls the build made: (a) the gate
  reads the register the spec declares, not a fixed path — the omission case is the whole point,
  and a ledger checked only against itself cannot see it; (b) `OUT-OF-SCOPE` is a fourth
  disposition, so "in scope" is an explicit decision rather than an absence; (c) A13 is silent
  where no register is declared, so it presents zero candidates and reads `n/a` rather than clean.
  The displacement it owed is in the DoR reference block: A0 is now the single home for the
  `Kind: single-change` relaxation that four other lines restated.
- **Effort:** M · **Source:** `[triage D3]` `[routed: skills-collection meta-requirements#1]`

### KEEL-B47 — The gate's failure path names the form it accepts, not only what is missing

- **Cause / evidence:** five reports learned an accepted form by grepping a sibling spec or by
  violating a rule that ships. A section carrying its criterion under another heading read as
  absent with nothing in the message to say why; three reports rewrote `§N` cross-document
  references into prose to satisfy A8 rather than use the cue the check already honours; the
  fold-ledger form was found by copying another spec's ledger
  (`2026-08-25-rrw3-range-spec`, `2026-08-26-serving-respec`, `2026-08-27-serving-wave`,
  `2026-08-27-spec12`, `2026-08-28-spec13`; maintainer-local, unpublished). The same shape one
  level out: a consumed library's own consumer guide was installed the whole time and the recon
  read its source instead (`2026-08-24-…-corrective-wave` [HIGH]) — which is KEEL-B56.
- **Change:** each structural violation names the textual pattern the parser reads, or the escape
  it honours. One line per message; no method body grows.
- **Status:** **partly shipped** 2026-08-28 (wave 3, 0.16.0). A2 (the `acceptance criterion`
  marker, and the paragraph rule that makes a criterion split from its marker read as empty) and
  A8 (the cross-document cue) carry theirs. A12's already did, since 0.15.0 (T1.2). The rest of
  the catalogue is unswept; it is cheap and it is not free, so it waits for a message a report
  actually stumbled on.
- **Status:** **shipped** 2026-08-28 (wave 4, 0.17.0), by a different route than the row
  proposed. Sweeping every message one at a time was the remedy; the structural answer is that the
  method's text became REACHABLE — `keel show <name>` prints the Part-A reference block, the
  dispatched directive, or any kit template from the serving bundle, as a projection read at run
  time rather than a copy. Three of the five motivating reports were asking for text that already
  shipped, so a message sweep would not have reached them.
- **Effort:** S · **Source:** `[triage D1]`

### KEEL-B48 — The invocation is a binding, and it resolves instead of pinning a cache version

- **Cause / evidence:** a consumer's `method-bindings.md` prescribed
  `uvx --from ~/.claude/plugins/cache/keel/keel/0.15.0` against a cache holding 0.13.1 and 0.14.0;
  the command failed on a path that did not exist and the operator guessed the correction
  mid-session (`2026-08-26-serving-respec` [MED]). The template never showed how to write that
  line, so every consumer improvised one. Carries the baseline's **W7** on its second report: the
  module-form recipe for a machine whose application-control policy blocks console-script
  executables has shipped in `docs/installation.md` since 0.12.0 and was hunted for anyway
  (`2026-08-28-spec13` [LOW]) — the baseline's own promotion condition was "if a second report
  hunts, surface it in the path the operator is on".
- **Change:** an `## Invoking the kit` binding in the template and in keel's own bindings, with
  three resolving forms and no version pin; `docs/installation.md` keeps the reasons (one home).
- **Status:** **shipped** 2026-08-28 (wave 3, 0.16.0). Both forms were run from a neutral working
  directory before being written down, and `tests/test_templates_valid.py` pins the section.
- **Effort:** S · **Source:** `[triage D1]` `[triage W7]`

### KEEL-B49 — The fold ledger's line anchors are re-paid on every body edit

- **Cause / evidence:** the most reinforced open row in the corpus — five reports across four
  arcs, every one of them writing the same throwaway re-anchoring script. Anchors are
  line-number-primary while the snippet is already a verified unique identifier, so each post-fold
  edit wave invalidates the whole ledger: three re-anchor cycles in one session over 16 rows, one
  of them producing a malformed row from a slipped `sed`; five cycles across two specs the next
  day; 21 rows after a rev-2 rewrite (`2026-08-23-stg1-shell-phase2`, `2026-08-23-calc-run-phase3`,
  `2026-08-24-swap-report-pipe`, `2026-08-24-…-corrective-wave`, `2026-08-25-rrw3-range-spec`;
  maintainer-local, unpublished). Carries the baseline's **Q10a**, which was already four reports
  when it was written. Grounded: `cli.py` exposes check-ready / gate-health / spec-hash /
  bind-check / budget-drift / init / new-spec — no repair verb; A12 already verifies the snippet
  against its line, which is exactly the datum a repair pass re-resolves from.
- **Change:** one of two, and the choice is the item. Either the check resolves a row by its
  snippet and treats the line as advisory (cheaper for the author, weaker as a drift detector), or
  `keel re-anchor <spec>` rewrites the numbers mechanically and refuses on ambiguity (keeps the
  detector, adds a verb). The field asked for both by name, three times for the second.
- **Ordering:** the semantics decision comes first and is not a coin flip: making the line advisory
  retires a check that has caught real drift (three drifts across edit waves in one session alone).
- **Status:** **shipped** 2026-08-28 (wave 4, 0.17.0). The semantics decision the row named
  went the conservative way: a ledger row whose snippet resolves at exactly one other line WARNs
  (W6) with the corrected line, and `keel re-anchor` applies it — but a weak snippet, a range
  anchor and a snippet on no line all still fail, because each is a case where the repair would be
  a guess. A6 prose anchors are untouched. A second defect surfaced during the build: A6 and A11
  were re-checking the ledger's anchors under prose semantics, so one defect reported twice.
- **Effort:** M · **Source:** `[triage D4]` `[triage Q10a]`

### KEEL-B50 — The one directive obligation the field proved

- **Cause / evidence:** "for every gate the spec introduces, enumerate the writes the spec and its
  named siblings introduce and state whether the gate admits each; a gate that would fail on the
  spec's own mechanism is a BLOCKER." Proposed from a miss (`2026-08-16-…-review`), then
  injected by hand into every subsequent round and hit **four times in four rounds with no false
  fire** — including a reviewer building the enumeration table and showing 8 of a spec's 9 gates
  failing on its own planned writes (`2026-08-23-stg1-shell-phase2`, `2026-08-24-swap-report-pipe`,
  `2026-08-24-…-corrective-wave`, `2026-08-25-wave-ab-specs`; maintainer-local, unpublished).
- **Change:** one convention line in `pre-mortem-prompt.md`.
- **Ordering:** judged on its own evidence, the four hits above, and it lands by displacement: its
  line enters the directive body only by displacing at least as many words of that body in the same
  change (CONTRIBUTING, "Body budgets").
- **Effort:** S · **Source:** `[triage D5]`

### KEEL-B51 — `spec-hash` cannot tell an amendment from an edit

- **Cause / evidence:** three reports, of which the first half shipped. Recording a certification
  required changing the header `Status:` line, which sat inside the hashed span, so every certified
  spec cost an extra re-stamp round — twice in two waves (`2026-08-27-serving-wave`,
  `2026-08-27-spec12`) — and that is fixed in 0.15.0 (T0.4). The residual is a **new form**: an
  additive block (a declared partial abandonment) on a CERTIFIED spec moved the hash and emitted the
  same "certified against an earlier revision" warning that a silent rewrite of certified content
  would (`2026-08-28-spec13` [MED]). The author wrote the distinction by hand in a `Hash note`.
- **Change:** the report's own proposal, and it **displaces** rather than adds: stop widening the
  list of hash-excluded headings — which the lineage already records as undocumented and growing —
  and recognise a named amendment block (`## Amendment`) whose content enters the hash but whose
  presence makes B2 say "hash changed by declared amendment" instead.
- **Status:** **shipped** 2026-08-28 (wave 4, 0.17.0) as W7, and by recomputation rather than
  by declaration — the pre-mortem killed the declared-field design as a BLOCKER, since it compares
  two literals the author types. Every amendment span is removed, not the first; an
  operator-accepted CONDITIONAL-CERTIFY is excluded, because the DoR sheet already calls that
  mismatch the expected honest state of the close. The list of spans `spec_hash` removes stays at
  two, which was the point.
- **Effort:** S · **Source:** `[triage D6]`

## Next

### KEEL-B09 — Measure the pre-mortem directive body's marginal effect before it grows again

- **Cause / evidence:** ~2,300 words are dispatched on every pre-mortem and no with/without
  measurement has ever been run on them. The operator owns an eval harness and has not pointed it at
  the most expensive prompt in the suite — feature review calls this the accountability gap.
  `[research]` supplies the prior: across 49 public skills, 80% produced zero improvement and three
  degraded performance by up to 10 points; software engineering is the domain where injected
  procedure helps least; self-authored skills are the worst-performing category. Unlike the
  coordination-scale comparative bank ADR-0015 correctly declined as infeasible, this measurement is
  authorable now — the unit is one spec review, not a governed wave.
- **Change:** a three-arm blind ablation over ~10 historical specs with recorded post-hoc outcomes
  (ADR-0015 §3's predicted→materialized ledger is the scoring key): arm A the full directive body,
  arm B a ~500-word core (blind non-author, cite `file:line`, severity + `smallest_fix` +
  `disconfirming_test` + verdict token), arm C a bare adversarial spec review. Score adjudicated real
  BLOCKER/MAJOR findings per spec plus false-positive rate, blind to arm. Retire every directive arm
  B matches.
- **Cross-review note:** build this as a bank on the suite's existing eval harness, not as a bespoke
  three-arm measurement. Blind scoring, confidence intervals, spend rails and an append-only ledger
  already exist there, and the arms above are a scenario matrix in that harness's own terms. The
  argument is not only economy: a fresh instrument would silently re-create two defects that harness
  has already found and priced. Arming is asserted rather than verified, so an entirely unarmed arm
  can score 100% — which happened, at cost, on a full nine-trial arm (FATH-B01); and bank validity —
  the verifier must fail on the unmodified fixture and pass on a reference solution — is prose
  rather than a gate, which has produced two ceilinged banks discovered after the spend (FATH-B02).
  Arm B here is exactly an arming claim ("the ~500-word core reached the reviewer"), and the scoring
  key is exactly a bank whose discrimination has to be shown before it is trusted, so both defects
  apply to this measurement by construction. Banking on the harness inherits the fixes as they land;
  building alongside it inherits the bugs without the reports.
- **Prior to state before the run:** the suite owns one measured result in this neighbourhood — an
  in-session structured review pass at the strong tier scored **+0** against the same strategy
  without it (FATH-B35, which folds that arm away on the strength of it). Arm C is the closest thing
  this ablation has to that arm. Record the prior in the plan: it is the effect size this design has
  to be powered to distinguish from, and if the ablation returns +0 across all three arms that is a
  reproduction rather than a surprise.
- **Ordering:** after KEEL-B02, so there is one body to ablate.
- **Status:** **closed 2026-12-25; the last entry says how**.
- **2026-08-12 — the first run.** **Measured; the compression it
  licenses is gated, and the gate has not cleared.** The ablation ran on the harness as the
  cross-review note required. A **225-word core** scored
  identical to the full **2,429-word** body on all nine shared-ask and citation-grounding criteria,
  at **80% of the cost**, and separated on one criterion the core was never told to emit
  (a convention criterion, p = 0.0022) — which is a result about what the reviewer supplies
  unprompted, not a licence on its own. The compression is **held on the owner's blinded
  adjudication of the 18 existing finding-lists**, which is **pending**: the criteria are proxies
  for finding quality, and cutting 2,204 words of directive on a proxy without reading what the two
  arms actually found would be the same error this item exists to prevent. So: **licensed-but-gated,
  not done.** Until the adjudication lands, the body is unchanged, this row still gates net-new
  directive prose, and the 2,050-word cap in CONTRIBUTING stands where it is — the measurement is
  not a reason to raise it and not yet a reason to lower it.
- **Re-opened 2026-09-19 — the structural result did not replicate.** The "18 existing
  finding-lists" above were never kept: each trial's workspace was removed when the trial ended, so
  the adjudication could not have run on them. The same matrix was run again with the raw stream
  kept (same arms, specs, model id and configuration), and the 225-word core held only **2 of 6**
  on both citation-grounding checks, where the first run had 6 of 6 — the property the compression
  was to be licensed on (the eval harness's 2026-09-19 replication report, maintainer-local).
- **2026-09-27 — the blind reading completed.** Both confirmatory verdicts were inconclusive;
  the quality of findings does not separate the arms. Nothing above changes in consequence: the
  body is unchanged, this row still gates net-new directive prose, and no directive is retired on
  the structural axis. The directive decision waits on the three-repeat structural run (owner
  decision D4).
- **2026-12-25 — closed.** The maintainer ended the wait, since the ablation ran twice and settled
  nothing. In the first run the 225-word core matched the 2,429-word body on nine criteria at 80% of
  the cost. In the second the core held 2 of 6 on both citation-grounding checks, and the blind
  reading found no difference in the quality of findings. What takes this item's place is a rule
  (CONTRIBUTING, "Body budgets"): new text enters the pre-mortem directive body only by displacing
  at least as many words of that body in the same change. The three-repeat structural run that the
  entry of 2026-09-27 waits on is dropped. This entry does not license cutting the body to the core.
- **Effort:** L · **Source:** `[review]` `[research]` `[cross-review]`

### KEEL-B10 — Move the domain lenses out of the always-on bodies into a selected profile file

- **Cause / evidence:** keel has no lane for a wave whose deliverable is data or a measurement, and
  the lane machinery it does have is already duplicated across DoR Part B and the pre-mortem prompt,
  so adding one inline would triple it. Grounded: `definition-of-ready.md:94-120` carries **seven**
  items marked *(eval/experiment specs)* ahead of the code-spec items — the triage counted five;
  the audit's count is the correct one — and `pre-mortem-prompt.md:65-66` carries two
  paragraph-length lenses. Three reports (`2026-07-11-…-w7-corpus-v3`, `2026-07-11-…-w8-probe-design`,
  `2026-07-11-…-mock-consumers`; maintainer-local, unpublished). Independently, the audit finds the
  majority reader wades through a profile that does not apply.
- **Change:** a new `src/keel/templates/pre-mortem-profiles.md` kit file selected by the declared
  spec kind (KEEL-B01); DoR Part B's seven inline eval items and the prompt's two paragraph clauses
  fold in and are **deleted** from both. Net: two smaller always-on bodies, one referenced file.
  `templates.py:list_templates` globs `*.md`, so a new kit file ships and copies for free.
- **Disagreement:** the triage frames this as a shrink; the audit's cross-cutting finding is that
  one text living in four homes is the surface's dominant defect. Both hold only if the profile file
  is the *sole* home for what it absorbs — the deletions are the load-bearing half of this item, not
  the addition. KEEL-B06's budget covers the file from the day it lands.
- **Status:** **shipped** 2026-09-13 (0.20.0); kit half 2026-08-12 (wave 2, 0.15.0).
  `src/keel/templates/pre-mortem-profiles.md` exists and is selected by the `Profile:` header; the
  DoR sheet's seven inline eval/experiment Part-B items moved into it in 0.15.0 and were
  **deleted** from Part B. The directive's own eval/experiment lenses — the baseline-expectation
  sentence, instrument defeatability, experimental-design validity, the measured-unit causal path
  and the four-probe table — are now deleted from `pre-mortem-prompt.md` too: **2,005 → 1,668
  words**, the second home gone. What replaced them is four lines of selector, not a pointer in a
  note: the always-on block reads the header's `Profile:` and loads the sheet it names, and
  `test_templates_valid` holds the profiles the spec template lists and the sheets that exist to
  set equality (it held A14's accepted set until A14 was retired on 2026-10-19), so a lens cannot
  be selected by memory and a sheet cannot go unreferenced. Waiting on KEEL-B09 was a misreading of CONTRIBUTING's own rule, recorded here because it cost two rounds: B09 gates
  *net-new* directive prose, and a deletion is the opposite of that.
- **Effort:** M · **Source:** `[triage Q7a]` `[review]`

### KEEL-B11 — A data-migration profile with a data-level gate

- **Cause / evidence:** the offline gates are strong for code and spec correctness and structurally
  blind to input-distribution defects; a unit-green suite reads as a gate and is not one
  (`2026-07-11-…-w7-corpus-v3`, `2026-07-11-…-mock-consumers`; maintainer-local, unpublished).
  `[research]` names domain-specific verification that emits evidence as the highest-leverage
  surviving practice, and dependency-ordered decomposition of migration work as one of the few
  things native fan-out explicitly does not do.
- **Change:** into KEEL-B10's file — characterize the real input distribution over the
  discriminating field before assuming a schema; name the heterogeneity axes and require a gate per
  axis; a pilot sample constructed to contain one instance per named axis; an exact reconciliation
  ledger for the write side and a cutover-discriminating check for the read side; state that a
  unit-green suite is explicitly not a data-level gate.
- **Status:** **shipped** 2026-08-29 (0.18.0), with residue Q7e (shipped in 0.21.0). The
  data-pipeline profile shipped in 0.18.0 as the characterization sheet and gate; the residue
  (heaviest downstream consumer suite and output-shape pins) shipped in 0.21.0 by Q7e.
- **Effort:** M · **Source:** `[triage Q7b]` `[research]`

### KEEL-B12 — A measurement profile that can return "no verdict"

- **Cause / evidence:** a measurement wave can pass every offline gate and still spend the paid run
  on degenerate arms (`2026-07-11-…-w8-probe-design`, `2026-07-24-experiment-rigor-build`;
  maintainer-local, unpublished).
- **Change:** into KEEL-B10's file — a bounded real pilot before the full paid run asserting every
  arm (baselines, controls, decoys) produces well-formed non-degenerate output, and a decision rule
  that reports "no verdict" when no arm discriminates rather than a false negative.
- **Status:** **shipped** 2026-10-07 (0.21.0, Q7c); the before-spend half 2026-08-12 (wave 2,
  0.15.0). Wave 2 gave `pre-mortem-profiles.md` the reviewer items that detect a degenerate design
  *before* the spend — feasibility-grounding first, a per-criterion baseline expectation with the
  ceiling/floor flag, and instrument defeatability. Wave 2's own kit-core ablation was the worked
  case for the other half — it stopped at stage 1 and had to report an instrument without power in
  prose, because no sheet gave that outcome a name. 0.21.0 shipped the two halves that change what
  happens **after** the spend: the measurement design sheet gains `Bounded real pilot` and
  `Decision rule — no verdict` fields, each with a matching reviewer item (a pilot ran every arm
  with well-formed, non-degenerate output before the paid run; the rule states the boundary that
  makes a result no verdict rather than a null). No residue.
- **Effort:** S · **Source:** `[triage Q7c]`

### KEEL-B13 — Widen the population clause from the author's cleanliness claim to the design's own domain

- **Cause / evidence:** the offline gates certify the design's stated path but never enumerate its
  domain — the real input population, the declared input types of a guarded entry point, and every
  enumerated mode the spec offers — so assumptions about the space the design operates over ride
  through certification honestly declared and uncontained. Four reports
  (`2026-07-11-…-w7-corpus-v3`, `2026-07-23-…-v113-spec-gate`, `2026-07-17-…-v112-premortem`,
  `2026-07-17-…-curve-freshness-regate`; maintainer-local, unpublished). Grounded:
  `pre-mortem-prompt.md:45` scopes the clause to "green on arrival / verified clean" claims.
- **Change:** one rewritten clause replaces the current narrower wording — input-population
  distribution over the discriminating field, declared input types of every guarded entry point, and
  every enumerated mode confirmed implementable under the design's own mechanism. No fourth probe.
- **Disagreement:** the triage treats the directive body as a live surface to widen; `[research]`
  and the audit treat it as unmeasured. This item survives that tension only because it *displaces*
  — it is net-neutral on body size. New directive text enters by displacement (KEEL-B09, closed).
- **Ordering:** after KEEL-B02 (single-file edit).
- **Status:** **landed** 2026-10-19 under `[Unreleased]`. The clause now names the three parts
  of the domain; it replaced the old wording word for word (directive 1,668/2,050, unchanged).
- **Effort:** S · **Source:** `[triage Q6a]`

### KEEL-B14 — DoR separates "needs a live environment" from "traceable but not yet traced", and check-ready finally reads the count

- **Cause / evidence:** ADR-0013 item 2's residual. The prompt emits `Unverified-offline: <N>` and
  nothing consumes it (`pre-mortem-prompt.md:106`), so an untraced-but-traceable assumption rides to
  certification indistinguishably from one that genuinely needs a runtime. One field round got
  within a single hop of tracing it (`2026-07-17-…-curve-freshness-regate`,
  `2026-07-11-…-mock-consumers`; maintainer-local, unpublished).
- **Change:** DoR states the distinction — only "needs a live environment" may ride open; "statically
  traceable but not yet traced" blocks until traced, which a read-only agent can do. Mechanical rung:
  check-ready reads the artifact's `Unverified-offline: N` and WARNs when N > 0 on a CERTIFIED
  verdict. Consumes a field that already ships.
- **Status:** **landed** 2026-10-19 under `[Unreleased]`. DoR Part B states the distinction as a
  checklist item (prose 949/950, displacing the Gate result paragraph's restatement of the pass
  rule), and W11 warns when a CERTIFIED pass's saved count is above 0. W11 is admitted by a
  pre-registered row in `docs/evidence.md`; the catalogue held 29 ids then (27 after A10 and A14
  were retired).
- **Effort:** M · **Source:** `[triage Q6b]`

### KEEL-B15 — The certification block records what was paid, not only what was owed

- **Cause / evidence:** the block records no condition boundary, no discharge line, no
  machine-readable base commit, and no recorded tool version — `spec-template.md:150-163` carries
  none of these fields, and B2 checks artifact existence, verdict token and `Spec-hash` currency
  only. Four reports (`2026-07-26-expdisc-wave2-detector`, `2026-07-17-…-curve-freshness-regate`,
  `2026-07-13-…-urn-fold`, `2026-07-11-…-v2`; maintainer-local, unpublished). This is also where the
  declined certifier-write-access proposal (**KEEL-B37**) is answered operator-side.
- **Change:** (a) each condition carries the boundary it binds to (a named PR, a freeze or publish
  commit) and the block carries a `Condition discharge` line per condition; a CONDITIONAL-CERTIFY
  with an undischarged condition WARNs — widening the shipped `conditions:` field rather than adding
  a mechanism; (b) a machine-readable `Base:` commit, with check-ready WARNing when it is no longer
  an ancestor of the branch under gate and when the recorded kit version disagrees with the serving
  manifest.
- **Status:** **shipped** 2026-10-07 (0.21.0), except the kit-version comparison in (b). (a) landed
  as Q5a, check W9: the full spec template's certification gains a `### Conditions` table
  (`| Gates | Condition | Status | Evidence |`), where Gates is the §N or commit a condition must
  clear before and Status and Evidence record its discharge, and `check-ready` warns once per row
  still open under a CONDITIONAL-CERTIFY, quoting it. (b) landed as Q5b, check W10: a
  `- **Base:**` SHA in the certification block, with a warning when it no longer resolves or is no
  longer an ancestor of HEAD. Residue: the recorded-versus-serving kit-version comparison was
  deliberately not built — the header `Kit:` stamp that W1 compares with the running gate already
  is that comparison, and W1 ignores a patch difference by design.
- **Effort:** M · **Source:** `[triage Q5a/b]`

### KEEL-B16 — The spec pin travels with the series it governs

- **Cause / evidence:** no pin travels, so a running series cannot cheaply prove which spec revision
  it is executing; one field round spent a session on provenance archaeology
  (`2026-07-11-…-v2`, `2026-07-13-…-urn-fold`; maintainer-local, unpublished). `[research]` names
  spec drift — the spec consulted at execution time and checked against implementation, or not — as
  the named failure mode of this whole category.
- **Change:** `keel spec-hash` plus the repo-relative spec path recorded in the series metadata, and
  a pre-launch resolve-and-match check before any paid run. The pin's *absence* is itself the flag.
- **Note:** consistent with the audit's position that keel should own only the traceability field
  and the tier vocabulary in the series skeleton (see **KEEL-B32**) — a pin is traceability, not
  engine economics.
- **Cross-review note:** the change has two halves and only the producing half is keel's. Emitting
  `keel spec-hash` and recording the repo-relative path lands in the series file, which keel owns.
  The consumer-side half — the pre-launch resolve-and-match check *before any paid run* — executes
  in the bound series orchestrator, which today has no field to carry the pin and no backlog row
  proposing one. Name that seam explicitly in this item, including what the orchestrator is expected
  to do on a mismatch (refuse, or warn and record), or the pin reaches the series file and stops
  there: written, never read, and at execution time indistinguishable from no pin at all. The
  "absence is itself the flag" clause above only holds if something is looking. This is also, so
  far, the only proposed join key between two of the suite's ledgers — the method's certification
  records on one side and the orchestrator's per-spawn run ledger on the other — which is a second
  reason to place the field deliberately with its reader named rather than as a side effect of the
  producing change.
- **Effort:** M · **Source:** `[triage Q5c]` `[research]` `[cross-review]`

### KEEL-B17 — Build `bind-check` as the entry-time reconciliation it was always for

- **Cause / evidence:** two independent inputs converge. The audit: a documented CLI command that
  always exits 2 is keel's own enforcement gap in miniature, deferred by ADR-0003 across thirteen
  releases while ADR-0016 §4 made the bindings sheet load-bearing on the read side without giving it
  a gate; the rule it would enforce ("a slot left unbound is a method-not-fully-applied warning") is
  prose that must always hold, which by keel's own escalation rule belongs in a machine. The triage
  supplies the motivating failure ADR-0003 recorded as missing: a project's bindings-recorded house
  format and kit stamp are never reconciled against the serving kit *before* authoring, including
  the no-stamp-at-all case `_kit_skew_warning` (`check_ready.py:214`) passes silently
  (`2026-07-26-expdisc-wave2-detector`, `2026-07-23-design-round-checkready-bindings-drift`;
  maintainer-local, unpublished).
- **Change:** parse the bindings table, violate on empty "This project" cells with a
  consciously-unbound escape marker (keel's own sheet names three unbound slots), and add the
  entry-time reconciliation: house format + kit stamp vs the serving kit, reported before authoring.
  Wire it into `apply-method`'s bindings-first entry step.
- **Status:** **partly shipped** 2026-08-28 (wave 4, 0.17.0). The bindings-table half is built and
  ADR-0018 records the un-deferral against ADR-0003's own condition, which two field failures now
  meet. Two calls the build made that the row did not anticipate: the binding column is resolved by
  HEADER rather than by position — a last-column rule read the shipped template's worked examples
  as bindings and would have failed the blank scaffold while passing the one real record — and the
  consciously-unbound escape is `not bound — <reason>`, which WARNs, with a bare `not bound`
  failing. The **entry-time reconciliation** half (house format + kit stamp vs the serving kit,
  reported before authoring, wired into `apply-method`'s entry step) is NOT built: `apply-method`
  was invoked once in 129 sessions, so wiring a check into it would put the mechanism where the
  telemetry says nobody looks. That half needs a CLI-reachable home first.
- **Effort:** M · **Source:** `[triage Q1b]` `[review]`

### KEEL-B18 — An ADR recording the template-coupling boundary

- **Cause / evidence:** two host-repo reports need a decision, not a patch: which DoR checks are
  format-agnostic (B1/B2, A12, anchors, acceptance) and which are template-coupled by design, and
  whether keel certifies a spec it did not scaffold (`2026-07-17-…-premortem-checkready-host-repo`,
  `2026-07-23-design-round-checkready-bindings-drift`; maintainer-local, unpublished).
- **Change:** `docs/adr/0017-*` recording the boundary, and recording the `--content-only` mode as
  declined with its reason (**KEEL-B38**) so the question does not return as a patch.
- **Effort:** S · **Source:** `[triage Q1c]`

### KEEL-B19 — A promotion states the family it covers, not the instance that motivated it

- **Cause / evidence:** a promotion is recorded against its motivating instance and nothing sweeps
  the artifacts already in that class, so a promoted check leaves live members of its own class
  undetected — including inside the artifact that motivated it. Three reports
  (`2026-07-11-…-corpus`, `2026-07-11-…-v2`, `2026-07-11-…-v3`; maintainer-local, unpublished).
  Grounded: step 1 already sweeps prior triage docs' open rows (0.13.0 §5); neither step mentions
  family or existing members. `[research]` names the reflection→triage→promoted-check cycle as the
  least-served part of this market and the most defensible thing keel has, which is the reason to
  keep it sharp.
- **Change:** rewrite step 4's existing destination sentence in `reflection-triage.md` so a
  promotion states its family and names and audits (or schedules) the existing artifacts already in
  that class. A rewrite, not an append.
- **Constraint:** the audit's one caution on this file — the plugin-branch handoff rule (emit a
  method-promotions doc whose H1 does not begin `# Triage —`) is subtle and load-bearing and must
  survive the rewrite intact.
- **Effort:** S · **Source:** `[triage Q8a]` `[review]`

---

### KEEL-B52 — Gate authoring: green certifies what the gate observes, and nothing says what it must observe

- **Cause / evidence:** a blind post-execution audit of seven series (68 findings, 3 BLOCKER,
  ~30 minutes, static-only) found that a wrong PR could have gone green, and that the causes were
  gate-**authoring** classes the method does not constrain: a red companion accepted as prose in
  four series (a reverted mutation that came back green, still cited as proof); no gate observing
  presence, so a pinned deliverable vanished entirely with both checks green; and the oracle being
  the product in four series (drift gates regenerating the corpus in place over the worktree, so
  any red self-heals on the second run). `2026-08-25-rrw3-gate-review` [HIGH ×4]; maintainer-local,
  unpublished. The uncomfortable half: the 12/15 first-attempt green rate was partly a symptom.
- **Change:** three doctrine sharpenings where the spec's acceptance criteria are authored — a red
  companion is a committed artifact the gate executes, never a NOTES transcript; a PR that adds to a
  counted set pins that set's inventory, so a vanished deliverable goes red; and a check never
  regenerates in place what it validates, with "observed baseline" distinguished from "verified
  invariant".
- **Ordering:** anything that lands in the directive is judged on its own evidence and enters by
  displacement (CONTRIBUTING, "Body budgets"). The spec-template's contract notes are at 499 of
  their 500-word cap, so the DoD is the affordable home and the displacement has to be named.
- **Status:** **partly shipped** 2026-08-28 (wave 4, 0.17.0). The four authoring rules landed in
  `definition-of-done.md`, which is where acceptance criteria are written and which is not a capped
  body. The blind post-execution audit that produced the evidence is still **KEEL-B58**, held for
  a second programme that runs the shape.
- **Effort:** M · **Source:** `[triage D7]`

### KEEL-B53 — The invocation trigger is prose that depends on memory at the moment memory is worst

- **Cause / evidence:** an entire phase with a clear blast radius — 6+ PRs, three repositories,
  shared contracts — was specified in four hand-written documents with no DoR and no pre-mortem,
  and nothing accused: not doctrine §6, whose trigger exists only as prose to be remembered, and not
  `method-bindings.md`, which lived in a fourth repository and is read by no mechanism at phase
  start. One of the four specs was later condemned whole by a rigour review; the spec that used the
  method survived its implementation without a red (`2026-08-26-serving-respec` [HIGH],
  `2026-08-27-serving-wave`; maintainer-local, unpublished). Extends `2026-06-05-review-panel#6`
  with new evidence: even with bindings written and maintained, the binding answers when asked and
  never fires.
- **Change:** something cheap that makes the binding active. The CLI-reachable form is a
  directory-scoped `keel check-ready` ("design documents here with no certification: N") a session
  can run at phase open or close — which is where the telemetry says a keel surface is actually
  reached. `check-ready` currently exits 2 on a directory.
- **Status:** **shipped** 2026-08-28 (wave 4, 0.17.0) as `keel survey <dir>`, and as its own
  verb rather than a `check-ready` mode: `check-ready` gates one spec and its 0/1/2 contract is
  pinned. The predicate is stated — a numbered-sections or PR-manifest heading — because a design
  directory also holds triage docs, ADR drafts, artifacts and registers.
- **Effort:** M · **Source:** `[triage D8]`

### KEEL-B54 — The executor is a binding, not a judgement the session makes at execution time

- **Cause / evidence:** routed in as the skills collection's `meta-requirements#3` [MED] — "the
  method prescribes the executor" — against `apply-method`'s conditional, which a session resolves
  by "the context is already loaded" so the harness-native path wins on presence. The cause is
  real and keel-owned. **The proposal as written is declined:** naming a specific orchestrator in
  the method layer is the portability leak ADR-0003 decided against ("the doctrine names roles;
  specific tools are reference bindings, bound per project"), and `apply-method` already states the
  boundary. The tool-specific half belongs to the orchestrator, which has the same finding in its
  own routing.
- **Change:** the keel-shaped form. The **series orchestration** slot in `method-bindings.md` is a
  binding like any other: a spec whose manifest carries two or more PRs and whose bindings leave
  that slot empty is a method-not-fully-applied state, and running without the bound executor is a
  recorded waiver rather than a silent default. The mechanical rung is `keel bind-check`, which is
  a documented stub exiting 2 (KEEL-B17) — the same unfilled machine this round's KEEL-B53 wants.
- **Ordering:** behind KEEL-B17. ADR-0003 defers `check_bindings` until a real failure demands it;
  this round supplies one, so the deferral's own condition is met and the un-deferral is now an
  ADR-recordable decision rather than speculative generality.
- **Status:** **partly shipped** 2026-08-28 (wave 4, 0.17.0). `keel bind-check` is built
  (ADR-0018 records the un-deferral against ADR-0003's own condition), so the series-orchestration
  slot is now a slot a machine reads, and an unbound one fails. What is NOT built is the coupling:
  nothing yet blocks a two-or-more-PR spec on that slot being empty. That is deliberate —
  `check-ready` has no way to find a project's bindings sheet and its exit contract is pinned — and
  it is the next decision on its own evidence.
- **Effort:** M · **Source:** `[triage D1]` `[routed: skills-collection meta-requirements#3]`

### KEEL-B55 — Cross-repo anchors are neither resolved nor verified, and multi-repo is the normal case

- **Cause / evidence:** two reports plus a third of the same family. A `../…/…:97` anchor is
  not verified at all, and both pre-mortems in that wave found line drift in the author's own
  cross-repo citations (`2026-08-25-wave-ab-specs` [MED], `2026-08-25-rrw3-range-spec §Misses`
  [LOW]); the vendored-twin mis-resolution 0.16.0 just closed is the same ambiguity read from the
  other end (`2026-08-28-spec13`). Carries the baseline's **Q4a** (a declared external-evidence
  form), which this evidence sharpens from "inexpressible" to "expressible and unchecked".
- **Change:** resolve `../` against sibling repositories when they exist on disk, WARN-only, in the
  same lenient direction as the basename expansion. Q4a's `ext:<alias>` grammar is the alternative
  and the two should be decided together, not stacked.
- **Status:** **shipped** 2026-08-28 (wave 4, 0.17.0), rewritten against what the code does. The
  premise was false: a `../sibling/path:line` anchor already resolved and verified its snippet. The
  real defect was the absent-sibling branch, where the basename search silently retargeted the
  citation to an unrelated in-repo twin with a WARN reading "unique today". Q4a's `ext:` grammar is
  not needed and is closed with it.
- **Effort:** M · **Source:** `[triage D11]` `[triage Q4a]`

## Later

### KEEL-B20 — An anchor grammar that can express a legitimately non-resolving referent

- **Cause / evidence:** a second repo's source, or coordinates that are pre-move by the spec's own
  design, cannot be written as anchors — so line-precision evidence is forced into prose or the gate
  reddens by construction (`2026-07-12-…-v4-cycle`, `2026-07-26-expdisc-wave2-detector`,
  `2026-07-11-…-mock-consumers`; maintainer-local, unpublished). Grounded: `_resolve_anchor`
  requires an in-tree file and no prefix vocabulary exists.
- **Change:** (a) one declared external-evidence form (e.g. `ext:<alias>/path:line`, alias declared
  in the certification's `Reviewed against:` block) that A-checks skip and a pre-mortem can still
  resolve; (b) state the DoR gate's one-shot lifetime plainly in the Part A preamble — a certified
  spec's anchors describe the tree at certification, and a spec whose first section relocates them
  stays truthful as instructions while DoD gates from PR01. The prose half displaces an unwritten
  assumption the field derived twice.
- **Status:** **shipped** 2026-10-07 (0.21.0), with (a) by a different route. (a) landed as E5b:
  instead of an `ext:<alias>` prefix, a spec lists each anchor that cannot resolve by design in an
  `Anchor waivers` table (`| Anchor | Reason |`), A6 drops its findings for each listed anchor, and
  a row with no reason fails A6. (b) landed as Q4b: the full Definition-of-Ready sheet states that a
  certified spec's anchors describe the tree at certification and that the DoD gates take over from
  PR01. Residue: the `ext:<alias>` grammar was not built (KEEL-B55 had already closed it as
  unneeded), so a waived anchor is skipped by A6, not resolved through a declared alias.
- **Effort:** M · **Source:** `[triage Q4a/b]`

### KEEL-B21 — Every manifest row runs the full gate list before its merge

- **Cause / evidence:** a series' intermediate states are gated by less than its tip: the spec's
  Gate commands list and the PR↔section manifest are separate sections with no stated relation, and
  the field read that as a per-branch choice (`2026-07-23-…-v113-spec-gate`,
  `2026-07-06-post-0110-field-triage`; maintainer-local, unpublished). Promoted on its second report.
- **Change:** one line where the manifest is defined — a per-branch subset is not a gate. Rides
  KEEL-B01's spec-template edit so the kit stamp bumps once.
- **Effort:** S · **Source:** `[triage Q11a]`

### KEEL-B22 — `keel fix-ledger`, and a fold protocol that ends where it should

- **Cause / evidence:** fold-round ledger upkeep is manual and re-paid every round — a post-ledger
  edit shifts anchors the author then recomputes by hand, and ledger-format defects surface as
  post-pass rework instead of at the gate that owns them (four reports: `2026-07-11-…-v3`,
  `2026-07-11-…-corpus`, `2026-07-11-…-mock-consumers`, `2026-07-17-…-curve-freshness-r6r7`;
  maintainer-local, unpublished). Cheap because the 0.12.0 §8 verified-snippet mechanism ships.
- **Change:** `keel fix-ledger <spec>` re-resolves each fold-ledger row's anchor by searching its
  recorded snippet, reporting (never guessing) rows without one; plus the fold protocol's terminal
  step — dry-run check-ready on the folded spec before the confirmatory pass.
- **Ordering / tension:** adding a command while two are advertised and dead is the defect
  KEEL-B05 exists to close. Land after KEEL-B17 and KEEL-B30, not before.
- **Effort:** M · **Source:** `[triage Q10a/b]` `[review]`

### KEEL-B23 — Stop pinning template needles to exact whitespace

- **Cause / evidence:** `tests/test_templates_valid.py` pins exact prose substrings with a raw
  `assert needle in text`, so any line re-wrap silently breaks a guard test; it bit during the
  0.13.0 release build (`2026-07-10-keel-0.13.0-self-build`; maintainer-local, unpublished) and two
  independent design verifiers flagged the class.
- **Change:** normalize whitespace on both sides of the needle comparison
  (`re.sub(r'\s+', ' ', …)`) — the drift guard already does this for clause identity. Removes the
  fragility rather than warning about it.
- **Status:** **shipped** 2026-10-07 (0.21.0, Q12a) as a test-only change, so the CHANGELOG carries
  no entry for it: `tests/test_templates_valid.py` compares each required-section needle through
  `_contains`, which collapses whitespace runs on both sides, and a test pins that a wrapped needle
  still matches. No residue: the file's remaining raw `in` assertions check file names and short
  code literals, not wrapped prose.
- **Effort:** S · **Source:** `[triage Q12a]`

### KEEL-B24 — Widen the review checklist's Tests item with the adequacy question

- **Cause / evidence:** the checklist asks whether tests exist, not whether they would fail if the
  load-bearing predicate were subtly wrong (`2026-07-11-…-w7-corpus-v3`; maintainer-local,
  unpublished).
- **Change:** rewrite the existing Tests item rather than adding a sibling. Rides the same file edit
  as **KEEL-B33**.
- **Status:** **shipped** 2026-10-07 (0.21.0, Q7d), on its own rather than with KEEL-B33's edit. The
  review checklist's Tests item keeps its first line and adds whether the test would fail if the
  load-bearing predicate were subtly wrong and, for a registry or allow-list, to derive the set
  from the spec and assert equality, not membership. A rewrite, not a sibling: the checklist still
  has ten items. No residue.
- **Effort:** S · **Source:** `[triage Q7d]`

### KEEL-B25 — Carried watch rows (no work until a second report)

- **Cause / evidence:** the triage carries these as watches, each grounded, none yet reinforced.
  Recorded so a second report promotes rather than re-derives.
- **Rows:** W1 transport-coupled deliverables (no non-protocol bytes on a shared protocol stream);
  W2 committed-representative-evidence provenance; W4 an A6 WARN on a claim-shaped anchor carrying
  no snippet; W6 a one-line DoR-subsumption verdict on design-only rounds; W7 invocation-recipe
  discoverability — if a second report hunts, surface the recipe in the failure path, not in more
  docs; W8 `spec-hash` scope versus the gate's own advice — `_status_currency_warning`
  (`check_ready.py:1007`) tells the author to update `Status:`, and doing so invalidates the
  certification the same run just verified, narrowest fix being to exclude the header `Status:` line
  from `spec_hash` (`check_ready.py:185`) exactly as the certification section already is; W9
  multi-round pre-mortem artifacts — state that only the newest round's `Spec-hash:` binds.
- **Change:** none yet on the remaining rows. Promote each on a second report.
- **W7 promoted** 2026-08-28 on its second report — an operator hunted for the module-form invocation recipe again, and it shipped as **KEEL-B48** in the artifact the consumer keeps, not in more plugin docs. W9 (only the newest round's `Spec-hash:` binds) gained a second report of a **different** form and is now **KEEL-B51**.
- **Status:** **W8 shipped** ahead of a second report — it was not a preference but a self-defeat:
  the warning's own instruction invalidated the certification the run had just verified, so the
  header `Status:` line left `spec_hash`. The recorded-hash migration it forces (a one-time W5
  wave across sibling repos) is named in `docs/cli-reference.md`, and the hash's scope is now
  pinned per gate minor, as W1's kit-skew semantics already were.
- **Effort:** S · **Source:** `[triage W1/W2/W4/W6/W7/W8/W9]`

### KEEL-B26 — Publish the ratio of author-loop runs to full-gate rejections

- **Cause / evidence:** `[research]` names this the sharpest question for the category — a gate with
  no rejections is either perfectly upstream-disciplined or vacuous. Partial evidence exists (a
  fresh stamp fails; the adversarial panel found and fixed under-enforcement; the post-0.12.0 field
  round recorded no vacuous gate) but all of it is maintainer-local or synthetic, and no public
  artifact shows a believed-ready spec being rejected.
- **Change:** answer it from KEEL-B07's ledger, split by `--structure-only` author-loop runs
  (expected to fail often and cheaply) versus full-gate runs on a spec submitted as ready. Publish
  the ratio in `docs/evidence.md`. It is the one number that strengthens the observational claim
  without reopening the comparative one ADR-0015 retired.
- **Ordering:** unblocked — KEEL-B07 shipped and `keel gate-health` already prints the split. What
  is missing is only the runs: ~20 real ones, which is a matter of using the gate, not building
  anything. Publishing the ratio before then would be publishing a number about this repo's own
  test suite.
- **Effort:** S · **Source:** `[review]` `[research]`

### KEEL-B27 — State the design contrast against the named alternatives, artifact by artifact

- **Cause / evidence:** `[research]` names the first question a reviewer asks — what does this do
  that the community-default spec framework does not, concretely, artifact by artifact — and records
  that no named framework in the category has published comparative ROI either. The audit's answer
  is already available and specific: those frameworks ship templates, checklists and analysis
  prompts; keel ships a binary that exits 1 on a malformed spec and refuses a certification whose
  saved artifact disagrees with the reviewed revision. Doctrine §1's table still frames the method
  against a generic agentic flow — the comparative posture ADR-0015 retired at the headline.
- **Change:** a short committed note (or a doctrine §1 rewrite) stating the contrast **as a design
  contrast, not a quality comparison**, and leading with `check-ready` + B2. Relabel or qualify the
  §1 table accordingly. Must not reopen the retired claim; `tests/test_claim_currency.py` is the
  guard that keeps that honest.
- **Effort:** S · **Source:** `[research]` `[review]`

### KEEL-B28 — Calibrate the `apply-method` trigger description

- **Cause / evidence:** `[research]` Gate 5 — over-broad descriptions pollute context, over-narrow
  ones never fire, and both are failures; the suite's explicit negative space is a genuine strength
  and it is testable. `apply-method` is the only routing surface keel owns, and its negative space
  ("Do NOT use for one-off scripts… below the coordination threshold") has never been measured.
- **Since then:** the description quoted here was replaced under ADR-0022. The new one is to be
  measured, before and after the change, on requests that name no method, in the release that ships it.
- **Change:** a trigger dataset with a sealed holdout, scored for recall on prompts that should
  route into the method and specificity on near-misses that should not. Small, and it is the one
  measurement that says whether the router works at all.
- **Cross-review note:** scope this to the specificity half and the negative space, or gate it on
  the skills collection's CRAF-B29 first. That row records the same shape already measured across at
  least five skills — high recall on the phrasings a description was written against, near-zero on
  held-out paraphrases — and concludes it is a dispatch-layer ceiling that per-skill description
  tuning does not close. Run as written, the recall half of this item would most likely reproduce
  that pattern and then attribute it to `apply-method`'s wording, buying a description rewrite that
  the collection has already argued cannot work. What CRAF-B29 does *not* cover, and what is
  genuinely keel's, is the specificity question: whether "do not use below the coordination
  threshold" actually keeps the router quiet on one-off scripts and single short artifacts. That
  half is worth measuring on its own and is cheaper than the full dataset.
- **Effort:** M · **Source:** `[research]` `[cross-review]`

### KEEL-B44 — Record the series skeleton's status as a registered model-tier mirror, in its own vocabulary

- **Cause / evidence:** `src/keel/templates/series-toml-skeleton.md` pins model-tier example strings
  and is a registered site in the operator's model-refresh table (maintainer-local, unpublished),
  walked whenever a model ships — but nothing in this repo says so: not the file, not a test, not
  this backlog. It is the only registered site in the
  suite whose own project carries no row for it: the eval harness has FATH-B16 (three undated
  hand-maintained mirrors, no tripwire, no test), the bound series orchestrator has CONV-B14 (four
  sites, no age tripwire), and the skills collection has CRAF-B13 (the walk binds to prose the tools
  cannot locate). Two things make the silence worse here than a missing row usually is. First, this
  file's tiers are deliberately **model-family names** (`haiku`, `sonnet`) rather than the
  orchestrator's abstract tier words — the skeleton says so under "Tier vocabulary" — so a refresh
  that greps for the sibling vocabulary passes over this file without a hit and reports clean.
  Second, **KEEL-B32** edits this exact file, so the next hand to touch it belongs to someone with
  no reason to know it is a mirror. `[cross-review]`
- **Change:** state the mirror status where the vocabulary is already explained — one line under
  "Tier vocabulary" naming the file as a walked mirror site and repeating that the family-name
  vocabulary is deliberate and is translated at the orchestrator binding
  (`method-bindings.md`), not here. Do **not** add a lineup table, a price row or a sync date: the
  skeleton carries examples, not a lineup, and giving it a lineup would add one more site to
  re-sync in exchange for nothing. If a tripwire is wanted, the cheap one is a template test
  asserting the `tier` values are family names and not API model ids — it fails the day someone
  pastes a lineup in, which is the actual failure mode, and it costs no maintenance between
  lineup changes.
- **Ordering:** land with or before **KEEL-B32**, which touches the same file.
- **Effort:** S · **Source:** `[cross-review]`
- **0.22.0 adds a second site.** `agents/pre-mortem-review.md` now carries `model: opus` in its
  front matter: a family alias for the strong tier, so a model release inside the Opus line needs
  no edit, while a change that moves the strong tier to another family does.
  `tests/test_premortem_agent.py` pins the value, so that edit is deliberate; adding the site to
  the operator's model-refresh table is the operator's step.

### KEEL-B45 — Received: a shared test module is where one-concern decomposition collides with itself

- **Cause / evidence:** routed here by the eval harness, whose own backlog closes the row as a
  wave-decomposition lesson rather than a surface of its own (FATH-B44, from a
  model-selection rollout recovery). Several one-concern PRs in one wave each appended a test class
  after the same anchor in a shared test module; every one of them was correct in isolation, and the
  second to merge conflicted. It was routed to the method tooling's decomposition guidance and no
  row was opened here, so the lesson is currently held only in the project that suffered it.
- **Why it is keel's:** the collision is produced by keel's own rule, not by a lapse from it.
  Doctrine §3 requires one concern per PR and `spec-template.md`'s manifest carries a "One concern?"
  column; obeying both while several sections' tests share a module puts every PR's diff at the same
  file offset. The guidance that avoids it is placement, not scope — stack the PRs, or append at
  end-of-file rather than after a shared anchor, when a wave's PRs touch one test module.
- **Change:** one clause at the Decompose row's existing "one concern per PR" text (doctrine §3), or
  in the manifest section of `spec-template.md` — one home, not both, per KEEL-B06's budget and
  KEEL-B32's one-authoritative-home rule. This is a candidate for **KEEL-B10**'s profile file if
  that lands first and the clause reads as lane-specific rather than general. If on inspection it is
  judged ambient — the kind of thing a competent decomposition produces unprompted, which is the
  test **KEEL-B33** applies to the templates — decline it here and record the decline, so the
  routing project gets an answer either way rather than silence.
- **Effort:** S · **Source:** `[cross-review]`

---

### KEEL-B56 — The spec's Context cites the consumer-facing guide of every library it consumes

- **Cause / evidence:** the corrective wave's recon read a library's SOURCE and never opened the
  consumer guide that shipped with it — a plugin installed the whole time, carrying a dedicated
  section on the exact serving-mode question the wave later got wrong and had corrected only by the
  owner asking (`2026-08-24-…-corrective-wave` [HIGH]; maintainer-local, unpublished). Source
  reading buries intent; the guide exists to carry it.
- **Change:** one clause where the spec's Context is authored: a consumed library that ships a
  consumer-facing guide has it read first and cited, and source recon verifies mechanism rather
  than substituting for it.
- **Ordering:** the spec template's contract notes are at 499 of 500 words, so this owes a
  displacement before it can land there; the Definition of Done is the alternative home.
- **Status:** **shipped** 2026-10-07 (0.21.0, D1e) in the spec template's Context section, as a
  plain instruction line rather than an italic contract note, so the notes stay at 499/500 and no
  displacement was owed. The core template does not carry the line. No residue.
- **Effort:** S · **Source:** `[triage D1]`

### KEEL-B57 — Round shapes have no vocabulary, so a converging series pays full price per round

- **Cause / evidence:** four LOW/MED reports naming three shapes the field invented and the method
  does not sanction: a **targeted re-gate** by the resumed reviewer, scoped to the last round's
  folds and their dependent counts, which caught a real prior-round residue at a fraction of a full
  round (`2026-08-23-calc-run-phase3`); a **round-2 policy** discriminating a fold that inserts
  verified constants (value-verification suffices) from one that adds mechanisms (round 2 warranted)
  — with both arms observed the same day (`2026-08-24-swap-report-pipe`); and a **pivot fold**, where
  a finding refutes the premise of a workaround and the fold adopts the avoided mechanism
  (`2026-08-24-swap-calc-wave2`). Plus one intake-README line: from round 3 on, a summarised round
  record is acceptable if the full text is retrievable and the deviation is stamped
  (`2026-08-23-calc-run-phase3`, on a ~150KB artifact trail).
- **Ordering:** the first three are directive or doctrine prose: each is judged on its own evidence,
  and what lands in the directive enters by displacement. The intake-README line is neither, and is
  the cheap half.
- **Effort:** S · **Source:** `[triage D9]`

### KEEL-B58 — The blind post-execution gate audit, offered as a closing phase

- **Cause / evidence:** the audit that produced KEEL-B52's evidence — one fresh reviewer per series
  given only spec, PR prompts, integrated diffs, the series file and its notes, never the session
  context, plus a cross-series synthesiser — returned 68 findings that seven rounds of the method's
  own self-reported reflection did not, for ~30 minutes of wall-clock and no execution
  (`2026-08-25-rrw3-gate-review#7`). keel's reflection loop is self-reported, and self-reports
  missed all 68.
- **Change:** the shape as an optional closing phase for multi-series programmes, with its six
  fixed per-PR questions. That report's Context block is already its specification.
- **Ordering:** a singleton, and an expensive one to prescribe. Held for a second programme that
  runs the shape and reports what it caught — the same bar every other singleton here carries.
- **Relationship to the Decompose gate (shipped 0.20.0).** Not superseded, and not the same check
  moved earlier: **the two read different artifacts at different boundaries, and neither can
  return the other's findings.** The Decompose gate reads the generated series *before* execution
  and asks whether this DAG will build what the spec says; B58 reads integrated diffs, gate results
  and notes *after* execution and asks whether the gates that went green certified anything. A
  defect the decompose gate prevents never reaches B58's inputs, and a gate authored to observe
  the wrong thing (KEEL-B52's class) is invisible to a reviewer reading prompts that have not run.
  What the decompose gate does settle is the sequencing argument: it is mandatory because it is
  cheap and preventive, while B58 stays optional and held, because an audit of work already merged
  buys its findings at the late end of the cost-of-defect curve.
- **Effort:** M · **Source:** `[triage D7]`

### KEEL-B59 — D1 to D3 do not name the fence that hides a review's fields

- **Cause / evidence:** a live `### Series review` heading with its four fields inside a fence fails
  D1 three times and D3 once, each naming a missing field. Only the message for a missing review says
  that fenced text is not read, so the author sees the fields in the file and is told they are absent.
- **Change:** those messages say that fenced text is not read.
- **Status:** open
- **Effort:** S · **Source:** an independent reading of keel#116

### KEEL-B60 — `decompose-check` passes a series review that is commented out or taken back

- **Cause / evidence:** `keel decompose-check` passes a `### Series review` written inside an HTML
  comment. It also reads only the first such subsection, so a later `### Series review — round 2`
  with `Series verdict:` NEEDS-REVISION does not take it back. Item D of the 2026-12-25 amendment
  closed the second gap for amendment reviews; here it is in a gate that blocks. A header
  declaration inside an HTML comment counts too: a commented `Kind: single-change` passes the gate
  with no review.
- **Change:** a commented-out review or declaration is no record, and a later review is the one
  read.
- **Status:** open
- **Effort:** S · **Source:** an independent reading of keel#116

### KEEL-B61 — Two gaps around the series review's file in the amendment rule

- **Cause / evidence:** the W5 line of `definition-of-ready.md` and of its core copy names both
  records that clear a hash mismatch, but not that an `Amendment artifact:` which is the series
  review's file clears nothing. And `Series artifact (round 2):` is not read as a `Series artifact:`,
  so the file it names still clears W5 and W7 when named as the amendment artifact.
- **Change:** the two W5 lines say the exclusion, within their word cap; the qualified label counts
  as a `Series artifact:` line.
- **Status:** open
- **Effort:** S · **Source:** an independent reading of keel#116

### KEEL-B62 — The mask does not follow every fence

- **Cause / evidence:** a fence on a line of its own indented four spaces or more is not seen, so a
  sample `Kind: single-change` in it still declares and `keel decompose-check` passes with no
  review; nor is one after a list marker followed by a tab and then a space. In both forms the
  closing line opens a fence only when it is indented three spaces or fewer, or by a tab; that fence
  can hide a second verdict too, and a real `Edits sections:` line below it is not read, so W5 names
  no section. A fence on a line of its own that is left unclosed inside a list item hides the rest
  of the file, not of the item: with `- **Verdict:** CERTIFIED`, a list item with an unclosed fence,
  then `- **Verdict:** NEEDS-REVISION`, `check-ready` passes. A closing line indented four spaces or
  more and at most three columns past the item's column, which Markdown accepts, does not close such
  a fence either. The mask also reads four forms otherwise than Markdown: a closing line indented by
  a tab closes a fence opened at the margin; a fence line inside an HTML comment opens one; so does
  a fence line indented by a tab outside any list, which Markdown reads as indented code; and so
  does a fence on the line of an ordered marker other than 1 right below a paragraph, which Markdown
  reads as the paragraph's text. A fence inside a block quote is not seen, so a `TODO` in it is
  read. And where a fence is left open, by any of these forms or by a missing closing line inside a
  list item, the next line that could close it does, even when it opens another fence, whose text is
  then read. What this costs `keel re-anchor` is KEEL-B64.
- **Change:** the mask reads these forms as Markdown does, starting with the list item's column for
  a fence on its own line.
- **Status:** open
- **Effort:** M · **Source:** an independent reading of keel#116

### KEEL-B63 — Some readers still take fenced text

- **Cause / evidence:** a fenced sample is read as live text by `survey` (a sample certification
  makes an uncertified spec read as certified), the requirements register (`check-ready` counts a
  fenced `RR-7` as declared and fails with A13), `bind-check` (a sample table is judged), the
  vocabulary block (a sample counts as the block, which `keel vocabulary --write` replaces, and a
  sample generated-file banner stops that write), `keel init`'s pointer (a sample line reads as
  already written) and `re-anchor --body` (anchors inside a fence are repaired). The readers of a
  saved pass (verdict, hash, unverified count, and `decompose-check`'s own) read raw on purpose,
  since a pass may be saved inside a fence.
- **Change:** those six read fenced text masked.
- **Status:** open
- **Effort:** M · **Source:** an independent reading of the keel#118 follow-up

### KEEL-B64 — `keel re-anchor` does not say what a fence made it skip

- **Cause / evidence:** without `--body`, a ledger row is skipped without a word when the mask hides
  it, because it reads some fence above the row as still open, or when the row follows, inside the
  ledger's section, a fenced sample with a heading of level 2 to 6 other than a fold ledger's. When
  nothing else is reported, the command exits 0 and says that every anchor with a snippet is on the
  line it cites, which is false if a skipped row had drifted. 0.27.1 repaired the first kind and
  skipped the second. With `--body`, a certified spec is still rewritten when the file's own text
  reads first a sample verdict that is not certifying and the masked text does not read the real one
  first: a fence hides the real one, or the mask does not see the sample's own fence, inside the
  certification section too. 0.27.1 did the same.
- **Change:** report each row the two readings disagree on as left alone, with the reason; refuse
  `--body` when any `Verdict:` line of any certification section, in either reading, is certifying.
  Tests: a sample above a hidden certification, a sample inside the certification section in a fence
  the mask does not see, the fence shapes above the certification, and the value that pads the last
  masked line, which no test holds.
- **Status:** open
- **Effort:** S · **Source:** the independent reading of keel#119

### KEEL-B65 — A design reader that joins its text with the ordinary request

- **Cause / evidence:** the ordinary request found some defects that the text of
  `agents/design-reader.md` missed. The request and the counts are in `docs/evidence.md`, "What the
  design reader finds and what it does not".
- **Change:** a reader that joins the two texts, or a run of both, as a new design with a measurement
  of its own, on designs that nobody has read.
- **Status:** open
- **Effort:** M · **Source:** the measurement of the reader (ADR-0022)

### KEEL-B66 — What a bad design page still gets past `keel check-design`

- **Cause / evidence:** a reader who tried to pass bad pages found these, and the check says nothing
  of them. A finding marked `folded` with the page as it was. An answer that says no, under `owner:
  answered`. An `Option` answer that names an option to refuse it, two answers to one question, and
  two questions in one cell with one answer. After the reading, a change to the steps, to the number
  that accepts the result, or to what an option loses. `Nothing in use changes.` under a row that
  says something goes, and `yes and no` in a cell that begins with `yes`. In a spec, a second page in
  the field `Design:`, and a field in a comment, which is read when it stands above the real one. A
  table that GitHub does not show as one, such as four headers over three cells of dashes. And a
  fence that nothing closes is reported as the headings it hides, "missing", though the writer sees
  them. A comment with a pipe in it, inside a cell, passes, and GitHub ends the cell at that pipe.
- **Change:** a warning for a `folded` of the latest reading when the hash is the one it was saved
  with; the answers printed after `owner: answered`; a second hash, of the whole page, that only
  warns; the two contradictions refused; every page of the field read, and its comments not; a header
  and its dashes held to one count of cells; and a message that names the line of the open fence.
- **Status:** **shipped** 2027-01-02 (unreleased), with two deviations from the change above. The two
  contradictions give a warning and are not refused, so that no page that passes stops passing. And
  the field `Design:` still names one page, the one that was read before: a second path in it, or a
  field in a comment, gives a warning.
- **Effort:** M · **Source:** a reader set to pass bad pages, after the check was built

### KEEL-B67 — An answer the owner gave is asked for again

- **Cause / evidence:** two causes. An `Option` answer of "A", for an option
  named "A. One command: …", is refused with a message that says to ask the owner which one it is.
  And an answer whose question was shortened in "Answers" does not count, and nothing says that the
  row matches no question of the page.
- **Change:** the message lists the names of the options and says to write the option as its first
  cell has it; and a warning names each answered row that answers no question of the page.
- **Status:** **shipped** 2027-01-02 (unreleased)
- **Effort:** S · **Source:** a reader of the check before 0.30.0

### KEEL-B68 — Three refusals of `check-design` and `save-reading` that do not say what differs

- **Cause / evidence:** a table whose header is in bold is reported as no table with that header. A
  label written as a heading, such as `### Values shipped`, is reported as a list that is missing.
  And a second clean reading with the same words as the first is refused as already saved, even when
  the page changed in between.
- **Change:** emphasis ignored in a header; the exact form of the label in the message; and the
  repeated text refused only when the hash of the page is the same.
- **Status:** **shipped** 2027-01-02 (unreleased)
- **Effort:** S · **Source:** a reader of the check before 0.30.0

### KEEL-B69 — The bindings sheet has no place for other sizes

- **Cause / evidence:** the doctrine (§6) and the `apply-method` skill tell a project that wants other
  sizes to say so in its bindings. `method-bindings.md` has no row for it, and `keel bind-check` says
  nothing of a section made up for it.
- **Change:** an optional row **Sizes** in both sheets, with one example, such as the full method from
  five pull requests.
- **Status:** **shipped** 2027-01-02 (unreleased)
- **Effort:** S · **Source:** a reader of the published texts before 0.30.0

## Retire / fold candidates

Features the audit sentenced. Each names its replacement; nothing is removed without one.

| ID | Claim | Replacement | Evidence | Effort | Source |
|---|---|---|---|---|---|
| KEEL-B29 · **shipped** 2026-08-11 | Delete `hooks/hooks.json` — it ships `{"hooks": {}}`, is absent from the plugin-reference entry-point table, and is not covered by the entry-point coverage test, while the doctrine names hooks as one of the two deterministic machines | Native hooks in `settings.json`; if a hook is wanted, the concrete candidate is a PostToolUse hook on Edit/Write to a bound spec path running `keel check-ready --structure-only` | Feature review; keel's own bindings sheet records it "not bound" | S | `[review]` |
| KEEL-B30 | Remove `keel budget-drift` — per-wave economic policy is the orchestrator's residual value, not the method layer's, and ADR-0003 records this gate was scaffolded with no cited motivating failure | The bound series orchestrator's per-phase budgets and economy readback, plus one pointer line in the series skeleton | Feature review; ADR-0003 thinness rule | S | `[review]` `[research]` |
| KEEL-B31 | Delete `scripts/external_review/` — a second bespoke multi-vendor client in a repo whose own ADR-0003 forbids engine-flavoured execution (it is gitignored for that reason), and it saves N independent reviews without comparing source provenance | The operator's existing multi-model research tool, which already does fan-out with an epistemic sidecar; keep the *practice* (a skipped enrichment panel is a recorded decision) in CONTRIBUTING | Feature review; visible drift between its README and its code | S | `[review]` `[research]` |
| KEEL-B32 · **partly shipped** 2026-10-08 (0.22.0 deleted `/keel-apply` and `/keel-premortem`, which removes two of the six sites the Replacement column lists; four stand) | Compress five prose sites to one-line pointers — the same text has four homes, and ADR-0016 §2 already decided the operator close is prescribed once with one-clause references everywhere else | The one authoritative home in each case: `docs/getting-started.md` and doctrine §3 for `apply-method`'s setup and subset-of-phases paragraphs; the kit README reduced to its slot→file and upgrade→file tables; doctrine sharpening 5 reduced to naming the axes with a pointer to `pre-mortem-prompt.md`; the series skeleton's `[budget]` block demoted to an orchestrator pointer | Feature review (it also found `/keel-premortem` restating ADR-0016's operator close, moot since 0.22.0 deleted the command) | M | `[review]` |
| KEEL-B33 · **partly shipped** 2026-08-12 (the two consumed files, in the cross-review's form: nothing cut, ordering and delegation made explicit; `adr-template.md` untouched and now *gained* the ADR-numbering trap relocated out of the spec-template, so its cut needs re-arguing against a fuller file) | Cut ambient content from three kit templates — generic review, linter policy and ADR structure are what a strong model and native review produce unprompted | `adr-template.md` → four headings plus the two non-ambient clauses (name the invariant explicitly; never edit an Accepted ADR); `review-checklist.md` → the method-specific and trap-derived items, with generic review explicitly delegated; `definition-of-done.md` → foreground the two non-inferable traps (a wrapped tool must have run to completion; every referenced artifact is `git ls-files`-tracked) and mark the generic block as the bind-your-commands stub it is | Feature review; `[research]` measures lint leakage at 62% and skill leakage at 35% of studied repos | M | `[review]` `[research]` |
| KEEL-B34 | Fold `docs/phases-reference.md` and `docs/concepts.md` into doctrine — eleven reference docs plus doctrine plus sixteen ADRs for four commands, one skill, one agent, eleven templates and seven CLI commands | Doctrine §3 as the only home for the phase table; doctrine §5–§6 for the three-scopes framing. The glossary is the counterexample and stays — without it a reader cannot parse the gate's own messages | Feature review | M | `[review]` |
| KEEL-B35 | Delete `tests/test_gate_contracts.py` once both stubs are resolved — it exists to keep "deferred" honest, and has nothing left to pin when nothing is deferred | The built `bind-check`'s own tests (KEEL-B17); the budget-drift arm goes with the command (KEEL-B30) | Feature review | S | `[review]` |
| KEEL-B36 · **shipped** 2026-08-11 | Clear the untracked `.remember/` directory from the checkout — a hand-rolled memory-bank surface (hook error logs, dated memory files, a today/done convention) that ships with nothing and is dead weight in the tree | Native persistent auto-memory | Operator observation; not a keel feature — housekeeping, do it when the enclosing tool is next reviewed | S | `[review]` `[research]` |

The pre-mortem agent body and its 34-marker drift guard are also sentenced; that work is
**KEEL-B02** in Now, because everything else touching the directive text is sequenced behind it.

### Cross-review notes on five of these rows

Added by the 2026-08-11 cross-project pass. None of them reverses a sentence above; each adds a
sequencing or scope constraint the row could not see from inside this repo. `[cross-review]`

- **KEEL-B30 and KEEL-B32 — the tier vocabulary stays; only the budget block goes.** Both rows
  touch the series skeleton and neither separates its two contents, so "per-wave economics belong
  to the orchestrator" reads as covering the tiers too. It does not. The `[budget]` block demotes
  to an orchestrator pointer; the tier vocabulary stays here, because it is the method's own
  family-name words rather than any one orchestrator's, and translating it is the binding's job
  (see **KEEL-B44**). Say that in both rows rather than leaving it to the reader.
- **KEEL-B30 and KEEL-B32 — do not land the skeleton edit inside the orchestrator's measurement
  window.** The bound series orchestrator has a live measurement counting whether per-PR
  governance overrides are used at all (CONV-B18), and a retirement of its per-model fan-out
  gated on that count coming back near zero (CONV-B33). Both readings assume keel keeps emitting a
  tier per PR. Editing the skeleton mid-window makes a near-zero reading a record of our own edit
  rather than of the feature's merit, and would retire machinery on an artifact of our own change.
  Sequence after
  the window closes, or tell the orchestrator's owner the window is contaminated — either is fine;
  doing neither is not.
- **KEEL-B31 — sequence the deletion behind the replacement's transport work, and name the CLI.**
  The named replacement does not currently complete over its primary transport. Six invocations
  aborted at the client's idle window while the same questions succeeded 3/3 via that tool's CLI,
  and two full runs lost their synthesis stage in the same week these briefs were written. Its own
  backlog carries the fixes — progress emitted over the channel so a long run is not silence
  (MANT-B01) and the retry backoff capped below the caller's idle budget (MANT-B02), the latter
  being what actually removes the guaranteed abort. Delete `scripts/external_review/` after those
  land, and name the CLI as the working invocation path in the CONTRIBUTING note that keeps the
  practice. Otherwise this row replaces a working bespoke client with one that aborts, and the
  practice it preserves becomes unrunnable at the moment it is written down.
- **KEEL-B32, KEEL-B33 and KEEL-B34 — the kit now has two external consumers by reference.** Two
  sibling projects are retiring their hand-copied method directories and pointing at this kit
  instead (FATH-B37, MANT-B48). That turns these three rows from internal tidying into an
  interface change, and two files need naming before they are cut. `review-checklist.md` is the
  planned pointer target for the eval harness's bank check-ready guidance, which is being moved
  from a local copy to a reference here — so KEEL-B33's cut of that file removes text a consumer
  is about to depend on. Keep the method-specific and trap-derived items intact, and make the
  delegation of generic review explicit in the file rather than silent, so a consumer arriving by
  pointer can see what was delegated and what was kept. `definition-of-done.md`'s concrete gate
  commands are the other: the research runner must move its own bindings into its `CONTRIBUTING.md`
  before its retirement lands, and its backlog already records that ordering as a precondition —
  KEEL-B33's "bind-your-commands stub" framing is what makes that move clean, so the two changes
  should be visible to each other. Neither is a reason to hold these rows. Both are a reason to
  land them with the consumers' sequencing cited, and to treat the kit files as having readers
  outside this repo from now on.

---

## Declined

Recorded with reasons so they are not relitigated. Effort is not estimated for declined items.

| ID | Proposal | Why declined | Source |
|---|---|---|---|
| KEEL-B37 | Grant the certifying reviewer write access to the certification block, so it is stamped by its owner instead of hand-copied by the caller | The agent is read-only by contract (`agents/pre-mortem-review.md:104` — recording the block is the caller's step), and that boundary is what makes B2's forgery cost meaningful. The real ambiguity the proposal names — a block recording what was owed but not what was paid — is answered operator-side by **KEEL-B15**'s discharge line | `[triage]` |
| KEEL-B38 | A `--content-only` mode certifying a spec keel did not scaffold | Grounded as contradicting a shipped contract rather than merely unbuilt. The question it raises is real and gets recorded as a boundary in **KEEL-B18**'s ADR, not patched into the gate | `[triage]` |
| KEEL-B39 | Promote project-specific residue from field rounds into the kit | Stays in the consuming project's own checklist — feedback flows up, house rules do not flow down. ADR-0003 consumer-agnosticism | `[triage]` |
| KEEL-B40 | A gate on the version the DoR skill pins | Commands already resolve through the serving bundle; the spec-side half is the shipped kit-skew WARN; the authoring-side residual is **KEEL-B17** | `[triage]` |
| KEEL-B41 | Turn observed environment and harness faults into keel gates — an application-control policy intermittently blocking a built wheel on Windows, a classifier degrading after a mid-session model switch, a platform outage forcing an agent through a wrapper, session-limit resets during an external review | Routed to the operator environment; keel's ledger stays method-correctness only. The documented module-form invocation already covers the Windows case, and the one keel-side residual (a retry-once hint in the CLI error) is not worth a gate. No orchestrator or engine faults were reported this round | `[triage]` |
| KEEL-B42 | Reopen the retired comparative claim by building a comparative evidence bank | ADR-0015 retired it as unmeasured and priced the reopening ($150–400 matrix, $20–40 pilot, maintainer-local, no date); `tests/test_claim_currency.py` pins the retirement. The affordable measurement that *is* authorable now is **KEEL-B09**, whose unit is one spec review rather than a governed wave. `[research]` notes the bar applies symmetrically — no named framework in this category has published comparative ROI either | `[review]` `[research]` |
| KEEL-B43 | Grow keel into the orchestration layer — adopt or re-implement a published orchestration spec inside this repo | Out of scope by ADR-0003: keel is the method, the bound engine is the runtime, and `[research]` finds the defensible design is a thin control plane over commodity harnesses. **KEEL-B30** removes the one place this layering already leaks | `[research]` |
