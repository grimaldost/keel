"""The work register's format and its reader: entries on disk in, a program's state out.

`tests/fixtures/work_register/` holds two whole programs, `parser` and `rewrite`, each beside the
state it folds to. Every damaged register is planted at run time in a copy of `parser`, so no file
the repository's JSON hook would refuse is committed.

The names these tests use, which the format's description leaves to the module:

- `fold(folder, now)` reads one program's folder against an aware datetime and returns the state.
- The state has `program`, `series`, `decisions`, `terms`, `voided` and `problems`. An item is an
  object or a mapping that carries its entry's `id` and fields under the format's own names.
- A series also has `state`, `states` (its `state` entries, oldest first) and `began` (the entry
  that began the current state, or that entry's id; None when there is none).
- A decision also has `standing` (`open`, `answered`, `returned` or `withdrawn`), `chosen` (the
  text it shows as chosen, or None) and `answers` (oldest first).
- An item of `voided` has the voided `code` and the `reason`.
- A problem has `where` (the file, or the code), `kind` (a member of `PROBLEMS`) and `repair`.
- `KINDS` maps each kind to its own fields, `COMMON_FIELDS` lists the fields every kind takes, and
  `PROBLEMS` holds each kind of problem in the words of the description's table.
- `is_prefix(text)` says whether a program may take that prefix.
"""

import ast
import builtins
import importlib
import io
import json
import os
import re
import sys
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'work_register'
DESCRIPTION = ROOT / 'docs' / 'work-register.md'
NOW = datetime(2026, 12, 25, 20, 40, tzinfo=UTC)

COMMON = {'schema', 'id', 'kind', 'program', 'by', 'happened_on', 'refers_to'}
FIELDS = {
    'program': {'name', 'summary', 'governed_by'},
    'series': {'name', 'summary', 'spec'},
    'decision': {
        'name',
        'context',
        'example',
        'terms',
        'options',
        'recommendation',
        'if_it_waits',
        'blocks',
        'risk',
        'cites',
    },
    'answer': {
        'decision',
        'outcome',
        'option',
        'text',
        'words',
        'words_at',
        'option_text',
        'reason',
    },
    'state': {'series', 'state', 'evidence', 'note'},
    'term': {'code', 'name', 'where'},
    'correction': {'replaces', 'reason', 'entry'},
}
NESTED_DECISION_FIELDS = {'term', 'means', 'label', 'text', 'option', 'reason', 'document'}

QUESTION = {
    'context': 'The tokenizer can keep its cache in memory or on disk.',
    'example': 'With a cache on disk, a second run starts faster.',
    'terms': [{'term': 'cache', 'means': 'results kept so that they are not computed again'}],
    'options': [
        {'label': 'a', 'text': 'In memory only.'},
        {'label': 'b', 'text': 'On disk, beside the sources.'},
    ],
    'recommendation': {'option': 'a', 'reason': 'Nothing has to be cleaned up.'},
    'if_it_waits': 'The tokenizer runs without a cache.',
}
CHOSEN = {'outcome': 'chosen', 'option': 'a', 'words': 'A opção a.', 'option_text': 'In memory.'}
RETURNED = {'outcome': 'returned', 'words': 'Não entendi a pergunta.'}
WITHDRAWN = {'outcome': 'withdrawn', 'reason': 'The cache was removed.'}
WAITING = {
    'series': 'PARSE-S2',
    'state': 'waiting',
    'evidence': 'example/parser#45',
    'note': 'Waits for the grammar decision.',
}


# Reading the module's answer


def _module():
    return importlib.import_module('keel.work_register')


def _fold(program: Path, now: datetime = NOW):
    return _module().fold(program, now)


def _get(item, name: str):
    """One attribute or key of an item of the state; None when it has none."""
    return item.get(name) if isinstance(item, Mapping) else getattr(item, name, None)


def _items(state, name: str) -> list:
    found = _get(state, name)
    assert found is not None, f'the state has no `{name}`'
    return list(found.values() if isinstance(found, Mapping) else found)


def _ref(entry) -> str | None:
    """The id of an entry, given as the entry or as its id."""
    return entry if entry is None or isinstance(entry, str) else _get(entry, 'id')


def _one(state, name: str, code: str):
    found = [item for item in _items(state, name) if _get(item, 'code') == code]
    assert len(found) == 1, f'{code}: {len(found)} items in `{name}`'
    return found[0]


def _pick(item, *names: str) -> dict:
    return {name: _get(item, name) for name in names}


def _by_code(items: Iterable[dict]) -> list[dict]:
    return sorted(items, key=lambda item: item['code'])


def _projection(state) -> dict:
    """The part of a state that an `expected.json` lists."""
    return {
        'program': _pick(_get(state, 'program'), 'name', 'summary', 'governed_by'),
        'series': _by_code(
            {
                **_pick(series, 'code', 'name', 'summary', 'state'),
                'began': _ref(_get(series, 'began')),
                'states': [_ref(entry) for entry in _get(series, 'states')],
            }
            for series in _items(state, 'series')
        ),
        'decisions': _by_code(
            {
                **_pick(decision, 'code', 'name', 'standing', 'chosen'),
                'blocks': list(_get(decision, 'blocks') or ()),
                'answers': [_ref(entry) for entry in _get(decision, 'answers')],
            }
            for decision in _items(state, 'decisions')
        ),
        'terms': _by_code(_pick(term, 'code', 'name', 'where') for term in _items(state, 'terms')),
        'voided': _by_code(
            _pick(voided, 'code', 'reason')
            for voided in _items(state, 'voided')
            if _get(voided, 'code') is not None
        ),
    }


def _expected(fixture: str) -> dict:
    return json.loads((FIXTURES / fixture / 'expected.json').read_text(encoding='utf-8'))


def _subject(problem) -> str:
    """The code or the file a problem names: a path is cut to its name, an entry to its stem."""
    return Path(str(_get(problem, 'where'))).name.removesuffix('.json')


def _subjects(program: Path, now: datetime = NOW) -> set[str]:
    return {_subject(problem) for problem in _items(_fold(program, now), 'problems')}


def _kinds(program: Path, names: set[str]) -> set[str]:
    """The kinds of the problems that name one of `names`."""
    problems = _items(_fold(program), 'problems')
    return {str(_get(problem, 'kind')) for problem in problems if _subject(problem) in names}


# Writing a register


