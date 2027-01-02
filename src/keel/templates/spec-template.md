# Spec — <feature/refactor name>

- **Date:** YYYY-MM-DD
- **Status:** draft | ready (DoR passed) | in progress | done
- **Kit:** 0.31.0
- **Kind:** series
- **Profile:** code
- **Audience:** <who/what reads this>
- **Requirements:** none | <path to the register, e.g. docs/requirements/orders.md>
- **Design:** none | <path to the design page, e.g. docs/design/orders.md>
- **Output artifact(s):** <paths>

*`Kind:` and `Profile:` are resolved, not menus. `Kind:` is decomposition shape — `series`, or
`single-change` for a spec with nothing to decompose (doctrine §3 states what each relaxes).
`Profile:` is subject — `code`, `data-pipeline` or `measurement` — and selects the sheet in
`pre-mortem-profiles.md` to paste in; `code` pays for neither. `Kit:` is the
kit this spec was scaffolded from; keep it, and W1 warns on skew and on its absence.*

## Context

Why this work, and what it builds on (link the relevant ADRs).
A premise another section depends on cites a measurement or a `path:line`, or is marked "unmeasured"
with the section that will test it. A criterion that quotes another program's output cites a record of
it in the same configuration, or states the fact instead.

Each consumed library with a consumer-facing guide: link it here; source reading verifies the mechanism, not replaces it.

## Goal

One or two sentences: what this delivers.

## Gate commands

The exact commands that gate this work, named precisely (scope and excludes included) so
prompts and reviewers don't guess: e.g. `ruff check .`, `uv run pytest`, and the project's
type-check invocation. State *which* command, not "the linter".

## Non-goals

What this explicitly does NOT cover. Bounds scope so workers can't sprawl.

## Invariants touched

List every architectural invariant this work could affect (boundaries, locks,
immutability, schema contracts...). Each must already have an ADR; if not, write
the ADR first. *Naming these is a DoR requirement.*

## Enforcement status

| Invariant | Status | Gate/mechanism |
|---|---|---|
| <invariant key> | enforced \| review-only \| planned \| absent | <the gate, when enforced> |

## Concept → module map

| Concept introduced/changed | Module / file it lives in |
|---|---|
| <concept> | `path/to/module` |

*Every concept maps to a home; one with no module is a DoR failure. Mark a new path
"(to be created)" and name it — full path, or bare basename when unique — in the body of the
§ that creates it (A5).*

## Numbered sections

Each numbered section is a unit of work a single PR can cite. Keep them small and
single-concern.

### §1 <title>
What changes. **Acceptance criterion:** <the observable condition that means §1 is
done>.

### §2 <title>
What changes. **Acceptance criterion:** <...>.

