"""A name that two series or decisions hold: when it is listed, how it is printed and repaired."""

from itertools import combinations_with_replacement
from pathlib import Path

import pytest

from keel import work_register_store
from keel.work_register import NAME_HELD_TWICE, PROBLEMS, Decision, State
from keel.work_register_store import Rules, Written
from keel.work_status import StatusPage
from tests.test_work_register_refers_to import (
    LATE,
    Register,
    _chosen,
    _corrects,
    _question,
    _series,
)

NAME = 'Place of the cache'
ANSWERS = {
    'open': [],
    'answered': ['chosen'],
    'returned': ['returned'],
    'withdrawn': ['withdrawn'],
}


@pytest.fixture
def register(tmp_path: Path) -> Register:
    made = Register(tmp_path / 'register')
    made.write('program', {'name': 'Parser', 'summary': 'A parser.', 'governed_by': 'docs/p.md'})
    (made.folder / 'codes').mkdir()
    return made


def _answer(code: str, outcome: str) -> dict:
    if outcome == 'chosen':
        return _chosen(code)
    said = {'reason': 'Not needed.'} if outcome == 'withdrawn' else {'words': 'Which one?'}
    return {'decision': code, 'outcome': outcome, **said}


def _held_by(register: Register, *holders: str) -> list[str]:
    """Record something of each sort under one name, the later ones as a writer unaware of it does.

    A holder is `series` or how a decision stands. The codes are returned.
    """
    codes = []
    for number, holder in enumerate(holders, start=1):
        kind, letter = ('series', 'S') if holder == 'series' else ('decision', 'D')
        fields = _series(NAME) if holder == 'series' else _question(NAME)
        codes.append(f'PARSE-{letter}{number}')
        register.put(kind, code=codes[-1], **fields)
        for outcome in ANSWERS.get(holder, ()):
            register.write('answer', _answer(codes[-1], outcome))
    return codes


def _listed(state: State) -> list[str]:
    assert {problem.kind for problem in state.problems} <= {NAME_HELD_TWICE}
    return [problem.where for problem in state.problems]


def _lines(register: Register) -> list[str]:
    page = StatusPage(register.state(), Rules(), LATE).page()
    assert page.splitlines() == page.split('\n')[:-1]
    return [line for line in page.split('\n') if 'a name held by' in line]


def test_two_writers_that_record_one_name_at_once_both_succeed_and_it_is_listed(
    register: Register, monkeypatch: pytest.MonkeyPatch
):
    real = work_register_store._put_in_place
    others: list[Written] = []

    def held(*args):
        """The other writer reads the folder and writes its entry before this one is in place."""
        monkeypatch.setattr(work_register_store, '_put_in_place', real)
        others.append(register.write('decision', _question(NAME)))
        return real(*args)

    monkeypatch.setattr(work_register_store, '_put_in_place', held)
    register.write('decision', _question(NAME))

    assert [item.code for item in register.state().decisions] == ['PARSE-D1', 'PARSE-D2']
    assert others[0].code == 'PARSE-D1'
    (line,) = _lines(register)
    assert line.startswith(f'- `{NAME}`: a name held by two series or decisions. Repair: when they')
    assert ' Held by PARSE-D1, PARSE-D2. ' in line

    register.write('correction', _corrects('PARSE-D2', entry=_question('Size of the cache')))

    assert register.state().problems == []


PAIRS = list(combinations_with_replacement(('series', *ANSWERS), 2))


@pytest.mark.parametrize('holders', PAIRS, ids=' and '.join)
def test_a_name_is_listed_while_one_that_holds_it_can_take_another(
    register: Register, holders: tuple[str, str]
):
    codes = _held_by(register, *holders)
    free = [
        code
        for code, holder in zip(codes, holders, strict=True)
        if holder not in ('answered', 'withdrawn')
    ]
    listed = 'withdrawn' not in holders and bool(free)

    assert _listed(register.state()) == ([NAME] if listed else [])
    assert len(_lines(register)) == listed
    if not listed:
        return
    # The repair, for each that it may be followed with.
    kind = _series if free[-1].startswith('PARSE-S') else _question
    register.write('correction', _corrects(free[-1], entry=kind('Another name')))
    assert register.state().problems == []


def test_one_of_two_records_of_one_thing_is_taken_back(register: Register):
    _held_by(register, 'answered', 'open')
    register.write('answer', _answer('PARSE-D2', 'withdrawn'))
    state = register.state()
    assert state.problems == []
    assert [item.standing for item in state.decisions] == ['answered', 'withdrawn']


