---
name: apply-method
description: Designs a change before anyone specifies or builds it, and runs the keel method on it. Starts with a one-page design that a fresh reader attacks; for two or more pull requests, goes on to the spec, its pre-mortem and the gates. Use when a request leaves a choice open ("how should this work", "I want it to", "let's build", "is there a better way to"), changes what someone sees or uses today, moves or removes a part, or needs more than one pull request, whether or not anyone names a method; and when a design is approved and its next step is due. Also for "apply my method", setting it up in a repository, wiring the quality gates, checking if a spec is ready, running a governed series, or closing its reflection loop. Not for a question, a fix whose answer is already known, a throwaway script, or a task whose brief or spec already settles the design. The conversation that turns a vague idea into a design belongs to a brainstorming skill (e.g. humblepowers), which this one calls when the purpose is not settled.
---

# Apply the method

This skill ships with keel 0.31.0. Doctrine: `${CLAUDE_PLUGIN_ROOT}/docs/doctrine.md`. Templates:
`${CLAUDE_PLUGIN_ROOT}/src/keel/templates/`. Those paths are the plugin's; files you create live in the
project. Use a `keel` on PATH only when `keel --version` is this skill's version; otherwise say so, and
run `uvx --from ${CLAUDE_PLUGIN_ROOT} keel` instead.

## How much of the method

A **Sizes** row in the project's `method-bindings.md` overrides this:

| The work | What it gets |
|---|---|
| A question, a fix whose answer is already known, a throwaway script | nothing: do it |
| One pull request that leaves a choice open or changes what someone sees or uses today | the design page and its reader, then the code |
| Two or more pull requests; a shared format or contract with other consumers; a chokepoint imported by about 50 modules or more | the page and its reader, an ADR where the trade-offs are not obvious, the spec and its pre-mortem, the series review |

The first row wins over the others and takes what fits none; between the last two, the larger wins. One
pull request in the last row is `Kind: single-change`, with no series review.

An approved design skips the page and takes the row's next step. A page is approved when
`keel check-design` prints `owner: answered` or `owner: no`; a design agreed without a page, when the
owner said so. A subagent, and a session whose brief settles the design, follow the brief and report
back any choice it leaves open.

## Design

1. Purpose or limits not clear: settle them first, with the brainstorming skill where one is
   installed. If its page passes `keel check-design`, go to step 5.
2. Open the current version of everything the work changes. Write the page from
   `keel show design-page`, in the folder its paragraph "Place:" gives. In a public repository, tell the
   owner before committing it.
3. Run `keel check-design` until only a reading is missing. Dispatch `design-reader` with the page's
   path and the paths of step 2, and nothing about what you suspect. With no such agent, give a fresh
   one the text of `${CLAUDE_PLUGIN_ROOT}/agents/design-reader.md`.
4. `keel save-reading <page> <source>` before editing the page; `<source>` is the reader's transcript or
   a file with its report. Fold each finding, or refuse it with a reason. When `keel check-design` says
   the page changed, send it to another fresh reader; two readings are the most before the owner
   answers, and one more after, if the page changed since the last.
5. `keel check-design <page>`. On `owner: no`, go on, and name the choice and any refused finding in one
   line of your report, where the owner can veto them. On `owner: yes`, show the owner the page without
   its Reading table, how many findings were folded, the refused ones with reasons, the questions and
   the page's full path, and wait. When the answer comes, in this session or a later one, write each
   answer and the `Option` row in its Answers table, dated, and run the check again: go on only at
   `owner: answered` (`owner: no`, if no question is left). If they pick another option, or veto the
   choice in your report, fill the `Option` row, rewrite the tables for theirs, move `(recommended)` to
   it and go back to step 3.

## Setting up the method in a new project

Run `keel init <target>` to copy the template kit, then fill the `method-bindings.md` it put in
`<target>`, never the packaged one: bind every slot to a concrete mechanism of the project.

## Running a change under the method

**Entry: read the bindings first.** The project's `method-bindings.md` names its formats, ADR home, gate
commands and review checklist; match those, not the packaged templates. Where it is absent but
earlier specs or an ADR log exist, the established format IS the binding: find a prior spec, bind the
slots from it, and write the file.

With a work register, the `work-register` skill says what to record at each step.

- **Specify → DoR gate.** Name the page in the spec's `Design:` field. Iterate the shape with
  `keel check-ready <spec> --structure-only`. Then dispatch the bundled `pre-mortem-review` subagent, with
  the save path, pasting the output of `keel vocabulary` for the spec's folder unless it reports
  `not bound` or an error. Save its output verbatim with
  `keel save-premortem <spec> <source> --as <spec-stem>.premortem[-r<N>].md` before you fold it: a bare
  file name lands beside the spec, and `<source>` is the subagent transcript or a file rather than
  stdin, which a PowerShell pipe re-encodes unless `$OutputEncoding` is UTF-8. Fold the findings, record
  the certification block, `Post-fold coherence:` included, naming that file (B2). Decompose only
  when the full `keel check-ready` passes.
- **Decompose → the series gate.** One PR per spec section; score each PR → model tier. Run the series'
  blocking checks once on the base (`convoy_gate`, or the project's gate commands), save the output
  beside the spec as `<spec-stem>.base-gate.md` and record it as `- **Base gate run:** <path>`: a usage
  error or a missing command is a finding, and each check of new behaviour is red on the base. Then
  dispatch the same `pre-mortem-review` agent, in a separate dispatch, on the GENERATED series (the
  PR prompts, their DAG and their checks) read against the spec; paste `keel vocabulary` again unless
  it reports `not bound` or an error, and name the save path in the dispatch. Save with
  `keel save-premortem <spec> <source> --as <spec-stem>.series-premortem.md`, record `Series reviewer:`,
  `Series verdict:` and `Series artifact:` under `### Series review`, and run `keel decompose-check <spec>`.
- **Route & Budget.** Fill the `[budget]` block in `series-toml-skeleton.md`.
- **Implement → Gate → Review → DoD gate.** Merge only when `definition-of-done.md` is fully checked. On
  the last PR, run every blocking check once on the commit that merges.
- **Reflect.** Run `reflection-triage.md`: sweep the sink's open rows, promote recurring traps, and
  **land** each promotion by the template's landing rule, which ends the series.

A design, experiment or triage round runs a **subset** of the phases: name the skipped ones. A
measurement spec has its own validity bar, in `pre-mortem-profiles.md`.

Orchestration mechanics (`series.toml`, hooks, model tiers) belong to the series orchestrator (e.g.
convoy); without one, the tables work as manual checklists.
