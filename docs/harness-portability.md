# Harness portability

keel ships for Claude Code, which runs its plugin natively. Other harnesses get keel's skills,
command and agents from the same Claude Code plugin folder through toolframe's adapter
(<https://github.com/grimaldost/toolframe>), installed once per harness, which delivers a plugin's
content when the harness loads it. keel ships no per-harness manifest, no translated agent and no
second copy of any surface (ADR-0020). The `keel` CLI and the template kit need no harness at all.

This page says what of each surface reaches opencode 2.2.5 through the adapter, and whether that is
kept, changed or lost. Four of its tables, under the headings Agent front matter, Command front
matter, Agent tools and Plugin variables, list exactly the keys, tools and variable keel's surfaces
use. `tests/test_surface_portability.py` reads those four tables and fails when a surface uses a
name its table lacks, so a surface edit that opencode may drop cannot land without a row here
saying what happens to it.

keel ships one hook, at the start of a session (see The session-start hook). It ships no MCP server
and no output style, so the adapter's handling of those does not concern it.

## Sources and statuses

Each row names its source:

- **Adapter contract**: toolframe's adapter contract for content delivery, the adapter's second
  phase, in its final text of 2026-12-19. Where it decides, the row follows it.
- **Content probe**: measurements of opencode 2.2.5 made on 2026-12-19 in isolated test homes
  against toolframe's stub model (a local scripted model, so no real model was called), with a probe
  adapter registering a test plugin's skill, command, agent and MCP server. It is the source where
  the contract does not decide, and the evidence the contract cites.
- **Claude Code docs**: Claude Code's plugins reference, read on 2026-12-19; not measured on a
  pinned Claude Code.
- **Inferred**: reasoning from the sources above, not measured.

Each row has one status:

- `kept`: reaches opencode with the meaning it has in Claude Code.
- `changed`: reaches opencode by another mechanism or in another form, which the row describes.
- `lost`: does not reach opencode; the row says what keel loses.
- `not measured`: no source measured it.

## The agents

`agents/pre-mortem-review.md`, the read-only pre-mortem reviewer, and `agents/design-reader.md`, the
read-only reader of a design page. Their front-matter keys are in Agent front matter and their tools
in Agent tools, below; this table holds the rest. The probe registered a test plugin's agent, not
either of these.

| Field | On opencode 2.2.5 through toolframe's adapter | Status | Source |
|---|---|---|---|
| Delivery | Created when the harness loads the plugin, as a subagent (mode `subagent`) offered through opencode's subagent tool; nothing is written to opencode's configuration folders. A raw Claude Code agent file placed in those folders is dropped with no log line, or loads as a primary agent instead of a subagent, which is why keel ships no such file. | kept | adapter contract; content probe |
| The body | Leads each agent's system message in place of opencode's harness prompt; opencode still adds its model, date and environment parts after it (the probe's subagent system message, 1,128 characters against 9,134 for the main agent's, starts with the body). This may keep the caller's instruction files out, as `omitClaudeMd` intends in Claude Code; whether opencode adds an instruction file's part after the body was not measured. | kept | adapter contract; content probe |
| The directive template's path in the body of `pre-mortem-review` | `${CLAUDE_PLUGIN_ROOT}/src/keel/templates/pre-mortem-prompt.md` is expanded to the plugin folder when the agent is registered, so the agent reads its directives from the plugin, as in Claude Code (see Plugin variables). Where a path does not resolve, the body already tells the agent to glob for the template. | changed | adapter contract |
| opencode's `skill` tool | Stays offered under the deny that builds an agent's tool list, so neither agent's list is strict: each is offered `skill` besides `read`, `grep` and `glob`. A written loss of the contract. | lost | adapter contract; content probe |

## Agent front matter

The seven keys of `agents/pre-mortem-review.md` and `agents/design-reader.md`, exactly. Six are in
both; `maxTurns` is in `design-reader` alone.

| Key | keel's value | On opencode 2.2.5 through toolframe's adapter | Status | Source |
|---|---|---|---|---|
| `name` | `pre-mortem-review`, `design-reader` | Becomes the agent's id with no plugin prefix, so each appears under its name alone (a Claude Code dispatch names them `keel:pre-mortem-review` and `keel:design-reader`). Setup fails, naming both plugins, when two loaded plugins have an agent of the same name. | kept | adapter contract; content probe |
| `description` | a short summary of the pass or the reading | Listed in opencode's subagent tool, where the calling agent chooses a subagent. | kept | adapter contract; content probe |
| `tools` | `Read, Grep, Glob` | Become permissions: deny every tool, then allow each mapped tool (see Agent tools); a tool with no counterpart is left out and logged. opencode's `skill` tool stays offered under the deny (see The agents). | changed | adapter contract; content probe |
| `model` | `opus` | A Claude Code model alias means nothing to opencode. The adapter takes aliases from a table in its options; without an entry for `opus` an agent runs on the session's model (inferred), and the tier keel pins is lost. | lost | adapter contract; content probe |
| `effort` | `high` | Never reaches the request sent to the model: the probe set effort on an agent and it was absent from the request, and no per-request route for it was measured, so a pass or a reading runs at whatever effort the session gives its model (inferred). A written loss of the contract; temperature, unlike effort, is set per request. | lost | adapter contract; content probe |
| `omitClaudeMd` | `true` | opencode's agent record has no such field, and the adapter does not map it. Its intent may hold through the body, which replaces opencode's harness prompt (see The agents); inferred, not measured with an instruction file present. | not measured | content probe; inferred |
| `maxTurns` | `15` | The contract maps only an agent's name, description, body and tools, so a limit of turns is not among them. Whether a reading on opencode is held to 15 turns was not measured. | not measured | adapter contract; inferred |

Keys neither agent uses have no row. opencode's agent record has fields of its own, a
`color` among them, but the contract maps only an agent's name, description, body and tools, takes
the model from its alias table and sets temperature per request. A new key in an agent's front
matter, such as a `color` line, therefore fails `tests/test_surface_portability.py` until this table
gives it a row saying what opencode does with it.

## Agent tools

The three tools of the two agents, the same in both, exactly.

| Tool | On opencode 2.2.5 through toolframe's adapter | Status | Source |
|---|---|---|---|
| `Read` | Allowed as opencode's `read`; the probe's agent was offered it under the deny-then-allow permissions. | changed | adapter contract; content probe |
| `Grep` | Allowed as opencode's `grep`; the probe's agent was offered it under the same permissions. | changed | adapter contract; content probe |
| `Glob` | Allowed as opencode's `glob`, by the contract's tool map; the probe's agent did not allow it. | changed | adapter contract |

The contract's tool map also covers tools keel's agents do not use: Bash to `shell`, Edit to
`edit`, Write to `write`, WebFetch to `webfetch`, WebSearch to `websearch` and Task to `subagent`.
Giving an agent one of them, `Write` for example, would end its read-only contract, and fails
`tests/test_surface_portability.py` until this table gives the tool a row.

## The command

`commands/keel-check-ready.md`, which runs the Definition-of-Ready gate on a spec. Its front-matter
keys are in Command front matter, below; this table holds the rest.

| Field | On opencode 2.2.5 through toolframe's adapter | Status | Source |
|---|---|---|---|
| The name | Registered as `keel:keel-check-ready`, Claude Code's own name for a plugin command, and also as `/keel-check-ready` when no other loaded plugin has a command of that name. | changed | adapter contract |
| `$ARGUMENTS` | The adapter expands it itself, by Claude Code's rules: the argument text as typed, quotes kept. The probe reproduced Claude Code's expansion exactly; opencode's own expansion differs for positional tokens. | kept | adapter contract; content probe |
| The shell line | `uvx --from ${CLAUDE_PLUGIN_ROOT} keel check-ready $ARGUMENTS` reaches the model with the plugin folder's path in place of the variable, expanded at registration, so the line does not depend on the shell's environment (see Plugin variables). Running it from opencode's shell was not measured. | changed | adapter contract |
| Route: the server API | A person, or a client acting for one, runs the command through opencode's server API; the probe ran a plugin command that way. | kept | adapter contract; content probe |
| Route: `opencode run "/keel-check-ready ..."` | Not a command route: the text reaches the model as written, with nothing expanded. A written loss for that way of calling the command. | lost | adapter contract; content probe |
| Route: the TUI | Whether a person can run the command from opencode's terminal interface was not measured. | not measured | adapter contract |

## Command front matter

The three keys of `commands/keel-check-ready.md`, exactly.

| Key | keel's value | On opencode 2.2.5 through toolframe's adapter | Status | Source |
|---|---|---|---|---|
| `description` | `Run the Definition-of-Ready gate on a spec file.` | Registered as the command's description, with the argument hint folded in. | changed | adapter contract; content probe |
| `argument-hint` | `<path-to-spec.md>` | opencode's command record holds only a name and a description, so the probe found the hint dropped unless an adapter folds it into the description. The adapter folds it into the description. | changed | adapter contract; content probe |
| `disable-model-invocation` | `true` | Needs no mapping: opencode offers the model no tool that runs a command, so an opencode command runs only when a person calls it, which is what this key makes of it in Claude Code. | kept | adapter contract; content probe |

The `$` rule is fixed in `tests/test_surface_portability.py`, not read from a table: `$ARGUMENTS` is
the only bare `$` token a command may use, and the `${...}` forms belong to the Plugin variables
table. The adapter also expands positional tokens by Claude Code's rules (`$0`, `$1` and so on, and
`$ARGUMENTS[0]` and so on, counted from 0), but keel's command uses none; admitting one, such as
`$1`, is a deliberate edit of that test and of this paragraph.

