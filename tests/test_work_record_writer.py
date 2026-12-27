"""The write of an entry: what a second writer, a stopped write or a failed print may meet."""

import ast
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from keel import cli, work_register_store
from keel.work_register import CODE_HELD_TWICE, NAMES_NOTHING, fold, read_folder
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

    def cannot_run(self, kind: str, fields: dict) -> str:
        before = sorted(self.root.rglob('*'))
        with pytest.raises(WorkRegisterError) as found:
            self.write(kind, fields)
        assert not isinstance(found.value, EntryRefusedError)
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


REWRITTEN = {
    'new texts': [{'label': 'a', 'text': 'One file.'}, {'label': 'b', 'text': 'Many files.'}],
    'new labels': [{'label': 'x', 'text': 'One file.'}, {'label': 'y', 'text': 'Many files.'}],
}


def _answered_then_rewritten(writer: Writer, options: list[dict]) -> str:
    """The id of an answer to a question that was then returned and rewritten."""
    writer.write('decision', DECISION)
    answer = writer.write('answer', CHOSEN).id
    writer.write('answer', {'decision': 'PARSE-D1', 'outcome': 'returned', 'words': 'What?'})
    entry = {**DECISION, 'options': options}
    writer.write('correction', {'replaces': 'PARSE-D1', 'reason': 'Unclear.', 'entry': entry})
    return answer


def _fixed(answer: str, **fields: object) -> dict:
    return {'replaces': answer, 'reason': 'His words.', 'entry': {**CHOSEN, **fields}}


@pytest.mark.parametrize('options', REWRITTEN.values(), ids=REWRITTEN)
def test_a_corrected_answer_keeps_the_text_the_owner_chose(
    writer: Writer, options: list[dict]
) -> None:
    answer = _answered_then_rewritten(writer, options)

    # The second is a correction of an answer that was corrected already.
    for words in ('The first one.', 'The first one, please.'):
        written = writer.write('correction', _fixed(answer, words=words))
        assert written.option_text == 'The old one.'

    state = fold(writer.folder, writer.clock)
    assert state.problems == []
    (decision,) = state.decisions
    assert decision.standing == 'open'
    assert decision.answers[0].words == 'The first one, please.'
    assert decision.answers[0].option_text == 'The old one.'


def test_a_corrected_answer_takes_no_option_the_question_got_later(writer: Writer) -> None:
    answer = _answered_then_rewritten(writer, REWRITTEN['new labels'])

    message = writer.refused('correction', _fixed(answer, option='x'))

    assert '`x`' in message
    assert 'option_text' not in message
    assert _fix(message) == 'name an option the question had when it was answered'


def test_an_answer_moved_to_another_question_takes_the_text_that_one_has_then(
    writer: Writer,
) -> None:
    def rewrite(code: str, name: str, text: str) -> None:
        options = [{'label': 'a', 'text': text}, {'label': 'b', 'text': 'Another.'}]
        entry = {**DECISION, 'name': name, 'options': options}
        writer.write('correction', {'replaces': code, 'reason': 'Unclear.', 'entry': entry})

    writer.write('decision', DECISION)
    writer.write('decision', {**DECISION, 'name': 'Size of the cache'})
    answer = writer.write('answer', CHOSEN).id
    rewrite('PARSE-D2', 'Size of the cache', 'One megabyte.')

    moved = {'decision': 'PARSE-D2'}
    assert writer.write('correction', _fixed(answer, **moved)).option_text == 'One megabyte.'

    # Both questions get new texts: the answer keeps what each one said when it was given to it.
    writer.write('answer', {'decision': 'PARSE-D2', 'outcome': 'returned', 'words': 'What?'})
    rewrite('PARSE-D2', 'Size of the cache', 'Two megabytes.')
    rewrite('PARSE-D1', DECISION['name'], 'One file.')
    assert writer.write('correction', _fixed(answer, **moved)).option_text == 'One megabyte.'
    assert writer.write('correction', _fixed(answer)).option_text == 'The old one.'
    assert fold(writer.folder, writer.clock).problems == []


