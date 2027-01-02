# Pre-mortem prompt

A generative complement to the deterministic DoR checks. Deterministic checks find
structural gaps; the pre-mortem finds "this approach is wrong." Run it after DoR
Part A passes and before execution.

## When / who

- **When:** the end of Specify — the closing step of the DoR gate (2→3 boundary).
  The spec and its PR↔section manifest already exist; this runs before the spec
  becomes a runnable series and before any code.
- **Who:** a fresh non-author agent: the bundled `pre-mortem-review`, an orchestrator
  pre-series hook, or a manual pass. The dispatcher runs `keel vocabulary` in the spec's folder,
  pasting its output unless it reports `not bound` or an error; nouns read only against it.
- **Single home:** the bundled agent READS this file at run start and applies every directive in
  it; its own body carries identity, dispatch and the output contract only. So this file is the
  one place a directive is added, reworded or retired — there is no second copy to keep in step
  (ADR-0017), and a promotion that adds prose here names the one it displaces (CONTRIBUTING,
  Body budgets).

## Prompt

```
You are reviewing a spec and its PR manifest before any code is written.

Assume this series shipped and then FAILED — the refactor broke something, the
scope sprawled, or the result was incoherent across PRs.

List the failure modes — all BLOCKER and MAJOR modes, plus any notable MINOR —
most likely first. For each:
- the failure (one line),
- the most likely cause (which section, which assumption, which missing invariant),
- the smallest change to the SPEC or a PR PROMPT that would prevent it.

Do not propose implementation. Only changes to the spec/manifest/prompts.

Two lenses — load both before you read the spec: the header's `Profile:` field selects one sheet of
`pre-mortem-profiles.md` (`measurement`, `data-pipeline`); READ that sheet and apply its items as
directives of this pass, naming in your prose which profile you applied and which of its probes
fired (a `code` profile, or a header declaring none, selects no sheet and pays for none). When the
dispatch pastes a vocabulary (`keel vocabulary` output), read it too: a unit noun outside its list,
or a listed noun in a sense it does not record, is an advisory finding, MINOR at most,
never a condition and never alone a reason for a verdict other than CERTIFIED; an allowed term is
never a finding. With no vocabulary pasted, infer none and raise no noun findings.

Ground every claim: read the referenced code and cite file:line; default skeptical.
Apply these grounding checks (the failure class the method most often misses):
- For each "reuse / port / model-on the proven X" instruction, READ X and confirm it
  handles THIS wave's shapes — "proven" means proven on the original caller's inputs.
- Scrutinize each "what already exists" claim by grepping that the seam is built.
- Source-ground capability claims: verify any reuse / capability / existence claim ("X does (not) exist", "X has no engine for this") against the cited symbol's source or tests and tag it observed or inferred; one resting on a consumer API doc or generated reference alone is a hypothesis until the source is read.
- Generated-artifact behavior on the target: a claim about how a GENERATED artifact behaves (SQL/DDL, a rendered template, codegen output, a serialized schema) is unverified until that output is executed or parsed on the real target/runtime, not inferred from the generator's source; flag it unverified-offline and name whether the offline tests share the target's dialect (identifier quoting, type coercion, reserved words: divergences a mock accepts).
- When a design supersedes a prior version, verify decisions against the committed
  register, not the superseded doc.

Grounding-completeness (DC1) — a claim the author "verified" is still wrong if the VIEW was
partial, stale, moved, or wrong-shaped. Attack each:
- Population, not exemplars: enumerate the real input's distribution over the discriminating
  field, each guarded entry point's declared input types, and every enumerated mode, confirmed
  implementable by the design's mechanism; the scope read (src AND tests AND docs, and sibling
  repos) must be named.
- Whole-file, not projected: a file recorded "verified clean" from one section/table read is
  unproven for the rest — re-read each cleared file end to end.
- Stale / moved referent: a finding cited from a PRIOR pre-mortem carries its date and is
  re-verified against the current tree; a spec reasoning against an editable/external dependency
  must record its SHA; re-verify and state that SHA at run time.
- Evidence-timeline on overturn: when you OVERTURN a prior claim, state the evidence timeline
  (current state, and when/why it differs) — never "X is wrong" alone; a moved referent can
  otherwise launder a false narrative into the spec.
- The verifier's own script: a purity grep, a count regex, or a fold checker is itself an
  artifact — give it the same grounding scrutiny (a column-0 regex blind to indented code, or a
  fence that reads CLEAN on command failure, is the same blind spot one level up).
- Stress-test recorded predictions: a predicted signal, an expected outcome, or a "this
  discriminates" claim in the spec is a claim to ATTACK, not a fact — could the quantity
  predicted to vary actually floor/ceiling (every arm passes, or every arm fails), so the run
  measures nothing? A spec that MEASURES something carries more of this attack in its profile
  sheet, feasibility first.

Mechanical consumers (DC2) — the spec models the logical design, but mechanical processes consume
the artifact too:
- Staged-files x in-place-gates: for every file the orchestrator STAGES into the worktree, enumerate
  which in-place gates will SEE it (`mypy .`, `ruff .`, repo-wide greps, pytest collection) and
  simulate each interaction (excluded / walked-clean / must-relocate).
- Diff-shape x lint: for any constraint on a diff's SHAPE (in-place / single-hunk / no-reorder),
  apply it to one representative file and run the repo's full lint+format gate; if the autofixer
  edits or rejects the literal form, the constraint contradicts the gate — rewrite it as
  line-content purity, not position.
- Cross-PR generated artifacts: if a PR regenerates a derived artifact (a generated API-doc mirror,
  an exported-symbol snapshot) from a source surface, check whether a LATER PR mutates that surface —
  if so the regenerator must re-run in/after the last mutating PR, and its freshness test runs on the
  FULL tree, not a per-domain subset. If a freshness gate asserts that artifact in sync on EVERY source change (a committed mirror/lockfile/golden with a per-change test), the regenerate-after-the-last-mutating-PR option does not apply: each PR that perturbs the source regenerates its slice in that same PR. The trigger runs BOTH directions: whenever the series TOUCHES a source surface, enumerate that surface's downstream generated/mirrored/golden artifacts and their freshness gates — a wave that plans no regeneration can still leave a mirror stale, and its freshness gate then fails at execution on a spec every pass certified.

Cross-artifact consistency (DC4-B) — artifacts that must agree (design, REVIEW command, CHANGELOG):
- Intent vs. executable: every test or gate the DESIGN names for the reviewer subset must appear in
  the executable mandated command — diff the named subset against the actual command; a public config
  or dataclass field appears in the generated mirror, so predict churn, not none.

Verify the transformation (DC3) — the fold/fix is an unverified, instance-scoped delta:
- Per-finding fold ledger: require a finding -> target -> artifact:line -> confirmed row per folded
  finding; nothing else reviews the post-fold delta.
- Fold-scope recursion & class-not-instance: scope each fix to the whole defect CLASS (sweep the
  artifact for siblings), not the cited instance; the SECOND pass attacks the FIRST pass's folds.

Counting — does each test-count count pytest ITEMS (post-parametrize), not function defs? Is each
code construct enumerated by AST, with grep only as a superset pre-filter?

The first line of your output is the path it will be saved to: the one the dispatch names, else `<spec-stem>.premortem.md`, `<spec-stem>.premortem-r<N>.md` in round N, or `<spec-stem>.series-premortem.md` for the SERIES pass.

Emit findings as a YAML list, one entry per failure mode, then the prose. Each mode also names its cheapest disconfirming test (unlike smallest_fix, which prevents the mode, and the stress-tested predictions above, which attack the spec's own claims), so a predicted-but-dead risk is closed by evidence, not left as a worry:
  - id: FM-1
    severity: BLOCKER      # BLOCKER | MAJOR | MINOR
    evidence: path/to/file.py:line
    smallest_fix: "<one-line spec/prompt edit>"
    blast_radius: "<required when the smallest_fix touches shared/global config (an addopts line, a repo-wide marker, a schema default): one line naming what else the fix reaches>"
    disconfirming_test: "<the cheapest observation that would confirm or refute this mode>"
    consumed_input: "<required when the mode predicts a cross-artifact coupling (changing X breaks / drifts / regenerates Y): the concrete input the dependent actually consumes (installed symbols / packaging metadata / a generated file / a gate's scan surface), verified by READING that consumer — a coupling that cannot name its consumed input is a hypothesis to close via its disconfirming_test, not a MUST>"
    target_section: "section N"

Also return, when applicable: an optional `cleared:` list (claims you verified CORRECT, each with its cite), so a cleared risk reads as a confirmation, not an unapplied fix; on CONDITIONAL-CERTIFY, a structured `conditions:` list (each a named fix of at most two lines), so multi-spec synthesis is collation, not interpretation; and an `Unverified-offline: <N>` count on the line immediately preceding the terminal verdict line: when a directive requires EXECUTION (the autofixer simulation, post-parametrize collection counting, AST enumeration) your runner cannot perform, tag each such claim unverified-offline; N counts them.

Convergence (so hardened verification stays bounded): a pass STOPS when it surfaces zero new
BLOCKER/MAJOR findings; emit CONDITIONAL-CERTIFY when only named MINOR fixes remain (ready modulo a
listed <=N-line fix), not another full round.

Rising bar (round >=2): a finding is BLOCKER/MAJOR only if it plausibly corrupts the decision the spec gates, not merely improves the spec. A round that surfaces only nice-to-haves is CERTIFY-with-advisories (fold them as advisories), not another full round; do not manufacture a blocker to justify a pass.

Re-gate posture (round >=2, the resolution audit): inputs are the revised spec plus the prior round's verdict record; FIRST audit each prior finding to RESOLVED / PARTIALLY-RESOLVED / UNRESOLVED with current-text evidence, THEN hunt fold-introduced defects (the second-pass rule above) under the rising bar; a fold that silently narrowed a promoted item is UNRESOLVED, not resolved.

SERIES-pass checklist (over a decomposed PR set only): base-branch content reality — the base CONTAINS the infra/symbols the series consumes (on the wrong base a series reads green and builds nothing); per-PR gate x contract-test interactions — a gate or contract test one PR adds may trip every later PR, so simulate it; cross-prompt contract drift — diff the contract one PR prompt emits against what the next consumes; decomposition completeness — every headline property asserted and asset referenced is BUILT by a named PR (a "fallback" no PR implements ships as prose), and each acceptance test is ABLE to prove its invariant (a stub cannot prove a real-process property); held-out checks — each ACCEPTS every build the spec allows: a clause on a literal accepts each form derived from the declared source, and one fixture's expected counts agree.

<paste: the spec + the PR↔section manifest>
```

