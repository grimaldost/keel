"""Rules of the work register's reader that its two fixtures and its table of problems do not reach.

The registers are built with the helpers of `test_work_register.py`.
"""

import builtins
import io
import json
import random
from collections.abc import Iterator
from dataclasses import replace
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
    _write(
        program,
        _entry(
            'state', 30, day='20261202', hour=1, series='PARSE-S1', state='active', evidence='x'
        ),
    )
    dated = {**WAITING, 'series': 'PARSE-S1', 'happened_on': '2026-10-01'}
    _write(program, _entry('state', 31, day='20261202', hour=1, **dated))

    first, second = work_register.fold(program, NOW).series[0].states

    assert first.day(UTC) == date(2026, 12, 2)
    assert first.day(timezone(timedelta(hours=-3))) == date(2026, 12, 1)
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


def test_a_code_with_too_many_digits_is_no_code(tmp_path):
    code = f'PARSE-S{"9" * 5000}'
    assert work_register.parse_code(code) is None
    assert work_register.parse_code('PARSE-S123456789') == ('PARSE', 'series', 123456789)
    assert work_register.parse_code('PARSE-S1234567890') is None

    program = _small(tmp_path, ('program', 'series'))
    entry = _entry('series', 20, code=code, name='Printer', summary='a printer.')
    (program / 'entries' / f'{entry["id"]}.json').write_bytes(_text(entry).encode('utf-8'))
    (program / 'codes' / 'PARSE-S1234567890').touch()
    late = NOW + timedelta(days=9999)

    state = work_register.fold(program, late)

    assert _wheres(state) == [entry['id']]
    assert state.problems[0].kind == work_register.BAD_FIELD


@pytest.mark.parametrize('year', ['0001-01-01T00:00', '9999-12-31T23:59'])
def test_a_time_at_the_end_of_the_calendar_still_has_a_day(year):
    written = datetime.fromisoformat(year).replace(tzinfo=UTC)
    entry = work_register.Recorded(id='', by='', written=written)
    for hours in (-14, 0, 14):
        assert entry.day(timezone(timedelta(hours=hours))).year == written.year


# Values no field takes, and some that one field takes and another does not.
ODD_VALUES = [
    *(None, True, 0, -1, 1e999, float('nan'), 10**4000),
    *('', ' ', 'a', 'none', 'other', 'PARSE', 'PARSE-S1', 'PARSE-D1', 'PARSE-S0'),
    f'PARSE-S{"9" * 5000}',
    *('0000-01-01', '0001-01-01', '2026-13-01', '\ud800', 'one\u2028two', 'x' * 5000),
    *([], [[]], {}, {'a': []}, ['PARSE-S1', {}], [None], [{'label': []}]),
    *('chosen', 'returned', 'withdrawn', 'waiting', 'decision', 'correction'),
]
# Text that `json.dumps` does not write, put in the place of a marker.
ODD_JSON = [
    '9' * 5000,
    '[' * 900 + ']' * 900,
    '[' * 100_000,
    '-',
    '1e400',
    '"\\ud800"',
    '{"a":1,"a":2}',
]
ODD_TIMES = ['20261301T000000000', '00000101T000000000', '00010101T000000000', '99991231T235959999']


def _spots(value: object, path: tuple = ()) -> Iterator[tuple]:
    if isinstance(value, dict | list):
        for key in value if isinstance(value, dict) else range(len(value)):
            yield (*path, key)
            yield from _spots(value[key], (*path, key))