def test_the_fix_for_an_option_says_which_text_of_the_question_counts(writer: Writer) -> None:
    others = [{'label': 'x', 'text': 'One file.'}, {'label': 'y', 'text': 'Many files.'}]
    writer.write('decision', DECISION)
    writer.write('decision', {**DECISION, 'name': 'Size of the cache', 'options': others})
    answer = writer.write('answer', CHOSEN).id
    moved = {'decision': 'PARSE-D2', 'option': 'x'}

    message = writer.refused('correction', _fixed(answer, **{**moved, 'option': 'a'}))
    assert _fix(message) == 'name an option that question has now'

    writer.write('correction', _fixed(answer, **moved))
    entry = {**DECISION, 'options': others}
    writer.write('correction', {'replaces': 'PARSE-D1', 'reason': 'Unclear.', 'entry': entry})
    message = writer.refused('correction', _fixed(answer, option='x'))
    assert _fix(message) == 'name an option the question had when it was answered'
    assert writer.write('correction', _fixed(answer)).option_text == 'The old one.'

    lost = writer.refused('correction', _fixed(answer, decision='PARSE-D7'))
    assert 'the program has now' in _fix(lost)


# The series that a settled question blocks


SETTLED = {
    'answered': CHOSEN,
    'withdrawn': {'decision': 'PARSE-D1', 'outcome': 'withdrawn', 'reason': 'Not needed.'},
}
RETURNED = {'decision': 'PARSE-D1', 'outcome': 'returned', 'words': 'What is it for?'}


def _blocking(writer: Writer, answer: dict | None) -> str | None:
    """`PARSE-D1`, rewritten once, blocks `PARSE-S1`; the id of its answer when it has one."""
    fields = {**DECISION, 'blocks': ['PARSE-S1']}
    writer.write('series', _series('Tokenizer'))
    writer.write('decision', fields)
    writer.write('correction', {'replaces': 'PARSE-D1', 'reason': 'Unclear.', 'entry': fields})
    return writer.write('answer', answer).id if answer else None


VOID_THE_SERIES = {'replaces': 'PARSE-S1', 'reason': 'Recorded by mistake.'}


@pytest.mark.parametrize('answer', SETTLED.values(), ids=SETTLED)
def test_a_series_that_only_settled_questions_block_can_be_voided(
    writer: Writer, answer: dict
) -> None:
    _blocking(writer, answer)

    writer.write('correction', VOID_THE_SERIES)

    state = fold(writer.folder, writer.clock)
    assert state.problems == []
    assert [item.blocks for item in state.decisions] == [()]


@pytest.mark.parametrize('answer', [None, RETURNED], ids=['open', 'returned'])
def test_a_series_that_a_waiting_question_blocks_is_not_voided(
    writer: Writer, answer: dict | None
) -> None:
    _blocking(writer, answer)

    message = writer.refused('correction', VOID_THE_SERIES)

    # The file listed is the correction that gave the text, and a correction is not corrected.
    assert '-correction-' in message
    assert 'a `correction` of the question it rewrote, by its code' in _fix(message)
    entry = {'replaces': 'PARSE-D1', 'reason': 'It blocks nothing.', 'entry': DECISION}
    writer.write('correction', entry)
    writer.write('correction', VOID_THE_SERIES)
    assert fold(writer.folder, writer.clock).problems == []


@pytest.mark.parametrize('how', ['returned', 'voided', 'corrected'])
def test_a_settled_question_whose_series_was_voided_does_not_wait_again(
    writer: Writer, how: str
) -> None:
    answer = _blocking(writer, CHOSEN)
    writer.write('correction', VOID_THE_SERIES)
    void = {'replaces': answer, 'reason': 'Not his words.'}
    kind, fields = {
        'returned': ('answer', RETURNED),
        'voided': ('correction', void),
        'corrected': ('correction', {**void, 'entry': RETURNED}),
    }[how]

    message = writer.refused(kind, fields)

    assert '`PARSE-S1`' in message
    assert 'record a new `decision`' in _fix(message)
    # What it can still take is another answer that settles it.
    writer.write('answer', {**CHOSEN, 'option': 'b'})
    writer.write('answer', SETTLED['withdrawn'])
    assert fold(writer.folder, writer.clock).problems == []


# Codes and ids


def test_a_code_that_an_answer_still_names_is_not_given_again(writer: Writer) -> None:
    decision = writer.write('decision', DECISION)
    writer.write('answer', CHOSEN)
    decision.path.unlink()
    (writer.folder / 'codes' / 'PARSE-D1').unlink()

    assert writer.write('decision', DECISION).code == 'PARSE-D2'


