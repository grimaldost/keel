"""The skill that makes sessions record stays true to the work register it describes.

What the skill names (kinds of entry, outcomes of an answer, commands and their options, fields,
files of the plugin) is read from its text and looked up in the code and the folder, so a rename on
either side fails here. Whether its rules are the right ones is for review.
"""

import json
import re
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from keel.cli import app
from keel.work_register import COMMON_FIELDS, KINDS, OTHER, OUTCOMES, STATES

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'skills' / 'work-register' / 'SKILL.md'

# `keel <command> <arguments>` inside a code span, also in the `uvx --from <root> keel` form.
_COMMAND = re.compile(r'`(?:uvx --from \S+ )?keel(?: ([a-z][a-z-]*)([^`]*))?`')
_SPAN = re.compile(r'`([^`\n]+)`')


def _text() -> str:
    return SKILL.read_text(encoding='utf-8')


def _rows() -> list[list[str]]:
    """The rows of the skill's table of moments: moment, entry, who."""
    lines = [line for line in _text().splitlines() if line.startswith('|')]
    assert lines[0].split('|')[1:-1] == [' Moment ', ' Entry ', ' Who ']
    return [[cell.strip() for cell in line.strip('|').split('|')] for line in lines[2:]]


def _entry_kind(cell: str) -> str:
    named = _SPAN.match(cell)
    assert named, f'an Entry cell starts with its kind: {cell!r}'
    return named.group(1)


def test_the_table_has_a_row_for_each_kind_but_program() -> None:
    kinds = [_entry_kind(row[1]) for row in _rows()]

    assert sorted(kinds) == sorted(set(KINDS) - {'program'})


def test_the_answer_row_names_each_outcome_and_no_other() -> None:
    (answer,) = [row for row in _rows() if _entry_kind(row[1]) == 'answer']

    assert _SPAN.findall(answer[0]) == list(OUTCOMES)


def test_every_command_and_option_named_exists() -> None:
    commands = typer.main.get_command(app).commands
    named = [(name, rest) for name, rest in _COMMAND.findall(_text()) if name]

    assert {name for name, _ in named} == {'record', 'status', 'legend'}
    for name, rest in named:
        options = {option for parameter in commands[name].params for option in parameter.opts}
        assert set(re.findall(r'--[a-z-]+', rest)) <= options, f'keel {name}{rest}'
    # An option named apart from its command belongs to one of the three.
    all_options = {
        option
        for name in ('record', 'status', 'legend')
        for parameter in commands[name].params
        for option in parameter.opts
    }
    assert {span for span in _SPAN.findall(_text()) if span.startswith('--')} <= all_options


def test_every_field_and_kind_named_in_a_code_span_exists() -> None:
    fields = {*COMMON_FIELDS, *(name for table in KINDS.values() for name in table)}
    # The spans of one lower-case word: a kind, an outcome, a state, a field, or keel itself.
    words = {span for span in _SPAN.findall(_text()) if re.fullmatch(r'[a-z_]+', span)}

    assert words - {'keel'} <= {*KINDS, *OUTCOMES, *STATES, OTHER, *fields}


def test_the_json_example_is_accepted_by_keel_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (example,) = re.findall(r'```json\n(.*?)\n\s*```', _text(), re.DOTALL)
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(tmp_path / 'register'))

    def record(kind: str, fields: str) -> None:
        source = tmp_path / 'entry.json'
        source.write_text(fields, encoding='utf-8')
        command = ['record', 'PARSE', kind, '--from', str(source), '--by', 'tokenizer session']
        result = CliRunner().invoke(app, command)
        assert result.exit_code == 0, result.output

    program = {'name': 'Parser rewrite', 'summary': 'A new parser.', 'governed_by': 'the plan'}
    record('program', json.dumps(program))
    for name in ('Grammar', 'Tokenizer'):
        record('series', json.dumps({'name': name, 'summary': 'One part of the parser.'}))

    record('state', example)


def test_every_plugin_file_it_points_at_exists() -> None:
    paths = re.findall(r'\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]*\w)', _text())

    assert 'docs/work-register.md' in paths
    assert [path for path in paths if not (ROOT / path).is_file()] == []


def test_the_front_matter_is_what_a_yaml_reader_takes() -> None:
    opening, block, _body = _text().split('---\n', 2)

    assert opening == ''
    fields = dict(line.split(': ', 1) for line in block.splitlines())
    assert list(fields) == ['name', 'description']
    assert fields['name'] == SKILL.parent.name
    for value in fields.values():
        # What would end a plain scalar early, open a comment or make it something else.
        assert ': ' not in value and ' #' not in value and '\t' not in value
        assert value == value.strip() and not value.endswith(':')
        assert value[0] not in '-?:,[]{}#&*!|>\'"%@`'
