"""`keel legend`: what a code of a work register stands for.

Two registers serve these tests. The first is the committed fixture `parser` (nineteen entries),
copied into `tmp_path`; the expected strings are read from its own entries, so a test holds
whatever words the fixture carries. The second is written here, entry by entry, in the
`work-register/v1` format, for the cases the fixture does not hold.
"""

import ast
import importlib
import json
import os
import re
import shutil
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from keel.cli import app

runner = CliRunner()

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
PARSER = TESTS / 'fixtures' / 'work_register' / 'parser'
CLI_REFERENCE = REPO / 'docs' / 'cli-reference.md'

SCHEMA = 'work-register/v1'
ENTRY_ID = re.compile(r'\d{8}T\d{9}Z-[a-z]+-[0-9a-f]{8}')
# A moment long before any run of the suite: a file this old is no write in progress.
LONG_AGO = datetime(2026, 11, 1, tzinfo=UTC).timestamp()


# --- the registers -------------------------------------------------------------------------------


class _Register:
    """Writes entries in the `work-register/v1` format, one file each, at given times."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self._written = 0

    def add(self, stamp: str, kind: str, *, program: str = 'PARSE', **fields) -> str:
        """Write one entry; STAMP is its UTC time to the millisecond. Returns the entry's id."""
        self._written += 1
        entry_id = f'{stamp}Z-{kind}-{self._written:08x}'
        entry = {
            'schema': SCHEMA,
            'id': entry_id,
            'kind': kind,
            'program': program,
            'by': 'tokenizer session',
            **fields,
        }
        folder = self.root / program
        (folder / 'entries').mkdir(parents=True, exist_ok=True)
        (folder / 'codes').mkdir(exist_ok=True)
        text = json.dumps(entry, ensure_ascii=False, indent=2) + '\n'
        (folder / 'entries' / f'{entry_id}.json').write_bytes(text.encode('utf-8'))
        if kind in ('series', 'decision'):
            _age(folder / 'codes' / fields['code'])
        return entry_id


def _age(path: Path) -> None:
    """Create PATH when absent and date it long ago."""
    path.touch()
    os.utime(path, (LONG_AGO, LONG_AGO))


def _rules(root: Path, page: Mapping[str, object], labels: Mapping[str, str] | None = None) -> None:
    """Write the register's rules file. A JSON string or number is a TOML one."""
    lines = ['schema = "work-register-rules/v1"', '[page]']
    lines += [f'{key} = {json.dumps(value)}' for key, value in page.items()]
    lines += ['[page.labels]'] if labels else []
    lines += [
        f'{json.dumps(key)} = {json.dumps(text, ensure_ascii=False)}'
        for key, text in (labels or {}).items()
    ]
    (root / 'register.toml').write_bytes(('\n'.join(lines) + '\n').encode('utf-8'))


def _decision(name: str, **more) -> dict:
    return {
        'name': name,
        'context': f'What is settled here is this: {name}.',
        'example': 'The old form accepts a trailing comma and the new one does not.',
        'terms': [{'term': 'form', 'means': 'the way a text is written'}],
        'options': [
            {'label': 'a', 'text': 'Keep the old form.'},
            {'label': 'b', 'text': 'Take the new form.'},
        ],
        'recommendation': {'option': 'a', 'reason': 'Nothing breaks today.'},
        'if_it_waits': 'The second series stops at its third task.',
        **more,
    }


def _written_register(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> _Register:
    """A register with one program and one series, and the commands pointed at it."""
    register = _Register(tmp_path / 'register')
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(register.root))
    register.add(
        '20261201T090000000',
        'program',
        name='Parser rewrite',
        summary='Replaces the hand-written parser by a generated one.',
        governed_by='docs/specs/parser-rewrite.md',
    )
    register.add(
        '20261201T090500000',
        'series',
        code='PARSE-S1',
        name='Grammar file',
        summary='the grammar written down in one file.',
    )
    return register


def _second_program(register: _Register) -> None:
    register.add(
        '20261202T090000000',
        'program',
        program='LEXER',
        name='Lexer cleanup',
        summary='Removes the dead rules of the lexer.',
        governed_by='docs/specs/lexer-cleanup.md',
    )
    register.add(
        '20261202T090500000',
        'series',
        program='LEXER',
        code='LEXER-S1',
        name='Dead rules',
        summary='the rules nothing reaches.',
    )


def _parser_register(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, dict[Path, dict]]:
    """Copy the fixture `parser` into a root of its own; return the root and its entries."""
    assert PARSER.is_dir(), f'the fixture `parser` is missing: {PARSER}'
    found = [path for path in PARSER.rglob('entries') if path.is_dir()]
    assert len(found) == 1, f'expected one entries/ folder under {PARSER}, found {found}'
    root = tmp_path / 'register'
    entries_dir = root / 'PARSE' / 'entries'
    codes_dir = root / 'PARSE' / 'codes'
    entries_dir.mkdir(parents=True)
    codes_dir.mkdir()
    entries: dict[Path, dict] = {}
    for source in sorted(found[0].glob('*.json')):
        target = entries_dir / source.name
        shutil.copyfile(source, target)
        entry = json.loads(target.read_text(encoding='utf-8'))
        entries[target] = entry
        if entry['kind'] in ('series', 'decision'):
            _age(codes_dir / entry['code'])
    assert len(entries) == 19
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(root))
    return root, entries


def _pick(entries: dict[Path, dict], kind: str, **match) -> list[dict]:
    """The entries of KIND whose fields equal MATCH, in writing order."""
    return [
        entry
        for _, entry in sorted(entries.items(), key=lambda item: item[1]['id'])
        if entry['kind'] == kind and all(entry.get(key) == value for key, value in match.items())
    ]