def _mutated(entry: dict, dice: random.Random) -> tuple[str, bytes]:
    """A file name and the bytes of `entry` with one thing broken."""
    changed = json.loads(json.dumps(entry))
    how = dice.choice(('value', 'value', 'value', 'json', 'gone', 'added', 'time', 'bytes'))
    *parents, key = dice.choice(list(_spots(changed)))
    spot = changed
    for step in parents:
        spot = spot[step]
    if how == 'value':
        spot[key] = dice.choice(ODD_VALUES)
    elif how == 'json':
        spot[key] = '@@'
    elif how == 'gone':
        del spot[key]
    elif how == 'added':
        changed[dice.choice(('code', 'entry', 'text', 'a\nb'))] = dice.choice(ODD_VALUES)
    elif how == 'time':
        changed['id'] = f'{dice.choice(ODD_TIMES)}Z-{entry["kind"]}-0000000f'
    raw = json.dumps(changed).replace('"@@"', dice.choice(ODD_JSON)).encode('utf-8')
    if how == 'bytes':
        at = dice.randrange(len(raw))
        raw = (
            raw[:at]
            + dice.choice((b'', b'\xff', b'\x00', b'"', b'}', b'\xef\xbb\xbf'))
            + (raw[at + 1 :] if dice.random() < 0.7 else b'')
        )
    return f'{changed["id"] if how == "time" else entry["id"]}.json', raw


def test_no_file_of_entries_raises_whatever_it_holds(tmp_path):
    entries = _small_entries()
    program = _small(tmp_path)
    question = {'name': 'Name of the cache', **QUESTION}
    series = {'name': 'Tokenizer', 'summary': 'the tokenizer.', 'happened_on': '2026-11-01'}
    for minute, target, fields in ((12, 'PARSE-D2', question), (13, 'PARSE-S1', series)):
        rewrite = {'replaces': target, 'reason': 'A better text.', 'entry': fields}
        entries[target] = _entry('correction', minute, **rewrite)
        _write(program, entries[target])
    folder = work_register.read_folder(program)
    assert work_register.fold_folder(folder, NOW).problems == []

    dice = random.Random(20261225)  # noqa: S311
    told = set()
    for entry in entries.values():
        others = tuple(file for file in folder.files if file.name != f'{entry["id"]}.json')
        for _ in range(40):
            name, raw = _mutated(entry, dice)
            try:
                read = work_register.read_entry('PARSE', name, raw)
                state = work_register.fold_folder(replace(folder, files=(*others, read)), NOW)
            except Exception as exc:
                raise AssertionError(f'{name}: {raw[:300]!r}') from exc
            assert (read.entry is None) != (read.problem is None)
            for problem in state.problems:
                assert problem.detail.splitlines() == [problem.detail]
                problem.detail.encode('utf-8')
                told.add(problem.kind)
    assert told >= {
        work_register.NOT_JSON,
        work_register.UNKNOWN_FORMAT,
        work_register.BAD_FIELD,
        work_register.WRONG_PLACE,
        work_register.NAMES_NOTHING,
    }


# The prefix is the code of the program


def _program(minute: int, name: str) -> dict:
    fields = {'name': name, 'summary': 'a parser.', 'governed_by': 'docs/brief.md'}
    return _late('program', minute, **fields)


def test_a_correction_may_name_the_program_by_its_prefix(tmp_path):
    program = _small(tmp_path, ('program', 'series'))
    fields = {'name': 'New name', 'summary': 'a parser.', 'governed_by': 'docs/brief.md'}
    rewrite = _late('correction', 1, replaces='PARSE', reason='A new name.', entry=fields)
    _write(program, rewrite)

    state = work_register.fold(program, NOW)
    assert state.problems == []
    assert state.program is not None
    assert (state.program.name, state.program.corrected_by) == ('New name', (rewrite['id'],))
    assert (state.changes[-1].code, state.changes[-1].name) == ('PARSE', 'New name')

    _void(program, 'PARSE')
    state = work_register.fold(program, NOW)
    assert state.program is None
    assert [problem.kind for problem in state.problems] == [work_register.NO_PROGRAM]


def test_the_prefix_names_neither_of_two_programs_in_force(tmp_path):
    program = _small(tmp_path, ('program', 'series'))
    second = _write(program, _program(1, 'Second name'))
    void = _write(program, _late('correction', 2, replaces='PARSE', reason='Twice.'))

    state = work_register.fold(program, NOW)
    assert [(problem.kind, Path(problem.where).stem) for problem in state.problems] == [
        (work_register.NAMES_NOTHING, void),
        (work_register.SECOND_PROGRAM, second),
    ]

    _write(program, _late('correction', 3, replaces=void, reason='It named two.'))
    _write(program, _late('correction', 4, replaces=second, reason='Recorded twice.'))
    state = work_register.fold(program, NOW)
    assert state.problems == []
    assert state.program is not None
    assert state.program.name == 'Parser rewrite'