@pytest.mark.parametrize('names_it', ['state', 'decision', 'correction'])
def test_a_code_that_only_another_entry_names_is_not_given_again(
    writer: Writer, names_it: str
) -> None:
    series = writer.write('series', _series('Tokenizer'))
    fields = {
        'state': ACTIVE,
        'decision': {**DECISION, 'blocks': ['PARSE-S1']},
        'correction': {'replaces': 'PARSE-S1', 'reason': 'Recorded by mistake.'},
    }[names_it]
    writer.write(names_it, fields)
    series.path.unlink()
    (writer.folder / 'codes' / 'PARSE-S1').unlink()

    assert writer.write('series', _series('Emitter')).code == 'PARSE-S2'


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


@pytest.mark.parametrize('by_code', [True, False], ids=['by its code', 'by its id'])
def test_a_withdrawn_question_is_not_rewritten(writer: Writer, by_code: bool) -> None:
    decision = writer.write('decision', DECISION)
    withdrawn = {'decision': 'PARSE-D1', 'outcome': 'withdrawn', 'reason': 'Not needed.'}
    answer = writer.write('answer', withdrawn)
    replaces = 'PARSE-D1' if by_code else decision.id
    rewrite = {'replaces': replaces, 'reason': 'Plain words.', 'entry': DECISION}

    message = writer.refused('correction', rewrite)

    assert 'PARSE-D1 was withdrawn' in message
    assert 'new `decision`' in _fix(message)
    # Once the withdrawal itself is voided, the question is open and takes a new text.
    writer.write('correction', {'replaces': answer.id, 'reason': 'It is still asked.'})
    writer.write('correction', rewrite)


def test_a_rewrite_of_a_withdrawn_question_that_is_in_the_folder_is_read(writer: Writer) -> None:
    writer.write('decision', DECISION)
    withdrawn = {'decision': 'PARSE-D1', 'outcome': 'withdrawn', 'reason': 'Not needed.'}
    writer.write('answer', withdrawn)
    entry = {**DECISION, 'context': 'In plain words.'}
    rewrite = {'replaces': 'PARSE-D1', 'reason': 'Plain words.', 'entry': entry}
    writer.put('20261225T204010000Z-correction-00000000', **rewrite)

    state = fold(writer.folder, writer.clock)

    assert state.problems == []
    assert [(item.standing, item.context) for item in state.decisions] == [
        ('withdrawn', 'In plain words.')
    ]


@pytest.mark.parametrize('place', ['an entry', 'a correction', 'the entry of a correction'])
@pytest.mark.parametrize(
    ('clock', 'day', 'accepted'),
    [
        ('2026-12-25T23:59', '2026-12-26', True),
        ('2026-12-25T23:59', '2026-12-27', False),
        ('2026-12-26T00:01', '2026-12-27', True),
        # Late on the 25th at three hours behind UTC, where it is the 26th.
        ('2026-12-25T23:59-03:00', '2026-12-27', True),
        ('2026-12-25T23:59-03:00', '2026-12-28', False),
        ('9999-12-31T23:59', '9999-12-31', True),
    ],
)
def test_a_fact_is_not_dated_after_the_next_day(
    writer: Writer, place: str, clock: str, day: str, accepted: bool
) -> None:
    writer.write('series', _series('Tokenizer'))
    kind, fields = {
        'an entry': ('state', {**ACTIVE, 'happened_on': day}),
        'a correction': (
            'correction',
            {'replaces': 'PARSE-S1', 'reason': 'Recorded by mistake.', 'happened_on': day},
        ),
        'the entry of a correction': (
            'correction',
            {
                'replaces': 'PARSE-S1',
                'reason': 'The day was wrong.',
                'entry': {**_series('Tokenizer'), 'happened_on': day},
            },
        ),
    }[place]
    now = datetime.fromisoformat(clock)
    writer.clock = now if now.tzinfo else now.replace(tzinfo=UTC)
    writer.clock -= timedelta(seconds=1)

    if accepted:
        writer.write(kind, fields)
    else:
        message = writer.refused(kind, fields)
        assert '`happened_on`' in message
        assert day in message
        assert ('in `entry`' in message) == (place == 'the entry of a correction')
        # Without the field, the entry that is corrected keeps the day it has.
        assert ('leave' in _fix(message)) == (place != 'the entry of a correction')


