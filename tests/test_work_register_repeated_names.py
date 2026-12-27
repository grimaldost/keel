"""A name that two series or decisions of a work register hold is a problem, with its repair."""

import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests import test_work_status
from tests.test_work_record import (
    GRAMMAR,
    PATIENCE,
    PROGRAM,
    WRITER,
    Register,
    _chosen,
    _decision,
    _under_way,
)
from tests.test_work_register_first_reading import KEEP, _legend, _problems
from tests.test_work_status import _Clock, _Disk, _question, _render, _section

# The system clock of the process, set by the test and starting at `NOW`.
clock = test_work_status.clock

NAME = 'Place of the cache'


@pytest.fixture
def register(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Register:
    made = Register(tmp_path)
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(made.root))
    return made


def _listed(register: Register) -> str:
    """The one line of the problems that is about the name; '' when there is none."""
    page = _render(register.root)
    if '## Problems' not in page:
        return ''
    found = [line for line in _section(page, '## Problems') if line.startswith(f'- `{NAME}`: ')]
    assert len(found) == 1, page
    return found[0]


def _repeated(register: Register) -> list[str]:
    """The codes the line says to take back when they record the same thing."""
    said = re.search(r'when they record the same thing: ([^.]*)\.', _listed(register))
    return said[1].split(', ') if said else []


def _take_back(register: Register, code: str) -> None:
    """What the repair says for something recorded twice."""
    if '-S' in code:
        fields = {'series': code, 'state': 'dropped', 'evidence': 'docs/plan.md', 'note': 'Twice.'}
        register.accept('state', fields)
    else:
        register.accept(
            'answer', {'decision': code, 'outcome': 'withdrawn', 'reason': 'Asked twice.'}
        )


def _rename(code: str, name: str = 'Where the cache sits', **fields: object) -> dict:
    entry = {'name': name, **_question(**fields)}
    return {'replaces': code, 'reason': 'Another one has that name.', 'entry': entry}