def _names(entries: dict[Path, dict]) -> dict[str, str]:
    return {e['code']: e['name'] for e in entries.values() if 'code' in e and 'name' in e}


def _date(entry: dict) -> str:
    """The date of an entry: `happened_on` when it has one, the day of writing otherwise."""
    stamp = entry['id']
    return entry.get('happened_on') or f'{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}'


def _what_he_said(answer: dict) -> list[str]:
    """The lines of the owner's words, or the place that holds them."""
    said = answer.get('words', '').splitlines()
    if 'words_at' in answer:
        said.append(answer['words_at'])
    return said


# --- running and reading -------------------------------------------------------------------------


def _legend(*args: str, stdin: bytes | None = None):
    return runner.invoke(app, ['legend', *args], input=stdin)


def _lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip()]


def _led_by(text: str, code: str) -> list[str]:
    """The lines whose first code is CODE."""
    any_code = re.compile(r'(?<![\w-])(?:[A-Z][A-Z0-9]*-[SD]\d+|G-14)(?!\w)')
    found = []
    for line in _lines(text):
        first = any_code.search(line)
        if first is not None and first.group() == code:
            found.append(line)
    return found


def _is_reference_line(line: str, root: Path, prefix: str, name: str) -> bool:
    """The program's prefix and name, its page's path, and the command that prints any code."""
    page = (root / prefix / 'STATUS.md').as_posix()
    line = line.replace('\\', '/')
    beside_the_path = line.replace(page, '')
    return (
        page in line
        and re.search(rf'\b{prefix}\b', beside_the_path) is not None
        and name in beside_the_path
        and 'keel legend' in beside_the_path
    )


def _text_file(tmp_path: Path, text: str | bytes, name: str = 'report.md') -> str:
    path = tmp_path / name
    path.write_bytes(text if isinstance(text, bytes) else text.encode('utf-8'))
    return str(path)


# --- with codes: decisions -----------------------------------------------------------------------


def test_an_answered_decision_prints_in_full_with_its_answer(tmp_path, monkeypatch) -> None:
    _, entries = _parser_register(tmp_path, monkeypatch)
    (decision,) = _pick(entries, 'decision', code='PARSE-D2')
    (answer,) = _pick(entries, 'answer', decision='PARSE-D2')

    result = _legend('PARSE-D2')

    assert result.exit_code == 0, result.output
    out = result.stdout
    assert any('PARSE-D2' in line and decision['name'] in line for line in _lines(out))
    # the decision's own text, as the page prints it in full
    for text in (decision['context'], decision['example'], decision['if_it_waits']):
        assert text in out
    for option in decision['options']:
        assert f'({option["label"]}) {option["text"]}' in out
    assert decision['recommendation']['reason'] in out
    for item in decision['terms']:
        assert item['term'] in out
        assert item['means'] in out
    if 'risk' in decision:
        assert decision['risk'] in out
    # how it stands: the chosen option as the answer holds it, his words, the date
    assert 'answered' in out.lower()
    assert answer['option_text'] in out
    for said in _what_he_said(answer):
        assert said in out
    assert _date(answer) == '2026-12-24'
    assert '2026-12-24' in out


def test_a_decision_prints_the_ids_of_the_entries_it_shows(tmp_path, monkeypatch) -> None:
    _, entries = _parser_register(tmp_path, monkeypatch)
    (decision,) = _pick(entries, 'decision', code='PARSE-D2')
    (answer,) = _pick(entries, 'answer', decision='PARSE-D2')

    result = _legend('PARSE-D2')

    assert result.exit_code == 0, result.output
    assert set(ENTRY_ID.findall(result.stdout)) == {decision['id'], answer['id']}


def test_a_decision_prints_the_text_the_page_prints_in_full(tmp_path, monkeypatch) -> None:
    root, _ = _parser_register(tmp_path, monkeypatch)
    # The question is old on any day this runs, so the text carries the mark of an old one.
    _rules(root, {'stale_days': 1})
    status = runner.invoke(app, ['status', 'PARSE'])
    assert status.exit_code == 0, status.output
    page = status.stdout.splitlines()
    starts = [i for i, line in enumerate(page) if line.startswith('### PARSE-D3 ')]
    assert len(starts) == 1, 'the page does not print PARSE-D3 in full'
    block: list[str] = []
    for line in page[starts[0] + 1 :]:
        if line.startswith('#'):
            break
        block.append(line)
    full_form = '\n'.join(block).strip('\n')
    assert 'Example' in full_form

    result = _legend('PARSE-D3')

    assert result.exit_code == 0, result.output
    assert full_form in result.stdout


def test_a_returned_decision_prints_the_owners_words_or_their_place(tmp_path, monkeypatch) -> None:
    _, entries = _parser_register(tmp_path, monkeypatch)
    (decision,) = _pick(entries, 'decision', code='PARSE-D4')
    (answer,) = _pick(entries, 'answer', decision='PARSE-D4')
    assert answer['outcome'] == 'returned'

    result = _legend('PARSE-D4')

    assert result.exit_code == 0, result.output
    assert decision['context'] in result.stdout
    assert 'returned' in result.stdout.lower()
    assert _what_he_said(answer)
    for said in _what_he_said(answer):
        assert said in result.stdout


def test_a_withdrawn_decision_still_prints_in_full(tmp_path, monkeypatch) -> None:
    _, entries = _parser_register(tmp_path, monkeypatch)
    (decision,) = _pick(entries, 'decision', code='PARSE-D6')

    result = _legend('PARSE-D6')

    assert result.exit_code == 0, result.output
    assert decision['context'] in result.stdout
    assert 'withdrawn' in result.stdout.lower()


