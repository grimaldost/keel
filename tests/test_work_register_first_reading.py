"""Rules of the work register that a reader finds by using it: rewrites, dates, labels, repairs.

The tests drive the command line and read the files, the page and the legend. A register is built
through `keel record`, or as files when the rule is about what a folder may already hold. The
helpers are those of `test_work_record.py` and `test_work_status.py`.
"""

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
        'repair_names_nothing_question': 'a `correction` with `entry` gives the question again, '
        'with `blocks` put right',
        'repair_names_nothing_settled': 'the file of what it names is put right, from a backup for '
        'example; voiding this question would take its answer with it',
        'repair_names_nothing_fact': 'a `correction` voids it; then the fact is recorded again',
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


def test_an_answer_moved_to_a_code_two_questions_hold_has_the_text_of_the_first(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    _two_under_one_code(disk)
    fields = {'code': 'PARSE-D2', 'name': 'Name of the cache'}
    disk.add('decision', '2026-12-20T12:00', **fields, **_question())
    answer = disk.answer('2026-12-21T09:00', 'PARSE-D2', 'chosen', **MOVE)

    entry = register.accept('correction', _corrected({'id': answer}, option='b'))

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


def _follow(register: Register, stem: str, repair: str, fields: Mapping) -> None:
    """Record what a printed repair says, to the letter; `fields` are those of the entry, right."""
    correction = {'replaces': stem, 'reason': 'As printed.'}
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

    _follow(register, asked['id'], repair, _decision(blocks=['PARSE-S1']))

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
    for replaces, fields in (
        ('PARSE-D9', {}),
        ('PARSE-D9', {'entry': entry}),
        (waiting, {'entry': entry}),
    ):
        reason = {'reason': 'Plain words.'}
        expected[
            disk.add('correction', '2026-12-13T09:00', replaces=replaces, **reason, **fields)
        ] = ''
    return expected


def test_each_entry_that_names_nothing_has_the_repair_of_its_sort(
    register: Register, clock: _Clock
) -> None:
    expected = _of_every_sort(_Disk(register.root))

    printed = _problems(_render(register.root))

    found = {stem: printed.get(stem, 'not listed') for stem in expected}
    wanted = {stem: _label(f'repair_names_nothing{sort}') for stem, sort in expected.items()}
    assert found == wanted


def test_a_file_that_cannot_be_opened_comes_before_each_of_these_repairs(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    expected = _of_every_sort(disk)
    # A folder in the place of a file is refused by every system.
    (disk.entries / '20261215T090000000Z-series-0badf00d.json').mkdir()

    printed = _problems(_render(register.root))

    assert {printed.get(stem) for stem in expected} == {_label('repair_after_opening')}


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
