"""`keel record`: the write of one entry of a work register.

Most tests run the command and read the files it leaves. Three names of the package are fixed here,
each used through one helper below: `work_register.fold(folder, clock)`, whose result has a list
`problems`; `work_register_store.write_entry(root, program, kind, fields, by=, clock=)`, whose
result has an `id` and a `code`; and `work_register_store.take_code(folder, kind, known)`, which
returns the code whose file it created. They are imported inside the helpers.

The move of an entry into place is observed, delayed and made to fail at `os.replace`, which
`Path.replace` calls too, so the package offers no hook for a test.
"""

import copy
import json
import os
import re
import stat
import subprocess
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import fields as dataclass_fields
from dataclasses import is_dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from typer.testing import CliRunner

from keel.cli import app

runner = CliRunner()

CLI_REFERENCE = Path(__file__).resolve().parents[1] / 'docs' / 'cli-reference.md'
FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'work_register'

NOW = datetime(2026, 12, 25, 20, 40, tzinfo=UTC)
WRITERS = 40
PATIENCE = 120
DEFAULT_LIMIT = 900
# Seconds another program holds the temporary file, on each side of the two seconds of step 4.
HELD_BRIEFLY = 0.3
HELD_TOO_LONG = 3.0

ID = re.compile(r'\d{8}T\d{9}Z-[a-z]+-[0-9a-f]{8}')

PROGRAM = {
    'name': 'Parser rewrite',
    'summary': 'Replaces the hand-written parser by a generated one, in three series.',
    'governed_by': 'docs/specs/2026-11-02-parser-rewrite-brief.md',
}
GRAMMAR = {'name': 'Grammar file', 'summary': 'One file says which texts the parser accepts.'}
TOKENIZER = {'name': 'Tokenizer', 'summary': 'The tokenizer generated from the grammar file.'}
EMITTER = {'name': 'Emitter', 'summary': 'The code the new parser emits.'}
TERM = {
    'code': 'G-14',
    'name': 'Trailing comma rule',
    'where': 'docs/grammar.md',
}
ACTIVE = {'series': 'PARSE-S2', 'state': 'active', 'evidence': 'example/parser#41'}
OLD_GRAMMAR = 'The old grammar: nothing breaks today, and the third series fixes the difference.'
NEW_GRAMMAR = 'The new grammar: two callers change now.'


def _decision(**changes: object) -> dict:
    """The fields of a decision the command accepts, with `changes` over them."""
    fields = {
        'name': 'Which grammar the tokenizer follows',
        'context': 'The tokenizer can follow the old grammar or the one the new parser will use.',
        'example': 'The old one accepts a trailing comma and the new one does not.',
        'terms': [
            {'term': 'grammar', 'means': 'the file that says which texts the parser accepts'}
        ],
        'options': [
            {'label': 'a', 'text': OLD_GRAMMAR},
            {'label': 'b', 'text': NEW_GRAMMAR},
        ],
        'recommendation': {
            'option': 'b',
            'reason': 'The third series rewrites those callers anyway.',
        },
        'if_it_waits': 'The tokenizer series stops at its third task.',
    }
    return {**fields, **changes}


def _without(fields: Mapping, *names: str) -> dict:
    return {key: value for key, value in fields.items() if key not in names}


def _chosen(**changes: object) -> dict:
    """The four fields of a chosen answer."""
    fields = {'decision': 'PARSE-D1', 'outcome': 'chosen', 'option': 'a', 'words': 'Pode ser a.'}
    return {**fields, **changes}


# --- the names the package has to offer ---------------------------------------------------------


def _fold(folder: Path, clock: datetime):
    from keel.work_register import fold

    return fold(folder, clock)


def _write(
    root: Path,
    kind: str,
    fields: Mapping,
    clock: datetime,
    *,
    program: str = 'PARSE',
    by: str | None = 'tokenizer session',
):
    from keel.work_register_store import write_entry

    return write_entry(root, program, kind, dict(fields), by=by, clock=clock)


def _take_code(folder: Path, kind: str, known: Iterable[str]) -> str:
    from keel.work_register_store import take_code

    return take_code(folder, kind, known)


# --- reading what was written -------------------------------------------------------------------


def _plain(value: object, leaf: Callable[[str], str] = str) -> object:
    """A folded value as JSON types, whatever classes hold it; `leaf` rewrites each text."""
    if value is None or isinstance(value, bool | int | float):
        return value
    if isinstance(value, str | Path):
        return leaf(str(value))
    if is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _plain(getattr(value, field.name), leaf)
            for field in dataclass_fields(value)
        }
    if isinstance(value, Mapping):
        return {str(_plain(key, leaf)): _plain(item, leaf) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(item, leaf) for item in value]
    if isinstance(value, set | frozenset):
        return sorted(json.dumps(_plain(item, leaf), ensure_ascii=False) for item in value)
    if getattr(value, '__dict__', None):
        return _plain(vars(value), leaf)
    return leaf(str(value))


def _problems(folder: Path, clock: datetime) -> list[str]:
    """Each problem the fold lists, as text."""
    return [json.dumps(_plain(item), ensure_ascii=False) for item in _fold(folder, clock).problems]


def _an_hour_after(folder: Path) -> datetime:
    """An hour after the newest file, when a stray code or temporary file is a problem."""
    newest = max(path.stat().st_mtime for path in folder.rglob('*'))
    return datetime.fromtimestamp(newest, UTC) + timedelta(hours=1)


