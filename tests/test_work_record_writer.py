"""The write of an entry: what a second writer, a stopped write or a failed print may meet."""

import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from typer.testing import CliRunner

from keel import cli
from keel.work_register import NAMES_NOTHING, fold, read_folder
from keel.work_register_store import (
    EntryRefusedError,
    WorkRegisterError,
    Written,
    write_entry,
)

NOW = datetime(2026, 12, 25, 20, 40, tzinfo=UTC)

PROGRAM = {
    'name': 'Parser rewrite',
    'summary': 'Replaces the hand-written parser by a generated one.',
    'governed_by': 'docs/parser-rewrite.md',
}
DECISION = {
    'name': 'Which grammar the tokenizer follows',
    'context': 'The tokenizer can follow the old grammar or the new one.',
    'example': 'The old one accepts a trailing comma.',
    'terms': [],
    'options': [{'label': 'a', 'text': 'The old one.'}, {'label': 'b', 'text': 'The new one.'}],
    'recommendation': {'option': 'none', 'reason': 'Both work.'},
    'if_it_waits': 'The tokenizer series stops.',
}
CHOSEN = {'decision': 'PARSE-D1', 'outcome': 'chosen', 'option': 'a', 'words': 'a'}
ACTIVE = {'series': 'PARSE-S1', 'state': 'active', 'evidence': 'example/parser#1'}