def _entry(kind: str, minute: int, *, day: str = '20261201', hour: int = 10, **fields) -> dict:
    return {
        'schema': 'work-register/v1',
        'id': f'{day}T{hour:02d}{minute:02d}00000Z-{kind}-{minute:08x}',
        'kind': kind,
        'program': 'PARSE',
        'by': 'tokenizer session',
        **fields,
    }


def _late(kind: str, minute: int, **fields) -> dict:
    """An entry written after every entry of both fixtures and before `NOW`."""
    return _entry(kind, minute, day='20261225', hour=15, **fields)


def _text(entry: dict) -> str:
    return json.dumps(entry, ensure_ascii=False, indent=2) + '\n'


def _write(program: Path, entry: dict, stem: str = '') -> str:
    """Write one entry as the format says, with the code file of a series or a decision."""
    (program / 'entries').mkdir(parents=True, exist_ok=True)
    (program / 'codes').mkdir(exist_ok=True)
    name = stem or entry['id']
    (program / 'entries' / f'{name}.json').write_bytes(_text(entry).encode('utf-8'))
    if entry.get('kind') in ('series', 'decision') and 'code' in entry:
        _aged(program / 'codes' / entry['code'], 3600)
    return name


def _void(program: Path, target: str) -> str:
    fields = {'replaces': target, 'reason': 'Recorded by mistake.'}
    return _write(program, _late('correction', 50, **fields))


def _aged(path: Path, seconds: int, content: bytes = b'') -> Path:
    """A file last written `seconds` before `NOW`."""
    path.write_bytes(content)
    written = (NOW - timedelta(seconds=seconds)).timestamp()
    os.utime(path, (written, written))
    return path


def _entry_names(fixture: str) -> list[str]:
    return sorted(path.name for path in (FIXTURES / fixture / 'PARSE' / 'entries').iterdir())


def _copy(fixture: str, root: Path, order: Iterable[str] = ()) -> Path:
    """A copy of a fixture's program folder, its entries created in `order`."""
    source, program = FIXTURES / fixture / 'PARSE', root / 'PARSE'
    (program / 'entries').mkdir(parents=True)
    (program / 'codes').mkdir()
    for name in order or _entry_names(fixture):
        (program / 'entries' / name).write_bytes((source / 'entries' / name).read_bytes())
    for code in (source / 'codes').iterdir():
        _aged(program / 'codes' / code.name, 3600)
    return program


def _small_entries() -> dict[str, dict]:
    """One entry of every kind and one answer of every outcome but `returned`, by a short name."""
    return {
        'program': _entry(
            'program',
            0,
            name='Parser rewrite',
            summary='Replaces the hand-written parser.',
            governed_by='docs/specs/brief.md',
        ),
        'series': _entry('series', 1, code='PARSE-S1', name='Tokenizer', summary='the tokenizer.'),
        'state': _entry('state', 2, **{**WAITING, 'series': 'PARSE-S1'}),
        'decision': _entry(
            'decision',
            3,
            code='PARSE-D1',
            name='Layout of the cache',
            blocks=['PARSE-S1'],
            risk='A large project is slow until then.',
            cites={'document': 'docs/specs/brief.md', 'label': 'open question 1'},
            **QUESTION,
        ),
        'other': _entry(
            'answer',
            4,
            decision='PARSE-D1',
            outcome='chosen',
            option='other',
            text='In memory now, on disk next year.',
            words='Em memória agora, em disco no ano que vem.',
        ),
        'second': _entry('decision', 5, code='PARSE-D2', name='Name of the cache', **QUESTION),
        'withdrawn': _entry('answer', 6, decision='PARSE-D2', **WITHDRAWN),
        'term': _entry('term', 7, code='T-1', name='A rule', where='docs/grammar.md'),
        'mistake': _entry('series', 8, code='PARSE-S2', name='Printer', summary='a printer.'),
        'void': _entry('correction', 9, replaces='PARSE-S2', reason='It is a task.'),
        'third': _entry('decision', 10, code='PARSE-D3', name='Size of the cache', **QUESTION),
        'chosen': _entry('answer', 11, decision='PARSE-D3', **CHOSEN),
    }


_REMOVED = object()


def _put(entry: dict, path: tuple, value) -> dict:
    """A copy of `entry` with the field at `path` set to `value`, or left out."""
    changed = json.loads(json.dumps(entry))
    spot = changed
    for step in path[:-1]:
        spot = spot[step]
    if value is _REMOVED:
        del spot[path[-1]]
    else:
        spot[path[-1]] = value
    return changed


def _small(root: Path, only: Iterable[str] = ()) -> Path:
    """A register of `_small_entries`, or of the ones named."""
    entries = _small_entries()
    for name in only or entries:
        _write(root / 'PARSE', entries[name])
    return root / 'PARSE'


def _small_with(root: Path, name: str, path: tuple, value) -> tuple[Path, str]:
    """The small register with one field of one entry changed, and that entry's file stem."""
    program = _small(root)
    entry = _small_entries()[name]
    return program, _write(program, _put(entry, path, value), stem=entry['id'])


# The two fixtures


class _Scan:
    """What `os.scandir` returns, over entries already in a stated order."""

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


def _list_in(patch: pytest.MonkeyPatch, order: list[str]) -> None:
    """Make the directory listings give the files of `order` in that order.

    One file system lists by name and another by hash, so the order on disk is not a test's to
    choose; the listing is.
    """
    rank = {name: index for index, name in enumerate(order)}
    listdir, scandir = os.listdir, os.scandir

    def ordered_listdir(path='.'):
        return sorted(listdir(path), key=lambda name: rank.get(name, -1))

    def ordered_scandir(path='.'):
        with scandir(path) as found:
            return _Scan(sorted(found, key=lambda item: rank.get(item.name, -1)))

    patch.setattr(os, 'listdir', ordered_listdir)
    patch.setattr(os, 'scandir', ordered_scandir)


ORDERS: dict[str, Callable[[list[str]], list[str]]] = {
    'as written': sorted,
    'reversed': lambda names: sorted(names, reverse=True),
    'by kind': lambda names: sorted(names, key=lambda name: (name.split('-')[1], name)),
}


@pytest.mark.parametrize('order', ORDERS)
@pytest.mark.parametrize('fixture', ['parser', 'rewrite'])
def test_a_fixture_folds_to_its_expected_state_in_any_file_order(tmp_path, fixture, order):
    names = ORDERS[order](_entry_names(fixture))
    program = _copy(fixture, tmp_path, names)

    with pytest.MonkeyPatch.context() as patch:
        _list_in(patch, names)
        state = _fold(program)

    assert _projection(state) == _expected(fixture)
    assert _items(state, 'problems') == []