def test_a_program_is_not_voided(writer: Writer) -> None:
    program = fold(writer.folder, writer.clock).program
    assert program is not None

    message = writer.refused('correction', {'replaces': program.id, 'reason': 'Another name.'})

    assert 'give the `correction` an `entry`' in message


@pytest.mark.parametrize('target', ['nothing', 'the-correction'])
def test_new_fields_for_what_has_none_are_refused(writer: Writer, target: str) -> None:
    writer.write('decision', DECISION)
    correction = writer.write('correction', {'replaces': 'PARSE-D1', 'reason': 'Not asked.'})
    replaces = correction.id if target == 'the-correction' else 'PARSE-D7'

    message = writer.refused(
        'correction', {'replaces': replaces, 'reason': 'Again.', 'entry': {'half': '\ud800'}}
    )

    assert 'rewrites nothing' in message


@pytest.mark.parametrize('voided', ['the answer', 'the question'])
def test_an_answer_that_is_voided_or_has_no_question_is_not_corrected(
    writer: Writer, voided: str
) -> None:
    question = writer.write('decision', DECISION)
    answer = writer.write('answer', CHOSEN)
    # A question is voided under its answer by a writer that had not read the answer.
    target = answer if voided == 'the answer' else question
    void = {'replaces': target.id, 'reason': 'Recorded by mistake.'}
    writer.put('20261225T204003500Z-correction-00000000', **void)

    for fields in (CHOSEN, {'decision': 'PARSE-D1', 'outcome': 'returned', 'words': 'What?'}):
        message = writer.refused(
            'correction', {'replaces': answer.id, 'reason': 'His words.', 'entry': fields}
        )
        lacking = 'rewrites nothing' if voided == 'the answer' else 'the decision `PARSE-D1`'
        assert lacking in message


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


def test_an_option_that_is_missing_is_the_one_field_asked_for(writer: Writer) -> None:
    writer.write('decision', DECISION)
    answer = {name: value for name, value in CHOSEN.items() if name != 'option'}

    message = writer.refused('answer', answer)

    assert '`option` is missing' in message
    assert 'option_text' not in message


def test_the_program_is_corrected_by_its_prefix(writer: Writer) -> None:
    fields = {'replaces': 'PARSE', 'reason': 'A new name.', 'entry': {**PROGRAM, 'name': 'New'}}
    writer.write('correction', fields)

    program = fold(writer.folder, writer.clock).program
    assert program is not None
    assert program.name == 'New'


def test_a_term_does_not_take_the_code_of_the_program(writer: Writer) -> None:
    term = {'code': 'PARSE', 'name': 'The parser', 'where': 'docs/grammar.md'}

    assert '`PARSE`' in writer.refused('term', term)
    assert writer.write('term', {**term, 'code': 'EMIT'}).code == 'EMIT'


def _fix(message: str) -> str:
    return message.split('Fix: ', 1)[1]


def test_the_fix_for_naming_a_correction_is_what_the_reader_says(writer: Writer) -> None:
    decision = writer.write('decision', DECISION)
    rewrite = {'replaces': 'PARSE-D1', 'reason': 'Plain words.', 'entry': DECISION}
    rewritten = writer.write('correction', rewrite)
    named = {'replaces': rewritten.id, 'reason': 'It was wrong.'}
    assert _fix(writer.refused('correction', named)) == f'name `{decision.id}` in `replaces`'

    void = writer.write('correction', {'replaces': 'PARSE-D1', 'reason': 'Not a question.'})
    named = {'replaces': void.id, 'reason': 'It was a question.'}
    assert _fix(writer.refused('correction', named)) == 'record the fact again, as a new entry'

    named = {'replaces': 'PARSE-D7', 'reason': 'It was wrong.'}
    assert 'the program has now' in _fix(writer.refused('correction', named))


# What makes a listed problem larger is a new problem


def test_a_label_that_two_terms_hold_takes_no_third(writer: Writer) -> None:
    term = {'code': 'G-14', 'name': 'Trailing comma rule', 'where': 'docs/grammar.md'}
    writer.write('term', term)
    writer.put('20261225T204001500Z-term-00000000', **term)

    assert 'G-14' in writer.refused('term', term)