def test_an_answer_that_names_the_place_of_the_words_prints_the_place(
    tmp_path, monkeypatch
) -> None:
    register = _written_register(tmp_path, monkeypatch)
    register.add('20261203T090000000', 'decision', code='PARSE-D1', **_decision('Form of a rule'))
    register.add(
        '20261204T090000000',
        'answer',
        decision='PARSE-D1',
        outcome='chosen',
        option='b',
        option_text='Take the new form.',
        words_at='docs/requirements.md:41',
    )

    result = _legend('PARSE-D1')

    assert result.exit_code == 0, result.output
    assert 'docs/requirements.md:41' in result.stdout
    assert '2026-12-04' in result.stdout


def test_the_chosen_text_is_the_one_the_answer_holds(tmp_path, monkeypatch) -> None:
    register = _written_register(tmp_path, monkeypatch)
    register.add('20261203T090000000', 'decision', code='PARSE-D1', **_decision('Form of a rule'))
    held = 'Keep the old form until the emitter lands.'
    register.add(
        '20261204T090000000',
        'answer',
        decision='PARSE-D1',
        outcome='chosen',
        option='a',
        option_text=held,
        words='Pode manter a forma antiga.',
    )

    in_full = _legend('PARSE-D1')
    in_a_line = _legend('--for', _text_file(tmp_path, 'See PARSE-D1.\n'))

    assert in_full.exit_code == 0, in_full.output
    assert held in in_full.stdout
    assert in_a_line.exit_code == 0, in_a_line.output
    (line,) = _led_by(in_a_line.stdout, 'PARSE-D1')
    assert held in line


def test_an_answer_of_other_prints_the_text_of_the_answer(tmp_path, monkeypatch) -> None:
    register = _written_register(tmp_path, monkeypatch)
    register.add('20261203T090000000', 'decision', code='PARSE-D1', **_decision('Form of a rule'))
    answer = {
        'decision': 'PARSE-D1',
        'outcome': 'chosen',
        'option': 'other',
        'text': 'Drop both forms and use a table.',
        'words': 'Nenhuma das duas: use uma tabela.',
    }
    source = _text_file(tmp_path, json.dumps(answer, ensure_ascii=False), 'answer.json')
    recorded = runner.invoke(app, ['record', 'PARSE', 'answer', '--from', source, '--by', 'x'])
    assert recorded.exit_code == 0, recorded.output

    in_full = _legend('PARSE-D1')
    in_a_line = _legend('--for', _text_file(tmp_path, 'See PARSE-D1.\n'))

    assert in_full.exit_code == 0, in_full.output
    assert 'Drop both forms and use a table.' in in_full.stdout
    assert 'Nenhuma das duas: use uma tabela.' in in_full.stdout
    (line,) = _led_by(in_a_line.stdout, 'PARSE-D1')
    assert 'Drop both forms and use a table.' in line


# --- with codes: the program, series, terms, voided codes ----------------------------------------


def test_a_prefix_prints_its_program(tmp_path, monkeypatch) -> None:
    root, entries = _parser_register(tmp_path, monkeypatch)
    (program,) = _pick(entries, 'program')

    result = _legend('PARSE')

    assert result.exit_code == 0, result.output
    for field in ('name', 'summary', 'governed_by'):
        assert program[field] in result.stdout
    assert set(ENTRY_ID.findall(result.stdout)) == {program['id']}
    assert _is_reference_line(_lines(result.stdout)[-1], root, 'PARSE', 'Parser rewrite')


@pytest.mark.parametrize(('code', 'states'), [('PARSE-S1', 2), ('PARSE-S2', 2)])
def test_a_series_prints_with_each_state_it_had(tmp_path, monkeypatch, code, states) -> None:
    _, entries = _parser_register(tmp_path, monkeypatch)
    (series,) = _pick(entries, 'series', code=code)
    had = _pick(entries, 'state', series=code)
    assert len(had) == states

    result = _legend(code)

    assert result.exit_code == 0, result.output
    out = result.stdout
    assert any(code in line and series['name'] in line for line in _lines(out))
    assert series['summary'] in out
    for entry in had:
        assert entry['state'] in out.lower()
        assert _date(entry) in out
        assert entry['evidence'] in out
        if 'note' in entry:
            assert entry['note'] in out
    assert set(ENTRY_ID.findall(out)) == {series['id'], *(entry['id'] for entry in had)}


def test_a_series_prints_its_spec(tmp_path, monkeypatch) -> None:
    register = _written_register(tmp_path, monkeypatch)
    register.add(
        '20261203T090000000',
        'series',
        code='PARSE-S2',
        name='Tokenizer',
        summary='the tokenizer generated from the grammar file.',
        spec='docs/specs/tokenizer.md',
    )

    result = _legend('PARSE-S2')

    assert result.exit_code == 0, result.output
    assert 'docs/specs/tokenizer.md' in result.stdout


def test_a_state_recorded_late_is_dated_when_it_happened(tmp_path, monkeypatch) -> None:
    register = _written_register(tmp_path, monkeypatch)
    register.add(
        '20261210T090000000',
        'state',
        series='PARSE-S1',
        state='active',
        evidence='example/parser#7',
        happened_on='2026-11-17',
    )

    result = _legend('PARSE-S1')

    assert result.exit_code == 0, result.output
    assert '2026-11-17' in result.stdout
    assert '2026-12-10' not in result.stdout


def test_a_term_prints_its_name_and_the_document_that_defines_it(tmp_path, monkeypatch) -> None:
    _, entries = _parser_register(tmp_path, monkeypatch)
    (term,) = _pick(entries, 'term', code='G-14')

    result = _legend('G-14')

    assert result.exit_code == 0, result.output
    assert any('G-14' in line and term['name'] in line for line in _lines(result.stdout))
    assert term['where'] in result.stdout


