# Parser rewrite (PARSE)

- 3 series: 1 done, 1 active, 1 planned
- 2 decisions wait for you, 1 blocks work; 1 was returned and is being rewritten
- Newest entry 2026-12-25. This page shows only what sessions recorded.
- Generated 2026-12-25 20:40. Dates are at UTC+00:00.

<!-- keel:section what -->
## What it is

Replaces the hand-written parser by a generated one, in three series.

Governed by docs/specs/2026-11-02-parser-rewrite-brief.md.

<!-- keel:section now -->
## Now

- PARSE-S2 — Tokenizer: the tokenizer generated from the grammar file.
  - Active since 2026-12-18 (example/parser#41).
  - Last entry 2026-12-22 (example/parser#44): Two of five tasks merged; the third is being written.
  - Waits on PARSE-D3 — Which grammar the tokenizer follows.

<!-- keel:section waiting -->
## Waiting for you

### PARSE-D3 — Which grammar the tokenizer follows

- First asked 2026-12-20. Blocks PARSE-S2 — Tokenizer.
- The tokenizer can follow the old grammar or the one the new parser will use.
- Example: The old one accepts a trailing comma and the new one does not.
- Words used: grammar — the file that says which texts the parser accepts
- (a) The old grammar: nothing breaks today, and the third series fixes the difference.
- (b) The new grammar: two callers change now.
- Recommended: (a). The third series rewrites those callers anyway.
- Risk while it waits: Callers written this month follow the old grammar.
- If it waits: The tokenizer series stops at its third task.

### Also open

- PARSE-D5 — Target of the emitter: first asked 2026-12-22, as open question 2 of docs/specs/2026-11-20-emitter-spec.md. Recommended: (b) Emit for the new tree only.

### Returned by you, being rewritten

- PARSE-D4 — Layout of the cache: returned 2026-12-23.

In full: `keel legend <code>`. To answer, give a session the code and the option; it records your words.

<!-- keel:section decided -->
## What you decided

- 2026-12-24 · PARSE-D2 — Name of the package: answered, (a) Keep the name parser.
  - Your words: Mantém o nome atual, a mudança não traz benefício.
- 2026-11-06 · PARSE-D1 — Format of the grammar file: answered, (a) Plain text rules: a person reads and edits them.
  - Your words: Pode ser a opção a, não quero revisar uma tabela à mão.

<!-- keel:section changed -->
## Changed since 2026-12-19

- 2026-12-25 · PARSE-D6 — Name of the test folder: withdrawn. The folder was removed.
- 2026-12-24 · PARSE-D2 — Name of the package: answered, (a) Keep the name parser.
- 2026-12-23 · PARSE-D6 — Name of the test folder: asked.
- 2026-12-23 · PARSE-D4 — Layout of the cache: returned by you.
- 2026-12-22 · PARSE-D5 — Target of the emitter: asked.
- 2026-12-22 · PARSE-S2 — Tokenizer: active (example/parser#44). Two of five tasks merged; the third is being written.
- 2026-12-21 · PARSE-D4 — Layout of the cache: asked.
- 2026-12-20 · PARSE-D3 — Which grammar the tokenizer follows: asked.
- 2026-12-19 · PARSE-S3 — Emitter: series opened.

9 earlier changes: `keel status PARSE --all`.

<!-- keel:section next -->
## Next and closed

- PARSE-S3 — Emitter: the code emitter for the new tree.

Done: 1. Dropped: 0. `keel status PARSE --all` lists them.

<!-- keel:section legend -->
## Codes and terms

- PARSE-S1 — Grammar file: done.
- PARSE-S2 — Tokenizer: active.
- PARSE-S3 — Emitter: planned.
- PARSE-D1 — Format of the grammar file: answered, (a).
- PARSE-D2 — Name of the package: answered, (a).
- PARSE-D3 — Which grammar the tokenizer follows: open.
- PARSE-D4 — Layout of the cache: returned by you, being rewritten.
- PARSE-D5 — Target of the emitter: open.
- PARSE-D6 — Name of the test folder: withdrawn. The folder was removed.
- G-14 — A list takes no trailing comma: Defined in docs/grammar.md.