def _snapshot(root: Path) -> dict[str, bytes | None]:
    """Every path under `root` with its bytes, None for a folder."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes() if path.is_file() else None
        for path in root.rglob('*')
    }


def _stamp(clock: datetime) -> str:
    """The time an id starts with."""
    return f'{clock:%Y%m%dT%H%M%S}{clock.microsecond // 1000:03d}Z'


def _clock_of(entry_id: str) -> datetime:
    stamp = entry_id.split('-', 1)[0]
    return datetime.strptime(stamp, '%Y%m%dT%H%M%S%fZ').replace(tzinfo=UTC)


class Register:
    """A register in a test's own folder, written through the command."""

    def __init__(self, folder: Path) -> None:
        self.root = folder / 'register'
        self.program = self.root / 'PARSE'
        self.entries = self.program / 'entries'
        self.inputs = folder / 'inputs'
        self.inputs.mkdir()

    def arguments(
        self,
        kind: str,
        fields: Mapping,
        *,
        program: str = 'PARSE',
        by: str | None = 'tokenizer session',
    ) -> list[str]:
        """The command's arguments, with `fields` written to a file of their own."""
        source = self.inputs / f'{len(list(self.inputs.iterdir()))}.json'
        source.write_bytes(json.dumps(fields, ensure_ascii=False).encode('utf-8'))
        arguments = ['record', program, kind, '--from', str(source)]
        return arguments if by is None else [*arguments, '--by', by]

    def invoke(self, arguments: list[str]):
        # Without this check a test that expects exit 2 would pass on "No such command".
        names = {command.name for command in app.registered_commands}
        assert 'record' in names, 'keel has no command named record'
        return runner.invoke(app, arguments)

    def record(self, kind: str, fields: Mapping, **options: str | None):
        return self.invoke(self.arguments(kind, fields, **options))

    def accept(self, kind: str, fields: Mapping, **options: str | None) -> dict:
        """Record an entry that must be accepted, and return what its file holds."""
        before = set(self.names())
        result = self.record(kind, fields, **options)
        assert result.exit_code == 0, result.output
        added = set(self.names()) - before
        assert len(added) == 1, f'one run wrote {len(added)} entries'
        return self.read(added.pop())

    def refuse(self, kind: str, fields: Mapping, **options: str | None) -> str:
        """Record an entry that must be refused with nothing written; return the message."""
        before = _snapshot(self.root)
        result = self.record(kind, fields, **options)
        assert result.exit_code == 1, result.output
        what = result.output.split('Why:', 1)[0]
        assert what.strip(), 'the message does not say what was refused'
        assert 'Why:' in result.output
        assert 'Fix:' in result.output
        assert _snapshot(self.root) == before
        return result.output

    def names(self) -> list[str]:
        """The ids of the entries, by file name, in their order."""
        return sorted(path.stem for path in self.entries.glob('*.json') if path.name[0] != '.')

    def read(self, entry_id: str) -> dict:
        return json.loads((self.entries / f'{entry_id}.json').read_bytes().decode('utf-8'))

    def codes(self) -> list[str]:
        return sorted(path.name for path in (self.program / 'codes').glob('*'))

    def temporary(self) -> list[str]:
        return sorted(path.name for path in self.entries.glob('.*'))


@pytest.fixture
def register(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Register:
    """A register whose root does not exist yet."""
    made = Register(tmp_path)
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(made.root))
    return made


def _under_way(register: Register) -> None:
    """Two series, the second active; PARSE-D1 answered, PARSE-D2 open; one term."""
    register.accept('program', PROGRAM)
    register.accept('series', GRAMMAR)
    register.accept('series', TOKENIZER)
    register.accept('state', ACTIVE)
    register.accept('decision', _decision(name='Format of the grammar file'))
    register.accept('answer', _chosen())
    register.accept('decision', _decision(name='Name of the package'))
    register.accept('term', TERM)


# --- the fixtures rebuilt entry by entry --------------------------------------------------------


def _fixture_files(name: str) -> list[Path]:
    """The entry files of a fixture of the format, in the order of their ids."""
    files = sorted((FIXTURES / name).rglob('entries/*.json'), key=lambda path: path.name)
    assert files, f'the fixture {name} has no entry files'
    assert len({path.parent for path in files}) == 1, f'the fixture {name} is one program'
    return files


def _given(entry: Mapping, renamed: Mapping[str, str]) -> dict:
    """What a session hands the command for `entry`: its fields without those the command adds."""
    added = {'schema', 'id', 'kind', 'program', 'option_text'}
    if entry['kind'] != 'term':
        added.add('code')
    fields = copy.deepcopy(_without(entry, *added))
    if 'replaces' in fields:
        fields['replaces'] = renamed.get(fields['replaces'], fields['replaces'])
    if isinstance(fields.get('entry'), dict):
        fields['entry'].pop('option_text', None)
    return fields


@pytest.mark.parametrize('name', ['parser', 'rewrite'])
def test_one_write_per_entry_rebuilds_the_fixture(register: Register, name: str) -> None:
    files = _fixture_files(name)
    originals = [json.loads(path.read_text(encoding='utf-8')) for path in files]
    prefix = originals[0]['program']
    renamed: dict[str, str] = {}

    for entry in originals:
        written = _write(
            register.root,
            entry['kind'],
            _given(entry, renamed),
            _clock_of(entry['id']),
            program=prefix,
            by=None,
        )
        renamed[entry['id']] = written.id

    built = register.root / prefix
    for entry in originals:
        new_id = renamed[entry['id']]
        assert new_id.rsplit('-', 1)[0] == entry['id'].rsplit('-', 1)[0]
        text = json.dumps(entry)
        for old, new in renamed.items():
            text = text.replace(old, new)
        found = json.loads((built / 'entries' / f'{new_id}.json').read_text(encoding='utf-8'))
        # The ids of what the entry names by a code, which the fixture leaves to the reader.
        assert set(found.pop('refers_to', {}).values()) <= set(renamed.values())
        assert found == json.loads(text)
    assert len(list((built / 'entries').iterdir())) == len(originals)

    # The test of the format holds the fold of the fixture to its expected file, so equal folds
    # here are the expected state.
    def settled(folder: Path, ids: Iterable[str]) -> object:
        order = {entry_id: f'<entry {number}>' for number, entry_id in enumerate(ids, 1)}

        def leaf(text: str) -> str:
            for entry_id, mark in order.items():
                text = text.replace(entry_id, mark)
            return text.replace(str(folder), '<folder>')

        clock = _clock_of(originals[-1]['id']) + timedelta(hours=1)
        return _plain(_fold(folder, clock), leaf)

    assert settled(built, renamed.values()) == settled(files[0].parent.parent, renamed)


def test_the_parser_fixture_is_rebuilt_from_nineteen_entries(register: Register) -> None:
    entries = [json.loads(p.read_text(encoding='utf-8')) for p in _fixture_files('parser')]
    assert len(entries) == 19

    written = [
        _write(register.root, entry['kind'], _given(entry, {}), _clock_of(entry['id']), by=None)
        for entry in entries
    ]

    assert len(register.names()) == 19
    given = [entry.code for entry in written if entry.code and '-' in entry.code]
    series = [code for code in given if code.startswith('PARSE-S')]
    decisions = [code for code in given if code.startswith('PARSE-D')]
    assert series == [f'PARSE-S{number}' for number in range(1, 4)]
    assert decisions == [f'PARSE-D{number}' for number in range(1, 7)]
    assert register.codes() == sorted(series + decisions)
    assert _problems(register.program, NOW) == []


def test_a_returned_decision_is_rewritten_under_its_name_and_answered(register: Register) -> None:
    register.accept('program', PROGRAM)
    asked = register.accept('decision', _decision())
    register.accept(
        'answer', {'decision': 'PARSE-D1', 'outcome': 'returned', 'words': 'Não entendi.'}
    )
    rewritten = _decision(
        options=[
            {'label': 'a', 'text': 'Keep accepting the trailing comma.'},
            {'label': 'b', 'text': 'Refuse the trailing comma.'},
        ]
    )
    correction = register.accept(
        'correction',
        {'replaces': 'PARSE-D1', 'reason': 'Rewritten in plain words.', 'entry': rewritten},
    )
    answer = register.accept('answer', _chosen())

    assert asked['name'] == correction['entry']['name']
    assert answer['option_text'] == 'Keep accepting the trailing comma.'
    assert register.codes() == ['PARSE-D1']
    assert _problems(register.program, _an_hour_after(register.program)) == []


