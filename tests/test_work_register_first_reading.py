"""Rules of the work register that a reader finds by using it: rewrites, dates, labels, repairs.

The tests drive the command line and read the files, the page and the legend. A register is built
through `keel record`, or as files when the rule is about what a folder may already hold. The
helpers are those of `test_work_record.py` and `test_work_status.py`.
"""

import json
import os
import re
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

import pytest

from keel.work_register_store import DEFAULT_LABELS
from tests import test_work_status
from tests.test_work_record import (
    ACTIVE,
    EMITTER,
    GRAMMAR,
    NEW_GRAMMAR,
    OLD_GRAMMAR,
    PROGRAM,
    TERM,
    TOKENIZER,
    Register,
    _chosen,
    _decision,
    _snapshot,
    _under_way,
)
from tests.test_work_status import (
    NOW,
    _changes,
    _Clock,
    _Disk,
    _full_form,
    _keel,
    _line,
    _ok,
    _question,
    _render,
    _rules,
    _section,
)

# The system clock of the process, set by the test and starting at `NOW`, and the place of a
# register that is written as files.
clock = test_work_status.clock
root = test_work_status.root

RETURNED = {'decision': 'PARSE-D1', 'outcome': 'returned', 'words': 'What is it for?'}
WITHDRAWN = {'decision': 'PARSE-D1', 'outcome': 'withdrawn', 'reason': 'It is not needed.'}
KEEP = {'option': 'a', 'option_text': 'Keep it beside the source.', 'words': 'a'}
MOVE = {'option': 'b', 'option_text': 'Move it to the build folder.', 'words': 'b'}


@pytest.fixture
def register(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Register:
    """A register whose root does not exist yet; a `_Disk` on the same root writes its files."""
    made = Register(tmp_path)
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(made.root))
    return made


def _label(key: str, **values: object) -> str:
    """The default text of a label. One that does not exist reads as a text nothing prints."""
    return DEFAULT_LABELS.get(key, '').format(**values) or f'(no label {key})'


def _fix(message: str) -> str:
    return message.split('Fix:', 1)[1]


def _legend(*codes: str) -> str:
    return _ok(_keel('legend', *codes)).stdout


def _problems(page: str) -> dict[str, str]:
    """The repair the page prints for each problem, by its code or its file without `.json`."""
    if '## Problems' not in page:
        return {}
    found = {}
    for line in filter(None, _section(page, '## Problems')):
        match = re.fullmatch(r'- `(?:entries/)?([^`]+?)(?:\.json)?`: .* Repair: (.*)\.', line)
        assert match, f'not a problem with its repair: {line}'
        found[match[1]] = match[2]
    return found