def test_parser_has_three_series_and_six_decisions(tmp_path):
    assert len(_entry_names('parser')) == 19
    state = _fold(_copy('parser', tmp_path))

    assert sorted(_get(s, 'state') for s in _items(state, 'series')) == [
        'active',
        'done',
        'planned',
    ]
    assert sorted(_get(d, 'standing') for d in _items(state, 'decisions')) == [
        'answered',
        'answered',
        'open',
        'open',
        'returned',
        'withdrawn',
    ]


def test_the_owners_words_are_read_as_utf8(tmp_path):
    state = _fold(_copy('parser', tmp_path))

    words = {
        code: _get(_get(_one(state, 'decisions', code), 'answers')[-1], 'words')
        for code in ('PARSE-D1', 'PARSE-D2')
    }

    assert words == {
        'PARSE-D1': 'Pode ser a opção a, não quero revisar uma tabela à mão.',
        'PARSE-D2': 'Mantém o nome atual, a mudança não traz benefício.',
    }


def test_the_fold_leaves_the_folder_as_it_was(tmp_path):
    program = _copy('parser', tmp_path)
    before = {path: path.read_bytes() for path in tmp_path.rglob('*') if path.is_file()}

    _fold(program)

    assert {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()} == before


# A series and its state


def _with_states(root: Path, states: Iterable[str]) -> tuple[Path, list[str]]:
    """One series and its `state` entries; a note is given only where the format requires one."""
    program = _small(root, ('program', 'series'))
    ids = []
    for minute, state in enumerate(states, start=20):
        fields = {'series': 'PARSE-S1', 'state': state, 'evidence': f'example/parser#{minute}'}
        if state in ('waiting', 'dropped'):
            fields['note'] = 'The grammar is not settled.'
        ids.append(_write(program, _entry('state', minute, **fields)))
    return program, ids


def test_a_series_with_no_state_entry_is_planned(tmp_path):
    program, _ = _with_states(tmp_path, ())
    assert _get(_one(_fold(program), 'series', 'PARSE-S1'), 'state') == 'planned'


@pytest.mark.parametrize(
    ('states', 'began'),
    [
        (('active', 'waiting'), 1),
        (('active', 'waiting', 'active'), 2),
        (('planned', 'active', 'active', 'active'), 1),
        (('active', 'done'), 1),
        (('waiting', 'dropped'), 1),
    ],
)
def test_a_state_began_with_the_first_entry_of_its_latest_unbroken_run(tmp_path, states, began):
    program, ids = _with_states(tmp_path, states)
    series = _one(_fold(program), 'series', 'PARSE-S1')

    assert _get(series, 'state') == states[-1]
    assert _ref(_get(series, 'began')) == ids[began]
    assert [_ref(entry) for entry in _get(series, 'states')] == ids


def test_a_repeated_state_with_no_note_is_no_problem(tmp_path):
    program, _ = _with_states(tmp_path, ('active', 'active'))
    assert _subjects(program) == set()


def test_voiding_the_state_between_two_equal_ones_joins_their_run(tmp_path):
    program, ids = _with_states(tmp_path, ('active', 'waiting', 'active'))
    _void(program, ids[1])

    state = _fold(program)

    assert _ref(_get(_one(state, 'series', 'PARSE-S1'), 'began')) == ids[0]
    assert _items(state, 'problems') == []


def test_happened_on_is_kept_and_never_changes_the_order(tmp_path):
    program = _copy('parser', tmp_path)
    late = _write(program, _late('state', 1, happened_on='2026-10-01', **WAITING))

    state = _fold(program)
    series = _one(state, 'series', 'PARSE-S2')

    assert _get(series, 'state') == 'waiting'
    assert _ref(_get(series, 'states')[-1]) == late
    assert str(_get(_get(series, 'states')[-1], 'happened_on')) == '2026-10-01'
    assert _items(state, 'problems') == []


# A decision and its answers


def _asked(root: Path, *answers: dict) -> tuple[Path, list[str]]:
    """The decision `PARSE-D1`, open, and then the answers given."""
    program = _small(root, ('program', 'series', 'decision'))
    ids = [
        _write(program, _entry('answer', minute, decision='PARSE-D1', **answer))
        for minute, answer in enumerate(answers, start=20)
    ]
    return program, ids


@pytest.mark.parametrize(
    ('answers', 'standing'),
    [
        ((), 'open'),
        ((CHOSEN,), 'answered'),
        ((RETURNED,), 'returned'),
        ((WITHDRAWN,), 'withdrawn'),
        ((CHOSEN, RETURNED), 'returned'),
        ((CHOSEN, WITHDRAWN), 'withdrawn'),
        ((WITHDRAWN, CHOSEN), 'answered'),
    ],
)
def test_the_latest_answer_decides_how_a_decision_stands(tmp_path, answers, standing):
    program, ids = _asked(tmp_path, *answers)
    decision = _one(_fold(program), 'decisions', 'PARSE-D1')

    assert _get(decision, 'standing') == standing
    assert [_ref(entry) for entry in _get(decision, 'answers')] == ids


def test_a_second_chosen_stands_and_the_first_stays_in_the_history(tmp_path):
    changed = {**CHOSEN, 'option': 'b', 'option_text': 'On disk, beside the sources.'}
    program, ids = _asked(tmp_path, CHOSEN, changed)
    decision = _one(_fold(program), 'decisions', 'PARSE-D1')

    assert _get(decision, 'chosen') == 'On disk, beside the sources.'
    assert [_ref(entry) for entry in _get(decision, 'answers')] == ids


def test_what_was_chosen_is_the_text_the_answer_holds(tmp_path):
    # The decision's own option `a` reads `In memory only.`; the answer holds another text.
    program, _ = _asked(tmp_path, CHOSEN)
    assert _get(_one(_fold(program), 'decisions', 'PARSE-D1'), 'chosen') == 'In memory.'


def test_an_answer_of_other_shows_its_own_text(tmp_path):
    decision = _one(_fold(_small(tmp_path)), 'decisions', 'PARSE-D1')

    assert _get(decision, 'standing') == 'answered'
    assert _get(decision, 'chosen') == 'In memory now, on disk next year.'


