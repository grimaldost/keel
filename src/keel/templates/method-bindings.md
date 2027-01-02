# Method bindings — <project name>

The method is project-agnostic; this file binds each slot and upgrade to a
concrete mechanism in THIS project. Filling it is how the method ports. The
`acme-ledger` column is a worked example (a fictional project) — replace it
with your project.

## Portability slots

| Slot (what it must provide) | `acme-ledger` binding (example) | This project |
|---|---|---|
| **ADR home** — a numbered decision log | `docs/adr/` | |
| **Spec format** — numberable sections, acceptance criteria | committed spec + `docs/llm/TASK_PROMPT_TEMPLATE.md` | |
| **Guardrails + gate commands** — deterministic pass/fail | `docs/llm/GUARDRAILS.md`, `scripts/check_*.py`, `ruff`/`mypy`/`pytest`; in CI, `keel check-anchors` on the project's spec files, named one by one, to report anchors that rotted after a merge (it exits 0 on drift and 2 on a missing file; `keel check-ready` on changed specs blocks). Leave out the pre-mortem passes and base-gate records saved beside a spec: their anchors are history | |
| **Review checklist** — project-specific, blocking | your orchestrator's review-checklist injection, or a checklist file the reviewer reads | |
| **Reflection sink** — feeds the next round | a reflections hook → `reflections.jsonl` → your memory store | |

## Upgrade bindings

| Upgrade | What it must provide | `acme-ledger` binding (example / planned) | This project |
|---|---|---|---|
| **DoR gate** | spec-readiness check before decompose | `definition-of-ready.md` + `keel check-ready` | |
| **Design page** | where the one-page design of a change (`design-page.md`) is kept. With no binding, where the specs are kept, else `docs/design/`; in a public repository, the owner is told before a page is committed. Where documents may name no other tool, as "Place:" in that file says | `docs/design/<date>-<name>.md` | |
| **Sizes** | how much of the method each size of work gets, where the table of sizes does not fit the project. Optional, and never empty: leave it as it is, or name the lines of the table that change | the spec and its pre-mortem from five pull requests, not two; the other lines of the table stay | the table of sizes in the `apply-method` skill (doctrine §6), as it is |
| **Pre-mortem** | a stateless adversarial pass | keel's bundled `pre-mortem-review` agent / a pre-series hook | |
| **Wave budget** | forecast + drift gate | `[budget]` in `series.toml` + post-PR hook | |
| **Edit-time invariant hook** | block edits that violate a boundary | `plugins/acme-contributor/hooks/pre-edit-boundary.py` | |

## Invoking the kit

The one binding that rots on its own: bind the **command**, resolved, never a
version-pinned path. A binding that pins `…/cache/keel/keel/0.15.0` names a directory the
next plugin update deletes, and the operator guesses the correction mid-session.

| | This project |
|---|---|
| Gate command | |

Forms that resolve instead of pinning — record whichever this project uses in the row above:

- In a Claude Code session, `${CLAUDE_PLUGIN_ROOT}` already IS the serving bundle's path:
  `uvx --from ${CLAUDE_PLUGIN_ROOT} keel <command>`. Nothing to resolve, nothing to pin.
  Under toolframe's adapter that variable is expanded in the plugin's own skill, command and agent
  text, and is set in a shell command the model runs only when the session loads exactly one
  plugin root; a command written anywhere else (a binding file, a typed shell line) in a session
  that loads several plugin roots uses the tag form below.
- Outside one, resolve the newest installed copy rather than naming a version:
  `uvx --from "$(ls -d ~/.claude/plugins/cache/keel/keel/* | sort -V | tail -1)" keel <command>`.
- Where an application-control policy blocks console-script executables, the module form
  sidesteps the shim entirely — same path, `python -P -m keel` instead of the entry point:
  `uv run --no-project --with "<that path>" python -P -m keel <command>`. `-P` keeps Python from
  taking a module of the current folder first.
- On any machine, with no plugin installed, pin the git tag of a release:
  `uvx --from "git+https://github.com/grimaldost/keel@v<version>" keel <command>`, or install a
  persistent `keel` from that tag (`uv tool install "git+https://github.com/grimaldost/keel@v<version>"`)
  and check it with `keel --version`. A git tag is not a path a plugin update deletes: keel lays an
  annotated tag at each release merge and never moves it, so a tag pin holds still, and moving it
  is a recorded choice. The cache form above works only where the Claude Code plugin is installed.

The install routes and the reason the module form exists live in `docs/installation.md`; this
file records only which one this project runs.

## Orchestrator

| Slot | `acme-ledger` (example) | This project |
|---|---|---|
| Series runner | a `series.toml` orchestrator (e.g. convoy) — or the series table as a manual checklist | |
| Single-unit discipline | a process-discipline pack (e.g. humblepowers) | |
| Cross-series memory | a consolidating memory store (journals → distilled guidance) | |
| Capacity dispatch | a task→(model, effort) routing policy (e.g. humblepowers' choosing-models) — otherwise the orchestrator's default tier | |

*A slot left unbound is a method-not-fully-applied warning. Bind every row before running a series
under the method — `keel bind-check <this file>` fails on an empty cell. A slot this project
deliberately does not bind is written `not bound — <reason>`: that WARNs rather than fails, because
a named deferral is a decision and a blank is a gap.*