# An answer and a `state` entry belong to the entry that held the code when they were written


def _two_questions(root: Path) -> tuple[Path, str, str, str]:
    """`PARSE-D1` held by two decisions, the first one answered: the ids of all three."""
    program, answers = _asked(root, CHOSEN)
    second = _entry('decision', 30, code='PARSE-D1', name='Size of the cache', **QUESTION)
    return program, _small_entries()['decision']['id'], _write(program, second), answers[0]


def test_an_answer_never_passes_to_another_question(tmp_path):
    program, first, second, answer = _two_questions(tmp_path)
    _void(program, first)

    state = work_register.fold(program, NOW)

    assert [(item.id, item.standing, item.answers) for item in state.decisions] == [
        (second, 'open', ())
    ]
    assert [problem.kind for problem in state.problems] == [work_register.NAMES_NOTHING]
    assert _wheres(state) == [answer]
    assert f'`{first}`' in state.problems[0].detail

    _write(program, _late('correction', 51, replaces=answer, reason='It has no question.'))
    state = work_register.fold(program, NOW)
    assert state.problems == []
    assert state.decisions[0].standing == 'open'
    named = {change.entry.id: change.name for change in state.changes}
    assert named[answer] == 'Layout of the cache'


def test_a_state_entry_never_passes_to_another_series(tmp_path):
    program = _small(tmp_path, ('program', 'series', 'state'))
    first, moved = (_small_entries()[name]['id'] for name in ('series', 'state'))
    second = _entry('series', 30, code='PARSE-S1', name='Emitter', summary='the emitter.')
    _write(program, second)
    own = _write(program, _entry('state', 31, **{**WAITING, 'series': 'PARSE-S1'}))
    _void(program, first)
    # Written once the second series alone holds the code, so it belongs to that one.
    late = {'series': 'PARSE-S1', 'state': 'active', 'evidence': 'example/parser#9'}
    after = _write(program, _late('state', 51, **late))

    state = work_register.fold(program, NOW)

    assert [(item.name, item.state) for item in state.series] == [('Emitter', 'active')]
    assert [entry.id for entry in state.series[0].states] == [after]
    assert _wheres(state) == [moved, own]
    assert all(f'`{first}`' in problem.detail for problem in state.problems)


def test_voiding_the_second_holder_leaves_the_answer_with_the_first(tmp_path):
    program, first, second, answer = _two_questions(tmp_path)
    _void(program, second)

    state = work_register.fold(program, NOW)

    assert state.problems == []
    assert [(item.id, item.standing) for item in state.decisions] == [(first, 'answered')]
    assert state.decisions[0].answers[0].id == answer


def test_correcting_an_answer_does_not_move_it_to_another_question(tmp_path):
    program, first, second, answer = _two_questions(tmp_path)
    _void(program, first)
    entry = {'decision': 'PARSE-D1', **CHOSEN, 'words': 'A opção a, sim.'}
    fields = {'replaces': answer, 'reason': 'A word was missing.', 'entry': entry}
    rewrite = _write(program, _late('correction', 51, **fields))

    state = work_register.fold(program, NOW)

    assert _wheres(state) == [answer, rewrite]
    assert [(item.id, item.standing) for item in state.decisions] == [(second, 'open')]


