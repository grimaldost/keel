# Concepts

keel is one method at three nested scopes: **task ⊂ series ⊂ program**.

- **Single-unit discipline** governs a single unit of work (brainstorm → plan → TDD → review
  → finish). *Reference binding:* a process-discipline pack (e.g. humblepowers).
- **Series orchestration** governs a series of units (the wave/PR DAG, gates between phases,
  model routing, injections, reflection extraction). *Reference binding:* a `series.toml`
  orchestrator (e.g. convoy, which runs the DAG, the gates and model routing; injections and
  reflection extraction then stay with the project).
- **Cross-series memory** governs across series (journals → meditation → doctrine). It keeps
  lessons; the state of the work in progress is kept by the work register, below. *Reference
  binding:* a consolidating memory store; keel's `docs/doctrine.md` is the doctrine tier.

Inside a series, the full spec template's optional `Wave` column names "the batch it ships with";
elsewhere keel's text more often uses *wave* for a whole series (the Wave/PR DAG in `series.toml`,
the wave budget). The eight **phases** (`phases-reference.md`) say where in the lifecycle a unit
is. keel's text uses **round** for one repetition of a review pass and for a work round, which
runs a named subset of the phases (doctrine §3); the glossary notes others.
ADR-0003 keeps consumer-specific knowledge in the consuming project; a project's own names for
its work units are such knowledge, and `keel vocabulary` resolves that project's list.

keel is the connective doctrine + the gates that live nowhere else (Definition-of-Ready,
reflection-triage), and the format of the **work register**, which keeps the state of a program's
work while the memory role keeps its lessons (ADR-0021). It links to the three systems; it does not
restate their mechanics.

A work register is a folder the consuming project chooses. Each fact about a program's work (a
series and its state, a question for the owner, the answer) is one **entry**; the **status page**
shows how the program stands, built from the entries; the **legend** says what a code stands for.

The method's value is observed across three governed waves; the comparative claim — that it
beats a disciplined baseline — is retired, unmeasured (ADR-0015; see `docs/evidence.md`).

**When to use it:** apply the method when the work clears a blast-radius trigger — ≥5 PRs, a
chokepoint imported by ≥~50 modules, additive-only on a shared contract, a boundary crossing,
or a >1-quarter lifetime (see `docs/doctrine.md` §6). It is overhead for a throwaway script.
The method applies its own scope discipline to itself.