## The skills

`skills/apply-method/SKILL.md`, the method playbook, and `skills/work-register/SKILL.md`, the rule
by which sessions record in the work register. The rows hold for both. The probe loaded a test
plugin's skill, not either of these.

| Field | On opencode 2.2.5 through toolframe's adapter | Status | Source |
|---|---|---|---|
| Delivery | Registered when the harness loads the plugin, from the plugin folder, each with the id Claude Code gives it too, `keel:apply-method` and `keel:work-register`; nothing is written to opencode's configuration folders. | kept | adapter contract; content probe; Claude Code docs |
| The listing | Each description appears in the model's list of available skills. | kept | content probe |
| The base directory | opencode's `skill` tool loads each with a "Base directory" line naming the skill's folder in the plugin. | kept | content probe |
| Their `${CLAUDE_PLUGIN_ROOT}` paths | opencode itself leaves the variable unexpanded, as literal text, in a skill. The adapter expands the skills' six references to the plugin folder at registration, so the doctrine, the templates, the text of `design-reader`, the work register page and the `uvx --from ${CLAUDE_PLUGIN_ROOT} keel ...` lines resolve as in Claude Code (see Plugin variables). | changed | adapter contract; content probe |

## The session-start hook

`hooks/hooks.json` declares one `SessionStart` hook, which runs `hooks/session_start.py` at
`startup`, `clear` and `compact` and adds three sentences to the context, meant for main sessions
(ADR-0022).

