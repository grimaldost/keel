<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/keel-hero-dark.svg">
  <img alt="keel" src="assets/keel-hero-light.svg" width="100%">
</picture>

[![ci](https://img.shields.io/github/actions/workflow/status/grimaldost/keel/ci.yml?branch=main&style=flat-square&label=ci&labelColor=2A3238)](https://github.com/grimaldost/keel/actions/workflows/ci.yml)
[![python](https://img.shields.io/badge/python-3.11%2B-255691?style=flat-square&labelColor=2A3238)](pyproject.toml)
[![license](https://img.shields.io/badge/license-MIT-255691?style=flat-square&labelColor=2A3238)](LICENSE)

The *method*: push control flow out of an agent's in-session context into durable
artifacts (numbered ADRs, numbered spec sections, the wave/PR DAG) and deterministic
machines (gates, hooks). **Enforced discipline beats intended discipline** — the method's
wager, designed to and so far observed to, never measured to beat a disciplined baseline
(see [`docs/evidence.md`](docs/evidence.md)).

keel ships that method two ways: a **Claude Code plugin** (the `apply-method` and `work-register`
skills, the `pre-mortem-review` and `design-reader` subagents, a `/keel-check-ready` command for a
person to run the gate, a session-start hook, and the template kit with its design page — see
[`docs/plugin-reference.md`](docs/plugin-reference.md)) and a **`keel` CLI** (the deterministic
gates — see [`docs/cli-reference.md`](docs/cli-reference.md)).

The session-start hook adds three sentences, meant for main sessions, on when to start with
`apply-method`. It needs `uv`, and `KEEL_SESSION_START=0` turns it off.

## Install

Plugin:

```
/plugin marketplace add grimaldost/keel
/plugin install keel
```

CLI (self-contained, no install):

```
uvx --from git+https://github.com/grimaldost/keel keel --help
```

## Quickstart

- `keel init ./my-kit` — drop the template kit (the design page, spec/ADR templates, DoR, DoD, checklists) into a project.
- `keel check-design page.md` — start at the design: one page, written from `design-page.md` and read by a fresh reader, before any spec or code. The check says whether the owner has a question to answer.
- `keel check-ready spec.md` — Definition-of-Ready gate: spec well-formedness + a recorded blind pre-mortem.
- `keel decompose-check spec.md` — Decompose exit gate: a review of the generated series is recorded before anything runs it.
- In Claude Code, ask for the change you want: the `apply-method` skill is for work that leaves a
  choice open or needs more than one pull request, whether or not you name the method. Asking to
  apply the method here loads it too, and plan mode shows the phases before anything is edited.
  The reader of the page and the blind pre-mortem are bundled subagents,
  `@agent-keel:design-reader <page>` and `@agent-keel:pre-mortem-review <spec>`.

The full first loop, with the exact commands in order:
[`docs/getting-started.md`](docs/getting-started.md).

## Status

The Definition-of-Ready gate (`keel check-ready`) is live — the full Part A
well-formedness set plus the recorded blind pre-mortem certification (B1)
and its saved-artifact verification (B2, with `keel spec-hash`). The
command set, and each command's status, is the table in
[`docs/cli-reference.md`](docs/cli-reference.md) — pinned by tests, where
this paragraph's hand-kept copy is the one that drifted. Current version
and capability history: [`CHANGELOG.md`](CHANGELOG.md).

## Learn more

- [docs/getting-started.md](docs/getting-started.md) — the first full loop, with the exact commands
- [docs/README.md](docs/README.md) — the full reading ladder
- [docs/doctrine.md](docs/doctrine.md) — the method itself
- [AGENTS.md](AGENTS.md) / [CONTRIBUTING.md](CONTRIBUTING.md) — working on keel itself

MIT — see [LICENSE](LICENSE).
