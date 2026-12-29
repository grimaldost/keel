# Templates reference

The portable kit (`src/keel/templates/`, emitted by `keel init`):

| Template | Purpose |
|---|---|
| `design-page.md` | The one-page design, written before anyone specifies or builds: the problem, the parts and who writes what each one reads, what changes or goes away, what else is the owner's, the options and how the result will be known (ADR-0022). The plugin's `design-reader` agent reads it, and `keel check-design` checks its form. |
| `adr-template.md` | One numbered decision; names the invariant it creates. |
| `spec-template.md` | DoR-ready-by-construction spec (Non-goals, Invariants touched, concept→module map, PR↔section manifest). |
| `definition-of-ready.md` | Exit gate of Specify: Part A (deterministic) + Part B (certified by a non-author reviewer). |
| `definition-of-done.md` | Exit gate of Review / pre-merge; fail-closed. |
| `review-checklist.md` | Blocking reviewer checklist; the promotion target for reflections. |
| `reflection-triage.md` | Sweep prior open rows; cluster reflections; promote recurring traps to checklist/gate/spec and land them. |
| `series-toml-skeleton.md` | The `[budget]` block, per-PR `section = "§N"` traceability, and the tier-vocabulary note (family names; the binding translates). |
| `method-bindings.md` | Bind each portability slot to a concrete mechanism (per project). |
| `pre-mortem-prompt.md` | Adversarial pre-execution pass; output = spec/prompt edits only. The single home of the directive text — the bundled `pre-mortem-review` agent reads this file at run start (ADR-0017). |
| `pre-mortem-profiles.md` | The profile-selected sheets, dispatched by the header's `Profile:` field — the directive block loads the named sheet and applies its items as directives of the pass, so a lens is selected by the header rather than remembered: `measurement` for an experiment (its design sheet, its reviewer items, and the four-probe table that says which probe fired), `data-pipeline` for a spec whose deliverable is data — population before schema, a gate per heterogeneity axis, a constructed pilot, an exact write-side reconciliation and a DISCRIMINATING read check, pinned clocks evaluated against every read predicate, and every staged literal checked against the vocabulary that owns it. A `code` spec pays for neither. |
| `requirements-register.md` | The owner's orders, transcribed verbatim with stable `RR-<n>` ids. Named in a spec's `- **Requirements:**` header; A13 fails a spec that leaves one of its entries unaccounted, and refuses a DEVIATED disposition the session ratified for itself. |
| `README.md` | The kit's own index (slot → file mapping). |
