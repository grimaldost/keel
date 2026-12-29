"""keel's surfaces stay inside the subset `docs/harness-portability.md` documents (ADR-0020).

Harnesses other than Claude Code receive keel's agent, command and skill from the Claude Code plugin
folder through toolframe's adapter, and `docs/harness-portability.md` says what of each reaches
opencode. Four of its tables, each the first Markdown table under a fixed level-2 heading, list
exactly the front-matter keys, the agent tools and the plugin variables keel's surfaces use, one
name per row in the first column. This module reads those four tables and no other text of the
document, and fails when a surface and its table disagree in either direction. A later surface edit
that another harness may drop (a new key, a new tool, a new variable) stays red until the document
gives it a row saying what happens to it; a name mentioned only in the document's prose counts for
nothing here.

Commands carry one more rule, fixed in this module rather than read from a table: `$ARGUMENTS` is
the only bare `$` token a command may use. The `${...}` forms belong to the variable table.
Admitting another token (a positional `$1`, an indexed `$ARGUMENTS[0]`) is a deliberate edit of
this module and of the document's prose.
"""

import re
from pathlib import Path

import pytest

from tests.test_plugin_manifest import frontmatter

ROOT = Path(__file__).resolve().parents[1]
DOC_PATH = 'docs/harness-portability.md'
DOC = ROOT / DOC_PATH
SURFACE_DIRS = (ROOT / 'agents', ROOT / 'commands', ROOT / 'hooks', ROOT / 'skills')

AGENT_KEYS = '## Agent front matter'
COMMAND_KEYS = '## Command front matter'
AGENT_TOOLS = '## Agent tools'
PLUGIN_VARIABLES = '## Plugin variables'

ARGUMENTS_PLACEHOLDER = '$ARGUMENTS'

_SECTION_END = re.compile(r'#{1,2} ')
_SEPARATOR_CELL = re.compile(r':?-+:?')
# `${` opens a variable form; its name is the identifier after the brace, if one follows.
_VARIABLE = re.compile(r'\$\{([A-Za-z_][A-Za-z0-9_]*)?')
# Any other `$`: the word characters after it and an optional `[...]` index, as written.
_BARE_TOKEN = re.compile(r'\$(?!\{)\w*(?:\[[^\]\n]*\])?')


def table_names(text: str, heading: str) -> set[str]:
    """The first-column names of the first Markdown table under `heading`, an exact line of `text`.

    The section runs to the next level-1 or level-2 heading. Backticks around a name are dropped.
    """
    lines = text.splitlines()
    starts = [index for index, line in enumerate(lines) if line.rstrip() == heading]
    assert len(starts) == 1, (
        f'{DOC_PATH} holds the heading {heading!r} {len(starts)} times; the table under it is '
        'read from exactly one'
    )
    section: list[str] = []
    for line in lines[starts[0] + 1 :]:
        if _SECTION_END.match(line):
            break
        section.append(line)
    first = next((index for index, line in enumerate(section) if line.startswith('|')), None)
    assert first is not None, f'no Markdown table under {heading!r} in {DOC_PATH}'
    table: list[str] = []
    for line in section[first:]:
        if not line.startswith('|'):
            break
        table.append(line)
    cells = [_cells(row) for row in table]
    assert len(cells) >= 2 and all(_SEPARATOR_CELL.fullmatch(cell) for cell in cells[1]), (
        f'the table under {heading!r} has no header separator row'
    )
    return {row[0].strip('`').strip() for row in cells[2:]}


def _cells(row: str) -> list[str]:
    return [cell.strip() for cell in row.strip().strip('|').split('|')]


def plugin_variables(text: str) -> set[str]:
    """The names of the `${...}` forms in `text`; a form with no name reads as `${`."""
    return {match.group(1) or '${' for match in _VARIABLE.finditer(text)}


def bare_dollar_tokens(text: str) -> list[str]:
    """Every `$` token of `text` outside the `${...}` forms, as written (`$1`, `$ARGUMENTS[0]`)."""
    return _BARE_TOKEN.findall(text)


def _doc() -> str:
    assert DOC.is_file(), f'{DOC_PATH} is missing: it documents the surfaces'
    return DOC.read_text(encoding='utf-8')


def _surface_files(directory: str) -> list[Path]:
    files = sorted((ROOT / directory).glob('*.md'))
    assert files, f'{directory}/ enumerated empty'
    return files