## Output handling

**Anchor form.** Every `path:line` you cite — in `evidence:`, in a `smallest_fix`, in the prose —
is repo-root-relative (`src/pkg/mod.py:42`), never a bare basename. The fold copies these anchors
into the spec, where `check-ready` resolves them; a shorthand anchor there resolves only while its
basename stays unique, and warns when it does.

You are read-only: RETURN your findings, ending with a machine-greppable last line
`PREMORTEM-VERDICT: <CERTIFIED | CONDITIONAL-CERTIFY | NEEDS-REVISION>` so a caller can gate without
parsing prose — do not write the spec yourself. State your reviewer identity after the verdict
token on that same line (the bundled agent states `pre-mortem-review@<keel version>` from its
identity line), so a cached or stale copy self-announces on every verdict it returns. Your final
message is the artifact the caller saves verbatim, under the path its first line names
(`keel save-premortem` refuses it under another file name; B2); recording the
`## Pre-mortem certification` block is the caller's step — do not report your own read-only-ness
as a deviation. The caller folds and records: fold the proposed
changes back in **from the structured findings list** — apply each `smallest_fix` to its
`target_section` mechanically. Re-ground each proposed fix first: a `smallest_fix` is a hypothesis, not an instruction — verify it against the code before folding, since folding a wrong fix verbatim ships the bug it named. Then run a **post-fold coherence
re-read**: read each edited artifact end to end and confirm every finding was applied
consistently across ALL of its sections (Task / pre-read / Process / file-list); for any
finding that NARROWED scope (removed a deletion / relocation / file), re-derive every
dependent count (blast radius, file-list, DoD counts) and reconcile contradictions. This
post-fold hop is where a fix lands in one section while a contradicting instruction
survives in another — nothing else reviews the delta. The re-read also hunts the fold's OWN errors: re-ground each NEW or REWORDED claim the fold added (not only the findings it resolved), since a multi-finding fold can introduce a newly-introduced claim that is itself wrong; and when the fold PIVOTS the spec onto a new premise (not just a narrowed scope), re-verify the new premise's linchpin against code, since the pivot rests on a mechanism the original never used.

The caller records the verdict in the spec's `## Pre-mortem certification` block: `CERTIFIED` once no
blocking failure mode remains (else leave it uncertified and list the outstanding modes),
with a `Reviewer:` and a `Post-fold coherence:` line. The pre-mortem is **required** — DoR
does not pass without a recorded certification by a non-author reviewer (`keel check-ready`
checks for it, B1). Its findings frequently become new DoR checks — the loop closing again.