def test_one_of_three_holders_of_a_label_can_be_voided(writer: Writer) -> None:
    term = {'code': 'G-14', 'name': 'Trailing comma rule', 'where': 'docs/grammar.md'}
    first = writer.write('term', term)
    for digits in ('00000000', '00000001'):
        writer.put(f'20261225T204001500Z-term-{digits}', **term)

    writer.write('correction', {'replaces': first.id, 'reason': 'Recorded twice.'})

    (problem,) = fold(writer.folder, writer.clock).problems
    assert problem.kind == CODE_HELD_TWICE
    assert len(problem.about) == 2


def test_a_second_missing_name_in_one_entry_is_a_new_problem(writer: Writer) -> None:
    writer.write('series', _series('Tokenizer'))
    writer.write('series', _series('Emitter'))
    writer.write('decision', {**DECISION, 'blocks': ['PARSE-S1', 'PARSE-S2']})
    # A writer that had not read the question yet.
    void = {'replaces': 'PARSE-S1', 'reason': 'Recorded by mistake.'}
    writer.put('20261225T204004000Z-correction-00000000', **void)
    assert [item.kind for item in fold(writer.folder, NOW).problems] == [NAMES_NOTHING]

    assert 'PARSE-S2' in writer.refused('correction', {**void, 'replaces': 'PARSE-S2'})


def test_a_correction_that_changes_only_the_words_of_a_problem_is_accepted(
    writer: Writer,
) -> None:
    first = writer.write('decision', DECISION)
    second = '20261225T204002500Z-decision-00000000'
    writer.put(second, code='PARSE-D1', **{**DECISION, 'name': 'Size of the cache'})
    answer = writer.write('answer', {**CHOSEN, 'decision': first.id})
    # A writer that had not read the answer yet.
    void = {'replaces': first.id, 'reason': 'Two hold it.'}
    writer.put('20261225T204003500Z-correction-00000000', **void)
    (problem,) = fold(writer.folder, writer.clock).problems
    assert f'that `{first.id}` held' in problem.detail
    assert problem.about == {'PARSE-D1'}

    writer.write('correction', {**void, 'replaces': second})

    (problem,) = fold(writer.folder, writer.clock).problems
    assert problem.where == f'entries/{answer.id}.json'
    assert 'held' not in problem.detail


# What cannot run


def _hold(monkeypatch: pytest.MonkeyPatch, held: Path, seconds: float = 3600) -> None:
    """Refuse every open of one entry file for that long, as a program that holds it does."""
    real, until = Path.read_bytes, time.monotonic() + seconds

    def read_bytes(path: Path) -> bytes:
        if path == held and time.monotonic() < until:
            raise PermissionError(13, 'held by another program', str(path))
        return real(path)

    monkeypatch.setattr(Path, 'read_bytes', read_bytes)


@pytest.mark.parametrize('held', ['program', 'decision', 'correction', 'answer'])
def test_nothing_is_checked_against_a_program_that_was_not_read_whole(
    writer: Writer, monkeypatch: pytest.MonkeyPatch, held: str
) -> None:
    rewrite = {'replaces': 'PARSE-D1', 'reason': 'Plain words.', 'entry': DECISION}
    writer.write('decision', DECISION)
    if held in ('correction', 'answer'):
        writer.write('answer', {'decision': 'PARSE-D1', 'outcome': 'returned', 'words': 'What?'})
        writer.write('correction', rewrite)
    if held == 'answer':
        writer.write('answer', CHOSEN)
    path = sorted((writer.folder / 'entries').glob(f'*-{held}-*.json'))[-1]
    # Each would be accepted, and wrongly, if the held file were left out.
    kind, fields = {
        'program': ('program', PROGRAM),
        'decision': ('decision', DECISION),
        'correction': ('answer', CHOSEN),
        'answer': ('correction', rewrite),
    }[held]
    monkeypatch.setattr(work_register_store, 'HELD_SECONDS', 0.1)
    _hold(monkeypatch, path)

    assert path.name in writer.cannot_run(kind, fields)


def test_a_file_that_another_writer_is_moving_is_waited_for(
    writer: Writer, monkeypatch: pytest.MonkeyPatch
) -> None:
    _hold(monkeypatch, writer.write('decision', DECISION).path, seconds=1)

    assert writer.write('answer', CHOSEN).option_text == 'The old one.'