def _rewrite(program: Path, minute: int, **changes) -> str:
    entry = {'name': 'Layout of the cache', **QUESTION, **changes}
    fields = {'replaces': 'PARSE-D1', 'reason': 'It was not clear.', 'entry': entry}
    return _write(program, _entry('correction', minute, **fields))


def test_a_returned_decision_is_open_again_only_after_a_later_correction(tmp_path):
    program = _small(tmp_path, ('program', 'series', 'decision'))
    _rewrite(program, 20)
    _write(program, _entry('answer', 21, decision='PARSE-D1', **RETURNED))
    assert _get(_one(_fold(program), 'decisions', 'PARSE-D1'), 'standing') == 'returned'

    _rewrite(program, 22, context='Where the tokenizer keeps what it already computed.')

    decision = _one(_fold(program), 'decisions', 'PARSE-D1')
    assert _get(decision, 'standing') == 'open'
    assert _get(decision, 'context') == 'Where the tokenizer keeps what it already computed.'


def test_a_rewritten_decision_shows_its_new_text_under_the_same_code(tmp_path):
    state = _fold(_copy('rewrite', tmp_path))

    options = _get(_one(state, 'decisions', 'PARSE-D2'), 'options')
    assert [_get(option, 'label') for option in options] == ['one', 'many']
    context = _get(_one(state, 'decisions', 'PARSE-D1'), 'context')
    assert context.startswith('The new parser can keep the name')


def test_an_option_is_checked_against_the_decision_as_it_stood_when_answered(tmp_path):
    # `rewrite` answers PARSE-D2 with `a`, and a later correction leaves no option `a`.
    state = _fold(_copy('rewrite', tmp_path))
    answers = _get(_one(state, 'decisions', 'PARSE-D2'), 'answers')

    assert _get(answers[0], 'option') == 'a'
    assert _items(state, 'problems') == []


def test_a_returned_decision_still_blocks_its_series(tmp_path):
    decision = _one(_fold(_copy('rewrite', tmp_path)), 'decisions', 'PARSE-D4')

    assert _get(decision, 'standing') == 'returned'
    assert list(_get(decision, 'blocks')) == ['PARSE-S1']


# Corrections


def test_a_correction_without_entry_voids_and_the_code_keeps_its_reason(tmp_path):
    state = _fold(_small(tmp_path))

    assert [_get(series, 'code') for series in _items(state, 'series')] == ['PARSE-S1']
    assert _get(_one(state, 'voided', 'PARSE-S2'), 'reason') == 'It is a task.'
    assert _items(state, 'problems') == []


def test_the_latest_correction_of_an_entry_wins(tmp_path):
    program = _small(tmp_path, ('program', 'series'))
    target = _small_entries()['series']['id']
    # The later one is written to disk first: the id gives the order.
    for minute, name in ((21, 'Second name'), (20, 'First name')):
        entry = {'name': name, 'summary': 'the tokenizer.'}
        fields = {'replaces': target, 'reason': 'The name was wrong.', 'entry': entry}
        _write(program, _entry('correction', minute, **fields))

    state = _fold(program)

    assert _get(_one(state, 'series', 'PARSE-S1'), 'name') == 'Second name'
    assert _items(state, 'problems') == []


def test_a_correction_written_while_a_decision_was_answered_stays_a_problem(tmp_path):
    # The decision is returned afterwards, which does not make the earlier rewrite good.
    program, _ = _asked(tmp_path, CHOSEN)
    rewrite = _rewrite(program, 21, context='Another question.')
    _write(program, _entry('answer', 22, decision='PARSE-D1', **RETURNED))

    state = _fold(program)

    assert rewrite in {_subject(problem) for problem in _items(state, 'problems')}
    decision = _one(state, 'decisions', 'PARSE-D1')
    assert _get(decision, 'context') == QUESTION['context']
    assert _get(decision, 'standing') == 'returned'


@pytest.mark.parametrize(
    ('first', 'given', 'stands'),
    [
        ('2026-11-30', None, '2026-11-30'),
        ('2026-11-30', '2026-11-20', '2026-11-20'),
        (None, '2026-11-20', '2026-11-20'),
    ],
    ids=['kept', 'changed', 'added'],
)
def test_a_correction_keeps_the_date_of_its_entry_unless_it_gives_one(
    tmp_path, first, given, stands
):
    program = _small(tmp_path, ('program', 'series'))
    fields = {'series': 'PARSE-S1', 'state': 'active', 'evidence': 'example/parser#20'}
    dated = {**fields, 'happened_on': first} if first else fields
    target = _write(program, _entry('state', 20, **dated))
    entry = {**fields, 'evidence': 'example/parser#21'}
    if given:
        entry['happened_on'] = given
    corrected = {'replaces': target, 'reason': 'The evidence was wrong.', 'entry': entry}
    _write(program, _entry('correction', 21, **corrected))

    state = _fold(program)
    latest = _get(_one(state, 'series', 'PARSE-S1'), 'states')[-1]

    assert _get(latest, 'evidence') == 'example/parser#21'
    assert str(_get(latest, 'happened_on')) == stands
    assert _items(state, 'problems') == []


@pytest.mark.parametrize('field', ['schema', 'id', 'kind', 'program', 'by'])
def test_the_entry_of_a_correction_holds_no_other_common_field(tmp_path, field):
    program = _small(tmp_path, ('program', 'series'))
    target = _small_entries()['series']
    entry = {'name': 'Second name', 'summary': 'the tokenizer.', field: target[field]}
    fields = {'replaces': target['id'], 'reason': 'The name was wrong.', 'entry': entry}
    stem = _write(program, _entry('correction', 20, **fields))

    state = _fold(program)

    assert stem in {_subject(problem) for problem in _items(state, 'problems')}
    assert _get(_one(state, 'series', 'PARSE-S1'), 'name') == 'Tokenizer'


# The table of problems, each with its repair


@dataclass(frozen=True)
class Planted:
    """What a case put in a register: the names a problem may use, and the table's repair."""

    names: set[str]
    repair: Callable[[], object]


def _record_again(program: Path, stem: str) -> None:
    _void(program, stem)
    _write(program, _late('state', 51, **WAITING))


def _damaged(program: Path, raw: bytes, kind: str = 'state') -> Planted:
    """An entry file with these bytes; the repair voids it by its stem and records the fact."""
    stem = _late(kind, 1)['id']
    (program / 'entries' / f'{stem}.json').write_bytes(raw)
    return Planted({stem}, lambda: _record_again(program, stem))