def _damage(register: Register, stem: str) -> bytes:
    """Cut an entry's file short; return what it held."""
    path = register.entries / f'{stem}.json'
    whole = path.read_bytes()
    path.write_bytes(whole[: len(whole) // 2])
    return whole


def test_each_new_label_has_the_default_the_document_gives() -> None:
    expected = {
        'change_voided_later': 'Voided later.',
        'repair_names_nothing_question': 'a `correction` with `entry`, whose `replaces` is the '
        'code of the question, gives it again with `blocks` put right',
        'repair_names_nothing_settled': 'what it names is put right, as listed for it or from a '
        'backup; this question and its answer stay',
        'repair_names_nothing_fact': 'a `correction` voids it; then the fact is recorded again, '
        'with the fields of its last `correction` when it has one',
        'repair_names_nothing_correction': 'a `correction` voids it; then what it corrected is '
        'corrected again, with the same fields and what they name put right',
        'problems_here_one': '; {count} problem in the register',
        'problems_here_many': '; {count} problems in the register',
    }
    assert {key: DEFAULT_LABELS.get(key, '') for key in expected} == expected


# A withdrawn question is not rewritten


def _rewrite(replaces: str = 'PARSE-D1') -> dict:
    entry = _decision(context='The tokenizer needs one of two grammars.')
    return {'replaces': replaces, 'reason': 'Plain words.', 'entry': entry}


@pytest.mark.parametrize(
    'before',
    [[], [RETURNED], [_chosen()]],
    ids=['at once', 'after a return', 'after a choice'],
)
@pytest.mark.parametrize('named', ['code', 'id'])
def test_the_rewrite_of_a_withdrawn_question_is_refused(
    register: Register, before: list[dict], named: str
) -> None:
    register.accept('program', PROGRAM)
    asked = register.accept('decision', _decision())
    for answer in (*before, WITHDRAWN):
        register.accept('answer', answer)

    message = register.refuse('correction', _rewrite(asked[named]))

    assert 'withdrawn' in message
    assert re.search(r'\bnew `?decision\b', message)


def test_a_question_withdrawn_by_a_corrected_answer_is_not_rewritten(register: Register) -> None:
    register.accept('program', PROGRAM)
    register.accept('decision', _decision())
    wrong = register.accept('answer', RETURNED)
    register.accept(
        'correction', {'replaces': wrong['id'], 'reason': 'He dropped it.', 'entry': WITHDRAWN}
    )

    assert 'withdrawn' in register.refuse('correction', _rewrite())


@pytest.mark.parametrize('case', ['open', 'returned', 'withdrawal voided', 'returned afterwards'])
def test_a_question_that_is_not_withdrawn_can_still_be_rewritten(
    register: Register, case: str
) -> None:
    register.accept('program', PROGRAM)
    register.accept('decision', _decision())
    if case in ('withdrawal voided', 'returned afterwards'):
        withdrawal = register.accept('answer', WITHDRAWN)
    if case == 'withdrawal voided':
        register.accept('correction', {'replaces': withdrawal['id'], 'reason': 'It is needed.'})
    if case.startswith('returned'):
        register.accept('answer', RETURNED)

    register.accept('correction', _rewrite())

    form = _full_form(_render(register.root), 'PARSE-D1')
    assert 'The tokenizer needs one of two grammars.' in form


def test_a_withdrawn_question_can_still_be_voided_with_its_answer(register: Register) -> None:
    register.accept('program', PROGRAM)
    register.accept('decision', _decision())
    withdrawal = register.accept('answer', WITHDRAWN)

    for name in (withdrawal['id'], 'PARSE-D1'):
        register.accept('correction', {'replaces': name, 'reason': 'Recorded by mistake.'})

    assert _problems(_render(register.root)) == {}


def test_of_two_questions_under_one_code_only_the_withdrawn_one_is_not_rewritten(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    first, second = (
        disk.add('decision', f'2026-12-20T1{n}:00', code='PARSE-D1', name=name, **_question())
        for n, name in enumerate(('Place of the cache', 'Size of the cache'))
    )
    (disk.codes / 'PARSE-D1').touch()
    disk.answer('2026-12-21T09:00', 'PARSE-D1', 'withdrawn', reason='It is not needed.')

    assert 'withdrawn' in register.refuse('correction', _rewrite(first))
    register.accept('correction', _rewrite(second))


def test_the_reader_takes_a_rewrite_of_a_withdrawn_question_as_before(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    code = disk.decision('2026-12-20T09:00', 'Place of the cache')
    disk.answer('2026-12-21T09:00', code, 'withdrawn', reason='It is not needed.')
    entry = {'name': 'Place of the cache', **_question(context='A better text.')}
    disk.add('correction', '2026-12-22T09:00', replaces=code, reason='Plain words.', entry=entry)

    assert _problems(_render(register.root)) == {}
    text = _legend(code)
    assert 'A better text.' in text
    assert 'How it stands: withdrawn.' in text


# The option of a corrected answer

SAME_LABELS = [
    {'label': 'a', 'text': 'Keep accepting the trailing comma.'},
    {'label': 'b', 'text': 'Refuse the trailing comma.'},
]
ONE_MORE = [*SAME_LABELS, {'label': 'c', 'text': 'Ask at each file.'}]
OTHER_LABELS = [
    {'label': 'x', 'text': 'Keep accepting the trailing comma.'},
    {'label': 'y', 'text': 'Refuse the trailing comma.'},
]


def _with_options(options: list[dict], name: str = 'Which grammar the tokenizer follows') -> dict:
    advice = {'option': 'none', 'reason': 'Both work.'}
    return _decision(name=name, options=options, recommendation=advice)


def _return_and_rewrite(register: Register, options: list[dict]) -> None:
    register.accept('answer', RETURNED)
    entry = _with_options(options)
    register.accept(
        'correction', {'replaces': 'PARSE-D1', 'reason': 'Plain words.', 'entry': entry}
    )


def _corrected(answer: Mapping[str, str], **changes: object) -> dict:
    """The fields of a correction that gives the owner's words again, and `changes`."""
    entry = _chosen(words='Pode ser a, sim.', **changes)
    return {'replaces': answer['id'], 'reason': 'His words were cut.', 'entry': entry}


@pytest.fixture
def answered(register: Register) -> dict:
    """The answer `a` to PARSE-D1, whose options are `a` and `b`."""
    register.accept('program', PROGRAM)
    register.accept('decision', _decision())
    return register.accept('answer', _chosen())


@pytest.mark.parametrize('options', [SAME_LABELS, OTHER_LABELS], ids=['same labels', 'others'])
def test_new_words_of_an_old_answer_keep_the_text_he_chose(
    register: Register, answered: dict, options: list[dict]
) -> None:
    _return_and_rewrite(register, options)

    result = register.record('correction', _corrected(answered))

    assert result.exit_code == 0, result.output
    assert f'option: {OLD_GRAMMAR}' in result.stdout.splitlines()
    assert register.read(register.names()[-1])['entry']['option_text'] == OLD_GRAMMAR
    assert _problems(_render(register.root)) == {}
    text = _legend('PARSE-D1')
    assert f'answered, (a) {OLD_GRAMMAR}' in text
    assert 'Pode ser a, sim.' in text
    assert 'How it stands: open' in text


@pytest.mark.parametrize('options', [SAME_LABELS, OTHER_LABELS], ids=['same labels', 'others'])
def test_another_option_of_an_old_answer_has_the_text_it_had_then(
    register: Register, answered: dict, options: list[dict]
) -> None:
    _return_and_rewrite(register, options)

    entry = register.accept('correction', _corrected(answered, option='b'))

    assert entry['entry']['option_text'] == NEW_GRAMMAR


def test_an_answer_corrected_again_keeps_the_time_of_the_answer(
    register: Register, answered: dict
) -> None:
    register.accept('correction', _corrected(answered, option='b'))
    _return_and_rewrite(register, OTHER_LABELS)

    for option, text in (('a', OLD_GRAMMAR), ('b', NEW_GRAMMAR)):
        entry = register.accept('correction', _corrected(answered, option=option))
        assert entry['entry']['option_text'] == text
    assert _problems(_render(register.root)) == {}


def test_an_answer_between_two_rewrites_keeps_the_text_of_the_first(
    register: Register, answered: dict
) -> None:
    _return_and_rewrite(register, SAME_LABELS)
    second = register.accept('answer', _chosen())
    last = [{'label': 'a', 'text': 'Both, by a flag.'}, {'label': 'b', 'text': 'Neither.'}]
    _return_and_rewrite(register, last)

    entry = register.accept('correction', _corrected(second))

    assert entry['entry']['option_text'] == 'Keep accepting the trailing comma.'


@pytest.mark.parametrize('option', ['c', 'z'], ids=['added by the rewrite', 'never there'])
def test_an_option_the_question_did_not_have_then_is_refused(
    register: Register, answered: dict, option: str
) -> None:
    _return_and_rewrite(register, ONE_MORE)

    message = register.refuse('correction', _corrected(answered, option=option))

    assert f'`{option}`' in message
    assert 'answered' in _fix(message)


def test_an_old_answer_can_still_become_one_of_no_option(
    register: Register, answered: dict
) -> None:
    _return_and_rewrite(register, OTHER_LABELS)

    entry = register.accept(
        'correction', _corrected(answered, option='other', text='Both, by a flag.')
    )

    assert 'option_text' not in entry['entry']


def test_an_answer_to_a_question_never_rewritten_is_corrected_as_before(
    register: Register, answered: dict
) -> None:
    for option, text in (('b', NEW_GRAMMAR), ('a', OLD_GRAMMAR)):
        entry = register.accept('correction', _corrected(answered, option=option))
        assert entry['entry']['option_text'] == text


@pytest.mark.parametrize(
    ('options', 'option'), [(SAME_LABELS, 'a'), (OTHER_LABELS, 'x')], ids=['same labels', 'others']
)
def test_an_answer_moved_to_another_question_has_the_text_that_one_has_now(
    register: Register, options: list[dict], option: str
) -> None:
    name = 'Name of the package'
    register.accept('program', PROGRAM)
    register.accept('decision', _decision())
    register.accept('decision', _decision(name=name))
    answer = register.accept('answer', _chosen())
    register.accept('answer', {**RETURNED, 'decision': 'PARSE-D2'})
    rewritten = _with_options(options, name)
    register.accept(
        'correction', {'replaces': 'PARSE-D2', 'reason': 'Plain words.', 'entry': rewritten}
    )

    entry = register.accept('correction', _corrected(answer, decision='PARSE-D2', option=option))

    assert entry['entry']['option_text'] == 'Keep accepting the trailing comma.'
    assert _problems(_render(register.root)) == {}


def test_an_answer_that_goes_back_to_a_question_is_checked_against_what_it_had_then(
    register: Register,
) -> None:
    name = 'Name of the package'
    register.accept('program', PROGRAM)
    register.accept('decision', _decision())
    register.accept('decision', _with_options(OTHER_LABELS, name))
    answer = register.accept('answer', _chosen())

    # To a question it was never with, the options are those of now, and the fix says so.
    fix = _fix(register.refuse('correction', _corrected(answer, decision='PARSE-D2')))
    assert 'has now' in fix
    register.accept('correction', _corrected(answer, decision='PARSE-D2', option='x'))

    entry = _with_options(OTHER_LABELS)
    register.accept('correction', {'replaces': 'PARSE-D1', 'reason': 'Plain.', 'entry': entry})
    message = register.refuse('correction', _corrected(answer, option='x'))
    assert '`x`' in message
    assert 'has now' not in _fix(message)
    assert 'had' in _fix(message)

    back = register.accept('correction', _corrected(answer))
    assert back['entry']['option_text'] == OLD_GRAMMAR


def _two_under_one_code(disk: _Disk) -> tuple[str, str]:
    """Two questions that hold PARSE-D1, as two folders merged by hand leave them; their ids."""
    names = ('Place of the cache', 'Size of the cache')
    sizes = [{'label': 'a', 'text': 'Ten files.'}, {'label': 'b', 'text': 'A hundred files.'}]
    (disk.codes / 'PARSE-D1').touch()
    first = disk.add('decision', '2026-12-20T10:00', code='PARSE-D1', name=names[0], **_question())
    fields = _question(options=sizes)
    second = disk.add('decision', '2026-12-20T11:00', code='PARSE-D1', name=names[1], **fields)
    return first, second


def _moved_cache(**changes: object) -> dict:
    options = [{'label': 'a', 'text': 'In the source.'}, {'label': 'b', 'text': 'In the build.'}]
    return {'name': 'Place of the cache', **_question(options=options, **changes)}


def test_of_two_questions_under_one_code_the_answered_one_gives_the_text(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    first, _ = _two_under_one_code(disk)
    answer = disk.answer('2026-12-21T09:00', 'PARSE-D1', 'chosen', **KEEP)
    disk.answer('2026-12-21T10:00', 'PARSE-D1', 'returned', words='What is it for?')
    disk.add(
        'correction',
        '2026-12-21T11:00',
        replaces=first,
        reason='Plain words.',
        entry=_moved_cache(),
    )

    entry = register.accept('correction', _corrected({'id': answer}))

    assert entry['entry']['option_text'] == 'Keep it beside the source.'


def test_an_answer_moved_to_a_code_two_questions_hold_names_the_one_that_is_meant(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    first, second = _two_under_one_code(disk)
    fields = {'code': 'PARSE-D2', 'name': 'Name of the cache'}
    disk.add('decision', '2026-12-20T12:00', **fields, **_question())
    answer = disk.answer('2026-12-21T09:00', 'PARSE-D2', 'chosen', **MOVE)
    moved = _corrected({'id': answer}, option='b')

    message = register.refuse('correction', moved)
    moved['entry']['decision'] = first
    entry = register.accept('correction', moved)

    assert first in message and second in message
    assert entry['entry']['decision'] == 'PARSE-D1'
    assert entry['refers_to'] == {'PARSE-D1': first}
    assert entry['entry']['option_text'] == 'Move it to the build folder.'


def test_an_answer_never_passes_to_another_question_under_its_code(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    first, _ = _two_under_one_code(disk)
    answer = disk.answer('2026-12-21T09:00', 'PARSE-D1', 'chosen', **KEEP)
    disk.add('correction', '2026-12-21T10:00', replaces=first, reason='Recorded twice.')

    message = register.refuse('correction', _corrected({'id': answer}))

    assert f'`PARSE-D1` that `{first}` held' in message


@pytest.mark.parametrize('option', ['a', 'x'], ids=['of the answer', 'of the rewrite'])
def test_the_reader_checks_a_corrected_answer_against_the_question_he_answered(
    register: Register, clock: _Clock, option: str
) -> None:
    disk = _Disk(register.root)
    code = disk.decision('2026-12-20T09:00', 'Place of the cache')
    answer = disk.answer('2026-12-21T09:00', code, 'chosen', **KEEP)
    disk.answer('2026-12-21T10:00', code, 'returned', words='What is it for?')
    renamed = {
        **_moved_cache(recommendation={'option': 'none', 'reason': 'Both work.'}),
        'options': [{'label': 'x', 'text': 'In the source.'}, {'label': 'y', 'text': 'Outside.'}],
    }
    disk.add('correction', '2026-12-21T11:00', replaces=code, reason='Plain.', entry=renamed)
    text = 'Keep it beside the source.' if option == 'a' else 'In the source.'
    chosen = {'option': option, 'option_text': text, 'words': 'The first one.'}
    entry = {'decision': code, 'outcome': 'chosen', **chosen}
    fields = {'replaces': answer, 'reason': 'His words were cut.', 'entry': entry}
    correction = disk.add('correction', '2026-12-21T12:00', **fields)

    listed = _problems(_render(register.root))

    assert list(listed) == ([] if option == 'a' else [correction])
    assert ('The first one.' in _legend(code)) is (option == 'a')


# An entry voided later, in the list of changes


@pytest.mark.parametrize('voided', [0, 1], ids=['the first', 'the second'])
@pytest.mark.parametrize('form', ['page', 'long form'])
def test_of_two_answers_of_one_day_the_voided_one_says_so(
    root: Path, clock: _Clock, voided: int, form: str
) -> None:
    disk = _Disk(root)
    code = disk.decision('2026-12-20T09:00', 'Place of the cache')
    ids = [
        disk.answer('2026-12-21T09:00', code, 'chosen', **KEEP),
        disk.answer('2026-12-21T10:00', code, 'chosen', **MOVE),
    ]
    disk.add('correction', '2026-12-21T11:00', replaces=ids[voided], reason='He did not say it.')

    if form == 'page':
        lines = _changes(_render(root))
    else:
        lines = _section(_ok(_keel('status', 'PARSE', '--all')).stdout, '## Every change')
    texts = (KEEP['option_text'], MOVE['option_text'])
    (marked,) = (line for line in lines if texts[voided] in line)
    (other,) = (line for line in lines if texts[1 - voided] in line)

    assert marked.endswith(f' {texts[voided]} {_label("change_voided_later")}')
    assert other.endswith(f' {texts[1 - voided]}')


@pytest.mark.parametrize(
    ('fields', 'end'),
    [
        ({}, 'done (example/parser#1).'),
        ({'note': 'Half done'}, 'done (example/parser#1). Half done.'),
        (
            {'happened_on': '2026-12-20'},
            'done (example/parser#1). It happened on 2026-12-20.',
        ),
    ],
    ids=['alone', 'after a note with no period', 'after the day it happened'],
)
def test_a_voided_state_says_so_at_the_end_of_its_line(
    root: Path, clock: _Clock, fields: dict, end: str
) -> None:
    disk = _Disk(root)
    code = disk.series('2026-12-19T09:00', 'Tokenizer')
    wrong = disk.state('2026-12-21T09:00', code, 'done', **fields)
    disk.add('correction', '2026-12-22T09:00', replaces=wrong, reason='Too soon.')

    line = _line(_changes(_render(root)), '- 2026-12-21 ')

    expected = f'- 2026-12-21 · {code} — Tokenizer: {end} {_label("change_voided_later")}'
    assert line == expected


def test_a_line_of_any_other_entry_is_as_before(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    series = disk.series('2026-12-19T09:00', 'Tokenizer')
    gone = disk.series('2026-12-19T10:00', 'Emitter')
    code = disk.decision('2026-12-19T11:00', 'Place of the cache')
    disk.decision('2026-12-19T12:00', 'Size of the cache')
    kept = disk.state('2026-12-20T09:00', series, 'active')
    answer = disk.answer('2026-12-21T09:00', code, 'chosen', **KEEP)
    wrong = disk.state('2026-12-22T09:00', series, 'done')
    # Two are corrected with new fields, two leave the state with their codes, and one is voided.
    fields = {'series': series, 'state': 'active', 'evidence': 'example/parser#2'}
    disk.add('correction', '2026-12-23T09:00', replaces=kept, reason='The pull.', entry=fields)
    fields = {'decision': code, 'outcome': 'chosen', **KEEP, 'words': 'The first.'}
    disk.add('correction', '2026-12-23T10:00', replaces=answer, reason='Cut.', entry=fields)
    for name in (gone, 'PARSE-D2', wrong):
        disk.add('correction', '2026-12-24T09:00', replaces=name, reason='A mistake.')

    lines = _changes(_render(root))

    assert [line for line in lines if not line.startswith('- 2026-12-22 ')] == [
        '- 2026-12-24 · PARSE-S1 — Tokenizer: its entry of 2026-12-22 was voided. A mistake.',
        '- 2026-12-24 · PARSE-D2 — Size of the cache: voided. A mistake.',
        '- 2026-12-24 · PARSE-S2 — Emitter: voided. A mistake.',
        '- 2026-12-23 · PARSE-D1 — Place of the cache: its entry of 2026-12-21 was corrected. Cut.',
        '- 2026-12-23 · PARSE-S1 — Tokenizer: its entry of 2026-12-20 was corrected. The pull.',
        '- 2026-12-21 · PARSE-D1 — Place of the cache: answered, (a) Keep it beside the source.',
        '- 2026-12-20 · PARSE-S1 — Tokenizer: active (example/parser#2).',
        '- 2026-12-19 · PARSE-D2 — Size of the cache: asked.',
        '- 2026-12-19 · PARSE-D1 — Place of the cache: asked.',
        '- 2026-12-19 · PARSE-S2 — Emitter: series opened.',
        '- 2026-12-19 · PARSE-S1 — Tokenizer: series opened.',
    ]


# The repair of an entry that names something the state lacks


def _follow(register: Register, stem: str, repair: str, fields: Mapping, code: str = '') -> None:
    """Record what a printed repair says, to the letter; `fields` are those of the entry, right.

    `code` is that of a question, for a repair that names it so.
    """
    named = code if '`replaces` is the code of the question' in repair else stem
    correction = {'replaces': named, 'reason': 'As printed.'}
    if 'with `entry`' in repair:
        register.accept('correction', {**correction, 'entry': fields})
        return
    assert 'voids it' in repair, repair
    register.accept('correction', correction)
    if 'recorded again' in repair:
        register.accept(stem.split('-')[1], fields)


@pytest.mark.parametrize('returned', [False, True], ids=['open', 'returned'])
def test_the_repair_of_a_waiting_question_keeps_it_before_the_owner(
    register: Register, clock: _Clock, returned: bool
) -> None:
    register.accept('program', PROGRAM)
    register.accept('series', GRAMMAR)
    series = register.accept('series', TOKENIZER)
    asked = register.accept('decision', _decision(blocks=['PARSE-S1', 'PARSE-S2']))
    if returned:
        register.accept('answer', RETURNED)
    _damage(register, series['id'])
    repair = _problems(_render(register.root))[asked['id']]

    _follow(register, asked['id'], repair, _decision(blocks=['PARSE-S1']), 'PARSE-D1')

    page = _render(register.root)
    assert '### PARSE-D1 — ' in '\n'.join(_section(page, '## Waiting for you'))
    assert asked['id'] not in _problems(page)
    assert '1 decision waits for you, 1 blocks work' in page
    assert repair == _label('repair_names_nothing_question')


@pytest.mark.parametrize('answer', [_chosen(), WITHDRAWN], ids=['answered', 'withdrawn'])
def test_the_repair_of_a_settled_question_keeps_its_answer(
    register: Register, clock: _Clock, answer: dict
) -> None:
    register.accept('program', PROGRAM)
    series = register.accept('series', GRAMMAR)
    asked = register.accept('decision', _decision(blocks=['PARSE-S1']))
    register.accept('answer', answer)
    before = _legend('PARSE-D1')
    whole = _damage(register, series['id'])

    repair = _problems(_render(register.root))[asked['id']]

    assert 'voids it' not in repair, 'voiding the question takes its answer with it'
    assert repair == _label('repair_names_nothing_settled')
    (register.entries / f'{series["id"]}.json').write_bytes(whole)
    assert _problems(_render(register.root)) == {}
    assert _legend('PARSE-D1') == before


@pytest.mark.parametrize(
    ('kind', 'held', 'fact', 'fields', 'shown'),
    [
        (
            'decision',
            _decision(),
            'answer',
            {'decision': 'PARSE-D{}', 'outcome': 'chosen', 'option': 'a', 'words': 'Pode ser a.'},
            f'answered, (a) {OLD_GRAMMAR}',
        ),
        (
            'series',
            GRAMMAR,
            'state',
            {'series': 'PARSE-S{}', 'state': 'active', 'evidence': 'example/parser#12'},
            'active (example/parser#12).',
        ),
    ],
    ids=['answer', 'state'],
)
def test_the_repair_of_an_answer_or_a_state_records_the_fact_again(
    register: Register,
    clock: _Clock,
    kind: str,
    held: dict,
    fact: str,
    fields: dict,
    shown: str,
) -> None:
    def about(number: int) -> dict:
        return {key: value.replace('{}', str(number)) for key, value in fields.items()}

    register.accept('program', PROGRAM)
    lost = register.accept(kind, held)['id']
    named = register.accept(fact, about(1))['id']
    _damage(register, lost)

    # The damaged file first: what it held is recorded again under the next code.
    register.accept('correction', {'replaces': lost, 'reason': 'A damaged file.'})
    code = register.accept(kind, held)['code']
    assert code.endswith('2')
    listed = _problems(_render(register.root))
    assert list(listed) == [named]
    _follow(register, named, listed[named], about(2))

    assert _problems(_render(register.root)) == {}
    assert shown in _legend(code)
    assert listed[named] == _label('repair_names_nothing_fact')


def test_the_repair_of_a_correction_voids_it_as_before(register: Register, clock: _Clock) -> None:
    disk = _Disk(register.root)
    stray = disk.add('correction', '2026-12-20T09:00', replaces='PARSE-D9', reason='A mistake.')
    repair = _problems(_render(register.root))[stray]
    assert repair == _label('repair_names_nothing')
    assert repair == 'a `correction` voids it, also when it is itself a `correction`'

    _follow(register, stray, repair, {})

    assert _problems(_render(register.root)) == {}


def _of_every_sort(disk: _Disk) -> dict[str, str]:
    """Entries of every kind that name what the state lacks; the end of each one's repair key."""
    expected: dict[str, str] = {}

    def ask(number: int, code: str, sort: str) -> str:
        fields = {'code': code, 'name': f'Question {number}', **_question(blocks=['PARSE-S9'])}
        expected[disk.add('decision', f'2026-12-10T1{number}:00', **fields)] = sort
        return code

    waiting = ask(1, 'PARSE-D1', '_question')
    returned = ask(2, 'PARSE-D2', '_question')
    chosen = ask(3, 'PARSE-D3', '_settled')
    withdrawn = ask(4, 'PARSE-D4', '_settled')
    chosen_again = ask(5, 'PARSE-D5', '_settled')
    # The answers to a code that two questions hold belong to the first.
    ask(6, chosen, '_question')
    disk.answer('2026-12-11T09:00', returned, 'returned', words='What is it for?')
    disk.answer('2026-12-11T10:00', chosen, 'chosen', **KEEP)
    disk.answer('2026-12-11T11:00', withdrawn, 'withdrawn', reason='It is not needed.')
    disk.answer('2026-12-11T12:00', chosen_again, 'returned', words='What is it for?')
    disk.answer('2026-12-11T13:00', chosen_again, 'chosen', **KEEP)

    no_option = {'option': 'z', 'option_text': 'No such one.', 'words': 'z'}
    facts = (
        disk.answer('2026-12-12T09:00', 'PARSE-D9', 'returned', words='What is it for?'),
        disk.answer('2026-12-12T10:00', waiting, 'chosen', **no_option),
        disk.state('2026-12-12T11:00', 'PARSE-S9', 'active'),
    )
    expected |= dict.fromkeys(facts, '_fact')

    entry = {'name': 'Question 1', **_question(blocks=['PARSE-S9'])}
    reason = {'reason': 'Plain words.'}
    for fields in ({}, {'entry': entry}):
        nothing = disk.add(
            'correction', '2026-12-13T09:00', replaces='PARSE-D9', **reason, **fields
        )
        expected[nothing] = ''
    # The first question has the text of its rewrite, so it is listed there and not at its own file.
    del expected[min(disk.stems('decision'))]
    rewrite = disk.add('correction', '2026-12-13T10:00', replaces=waiting, **reason, entry=entry)
    expected[rewrite] = '_question'
    return expected


def test_each_entry_that_names_nothing_has_the_repair_of_its_sort(
    register: Register, clock: _Clock
) -> None:
    expected = _of_every_sort(_Disk(register.root))

    printed = _problems(_render(register.root))

    found = {stem: printed.get(stem, 'not listed') for stem in expected}
    wanted = {stem: _label(f'repair_names_nothing{sort}') for stem, sort in expected.items()}
    assert found == wanted
    # Nothing else is listed but the code that two questions hold.
    assert set(printed) - set(expected) == {'PARSE-D3'}


def test_a_file_that_cannot_be_opened_comes_before_each_of_these_repairs(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    expected = _of_every_sort(disk)
    # A folder in the place of a file is refused by every system.
    (disk.entries / '20261215T090000000Z-series-0badf00d.json').mkdir()

    printed = _problems(_render(register.root))

    assert {printed.get(stem) for stem in expected} == {_label('repair_after_opening')}


# A question whose text a correction gave, and the series that a question names

IN_FULL = _with_options(ONE_MORE)
THIRD = {'decision': 'PARSE-D1', 'outcome': 'chosen', 'option': 'c', 'words': 'Pergunte.'}
GONE = {**WITHDRAWN, 'reason': 'The files are gone.'}


def _repaired(
    register: Register,
    name: str,
    repair: str,
    again: Mapping[str, tuple[dict, dict]],
    backup: Mapping[str, bytes],
) -> bool:
    """Do what the page prints for one problem, to the letter; False when it is about another one.

    `again` holds, by kind, the fields an entry had at first and those its last correction gave;
    for a `correction` the last are its own, with what they name put right.
    """
    if 'what it names is put right' in repair:
        return False
    if name in backup and 'from a backup' in repair:
        (register.entries / f'{name}.json').write_bytes(backup[name])
        return True
    register.accept('correction', {'replaces': name, 'reason': 'As printed.'})
    if 'recorded again' in repair:
        kind = name.split('-')[1]
        first, last = again[kind]
        register.accept(kind, last if 'the fields of its last `correction`' in repair else first)
    if 'corrected again' in repair:
        assert 'correction' in again, f'what {name} corrected is gone, and the page says: {repair}'
        register.accept('correction', again['correction'][1])
    return True


def _repair_to_the_end(
    register: Register,
    again: Mapping[str, tuple[dict, dict]],
    backup: Mapping[str, bytes] | None = None,
) -> None:
    """Follow the printed repairs, the first that says what to do each time, until none is left."""
    for _ in range(10):
        listed = _problems(_render(register.root))
        if not listed:
            return
        done = any(
            _repaired(register, name, repair, again, backup or {})
            for name, repair in listed.items()
        )
        assert done, f'no printed repair can be followed, and these are left: {listed}'
    pytest.fail(f'the printed repairs do not end: {listed}')


@pytest.mark.parametrize('answer', [THIRD, GONE], ids=['answered', 'withdrawn'])
@pytest.mark.parametrize('returned', [True, False], ids=['returned first', 'while open'])
@pytest.mark.parametrize('kept', ['with a backup', 'with no backup'])
@pytest.mark.parametrize('left', [0.5, 0.1], ids=['its code is shown', 'its code is not shown'])
def test_a_rewritten_question_stays_settled_when_the_file_of_its_series_is_cut_short(
    register: Register, clock: _Clock, answer: dict, returned: bool, kept: str, left: float
) -> None:
    register.accept('program', PROGRAM)
    series = register.accept('series', TOKENIZER)['id']
    asked = register.accept('decision', _decision(blocks=['PARSE-S1']))['id']
    if returned:
        register.accept('answer', RETURNED)
    entry = {**IN_FULL, 'blocks': ['PARSE-S1']}
    rewrite = {'replaces': 'PARSE-D1', 'reason': 'A third option.', 'entry': entry}
    rewritten = register.accept('correction', rewrite)['id']
    register.accept('answer', answer)
    before = _legend('PARSE-D1')
    stands = next(line for line in before.splitlines() if line.startswith('How it stands: '))
    assert stands == (
        'How it stands: answered, (c) Ask at each file.'
        if answer is THIRD
        else 'How it stands: withdrawn. The files are gone.'
    )
    path = register.entries / f'{series}.json'
    whole = path.read_bytes()
    path.write_bytes(whole[: int(len(whole) * left)])
    # Two days before the clock, or a code no file explains would pass for a write in progress.
    os.utime(register.program / 'codes' / 'PARSE-S1', (1_797_984_000,) * 2)

    page = _render(register.root)
    text = _legend('PARSE-D1')
    assert '- 0 decisions wait for you' in page.splitlines()
    assert '## Waiting for you' not in page
    assert stands in text.splitlines()
    assert '- (c) Ask at each file.' in text.splitlines()
    listed = _problems(page)
    assert asked not in listed
    assert listed[rewritten] == _label('repair_names_nothing_settled')

    backup = {series: whole} if kept == 'with a backup' else {}
    _repair_to_the_end(register, {'series': (TOKENIZER, TOKENIZER)}, backup)

    page = _render(register.root)
    assert '## Problems' not in page
    assert '## Waiting for you' not in page
    text = _legend('PARSE-D1')
    assert stands in text.splitlines()
    assert '- (c) Ask at each file.' in text.splitlines()
    if backup:
        assert text == before
    else:
        assert 'PARSE-S2 — Tokenizer' in page


@pytest.mark.parametrize('first', [['PARSE-S1', 'PARSE-S2'], []], ids=['before too', 'only then'])
@pytest.mark.parametrize('standing', ['open', 'returned'])
def test_a_question_with_the_text_of_a_correction_is_listed_there_and_keeps_that_text(
    register: Register, clock: _Clock, first: list[str], standing: str
) -> None:
    register.accept('program', PROGRAM)
    register.accept('series', GRAMMAR)
    series = register.accept('series', TOKENIZER)['id']
    asked = register.accept('decision', _decision(**({'blocks': first} if first else {})))
    register.accept('answer', RETURNED)
    current = {**IN_FULL, 'context': 'The tokenizer needs one of three rules.'}
    entry = {**current, 'blocks': ['PARSE-S1', 'PARSE-S2']}
    rewrite = {'replaces': asked['id'], 'reason': 'A third option.', 'entry': entry}
    rewritten = register.accept('correction', rewrite)['id']
    if standing == 'returned':
        register.accept('answer', {**RETURNED, 'words': 'Which files?'})
    _damage(register, series)

    def has_its_text(text: str) -> bool:
        shown = text.splitlines()
        return '- The tokenizer needs one of three rules.' in shown and (
            '- (c) Ask at each file.' in shown
        )

    page = _render(register.root)
    listed = _problems(page)
    assert set(listed) == {series, rewritten}
    assert listed[rewritten] == _label('repair_names_nothing_question')
    assert has_its_text(_legend('PARSE-D1'))
    waits = '- 1 decision waits for you, 1 blocks work'
    returned = '- 0 decisions wait for you; 1 was returned and is being rewritten'
    assert (waits if standing == 'open' else returned) in page.splitlines()

    fixed = {**current, 'blocks': ['PARSE-S1']}
    _follow(register, rewritten, listed[rewritten], fixed, 'PARSE-D1')

    page = _render(register.root)
    assert set(_problems(page)) == {series}
    assert has_its_text(_full_form(page, 'PARSE-D1'))
    assert waits in page.splitlines()


def test_a_question_rewritten_twice_is_listed_only_where_its_present_text_is(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    code = disk.decision('2026-12-20T09:00', 'Place of the cache', blocks=['PARSE-S9'])
    texts = [max(disk.stems('decision'))]
    for hour, blocks in enumerate((['PARSE-S9'], ['PARSE-S8'], None), start=10):
        assert list(_problems(_render(register.root))) == [texts[-1]]
        entry = _moved_cache(blocks=blocks)
        fields = {'replaces': code, 'reason': 'Plain words.', 'entry': entry}
        texts.append(disk.add('correction', f'2026-12-21T{hour}:00', **fields))

    page = _render(register.root)

    assert _problems(page) == {}
    assert '- (a) In the source.' in _full_form(page, 'PARSE-D1').splitlines()


SETTLED = {'chosen': _chosen(), 'withdrawn': WITHDRAWN}
UNSETTLED = {'open': None, 'returned': RETURNED}
VOID_SERIES = {'replaces': 'PARSE-S1', 'reason': 'Opened by mistake.'}


def _blocked(register: Register, answer: dict | None, rewritten: bool) -> str:
    """One series, and a question that blocks it; the id of the entry that gave its text."""
    register.accept('program', PROGRAM)
    register.accept('series', TOKENIZER)
    fields = _decision(blocks=['PARSE-S1'])
    text = register.accept('decision', fields)['id']
    if rewritten:
        rewrite = {'replaces': 'PARSE-D1', 'reason': 'Plain words.', 'entry': fields}
        text = register.accept('correction', rewrite)['id']
    if answer:
        register.accept('answer', answer)
    return text


@pytest.mark.parametrize('rewritten', [False, True], ids=['as asked', 'rewritten'])
@pytest.mark.parametrize('answer', SETTLED.values(), ids=SETTLED)
def test_a_series_that_only_a_settled_question_blocks_can_be_voided(
    register: Register, clock: _Clock, answer: dict, rewritten: bool
) -> None:
    _blocked(register, answer, rewritten)
    before = _legend('PARSE-D1').split('How it stands: ', 1)[1]

    register.accept('correction', VOID_SERIES)

    page = _render(register.root)
    assert _problems(page) == {}
    assert '- No series yet' in page.splitlines()
    assert _legend('PARSE-D1').split('How it stands: ', 1)[1] == before


@pytest.mark.parametrize('rewritten', [False, True], ids=['as asked', 'rewritten'])
@pytest.mark.parametrize('answer', UNSETTLED.values(), ids=UNSETTLED)
def test_a_series_that_an_open_or_a_returned_question_blocks_is_not_voided(
    register: Register, clock: _Clock, answer: dict | None, rewritten: bool
) -> None:
    text = _blocked(register, answer, rewritten)

    message = register.refuse('correction', VOID_SERIES)

    assert f'entries/{text}.json would be a problem' in message


def test_only_the_question_that_still_waits_keeps_a_series_from_being_voided(
    register: Register, clock: _Clock
) -> None:
    settled = _blocked(register, _chosen(), rewritten=False)
    other = _decision(name='Name of the package', blocks=['PARSE-S1'])
    waiting = register.accept('decision', other)['id']

    message = register.refuse('correction', VOID_SERIES)

    assert waiting in message
    assert settled not in message


@pytest.mark.parametrize(
    ('outcome', 'fields'),
    [
        ('chosen', KEEP),
        ('withdrawn', {'reason': 'Gone.'}),
        ('returned', {'words': 'What?'}),
        (None, {}),
    ],
    ids=['chosen', 'withdrawn', 'returned', 'open'],
)
def test_a_voided_series_makes_a_problem_only_of_a_question_that_waits(
    register: Register, clock: _Clock, outcome: str | None, fields: dict
) -> None:
    disk = _Disk(register.root)
    series = disk.series('2026-12-20T09:00', 'Tokenizer')
    code = disk.decision('2026-12-20T10:00', 'Place of the cache', blocks=[series])
    if outcome:
        disk.answer('2026-12-21T09:00', code, outcome, **fields)
    # A writer that had not read the question yet.
    disk.add('correction', '2026-12-21T10:00', replaces=series, reason='Opened by mistake.')

    listed = _problems(_render(register.root))

    waits = {max(disk.stems('decision')): _label('repair_names_nothing_question')}
    assert listed == ({} if outcome in ('chosen', 'withdrawn') else waits)


@pytest.mark.parametrize('meant', ['first', 'second'])
def test_a_voided_series_does_not_hide_a_damaged_one_under_its_code(
    register: Register, clock: _Clock, meant: str
) -> None:
    disk = _Disk(register.root)
    disk.series('2026-12-20T10:00', 'One')
    first = max(disk.stems('series'))
    fields = {'code': 'PARSE-S1', 'name': 'Two', 'summary': 'the other part.'}
    second = disk.add('series', '2026-12-20T11:00', **fields)
    named, other = (first, second) if meant == 'first' else (second, first)
    # The code stands for the first of two, and for the second once the first is voided.
    void = ('correction', '2026-12-20T12:00' if meant == 'second' else '2026-12-22T09:00')
    if meant == 'second':
        disk.add(*void, replaces=other, reason='Two hold it.')
    code = disk.decision('2026-12-21T09:00', 'Place of the cache', blocks=['PARSE-S1'])
    asked = max(disk.stems('decision'))
    disk.answer('2026-12-21T10:00', code, 'chosen', **KEEP)
    if meant == 'first':
        disk.add(*void, replaces=other, reason='Two hold it.')
    assert _problems(_render(register.root)) == {}

    # Cut at its end, so that the file still shows its code.
    path = register.entries / f'{named}.json'
    whole = path.read_bytes()
    damaged = whole[:-20]
    path.write_bytes(damaged)
    listed = _problems(_render(register.root))
    assert set(listed) == {named, asked}
    assert listed[asked] == _label('repair_names_nothing_settled')

    path.write_bytes(whole)
    assert _problems(_render(register.root)) == {}
    path.write_bytes(damaged)
    _repair_to_the_end(register, {'series': (TOKENIZER, TOKENIZER)})
    assert 'How it stands: answered, (a) Keep it beside the source.' in _legend(code)


LACKING = {
    'answer': (_chosen(), {**_chosen(option='b'), 'decision': 'PARSE-D9'}),
    'state': (
        {'series': 'PARSE-S1', 'state': 'active', 'evidence': 'example/parser#12'},
        {'series': 'PARSE-S9', 'state': 'done', 'evidence': 'example/parser#13'},
    ),
}


@pytest.mark.parametrize('kind', LACKING)
def test_a_correction_of_a_fact_that_names_what_is_lacking_changes_nothing(
    register: Register, clock: _Clock, kind: str
) -> None:
    fact, entry = LACKING[kind]
    register.accept('program', PROGRAM)
    register.accept('series', TOKENIZER)
    register.accept('decision', _decision())
    recorded = register.accept(kind, fact)['id']
    code = 'PARSE-D1' if kind == 'answer' else 'PARSE-S1'
    before = _legend(code)

    register.refuse('correction', {'replaces': recorded, 'reason': 'Moved.', 'entry': entry})

    # One that another tool, or an earlier keel, left in the folder.
    if kind == 'answer':
        entry = {**entry, 'option_text': NEW_GRAMMAR}
    stray = f'20261226T090000000Z-correction-{0:08x}'
    common = {'schema': 'work-register/v1', 'id': stray, 'kind': 'correction', 'program': 'PARSE'}
    fields = {'by': 'zed', 'replaces': recorded, 'reason': 'Moved.', 'entry': entry}
    text = json.dumps({**common, **fields})
    (register.entries / f'{stray}.json').write_text(text, encoding='utf-8')
    listed = _problems(_render(register.root))
    assert set(listed) == {stray}
    assert _legend(code) == before
    assert listed[stray] == _label('repair_names_nothing_correction')


@pytest.mark.parametrize('kind', ['answer', 'state'])
def test_a_fact_that_was_moved_keeps_its_last_fields_when_the_place_it_went_to_is_damaged(
    register: Register, clock: _Clock, kind: str
) -> None:
    held = 'decision' if kind == 'answer' else 'series'
    if kind == 'answer':
        there, code = _decision(name='Name of the package'), 'PARSE-D{}'
        first = _chosen()
        moved = {'outcome': 'chosen', 'option': 'b', 'words': 'Digo, b, no outro.'}
        places = (_decision(), there)
        shown = [f'answered, (b) {NEW_GRAMMAR}', 'Digo, b, no outro.']
    else:
        there, code = EMITTER, 'PARSE-S{}'
        first = {'series': 'PARSE-S1', 'state': 'active', 'evidence': 'example/parser#12'}
        moved = {'state': 'waiting', 'evidence': 'example/parser#13', 'note': 'No file yet.'}
        places = (TOKENIZER, there)
        shown = ['Waiting since 2026-12-25 (example/parser#13): No file yet.']
    register.accept('program', PROGRAM)
    ids = [register.accept(held, fields)['id'] for fields in places]
    fact = register.accept(kind, first)['id']

    def move(number: int) -> dict:
        entry = {held: code.format(number), **moved}
        return {'replaces': fact, 'reason': 'It was about the other.', 'entry': entry}

    move_id = register.accept('correction', move(2))['id']
    _damage(register, ids[1])
    assert set(_problems(_render(register.root))) == {ids[1], move_id}

    # What was damaged is recorded again under the next code, and the fact is moved there.
    _repair_to_the_end(register, {held: (there, there), 'correction': (move(2), move(3))})

    text = _legend(code.format(3))
    assert [part for part in shown if part not in text] == []
    assert _problems(_render(register.root)) == {}


def test_an_answer_whose_corrected_option_is_lacking_gets_the_one_he_chose(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    code = disk.decision('2026-12-20T09:00', 'Place of the cache')
    answer = disk.answer('2026-12-21T09:00', code, 'chosen', **KEEP)
    entry = {'decision': code, 'outcome': 'chosen', **MOVE, 'words': 'The build folder.'}
    fields = {'replaces': answer, 'reason': 'He said the other.'}
    lacking = {**entry, 'option': 'z'}
    disk.add('correction', '2026-12-22T09:00', **fields, entry=lacking)

    right = {name: value for name, value in entry.items() if name != 'option_text'}
    given = {**fields, 'entry': right}
    _repair_to_the_end(register, {'correction': (given, given)})

    text = _legend(code)
    assert 'How it stands: answered, (b) Move it to the build folder.' in text
    assert 'The build folder.' in text


def _corrections_of_every_sort(disk: _Disk) -> dict[str, str]:
    """Corrections that name what the state lacks; the end of each one's repair key."""
    series = disk.series('2026-12-20T09:00', 'Tokenizer')
    code = disk.decision('2026-12-20T10:00', 'Place of the cache')
    moved, no_option, twice, settled = (
        disk.answer(f'2026-12-21T09:0{n}', code, 'chosen', **KEEP) for n in range(4)
    )
    state = disk.state('2026-12-21T10:00', series, 'active')
    gone = disk.state('2026-12-21T11:00', series, 'done')
    disk.add('correction', '2026-12-21T12:00', replaces=gone, reason='Too soon.')

    chosen = {'decision': code, 'outcome': 'chosen', **KEEP}
    active = {'series': series, 'state': 'active', 'evidence': 'example/parser#2'}
    sorts = [
        # The state has what these correct, and lacks what the new fields name.
        ({'replaces': moved, 'entry': {**chosen, 'decision': 'PARSE-D9'}}, '_correction'),
        ({'replaces': no_option, 'entry': {**chosen, 'option': 'z'}}, '_correction'),
        ({'replaces': state, 'entry': {**active, 'series': 'PARSE-S9'}}, '_correction'),
        # Of two such corrections of one answer only the last holds its newest fields.
        ({'replaces': twice, 'entry': {**chosen, 'decision': 'PARSE-D9'}}, ''),
        ({'replaces': twice, 'entry': {**chosen, 'option': 'z'}}, '_correction'),
        # A later correction of this one, recorded below, took effect and holds them.
        ({'replaces': settled, 'entry': {**chosen, 'decision': 'PARSE-D9'}}, ''),
        # The state lacks what these would correct: a code nobody took, and an entry voided before.
        ({'replaces': 'PARSE-D9'}, ''),
        ({'replaces': 'PARSE-S9', 'entry': {'name': 'Emitter', 'summary': 'the emitter.'}}, ''),
        ({'replaces': gone}, ''),
        ({'replaces': gone, 'entry': active}, ''),
        ({'replaces': gone, 'entry': {**active, 'series': 'PARSE-S9'}}, ''),
    ]
    expected = {
        disk.add('correction', '2026-12-22T09:00', reason='A mistake.', **fields): sort
        for fields, sort in sorts
    }
    disk.add('correction', '2026-12-22T10:00', replaces=settled, reason='His words.', entry=chosen)
    return expected


def test_only_a_correction_of_what_the_state_has_is_made_again(
    register: Register, clock: _Clock
) -> None:
    expected = _corrections_of_every_sort(_Disk(register.root))

    listed = _problems(_render(register.root))

    assert set(listed) == set(expected)
    old = {stem: listed[stem] for stem, sort in expected.items() if not sort}
    assert set(old.values()) == {_label('repair_names_nothing')}
    wanted = {stem: _label(f'repair_names_nothing{sort}') for stem, sort in expected.items()}
    assert listed == wanted


def test_a_file_that_cannot_be_opened_comes_before_the_repair_of_a_correction(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    expected = _corrections_of_every_sort(disk)
    (disk.entries / '20261215T090000000Z-series-0badf00d.json').mkdir()

    listed = _problems(_render(register.root))

    assert {listed.get(stem) for stem in expected} == {_label('repair_after_opening')}


# The printed repair of a damaged file


def test_the_repair_of_a_damaged_file_starts_with_the_backup(root: Path, clock: _Clock) -> None:
    repair = (
        'the file is put back from a backup; without one, a `correction` whose `replaces` is the '
        "file's name without `.json`, and then the fact is recorded again, with the fields of its "
        'last `correction` when it has one'
    )
    disk = _Disk(root)
    series = disk.series('2026-12-20T09:00', 'Tokenizer')
    stems = [disk.state(f'2026-12-20T1{n}:00', series, 'active', note='On.') for n in range(5)]
    not_json, bad_field, unknown, wrong_place, unknown_field = stems

    def edit(stem: str, old: bytes, new: bytes) -> None:
        path = disk.entries / f'{stem}.json'
        whole = path.read_bytes()
        assert whole.count(old) == 1
        path.write_bytes(whole.replace(old, new))

    edit(not_json, b'}', b'')
    edit(bad_field, b'"evidence": "example/parser#1"', b'"evidence": ""')
    edit(unknown, b'work-register/v1', b'work-register/v2')
    edit(wrong_place, b'"program": "PARSE"', b'"program": "EMIT"')
    edit(unknown_field, b'"by": "zed"', b'"by": "zed", "seen_by": "yan"')

    assert _problems(_render(root)) == {
        not_json: repair,
        bad_field: repair,
        wrong_place: repair,
        unknown: f'a newer keel, which may have written it; or {repair}',
        unknown_field: f'a newer keel, which may have written it; or {repair}',
    }


@pytest.mark.parametrize('damaged', ['the question of an answer', 'a series'])
def test_what_is_recorded_again_has_the_fields_of_its_last_correction(
    register: Register, clock: _Clock, damaged: str
) -> None:
    register.accept('program', PROGRAM)
    if damaged == 'a series':
        lost = register.accept('series', GRAMMAR)['id']
        first, last = GRAMMAR, {**GRAMMAR, 'name': 'Grammar of the parser'}
        corrected, again = lost, {'series': (first, last)}
    else:
        lost = register.accept('decision', _decision())['id']
        corrected = register.accept('answer', _chosen())['id']
        first, last = _chosen(), _chosen(option='b', words='Digo, b.')
        # The question is recorded again first, and takes the next code.
        moved = tuple({**fields, 'decision': 'PARSE-D2'} for fields in (first, last))
        again = {'decision': (_decision(), _decision()), 'answer': moved}
    fields = {'replaces': corrected, 'reason': 'It was wrong.', 'entry': last}
    register.accept('correction', fields)
    _damage(register, lost)

    _repair_to_the_end(register, again)

    if damaged == 'a series':
        assert _legend('PARSE-S2').startswith('### PARSE-S2 — Grammar of the parser\n')
    else:
        text = _legend('PARSE-D2')
        assert f'How it stands: answered, (b) {NEW_GRAMMAR}' in text
        assert 'Digo, b.' in text


# The list of programs


def _lines(text: str, start: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith(start)]


NOTHING = '0 active, 0 waiting, 0 planned, 0 done; 0 decisions wait for you'


def test_a_program_whose_only_question_cannot_be_read_is_not_idle(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    disk.decision('2026-12-20T09:00', 'Place of the cache')
    (path,) = disk.entries.glob('*-decision-*.json')
    path.write_bytes(path.read_bytes()[:-20])
    _Disk(root, prefix='IDLE', name='Old importer')

    result = _ok(_keel('status'))

    assert _lines(result.stdout, 'Nothing running') == [
        'Nothing running or waiting: IDLE — Old importer.'
    ]
    (line,) = _lines(result.stdout, 'PARSE — Parser rewrite: ')
    count = _label('problems_here_one', count=1)
    assert line == f'PARSE — Parser rewrite: {NOTHING}{count}'
    assert '1 problem' in line
    assert len(result.stderr.splitlines()) == 1


def test_a_program_with_no_entry_that_can_be_read_has_a_line_too(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    (path,) = disk.entries.iterdir()
    path.write_bytes(b'{')

    text = _ok(_keel('status')).stdout

    # The file, and the program that lacks its entry.
    assert text == f'PARSE: {NOTHING}{_label("problems_here_many", count=2)}\n'


def test_the_line_of_a_program_at_work_ends_with_the_count_of_its_problems(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    disk.state('2026-12-20T09:00', disk.series('2026-12-19T09:00', 'Tokenizer'), 'active')
    disk.decision('2026-12-20T10:00', 'Place of the cache')
    before = _ok(_keel('status')).stdout.splitlines()
    head = (
        'PARSE — Parser rewrite: 1 active, 0 waiting, 0 planned, 0 done; 1 decision waits for you'
    )
    assert before[0] == head

    for number, key in enumerate(('problems_here_one', 'problems_here_many'), start=1):
        (disk.entries / f'2026122{number}T090000000Z-state-0badf00d.json').write_bytes(b'{')
        after = _ok(_keel('status')).stdout.splitlines()
        assert after[0] == f'{head}{_label(key, count=number)}'
        assert after[1:] == before[1:]


def test_idle_programs_without_problems_are_still_only_named(root: Path, clock: _Clock) -> None:
    _Disk(root)
    idle = _Disk(root, prefix='IDLE', name='Old importer')
    closed = idle.series('2026-11-03T09:00', 'Reader')
    idle.state('2026-11-04T09:00', closed, 'done')

    result = _ok(_keel('status'))

    named = 'IDLE — Old importer, PARSE — Parser rewrite'
    assert result.stdout == f'Nothing running or waiting: {named}.\n'
    assert result.stderr == ''


# What `keel record` says of the problems when it cannot run


@pytest.mark.parametrize('case', ['a damaged file', 'no entry of the program', 'an empty folder'])
def test_a_program_that_is_not_open_has_its_problems_said(
    register: Register, clock: _Clock, case: str
) -> None:
    disk = _Disk(register.root)
    disk.series('2026-12-20T09:00', 'Tokenizer')
    (path,) = disk.entries.glob('*-program-*.json')
    if case == 'a damaged file':
        path.write_bytes(b'{')
    else:
        path.unlink()
    if case == 'an empty folder':
        for file in (*disk.entries.iterdir(), *disk.codes.iterdir()):
            file.unlink()
    before = _snapshot(register.root)

    result = register.record('term', TERM)

    assert result.exit_code == 2, result.output
    assert 'is not open' in result.stdout
    assert _snapshot(register.root) == before
    said = _ok(_keel('status', 'PARSE')).stderr
    assert 'keel status PARSE' in said
    assert result.stderr == said
    assert len(result.stderr.splitlines()) == 1


@pytest.mark.parametrize(
    'case', ['off', 'no root', 'no folder of the program', 'a prefix in small letters']
)
def test_a_run_that_read_no_program_says_nothing_of_problems(
    register: Register, clock: _Clock, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    if case != 'no root':
        (path,) = _Disk(register.root).entries.iterdir()
        path.write_bytes(b'{')
    if case == 'off':
        monkeypatch.setenv('KEEL_WORK_REGISTER', 'off')
    program = {'no folder of the program': 'EMIT', 'a prefix in small letters': 'parse'}

    result = register.record('term', TERM, program=program.get(case, 'PARSE'))

    assert result.exit_code == 2, result.output
    assert result.stdout.strip()
    assert result.stderr == ''


# A day that has not come

TOMORROW, TOO_LATE = '2026-12-26', '2026-12-27'
DATED = {
    'series': EMITTER,
    'decision': _decision(name='Name of the test folder'),
    'answer': {**RETURNED, 'decision': 'PARSE-D2'},
    'state': {**ACTIVE, 'state': 'done'},
    'term': {**TERM, 'code': 'G-15'},
    'correction': {'replaces': 'PARSE-D2', 'reason': 'Recorded by mistake.'},
}


@pytest.mark.parametrize('kind', DATED)
def test_a_fact_is_dated_one_day_after_the_clock_at_most(
    register: Register, clock: _Clock, kind: str
) -> None:
    _under_way(register)

    for day in (TOO_LATE, '2027-12-20', '9999-12-31'):
        message = register.refuse(kind, {**DATED[kind], 'happened_on': day})
        assert 'happened_on' in message

    assert register.accept(kind, {**DATED[kind], 'happened_on': TOMORROW})
    assert _problems(_render(register.root)) == {}


def test_a_program_is_not_opened_on_a_day_that_has_not_come(
    register: Register, clock: _Clock
) -> None:
    message = register.refuse('program', {**PROGRAM, 'happened_on': TOO_LATE})
    assert 'happened_on' in message
    assert not register.root.exists()

    register.accept('program', {**PROGRAM, 'happened_on': TOMORROW})


@pytest.mark.parametrize('kind', ['decision', 'state', 'answer'])
def test_a_correction_gives_no_day_that_has_not_come(
    register: Register, clock: _Clock, kind: str
) -> None:
    _under_way(register)
    entry = {
        'decision': _decision(name='Name of the package'),
        'state': ACTIVE,
        'answer': _chosen(),
    }[kind]
    (target, *_) = sorted(name for name in register.names() if f'-{kind}-' in name)
    if kind == 'decision':
        target = 'PARSE-D2'
    fields = {'replaces': target, 'reason': 'The day was wrong.'}

    message = register.refuse('correction', {**fields, 'entry': {**entry, 'happened_on': TOO_LATE}})
    assert 'happened_on' in message

    register.accept('correction', {**fields, 'entry': {**entry, 'happened_on': TOMORROW}})


@pytest.mark.parametrize('place', ['an entry', 'a correction', 'the entry of a correction'])
def test_the_fix_for_a_day_that_has_not_come_says_what_puts_it_right(
    register: Register, clock: _Clock, place: str
) -> None:
    _under_way(register)
    kind, fields = 'correction', {'replaces': 'PARSE-S1', 'reason': 'The day was wrong.'}
    if place == 'an entry':
        kind, fields = 'series', {**EMITTER, 'happened_on': TOO_LATE}
    elif place == 'a correction':
        fields['happened_on'] = TOO_LATE
    else:
        # Without the field the entry keeps the day it had, so to leave it out repairs nothing.
        fields['entry'] = {**GRAMMAR, 'happened_on': TOO_LATE}

    fix = _fix(register.refuse(kind, fields))

    assert 'the day the fact happened' in fix
    assert ('leave' in fix) is (place != 'the entry of a correction')
    assert ('today' in fix) is (place != 'the entry of a correction')


@pytest.mark.parametrize(
    ('moment', 'offset'),
    [('2026-12-25T00:05', '-03:00'), ('2026-12-25T23:55', '+14:00')],
    ids=['the page is a day behind', 'the page is a day ahead'],
)
def test_the_day_of_the_clock_is_taken_in_utc(
    register: Register, clock: _Clock, moment: str, offset: str
) -> None:
    _under_way(register)
    _rules(register.root, {'utc_offset': offset})
    clock.set(moment)

    register.refuse('series', {**EMITTER, 'happened_on': TOO_LATE})
    register.accept('series', {**EMITTER, 'happened_on': TOMORROW})


def test_the_day_is_that_of_the_clock_and_not_of_the_newest_entry(
    register: Register, clock: _Clock
) -> None:
    _under_way(register)
    clock.set('2027-01-10T09:00')
    register.accept('term', {**TERM, 'code': 'G-15'})
    clock.set(NOW)

    register.refuse('state', {**ACTIVE, 'state': 'done', 'happened_on': TOO_LATE})
    register.accept('state', {**ACTIVE, 'state': 'done', 'happened_on': '2026-11-20'})


def test_the_reader_takes_a_day_that_has_not_come_and_a_correction_puts_it_right(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    code = disk.series('2026-12-19T09:00', 'Tokenizer')
    wrong = disk.state('2026-12-20T09:00', code, 'active', happened_on='2027-12-20')
    page = _render(register.root)
    assert _problems(page) == {}
    assert 'Active since 2027-12-20' in page

    entry = {'series': code, 'state': 'active', 'evidence': 'example/parser#1'}
    entry['happened_on'] = '2026-12-20'
    register.accept('correction', {'replaces': wrong, 'reason': 'The year.', 'entry': entry})

    assert 'Active since 2026-12-20' in _render(register.root)


# The placeholders of a label


def _refused_label(root: Path, key: str, text: str) -> bool:
    """Whether `keel status` stops at this label, with the file and the key named."""
    _rules(root, labels={key: text})
    result = _keel('status')
    if result.exit_code == 0:
        return False
    assert result.exit_code == 2, result.output
    assert str(root / 'register.toml') in result.output
    assert f'page.labels.{key}' in result.output
    return True


@pytest.mark.parametrize(
    ('key', 'text'),
    [
        ('option', '({label})'),
        ('option', ''),
        ('problem', '{problem}. Repair: {repair}.'),
        ('active_many', 'some active'),
        ('series_one', '{count} series'),
        ('looked_for_one', 'Looked for {count} term.'),
        ('looked_for_one', 'Looked for one term.'),
    ],
)
def test_a_label_that_leaves_a_placeholder_out_stops_the_command(
    register: Register, clock: _Clock, key: str, text: str
) -> None:
    _Disk(register.root)

    assert _refused_label(register.root, key, text), f'`{key}` = {text!r} was accepted'
    assert not (register.program / 'STATUS.md').exists()

    before = _snapshot(register.root)
    result = register.record('series', TOKENIZER)
    assert result.exit_code == 2, result.output
    assert f'page.labels.{key}' in result.output
    assert _snapshot(register.root) == before


def _placeholders(text: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r'\{\w+\}', text)))


def test_no_label_but_the_count_of_one_may_leave_a_placeholder_out(
    root: Path, clock: _Clock
) -> None:
    _Disk(root)
    cases = {
        (key, name): text.replace(name, '')
        for key, text in DEFAULT_LABELS.items()
        for name in _placeholders(text)
    }
    assert len(cases) > 100

    refused = {case for case, text in cases.items() if _refused_label(root, case[0], text)}

    may = {(key, name) for key, name in cases if key.endswith('_one') and name == '{count}'}
    assert len(may) >= 12
    assert set(cases) - refused == may


def test_a_label_for_one_may_write_the_count_in_words(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    disk.state('2026-12-20T09:00', disk.series('2026-12-19T09:00', 'Tokenizer'), 'active')
    _rules(root, labels={'active_one': 'one active', 'series_one': 'One series: {states}'})

    assert '- One series: one active' in _render(root).splitlines()


def test_a_label_may_still_order_and_repeat_its_placeholders(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    disk.decision('2026-12-20T09:00', 'Place of the cache')
    # A label whose default has no placeholder takes none, and may be empty.
    labels = {'option': '{text} ({label}, {label})', 'heading_now': '', 'change_decision': '{{?}}'}
    _rules(root, labels=labels)

    page = _render(root)

    assert '- Keep it beside the source. (a, a)' in page
    assert _changes(page)[0].endswith(': {?}')


# A question that blocks work


def _count_line(page: str) -> str:
    (line,) = (line for line in page.splitlines() if re.search(r'^- .* waits? for you', line))
    return line


def _asked_in_order(page: str) -> list[str]:
    waiting = '\n'.join(_section(page, '## Waiting for you'))
    return re.findall(r'^(?:### |- )(PARSE-D\d) — ', waiting, flags=re.MULTILINE)


@pytest.mark.parametrize('state', ['dropped', 'done'])
@pytest.mark.parametrize('full', [3, 0], ids=['in full', 'in one line'])
def test_a_question_that_blocks_only_closed_series_blocks_no_work(
    root: Path, clock: _Clock, state: str, full: int
) -> None:
    disk = _Disk(root)
    codes = [disk.series(f'2026-12-10T1{n}:00', name) for n, name in enumerate(('One', 'Two'))]
    disk.decision('2026-12-12T09:00', 'Place of the cache', blocks=codes)
    disk.decision('2026-12-11T09:00', 'Size of the cache')
    disk.decision('2026-12-13T09:00', 'Name of the cache', risk='Two copies can differ.')
    for code in codes:
        disk.state('2026-12-14T09:00', code, state, note='No longer needed.')
    _rules(root, {'full_decisions': full})

    page = _render(root)

    assert _count_line(page) == '- 3 decisions wait for you'
    assert _asked_in_order(page) == ['PARSE-D3', 'PARSE-D2', 'PARSE-D1']
    assert 'Blocks PARSE-S1 — One, PARSE-S2 — Two.' in page
    # `keel status` lists the questions in the same order.
    listed = re.findall(r'^- (PARSE-D\d) ', _ok(_keel('status')).stdout, flags=re.MULTILINE)
    assert listed == ['PARSE-D3', 'PARSE-D2', 'PARSE-D1']


@pytest.mark.parametrize('live', ['planned', 'active', 'waiting'])
def test_a_question_that_blocks_one_live_series_blocks_work(
    root: Path, clock: _Clock, live: str
) -> None:
    disk = _Disk(root)
    codes = [disk.series(f'2026-12-10T1{n}:00', name) for n, name in enumerate(('One', 'Two'))]
    disk.decision('2026-12-13T09:00', 'Place of the cache', blocks=codes)
    disk.decision('2026-12-12T09:00', 'Name of the cache', risk='Two copies can differ.')
    disk.state('2026-12-14T09:00', codes[0], 'dropped', note='No longer needed.')
    disk.state('2026-12-14T10:00', codes[1], live, note='On its way.')

    page = _render(root)

    assert _count_line(page) == '- 2 decisions wait for you, 1 blocks work'
    assert _asked_in_order(page) == ['PARSE-D1', 'PARSE-D2']
    assert 'Blocks PARSE-S1 — One, PARSE-S2 — Two.' in page


def test_of_two_series_under_one_code_the_first_says_whether_work_is_blocked(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    code = disk.series('2026-12-10T09:00', 'One')
    disk.add('series', '2026-12-10T10:00', code=code, name='Two', summary='the other part.')
    disk.decision('2026-12-12T09:00', 'Place of the cache', blocks=[code])
    disk.state('2026-12-14T09:00', code, 'dropped', note='No longer needed.')

    assert _count_line(_render(root)) == '- 1 decision waits for you'


# A correction that changes only the words of a problem


def _one_of_two_voided(disk: _Disk, kind: str) -> tuple[str, str]:
    """Two entries under one code, a fact about the first, which is voided: the second, the fact."""
    if kind == 'decision':
        first, second = _two_under_one_code(disk)
        fact = disk.answer('2026-12-21T09:00', 'PARSE-D1', 'chosen', **KEEP)
    else:
        first = disk.series('2026-12-20T10:00', 'One') and max(disk.stems('series'))
        fields = {'code': 'PARSE-S1', 'name': 'Two', 'summary': 'the other part.'}
        second = disk.add('series', '2026-12-20T11:00', **fields)
        fact = disk.state('2026-12-21T09:00', 'PARSE-S1', 'active')
    disk.add('correction', '2026-12-22T09:00', replaces=first, reason='Recorded twice.')
    return second, fact


@pytest.mark.parametrize('kind', ['decision', 'series'])
def test_a_correction_that_leaves_a_listed_problem_as_it_was_is_accepted(
    register: Register, clock: _Clock, kind: str
) -> None:
    second, fact = _one_of_two_voided(_Disk(register.root), kind)
    assert list(_problems(_render(register.root))) == [fact]

    register.accept('correction', {'replaces': second, 'reason': 'Recorded by mistake.'})

    assert list(_problems(_render(register.root))) == [fact]


@pytest.mark.parametrize('kind', ['decision', 'series'])
def test_a_correction_that_adds_a_problem_is_still_refused(
    register: Register, clock: _Clock, kind: str
) -> None:
    disk = _Disk(register.root)
    second, _ = _one_of_two_voided(disk, kind)
    # A fact about the second entry, which holds the code alone by then.
    if kind == 'decision':
        added = disk.answer('2026-12-23T09:00', 'PARSE-D1', 'returned', words='What?')
    else:
        added = disk.state('2026-12-23T09:00', 'PARSE-S1', 'waiting', note='No file.')

    message = register.refuse('correction', {'replaces': second, 'reason': 'A mistake.'})

    assert f'{added}.json would be a problem' in message


# The page and the output of `keel record`


def test_the_page_is_rendered_although_the_reader_closed_the_output(register: Register) -> None:
    register.accept('program', PROGRAM)
    arguments = register.arguments('series', TOKENIZER)
    reader, output = os.pipe()
    os.close(reader)
    try:
        done = subprocess.run(
            [sys.executable, '-m', 'keel', *arguments],
            stdout=output,
            stderr=subprocess.PIPE,
            timeout=60,
            check=False,
        )
    finally:
        os.close(output)

    assert done.returncode == 0, done.stderr
    assert len(register.names()) == 2
    page = (register.program / 'STATUS.md').read_text(encoding='utf-8')
    assert 'PARSE-S1 — Tokenizer' in page


@pytest.mark.parametrize(
    ('kind', 'fields', 'code'),
    [
        ('series', EMITTER, 'PARSE-S3'),
        ('decision', _decision(), 'PARSE-D3'),
        ('state', {**ACTIVE, 'state': 'done'}, ''),
    ],
    ids=['series', 'decision', 'state'],
)
def test_the_warning_of_a_run_whose_output_is_closed_gives_the_code(
    register: Register, kind: str, fields: dict, code: str
) -> None:
    _under_way(register)
    arguments = register.arguments(kind, fields)
    reader, output = os.pipe()
    os.close(reader)
    try:
        done = subprocess.run(
            [sys.executable, '-m', 'keel', *arguments],
            stdout=output,
            stderr=subprocess.PIPE,
            timeout=60,
            check=False,
        )
    finally:
        os.close(output)

    assert done.returncode == 0, done.stderr
    (warning,) = _lines(done.stderr.decode('utf-8'), 'WARN: the entry ')
    assert register.names()[-1] in warning
    assert code in warning
    assert 'None' not in warning


def test_the_output_of_a_write_and_its_order_are_as_before(
    register: Register, clock: _Clock
) -> None:
    register.accept('program', PROGRAM)
    path = (register.program / 'STATUS.md').as_posix()
    reference = _label('reference', program='PARSE — Parser rewrite', path=path)

    asked = register.record('decision', _decision())
    form = _full_form((register.program / 'STATUS.md').read_text(encoding='utf-8'), 'PARSE-D1')
    answer = register.record('answer', _chosen())

    decision_id, answer_id = register.names()[1:]
    entries = [f'path: {register.entries / name}.json' for name in (decision_id, answer_id)]
    head = [f'recorded: {decision_id}', 'code: PARSE-D1', entries[0]]
    *shown, last = asked.stdout.splitlines()
    assert shown == [*head, '', *form.splitlines(), '']
    assert last.replace('\\', '/') == reference
    *shown, last = answer.stdout.splitlines()
    assert shown == [f'recorded: {answer_id}', entries[1], f'option: {OLD_GRAMMAR}']
    assert last.replace('\\', '/') == reference
    assert asked.stderr == answer.stderr == ''
