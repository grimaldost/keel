# Plugin reference

What the Claude Code plugin installs (`/plugin marketplace add grimaldost/keel` then
`/plugin install keel` — see `docs/installation.md`). The `keel` CLI is documented
separately in `docs/cli-reference.md`; the two halves overlap where a command runs the
bundled engine with `uvx --from ${CLAUDE_PLUGIN_ROOT} keel …`.

| Entry point | Kind | Argument | What it does |
|---|---|---|---|
| `/keel-check-ready <path-to-spec.md>` | command | `<path-to-spec.md>` | Runs the Definition-of-Ready gate from the bundled engine; reports the verdict and violations. Exit 0 Ready, 1 violations, 2 not-runnable. A person types it; the model does not run it on its own (`disable-model-invocation: true`) and calls `keel check-ready` directly instead. |
| `apply-method` | skill | — | The method playbook an agent reads: how much of the method a piece of work gets, the design page and its reader, setup in a new project, the entry-read-the-bindings rule, and the phase-by-phase gates. It loads when a request matches its description, whether or not it names a method: one that leaves a choice open, changes what someone sees or uses, or needs more than one pull request, and also "apply my method"; no command is needed to start it. |
| `work-register` | skill | — | The rule by which a session records in the work register (`docs/work-register.md`): who records what and when, what to check first, and what a message to the owner takes from it. It loads when a request or a moment of the work matches its description, and asks for nothing on a machine with no register. |
| `pre-mortem-review` | agent | — | Read-only fresh reviewer (Read/Grep/Glob). Reads `src/keel/templates/pre-mortem-prompt.md` at run start for its directives (ADR-0017) and returns findings ending in a machine-greppable `PREMORTEM-VERDICT:` line; it never edits the spec. Its front matter fixes `model: opus`, `effort: high` and `omitClaudeMd: true`, so the pass runs on the same tier whatever session dispatches it, and without the user, project and local CLAUDE.md files (managed policy files still load). A model passed on the dispatch itself still wins over `model`. |
| `design-reader` | agent | — | Read-only fresh reader (Read/Grep/Glob) of a one-page design (`design-page.md`), before anyone specifies or builds it. Dispatched with the page's path and the paths of what the design changes; it changes nothing and returns findings that end in a `DESIGN-READING:` line. Its directives are the agent file's body and are kept nowhere else. Its front matter fixes `model: opus`, `effort: high`, `omitClaudeMd: true` and `maxTurns: 15`. What it finds and what it does not: `docs/evidence.md`. |

`/keel-check-ready` declares its argument (`argument-hint: <path-to-spec.md>`), and its body
reads it through the `$ARGUMENTS` token. The substitution itself is Claude Code's, not keel's.
Claude Code also lists the command under the plugin's namespace, `/keel:keel-check-ready`.

On harnesses other than Claude Code these entry points arrive through toolframe's adapter, and
`docs/harness-portability.md` says what each keeps, changes or loses on opencode (ADR-0020).

## The session-start hook

`hooks/hooks.json` declares one hook, which is not an entry point: nobody calls it. At `startup`,
`clear` and `compact` it adds three sentences to the context: when to start with `apply-method`,
that an approved design skips the page, and what needs none of it (ADR-0022). `resume` and `fork`
keep the text they already have.

- It is meant for main sessions. The script stays silent for an event that has either sign of a
  subagent: a non-empty `agent_id`, or a transcript in a `subagents` folder. On Claude Code 2.1.358
  the event of a compacted subagent had the first sign and not the second (`docs/evidence.md`).
- A session that a series runner starts is a main session and gets the text, whose last sentence
  covers it. A runner that does not want it sets `KEEL_SESSION_START=0` for its workers.
- `KEEL_SESSION_START=0` turns the hook off.
- It needs `uv` on `PATH`: the hook runs `hooks/session_start.py` with
  `uv run --directory ${CLAUDE_PLUGIN_ROOT} --no-project --no-config`. `--directory` keeps uv out of
  the folder where the session starts: uv would open the Python of a `.venv` there, which is a
  program that came with the repository. It also keeps a `.python-version` or a `uv.toml` there from
  stopping the hook before the script runs, and `--no-config` does the same for the one of the user.
  uv still opens the Python of an activated environment (`VIRTUAL_ENV`), and of a `.venv` in a folder
  above the plugin's.

Whether it reaches another harness is not measured (`docs/harness-portability.md`).

## Where the 0.22.0 commands went

0.22.0 deleted three commands that none of the maintainer's sessions ran in the 2026-07-26..09-26
field window. Each one's work already had a home in the skill, the agent, or Claude Code's own
mechanisms:

- **`/keel-apply`** — say "apply my method" and the `apply-method` skill loads. To see
  the phases laid out before anything is edited, start in Claude Code's plan mode.
- **`/keel-premortem`** — dispatch the `pre-mortem-review` agent as a native subagent:
  `@agent-keel:pre-mortem-review <path-to-spec.md>`, or ask Claude to run the pre-mortem on the
  spec and it delegates through the Agent tool. What the caller does with the result — save
  the artifact (B2), fold, record the certification — is `docs/getting-started.md` steps 5 to 7,
  with `definition-of-ready.md` Part B as the reference. The same agent runs the SERIES pass in a
  separate dispatch, one that names the generated series (the PR prompts, their DAG and their
  checks) and the save path: save its
  output with `keel save-premortem <spec> <source> --as <spec-stem>.series-premortem.md`, record
  it under `### Series review` in the certification block with the run of the series' checks on
  the base (`- **Base gate run:** <path>`), and run `keel decompose-check <spec>` before any PR
  runs. The `apply-method` skill's Decompose step is the reference for that pass.
- **`/keel-triage`** — the `reflection-triage.md` procedure (`keel show reflection-triage`, or the
  copy `keel init` placed in the project), which the `apply-method` skill's Reflect step runs.

The template kit ships with the plugin too — `docs/templates-reference.md` lists its
files, and `keel init <target>` copies them into a project.