# --- what the command takes and what it adds ----------------------------------------------------


def test_a_state_entry_of_three_fields_is_accepted(register: Register) -> None:
    register.accept('program', PROGRAM)
    register.accept('series', GRAMMAR)

    entry = register.accept(
        'state', {'series': 'PARSE-S1', 'state': 'active', 'evidence': 'example/parser#12'}
    )

    assert entry['state'] == 'active'
    assert 'code' not in entry


def test_a_chosen_answer_of_four_fields_holds_the_text_of_its_option(register: Register) -> None:
    register.accept('program', PROGRAM)
    register.accept('decision', _decision())

    entry = register.accept('answer', _chosen())

    assert entry['option'] == 'a'
    assert entry['option_text'] == OLD_GRAMMAR
    assert entry['words'] == 'Pode ser a.'


def test_a_chosen_answer_may_name_the_place_of_the_words(register: Register) -> None:
    register.accept('program', PROGRAM)
    register.accept('decision', _decision())

    entry = register.accept(
        'answer', {**_without(_chosen(), 'words'), 'words_at': 'docs/requirements.md:14'}
    )

    assert entry['words_at'] == 'docs/requirements.md:14'
    assert 'words' not in entry


def test_an_answer_outside_the_options_is_other_with_its_text(register: Register) -> None:
    register.accept('program', PROGRAM)
    register.accept('decision', _decision())

    entry = register.accept('answer', _chosen(option='other', text='Both grammars, by a flag.'))

    assert entry['option'] == 'other'
    assert entry['text'] == 'Both grammars, by a flag.'
    assert 'option_text' not in entry


def test_the_owners_words_keep_their_line_breaks(register: Register) -> None:
    register.accept('program', PROGRAM)
    register.accept('decision', _decision())

    entry = register.accept('answer', _chosen(words='Pode ser a.\nDepois a gente muda.'))

    assert entry['words'] == 'Pode ser a.\nDepois a gente muda.'


def test_a_corrected_answer_holds_the_text_of_its_new_option(register: Register) -> None:
    register.accept('program', PROGRAM)
    register.accept('decision', _decision())
    wrong = register.accept('answer', _chosen())

    entry = register.accept(
        'correction',
        {'replaces': wrong['id'], 'reason': 'He chose b.', 'entry': _chosen(option='b')},
    )

    assert entry['entry']['option'] == 'b'
    assert entry['entry']['option_text'] == NEW_GRAMMAR
    assert _problems(register.program, _an_hour_after(register.program)) == []


def test_a_corrected_answer_that_carries_option_text_is_refused(register: Register) -> None:
    register.accept('program', PROGRAM)
    register.accept('decision', _decision())
    wrong = register.accept('answer', _chosen())

    register.refuse(
        'correction',
        {
            'replaces': wrong['id'],
            'reason': 'He chose b.',
            'entry': _chosen(option='b', option_text=NEW_GRAMMAR),
        },
    )


def test_by_comes_from_the_option_or_from_the_input(register: Register) -> None:
    by_option = register.accept('program', PROGRAM, by='planning session')
    by_input = register.accept('series', {**GRAMMAR, 'by': 'grammar session'}, by=None)

    assert by_option['by'] == 'planning session'
    assert by_input['by'] == 'grammar session'


def test_the_option_wins_over_the_writer_in_the_input(register: Register) -> None:
    register.accept('program', PROGRAM)

    entry = register.accept('series', {**GRAMMAR, 'by': 'grammar session'}, by='planning session')

    assert entry['by'] == 'planning session'


def test_an_entry_is_one_utf8_file_named_by_its_id(register: Register) -> None:
    register.accept('program', PROGRAM)

    entry = register.accept('decision', _decision(context='A gramática não aceita vírgula.'))

    assert ID.fullmatch(entry['id'])
    assert entry['id'].split('-')[1] == 'decision'
    assert entry['schema'] == 'work-register/v1'
    assert entry['kind'] == 'decision'
    assert entry['program'] == 'PARSE'
    assert entry['code'] == 'PARSE-D1'
    raw = (register.entries / f'{entry["id"]}.json').read_bytes()
    assert not raw.startswith(b'\xef\xbb\xbf')
    assert b'\r' not in raw
    assert 'A gramática não aceita vírgula.'.encode() in raw


def test_the_command_prints_the_id_the_code_the_path_and_the_option(register: Register) -> None:
    register.accept('program', PROGRAM)
    asked = register.record('decision', _decision())
    assert asked.exit_code == 0, asked.output
    decision = register.names()[-1]
    answered = register.record('answer', _chosen())
    assert answered.exit_code == 0, answered.output
    answer = register.names()[-1]

    assert decision in asked.output
    assert 'PARSE-D1' in asked.output
    assert str(register.entries / f'{decision}.json') in asked.output
    assert str(register.entries / f'{answer}.json') in answered.output
    assert OLD_GRAMMAR in answered.output


def test_a_run_leaves_only_entries_and_codes(register: Register) -> None:
    _under_way(register)

    # STATUS.md is the page, which a later section makes this command write.
    left = {path for path in _snapshot(register.root) if path != 'PARSE/STATUS.md'}

    entries = {f'PARSE/entries/{name}.json' for name in register.names()}
    codes = {f'PARSE/codes/PARSE-{code}' for code in ('S1', 'S2', 'D1', 'D2')}
    assert len(entries) == 8
    assert left == {'PARSE', 'PARSE/entries', 'PARSE/codes', *entries, *codes}
    assert all((register.program / 'codes' / code).stat().st_size == 0 for code in register.codes())


@pytest.mark.parametrize('mark', [b'', b'\xef\xbb\xbf'], ids=['no-mark', 'byte-order-mark'])
def test_accented_text_on_standard_input_reaches_the_file_as_utf8(
    register: Register, mark: bytes
) -> None:
    summary = 'Substitui o analisador escrito à mão; a migração não altera nenhum número já lido.'
    given = json.dumps({**PROGRAM, 'summary': summary}, ensure_ascii=False).encode('utf-8')
    env = _without(os.environ, 'PYTHONUTF8', 'PYTHONIOENCODING')

    done = subprocess.run(
        [sys.executable, '-m', 'keel', 'record', 'PARSE', 'program', '--from', '-', '--by', 'one'],
        input=mark + given,
        capture_output=True,
        env=env,
        timeout=PATIENCE,
        check=False,
    )

    assert done.returncode == 0, (done.stdout + done.stderr).decode('utf-8', 'replace')
    (name,) = register.names()
    raw = (register.entries / f'{name}.json').read_bytes()
    assert summary.encode('utf-8') in raw
    assert b'\xef\xbb\xbf' not in raw
    assert register.read(name)['summary'] == summary


