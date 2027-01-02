# Getting started

The first full loop with keel, end to end, with the exact commands. Vocabulary:
`docs/glossary.md`; the reasoning behind each step: `docs/doctrine.md`.

## 0. Install

See `docs/installation.md`. Everything below assumes `keel` on PATH — substitute
`python -P -m keel` or `uvx --from <repo> keel` per your setup.

## 1. Drop the kit into your project

```
keel init docs/method
```

Copies the template kit (the design page, spec/ADR templates, the DoR/DoD gate checklists, the
review checklist, reflection-triage, the series skeleton, method-bindings, the requirements
register, the pre-mortem prompt and its profiles, and the kit's own README — full per-file list:
`docs/templates-reference.md`). When the project root has an `AGENTS.md`, init also appends one line
to it naming the method and `docs/method/method-bindings.md` (`docs/cli-reference.md`). Then fill
`docs/method/method-bindings.md` — bind each slot (ADR home, spec format, gates, review checklist,
reflection sink) to a concrete mechanism in YOUR project. keel's own filled sheet is a worked
example: `docs/method-bindings.md`.

## 2. Write the design page and have it read

Copy `docs/method/design-page.md` to `docs/design/my-feature.md` and fill it: the comment at its top
says what each cell takes and where the page goes. Check it until only the reading is missing:

```
keel check-design docs/design/my-feature.md
```

Then have it read by a fresh reader, the bundled `design-reader` agent. In Claude Code:
`@agent-keel:design-reader docs/design/my-feature.md`, with the paths of the files the design
changes. Save its report before you touch the page (`<source>` as in step 6):

```
keel save-reading docs/design/my-feature.md <source>
```

Fold or refuse each finding in a row of "Reading", change the page, and check it again:

```
keel check-design docs/design/my-feature.md
```

If the check says that the page changed after its latest reading, have it read once more and save
that reading too.

`owner: yes` lists the questions that only the owner can answer: ask them, write the answers on the
page and check it again. At `owner: answered` or `owner: no` the design is settled, and the table of
sizes in `docs/doctrine.md` §6 says what comes next: the spec, for work in its last row, or the code.
What the check asserts: `docs/cli-reference.md`, "The design page".

## 3. Scaffold a spec

```
keel new-spec docs/design/my-feature-spec.md
```

Stamps `spec-template.md`. Fill its header field `Design:` with the path of the page of step 2. A
fresh stamp is deliberately not Ready: the placeholders fail A3 until replaced, and the
certification is empty until a reviewer signs.

## 4. The author loop (structure only)

```
keel check-ready docs/design/my-feature-spec.md --structure-only
```

Runs Part A (well-formedness: numbered sections, acceptance criteria, the PR↔section manifest,
anchor resolution…) and skips the certification check, so you can iterate the spec's shape without
the expected not-yet-certified failure. Fix what it names; re-run until `OK`.

## 5. The blind pre-mortem

Run the pre-mortem pass with a reviewer that did NOT author the spec — the bundled
`pre-mortem-review` agent (or any fresh context given `pre-mortem-prompt.md`). Name in the dispatch
the path that the pass will be saved to: the pass gives it on its first line, and step 6 refuses a
pass with another file name there. Size the arc by the
doctrine's round economy: two rounds for a BLOCKER-bearing / shared-contract / fresh-from-catalog
spec, one pass for a LOW-stakes reversible round. In Claude Code, dispatch it as a native subagent
— `@agent-keel:pre-mortem-review docs/design/my-feature-spec.md, save path docs/design/my-feature-spec.premortem.md`, or ask Claude to run the
pre-mortem on the spec. Steps 6 and 7 are the caller's protocol, and `definition-of-ready.md` Part B
is its reference.

## 6. Save the pass, then fold it

Save the pass's returned output verbatim before you touch the spec. The command writes the
`Spec-hash:` header, the hash of the text that the reviewer read, and refuses an existing file or
a pass whose first line names another file. `<source>` is the subagent transcript (`.jsonl`), a
file holding the returned message, or `-` for stdin:

```
keel save-premortem docs/design/my-feature-spec.md <source> --as docs/design/my-feature-spec.premortem.md
```

Then fold each finding's `smallest_fix` back into the spec (re-grounding it first — it is a
hypothesis), and record one `### Fold ledger` row per folded finding (`finding · target ·
path:line · confirmed` — optionally with a verified snippet). When the fold changed the body,
`keel check-ready` warns that the artifact was certified against an earlier revision: run another
pass on the folded spec, saved as `docs/design/my-feature-spec.premortem-r<N>.md`, or accept the
warning knowingly.

## 7. Certify and gate

Record the certification block (Reviewer, Verdict, `Post-fold coherence:`, the artifact reference;
an operator-accepted `CONDITIONAL-CERTIFY` needs an `Operator:`, and an Operator who applies the
conditions closes per the operator close, `definition-of-ready.md` Part B — the verdict stays
`CONDITIONAL-CERTIFY`), update the header `Status:`, then:

```
keel check-ready docs/design/my-feature-spec.md
```

`OK` (possibly with named WARNs) means the spec is Ready: decompose it (one PR per numbered
section, per the manifest) and implement — each PR cites its section, gates run after each. A
multi-PR series gets the SERIES pass first: the same subagent, in a separate dispatch, pointed
at the generated PR prompts, their DAG and their checks, with that save path named in the
dispatch, its output saved by
`keel save-premortem docs/design/my-feature-spec.md <source> --as docs/design/my-feature-spec.series-premortem.md`
and recorded under `### Series review`. The series' checks are run once on the base and that run is
saved as `docs/design/my-feature-spec.base-gate.md` and recorded as `- **Base gate run:**` in the
same block, then `keel decompose-check docs/design/my-feature-spec.md` before any PR runs.

## 8. Close the loop

After the wave, run the reflection triage (`reflection-triage.md`): sweep the sink's open rows,
cluster what the round taught, ground each candidate promotion against current source, and promote
the recurring traps into a checklist item, a gate, or a template change — so the next round starts
sharper than this one. A promotion you cannot apply in-context (you ran the method from the installed
plugin) rides a method-promotions handoff into the method's feedback intake, per the template's
landing rule — never left recorded only where the method cannot read it.