def test_a_term_is_looked_for_in_every_program(tmp_path, monkeypatch) -> None:
    register = _written_register(tmp_path, monkeypatch)
    _second_program(register)
    register.add(
        '20261203T090000000',
        'term',
        code='R-2',
        name='No trailing comma',
        where='docs/grammar.md',
    )
    register.add(
        '20261203T090500000',
        'term',
        program='LEXER',
        code='R-2',
        name='No empty token',
        where='docs/lexer.md',
    )

    result = _legend('R-2')

    assert result.exit_code == 0, result.output
    for text in ('No trailing comma', 'docs/grammar.md', 'No empty token', 'docs/lexer.md'):
        assert text in result.stdout


@pytest.mark.parametrize('named_by', ['code', 'id'])
def test_a_voided_code_prints_that_it_was_voided_when_and_why(
    tmp_path, monkeypatch, named_by
) -> None:
    register = _written_register(tmp_path, monkeypatch)
    entry_id = register.add(
        '20261203T090000000', 'decision', code='PARSE-D1', **_decision('Form of a rule')
    )
    register.add(
        '20261205T090000000',
        'correction',
        replaces='PARSE-D1' if named_by == 'code' else entry_id,
        reason='Asked twice; the first question stands.',
    )

    result = _legend('PARSE-D1')

    assert result.exit_code == 0, result.output
    assert 'PARSE-D1' in result.stdout
    assert 'void' in result.stdout.lower()
    assert '2026-12-05' in result.stdout
    assert 'Asked twice; the first question stands.' in result.stdout


def test_a_code_voided_before_it_had_an_entry_prints_why(tmp_path, monkeypatch) -> None:
    register = _written_register(tmp_path, monkeypatch)
    _age(register.root / 'PARSE' / 'codes' / 'PARSE-D1')
    register.add(
        '20261205T090000000',
        'correction',
        replaces='PARSE-D1',
        reason='The writer stopped before the entry.',
    )

    result = _legend('PARSE-D1')

    assert result.exit_code == 0, result.output
    assert 'void' in result.stdout.lower()
    assert 'The writer stopped before the entry.' in result.stdout


def test_the_dates_are_taken_at_the_offset_of_the_rules(tmp_path, monkeypatch) -> None:
    register = _written_register(tmp_path, monkeypatch)
    _rules(register.root, {'utc_offset': '-03:00'})
    # Each date that has to be printed belongs to an entry written at 01:30 UTC on the next day.
    state = {'series': 'PARSE-S1', 'state': 'active', 'evidence': 'example/parser#7'}
    register.add('20261203T013000000', 'state', **state)
    register.add('20261205T013000000', 'decision', code='PARSE-D1', **_decision('Form of a rule'))
    register.add(
        '20261207T013000000',
        'answer',
        decision='PARSE-D1',
        outcome='chosen',
        option='b',
        option_text='Take the new form.',
        words='Pode mudar.',
    )
    register.add('20261208T120000000', 'decision', code='PARSE-D2', **_decision('Form of a name'))
    register.add('20261211T013000000', 'correction', replaces='PARSE-D2', reason='Asked twice.')

    result = _legend('PARSE-S1', 'PARSE-D1', 'PARSE-D2')

    assert result.exit_code == 0, result.output
    printed = set(re.findall(r'\d{4}-\d{2}-\d{2}', result.stdout))
    assert {'2026-12-02', '2026-12-04', '2026-12-06', '2026-12-10'} <= printed
    assert not {'2026-12-03', '2026-12-05', '2026-12-07', '2026-12-11'} & printed


# --- with codes: what cannot be resolved ---------------------------------------------------------


@pytest.mark.parametrize('code', ['PARSE-D9', 'PARSE-S9', 'OTHER-D1', 'Q-7'])
def test_a_code_the_register_does_not_hold_prints_one_line_and_exits_1(
    tmp_path, monkeypatch, code
) -> None:
    _parser_register(tmp_path, monkeypatch)

    result = _legend(code)

    assert result.exit_code == 1, result.output
    # one line only: no reference line when no code was printed
    (line,) = _lines(result.output)
    assert code in line


def test_a_missing_code_does_not_hide_the_ones_the_register_holds(tmp_path, monkeypatch) -> None:
    root, entries = _parser_register(tmp_path, monkeypatch)
    names = _names(entries)

    result = _legend('PARSE-S1', 'PARSE-D9', 'PARSE-D2')

    assert result.exit_code == 1, result.output
    assert names['PARSE-S1'] in result.stdout
    assert names['PARSE-D2'] in result.stdout
    assert len([line for line in _lines(result.stdout) if 'PARSE-D9' in line]) == 1
    assert _is_reference_line(_lines(result.stdout)[-1], root, 'PARSE', 'Parser rewrite')


def _without_a_field(raw: bytes) -> bytes:
    entry = json.loads(raw)
    del entry['example']
    return json.dumps(entry, ensure_ascii=False).encode('utf-8')


def _of_an_unknown_schema(raw: bytes) -> bytes:
    return raw.replace(b'work-register/v1', b'work-register/v9')


def _cut_short(raw: bytes) -> bytes:
    return raw.rstrip()[:-1]


def _not_utf8(raw: bytes) -> bytes:
    return raw + b'\xff'