# --- codes --------------------------------------------------------------------------------------


class _Scan:
    """What `os.scandir` returns, over entries already chosen."""

    def __init__(self, found: list) -> None:
        self._found = iter(found)

    def __iter__(self):
        return self

    def __next__(self):
        return next(self._found)

    def __enter__(self):
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def close(self) -> None:
        return None


def _hide(patch: pytest.MonkeyPatch, hidden: str) -> None:
    """Leave one name out of every directory listing, as one made before the file was."""
    listdir, scandir = os.listdir, os.scandir

    def stale_listdir(path='.'):
        return [name for name in listdir(path) if name != hidden]

    def stale_scandir(path='.'):
        with scandir(path) as found:
            return _Scan([item for item in found if item.name != hidden])

    patch.setattr(os, 'listdir', stale_listdir)
    patch.setattr(os, 'scandir', stale_scandir)


def test_the_code_step_passes_over_a_code_its_listing_missed(register: Register) -> None:
    register.accept('program', PROGRAM)
    register.accept('decision', _decision())
    before = _snapshot(register.root)

    # The step may list the folder itself, so the file is missing there as well.
    with pytest.MonkeyPatch.context() as patch:
        _hide(patch, 'PARSE-D1')
        code = _take_code(register.program, 'decision', [])

    assert code == 'PARSE-D2'
    after = _snapshot(register.root)
    assert after.pop('PARSE/codes/PARSE-D2') == b''
    assert after == before


def test_the_code_step_takes_the_number_after_the_highest_of_its_kind(register: Register) -> None:
    register.accept('program', PROGRAM)

    assert _take_code(register.program, 'decision', ['PARSE-D3', 'PARSE-S7']) == 'PARSE-D4'
    assert _take_code(register.program, 'series', ['PARSE-D3', 'PARSE-S7']) == 'PARSE-S8'


def test_a_code_whose_file_was_deleted_is_not_given_again(register: Register) -> None:
    register.accept('program', PROGRAM)
    register.accept('decision', _decision(name='First'))
    register.accept('decision', _decision(name='Second'))
    (register.program / 'codes' / 'PARSE-D2').unlink()

    assert register.accept('decision', _decision(name='Third'))['code'] == 'PARSE-D3'


def test_the_highest_code_is_found_by_number_and_not_by_text(register: Register) -> None:
    register.accept('program', PROGRAM)
    register.accept('decision', _decision(name='First'))
    for number in (9, 10):
        (register.program / 'codes' / f'PARSE-D{number}').touch()

    assert register.accept('decision', _decision(name='Second'))['code'] == 'PARSE-D11'


def test_a_writer_stopped_after_its_code_leaves_a_problem_with_a_repair(
    register: Register,
) -> None:
    _write(register.root, 'program', PROGRAM, NOW)
    entries = register.names()

    code = _take_code(register.program, 'decision', [])

    assert code == 'PARSE-D1'
    assert register.codes() == ['PARSE-D1']
    assert register.names() == entries
    assert register.temporary() == []
    taken = NOW.timestamp()
    os.utime(register.program / 'codes' / code, (taken, taken))
    assert _problems(register.program, NOW + timedelta(seconds=1)) == []
    late = _problems(register.program, NOW + timedelta(seconds=61))
    assert any(code in problem for problem in late), late

    repair = {'replaces': code, 'reason': 'The writer stopped before its entry.'}
    _write(register.root, 'correction', repair, NOW + timedelta(minutes=2))

    assert _problems(register.program, NOW + timedelta(minutes=3)) == []
    after = _write(register.root, 'decision', _decision(), NOW + timedelta(minutes=4))
    assert after.code == 'PARSE-D2'


# One writer: it says it is ready, waits for the barrier, and runs the command.
WRITER = """
import sys
import time
from pathlib import Path

from keel.cli import main

ready, barrier = Path(sys.argv[1]), Path(sys.argv[2])
patience = time.monotonic() + float(sys.argv[3])
ready.touch()
while not barrier.exists():
    if time.monotonic() > patience:
        sys.exit('the barrier never opened')
    time.sleep(0.005)
sys.argv = ['keel', *sys.argv[4:]]
main()
"""


def test_forty_processes_released_together_take_forty_codes(
    register: Register, tmp_path: Path
) -> None:
    register.accept('program', PROGRAM)
    opened = set(register.names())
    ready = tmp_path / 'ready'
    ready.mkdir()
    barrier = tmp_path / 'barrier'
    writers: list[subprocess.Popen[bytes]] = []
    try:
        for number in range(1, WRITERS + 1):
            arguments = register.arguments('decision', _decision(name=f'Question {number}'))
            writers.append(
                subprocess.Popen(
                    [
                        sys.executable,
                        '-c',
                        WRITER,
                        str(ready / str(number)),
                        str(barrier),
                        str(PATIENCE),
                        *arguments,
                    ],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                )
            )
        patience = time.monotonic() + PATIENCE
        while len(list(ready.iterdir())) < WRITERS:
            assert all(writer.poll() is None for writer in writers), 'a writer died at the barrier'
            assert time.monotonic() < patience, 'the writers did not reach the barrier'
            time.sleep(0.02)
        barrier.touch()
        outputs = [writer.communicate(timeout=PATIENCE)[0] for writer in writers]
    finally:
        for writer in writers:
            if writer.poll() is None:
                writer.kill()
                writer.communicate()

    failed = [
        output.decode('utf-8', 'replace')
        for writer, output in zip(writers, outputs, strict=True)
        if writer.returncode != 0
    ]
    assert failed == []
    written = [register.read(name) for name in register.names() if name not in opened]
    expected = [f'PARSE-D{number}' for number in range(1, WRITERS + 1)]
    assert len(written) == WRITERS
    assert sorted(entry['code'] for entry in written) == sorted(expected)
    assert {entry['name'] for entry in written} == {
        f'Question {number}' for number in range(1, WRITERS + 1)
    }
    assert register.codes() == sorted(expected)
    assert register.temporary() == []
    assert _problems(register.program, _an_hour_after(register.program)) == []


# --- the id and the move into place -------------------------------------------------------------


def test_an_id_sorts_after_the_newest_entry_when_the_clock_is_behind(register: Register) -> None:
    _write(register.root, 'program', PROGRAM, NOW - timedelta(minutes=5))
    newest = _write(register.root, 'series', GRAMMAR, NOW)

    late = _write(register.root, 'series', TOKENIZER, NOW - timedelta(hours=1))

    assert late.id > newest.id
    assert late.id.split('-', 1)[0] == _stamp(NOW + timedelta(milliseconds=1))
    assert register.names()[-1] == late.id