def _not_utf8(program: Path) -> Planted:
    entry = _late('state', 1, **{**WAITING, 'note': 'Espera a decisão.'})
    return _damaged(program, _text(entry).encode('cp1252'))


def _not_json(program: Path) -> Planted:
    return _damaged(program, b'{"schema": "work-register/v1",')


def _byte_order_mark(program: Path) -> Planted:
    entry = _late('state', 1, **WAITING)
    return _damaged(program, b'\xef\xbb\xbf' + _text(entry).encode('utf-8'))


def _another_extension(program: Path) -> Planted:
    # A whole entry under a name the format does not give: its owner takes the file away.
    raw = _text(_late('state', 1, **WAITING)).encode('utf-8')
    path = _aged(program / 'entries' / 'notes.txt', 3600, raw)
    return Planted({'notes.txt', 'notes'}, path.unlink)


def _not_an_object(program: Path) -> Planted:
    return _damaged(program, b'[]\n')


def _damaged_correction(program: Path) -> Planted:
    return _damaged(program, b'{"schema": "work-register/v1",', kind='correction')


def _unknown_kind(program: Path) -> Planted:
    entry = _late('wave', 1, name='The first wave')
    return _damaged(program, _text(entry).encode('utf-8'), kind='wave')


def _bad_state(**changes) -> Callable[[Path], Planted]:
    """A `state` entry with these fields changed; None leaves the field out."""

    def plant(program: Path) -> Planted:
        entry = {**_late('state', 1, **WAITING), **changes}
        kept = {name: value for name, value in entry.items() if value is not None}
        return _damaged(program, _text(kept).encode('utf-8'))

    return plant


def _voidable(program: Path, entry: dict, *names: str) -> Planted:
    """An entry whose repair is a correction that voids it."""
    stem = _write(program, entry)
    return Planted({stem, *names}, lambda: _void(program, stem))


def _malformed_id(program: Path) -> Planted:
    return _voidable(program, {**_late('state', 1, **WAITING), 'id': '20261225-state-1'})


def _code_held_twice(program: Path) -> Planted:
    fields = {'name': 'Linter', 'summary': 'a second series under one code.'}
    planted = _voidable(program, _late('series', 1, code='PARSE-S3', **fields), 'PARSE-S3')

    def repair() -> None:
        planted.repair()
        _write(program, _late('series', 51, code='PARSE-S4', **fields))

    return Planted(planted.names | {'20261219T173315128Z-series-b84c03fa'}, repair)


def _term_held_twice(program: Path) -> Planted:
    entry = _late('term', 1, code='G-14', name='Another rule', where='docs/grammar.md')
    return _voidable(program, entry, 'G-14', '20261212T142609316Z-term-f25a0b93')


def _state_of_no_series(program: Path) -> Planted:
    entry = _late('state', 1, **{**WAITING, 'series': 'PARSE-S9'})
    return _voidable(program, entry, 'PARSE-S9')


def _answer_to_no_decision(program: Path) -> Planted:
    entry = _late('answer', 1, decision='PARSE-D9', **RETURNED)
    return _voidable(program, entry, 'PARSE-D9')


def _answer_with_no_option(program: Path) -> Planted:
    entry = _late('answer', 1, decision='PARSE-D3', **{**CHOSEN, 'option': 'z'})
    return _voidable(program, entry, 'PARSE-D3')


def _decision_that_blocks_no_series(program: Path) -> Planted:
    fields = {'name': 'Size of the cache', **QUESTION, 'blocks': ['PARSE-S9']}
    entry = _late('decision', 1, code='PARSE-D7', **fields)
    return _voidable(program, entry, 'PARSE-D7', 'PARSE-S9')


def _correction_of_no_entry(program: Path) -> Planted:
    missing = '20261225T010101001Z-state-0badc0de'
    entry = _late('correction', 1, replaces=missing, reason='The evidence was wrong.')
    return _voidable(program, entry, missing)


def _answered_and_rewritten(program: Path) -> Planted:
    entry = {'name': 'Another question', **QUESTION}
    fields = {'replaces': 'PARSE-D2', 'reason': 'A better text.', 'entry': entry}
    return _voidable(program, _late('correction', 1, **fields))


def _program_entry(minute: int) -> dict:
    fields = {'name': 'Second name', 'summary': 'a parser.', 'governed_by': 'docs/brief.md'}
    return _late('program', minute, **fields)


def _second_program(program: Path) -> Planted:
    return _voidable(program, _program_entry(1))


def _code_with_no_entry(program: Path) -> Planted:
    _aged(program / 'codes' / 'PARSE-S4', 61)
    return Planted({'PARSE-S4'}, lambda: _void(program, 'PARSE-S4'))


def _temporary_file(program: Path) -> Planted:
    name = f'.{_late("state", 1)["id"]}.tmp'
    path = _aged(program / 'entries' / name, 61, b'{"schema": ')
    return Planted({name}, path.unlink)


def _temporary_file_of_the_page(program: Path) -> Planted:
    path = _aged(program / PAGE_TEMPORARY, 61, b'# Parser rewrite')
    return Planted({PAGE_TEMPORARY}, path.unlink)


# The page is written beside `entries/`, under a dot and eight digits of its writer's own.
PAGE_TEMPORARY = '.0badc0de.tmp'
FIRST_PROGRAM = '20261102T130512104Z-program-1b7e40c9'


def _no_program(program: Path) -> Planted:
    (program / 'entries' / f'{FIRST_PROGRAM}.json').unlink()
    return Planted({'PARSE'}, lambda: _write(program, _program_entry(2)))


def _damaged_program(program: Path) -> Planted:
    (program / 'entries' / f'{FIRST_PROGRAM}.json').write_bytes(b'{"schema": ')

    def repair() -> None:
        _write(program, _program_entry(2))
        _void(program, FIRST_PROGRAM)

    return Planted({FIRST_PROGRAM}, repair)