@pytest.mark.parametrize('damage', [_without_a_field, _of_an_unknown_schema, _cut_short, _not_utf8])
def test_a_code_whose_entry_cannot_be_read_prints_the_file_and_exits_1(
    tmp_path, monkeypatch, damage
) -> None:
    _, entries = _parser_register(tmp_path, monkeypatch)
    (path,) = [
        path
        for path, entry in entries.items()
        if entry['kind'] == 'decision' and entry['code'] == 'PARSE-D5'
    ]
    path.write_bytes(damage(path.read_bytes()))

    result = _legend('PARSE-D5')

    assert result.exit_code == 1, result.output
    assert 'PARSE-D5' in result.stdout
    assert path.stem in result.stdout


# --- with codes: the reference line --------------------------------------------------------------


def test_the_output_ends_with_one_reference_line(tmp_path, monkeypatch) -> None:
    root, _ = _parser_register(tmp_path, monkeypatch)

    result = _legend('PARSE-S1', 'PARSE-D2', 'G-14')

    assert result.exit_code == 0, result.output
    lines = _lines(result.stdout)
    assert _is_reference_line(lines[-1], root, 'PARSE', 'Parser rewrite'), lines[-1]
    assert len([line for line in lines if 'STATUS.md' in line]) == 1


def test_each_program_whose_code_was_printed_has_its_reference_line(tmp_path, monkeypatch) -> None:
    register = _written_register(tmp_path, monkeypatch)
    _second_program(register)

    both = _legend('PARSE-S1', 'LEXER-S1')
    one = _legend('LEXER-S1')

    assert both.exit_code == 0, both.output
    last_two = _lines(both.stdout)[-2:]
    for prefix, name in (('PARSE', 'Parser rewrite'), ('LEXER', 'Lexer cleanup')):
        found = [line for line in last_two if _is_reference_line(line, register.root, prefix, name)]
        assert len(found) == 1, last_two
    assert one.exit_code == 0, one.output
    assert len([line for line in _lines(one.stdout) if 'STATUS.md' in line]) == 1
    assert _is_reference_line(_lines(one.stdout)[-1], register.root, 'LEXER', 'Lexer cleanup')


# --- with --for ----------------------------------------------------------------------------------


def test_for_prints_a_line_per_code_cited_and_lists_the_missing_one_apart(
    tmp_path, monkeypatch
) -> None:
    _, entries = _parser_register(tmp_path, monkeypatch)
    names = _names(entries)
    (answer,) = _pick(entries, 'answer', decision='PARSE-D2')
    text = (
        'The package is settled (PARSE-D2) and PARSE-S2 is running.\n'
        'PARSE-D3 waits, under rule G-14 of the grammar; PARSE-D9 is new.\n'
    )

    result = _legend('--for', _text_file(tmp_path, text))

    assert result.exit_code == 1, result.output
    cited = ('PARSE-D2', 'PARSE-S2', 'PARSE-D3', 'G-14')
    for code in cited:
        (line,) = _led_by(result.stdout, code)
        assert names[code] in line
    (decided,) = _led_by(result.stdout, 'PARSE-D2')
    assert 'answered' in decided.lower()
    assert answer['option_text'] in decided
    (missing,) = [line for line in _lines(result.stdout) if 'PARSE-D9' in line]
    assert not any(code in missing for code in cited)
    last = _lines(result.stdout)[-1]
    assert last != missing
    assert not any(code in last for code in cited)
    assert re.search(r'\bPARSE\b', last)
    assert re.search(r'\b1\b', last), 'the last line does not count the one term'
    assert 'label' in last.lower(), 'the last line does not say other labels are not checked'


def test_for_says_how_each_code_stands(tmp_path, monkeypatch) -> None:
    _, entries = _parser_register(tmp_path, monkeypatch)
    names = _names(entries)
    stands = {
        'PARSE-S1': 'done',
        'PARSE-S2': 'active',
        'PARSE-S3': 'planned',
        'PARSE-D1': 'answered',
        'PARSE-D2': 'answered',
        'PARSE-D4': 'returned',
        'PARSE-D6': 'withdrawn',
    }

    result = _legend('--for', _text_file(tmp_path, '\n'.join(stands) + '\n'))

    assert result.exit_code == 0, result.output
    for code, word in stands.items():
        (line,) = _led_by(result.stdout, code)
        assert names[code] in line
        assert word in line.replace(names[code], '').lower(), line
    for code in ('PARSE-D1', 'PARSE-D2'):
        (answer,) = _pick(entries, 'answer', decision=code)
        (line,) = _led_by(result.stdout, code)
        assert answer['option_text'] in line


def test_for_resolves_a_voided_code(tmp_path, monkeypatch) -> None:
    register = _written_register(tmp_path, monkeypatch)
    register.add('20261203T090000000', 'decision', code='PARSE-D1', **_decision('Form of a rule'))
    register.add('20261205T090000000', 'correction', replaces='PARSE-D1', reason='Asked twice.')

    result = _legend('--for', _text_file(tmp_path, 'See PARSE-D1.\n'))

    assert result.exit_code == 0, result.output
    (line,) = _led_by(result.stdout, 'PARSE-D1')
    assert 'void' in line.lower()


def test_for_finds_a_code_beside_punctuation_and_lists_it_once(tmp_path, monkeypatch) -> None:
    _parser_register(tmp_path, monkeypatch)
    text = '- **PARSE-D2**: see `PARSE-S1`, (PARSE-D3) and "G-14".\n\nPARSE-D2 again; G-14, too.\n'

    result = _legend('--for', _text_file(tmp_path, text))

    assert result.exit_code == 0, result.output
    for code in ('PARSE-D2', 'PARSE-S1', 'PARSE-D3', 'G-14'):
        assert len(_led_by(result.stdout, code)) == 1, code