def _assert_rows_match(used: set[str], heading: str, what: str) -> None:
    documented = table_names(_doc(), heading)
    undocumented = sorted(used - documented)
    assert not undocumented, (
        f'{what} with no row under {heading!r} in {DOC_PATH}: {undocumented}. Add the row, '
        "saying what toolframe's adapter does with it on opencode, or drop it from the surface"
    )
    stale = sorted(documented - used)
    assert not stale, (
        f'rows under {heading!r} that keel no longer uses: {stale}. The table lists exactly the '
        "current set; a name keel does not use belongs in the document's prose"
    )


def test_every_agent_front_matter_key_has_its_row():
    keys = {key for path in _surface_files('agents') for key in frontmatter(path)}
    _assert_rows_match(keys, AGENT_KEYS, 'agent front-matter keys')


def test_every_command_front_matter_key_has_its_row():
    keys = {key for path in _surface_files('commands') for key in frontmatter(path)}
    _assert_rows_match(keys, COMMAND_KEYS, 'command front-matter keys')


def test_every_agent_tool_has_its_row():
    tools = {
        tool.strip()
        for path in _surface_files('agents')
        for tool in frontmatter(path).get('tools', '').split(',')
        if tool.strip()
    }
    _assert_rows_match(tools, AGENT_TOOLS, 'agent tools')


def test_every_plugin_variable_in_the_surfaces_has_its_row():
    files = sorted(
        path for directory in SURFACE_DIRS for path in directory.rglob('*') if path.is_file()
    )
    assert files, 'agents/, commands/, hooks/ and skills/ enumerated empty'
    used = {
        name
        for path in files
        for name in plugin_variables(path.read_text(encoding='utf-8', errors='replace'))
    }
    _assert_rows_match(used, PLUGIN_VARIABLES, 'plugin variables')


def test_commands_use_no_dollar_token_but_arguments():
    offenders: dict[str, list[str]] = {}
    for path in _surface_files('commands'):
        tokens = set(bare_dollar_tokens(path.read_text(encoding='utf-8')))
        if extra := sorted(tokens - {ARGUMENTS_PLACEHOLDER}):
            offenders[path.name] = extra
    assert not offenders, (
        f'commands use $ tokens other than {ARGUMENTS_PLACEHOLDER}: {offenders}. Admitting one '
        f'is a deliberate edit of this test and of the prose of {DOC_PATH}'
    )


# The readers themselves, on synthetic input: what they take, and what they leave alone.

_SYNTHETIC_DOC = """\
# Page

Prose before the section names `color`.

## Agent front matter

Prose under the heading names `color` and `Write` before the table.

| Key | Status |
|---|---|
| `name` | kept |
| tools | changed |

Prose after the table names `CLAUDE_PLUGIN_DATA`.

| Key | Status |
|---|---|
| `color` | lost |

### A subsection

## Agent front matter, in prose

| Key | Status |
|---|---|
| `effort` | lost |
"""


def test_table_names_reads_only_the_first_table_under_the_exact_heading():
    assert table_names(_SYNTHETIC_DOC, AGENT_KEYS) == {'name', 'tools'}


@pytest.mark.parametrize(
    ('text', 'defect'),
    [
        ('# Page\n\n## Agent tools\n\n| Tool |\n|---|\n| Read |\n', 'holds the heading'),
        ('## Agent front matter\n\nOnly prose.\n\n## Next\n\n| Key |\n|---|\n', 'no Markdown'),
        ('## Agent front matter\n\n| Key |\n| `name` |\n', 'no header separator'),
        (_SYNTHETIC_DOC + '\n## Agent front matter\n\n| Key |\n|---|\n| x |\n', '2 times'),
    ],
)
def test_table_names_fails_on_a_missing_or_malformed_table(text, defect):
    with pytest.raises(AssertionError, match=defect):
        table_names(text, AGENT_KEYS)


def test_the_token_readers_split_variable_forms_from_bare_tokens():
    text = 'run ${CLAUDE_PLUGIN_ROOT}/x $ARGUMENTS $1 $ARGUMENTS[0] ${ } $$ $env:HOME ${A:-b}'
    assert plugin_variables(text) == {'CLAUDE_PLUGIN_ROOT', '${', 'A'}
    assert bare_dollar_tokens(text) == ['$ARGUMENTS', '$1', '$ARGUMENTS[0]', '$', '$', '$env']