def test_an_id_takes_the_time_of_a_clock_that_is_ahead_of_the_newest_entry(
    register: Register,
) -> None:
    first = _write(register.root, 'program', PROGRAM, NOW)
    clock = NOW + timedelta(milliseconds=482)
    second = _write(register.root, 'series', GRAMMAR, clock)

    assert first.id.split('-', 1)[0] == '20261225T204000000Z'
    assert second.id.split('-', 1)[0] == '20261225T204000482Z'


def test_an_entry_is_flushed_to_its_temporary_file_and_moved_by_one_replace(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    register.accept('program', PROGRAM)
    real_replace, real_fsync = os.replace, os.fsync
    steps: list[str] = []
    moves: list[tuple[Path, Path, bytes, bool]] = []

    def fsync(descriptor: int) -> None:
        steps.append('flush')
        real_fsync(descriptor)

    def replace(source, target, **options) -> None:
        if Path(source).parent.name == 'entries':
            steps.append('move')
            held = Path(source).read_bytes()
            moves.append((Path(source), Path(target), held, Path(target).exists()))
        real_replace(source, target, **options)

    monkeypatch.setattr(os, 'fsync', fsync)
    monkeypatch.setattr(os, 'replace', replace)

    entry = register.accept('series', GRAMMAR)

    assert steps[:2] == ['flush', 'move']
    ((source, target, held, target_existed),) = moves
    assert source == register.entries / f'.{entry["id"]}.tmp'
    assert target == register.entries / f'{entry["id"]}.json'
    assert not target_existed
    assert held == target.read_bytes()
    assert register.temporary() == []


def test_a_move_that_fails_at_first_is_tried_again(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    register.accept('program', PROGRAM)
    real_replace = os.replace
    refusals = iter([True, True, False])
    tries: list[bool] = []

    def replace(source, target, **options) -> None:
        if Path(source).parent.name == 'entries':
            tries.append(next(refusals))
            if tries[-1]:
                raise PermissionError(13, 'held by another program', str(source))
        real_replace(source, target, **options)

    monkeypatch.setattr(os, 'replace', replace)

    entry = register.accept('decision', _decision())

    assert tries == [True, True, False]
    assert entry['code'] == 'PARSE-D1'
    assert register.codes() == ['PARSE-D1']
    assert register.temporary() == []


@pytest.mark.parametrize(
    ('kind', 'fields'),
    [('decision', _decision(name='Third')), ('state', {**ACTIVE, 'state': 'done'})],
    ids=['with-a-code', 'without-a-code'],
)
def test_a_move_that_keeps_failing_exits_2_and_leaves_nothing(
    register: Register, monkeypatch: pytest.MonkeyPatch, kind: str, fields: dict
) -> None:
    _under_way(register)
    before = _snapshot(register.root)
    real_replace = os.replace
    tries: list[str] = []

    def replace(source, target, **options) -> None:
        if Path(source).parent.name == 'entries':
            tries.append(str(source))
            raise PermissionError(13, 'held by another program', str(source))
        real_replace(source, target, **options)

    monkeypatch.setattr(os, 'replace', replace)

    result = register.record(kind, fields)

    assert result.exit_code == 2, result.output
    assert 'no entry was written' in result.output.lower()
    assert len(tries) > 1
    assert _snapshot(register.root) == before


# Another program: it opens the path it reads on its input, says so, and holds the file until the
# next line or the end of the input.
HOLDER = """
import sys

print('up', flush=True)
path = sys.stdin.readline().rstrip('\\n')
with open(path, 'rb'):
    print('held', flush=True)
    sys.stdin.readline()
"""


@contextmanager
def _held_by_another_program(monkeypatch: pytest.MonkeyPatch, seconds: float) -> Iterator[list]:
    """Hold the temporary file from the first try of the move until `seconds` later.

    `os.replace` is where the path of the temporary file reaches the other program. Every try is
    then the system's own, and the list yielded holds how each one ended.
    """
    real_replace = os.replace
    ends: list[str] = []
    timers: list[threading.Timer] = []
    with subprocess.Popen(
        [sys.executable, '-c', HOLDER],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding='utf-8',
        env={**os.environ, 'PYTHONIOENCODING': 'utf-8'},
    ) as holder:
        assert holder.stdin is not None
        assert holder.stdout is not None
        # Started before the command runs, so its start takes no time from the tries.
        assert holder.stdout.readline() == 'up\n'

        def say(line: str) -> None:
            holder.stdin.write(f'{line}\n')
            holder.stdin.flush()

        def replace(source, target, **options) -> None:
            if Path(source).parent.name != 'entries':
                real_replace(source, target, **options)
                return
            if not timers:
                say(str(source))
                assert holder.stdout.readline() == 'held\n'
                timers.append(threading.Timer(seconds, say, ['release']))
                timers[0].start()
            try:
                real_replace(source, target, **options)
            except PermissionError:
                ends.append('refused')
                raise
            ends.append('moved')

        monkeypatch.setattr(os, 'replace', replace)
        try:
            yield ends
        finally:
            monkeypatch.setattr(os, 'replace', real_replace)
            for timer in timers:
                timer.join()


only_windows = pytest.mark.skipif(
    os.name != 'nt', reason='only Windows refuses to move a file another program holds open'
)


@only_windows
def test_a_file_held_for_less_than_two_seconds_is_moved_into_place(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    register.accept('program', PROGRAM)

    with _held_by_another_program(monkeypatch, HELD_BRIEFLY) as ends:
        entry = register.accept('decision', _decision())

    assert ends[0] == 'refused', 'the other program did not hold the file'
    assert ends[-1] == 'moved'
    assert entry['code'] == 'PARSE-D1'
    assert register.codes() == ['PARSE-D1']
    assert register.temporary() == []


@only_windows
def test_a_file_held_for_longer_exits_2_and_leaves_nothing(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    # What holds the file against the move holds it against its removal too, so the command has to
    # try the removal again as well: the file is released a second after the last try of the move.
    register.accept('program', PROGRAM)
    before = _snapshot(register.root)

    with _held_by_another_program(monkeypatch, HELD_TOO_LONG) as ends:
        result = register.record('decision', _decision())

    assert result.exit_code == 2, result.output
    assert 'no entry was written' in result.output.lower()
    assert set(ends) == {'refused'}
    assert register.temporary() == []
    assert register.codes() == []
    assert register.names() == [Path(p).stem for p in before if p.endswith('.json')]


def test_a_file_that_cannot_be_removed_is_named_in_the_message(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    register.accept('program', PROGRAM)
    entries = register.names()

    def held(real: Callable) -> Callable:
        def call(path, *args, **options):
            if Path(path).parent.name == 'entries':
                raise PermissionError(13, 'held by another program', str(path))
            return real(path, *args, **options)

        return call

    for name in ('replace', 'unlink', 'remove'):
        monkeypatch.setattr(os, name, held(getattr(os, name)))

    result = register.record('decision', _decision())

    assert result.exit_code == 2, result.output
    assert 'no entry was written' in result.output.lower()
    (left,) = register.temporary()
    assert left in result.output
    assert register.names() == entries
    assert register.codes() == []


# --- the limit on a decision's text -------------------------------------------------------------

LONGER = {
    'context': ('context',),
    'example': ('example',),
    'term': ('terms', 0, 'term'),
    'meaning': ('terms', 0, 'means'),
    'option-label': ('options', 0, 'label'),
    'option-text': ('options', 0, 'text'),
    'reason': ('recommendation', 'reason'),
    'risk': ('risk',),
    'if-it-waits': ('if_it_waits',),
}


def _of_length(length: int) -> dict:
    """A decision whose counted text has exactly `length` characters, many outside ASCII."""
    fields = _decision(risk='Callers written this month follow the old grammar.')
    counted = [fields[name] for name in ('context', 'example', 'risk', 'if_it_waits')]
    counted += [text for term in fields['terms'] for text in (term['term'], term['means'])]
    counted += [text for option in fields['options'] for text in (option['label'], option['text'])]
    counted.append(fields['recommendation']['reason'])
    fields['context'] += 'é' * (length - sum(len(text) for text in counted))
    return fields


def test_a_decision_of_exactly_the_limit_is_accepted(register: Register) -> None:
    register.accept('program', PROGRAM)

    register.accept('decision', _of_length(DEFAULT_LIMIT))


@pytest.mark.parametrize('place', list(LONGER.values()), ids=list(LONGER))
def test_each_part_of_a_decision_counts_toward_the_limit(register: Register, place: tuple) -> None:
    register.accept('program', PROGRAM)
    fields = _of_length(DEFAULT_LIMIT)
    *path, last = place
    holder = fields
    for step in path:
        holder = holder[step]
    holder[last] += 'x'

    message = register.refuse('decision', fields)

    assert str(DEFAULT_LIMIT) in message


@pytest.mark.parametrize(('limit', 'accepted'), [(901, True), (899, False)])
def test_the_limit_is_a_rule_of_the_register(
    register: Register, limit: int, accepted: bool
) -> None:
    register.accept('program', PROGRAM)
    (register.root / 'register.toml').write_text(
        f'schema = "work-register-rules/v1"\n\n[decision]\nrequest_max_chars = {limit}\n',
        encoding='utf-8',
    )

    if accepted:
        register.accept('decision', _of_length(901))
    else:
        assert '899' in register.refuse('decision', _of_length(900))


# --- entries refused with exit 1 ----------------------------------------------------------------

TWO_OPTIONS = _decision()['options']
NO_ENTRY = '20261101T000000000Z-state-00000000'

# Each against the register of `_under_way`.
REFUSED = {
    'decision-over-the-limit': ('decision', _decision(context='x' * (DEFAULT_LIMIT + 1))),
    'decision-without-example': ('decision', _without(_decision(), 'example')),
    'decision-without-terms': ('decision', _without(_decision(), 'terms')),
    'decision-with-one-option': (
        'decision',
        _decision(
            options=TWO_OPTIONS[:1], recommendation={'option': 'a', 'reason': 'The only one.'}
        ),
    ),
    'decision-with-an-option-labelled-other': (
        'decision',
        _decision(options=[*TWO_OPTIONS, {'label': 'other', 'text': 'Another grammar.'}]),
    ),
    'decision-with-an-option-labelled-none': (
        'decision',
        _decision(options=[*TWO_OPTIONS, {'label': 'none', 'text': 'No grammar.'}]),
    ),
    'decision-that-recommends-an-option-it-lacks': (
        'decision',
        _decision(recommendation={'option': 'c', 'reason': 'It is simpler.'}),
    ),
    'line-break-in-a-field': ('decision', _decision(context='One line.\nAnother line.')),
    'line-break-in-an-option': (
        'decision',
        _decision(options=[TWO_OPTIONS[0], {'label': 'b', 'text': 'One line.\nAnother line.'}]),
    ),
    'line-break-in-a-term': (
        'decision',
        _decision(terms=[{'term': 'grammar', 'means': 'One line.\nAnother line.'}]),
    ),
    'blocks-a-series-the-register-lacks': ('decision', _decision(blocks=['PARSE-S9'])),
    'unknown-field': ('decision', _decision(urgency='high')),
    'name-too-long': ('decision', _decision(name='x' * 61)),
    'name-of-another-open-decision': ('decision', _decision(name='Name of the package')),
    'name-of-another-answered-decision': (
        'decision',
        _decision(name='Format of the grammar file'),
    ),
    'decision-with-the-name-of-a-series': ('decision', _decision(name='Tokenizer')),
    'name-of-another-series': ('series', {**GRAMMAR, 'name': 'Tokenizer'}),
    'series-without-summary': ('series', {'name': 'Emitter'}),
    'series-summary-too-long': ('series', {'name': 'Emitter', 'summary': 'x' * 161}),
    'option-the-decision-lacks': ('answer', _chosen(decision='PARSE-D2', option='c')),
    'chosen-with-neither-words-nor-their-place': (
        'answer',
        _without(_chosen(decision='PARSE-D2'), 'words'),
    ),
    'other-without-its-text': ('answer', _chosen(decision='PARSE-D2', option='other')),
    'returned-with-neither-words-nor-their-place': (
        'answer',
        {'decision': 'PARSE-D2', 'outcome': 'returned'},
    ),
    'withdrawn-without-reason': ('answer', {'decision': 'PARSE-D2', 'outcome': 'withdrawn'}),
    'unknown-outcome': ('answer', _chosen(decision='PARSE-D2', outcome='postponed')),
    'answer-to-a-decision-the-register-lacks': ('answer', _chosen(decision='PARSE-D9')),
    'answer-that-carries-option-text': (
        'answer',
        _chosen(decision='PARSE-D2', option_text=OLD_GRAMMAR),
    ),
    'state-of-a-series-the-register-lacks': ('state', {**ACTIVE, 'series': 'PARSE-S9'}),
    'unknown-state': ('state', {**ACTIVE, 'state': 'paused'}),
    'state-without-evidence': ('state', {'series': 'PARSE-S2', 'state': 'done'}),
    'waiting-without-note': ('state', {**ACTIVE, 'state': 'waiting'}),
    'dropped-without-note': ('state', {**ACTIVE, 'state': 'dropped'}),
    'repeated-state-without-note': ('state', ACTIVE),
    'term-with-the-shape-of-a-code-of-the-program': ('term', {**TERM, 'code': 'PARSE-D3'}),
    'term-with-the-shape-of-a-code-of-another-program': ('term', {**TERM, 'code': 'EMIT-S1'}),
    'term-code-already-named': ('term', {**TERM, 'name': 'Another name'}),
    'correction-with-entry-of-an-answered-decision': (
        'correction',
        {
            'replaces': 'PARSE-D1',
            'reason': 'Clearer words.',
            'entry': _decision(name='Format of the grammar file'),
        },
    ),
    'correction-whose-entry-is-not-valid': (
        'correction',
        {
            'replaces': 'PARSE-D2',
            'reason': 'Clearer words.',
            'entry': _without(_decision(name='Name of the package'), 'example'),
        },
    ),
    'correction-whose-entry-is-over-the-limit': (
        'correction',
        {
            'replaces': 'PARSE-D2',
            'reason': 'More words.',
            'entry': _decision(name='Name of the package', context='x' * (DEFAULT_LIMIT + 1)),
        },
    ),
    'correction-to-the-name-of-another-decision': (
        'correction',
        {
            'replaces': 'PARSE-D2',
            'reason': 'Another name.',
            'entry': _decision(name='Format of the grammar file'),
        },
    ),
    'correction-of-an-entry-the-register-lacks': (
        'correction',
        {'replaces': NO_ENTRY, 'reason': 'It was wrong.'},
    ),
    'correction-of-a-code-the-register-lacks': (
        'correction',
        {'replaces': 'PARSE-D9', 'reason': 'It was wrong.'},
    ),
    'correction-without-reason': ('correction', {'replaces': 'PARSE-D2'}),
}


@pytest.mark.parametrize(('kind', 'fields'), list(REFUSED.values()), ids=list(REFUSED))
def test_an_entry_that_breaks_the_format_is_refused_with_nothing_written(
    register: Register, kind: str, fields: dict
) -> None:
    _under_way(register)

    register.refuse(kind, fields)


@pytest.mark.parametrize(
    'extra', [{}, {'by': 'x' * 81}, {'by': 'One\nTwo'}], ids=['absent', 'too-long', 'two-lines']
)
def test_an_entry_without_a_valid_writer_is_refused(register: Register, extra: dict) -> None:
    register.accept('program', PROGRAM)

    register.refuse('series', {**GRAMMAR, **extra}, by=None)


def test_a_second_program_entry_is_refused(register: Register) -> None:
    register.accept('program', PROGRAM)

    register.refuse('program', {**PROGRAM, 'name': 'Parser rewrite, again'})


@pytest.mark.parametrize(
    ('kind', 'field', 'value'),
    [
        ('series', 'schema', 'work-register/v1'),
        ('series', 'id', '20261225T204000000Z-series-0badc0de'),
        ('series', 'program', 'PARSE'),
        ('series', 'code', 'PARSE-S3'),
        ('decision', 'code', 'PARSE-D3'),
    ],
)
def test_a_field_the_command_gives_is_refused_in_the_input(
    register: Register, kind: str, field: str, value: str
) -> None:
    # Each value is the one the command would give, so only its presence is wrong.
    _under_way(register)
    fields = EMITTER if kind == 'series' else _decision()

    message = register.refuse(kind, {**fields, field: value})

    assert re.search(rf'\b{field}\b', message)


def test_the_name_of_a_dropped_series_stays_taken(register: Register) -> None:
    _under_way(register)
    register.accept('state', {**ACTIVE, 'state': 'dropped', 'note': 'It is not needed.'})

    register.refuse('series', {**EMITTER, 'name': 'Tokenizer'})


def test_the_name_of_a_voided_series_is_free_and_its_code_is_not(register: Register) -> None:
    _under_way(register)
    register.accept('correction', {'replaces': 'PARSE-S1', 'reason': 'Recorded by mistake.'})

    assert register.accept('series', GRAMMAR)['code'] == 'PARSE-S3'


RESERVED = ('CON', 'PRN', 'AUX', 'NUL', 'COM1', 'COM9', 'LPT1', 'LPT9')
MISSHAPEN = (
    'P',
    'parse',
    'Parse',
    '1PARSE',
    'PARSEREWR',
    'PAR-SE',
    'PAR_SE',
    'PÁRSE',
    '../PARSE',
)


@pytest.mark.parametrize('prefix', [*RESERVED, *MISSHAPEN])
def test_a_reserved_or_misshapen_prefix_is_refused(register: Register, prefix: str) -> None:
    register.refuse('program', PROGRAM, program=prefix)

    assert not register.root.exists()


@pytest.mark.parametrize('prefix', ['P1', 'COM', 'PARSERS8'])
def test_a_prefix_of_the_right_shape_is_accepted(register: Register, prefix: str) -> None:
    result = register.record('program', PROGRAM, program=prefix)

    assert result.exit_code == 0, result.output
    assert len(list((register.root / prefix / 'entries').glob('*.json'))) == 1


def test_a_correction_in_force_is_not_itself_corrected(register: Register) -> None:
    _under_way(register)
    void = register.accept('correction', {'replaces': 'PARSE-D2', 'reason': 'Not a question.'})

    register.refuse('correction', {'replaces': void['id'], 'reason': 'It was a question.'})


# --- entries that look refusable and are not ----------------------------------------------------


@pytest.mark.parametrize('state', ['active', 'waiting', 'dropped'])
def test_a_state_with_its_note_is_accepted(register: Register, state: str) -> None:
    _under_way(register)

    entry = register.accept('state', {**ACTIVE, 'state': state, 'note': 'Two of five tasks done.'})

    assert entry['note'] == 'Two of five tasks done.'


@pytest.mark.parametrize(
    ('kind', 'fields'),
    [
        ('answer', {'decision': 'PARSE-D2', 'outcome': 'withdrawn', 'reason': 'No package.'}),
        ('correction', {'replaces': 'PARSE-D2', 'reason': 'Recorded by mistake.'}),
    ],
    ids=['withdrawn', 'voided'],
)
def test_the_name_of_a_decision_that_left_the_state_is_free_and_its_code_is_not(
    register: Register, kind: str, fields: dict
) -> None:
    _under_way(register)
    register.accept(kind, fields)

    again = register.accept('decision', _decision(name='Name of the package'))

    assert again['code'] == 'PARSE-D3'


def test_a_correction_names_a_file_that_cannot_be_read_by_its_stem(register: Register) -> None:
    register.accept('program', PROGRAM)
    (register.entries / f'{NO_ENTRY}.json').write_bytes(b'{"schema": ')
    assert _problems(register.program, _an_hour_after(register.program))

    # A problem already there refuses no entry that adds none.
    register.accept('series', GRAMMAR)
    before = set(register.names())
    result = register.record('correction', {'replaces': NO_ENTRY, 'reason': 'A damaged file.'})

    assert result.exit_code == 0, result.output
    assert len(set(register.names()) - before) == 1
    assert _problems(register.program, _an_hour_after(register.program)) == []


def test_a_program_whose_first_file_is_damaged_can_be_recorded(register: Register) -> None:
    damaged = '20261101T000000000Z-program-00000000'
    register.entries.mkdir(parents=True)
    (register.entries / f'{damaged}.json').write_bytes(b'{"schema": ')

    result = register.record('program', PROGRAM)

    assert result.exit_code == 0, result.output
    assert len(register.names()) == 2
    register.accept('correction', {'replaces': damaged, 'reason': 'A damaged file.'})
    assert _problems(register.program, _an_hour_after(register.program)) == []


# --- not runnable: exit 2 -----------------------------------------------------------------------


@pytest.mark.parametrize('kind', ['program', 'series'])
def test_a_register_turned_off_exits_2(
    register: Register, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    monkeypatch.setenv('KEEL_WORK_REGISTER', 'off')

    result = register.record(kind, PROGRAM if kind == 'program' else GRAMMAR)

    assert result.exit_code == 2, result.output
    assert result.output.strip()
    assert not register.root.exists()


def test_a_missing_root_exits_2_and_is_not_created(register: Register) -> None:
    result = register.record('series', GRAMMAR)

    assert result.exit_code == 2, result.output
    assert result.output.strip()
    assert not register.root.exists()


def test_a_program_that_is_not_open_exits_2(register: Register) -> None:
    register.accept('program', PROGRAM)
    before = _snapshot(register.root)

    result = register.record('series', GRAMMAR, program='EMIT')

    assert result.exit_code == 2, result.output
    assert 'EMIT' in result.output
    assert _snapshot(register.root) == before


def test_an_input_that_cannot_be_read_exits_2(register: Register, tmp_path: Path) -> None:
    register.accept('program', PROGRAM)
    before = _snapshot(register.root)

    result = register.invoke(
        ['record', 'PARSE', 'series', '--from', str(tmp_path / 'absent.json'), '--by', 'one']
    )

    assert result.exit_code == 2, result.output
    assert 'absent.json' in result.output
    assert _snapshot(register.root) == before


@pytest.mark.parametrize('encoding', ['cp1252', 'utf-16'])
def test_an_input_that_is_not_utf8_exits_2(
    register: Register, tmp_path: Path, encoding: str
) -> None:
    register.accept('program', PROGRAM)
    before = _snapshot(register.root)
    source = tmp_path / 'other.json'
    given = json.dumps({**GRAMMAR, 'summary': 'Uma gramática só.'}, ensure_ascii=False)
    source.write_bytes(given.encode(encoding))

    result = register.invoke(['record', 'PARSE', 'series', '--from', str(source), '--by', 'one'])

    assert result.exit_code == 2, result.output
    assert 'utf-8' in result.output.lower()
    assert _snapshot(register.root) == before


def test_an_unknown_kind_exits_2(register: Register) -> None:
    register.accept('program', PROGRAM)
    before = _snapshot(register.root)

    result = register.record('wave', EMITTER)

    assert result.exit_code == 2, result.output
    assert 'wave' in result.output
    assert _snapshot(register.root) == before


@pytest.mark.parametrize(
    'given',
    ['[]', '"Emitter"', '3', 'null', '{"name": '],
    ids=['list', 'text', 'number', 'null', 'not-json'],
)
def test_an_input_that_is_not_a_json_object_exits_2(
    register: Register, tmp_path: Path, given: str
) -> None:
    register.accept('program', PROGRAM)
    before = _snapshot(register.root)
    source = tmp_path / 'other.json'
    source.write_text(given, encoding='utf-8')

    result = register.invoke(['record', 'PARSE', 'series', '--from', str(source), '--by', 'one'])

    assert result.exit_code == 2, result.output
    assert result.output.strip()
    assert _snapshot(register.root) == before


# --- the permissions a group needs --------------------------------------------------------------

only_linux = pytest.mark.skipif(
    sys.platform != 'linux',
    reason='the mask, the group of a new file and the set-group-ID bit are tested on Linux only',
)


@contextmanager
def _mask(value: int) -> Iterator[None]:
    previous = os.umask(value)
    try:
        yield
    finally:
        os.umask(previous)


@only_linux
def test_the_group_can_read_an_entry_under_the_usual_mask(register: Register) -> None:
    with _mask(0o022):
        entry = register.accept('program', PROGRAM)

    mode = (register.entries / f'{entry["id"]}.json').stat().st_mode
    assert mode & stat.S_IRGRP


@only_linux
def test_a_shared_root_keeps_its_group_and_stays_writable_by_it(register: Register) -> None:
    # A second group of this account when it has one: with only one, the group a new file would
    # get anyway is the root's.
    own = os.getegid()
    group = next((other for other in os.getgroups() if other != own), own)
    register.root.mkdir()
    os.chown(register.root, -1, group)
    register.root.chmod(0o2775)

    with _mask(0o002):
        register.accept('program', PROGRAM)
        register.accept('decision', _decision())

    made = sorted(register.root.rglob('*'))
    assert {'PARSE', 'entries', 'codes', 'PARSE-D1'} <= {path.name for path in made}
    for path in made:
        assert path.stat().st_gid == group, path
        assert path.stat().st_mode & stat.S_IWGRP, path


# --- one read of each entry, and the reference --------------------------------------------------

# One run of the command, with the name of every file the interpreter opens in it.
COUNTER = """
import json
import os
import sys
from pathlib import Path

from keel.cli import main

opened = []


def note(event, arguments):
    if event == 'open' and isinstance(arguments[0], (str, bytes, os.PathLike)):
        opened.append(os.path.basename(os.fsdecode(arguments[0])))


report = Path(sys.argv[1])
sys.argv = ['keel', *sys.argv[2:]]
sys.addaudithook(note)
try:
    main()
finally:
    report.write_text(json.dumps(list(opened)), encoding='utf-8')
"""


def test_one_run_opens_each_existing_entry_once_and_no_dot_file(
    register: Register, tmp_path: Path
) -> None:
    _under_way(register)
    existing = [f'{name}.json' for name in register.names()]
    in_progress = f'.{NO_ENTRY}.tmp'
    (register.entries / in_progress).write_bytes(b'{')
    report = tmp_path / 'opened.json'

    done = subprocess.run(
        [
            sys.executable,
            '-c',
            COUNTER,
            str(report),
            *register.arguments('decision', _decision(name='Layout of the cache')),
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=PATIENCE,
        check=False,
    )

    assert done.returncode == 0, (done.stdout + done.stderr).decode('utf-8', 'replace')
    opened = Counter(json.loads(report.read_text(encoding='utf-8')))
    assert len(existing) == 8
    assert {name: opened[name] for name in existing} == dict.fromkeys(existing, 1)
    assert opened[in_progress] == 0


def test_the_cli_reference_names_the_command() -> None:
    assert 'keel record' in CLI_REFERENCE.read_text(encoding='utf-8')