def test_for_reads_the_whole_number_of_a_code(tmp_path, monkeypatch) -> None:
    _parser_register(tmp_path, monkeypatch)

    result = _legend('--for', _text_file(tmp_path, 'See PARSE-D21.\n'))

    assert result.exit_code == 1, result.output
    assert len(_led_by(result.stdout, 'PARSE-D21')) == 1
    assert not _led_by(result.stdout, 'PARSE-D2')


@pytest.mark.parametrize(
    'text',
    [
        '',
        'Nothing is cited here.\n',
        'Another shape: FM-3, PARSE-X4, PARSE-7.\n',
        'Another program: OTHER-D1, XPARSE-D2.\n',
        'Not the whole word: G-145, AG-14.\n',
    ],
    ids=['empty', 'no-code', 'other-shape', 'other-prefix', 'part-of-a-word'],
)
def test_for_a_text_that_cites_no_code_prints_only_the_last_line(
    tmp_path, monkeypatch, text
) -> None:
    _parser_register(tmp_path, monkeypatch)

    result = _legend('--for', _text_file(tmp_path, text))

    assert result.exit_code == 0, result.output
    (last,) = _lines(result.stdout)
    assert re.search(r'\bPARSE\b', last)
    assert re.search(r'\b1\b', last)
    assert 'label' in last.lower()


def test_the_last_line_names_every_program_and_counts_the_terms(tmp_path, monkeypatch) -> None:
    register = _written_register(tmp_path, monkeypatch)
    _second_program(register)
    for number, program in enumerate(('PARSE', 'PARSE', 'LEXER'), start=1):
        register.add(
            f'20261203T09000000{number}',
            'term',
            program=program,
            code=f'R-{number}',
            name=f'Rule number {number}',
            where='docs/grammar.md',
        )

    result = _legend('--for', _text_file(tmp_path, 'Nothing is cited here.\n'))

    assert result.exit_code == 0, result.output
    (last,) = _lines(result.stdout)
    assert re.search(r'\bPARSE\b', last)
    assert re.search(r'\bLEXER\b', last)
    assert re.search(r'\b3\b', last)


@pytest.mark.parametrize('damage', [_without_a_field, _cut_short])
def test_for_prints_the_file_of_a_code_whose_entry_cannot_be_read(
    tmp_path, monkeypatch, damage
) -> None:
    _, entries = _parser_register(tmp_path, monkeypatch)
    (path,) = [path for path, entry in entries.items() if entry.get('code') == 'PARSE-D5']
    path.write_bytes(damage(path.read_bytes()))

    result = _legend('--for', _text_file(tmp_path, 'See PARSE-D5 and PARSE-S1.\n'))

    assert result.exit_code == 1, result.output
    (line,) = _led_by(result.stdout, 'PARSE-D5')
    assert path.stem in line
    (other,) = _led_by(result.stdout, 'PARSE-S1')
    assert _names(entries)['PARSE-S1'] in other


def test_for_prints_no_reference_line(tmp_path, monkeypatch) -> None:
    _parser_register(tmp_path, monkeypatch)

    result = _legend('--for', _text_file(tmp_path, 'See PARSE-D2.\n'))

    assert result.exit_code == 0, result.output
    assert _led_by(result.stdout, 'PARSE-D2')
    assert 'STATUS.md' not in result.stdout


@pytest.mark.parametrize('mark', [b'', b'\xef\xbb\xbf'], ids=['plain', 'byte-order-mark'])
def test_for_reads_utf8_from_a_file_and_from_standard_input(tmp_path, monkeypatch, mark) -> None:
    _parser_register(tmp_path, monkeypatch)
    raw = mark + 'PARSE-D2: a decisão está tomada; não há mais dúvida sobre G-14.\n'.encode()

    from_file = _legend('--for', _text_file(tmp_path, raw))
    from_stdin = _legend('--for', '-', stdin=raw)

    assert from_file.exit_code == 0, from_file.output
    assert len(_led_by(from_file.stdout, 'PARSE-D2')) == 1
    assert len(_led_by(from_file.stdout, 'G-14')) == 1
    assert from_stdin.exit_code == 0, from_stdin.output
    assert from_stdin.stdout == from_file.stdout


@pytest.mark.parametrize('source', ['file', 'standard input'])
def test_for_refuses_a_text_that_is_not_utf8(tmp_path, monkeypatch, source) -> None:
    _parser_register(tmp_path, monkeypatch)
    raw = 'See PARSE-D2.\n'.encode('utf-16')

    if source == 'file':
        result = _legend('--for', _text_file(tmp_path, raw))
    else:
        result = _legend('--for', '-', stdin=raw)

    assert result.exit_code == 2, result.output
    assert 'UTF-8' in result.output


def test_for_a_file_that_cannot_be_read_exits_2(tmp_path, monkeypatch) -> None:
    _parser_register(tmp_path, monkeypatch)

    result = _legend('--for', str(tmp_path / 'absent.md'))

    assert result.exit_code == 2, result.output
    assert 'absent.md' in result.output


# --- the labels ----------------------------------------------------------------------------------


def _default_labels(root: Path) -> dict[str, str]:
    """The labels in force where the rules file sets none, as `read_rules` gives them."""
    found = importlib.import_module('keel.work_register_store').read_rules(root)
    if isinstance(found, Mapping) and 'page.labels' in found:
        return dict(found['page.labels'])
    for part in ('page', 'labels'):
        found = found[part] if isinstance(found, Mapping) else getattr(found, part)
    return dict(found)


def _disguise(label: str) -> str:
    """The label with each letter in its full-width form, its placeholders left as they are."""
    placeholder = re.compile(r'(\{[^{}]*\}|%\(\w+\)[sd]|%[sd]|\$\{\w+\}|\$\w+)')
    return ''.join(
        part
        if placeholder.fullmatch(part)
        else re.sub(r'[A-Za-z]', lambda found: chr(ord(found.group()) + 0xFEE0), part)
        for part in placeholder.split(label)
    )