# The file that cannot be opened is tested apart, since its repair is not an entry.
LEFT_OUT: dict[str, Callable[[Path], Planted]] = {
    'not UTF-8': _not_utf8,
    'not JSON': _not_json,
    'not a JSON object': _not_an_object,
    'byte-order mark': _byte_order_mark,
    'file that is not .json': _another_extension,
    'damaged correction': _damaged_correction,
    'unknown schema': _bad_state(schema='work-register/v2'),
    'unknown kind': _unknown_kind,
    'missing field': _bad_state(evidence=None),
    'unknown field': _bad_state(mood='calm'),
    'over-long field': _bad_state(note='x' * 161),
    'multi-line field': _bad_state(note='One line.\nAnother line.'),
    'empty field': _bad_state(evidence=''),
    'value outside a closed list': _bad_state(state='paused'),
    'misshapen date': _bad_state(happened_on='2026-12-1'),
    'malformed id': _malformed_id,
    'id that is not the file name': _bad_state(id='20261225T150900000Z-state-0000000f'),
    'program that is not the folder': _bad_state(program='OTHER'),
    'state of a series the state lacks': _state_of_no_series,
    'answer to a decision the state lacks': _answer_to_no_decision,
    'answer with an option the decision lacks': _answer_with_no_option,
    'correction of an entry the state lacks': _correction_of_no_entry,
    'answered decision rewritten': _answered_and_rewritten,
    'second program entry': _second_program,
    'code file with no entry': _code_with_no_entry,
    'temporary file': _temporary_file,
    'temporary file of the page': _temporary_file_of_the_page,
}
CASES: dict[str, Callable[[Path], Planted]] = {
    **LEFT_OUT,
    'code held by two series': _code_held_twice,
    'code held by two terms': _term_held_twice,
    'decision that blocks a series the state lacks': _decision_that_blocks_no_series,
    'no program entry': _no_program,
    'damaged program entry': _damaged_program,
}
# The cases whose row of the table is beyond doubt, one line for each row. Each of them only adds
# files, but the last.
ROWS = (
    ('not UTF-8', 'not JSON', 'byte-order mark'),
    ('unknown schema', 'unknown kind'),
    ('missing field', 'unknown field', 'over-long field', 'multi-line field', 'empty field'),
    ('id that is not the file name',),
    ('code held by two series', 'code held by two terms'),
    ('state of a series the state lacks', 'answer to a decision the state lacks'),
    ('answered decision rewritten',),
    ('second program entry',),
    ('code file with no entry',),
    ('temporary file', 'temporary file of the page'),
    ('no program entry',),
)


@pytest.mark.parametrize('case', CASES)
def test_a_problem_names_its_file_or_code_and_its_repair_clears_it(tmp_path, case):
    program = _copy('parser', tmp_path)
    planted = CASES[case](program)

    problems = _items(_fold(program), 'problems')
    subjects = {_subject(problem) for problem in problems}
    assert planted.names & subjects, f'{subjects} names none of {planted.names}'
    for problem in problems:
        assert _get(problem, 'kind') in _module().PROBLEMS, _subject(problem)
        assert str(_get(problem, 'repair') or '').strip(), _subject(problem)

    planted.repair()
    assert _subjects(program) == set()


def test_the_rows_of_the_table_are_problems_of_different_kinds(tmp_path):
    program = _copy('parser', tmp_path)
    clean = set(program.rglob('*'))
    rows_of: dict[str, set[int]] = {}
    for number, row in enumerate(ROWS):
        for case in row:
            kinds = _kinds(program, CASES[case](program).names)
            assert kinds, f'{case}: no problem'
            for kind in kinds:
                rows_of.setdefault(kind, set()).add(number)
            for added in set(program.rglob('*')) - clean:
                added.unlink()

    shared = {kind: [ROWS[n] for n in rows] for kind, rows in rows_of.items() if len(rows) > 1}
    assert shared == {}


@pytest.mark.parametrize('case', LEFT_OUT)
def test_what_is_left_out_changes_nothing_else_in_the_state(tmp_path, case):
    program = _copy('parser', tmp_path)
    LEFT_OUT[case](program)
    assert _projection(_fold(program)) == _expected('parser')


def test_a_code_held_by_two_entries_keeps_both_each_with_its_id(tmp_path):
    program = _copy('parser', tmp_path)
    _code_held_twice(program)

    held = [s for s in _items(_fold(program), 'series') if _get(s, 'code') == 'PARSE-S3']

    assert sorted(_ref(series) for series in held) == [
        '20261219T173315128Z-series-b84c03fa',
        _late('series', 1)['id'],
    ]


def test_a_damaged_program_file_lists_the_file_and_the_folder(tmp_path):
    program = _copy('parser', tmp_path)
    _damaged_program(program)
    assert {FIRST_PROGRAM, 'PARSE'} <= _subjects(program)


def test_an_entry_that_depends_on_one_left_out_is_itself_a_problem(tmp_path):
    program = _copy('parser', tmp_path)
    decision = '20261221T120718654Z-decision-e60d7b15'
    answer = '20261223T110041235Z-answer-d93e26b8'
    (program / 'entries' / f'{decision}.json').write_bytes(b'{"schema": ')
    # Its code file would be a problem of its own and stand for the answer's.
    (program / 'codes' / 'PARSE-D4').unlink()

    subjects = _subjects(program)

    assert subjects & {decision, 'PARSE-D4'}
    assert subjects & {answer, 'PARSE-D4'}
    assert len(_items(_fold(program), 'problems')) >= 2


