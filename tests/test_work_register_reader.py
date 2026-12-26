"""Rules of the work register's reader that its two fixtures and its table of problems do not reach.

The registers are built with the helpers of `test_work_register.py`.
"""

import builtins
import io
import json
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from keel import work_register
from tests.test_work_register import (
    CHOSEN,
    DESCRIPTION,
    NOW,
    QUESTION,
    RETURNED,
    WAITING,
    _asked,
    _copy,
    _entry,
    _late,
    _rewrite,
    _small,
    _small_entries,
    _table,
    _text,
    _void,
    _write,
)

DAMAGED_DECISION = '20261221T120718654Z-decision-e60d7b15'
ITS_ANSWER = '20261223T110041235Z-answer-d93e26b8'


def _wheres(state: work_register.State) -> list[str]:
    return [Path(problem.where).stem for problem in state.problems]


@pytest.fixture
def opened(monkeypatch):
    """The names of the files opened, in order; a name in `refusals` is refused that many times."""
    names: list[str] = []
    refusals: dict[str, int] = {}
    real = io.open

    def counting(file, *args, **kwargs):
        name = Path(file).name if not isinstance(file, int) else ''
        names.append(name)
        if refusals.get(name, 0) > 0:
            refusals[name] -= 1
            raise PermissionError(13, 'Permission denied', str(file))
        return real(file, *args, **kwargs)

    monkeypatch.setattr(io, 'open', counting)
    monkeypatch.setattr(builtins, 'open', counting)
    return names, refusals


def test_an_entry_refused_once_and_then_opened_is_no_problem(tmp_path, opened):
    program = _copy('parser', tmp_path)
    names, refusals = opened
    names.clear()
    refusals[f'{ITS_ANSWER}.json'] = 1

    folder = work_register.read_folder(program)

    assert names.count(f'{ITS_ANSWER}.json') == 2
    assert folder.unopened == frozenset()
    assert work_register.fold_folder(folder, NOW).problems == []


def test_an_entry_already_read_is_not_opened_again_and_one_refused_is(tmp_path, opened):
    program = _copy('parser', tmp_path)
    names, refusals = opened
    refusals[f'{ITS_ANSWER}.json'] = 1000
    first = work_register.read_folder(program)
    assert first.unopened == {f'{ITS_ANSWER}.json'}

    refusals.clear()
    names.clear()
    late = _write(program, _late('state', 1, **WAITING))
    names.clear()
    second = work_register.read_folder(program, first.files)

    assert sorted(names) == sorted([f'{ITS_ANSWER}.json', f'{late}.json'])
    assert second.listing != first.listing
    fresh = work_register.fold(program, NOW)
    assert work_register.fold_folder(second, NOW) == fresh


def test_an_entry_can_be_folded_before_it_is_written(tmp_path):
    program = _small(tmp_path, ('program', 'series'))
    folder = work_register.read_folder(program)
    entry = _late('state', 1, **{**WAITING, 'series': 'PARSE-S1'})

    added = folder.with_entry(f'{entry["id"]}.json', _text(entry).encode('utf-8'))

    assert work_register.fold_folder(added, NOW).series[0].state == 'waiting'
    assert work_register.fold_folder(folder, NOW).series[0].state == 'planned'


def test_the_state_pairs_a_code_with_the_file_that_cannot_be_read(tmp_path):
    program = _copy('parser', tmp_path)
    path = program / 'entries' / f'{DAMAGED_DECISION}.json'
    path.write_bytes(path.read_bytes().removesuffix(b'}\n'))

    state = work_register.fold(program, NOW)

    pair = work_register.Unreadable('PARSE-D4', f'entries/{DAMAGED_DECISION}.json')
    assert state.unreadable == (pair,)
    # The code is not listed a second time as one with no entry; the answer that names it is.
    assert _wheres(state) == [DAMAGED_DECISION, ITS_ANSWER]

    _void(program, 'PARSE-D4')
    state = work_register.fold(program, NOW)
    assert state.unreadable == ()
    assert [(item.code, item.reason) for item in state.voided] == [
        ('PARSE-D4', 'Recorded by mistake.')
    ]
    assert _wheres(state) == [ITS_ANSWER]


def test_an_entry_that_names_a_voided_one_is_a_problem_until_it_is_voided(tmp_path):
    program, ids = _asked(tmp_path, RETURNED)
    _write(program, _late('correction', 1, replaces='PARSE-D1', reason='It is a task.'))

    state = work_register.fold(program, NOW)
    assert [problem.kind for problem in state.problems] == [work_register.NAMES_NOTHING]
    assert _wheres(state) == ids

    _void(program, ids[0])
    assert work_register.fold(program, NOW).problems == []


def test_a_decision_that_blocks_a_voided_series_stays_in_sight(tmp_path):
    program, _ = _asked(tmp_path)
    _void(program, 'PARSE-S1')

    state = work_register.fold(program, NOW)

    assert [problem.kind for problem in state.problems] == [work_register.NAMES_NOTHING]
    assert [(item.code, item.standing, item.blocks) for item in state.decisions] == [
        ('PARSE-D1', 'open', ())
    ]


def test_a_correction_that_took_effect_cannot_be_voided(tmp_path):
    program, _ = _asked(tmp_path)
    rewrite = _rewrite(program, 20, context='A better text.')
    void = _void(program, rewrite)

    state = work_register.fold(program, NOW)

    assert _wheres(state) == [void]
    assert state.decisions[0].context == 'A better text.'
    assert state.decisions[0].ids == (_small_entries()['decision']['id'], rewrite)