def test_two_writers_released_together_leave_the_name_listed_once(
    register: Register, tmp_path: Path
) -> None:
    register.accept('program', PROGRAM)
    # Released together, two writers seldom miss each other for sure, so a few pairs are run.
    for turn in range(6):
        ready, barrier = tmp_path / f'ready{turn}', tmp_path / f'barrier{turn}'
        ready.mkdir()
        writers = [
            subprocess.Popen(
                [
                    sys.executable,
                    '-c',
                    WRITER,
                    str(ready / str(number)),
                    str(barrier),
                    str(PATIENCE),
                    *register.arguments('decision', _decision(name=f'Question {turn}')),
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            for number in range(2)
        ]
        patience = time.monotonic() + PATIENCE
        while len(list(ready.iterdir())) < 2 and time.monotonic() < patience:
            time.sleep(0.01)
        barrier.touch()
        codes = [writer.wait(timeout=PATIENCE) for writer in writers]
        assert sorted(codes) in ([0, 0], [0, 1])
        held = [
            entry['code']
            for entry in map(register.read, register.names())
            if entry.get('name') == f'Question {turn}'
        ]
        assert len(held) == codes.count(0)
        page = _render(register.root)
        lines = [line for line in page.splitlines() if line.startswith(f'- `Question {turn}`: ')]
        assert len(lines) == (1 if len(held) == 2 else 0)
        assert all(code in lines[0] for code in held if lines)


def test_the_line_names_both_and_its_repair_clears_it(register: Register, clock: _Clock) -> None:
    disk = _Disk(register.root)
    first = disk.decision('2026-12-20T09:00', NAME)
    second = disk.decision('2026-12-20T09:00', NAME)

    line = _listed(register)

    assert first in line
    assert second in line
    assert '`correction`' in line
    assert '`entry`' in line
    register.accept('correction', _rename(second))
    assert _listed(register) == ''
    page = _render(register.root)
    assert f'{first} — {NAME}' in page
    assert f'{second} — Where the cache sits' in page


def test_three_that_hold_a_name_are_cleared_one_by_one(register: Register, clock: _Clock) -> None:
    disk = _Disk(register.root)
    codes = [disk.decision(f'2026-12-20T1{number}:00', NAME) for number in range(3)]

    register.accept('correction', _rename(codes[0], 'One'))
    line = _listed(register)
    assert codes[0] not in line
    assert all(code in line for code in codes[1:])
    register.accept('correction', _rename(codes[2], 'Two'))

    assert _listed(register) == ''


def test_a_series_and_a_decision_with_one_name_are_listed(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    series = disk.series('2026-12-20T09:00', NAME)
    question = disk.decision('2026-12-20T10:00', NAME)
    disk.answer('2026-12-21T09:00', question, 'chosen', **KEEP)

    line = _listed(register)

    assert series in line
    assert question in line
    fields = {'name': 'Cache', 'summary': 'the cache part.'}
    register.accept('correction', {'replaces': series, 'reason': 'Clearer.', 'entry': fields})
    assert _listed(register) == ''


@pytest.mark.parametrize('gone', ['voided', 'withdrawn'])
def test_the_name_of_what_left_is_free(register: Register, clock: _Clock, gone: str) -> None:
    disk = _Disk(register.root)
    first = disk.decision('2026-12-20T09:00', NAME)
    disk.decision('2026-12-20T10:00', NAME)
    if gone == 'voided':
        disk.add('correction', '2026-12-21T09:00', replaces=first, reason='Asked twice.')
    else:
        disk.answer('2026-12-21T09:00', first, 'withdrawn', reason='Asked twice.')

    assert '## Problems' not in _render(register.root)


def test_a_pair_none_of_which_can_be_renamed_is_not_listed(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    first = disk.decision('2026-12-20T09:00', NAME)
    second = disk.decision('2026-12-20T10:00', NAME)
    disk.answer('2026-12-21T09:00', first, 'chosen', **KEEP)
    assert _listed(register)

    register.accept('answer', _chosen(decision=second))

    assert '## Problems' not in _render(register.root)


def test_the_name_refuses_no_answer(register: Register, clock: _Clock) -> None:
    disk = _Disk(register.root)
    first = disk.decision('2026-12-20T09:00', NAME)
    disk.answer('2026-12-20T10:00', first, 'withdrawn', reason='Not needed.')
    disk.decision('2026-12-20T11:00', NAME)

    register.accept('answer', _chosen(decision=first))

    assert f'{first} — {NAME}: answered' in _render(register.root)
    assert first in _listed(register)


def test_the_repair_keeps_the_answer_and_says_what_a_returned_question_takes(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    disk.decision('2026-12-20T09:00', NAME)
    second = disk.decision('2026-12-20T10:00', NAME)
    plain = _listed(register)
    disk.answer('2026-12-21T09:00', second, 'returned', words='What is it for?')

    returned = _listed(register)

    assert '`withdrawn`' in plain
    first_step = 'the open questions are corrected first, a returned one together with its new text'
    assert first_step in plain
    renamed = 'a new name there comes together with a new text'
    assert renamed not in plain
    assert f'Returned by you: {second}; {renamed}.' in returned


def test_a_name_in_use_is_still_refused_when_it_is_written(register: Register) -> None:
    _under_way(register)

    message = register.refuse('series', {**GRAMMAR, 'summary': 'another.'})
    renamed = {'replaces': 'PARSE-S2', 'reason': 'Clearer.', 'entry': GRAMMAR}
    register.refuse('correction', renamed)

    assert 'PARSE-S1' in message


def test_the_listed_name_stops_no_other_entry(register: Register, clock: _Clock) -> None:
    disk = _Disk(register.root)
    disk.series('2026-12-20T08:00', 'Tokenizer')
    disk.decision('2026-12-20T09:00', NAME)
    disk.decision('2026-12-20T10:00', NAME)

    state = {'series': 'PARSE-S1', 'state': 'active', 'evidence': 'example/parser#1'}
    register.accept('state', state)
    register.accept('answer', _chosen(decision='PARSE-D1'))

    assert _listed(register)
    assert set(_problems(_render(register.root))) == {NAME}


# Something recorded twice


def test_two_sessions_that_follow_one_line_leave_one_question(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    first = disk.decision('2026-12-20T09:00', NAME)
    second = disk.decision('2026-12-20T10:00', NAME)

    seen = _repeated(register)
    assert seen == [second]
    # Both had read the page before either wrote.
    _take_back(register, *seen)
    _take_back(register, *seen)

    page = _render(register.root)
    assert '## Problems' not in page
    waiting = '\n'.join(_section(page, '## Waiting for you'))
    assert f'{first} — {NAME}' in waiting
    assert second not in waiting


@pytest.mark.parametrize('answered', [0, 1])
def test_a_question_with_the_choice_of_the_owner_is_never_the_repeated_one(
    register: Register, clock: _Clock, answered: int
) -> None:
    disk = _Disk(register.root)
    codes = [disk.decision(f'2026-12-20T1{number}:00', NAME) for number in range(3)]
    kept = codes[answered]
    disk.answer('2026-12-21T09:00', kept, 'chosen', **KEEP)
    disk.answer('2026-12-21T10:00', codes[2], 'returned', words='What is it for?')

    others = [code for code in codes if code != kept]
    assert _repeated(register) == others
    for code in others:
        _take_back(register, code)

    page = _render(register.root)
    assert '## Problems' not in page
    assert f'{kept} — {NAME}: answered' in page


def test_two_returned_questions_leave_one_and_every_word_of_the_owner(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    codes = [disk.decision(f'2026-12-20T1{number}:00', NAME) for number in range(2)]
    for number, code in enumerate(codes):
        disk.answer(f'2026-12-21T1{number}:00', code, 'returned', words=f'Which one, {number}?')

    assert _repeated(register) == codes[1:]
    _take_back(register, codes[1])

    assert '## Problems' not in _render(register.root)
    assert 'Which one, 1?' in _legend(codes[1])


@pytest.mark.parametrize('rewritten', [False, True])
def test_the_question_the_owner_sent_back_stays_and_not_the_one_he_never_saw(
    register: Register, clock: _Clock, rewritten: bool
) -> None:
    disk = _Disk(register.root)
    first = disk.decision('2026-12-20T09:00', NAME)
    second = disk.decision('2026-12-20T10:00', NAME)
    disk.answer('2026-12-21T09:00', second, 'returned', words='What is it for?')
    if rewritten:
        entry = {'name': NAME, **_question(context='The cache is read by every run.')}
        fields = {'replaces': second, 'reason': 'He asked what it is for.', 'entry': entry}
        register.accept('correction', fields)

    assert _repeated(register) == [first]


def test_a_repeated_question_leaves_its_series_waiting_for_the_one_that_stays(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    series = [disk.series(f'2026-12-20T0{n}:00', f'Part {n}') for n in range(2)]
    codes = [
        disk.decision(f'2026-12-20T1{n}:00', NAME, blocks=[code]) for n, code in enumerate(series)
    ]

    line = _listed(register)
    assert 'the one that stays blocks what the repeated one does' in line
    entry = {'name': NAME, **_question(blocks=series)}
    fields = {'replaces': codes[0], 'reason': f'{codes[1]} repeats it.', 'entry': entry}
    register.accept('correction', fields)
    _take_back(register, codes[1])

    page = _render(register.root)
    assert '## Problems' not in page
    assert '1 blocks work' in page
    assert 'Blocks PARSE-S1 — Part 0, PARSE-S2 — Part 1.' in page


def test_a_series_recorded_twice_loses_neither_its_question_nor_its_name(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    first = disk.series('2026-12-20T09:00', NAME)
    second = disk.series('2026-12-20T10:00', NAME)
    disk.state('2026-12-20T11:00', second, 'active')
    question = disk.decision('2026-12-20T12:00', 'Which grammar', blocks=[second])

    assert _repeated(register) == [second]
    _take_back(register, second)
    entry = {'name': 'Which grammar', **_question(blocks=[first])}
    fields = {'replaces': question, 'reason': f'{second} repeats {first}.', 'entry': entry}
    register.accept('correction', fields)

    page = _render(register.root)
    assert '## Problems' not in page
    assert f'{question} — Which grammar' in '\n'.join(_section(page, '## Waiting for you'))
    assert '1 blocks work' in page
    # What is left goes on under its name.
    entry = {'name': NAME, 'summary': 'the cache part.'}
    register.accept('correction', {'replaces': first, 'reason': 'Clearer.', 'entry': entry})
    # The dropped one that starts again brings the clash back.
    register.accept('state', {'series': second, 'state': 'active', 'evidence': 'example/parser#2'})
    assert _repeated(register) == [second]


def test_a_series_and_its_question_recorded_twice_leave_one_of_each(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    series = [disk.series(f'2026-12-20T1{number}:00', 'Cache') for number in range(2)]
    asked = [
        disk.decision(f'2026-12-20T1{number + 2}:00', NAME, blocks=[code])
        for number, code in enumerate(series)
    ]

    # The series is listed first: what blocks it is corrected before the question is taken back.
    entry = {'name': NAME, **_question(blocks=[series[0]])}
    fields = {'replaces': asked[1], 'reason': 'One series.', 'entry': entry}
    register.accept('correction', fields)
    _take_back(register, series[1])
    assert _repeated(register) == [asked[1]]
    _take_back(register, asked[1])

    page = _render(register.root)
    assert '## Problems' not in page
    waiting = '\n'.join(_section(page, '## Waiting for you'))
    assert asked[0] in waiting
    assert asked[1] not in waiting


def test_a_correction_keeps_the_name_its_entry_has(register: Register, clock: _Clock) -> None:
    disk = _Disk(register.root)
    dropped = disk.series('2026-12-20T09:00', NAME)
    disk.state('2026-12-20T10:00', dropped, 'dropped', note='Not needed.')
    disk.series('2026-12-20T11:00', NAME)

    entry = {'name': NAME, 'summary': 'the old cache part.'}
    register.accept('correction', {'replaces': dropped, 'reason': 'Clearer.', 'entry': entry})

    assert '## Problems' not in _render(register.root)


def test_a_series_and_a_decision_are_not_one_thing_recorded_twice(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    disk.series('2026-12-20T09:00', NAME)
    disk.decision('2026-12-20T10:00', NAME)

    line = _listed(register)

    assert _repeated(register) == []
    assert 'withdrawn' not in line
    assert 'another name' in line


def test_who_voids_a_question_with_an_answer_is_told_how_to_take_back_a_repeated_one(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    codes = [disk.decision(f'2026-12-20T1{number}:00', NAME) for number in range(2)]
    disk.answer('2026-12-21T09:00', codes[0], 'chosen', **KEEP)

    message = register.refuse('correction', {'replaces': codes[0], 'reason': 'Asked twice.'})

    assert '`withdrawn`' in message