def test_a_name_that_three_hold_is_listed_once_with_every_code(register: Register):
    codes = _held_by(register, 'answered', 'answered', 'series')
    (line,) = _lines(register)
    assert line.endswith(f' Held by {codes[2]}, {codes[0]}, {codes[1]}.')


def test_the_line_says_that_a_returned_question_takes_its_name_with_its_text(register: Register):
    _held_by(register, 'open', 'returned')
    (line,) = _lines(register)
    said = 'Returned by you: PARSE-D2; a new name there comes together with a new text.'
    assert ' Held by PARSE-D1, PARSE-D2. ' in line
    assert line.endswith(f' {said}')
    register.write('correction', _corrects('PARSE-D1', entry=_question('Size of the cache')))
    assert _lines(register) == []

    _held_by(register, 'series')
    assert 'Returned by you' in _lines(register)[0]


def test_only_a_returned_question_is_said_to_take_its_name_with_its_text(register: Register):
    _held_by(register, 'open', 'answered')
    assert 'Returned by you' not in _lines(register)[0]


def test_a_name_that_was_free_comes_back_with_the_answer_of_the_owner(register: Register):
    first = register.write('decision', _question(NAME)).code
    withdrawn = register.write('answer', _answer('PARSE-D1', 'withdrawn')).id
    second = register.write('decision', _question(NAME)).code
    assert register.state().problems == []

    register.write('answer', _chosen('PARSE-D1'))

    assert _listed(register.state()) == [NAME]
    assert f'Held by {first}, {second}.' in _lines(register)[0]
    # The clash is there and refuses nothing else, one more holder of the name included.
    register.write('correction', _corrects(withdrawn))
    register.write('answer', _answer('PARSE-D2', 'returned'))
    for kind, fields in (('series', _series(NAME)), ('decision', _question(NAME))):
        assert f'`{NAME}` is already the name of' in register.refused(kind, fields)
    register.write('correction', _corrects('PARSE-D2', entry=_question(NAME, risk='Two names.')))
    assert _listed(register.state()) == [NAME]
    register.write('answer', _chosen('PARSE-D2'))
    assert register.state().problems == []


def test_an_entry_that_brings_a_name_back_is_still_refused_for_another_problem(register: Register):
    register.write('decision', _question(NAME))
    register.write('answer', _answer('PARSE-D1', 'withdrawn'))
    register.write('decision', _question(NAME))
    message = register.refused('answer', _chosen('PARSE-D1', 'z'))
    assert 'the option `z`' in message
    assert 'a name' not in message


def test_two_that_hold_a_code_and_a_name_are_told_apart_by_their_ids(register: Register):
    ids = [register.put('decision', code='PARSE-D1', **_question(NAME)) for _ in range(2)]
    (line,) = _lines(register)
    assert f' Held by PARSE-D1 (`{ids[0]}`), PARSE-D1 (`{ids[1]}`). ' in line
    assert line.endswith(f'the same thing: PARSE-D1 (`{ids[1]}`).')


@pytest.mark.parametrize(
    'name', ['{code} {0}', 'entries/x.json', 'PARSE-D1', 'a `code` | # <b>', 'tab\there', ' cache ']
)
def test_a_name_of_any_text_stays_on_one_line_as_it_is(register: Register, name: str):
    for number in (1, 2):
        register.put('decision', code=f'PARSE-D{number}', **{**_question('x'), 'name': name})
    (line,) = _lines(register)
    assert line.startswith(f'- `{name}`: a name held by')
    assert ' Held by PARSE-D1, PARSE-D2. ' in line
    questions = register.state().decisions
    assert all(isinstance(item, Decision) and item.standing == 'open' for item in questions)


def test_nothing_is_recorded_for_a_name_while_a_file_cannot_be_opened(
    register: Register, monkeypatch: pytest.MonkeyPatch
):
    _held_by(register, 'open', 'returned')
    closed = register.write('series', _series('Tokenizer')).path
    real = Path.read_bytes

    def refuse(path: Path) -> bytes:
        if path == closed:
            raise PermissionError(13, 'Permission denied', str(path))
        return real(path)

    monkeypatch.setattr(Path, 'read_bytes', refuse)

    (line,) = _lines(register)
    assert 'cannot be opened is put right first' in line
    assert line.endswith(' Held by PARSE-D1, PARSE-D2.')


def test_the_kind_follows_that_of_a_code_held_twice():
    keys = [kind.key for kind in PROBLEMS.values()]
    assert keys[keys.index('code_held_twice') + 1] == 'name_held_twice'