*(Add sections as needed. Every section needs an acceptance criterion — this is
both a DoR check and each PR's exit gate.)*

*Ground factual claims with `path:line` anchors, repo-root-relative (`src/pkg/mod.py:NN`). The
backticked token right after an anchor IS its snippet: A6 requires an exact substring of that line,
so never backtick prose or an elision there. A bare anchor verifies the address; a claim-supporting
anchor carries its snippet, so the gate verifies the evidence, not just the address.*

*Reuse notation: pin a target as `**Model-on:** <backticked path>` or
`**Reuse:** <backticked path::symbol>`; A9 resolves the path, and the symbol when given.*

*Anchor ranges: a multi-line citation is `` `path:lo-hi` ``; A11 resolves the file and the `hi`
line, and for a `.py`/`.pyi` anchor flags a range that opens a bracket it never closes. Quote a
literal complete or not at all.*

*Gate-adversarial examples: when the spec must QUOTE something the gate scans for — a literal
`Verdict:` line, a to-do token, an example `### heading` — fence it. Fenced content is masked before
every check; unfenced, it false-fails A3 or shadows the certification.*

## Anchor waivers

Only for an anchor that cannot resolve by design: its file is in a repository this gate cannot
read, or a section of this spec moves the line it cites. A6 does not fail an anchor listed here
by its exact `path:line` text, and a row that names no reason fails. On a certified spec, add the table
as `### Anchor waivers` inside the `## Amendments` section instead (its form is at the end of the
certification section), so the certified body does not change and W7 reports the addition.

| Anchor | Reason |
|---|---|

## Requirements ledger

Only when the header names a register. One row per entry in it, so an order this spec neither
satisfies, defers, nor rules out cannot go missing quietly. The register template
(`requirements-register.md`) is the one home for what belongs in it and why.

| Order | Verbatim | Disposition |
|---|---|---|
| RR-01 | "<the owner's exact words>" | §1 |
| RR-02 | "<…>" | DEFERRED — <what reopens it> |
| RR-03 | "<…>" | OUT-OF-SCOPE |
| RR-04 | "<…>" | DEVIATED — ratified by <operator>: <what they said> |

DEVIATED is the one disposition the session writing this spec cannot grant itself; without a
named ratification the gate fails (A13).

## PR ↔ section manifest

| PR | Implements section | One concern? |
|---|---|---|
| PR01 | §1 | yes |
| PR02 | §2 | yes |

*Every section must be covered by exactly one PR, and every PR must cite exactly
one section. A many-to-one or uncovered section is a DoR failure.*

Optional columns: `Repo` (the repository a PR lands in) and `Wave` (the batch it ships with; the
gate does not read it). With a `Repo` column, a section that spans repositories takes one row per
repository, and the same section twice in one repository still fails.

## Close-out acts

The acts that close the series or release, such as a merge, a tag, a publish or a reinstall, one
row each. Execution is `agent` or `owner`: who can run the act where the series runs. Step is the
manifest PR whose session runs it, or `operator`, the final operator step, whose row names in prose
the commit it ran at. Precondition names what must hold first, saying what only the owner can
satisfy, or `none`. An owner act belongs to the `operator` step: W13 warns on an `owner` row whose
Step is a PR of the manifest, since an agent's session runs that step.

| Act | Execution | Step | Precondition |
|---|---|---|---|

## Definition of Done (this spec)

Concrete, checkable conditions for the whole spec (beyond per-section criteria).

- Generated / mirrored / snapshot artifacts downstream of touched surfaces
  (consumer-reference mirrors, golden fixtures, lockfiles), each with its freshness gate —
  or the word "none": <enumerate them here; the pre-mortem challenges this declaration>
- The `definition-of-done.md` conditions for this project, including release notes in wave.

## Pre-mortem certification

*The externalized correctness pass (`pre-mortem-prompt.md`), certified by a reviewer who did NOT
author this spec; the gate does not pass until the verdict is `CERTIFIED` (ADR-0002), so a
freshly-scaffolded spec is correctly not Ready. Save each pass's output to
`<spec-stem>.premortem.md` (round 1) or `<spec-stem>.premortem-r<N>.md` (round N), with its `Spec-hash:`, by `keel save-premortem`, and name it below: B2 then
verifies existence, verdict agreement and hash currency. That raises the cost of forging a
certification; it does not prove the pass was blind. Where the project's documents may name
no other tool, save the spec and its passes where "Place:" in `design-page.md` says.*

- **Reviewer:**
- **Verdict:** not yet certified
- **Verdict source:** <blind-round | operator-close | operator-stop | oracle-accepted: <oracle> | waived: <argument> — how the verdict was reached; recorded and echoed in B1's messages, never judged>
- **State reviewed:** <optional, one per round: as-design | as-built at <commit>>
- **Base:** <the commit the pass reviewed, as a SHA; W10 warns when HEAD's history no longer contains it>
- **Operator:** <required only when the Verdict is CONDITIONAL-CERTIFY — the named owner who accepts "ready modulo a named fix"; check-ready then passes with a WARN (B1). If the Operator applies the conditions, the verdict stays CONDITIONAL-CERTIFY with a discharge note — the operator close, definition-of-ready.md Part B>
- **Certification artifact:** <the saved pass output's path: round 1 is `<stem>.premortem.md`, round N is `<stem>.premortem-r<N>.md`. The field leads with the LATEST round's file, because `check-ready` reads the LEADING path token and ignores what follows, so earlier rounds belong after it>
- **Date:**
- **Reviewed against:** <external dependency SHAs/versions reasoned against, if any>
- **Post-fold coherence:**
- **Failure modes considered & folded in:**

### Fold ledger

*Required when the certification claims a non-trivial fold (R1); a clean certify dozes. The FIRST
table: one row per finding, naming its `§N`, if any. The `artifact:line` (or
`artifact:lo-hi`) cell is held current: A12 resolves it onto a non-blank line (pointing into this
spec, inside that `§N`, heading included), verifies a backticked snippet after it, and wants a `.py`
range's brackets closed. Confirmed and Sibling sweep are fold-time records, not held current.*

A row whose fold adds a new test instrument opens its Confirmed cell with `new-instrument:`, then
the backticked command that read the finding's `consumed_input` chain, then what it printed. A12
fails the row when a bare word follows the marker.

The Sibling sweep cell holds the command run over the changed fact's other statements and the lines
it changed, or `none`. A12 fails the row when the cell is empty.

| Finding | Target section | artifact:line | Confirmed | Sibling sweep |
|---|---|---|---|---|

### Conditions

Only under a CONDITIONAL-CERTIFY, one row per condition the verdict names. Gates is the §N or
commit the condition must clear before; Status is `open`, `met` or `waived`; Evidence is what
discharged it. W9 warns on each row not `met` or `waived`.

| Gates | Condition | Status | Evidence |
|---|---|---|---|

### Series review

The series is read in a dispatch of its own. One pass that does both the DESIGN and the SERIES
pass counts as the DESIGN pass only, and `keel decompose-check` D1 fails when `Series artifact:`
and `Certification artifact:` name the same file.

Before the SERIES pass, run the series' blocking checks once on the base (`convoy_gate`, or the
project's gate commands run there) and save the run beside the spec as a repo-relative file, for
example `<spec-stem>.base-gate.md`, a copy of the gate's output; never an absolute path outside the
repository. It gives each check's name, exit code and reason; a usage error or a missing command is
a finding; each check of new behaviour is shown red on the base. `keel decompose-check` D3 checks
that the named file exists.

- **Series reviewer:**
- **Series verdict:** not yet reviewed
- **Series artifact:**
- **Base gate run:**

### Amendment review — <date>, round <N>

- **Amendment reviewer:**
- **Amendment verdict:** not yet reviewed
- **State reviewed:** <optional: as-design | as-built at <commit>>
- **Amendment artifact:** <the saved amendment pass output's path>
- **Edits sections:** <section numbers edited after the pass, if any; the latest dated subsection supersedes earlier ones>

### Amendments

A change made after the certification goes in a section of its own, right after this one. Copy the
block below out of its fence when the first amendment is written, not before: a `## Amendments` section
the certifying reviewer already read is certified content, and a later addition to it reads as W5,
not W7.

The gate parses three things. The heading is exactly `## Amendment` or `## Amendments`. The
`Edits sections:` line lists the numbered certified sections the amendment edits, each as `§N`,
or `none`; an unnumbered one it edits is named in the amendment's text. Every `§N` on that line
counts, so it carries no other, and a bare number declares nothing. And
`### Amendment review` above takes free text after its name, the latest one superseding the earlier.
An amendment's own heading does not begin with `§N`, which the gate would read as that section. An
amendment moves `keel spec-hash`; who approves which kind of change is the project's rule.

```markdown
## Amendments

### Amendment <n> — <date>

- **Edits sections:** <each edited section as §N, or none>
- **Evidence:** <the run, report or line that motivates it>
- **Written:** <before or after that evidence>

<what changes, with its acceptance criterion.>
```

---
*Most Definition-of-Ready checks pass by construction here — numbered sections, per-section
criteria, the concept→module map, the manifest. The one that cannot is the pre-mortem
certification: a non-author reviewer must sign it, which is the point (ADR-0002).*