class Writer:
    """Writes to one program, each entry a second after the one before."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.folder = root / 'PARSE'
        self.clock = NOW

    def write(self, kind: str, fields: dict) -> Written:
        self.clock += timedelta(seconds=1)
        return write_entry(self.root, 'PARSE', kind, fields, by='a session', clock=self.clock)

    def refused(self, kind: str, fields: dict) -> str:
        before = sorted(self.root.rglob('*'))
        with pytest.raises(EntryRefusedError) as found:
            self.write(kind, fields)
        assert sorted(self.root.rglob('*')) == before
        return str(found.value)

    def put(self, entry_id: str, **fields: object) -> None:
        """A file that arrived by another road than the command."""
        kind = entry_id.split('-')[1]
        entry = {'schema': 'work-register/v1', 'id': entry_id, 'kind': kind, 'program': 'PARSE'}
        path = self.folder / 'entries' / f'{entry_id}.json'
        path.write_text(json.dumps({**entry, 'by': 'a copy', **fields}), encoding='utf-8')


@pytest.fixture
def writer(tmp_path: Path) -> Writer:
    made = Writer(tmp_path / 'register')
    made.write('program', PROGRAM)
    return made


def _series(name: str) -> dict:
    return {'name': name, 'summary': f'What {name} does.'}


# What a write returns


def test_the_result_holds_what_a_page_of_the_same_run_needs(writer: Writer) -> None:
    writer.write('series', _series('Tokenizer'))
    (writer.root / 'register.toml').write_text(
        'schema = "work-register-rules/v1"\n[page]\nstale_days = 3\n', encoding='utf-8'
    )

    written = writer.write('decision', DECISION)

    assert written.root == writer.root
    assert written.rules.page.stale_days == 3
    assert written.entry == json.loads(written.path.read_text(encoding='utf-8'))
    assert written.folder.listing == read_folder(writer.folder).listing


def test_a_second_reading_opens_no_file_again(
    writer: Writer, monkeypatch: pytest.MonkeyPatch
) -> None:
    written = writer.write('series', _series('Tokenizer'))

    def opened(path: Path) -> bytes:
        raise AssertionError(f'{path} was opened again')

    monkeypatch.setattr(Path, 'read_bytes', opened)

    assert read_folder(writer.folder, known=written.folder.files).listing == written.folder.listing


def test_the_text_of_the_option_is_given_for_an_answer_and_for_its_correction(
    writer: Writer,
) -> None:
    assert writer.write('decision', DECISION).option_text is None
    answer = writer.write('answer', CHOSEN)
    assert answer.option_text == 'The old one.'

    fields = {'replaces': answer.id, 'reason': 'He said b.', 'entry': {**CHOSEN, 'option': 'b'}}
    assert writer.write('correction', fields).option_text == 'The new one.'


# Codes and ids


def test_a_code_that_an_answer_still_names_is_not_given_again(writer: Writer) -> None:
    decision = writer.write('decision', DECISION)
    writer.write('answer', CHOSEN)
    decision.path.unlink()
    (writer.folder / 'codes' / 'PARSE-D1').unlink()

    assert writer.write('decision', DECISION).code == 'PARSE-D2'


def test_a_code_shown_by_a_damaged_file_is_not_given_again(writer: Writer) -> None:
    decision = writer.write('decision', DECISION)
    decision.path.write_bytes(decision.path.read_bytes()[:-10])
    (writer.folder / 'codes' / 'PARSE-D1').unlink()

    assert writer.write('decision', DECISION).code == 'PARSE-D2'


def test_an_id_sorts_after_a_newer_file_that_cannot_be_read(writer: Writer) -> None:
    ahead = '20270101T000000000Z-series-00000000'
    (writer.folder / 'entries' / f'{ahead}.json').write_bytes(b'{')

    assert writer.write('decision', DECISION).id > ahead


def test_the_day_a_fact_happened_is_kept_and_does_not_date_the_id(writer: Writer) -> None:
    written = writer.write('decision', {**DECISION, 'happened_on': '2026-12-01'})

    assert written.entry['happened_on'] == '2026-12-01'
    assert written.id.startswith('20261225T')


# What is refused


def test_a_series_is_voided_only_after_the_entries_that_name_it(writer: Writer) -> None:
    writer.write('series', _series('Tokenizer'))
    state = writer.write('state', ACTIVE)
    void = {'replaces': 'PARSE-S1', 'reason': 'Recorded by mistake.'}

    assert state.id in writer.refused('correction', void)

    writer.write('correction', {'replaces': state.id, 'reason': 'Recorded by mistake.'})
    writer.write('correction', void)
    assert fold(writer.folder, writer.clock).problems == []


def test_a_program_is_not_voided(writer: Writer) -> None:
    program = fold(writer.folder, writer.clock).program
    assert program is not None

    message = writer.refused('correction', {'replaces': program.id, 'reason': 'Another name.'})

    assert 'give the `correction` an `entry`' in message


def test_a_problem_told_in_other_words_refuses_no_entry(writer: Writer) -> None:
    # The copied question names two series; once the first exists, its problem names one.
    copied = '20261225T204000500Z-decision-00000000'
    writer.put(copied, code='PARSE-D1', blocks=['PARSE-S1', 'PARSE-S7'], **DECISION)
    (writer.folder / 'codes').mkdir()
    (writer.folder / 'codes' / 'PARSE-S7').touch()
    before = fold(writer.folder, writer.clock).problems

    writer.put('20261225T204000600Z-series-00000000', code='PARSE-S1', **_series('Tokenizer'))
    void = {'replaces': 'PARSE-S1', 'reason': 'Copied by mistake.'}
    writer.write('correction', void)

    after = fold(writer.folder, writer.clock).problems
    assert [item.kind for item in after] == [item.kind for item in before] == [NAMES_NOTHING]


@pytest.mark.parametrize('target', ['nothing', 'the-correction'])
def test_new_fields_for_what_has_none_are_refused(writer: Writer, target: str) -> None:
    writer.write('decision', DECISION)
    correction = writer.write('correction', {'replaces': 'PARSE-D1', 'reason': 'Not asked.'})
    replaces = correction.id if target == 'the-correction' else 'PARSE-D7'

    message = writer.refused(
        'correction', {'replaces': replaces, 'reason': 'Again.', 'entry': {'half': '\ud800'}}
    )

    assert 'rewrites nothing' in message


def test_the_note_of_a_corrected_state_is_judged_where_the_entry_stands(writer: Writer) -> None:
    writer.write('series', _series('Tokenizer'))
    first = writer.write('state', ACTIVE)
    second = writer.write('state', {**ACTIVE, 'note': 'Two of five tasks done.'})
    entry = {**ACTIVE, 'evidence': 'example/parser#2'}

    # The first entry follows `planned`, so it repeats nothing; the second follows the first.
    writer.write('correction', {'replaces': first.id, 'reason': 'Wrong link.', 'entry': entry})
    message = writer.refused(
        'correction', {'replaces': second.id, 'reason': 'Wrong link.', 'entry': entry}
    )

    assert '`note`' in message


def test_a_series_with_no_state_is_planned_already(writer: Writer) -> None:
    writer.write('series', _series('Tokenizer'))

    assert '`note`' in writer.refused('state', {**ACTIVE, 'state': 'planned'})


def test_kind_is_refused_in_the_input(writer: Writer) -> None:
    assert '`kind`' in writer.refused('series', {**_series('Tokenizer'), 'kind': 'series'})


# What cannot run


def test_a_missing_register_is_told_from_a_program_that_is_not_open(tmp_path: Path) -> None:
    with pytest.raises(WorkRegisterError, match='KEEL_WORK_REGISTER'):
        Writer(tmp_path / 'register').write('series', _series('Tokenizer'))


def test_a_refused_rules_file_writes_nothing(writer: Writer) -> None:
    (writer.root / 'register.toml').write_text('stale_days = 3\n', encoding='utf-8')
    before = sorted(writer.root.rglob('*'))

    with pytest.raises(WorkRegisterError, match=r'register\.toml') as found:
        writer.write('series', _series('Tokenizer'))

    assert not isinstance(found.value, EntryRefusedError)
    assert sorted(writer.root.rglob('*')) == before


def test_a_write_that_fails_before_the_move_leaves_nothing(
    writer: Writer, monkeypatch: pytest.MonkeyPatch
) -> None:
    writer.write('decision', DECISION)
    before = sorted(writer.root.rglob('*'))

    def full(_descriptor: int) -> None:
        raise OSError(28, 'No space left on device')

    monkeypatch.setattr(os, 'fsync', full)

    with pytest.raises(WorkRegisterError, match='no entry was written') as found:
        writer.write('decision', {**DECISION, 'name': 'Another question'})

    assert not isinstance(found.value, EntryRefusedError)
    assert sorted(writer.root.rglob('*')) == before


def test_a_root_that_is_a_file_cannot_run(tmp_path: Path) -> None:
    root = tmp_path / 'register'
    root.write_text('', encoding='utf-8')

    with pytest.raises(WorkRegisterError, match='no entry was written') as found:
        Writer(root).write('program', PROGRAM)

    assert not isinstance(found.value, EntryRefusedError)


# After the entry is in place


def test_a_step_that_fails_after_the_entry_is_a_warning(
    writer: Writer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / 'series.json'
    source.write_text(json.dumps(_series('Tokenizer')), encoding='utf-8')
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(writer.root))

    def fails(_written: Written) -> None:
        raise ValueError('the page has a defect')

    monkeypatch.setattr(cli, '_show_written', fails)

    done = CliRunner().invoke(
        cli.app, ['record', 'PARSE', 'series', '--from', str(source), '--by', 'one']
    )

    assert done.exit_code == 0, done.output
    (entry,) = (writer.folder / 'entries').glob('*-series-*.json')
    assert done.stderr.count('WARN') == 1
    assert entry.stem in done.stderr
    assert 'the page has a defect' in done.stderr


def test_an_output_its_reader_closed_does_not_change_the_exit_code(writer: Writer) -> None:
    reader, output = os.pipe()
    os.close(reader)
    try:
        done = subprocess.run(
            [sys.executable, '-m', 'keel', 'record', 'PARSE', 'series', '--from', '-', '--by', 'a'],
            input=json.dumps(_series('Tokenizer')).encode(),
            stdout=output,
            stderr=subprocess.PIPE,
            env={**os.environ, 'KEEL_WORK_REGISTER': str(writer.root)},
            timeout=60,
            check=False,
        )
    finally:
        os.close(output)

    assert done.returncode == 0, done.stderr
    (entry,) = (writer.folder / 'entries').glob('*-series-*.json')
    assert entry.stem.encode() in done.stderr