def test_a_file_that_cannot_be_opened_is_left_out_and_listed(tmp_path):
    program = _copy('parser', tmp_path)
    stem = _write(program, _late('state', 1, **WAITING))
    real_open, real_os_open = open, os.open

    def refuse(file) -> None:
        if isinstance(file, str | os.PathLike) and Path(file).name == f'{stem}.json':
            raise PermissionError(13, 'Permission denied', str(file))

    def fake_open(file, *args, **kwargs):
        refuse(file)
        return real_open(file, *args, **kwargs)

    def fake_os_open(file, *args, **kwargs):
        refuse(file)
        return real_os_open(file, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(builtins, 'open', fake_open)
        patch.setattr(io, 'open', fake_open)
        patch.setattr(os, 'open', fake_os_open)
        state = _fold(program)

    problems = _items(state, 'problems')
    assert {_subject(problem) for problem in problems} == {stem}
    assert _projection(state) == _expected('parser')
    assert _subjects(program) == set()

    # The same file, opened and found damaged, is another row of the table.
    kinds = {str(_get(problem, 'kind')) for problem in problems}
    assert not kinds & _kinds(program, _not_json(program).names)


@pytest.mark.skipif(
    os.name == 'nt' or os.geteuid() == 0,
    reason='POSIX permission bits stop neither a Windows account nor root from reading a file',
)
def test_a_file_without_read_permission_is_listed_until_it_is_given(tmp_path):
    program = _copy('parser', tmp_path)
    path = program / 'entries' / f'{_write(program, _late("state", 1, **WAITING))}.json'
    path.chmod(0)
    assert _subjects(program) == {path.stem}

    path.chmod(0o644)
    assert _subjects(program) == set()


def test_a_write_in_progress_is_no_problem(tmp_path):
    program = _copy('parser', tmp_path)
    _aged(program / 'codes' / 'PARSE-S4', 1)
    name = f'.{_late("series", 1)["id"]}.tmp'
    _aged(program / 'entries' / name, 1, b'{"schema": ')
    _aged(program / PAGE_TEMPORARY, 1, b'# Parser rewrite')

    assert _subjects(program) == set()
    # The same files, read two minutes later by the clock value given.
    late = _subjects(program, NOW + timedelta(minutes=2))
    assert late == {'PARSE-S4', name, PAGE_TEMPORARY}


# The fields of an entry


LIMITS = [
    ('program', ('by',), 80),
    ('program', ('name',), 60),
    ('program', ('summary',), 400),
    ('series', ('name',), 60),
    ('series', ('summary',), 160),
    ('state', ('evidence',), 160),
    ('state', ('note',), 160),
    ('decision', ('name',), 60),
    ('other', ('text',), 160),
    ('withdrawn', ('reason',), 160),
    ('term', ('code',), 40),
    ('term', ('name',), 60),
    ('void', ('reason',), 160),
]


@pytest.mark.parametrize(('name', 'path', 'limit'), LIMITS)
def test_a_field_may_reach_its_length_in_characters_and_not_pass_it(tmp_path, name, path, limit):
    # An accented letter is one character and two bytes.
    program, _ = _small_with(tmp_path / 'at', name, path, 'é' * limit)
    assert _subjects(program) == set()

    program, stem = _small_with(tmp_path / 'over', name, path, 'é' * (limit + 1))
    assert stem in _subjects(program)


REQUIRED = [
    ('program', ('schema',)),
    ('program', ('by',)),
    ('program', ('name',)),
    ('program', ('summary',)),
    ('program', ('governed_by',)),
    ('series', ('id',)),
    ('series', ('kind',)),
    ('series', ('program',)),
    ('series', ('code',)),
    ('series', ('name',)),
    ('series', ('summary',)),
    ('state', ('series',)),
    ('state', ('state',)),
    ('state', ('evidence',)),
    ('state', ('note',)),  # the entry says `waiting`
    ('decision', ('code',)),
    ('decision', ('name',)),
    ('decision', ('context',)),
    ('decision', ('example',)),
    ('decision', ('terms',)),
    ('decision', ('terms', 0, 'means')),
    ('decision', ('options',)),
    ('decision', ('options', 0, 'text')),
    ('decision', ('recommendation',)),
    ('decision', ('recommendation', 'reason')),
    ('decision', ('if_it_waits',)),
    ('chosen', ('decision',)),
    ('chosen', ('outcome',)),
    ('chosen', ('option',)),
    ('chosen', ('option_text',)),
    ('chosen', ('words',)),  # and it has no `words_at`
    ('other', ('text',)),
    ('withdrawn', ('reason',)),
    ('term', ('code',)),
    ('term', ('name',)),
    ('term', ('where',)),
    ('void', ('replaces',)),
    ('void', ('reason',)),
]


@pytest.mark.parametrize(('name', 'path'), REQUIRED)
def test_an_entry_without_a_required_field_is_a_problem(tmp_path, name, path):
    program, stem = _small_with(tmp_path, name, path, _REMOVED)
    assert stem in _subjects(program)


def test_a_dropped_series_needs_a_note(tmp_path):
    program = _small(tmp_path, ('program', 'series'))
    fields = {'series': 'PARSE-S1', 'state': 'dropped', 'evidence': 'example/parser#9'}
    stem = _write(program, _entry('state', 20, **fields))
    assert stem in _subjects(program)


def test_a_returned_answer_needs_the_words_or_their_place(tmp_path):
    program, ids = _asked(tmp_path, {'outcome': 'returned'})
    assert ids[0] in _subjects(program)


@pytest.mark.parametrize('field', ['blocks', 'risk', 'cites'])
def test_an_optional_field_of_a_decision_may_be_absent(tmp_path, field):
    program, _ = _small_with(tmp_path, 'decision', (field,), _REMOVED)
    assert _subjects(program) == set()


def test_the_list_of_terms_may_be_empty(tmp_path):
    program, _ = _small_with(tmp_path, 'decision', ('terms',), [])
    assert _subjects(program) == set()


def test_the_place_of_the_words_stands_for_the_words(tmp_path):
    placed = {name: value for name, value in CHOSEN.items() if name != 'words'}
    program, _ = _asked(tmp_path, {**placed, 'words_at': 'docs/requirements/parser.md, line 12'})
    state = _fold(program)

    assert _get(_one(state, 'decisions', 'PARSE-D1'), 'standing') == 'answered'
    assert _items(state, 'problems') == []


SINGLE_LINE = [
    ('program', ('by',)),
    ('program', ('summary',)),
    ('program', ('governed_by',)),
    ('series', ('name',)),
    ('state', ('evidence',)),
    ('state', ('note',)),
    ('decision', ('context',)),
    ('decision', ('example',)),
    ('decision', ('terms', 0, 'means')),
    ('decision', ('options', 0, 'text')),
    ('decision', ('recommendation', 'reason')),
    ('decision', ('if_it_waits',)),
    ('decision', ('risk',)),
    ('decision', ('cites', 'document')),
    ('other', ('text',)),
    ('withdrawn', ('reason',)),
    ('term', ('where',)),
    ('void', ('reason',)),
]


@pytest.mark.parametrize('line_break', ['\n', '\r'], ids=['LF', 'CR'])
@pytest.mark.parametrize(('name', 'path'), SINGLE_LINE)
def test_a_line_break_in_a_text_field_is_a_problem(tmp_path, name, path, line_break):
    program, stem = _small_with(tmp_path, name, path, f'One line.{line_break}Another.')
    assert stem in _subjects(program)


# Each of these is required where it stands; a decision may have no risk.
FILLED = [*(case for case in SINGLE_LINE if case[1] != ('risk',)), ('chosen', ('words',))]


@pytest.mark.parametrize('blank', ['', '  '], ids=['empty', 'spaces'])
@pytest.mark.parametrize(('name', 'path'), FILLED)
def test_a_text_field_with_nothing_in_it_is_missing(tmp_path, name, path, blank):
    program, stem = _small_with(tmp_path, name, path, blank)
    assert stem in _subjects(program)


NOT_ALLOWED = {
    'two options under one label': ('second', ('options', 1, 'label'), 'a'),
    'one option': ('second', ('options',), QUESTION['options'][:1]),
    'an option labelled other': ('second', ('options', 1, 'label'), 'other'),
    'an option labelled none': ('second', ('options', 1, 'label'), 'none'),
    'an unknown state': ('state', ('state',), 'paused'),
    'an unknown outcome': ('withdrawn', ('outcome',), 'postponed'),
    'option_text of other': ('other', ('option_text',), 'In memory.'),
    'the code of a program': ('program', ('code',), 'PARSE'),
    'a date without its zeros': ('state', ('happened_on',), '2026-12-1'),
    'a date without its hyphens': ('state', ('happened_on',), '20261201'),
    'a date by week': ('state', ('happened_on',), '2026-W49-2'),
    'a date with a time': ('state', ('happened_on',), '2026-12-01T10:00:00Z'),
    'a date in another order': ('state', ('happened_on',), '01/12/2026'),
    'a day no month has': ('state', ('happened_on',), '2026-02-30'),
}


@pytest.mark.parametrize('case', NOT_ALLOWED)
def test_a_value_the_format_does_not_allow_is_a_problem(tmp_path, case):
    program, stem = _small_with(tmp_path, *NOT_ALLOWED[case])
    assert stem in _subjects(program)


def test_the_owners_words_may_hold_several_lines(tmp_path):
    words = 'Em memória.\nEm disco só no ano que vem.'
    program, _ = _small_with(tmp_path, 'chosen', ('words',), words)
    state = _fold(program)

    assert _get(_get(_one(state, 'decisions', 'PARSE-D3'), 'answers')[0], 'words') == words
    assert _items(state, 'problems') == []


def test_the_length_of_a_decision_is_a_rule_the_reader_never_checks(tmp_path):
    long = 'A long explanation. ' * 200
    program, _ = _small_with(tmp_path, 'decision', ('context',), long.strip())
    assert _subjects(program) == set()


# A program's prefix


@pytest.mark.parametrize('prefix', ['AB', 'A1', 'PARSE', 'ABCDEFGH', 'COM0', 'COM10', 'CONS'])
def test_a_prefix_is_a_capital_letter_then_one_to_seven_letters_or_digits(prefix):
    assert _module().is_prefix(prefix)


@pytest.mark.parametrize(
    'prefix', ['', 'A', 'ABCDEFGHI', '1AB', 'parse', 'Parse', 'PAR-S', 'PAR S', 'PARSE\n', '../AB']
)
def test_a_misshapen_prefix_is_refused(prefix):
    assert not _module().is_prefix(prefix)


@pytest.mark.parametrize(
    'prefix',
    [
        *('CON', 'PRN', 'AUX', 'NUL'),
        *(f'COM{digit}' for digit in range(1, 10)),
        *(f'LPT{digit}' for digit in range(1, 10)),
    ],
)
def test_a_name_windows_reserves_is_refused_on_every_system(prefix):
    assert not _module().is_prefix(prefix)


# The module and its description


def test_the_module_names_every_kind_and_field_of_the_format():
    module = _module()

    assert set(module.KINDS) == set(FIELDS)
    for kind, own in FIELDS.items():
        accepted = set(module.KINDS[kind]) | set(module.COMMON_FIELDS)
        assert accepted - {'code'} == (own | COMMON) - {'code'}, kind
    for kind in ('series', 'decision', 'term'):
        assert 'code' in set(module.KINDS[kind]) | set(module.COMMON_FIELDS), kind


def _table(text: str, heading: str) -> list[list[str]]:
    """The rows of the one Markdown table whose first header cell is `heading`."""
    tables: list[list[list[str]]] = [[]]
    for line in text.splitlines():
        if line.startswith('|'):
            cells = re.split(r'(?<!\\)\|', line.strip()[1:].removesuffix('|'))
            tables[-1].append([' '.join(cell.split()) for cell in cells])
        elif tables[-1]:
            tables.append([])
    found = [table for table in tables if table and table[0][0] == heading]
    assert len(found) == 1, f'{len(found)} tables headed {heading!r} in {DESCRIPTION.name}'
    return found[0][2:]


def _description() -> str:
    assert DESCRIPTION.is_file(), 'docs/work-register.md does not exist'
    return DESCRIPTION.read_text(encoding='utf-8')


def test_the_description_lists_every_kind_and_field_the_module_accepts():
    text = _description()
    module = _module()
    rows = {row[0].strip('`'): ' '.join(row[1:]) for row in _table(text, 'Kind')}

    assert set(rows) == set(module.KINDS)
    for field in module.COMMON_FIELDS:
        assert f'`{field}`' in text, field
    for kind in module.KINDS:
        nested = NESTED_DECISION_FIELDS if kind == 'decision' else set()
        # A series and a decision are given their code: the row shows its form, not a field.
        given = {'code'} if kind != 'term' else set()
        for field in (set(module.KINDS[kind]) | nested) - set(module.COMMON_FIELDS) - given:
            assert f'`{field}`' in rows[kind], f'{kind}.{field}'


def test_the_description_lists_every_problem_the_module_reports():
    rows = _table(_description(), 'Problem')
    problems = {' '.join(str(problem).split()) for problem in _module().PROBLEMS}

    assert {row[0] for row in rows} == problems
    assert len(problems) >= 12
    assert all(row[-1] for row in rows), 'a problem with no repair'


def test_the_reading_ladder_names_the_description():
    ladder = (ROOT / 'docs' / 'README.md').read_text(encoding='utf-8')
    assert re.search(r'^\d+\. \[[^\]]+\]\(work-register\.md\)', ladder, re.MULTILINE)


def test_the_module_imports_only_the_standard_library_and_prints_nothing():
    tree = ast.parse(Path(_module().__file__).read_text(encoding='utf-8'))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split('.')[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add('keel' if node.level else str(node.module).split('.')[0])
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id != 'print', f'print on line {node.lineno}'

    assert imported <= sys.stdlib_module_names, imported - sys.stdlib_module_names
    assert 'subprocess' not in imported