| Field | On opencode 2.2.5 through toolframe's adapter | Status | Source |
|---|---|---|---|
| Delivery | Whether the adapter runs a plugin's session-start hook and adds its text to the session's context is not measured. If it does not, an opencode session is not told to start with `apply-method`. | not measured | none |
| `${CLAUDE_PLUGIN_ROOT}` in its arguments | The adapter's expansion was measured in bodies, not in a hook's arguments. | not measured | none |

## Plugin variables

The one plugin variable keel's surfaces use, exactly.

| Variable | Where keel uses it | On opencode 2.2.5 through toolframe's adapter | Status | Source |
|---|---|---|---|---|
| `CLAUDE_PLUGIN_ROOT` | Eight references in plugin bodies (one in `pre-mortem-review`, one in the command, four in `apply-method`, two in `work-register`), one in the arguments of the session-start hook and two in the method-bindings template | Claude Code substitutes it anywhere in a skill's, command's or agent's body, and opencode leaves it unexpanded in skill text. The adapter expands it in skill, command and agent bodies at registration, so the eight body references resolve to the plugin folder unchanged. The hook's reference sits in an argument of its command, not in body text, and what opencode does with it is not measured (see The session-start hook). The template's two references are different: they sit in the in-session command line a consumer records in its binding file, which a shell runs, so they depend on the shell variable, and the adapter sets that variable in a model-run shell only when exactly one plugin root is loaded. The template says so beside that form, and its tag-pinned form, `uvx --from "git+https://github.com/grimaldost/keel@v<version>" keel <command>`, needs no plugin at all. | changed | adapter contract; content probe; Claude Code docs |

Under the adapter, no body reference depends on the shell's environment: each sits in body text,
which the adapter expands. Without that expansion, the skills' and `pre-mortem-review`'s file paths
would not resolve (the agent would fall back to globbing for its template, as its body says), and
the command's and the skills' shell lines would run only in a POSIX shell, where the adapter's
environment variable expands; PowerShell reads an environment variable as `$env:CLAUDE_PLUGIN_ROOT`
(inferred, not measured).

The adapter also expands `${CLAUDE_PLUGIN_DATA}`, the plugin's data folder, but keel uses no other
variable. A new one, such as a `${CLAUDE_PLUGIN_DATA}` path in a skill, fails
`tests/test_surface_portability.py` until this table gives it a row.

## The CLI and the template kit

The `keel` CLI and the templates it serves are harness-free: nothing in them reads a harness.
Outside a session, run the CLI from a tag, `uvx --from "git+https://github.com/grimaldost/keel@v<version>" keel <command>`,
or from a persistent `keel` installed from that tag (`docs/installation.md`); inside one, run it from
the plugin root, `uvx --from ${CLAUDE_PLUGIN_ROOT} keel <command>`, the line the skills and the
command carry and the adapter expands. `keel show <name>` prints a template from whichever copy
runs. `docs/doctrine.md` is not in the built package, so only the plugin folder or a checkout
carries it; under the adapter the `apply-method` skill's doctrine path points into the plugin folder.

## How the tables are checked

`tests/test_surface_portability.py` finds the four tables by their exact headings above (Agent
front matter, Command front matter, Agent tools and Plugin variables), reads the first Markdown
table under each and nothing else on this page, and fails when:

- an agent's or the command's front matter holds a key its table has no row for, or the table
  keeps a row for a key no surface uses;
- an agent's `tools` names a tool the Agent tools table lacks, or the table keeps a tool no agent
  names any longer;
- a `${...}` variable in `agents/`, `commands/`, `hooks/` or `skills/` is one the Plugin variables
  table lacks, or the table keeps a variable no surface uses;
- a command uses a `$` token other than `$ARGUMENTS`.

A name mentioned only in this page's prose, as `color`, `Write` and `CLAUDE_PLUGIN_DATA` are above,
lets nothing through.
