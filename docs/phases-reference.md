# Phases reference

Each phase has an artifact, an entry gate (Ready), and an exit gate (Done).

| Phase | Artifact | Entry (Ready) | Exit (Done) |
|---|---|---|---|
| 1 Decide | Design page; a numbered ADR where the trade-offs are not obvious | The size of the work asks for a page (doctrine §6) | `keel check-design` passes and does not say `owner: yes`; an ADR is numbered, Accepted |
| 2 Specify | Spec w/ numbered sections + concept DAG | Relevant ADRs exist; scope bounded | **Definition-of-Ready** passes (`keel check-ready`) |
| 3 Decompose | Wave/PR DAG (`series.toml`) | Spec sections stable | Each PR cites one section; deps are a DAG; **the SERIES pass certifies the generated series** (`keel decompose-check`) |
| 4 Route & Budget | Per-PR score → tier; wave estimate | PR prompts precise enough to score | Each PR tiered; wave budget + drift gate set |
| 5 Implement | Branch/diff per PR | Prompt + spec section in hand; fresh context | Single-concern; no invariant violated |
| 6 Gate | Deterministic gate results | Implementation believes it is done | format/lint/type/test + guardrails pass (fail-closed) |
| 7 Review | Reviewer verdict vs checklist | Gates green | **Definition-of-Done** met; APPROVE or salvage closed |
| 8 Reflect | Reflection entries | PR merged | **reflection-triage**: recurring traps promoted |

keel gates: phase 1 → `keel check-design` (+ the `design-reader` agent's reading); phase 2 →
`keel check-ready` (+ the DESIGN pre-mortem pass); phase 3 → `keel decompose-check` (+ the SERIES
pass over the generated series); phase 4 → `keel budget-drift`; phase 8 → `reflection-triage.md` (`keel show reflection-triage`), which the `apply-method`
skill's Reflect step runs.
(`keel check-ready` is live as of 0.2.0; `keel budget-drift` is still a stub — deferred,
ADR-0003 — and the phase-8 loop is a template procedure, not a deterministic gate.)

In this reference "phase" means one of these eight; some older keel text uses it for a larger
stretch of work, a series or a stage of a program (`concepts.md`). A work round may run a named
subset of the eight, declared in the spec header's `Phases:` line; the unused phases are named as
skipped, not faked (doctrine §3). The "wave estimate" and "wave budget" of phase 4 are the
series' (one `[budget]` block per series file); there *wave* means a whole series (`glossary.md`,
*program / series / task; wave*).
