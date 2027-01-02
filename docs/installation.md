# Installation

## Plugin (Claude Code)

```
/plugin marketplace add grimaldost/keel
/plugin install keel
```

Installs the `apply-method` and `work-register` skills, the `/keel-check-ready` command, the
`pre-mortem-review` and `design-reader` agents, a session-start hook and the template kit, the
design page among it. Each entry point, its argument and what it does, and the hook:
`docs/plugin-reference.md`.

The hook adds three sentences at the start of a session, meant for main sessions, on when to start
with `apply-method`. It needs `uv`. To turn it off, set the environment variable
`KEEL_SESSION_START=0` where Claude Code runs.

## CLI

Self-contained (no install), runs the bundled engine:

```
uvx --from git+https://github.com/grimaldost/keel keel --help
```

Persistent binary on PATH (so a bare `keel` works, e.g. from a slash command):

```
uv tool install git+https://github.com/grimaldost/keel
```

Or add it as a project dependency straight from the repository:

```
uv add git+https://github.com/grimaldost/keel
```

None of these pins a revision; uv resolves a `git+` URL with no `@<ref>` against the
repository's default branch (uv's documented behaviour), so what you get moves as that
branch moves. To hold gate semantics still across a series, append `@<ref>` — a tag that
exists (`git ls-remote --tags https://github.com/grimaldost/keel`) or a commit SHA.
Every release from 0.4.0 is tagged `v<version>` at the commit that merged it
(CONTRIBUTING, "Release discipline"), so `@v<version>`, with the version a `CHANGELOG.md`
heading names, is the pin.

Requires Python >= 3.11 and `uv`. The `/keel-check-ready` slash command runs the
engine straight from the installed plugin bundle
(`uvx --from ${CLAUDE_PLUGIN_ROOT} keel …`), so it works with only the plugin
installed — no separate CLI step needed.

Where an application-control policy blocks console-script executables (`keel.exe`
on a locked-down Windows machine), the module entry point sidesteps the shim:
`python -P -m keel <command>` (or `uv run python -P -m keel <command>` in a uv project)
is equivalent to `keel <command>`. Without `-P`, Python looks for modules in the current
folder first, and a `typer.py` in the repository would run in the place of the real one.

## Outside Claude Code

The CLI is harness-free: it needs only Python >= 3.11 and `uv`, and runs on a machine with no
plugin and no `~/.claude` folder. The tag form resolves it from any shell:

```
uvx --from "git+https://github.com/grimaldost/keel@v<version>" keel --version
```

Use it as the gate command in a project's method-bindings file, or install a persistent `keel`
from the same tag:

```
uv tool install "git+https://github.com/grimaldost/keel@v<version>"
```

The plugin-cache form in that file works only where the Claude Code plugin is installed. The
plugin's skills, command and agents reach another harness only through
[toolframe](https://github.com/grimaldost/toolframe)'s adapter, which loads Claude Code plugins
under other harnesses and delivers them from the plugin folder; keel ships no copy of them for any
other harness.

The design reader's text is the published file `agents/design-reader.md`, and it can be given to any
fresh context. With only the CLI, take it from the repository at the tag you installed:
`https://github.com/grimaldost/keel/blob/v<version>/agents/design-reader.md`.