def test_nothing_belongs_to_an_entry_written_later(tmp_path):
    program = _small(tmp_path, ('program',))
    early = [
        _entry('answer', 1, decision='PARSE-D1', **RETURNED),
        _entry('state', 2, **{**WAITING, 'series': 'PARSE-S1'}),
        _entry('decision', 3, code='PARSE-D2', name='Size', **QUESTION, blocks=['PARSE-S1']),
    ]
    for entry in early:
        _write(program, entry)
    _write(program, _entry('decision', 4, code='PARSE-D1', name='Layout', **QUESTION))
    _write(program, _entry('series', 5, code='PARSE-S1', name='Printer', summary='a printer.'))

    state = work_register.fold(program, NOW)

    assert _wheres(state) == [entry['id'] for entry in early]
    assert [(item.standing, item.blocks) for item in state.decisions] == [
        ('open', ()),
        ('open', ()),
    ]
    assert state.series[0].state == 'planned'


@pytest.mark.parametrize('second_at', [15, 30], ids=['before the answer', 'after the answer'])
def test_an_answer_does_not_pass_from_a_damaged_question_to_another(tmp_path, second_at):
    program, answers = _asked(tmp_path, CHOSEN)
    first = _small_entries()['decision']['id']
    path = program / 'entries' / f'{first}.json'
    path.write_bytes(path.read_bytes().removesuffix(b'}\n'))
    second = _entry('decision', second_at, code='PARSE-D1', name='Publish today', **QUESTION)
    _write(program, second)

    assert _wheres(work_register.fold(program, NOW)) == [first, *answers]
    _void(program, first)
    state = work_register.fold(program, NOW)

    assert _wheres(state) == answers
    assert [(item.name, item.standing) for item in state.decisions] == [('Publish today', 'open')]
    # Voided too, the answer is not told under the name of the other question.
    _write(program, _late('correction', 51, replaces=answers[0], reason='Its question is gone.'))
    state = work_register.fold(program, NOW)
    assert state.problems == []
    assert [c.name for c in state.changes if c.entry.id == answers[0]] == [None]


def _blocked_by_two(root: Path) -> tuple[Path, str]:
    """`PARSE-D1` blocks `PARSE-S1`, a code a second series then holds; the first is voided."""
    program, _ = _asked(root)
    _write(program, _entry('series', 30, code='PARSE-S1', name='Emitter', summary='the emitter.'))
    first = _small_entries()['series']['id']
    _write(program, _entry('correction', 31, replaces=first, reason='Two hold it.'))
    return program, first


def test_a_question_never_blocks_a_series_it_did_not_name(tmp_path):
    program, first = _blocked_by_two(tmp_path)

    state = work_register.fold(program, NOW)

    assert _wheres(state) == [_small_entries()['decision']['id']]
    assert f'`{first}`' in state.problems[0].detail
    assert [(item.standing, item.blocks) for item in state.decisions] == [('open', ())]


def test_a_rewrite_keeps_the_series_a_code_stood_for_and_binds_what_is_new(tmp_path):
    program, _ = _blocked_by_two(tmp_path)
    question = _small_entries()['decision']['id']

    kept = _rewrite(program, 40, blocks=['PARSE-S1'])
    assert _wheres(work_register.fold(program, NOW)) == [question, kept]

    _write(program, _entry('correction', 41, replaces=kept, reason='It blocks nothing.'))
    _rewrite(program, 42)
    assert work_register.fold(program, NOW).problems == []

    _rewrite(program, 43, blocks=['PARSE-S1'])
    state = work_register.fold(program, NOW)
    assert state.problems == []
    assert state.decisions[0].blocks == ('PARSE-S1',)


def test_a_code_that_a_damaged_file_shows_too_is_named_by_an_id(tmp_path):
    # The term was damaged and recorded again; naming the code could void the good one.
    program = _small(tmp_path, ('program',))
    term = _small_entries()['term']
    _write(program, {**term, 'schema': 'work-register/v2'})
    _write(program, _entry('term', 20, code='T-1', name='A rule', where='docs/grammar.md'))
    by_code = _write(program, _entry('correction', 21, replaces='T-1', reason='Damaged.'))

    state = work_register.fold(program, NOW)
    assert _wheres(state) == [term['id'], by_code]
    assert [item.code for item in state.terms] == ['T-1']

    _write(program, _entry('correction', 22, replaces=by_code, reason='It named two.'))
    _write(program, _entry('correction', 23, replaces=term['id'], reason='Damaged.'))
    state = work_register.fold(program, NOW)
    assert state.problems == []
    assert [item.code for item in state.terms] == ['T-1']


