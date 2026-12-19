# ADR-0020: keel's surfaces reach other harnesses through the adapter

- **Status:** Accepted
- **Date:** 2026-12-19
- **Relates to:** ADR-0001 (keel as a plugin+engine repo), ADR-0003 (thinness and
  consumer-agnosticism), ADR-0017 (one home for the pre-mortem directives)

## Context

keel ships as a Claude Code plugin (the `apply-method` skill, the `/keel-check-ready` command, the
`pre-mortem-review` agent and the template kit) beside a `keel` CLI that reads no harness. keel is
meant to run on opencode 2.2.5 as well. The route there is toolframe's adapter
(<https://github.com/grimaldost/toolframe>): each harness other than Claude Code gets one adapter,
installed once, which runs a Claude Code plugin's hook scripts unchanged and delivers the plugin's
content (skills, commands, agents, MCP servers) when the harness loads it. Claude Code keeps
running the plugin natively, with nothing of toolframe installed.

keel's coupling to Claude Code sits in its surface files: twelve `${CLAUDE_PLUGIN_ROOT}` references
(ten in the agent, command and skill bodies, two in the method-bindings template), the agent's
front matter (`tools: Read, Grep, Glob`, `model: opus`, `effort: high`, `omitClaudeMd: true`), and
the command's `$ARGUMENTS`, `argument-hint` and `disable-model-invocation`. The agent's body is at
its 550-word cap (`tests/test_body_budgets.py`), and its tier fields are pinned by
`tests/test_premortem_agent.py`.

A content probe of opencode 2.2.5 on 2026-12-19, in isolated test homes against toolframe's stub
model, found that an adapter can deliver skills, commands, agents and MCP servers when the harness
loads, with nothing written to opencode's configuration folders, while a raw Claude Code agent file
placed in those folders is dropped with no log line, or loads as a primary agent instead of a
subagent. It also found that opencode leaves `${CLAUDE_PLUGIN_ROOT}` unexpanded in skill text, that
a Claude Code model alias means nothing to opencode, that effort set on an agent never reached the
model request, that opencode keeps its `skill` tool offered under an agent's deny, that a command
has no field for `argument-hint`, and that `opencode run "/name"` is not a command route.
toolframe's adapter contract for content delivery decides what the adapter does with each: it
expands the plugin variables in skill, command and agent bodies when it registers them, folds
`argument-hint` into the command's description, turns an agent's tools into permissions, takes
model aliases from a table in its options, and writes the rest as losses.

## Decision

1. **keel ships no per-harness surface.** No opencode manifest, no translated agent, no
   harness-neutral variable. Other harnesses get keel's skill, command and agent from the Claude
   Code plugin folder through toolframe's adapter, which expands and sets `CLAUDE_PLUGIN_ROOT` for
   them.
2. **keel's surfaces do not change for another harness; their losses are written in keel.**
   `docs/harness-portability.md` gives, for opencode 2.2.5, a row per field of the agent, the
   command and the skill, and one for the plugin variable, each saying what the adapter does with it
   and whether that is kept, changed or lost, with its source. `tests/test_surface_portability.py`
   pins the surfaces to that page: four of its tables list exactly the front-matter keys, the agent
   tools and the plugin variable the surfaces use, and the test fails when a surface uses a name its
   table lacks, or when a command uses a `$` token other than `$ARGUMENTS`. Closing a loss is the
   adapter's work, or a later decision recorded here.

## Alternatives considered

- **A translated agent file in keel**, an opencode agent beside the Claude Code one. Rejected: the
  probe found a raw Claude Code agent file in opencode's configuration folders dropped or loaded as
  a primary agent, so a second copy would need its own translation, and it would drift from the
  agent Claude Code runs, the duplication ADR-0017 removed from the directive text. Delivery from
  the plugin folder needs no second copy.
- **A harness-neutral variable**, a name of keel's own in place of `CLAUDE_PLUGIN_ROOT`. Rejected:
  the adapter sets and expands Claude Code's own variable, so a neutral name would need a second
  variable from every harness and would change the text Claude Code runs, for nothing the adapter
  does not already give.
- **Editing the surfaces to avoid the losses**, for example dropping `model` and `effort`. Rejected:
  the tier fields are a recorded choice that Claude Code honours, so dropping them would change
  keel's behaviour in Claude Code to gain nothing on opencode, where the adapter either maps a field
  or writes its loss.

## Consequences

- keel behaves in Claude Code exactly as before: `agents/`, `commands/`, `skills/` and the plugin
  manifest are untouched by this decision.
- On opencode keel loses the tier the agent pins (unless the adapter's options table maps `opus`),
  the agent's effort, the agent's strict tool list (opencode keeps `skill` offered), and the
  `opencode run "/keel-check-ready ..."` route; `docs/harness-portability.md` lists each with its
  source.
- A surface edit that adds a front-matter key, an agent tool, a plugin variable or a command `$`
  token now also adds a row to `docs/harness-portability.md`, or the suite stays red.
- When the adapter's contract changes, the page's rows change with it; the test reads only the
  names in its four tables, so it does not depend on what the rows say.