def test_a_voided_answer_no_longer_stops_a_rewrite(tmp_path):
    program, ids = _asked(tmp_path, CHOSEN)
    _write(program, _entry('correction', 21, replaces=ids[0], reason='He said no such thing.'))
    _rewrite(program, 22, context='A better text.')

    state = work_register.fold(program, NOW)

    assert state.problems == []
    assert state.decisions[0].standing == 'open'
    assert state.decisions[0].context == 'A better text.'


def test_a_code_two_entries_hold_stands_for_the_first_and_is_not_named_by_code(tmp_path):
    program, _ = _asked(tmp_path, CHOSEN)
    second = _entry('decision', 30, code='PARSE-D1', name='Size of the cache', **QUESTION)
    _write(program, second)
    void = _void(program, 'PARSE-D1')

    state = work_register.fold(program, NOW)

    assert [(item.name, item.standing, item.code_held_twice) for item in state.decisions] == [
        ('Layout of the cache', 'answered', True),
        ('Size of the cache', 'open', True),
    ]
    assert _wheres(state) == ['PARSE-D1', void]


def test_a_code_file_whose_entry_arrives_after_its_void_is_in_force(tmp_path):
    program = _small(tmp_path, ('program', 'series'))
    (program / 'codes' / 'PARSE-S2').touch()
    void = {'replaces': 'PARSE-S2', 'reason': 'No entry holds it.'}
    _write(program, _entry('correction', 20, **void))
    assert [item.code for item in work_register.fold(program, NOW).voided] == ['PARSE-S2']

    _write(program, _entry('series', 21, code='PARSE-S2', name='Printer', summary='a printer.'))

    state = work_register.fold(program, NOW)
    assert [item.code for item in state.series] == ['PARSE-S1', 'PARSE-S2']
    assert state.voided == ()


def test_the_changes_hold_every_entry_with_the_code_and_name_it_is_about(tmp_path):
    state = work_register.fold(_small(tmp_path), NOW)

    changes = [(type(c.entry).__name__, c.code, c.name, c.voided) for c in state.changes]
    assert len(changes) == len(_small_entries())
    assert changes[0] == ('Program', 'PARSE', 'Parser rewrite', False)
    assert ('StateEntry', 'PARSE-S1', 'Tokenizer', False) in changes
    assert ('Answer', 'PARSE-D3', 'Size of the cache', False) in changes
    assert ('Series', 'PARSE-S2', 'Printer', True) in changes
    assert ('Correction', 'PARSE-S2', 'Printer', False) in changes


def test_the_date_of_an_entry_is_taken_at_the_offset_given(tmp_path):
    program = _small(tmp_path, ('program', 'series'))
    _write(program, _entry('state', 30, hour=1, series='PARSE-S1', state='active', evidence='x'))
    dated = {**WAITING, 'series': 'PARSE-S1', 'happened_on': '2026-10-01'}
    _write(program, _entry('state', 31, hour=1, **dated))

    first, second = work_register.fold(program, NOW).series[0].states

    assert first.day(UTC) == date(2026, 12, 1)
    assert first.day(timezone(timedelta(hours=-3))) == date(2026, 11, 30)
    assert second.day(UTC) == date(2026, 10, 1)


@pytest.mark.parametrize(
    ('raw', 'kind'),
    [
        (b'{"kind": "state", "kind": "term"}', work_register.NOT_JSON),
        (b'[' * 200_000, work_register.NOT_JSON),
        (
            _text(_late('state', 1, **WAITING)).replace('grammar', r'\ud800').encode('utf-8'),
            work_register.BAD_FIELD,
        ),
        (
            json.dumps({**_late('state', 1, **WAITING), 'a\nb' * 99: 1}).encode('utf-8'),
            work_register.BAD_FIELD,
        ),
    ],
    ids=['a field written twice', 'nested too deep', 'half a character', 'a name of many lines'],
)
def test_a_damaged_file_is_told_in_one_short_line(raw, kind):
    name = f'{_late("state", 1)["id"]}.json'

    problem = work_register.read_entry('PARSE', name, raw).problem

    assert problem is not None
    assert problem.kind == kind
    assert len(problem.detail) < 200
    assert problem.detail.splitlines() == [problem.detail]
    problem.detail.encode('utf-8')


def test_an_id_and_a_code_read_back_as_they_were_made():
    written = datetime(2026, 12, 20, 14, 15, 30, 482_999, tzinfo=UTC)
    made = work_register.make_id('decision', written, '3f9a1c2e')

    assert made == '20261220T141530482Z-decision-3f9a1c2e'
    assert work_register.written_at(made) == written.replace(microsecond=482_000)
    code = work_register.make_code('PARSE', 'decision', 12)
    assert code == 'PARSE-D12'
    assert work_register.parse_code(code) == ('PARSE', 'decision', 12)


def test_the_description_gives_each_problem_the_repair_the_reader_prints():
    rows = _table(DESCRIPTION.read_text(encoding='utf-8'), 'Problem')

    repairs = {kind: problem.repair for kind, problem in work_register.PROBLEMS.items()}
    assert {row[0]: row[-1] for row in rows} == repairs
    assert len({problem.key for problem in work_register.PROBLEMS.values()}) == len(repairs)