def test_a_file_that_cannot_be_opened_can_be_voided_by_its_name(
    writer: Writer, monkeypatch: pytest.MonkeyPatch
) -> None:
    held = writer.write('decision', DECISION)
    monkeypatch.setattr(work_register_store, 'HELD_SECONDS', 0.1)
    _hold(monkeypatch, held.path)
    void = {'replaces': held.id, 'reason': 'It cannot be read.'}

    assert held.path.name in writer.cannot_run('correction', {**void, 'entry': DECISION})
    writer.write('correction', void)

    assert fold(writer.folder, writer.clock).problems == []
    # It is out of the program whatever it holds, so it stops no later entry.
    assert writer.write('decision', DECISION).code == 'PARSE-D2'


def test_a_file_voided_while_it_was_held_stays_voided_when_it_opens(
    writer: Writer, monkeypatch: pytest.MonkeyPatch
) -> None:
    writer.clock += timedelta(hours=1)
    held = writer.write('decision', DECISION)
    writer.clock -= timedelta(hours=1)
    with monkeypatch.context() as patch:
        patch.setattr(work_register_store, 'HELD_SECONDS', 0.1)
        _hold(patch, held.path)
        writer.write('correction', {'replaces': held.id, 'reason': 'It cannot be read.'})

    state = fold(writer.folder, writer.clock)
    assert state.decisions == ()
    assert state.problems == []