def _register_in_z(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, str]:
    """A register in which every word the sessions wrote starts with z, and the entry id of its
    one damaged file, which held PARSE-D6."""
    register = _Register(tmp_path / 'register')
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(register.root))
    question = {
        'context': 'Zontext.',
        'example': 'Zample.',
        'terms': [{'term': 'zerm', 'means': 'zeans'}],
        'options': [{'label': 'a', 'text': 'Zone.'}, {'label': 'b', 'text': 'Ztwo.'}],
        'recommendation': {'option': 'a', 'reason': 'Zeason.'},
        'if_it_waits': 'Zaits.',
        'risk': 'Zisk.',
        'cites': {'document': 'zocs/zspec', 'label': 'zq 1'},
    }
    unadvised = {
        **question,
        'recommendation': {'option': 'none', 'reason': 'Zeason.'},
        'blocks': ['PARSE-S1'],
    }
    grammar = {'code': 'PARSE-S1', 'name': 'Zarn', 'summary': 'zarn zil.', 'spec': 'zocs/zarn'}
    planned = {'code': 'PARSE-S2', 'name': 'Zurn', 'summary': 'zurn zil.'}
    state = {'series': 'PARSE-S1', 'evidence': 'zex#1'}
    chosen = {'decision': 'PARSE-D1', 'outcome': 'chosen', 'words': 'Zwords.'}
    returned = {'decision': 'PARSE-D2', 'outcome': 'returned', 'words_at': 'zocs/zords:4'}
    withdrawn = {'decision': 'PARSE-D5', 'outcome': 'withdrawn', 'reason': 'Zreason.'}
    entries: list[tuple[str, str, dict]] = [
        ('01T09', 'program', {'name': 'Zorb', 'summary': 'Zeffa zil.', 'governed_by': 'zocs/z'}),
        ('01T10', 'series', grammar),
        ('01T11', 'series', planned),
        ('02T09', 'state', {**state, 'state': 'active', 'happened_on': '2026-11-30'}),
        ('03T09', 'state', {**state, 'state': 'active', 'note': 'Zote.'}),
        ('04T09', 'state', {**state, 'state': 'waiting', 'note': 'Zote.'}),
        ('05T09', 'decision', {'code': 'PARSE-D1', 'name': 'Zfirst', **question}),
        ('05T10', 'answer', {**chosen, 'option': 'a', 'option_text': 'Zone.'}),
        ('06T09', 'decision', {'code': 'PARSE-D2', 'name': 'Zsecond', **question}),
        ('06T10', 'answer', returned),
        ('07T09', 'decision', {'code': 'PARSE-D3', 'name': 'Zthird', **question}),
        ('07T10', 'correction', {'replaces': 'PARSE-D3', 'reason': 'Zoid.'}),
        ('08T09', 'decision', {'code': 'PARSE-D4', 'name': 'Zfourth', **unadvised}),
        ('09T09', 'decision', {'code': 'PARSE-D5', 'name': 'Zfifth', **question}),
        ('09T10', 'answer', withdrawn),
        ('10T09', 'term', {'code': 'G-14', 'name': 'Zule', 'where': 'zocs/zrammar'}),
        ('11T09', 'decision', {'code': 'PARSE-D6', 'name': 'Zsixth', **question}),
    ]
    for at, kind, fields in entries:
        last = register.add(f'202612{at}0000000', kind, by='zed', **fields)
    path = register.root / 'PARSE' / 'entries' / f'{last}.json'
    path.write_bytes(_cut_short(path.read_bytes()))
    return register.root, last