def test_a_correction_keeps_the_code_it_cleared_when_another_voids_the_same_code(tmp_path):
    program = _small(tmp_path, ('program', 'mistake'))
    series = _small_entries()['mistake']
    damaged = _write(
        program, {**series, 'schema': 'work-register/v2'}, stem=_late('series', 1)['id']
    )
    clears = _write(program, _late('correction', 2, replaces=damaged, reason='Damaged.'))
    voids = _write(program, _late('correction', 3, replaces='PARSE-S2', reason='It is a task.'))

    state = work_register.fold(program, NOW)

    assert state.problems == []
    about = {change.entry.id: (change.code, change.name) for change in state.changes}
    assert about[clears] == ('PARSE-S2', None)
    assert about[voids] == ('PARSE-S2', 'Printer')


# What the state says of a code with no readable entry


def test_a_term_that_cannot_be_read_keeps_its_code(tmp_path):
    program = _small(tmp_path)
    term = _small_entries()['term']
    _write(program, {**term, 'schema': 'work-register/v2'})

    state = work_register.fold(program, NOW)

    assert state.terms == ()
    assert state.unreadable == (work_register.Unreadable('T-1', f'entries/{term["id"]}.json'),)
    assert _wheres(state) == [term['id']]


@pytest.mark.parametrize('code', [None, '', 'two\nlines', 'x' * 41, ['T-1']])
def test_a_term_whose_code_is_what_is_wrong_keeps_none(code):
    term = {**_small_entries()['term'], 'code': code}
    raw = _text(term).encode('utf-8')
    assert work_register.read_entry('PARSE', f'{term["id"]}.json', raw).code is None


def test_the_state_lists_the_codes_given_out_that_nothing_explains(tmp_path):
    program = _small(tmp_path, ('program', 'series', 'mistake', 'void', 'decision'))
    damaged = _entry('decision', 20, code='PARSE-D2', name='Size', **QUESTION)
    _write(program, {**damaged, 'schema': 'work-register/v2'})
    for code in ('PARSE-D10', 'PARSE-D9', 'PARSE-S4', 'PARSE-S5'):
        (program / 'codes' / code).touch()
    _void(program, 'PARSE-S5')

    # Read as if written a moment ago, and a year later.
    for clock in (datetime.now(UTC), datetime.now(UTC) + timedelta(days=365)):
        state = work_register.fold(program, clock)
        assert state.given == ('PARSE-S4', 'PARSE-D9', 'PARSE-D10')
    assert {'PARSE-S4', 'PARSE-D9', 'PARSE-D10'} <= {problem.where for problem in state.problems}


# A correction that names another one


def test_naming_a_correction_in_force_tells_the_entry_it_corrected(tmp_path):
    program = _small(tmp_path, ('program', 'series', 'mistake', 'void'))
    series, mistake, void = (_small_entries()[name]['id'] for name in ('series', 'mistake', 'void'))
    entry = {'name': 'Second name', 'summary': 'the tokenizer.'}
    rewrite = _entry('correction', 20, replaces='PARSE-S1', reason='Its name.', entry=entry)
    _write(program, rewrite)
    (program / 'codes' / 'PARSE-S3').touch()
    cleared = _entry('correction', 21, replaces='PARSE-S3', reason='No entry holds it.')
    _write(program, cleared)

    told = {}
    for minute, named in enumerate((rewrite['id'], void, cleared['id']), start=30):
        stem = _write(program, _entry('correction', minute, replaces=named, reason='Undo.'))
        told[stem] = named
    state = work_register.fold(program, NOW)

    assert _wheres(state) == list(told)
    for problem, named, subject in zip(
        state.problems, told.values(), (series, mistake, 'PARSE-S3'), strict=True
    ):
        assert problem.kind == work_register.NAMES_NOTHING
        assert f'the correction `{named}`' in problem.detail
        assert f'`{subject}`' in problem.detail