def test_a_correction_that_cannot_be_opened_is_not_voided_by_its_name(
    writer: Writer, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The reader voids no correction in force, so this one would take effect again once opened.
    writer.write('decision', DECISION)
    rewrite = {'replaces': 'PARSE-D1', 'reason': 'Plain words.', 'entry': DECISION}
    held = writer.write('correction', rewrite)
    monkeypatch.setattr(work_register_store, 'HELD_SECONDS', 0.1)
    _hold(monkeypatch, held.path)

    message = writer.cannot_run('correction', {'replaces': held.id, 'reason': 'Unreadable.'})

    assert held.path.name in message
    assert 'would take effect again' in message


@pytest.mark.parametrize('voided', ['program', 'decision'])
def test_a_program_whose_file_cannot_be_opened_asks_for_the_file(
    writer: Writer, monkeypatch: pytest.MonkeyPatch, voided: str
) -> None:
    writer.write('decision', DECISION)
    held = {
        kind: next((writer.folder / 'entries').glob(f'*-{kind}-*.json'))
        for kind in ('program', voided)
    }
    monkeypatch.setattr(work_register_store, 'HELD_SECONDS', 0.1)
    for path in held.values():
        _hold(monkeypatch, path)

    void = {'replaces': held[voided].stem, 'reason': 'It cannot be read.'}
    message = writer.cannot_run('correction', void)

    assert held['program'].name in message
    assert 'make it readable' in _fix(message)
    assert 'keel record' not in message


def test_a_name_with_the_last_time_there_is_stops_the_write_until_it_is_voided(
    writer: Writer,
) -> None:
    last = '99991231T235959999Z-state-00000000'
    (writer.folder / 'entries' / f'{last}.json').write_bytes(b'{')

    assert f'{last}.json' in writer.cannot_run('decision', DECISION)

    writer.write('correction', {'replaces': last, 'reason': 'A damaged file.'})
    assert writer.write('decision', DECISION).id.startswith('20261225T')
    assert fold(writer.folder, writer.clock).problems == []


def _refuse_moves(monkeypatch: pytest.MonkeyPatch) -> None:
    def replace(source: Path, _target: Path) -> None:
        raise PermissionError(13, 'held by another program', str(source))

    monkeypatch.setattr(os, 'replace', replace)
    monkeypatch.setattr(work_register_store, 'HELD_SECONDS', 0.1)


def test_a_program_that_was_not_written_leaves_no_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _refuse_moves(monkeypatch)
    writer = Writer(tmp_path / 'data' / 'register')

    writer.cannot_run('program', PROGRAM)

    assert list(tmp_path.iterdir()) == []


def test_a_program_that_was_not_written_leaves_the_folders_it_found(
    writer: Writer, monkeypatch: pytest.MonkeyPatch
) -> None:
    (writer.root / 'EMIT').mkdir()
    _refuse_moves(monkeypatch)

    with pytest.raises(WorkRegisterError, match='no entry was written'):
        write_entry(writer.root, 'EMIT', 'program', PROGRAM, by='a session', clock=NOW)

    assert list((writer.root / 'EMIT').iterdir()) == []


def _age(code: Path) -> None:
    taken = time.time() - 61
    os.utime(code, (taken, taken))


@pytest.mark.parametrize('stalled_at', ['the-flush', 'a-try-of-the-move'])
def test_a_writer_that_stalled_for_a_minute_does_not_move_its_entry(
    writer: Writer, monkeypatch: pytest.MonkeyPatch, stalled_at: str
) -> None:
    # By then the reader lists the code as left behind, and another session may have voided it.
    code = writer.folder / 'codes' / 'PARSE-D1'
    writer.write('series', _series('Tokenizer'))
    real_fsync, tries = os.fsync, []

    def fsync(descriptor: int) -> None:
        real_fsync(descriptor)
        if stalled_at == 'the-flush':
            _age(code)

    def replace(source: Path, _target: Path) -> None:
        tries.append(source)
        _age(code)
        raise PermissionError(13, 'held by another program', str(source))

    monkeypatch.setattr(os, 'fsync', fsync)
    monkeypatch.setattr(os, 'replace', replace)

    with pytest.raises(WorkRegisterError, match='no entry was written') as found:
        writer.write('decision', DECISION)

    assert len(tries) == (0 if stalled_at == 'the-flush' else 1)
    assert list((writer.folder / 'entries').glob('*-decision-*')) == []
    assert list((writer.folder / 'entries').glob('.*')) == []
    # Removing the code would leave a correction of it naming nothing.
    assert code.exists()
    assert '`replaces` is `PARSE-D1`' in str(found.value)


def test_a_code_voided_while_its_writer_stalled_leaves_no_problem(
    writer: Writer, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_fsync = os.fsync

    def fsync(descriptor: int) -> None:
        real_fsync(descriptor)
        monkeypatch.setattr(os, 'fsync', real_fsync)
        _age(writer.folder / 'codes' / 'PARSE-D1')
        writer.write('correction', {'replaces': 'PARSE-D1', 'reason': 'It was left behind.'})

    monkeypatch.setattr(os, 'fsync', fsync)

    with pytest.raises(WorkRegisterError, match='no entry was written'):
        writer.write('decision', DECISION)

    state = fold(writer.folder, datetime.now(UTC))
    assert state.problems == []
    assert [item.code for item in state.voided] == ['PARSE-D1']
    assert writer.write('decision', DECISION).code == 'PARSE-D2'


def test_a_missing_register_is_told_from_a_program_that_is_not_open(tmp_path: Path) -> None:
    with pytest.raises(WorkRegisterError, match='KEEL_WORK_REGISTER'):
        Writer(tmp_path / 'register').write('series', _series('Tokenizer'))


def _record_term(writer: Writer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Result:
    source = tmp_path / 'term.json'
    term = {'code': 'G-14', 'name': 'Trailing comma rule', 'where': 'docs/grammar.md'}
    source.write_text(json.dumps(term), encoding='utf-8')
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(writer.root))
    return CliRunner().invoke(
        cli.app, ['record', 'PARSE', 'term', '--from', str(source), '--by', 'one']
    )


def test_a_program_that_is_not_open_says_how_many_problems_it_has(
    writer: Writer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (path,) = (writer.folder / 'entries').iterdir()
    path.write_bytes(b'{')

    done = _record_term(writer, tmp_path, monkeypatch)

    assert done.exit_code == 2, done.output
    assert 'is not open' in done.stdout
    (line,) = done.stderr.splitlines()
    assert '2 problems' in line
    assert 'keel status PARSE' in line


@pytest.mark.parametrize('missing', ['the program', 'the register'])
def test_a_program_with_no_folder_has_no_problem_to_tell(
    writer: Writer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    shutil.rmtree(writer.folder if missing == 'the program' else writer.root)

    done = _record_term(writer, tmp_path, monkeypatch)

    assert done.exit_code == 2, done.output
    assert done.stderr == ''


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
    assert root.read_bytes() == b''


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
    assert 'PARSE-S1' in done.stderr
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
    # The line with the code was not printed either.
    assert b'PARSE-S1' in done.stderr
    page = (writer.folder / 'STATUS.md').read_text(encoding='utf-8')
    assert 'PARSE-S1 — Tokenizer' in page


# The module


def test_the_store_starts_no_program_and_uses_no_network() -> None:
    tree = ast.parse(Path(work_register_store.__file__).read_text(encoding='utf-8'))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split('.')[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or '').split('.')[0])
    assert 'json' in imported
    assert not imported & {'subprocess', 'socket', 'urllib', 'http'}