@pytest.mark.parametrize('form', ['codes', 'for'])
def test_with_every_label_overridden_no_default_label_remains(tmp_path, monkeypatch, form) -> None:
    root, damaged = _register_in_z(tmp_path, monkeypatch)
    codes = [f'PARSE-{code}' for code in ('S1', 'S2', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6', 'D9')]
    codes += ['PARSE', 'G-14']
    text = _text_file(tmp_path, ' '.join(codes))
    arguments = codes if form == 'codes' else ['--for', text]
    held = ('PARSE-D3', 'PARSE-D9', 'Zarn', 'Zurn', 'Zone.', 'Zule', damaged)
    # exit 1: PARSE-D9 is not in the register and the entry of PARSE-D6 cannot be read
    by_default = _legend(*arguments)
    assert by_default.exit_code == 1, by_default.output
    assert not [part for part in held if part not in by_default.stdout]

    labels = {key: _disguise(label) for key, label in _default_labels(root).items()}
    _rules(root, {}, labels)
    result = _legend(*arguments)

    assert result.exit_code == 1, result.output
    out = result.stdout.replace('\\', '/')
    assert not [part for part in held if part not in out]
    assert re.search('[\uff21-\uff5a]', out), 'no label is printed'
    # what is no label: the path of the page, the ids and the names of the files
    out = out.replace((root / 'PARSE' / 'STATUS.md').as_posix(), '').replace(root.as_posix(), '')
    out = re.sub(rf'(entries/)?{ENTRY_ID.pattern}(\.json)?', '', out)
    commands = {'PARSE', 'UTC', 'keel', 'status', 'legend', 'all', 'code'}
    words = set(re.findall(r'[A-Za-z]{2,}', out))
    left = sorted(word for word in words - commands if word[0] not in 'zZ')
    assert not left, f'default labels remain in the legend: {left}\n{result.stdout}'


# --- a register with problems --------------------------------------------------------------------


def _with_two_problems(register: _Register) -> None:
    """A code file with no entry and a temporary file, both long past their minute."""
    program = register.root / 'PARSE'
    _age(program / 'codes' / 'PARSE-D7')
    _age(program / 'entries' / '.20261203T090000000Z-decision-0000abcd.tmp')


def _problem_lines(stderr: str) -> list[str]:
    return [line for line in _lines(stderr) if 'keel status PARSE' in line]


@pytest.mark.parametrize('command', ['record', 'status', 'status-one', 'legend', 'legend-for'])
def test_a_register_with_problems_is_said_in_one_line_and_changes_no_exit_code(
    tmp_path, monkeypatch, command
) -> None:
    register = _written_register(tmp_path, monkeypatch)
    term = {'code': 'G-14', 'name': 'No trailing comma', 'where': 'docs/grammar.md'}
    arguments = {
        'record': [
            'record',
            'PARSE',
            'term',
            '--from',
            _text_file(tmp_path, json.dumps(term), 'term.json'),
            '--by',
            'tokenizer session',
        ],
        'status': ['status'],
        'status-one': ['status', 'PARSE'],
        'legend': ['legend', 'PARSE-S1'],
        'legend-for': ['legend', '--for', _text_file(tmp_path, 'See PARSE-S1.\n')],
    }[command]
    _with_two_problems(register)

    result = runner.invoke(app, arguments)

    assert result.exit_code == 0, result.output
    (line,) = _problem_lines(result.stderr)
    assert re.search(r'\b2\b', line), line


def test_a_missing_code_still_exits_1_in_a_register_with_problems(tmp_path, monkeypatch) -> None:
    register = _written_register(tmp_path, monkeypatch)
    _with_two_problems(register)

    result = _legend('PARSE-D9')

    assert result.exit_code == 1, result.output
    assert 'PARSE-D9' in result.stdout
    assert len(_problem_lines(result.stderr)) == 1


def test_a_register_without_problems_says_nothing_on_standard_error(tmp_path, monkeypatch) -> None:
    _parser_register(tmp_path, monkeypatch)

    result = _legend('PARSE-D2')

    assert result.exit_code == 0, result.output
    assert result.stderr == ''


# --- not runnable, portability, reference --------------------------------------------------------


@pytest.mark.parametrize('arguments', [['PARSE-D2'], ['--for', '-']], ids=['code', 'for'])
def test_off_exits_2(monkeypatch, arguments) -> None:
    monkeypatch.setenv('KEEL_WORK_REGISTER', 'off')

    result = _legend(*arguments, stdin=b'See PARSE-D2.\n')

    assert result.exit_code == 2, result.output
    # an unknown command exits 2 as well; the refusal names the variable that turned it off
    assert 'KEEL_WORK_REGISTER' in result.output


def _refused_to_run(result) -> None:
    """Exit 2 with a message, from the command: one that does not exist exits 2 as well."""
    assert 'legend' in {command.name for command in app.registered_commands}
    assert result.exit_code == 2, result.output
    assert result.output.strip()


@pytest.mark.parametrize('both', [False, True], ids=['neither', 'both'])
def test_codes_or_a_text_and_not_both_nor_neither(tmp_path, monkeypatch, both) -> None:
    _written_register(tmp_path, monkeypatch)
    text = _text_file(tmp_path, 'See PARSE-S1.\n')

    result = _legend(*(['PARSE-S1', '--for', text] if both else []))

    _refused_to_run(result)
    assert 'Grammar file' not in result.output, 'a refused run prints no legend'


@pytest.mark.parametrize('arguments', [['PARSE-S1'], ['--for', '-']], ids=['code', 'for'])
def test_a_missing_root_exits_2_and_is_not_created(tmp_path, monkeypatch, arguments) -> None:
    root = tmp_path / 'register'
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(root))

    result = _legend(*arguments, stdin=b'See PARSE-S1.\n')

    _refused_to_run(result)
    assert not root.exists()


def _tied_to_one_system(source: str) -> list[str]:
    """What in SOURCE branches on the operating system or spells a path with backslashes."""
    found = re.findall(r'\bsys\.platform\b|\bos\.name\b', source)
    tree = ast.parse(source)
    in_a_pattern = {
        id(inner)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == 're'
        for inner in ast.walk(node)
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            names = {alias.name for alias in node.names}
            if (node.module == 'sys' and 'platform' in names) or (
                node.module == 'os' and 'name' in names
            ):
                found.append(f'from {node.module} import, line {node.lineno}')
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in in_a_pattern
            # a lone backslash, or one between two names; an escape of a regular expression
            # (one letter after the backslash) is neither
            and (node.value == '\\' or re.search(r'[\w.~]\\\w{2,}', node.value))
        ):
            found.append(f'backslash separator, line {node.lineno}')
    return found


@pytest.mark.parametrize('module', ['work_register', 'work_register_store', 'work_status'])
def test_no_module_of_the_register_is_tied_to_one_system(module) -> None:
    path = REPO / 'src' / 'keel' / f'{module}.py'
    assert path.is_file(), f'{path} does not exist'
    # the search bites before its silence counts
    assert _tied_to_one_system("import os\nif os.name == 'nt':\n    pass\n")
    assert _tied_to_one_system("import sys\nWINDOWS = sys.platform == 'win32'\n")
    assert _tied_to_one_system(r"FOLDER = 'entries\\codes'")
    assert _tied_to_one_system(r"SEPARATOR = '\\'")

    assert _tied_to_one_system(path.read_text(encoding='utf-8')) == []


def test_the_command_reference_names_the_command() -> None:
    rows = [
        line
        for line in CLI_REFERENCE.read_text(encoding='utf-8').splitlines()
        if line.startswith('| `keel legend')
    ]
    assert len(rows) == 1, rows
    assert '--for' in rows[0]
