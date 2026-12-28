"""An entry says by id which entries it means: `refers_to`, as it is written, read and printed."""

import json
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from keel.work_register import (
    BAD_FIELD,
    CODE_HELD_TWICE,
    CODE_WITHOUT_ENTRY,
    COMMON_FIELDS,
    KINDS,
    NAMES_NOTHING,
    NOT_JSON,
    SECOND_PROGRAM,
    WRONG_PLACE,
    Decision,
    State,
    fold,
    written_at,
)
from keel.work_register_store import EntryRefusedError, Rules, Written, write_entry
from keel.work_status import StatusPage, legend_of_codes

FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'work_register'
BEGIN = datetime(2026, 12, 20, 9, 0, tzinfo=UTC)
# Every file is older than a minute by then, whatever day the test runs.
LATE = datetime(2101, 1, 1, tzinfo=UTC)

PROGRAM = {
    'name': 'Parser rewrite',
    'summary': 'Replaces the hand-written parser by a generated one.',
    'governed_by': 'docs/parser-rewrite.md',
}


def _series(name: str) -> dict:
    return {'name': name, 'summary': f'What {name} does.'}


def _question(name: str, *blocks: str, **fields: object) -> dict:
    return {
        'name': name,
        'context': f'What {name} has to be.',
        'example': 'A trailing comma.',
        'terms': [],
        'options': [
            {'label': 'a', 'text': f'The first of {name}.'},
            {'label': 'b', 'text': f'The second of {name}.'},
        ],
        'recommendation': {'option': 'none', 'reason': 'Both work.'},
        'if_it_waits': 'The series stops.',
        **({'blocks': [*blocks]} if blocks else {}),
        **fields,
    }


def _chosen(decision: str, option: str = 'a') -> dict:
    return {'decision': decision, 'outcome': 'chosen', 'option': option, 'words': 'That one.'}


def _state(series: str, state: str = 'active', **fields: str) -> dict:
    return {'series': series, 'state': state, 'evidence': 'example/parser#1', **fields}


def _corrects(replaces: str, **fields: object) -> dict:
    return {'replaces': replaces, 'reason': 'It was wrong.', **fields}


class Register:
    """One register: entries written by the command, and files put there by hand."""

    def __init__(self, root: Path, begin: datetime = BEGIN) -> None:
        self.root, self.folder, self.clock = root, root / 'PARSE', begin
        self.count = 0

    def write(self, kind: str, fields: dict) -> Written:
        self.clock += timedelta(seconds=1)
        return write_entry(self.root, 'PARSE', kind, fields, by='a session', clock=self.clock)

    def refused(self, kind: str, fields: dict) -> str:
        before = sorted(self.root.rglob('*'))
        with pytest.raises(EntryRefusedError) as found:
            self.write(kind, fields)
        assert sorted(self.root.rglob('*')) == before
        return str(found.value)

    def put(self, kind: str, **fields: object) -> str:
        """An entry as another road than the command leaves it, with its code file; its id."""
        self.clock += timedelta(seconds=1)
        self.count += 1
        entry_id = f'{self.clock:%Y%m%dT%H%M%S}000Z-{kind}-{self.count:08x}'
        self.save({'id': entry_id, 'kind': kind, 'program': 'PARSE', 'by': 'by hand', **fields})
        if kind in ('series', 'decision'):
            (self.folder / 'codes' / str(fields['code'])).touch()
        return entry_id

    def save(self, entry: dict) -> None:
        text = json.dumps({'schema': 'work-register/v1', **entry})
        self.path(entry['id']).write_text(text, encoding='utf-8')

    def path(self, entry_id: str) -> Path:
        return self.folder / 'entries' / f'{entry_id}.json'

    def entry(self, entry_id: str) -> dict:
        return json.loads(self.path(entry_id).read_text(encoding='utf-8'))

    def state(self) -> State:
        return fold(self.folder, LATE)

    def problems(self) -> list[tuple[str, str]]:
        return [(problem.kind, problem.where) for problem in self.state().problems]

    def page(self) -> str:
        return StatusPage(self.state(), Rules(), self.clock).page()


@pytest.fixture
def register(tmp_path: Path) -> Register:
    made = Register(tmp_path / 'register')
    made.write('program', PROGRAM)
    return made


def _questions(state: State) -> dict[str, Decision]:
    return {item.id: item for item in state.decisions}


# What the command writes


def test_every_field_that_names_an_entry_by_a_code_has_its_id_beside_it(register: Register):
    series = register.write('series', _series('Tokenizer')).id
    asked = register.write('decision', _question('Grammar', 'PARSE-S1')).id
    other = register.write('decision', _question('Cache')).id
    active = register.write('state', _state('PARSE-S1')).id
    answer = register.write('answer', _chosen('PARSE-D1')).id
    term = {'code': 'G-14', 'name': 'No comma', 'where': 'docs/grammar.md'}
    label = register.write('term', term).id
    fixes = {
        'an answer': (answer, _chosen('PARSE-D2')),
        'a state': (active, _state('PARSE-S1', 'waiting', note='For the grammar.')),
        'a decision': ('PARSE-D1', _question('Rule', 'PARSE-S1')),
        'a term': ('G-14', {**term, 'name': 'No trailing comma'}),
        'the program': ('PARSE', PROGRAM),
    }
    fixed = {
        name: register.write('correction', _corrects(replaces, entry=entry)).entry
        for name, (replaces, entry) in fixes.items()
    }
    voided = register.write('correction', _corrects('G-14')).entry

    assert 'refers_to' not in register.entry(series)
    assert 'refers_to' not in register.entry(other)
    assert register.entry(asked)['blocks'] == ['PARSE-S1']
    assert register.entry(asked)['refers_to'] == {'PARSE-S1': series}
    assert register.entry(active)['series'] == 'PARSE-S1'
    assert register.entry(active)['refers_to'] == {'PARSE-S1': series}
    assert register.entry(answer)['decision'] == 'PARSE-D1'
    assert register.entry(answer)['refers_to'] == {'PARSE-D1': asked}
    program = register.state().program
    assert program
    assert {name: entry['refers_to'] for name, entry in fixed.items()} == {
        'an answer': {'PARSE-D2': other},
        'a state': {'PARSE-S1': series},
        'a decision': {'PARSE-D1': asked, 'PARSE-S1': series},
        'a term': {'G-14': label},
        'the program': {'PARSE': program.id},
    }
    assert fixed['an answer']['entry']['decision'] == 'PARSE-D2'
    assert (voided['replaces'], voided['refers_to']) == ('G-14', {'G-14': label})
    assert register.state().problems == []


def test_what_has_no_entry_or_is_no_code_gets_no_line(register: Register):
    asked = register.write('decision', _question('Grammar')).id
    copy = register.path(f'{asked} - Copy')
    copy.write_bytes(register.path(asked).read_bytes())
    (register.folder / 'codes' / 'PARSE-S7').touch()

    for name in (copy.stem, 'PARSE-S7', asked):
        entry = register.write('correction', _corrects(name)).entry
        assert entry['replaces'] == name
        assert 'refers_to' not in entry


def test_the_input_holds_no_ids_of_its_own(register: Register):
    asked = register.write('decision', _question('Grammar')).id
    message = register.refused('answer', {**_chosen('PARSE-D1'), 'refers_to': {'PARSE-D1': asked}})
    assert '`refers_to` is a field the command gives' in message
    given = {**_question('Grammar'), 'refers_to': {}}
    assert '`refers_to`' in register.refused('correction', _corrects('PARSE-D1', entry=given))


def _two(register: Register, kind: str) -> tuple[str, str]:
    """Two entries of one kind under one code, the second put there by hand; their ids."""
    code, fields, names = {
        'decision': ('PARSE-D1', _question, ('Grammar', 'Cache')),
        'series': ('PARSE-S1', _series, ('Tokenizer', 'Emitter')),
    }[kind]
    first = register.write(kind, fields(names[0])).id
    return first, register.put(kind, code=code, **fields(names[1]))


IN_EACH_FIELD = {
    'replaces': ('decision', 'correction', _corrects),
    'decision': ('decision', 'answer', _chosen),
    'series': ('series', 'state', _state),
    'blocks': ('series', 'decision', lambda name: _question('Name', name)),
}


@pytest.mark.parametrize('damaged', [None, 0, 1], ids=['both read', 'first lost', 'second lost'])
@pytest.mark.parametrize(('held', 'kind', 'fields'), IN_EACH_FIELD.values(), ids=IN_EACH_FIELD)
def test_a_code_that_two_entries_hold_is_refused_and_the_id_of_either_is_taken(
    register: Register, held: str, kind: str, fields, damaged: int | None
):
    ids = _two(register, held)
    code = 'PARSE-D1' if held == 'decision' else 'PARSE-S1'
    names = ['Grammar', 'Cache'] if held == 'decision' else ['Tokenizer', 'Emitter']
    if damaged is not None:
        lost = register.path(ids[damaged])
        lost.write_bytes(lost.read_bytes().rstrip()[:-1])
        names[damaged] = ''

    message = register.refused(kind, fields(code))

    assert f'two entries hold `{code}`' in message
    assert all(f'`{entry_id}`' in message for entry_id in ids)
    assert all(name in message for name in names)
    for number, entry_id in enumerate(ids):
        if kind == 'correction':
            assert register.write(kind, fields(entry_id)).entry['replaces'] == entry_id
        elif number == damaged:
            assert 'not in the state' in register.refused(kind, fields(entry_id))
        else:
            named_apart = {'name': f'Name {number}'} if kind == 'decision' else {}
            entry = register.write(kind, {**fields(entry_id), **named_apart}).entry
            assert entry['refers_to'] == {code: entry_id}
            named = entry.get('decision') or entry.get('series') or entry['blocks'][0]
            assert named == code


def test_the_option_text_is_that_of_the_question_named_by_its_id(register: Register):
    first, second = _two(register, 'decision')

    texts = [register.write('answer', _chosen(name)).option_text for name in (second, first)]

    assert texts == ['The first of Cache.', 'The first of Grammar.']
    questions = _questions(register.state())
    assert [len(questions[name].answers) for name in (first, second)] == [1, 1]


def test_an_id_that_is_no_entry_of_the_kind_in_force_is_refused(register: Register):
    series = register.write('series', _series('Tokenizer')).id
    asked = register.write('decision', _question('Grammar')).id
    register.write('correction', _corrects('PARSE-D1'))
    for name in (series, asked, '20261220T141530482Z-decision-3f9a1c2e'):
        assert 'not in the state' in register.refused('answer', _chosen(name))
    assert 'not in the state' in register.refused('decision', _question('Cache', asked))


def test_a_question_does_not_block_two_series_that_hold_one_code(register: Register):
    first, second = _two(register, 'series')
    message = register.refused('decision', _question('Grammar', first, second))
    assert '`PARSE-S1`' in message
    asked = register.write('decision', _question('Grammar', first)).id
    entry = _question('Grammar', 'PARSE-S1', second)
    assert '`PARSE-S1`' in register.refused('correction', _corrects('PARSE-D1', entry=entry))
    entry = _question('Grammar', 'PARSE-S1', first)
    register.write('correction', _corrects('PARSE-D1', entry=entry))
    assert _questions(register.state())[asked].blocks == ('PARSE-S1',)


def test_an_entry_that_repeats_a_code_moves_nothing(register: Register):
    first = register.write('series', _series('Tokenizer')).id
    asked = register.write('decision', _question('Grammar', 'PARSE-S1')).id
    answer = register.write('answer', _chosen('PARSE-D1')).id
    active = register.write('state', _state('PARSE-S1')).id
    register.put('series', code='PARSE-S1', **_series('Emitter'))
    register.put('decision', code='PARSE-D1', **_question('Cache'))
    waiting = register.write('decision', _question('Name', first)).id

    steps = [
        (answer, _chosen('PARSE-D1', 'b'), {'PARSE-D1': asked}),
        (active, _state('PARSE-S1', 'done'), {'PARSE-S1': first}),
        (waiting, _question('Name', 'PARSE-S1', risk='Two names.'), {'PARSE-S1': first}),
    ]
    for replaces, entry, meant in steps:
        assert register.write('correction', _corrects(replaces, entry=entry)).entry == {
            **register.entry(_newest(register)),
            'refers_to': meant,
        }

    state = register.state()
    questions = _questions(state)
    assert [item.option_text for item in questions[asked].answers] == ['The second of Grammar.']
    assert [item.state for item in state.series if item.id == first] == ['done']
    assert questions[waiting].blocks == ('PARSE-S1',)


def _newest(register: Register) -> str:
    return max(path.stem for path in (register.folder / 'entries').iterdir())


def test_an_answer_moves_to_the_other_question_of_its_code_and_back(register: Register):
    first, second = _two(register, 'decision')
    answer = register.write('answer', _chosen(first)).id

    for step, (named, meant, text) in enumerate(
        (
            (second, second, 'The first of Cache.'),
            ('PARSE-D1', second, 'The first of Cache.'),
            (first, first, 'The first of Grammar.'),
        ),
        start=1,
    ):
        correction = register.write('correction', _corrects(answer, entry=_chosen(named))).entry
        assert correction['entry']['decision'] == 'PARSE-D1'
        assert correction['entry']['option_text'] == text
        assert correction['refers_to'] == {'PARSE-D1': meant}
        questions = _questions(register.state())
        assert [item.id for item in questions[meant].answers] == [answer]
        assert len(questions[meant].answers[0].corrected_by) == step
        assert questions[first if meant == second else second].answers == ()


def test_an_answer_moves_to_another_question_and_back_to_the_text_he_answered(register: Register):
    asked = register.write('decision', _question('Grammar')).id
    register.write('decision', _question('Cache'))
    answer = register.write('answer', _chosen('PARSE-D1')).id
    register.write('answer', {'decision': 'PARSE-D1', 'outcome': 'returned', 'words': 'Which?'})
    register.write('correction', _corrects('PARSE-D1', entry=_question('Rule')))
    register.write('correction', _corrects(answer, entry=_chosen('PARSE-D2')))
    register.put('decision', code='PARSE-D1', **_question('Emitter'))

    assert '`PARSE-D1`' in register.refused(
        'correction', _corrects(answer, entry=_chosen('PARSE-D1'))
    )
    back = register.write('correction', _corrects(answer, entry=_chosen(asked)))

    assert back.option_text == 'The first of Grammar.'
    assert _questions(register.state())[asked].answers[0].id == answer


def test_a_repeated_state_is_judged_by_the_series_meant(register: Register):
    first, second = _two(register, 'series')
    register.write('state', _state(first))

    assert 'is already `active`' in register.refused('state', _state(first))
    assert 'is already `planned`' in register.refused('state', _state(second, 'planned'))
    register.write('state', _state(second))

    assert [item.state for item in register.state().series] == ['active', 'active']


def test_a_code_that_only_the_entry_of_a_correction_names_is_not_given_again(register: Register):
    register.write('decision', _question('Grammar'))
    moved_to = register.write('decision', _question('Cache')).id
    answer = register.write('answer', _chosen('PARSE-D1')).id
    register.write('correction', _corrects(answer, entry=_chosen('PARSE-D2')))
    register.path(moved_to).unlink()
    (register.folder / 'codes' / 'PARSE-D2').unlink()

    assert register.write('decision', _question('Name')).code == 'PARSE-D3'


# What the reader makes of it


def _strip(register: Register) -> None:
    """Take every `refers_to` out of the folder."""
    for path in (register.folder / 'entries').iterdir():
        entry = json.loads(path.read_text(encoding='utf-8'))
        entry.pop('refers_to', None)
        path.write_text(json.dumps(entry), encoding='utf-8')


@pytest.mark.parametrize('fixture', ['parser', 'rewrite'])
def test_a_program_folds_to_one_state_with_the_ids_and_without(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fixture: str
):
    source = FIXTURES / fixture / 'PARSE'
    rebuilt = Register(tmp_path / 'register')
    named = 0
    for path in sorted((source / 'entries').iterdir()):
        entry = json.loads(path.read_text(encoding='utf-8'))
        given = {**KINDS[entry['kind']], **COMMON_FIELDS}
        fields = {name: entry[name] for name in entry if not given[name].given}
        if 'entry' in fields:
            fields['entry'] = {k: v for k, v in fields['entry'].items() if k != 'option_text'}
        written = written_at(entry['id'])
        assert written
        digits = entry['id'][-8:]
        monkeypatch.setattr(secrets, 'token_hex', lambda _size, digits=digits: digits)
        made = write_entry(rebuilt.root, 'PARSE', entry['kind'], fields, clock=written)
        assert made.entry == {**entry, **{k: v for k, v in made.entry.items() if k == 'refers_to'}}
        named += 'refers_to' in made.entry
    assert named >= 6

    state = rebuilt.state()

    assert state == fold(source, LATE)
    _strip(rebuilt)
    assert rebuilt.state() == state


def test_a_line_means_its_entry_and_a_code_without_one_the_first_that_holds_it(register: Register):
    series = _two(register, 'series')
    asked = _two(register, 'decision')
    chosen = {**_chosen('PARSE-D1'), 'option_text': 'As it was.'}
    second = register.put('answer', **chosen, refers_to={'PARSE-D1': asked[1]})
    first = register.put('answer', **chosen)
    active = register.put('state', **_state('PARSE-S1'), refers_to={'PARSE-S1': series[1]})
    other = register.put('series', code='PARSE-S2', **_series('Printer'))
    blocks = _question('Name', 'PARSE-S1', 'PARSE-S2')
    third = register.put('decision', code='PARSE-D2', **blocks, refers_to={'PARSE-S1': series[1]})
    register.put('correction', **_corrects('PARSE-D1'), refers_to={'PARSE-D1': asked[0]})

    state = register.state()

    questions = _questions(state)
    assert asked[0] not in questions
    assert [item.id for item in questions[asked[1]].answers] == [second]
    assert questions[third].blocked == (series[1], other)
    assert [[entry.id for entry in item.states] for item in state.series] == [[], [active], []]
    assert register.problems() == [
        (CODE_HELD_TWICE, 'PARSE-S1'),
        (NAMES_NOTHING, f'entries/{first}.json'),
    ]


def test_a_line_to_what_is_not_there_names_nothing_although_another_holds_the_code(
    register: Register,
):
    first, voided = _two(register, 'decision')
    register.write('correction', _corrects(voided))
    lost = register.put('decision', code='PARSE-D1', **_question('Emitter'))
    register.path(lost).write_bytes(b'{')
    series = register.write('series', _series('Tokenizer')).id
    later = '20990101T000000000Z-decision-00000001'
    chosen = {**_chosen('PARSE-D1'), 'option_text': 'As it was.'}

    answers = [
        register.put('answer', **chosen, refers_to={'PARSE-D1': meant})
        for meant in (voided, lost, series, later, '20261220T141530482Z-decision-3f9a1c2e')
    ]
    voids = [
        register.put('correction', **_corrects('PARSE-D1'), refers_to={'PARSE-D1': meant})
        for meant in (voided, later)
    ]
    register.save(
        {
            'id': later,
            'kind': 'decision',
            'program': 'PARSE',
            'by': 'by hand',
            'code': 'PARSE-D1',
            **_question('Name'),
        }
    )

    assert [(item.id, item.answers) for item in register.state().decisions] == [
        (first, ()),
        (later, ()),
    ]
    assert register.problems() == [
        (NOT_JSON, f'entries/{lost}.json'),
        (CODE_HELD_TWICE, 'PARSE-D1'),
        *((NAMES_NOTHING, f'entries/{name}.json') for name in sorted([*answers, *voids])),
    ]


@pytest.mark.parametrize(
    ('refers_to', 'said'),
    [
        ('PARSE-D1', 'must be an object'),
        ({}, 'is empty'),
        ({'PARSE-D1': 7}, 'is no id of an entry'),
        ({'PARSE-D1': 'PARSE-D1'}, 'is no id of an entry'),
        ({'PARSE-D1': '20261399T141530482Z-decision-3f9a1c2e'}, 'is no id of an entry'),
        ({'PARSE-D2': '20261220T141530482Z-decision-3f9a1c2e'}, 'which the entry does not name'),
    ],
)
def test_a_malformed_line_leaves_the_file_out(register: Register, refers_to: object, said: str):
    register.write('decision', _question('Grammar'))
    chosen = {**_chosen('PARSE-D1'), 'option_text': 'As it was.'}
    answer = register.put('answer', **chosen, refers_to=refers_to)

    (problem,) = register.state().problems

    assert (problem.kind, problem.where) == (BAD_FIELD, f'entries/{answer}.json')
    assert said in problem.detail


# When the file of the entry meant is damaged or gone


def _settled_question(register: Register) -> tuple[str, str]:
    """A question that blocks a series and was answered; the ids of the series and of it."""
    series = register.write('series', _series('Tokenizer')).id
    asked = register.write('decision', _question('Grammar', 'PARSE-S1')).id
    register.write('answer', _chosen('PARSE-D1'))
    return series, asked


def test_the_void_of_a_code_whose_file_is_gone_clears_the_settled_question(register: Register):
    series, asked = _settled_question(register)
    register.path(series).unlink()
    assert register.problems() == [
        (NAMES_NOTHING, f'entries/{asked}.json'),
        (CODE_WITHOUT_ENTRY, 'PARSE-S1'),
    ]

    register.write('correction', _corrects('PARSE-S1'))

    assert register.problems() == []
    assert _questions(register.state())[asked].standing == 'answered'
    assert [item.code for item in register.state().voided] == ['PARSE-S1']


@pytest.mark.parametrize('by', ['id', 'file name'])
def test_a_void_of_a_file_that_hides_its_code_counts_for_what_means_it(register: Register, by: str):
    series, asked = _settled_question(register)
    second = register.put('series', code='PARSE-S1', **_series('Emitter'))
    path = register.path(series)
    if by == 'file name':
        path = path.rename(path.with_name(f'{series} (1).json'))
    path.write_bytes(b'{')
    assert (NAMES_NOTHING, f'entries/{asked}.json') in register.problems()

    register.write('correction', _corrects(path.stem))

    assert register.problems() == []
    assert [item.id for item in register.state().series] == [second]


@pytest.mark.parametrize('beside', [False, True], ids=['alone', 'beside another holder'])
@pytest.mark.parametrize('kind', ['decision', 'term'])
def test_a_void_by_code_stays_in_effect_when_the_file_is_gone(
    register: Register, kind: str, beside: bool
):
    fields = {'decision': _question('Grammar'), 'term': {'name': 'A rule', 'where': 'docs/g.md'}}
    code = 'PARSE-D1' if kind == 'decision' else 'G-14'
    label = {'code': code} if kind == 'term' else {}
    lost = register.write(kind, {**fields[kind], **label}).id
    register.path(lost).write_bytes(register.path(lost).read_bytes()[:-1] + b',')
    if kind == 'term':
        # A term shows its label only while the file is a JSON object.
        entry = {'id': lost, 'kind': 'term', 'program': 'PARSE', 'by': '', **fields[kind], **label}
        register.save(entry)
    void = register.write('correction', _corrects(code)).entry
    assert void['refers_to'] == {code: lost}
    if beside:
        register.put(kind, **{**fields[kind], 'name': 'Another', 'code': code})

    register.path(lost).unlink()

    state = register.state()
    assert state.problems == []
    assert [item.id for item in state.corrections] == [void['id']]
    held = [item.name for item in (*state.decisions, *state.terms)]
    assert held == (['Another'] if beside else [])
    assert [item.code for item in state.voided] == ([] if beside else [code])


def test_a_void_by_code_goes_on_meaning_its_entry_when_another_is_put_there(register: Register):
    """A correction undone by a file copied in would bring back what it had voided."""
    lost = register.write('decision', _question('Grammar')).id
    void = register.write('correction', _corrects('PARSE-D1')).id
    after, register.clock = register.clock, BEGIN - timedelta(days=9)
    foreign = register.put('decision', code='PARSE-D1', **_question('Emitter'))
    register.clock = after

    state = register.state()

    assert state.problems == []
    assert [item.id for item in state.decisions] == [foreign]
    (correction,) = state.corrections
    assert (correction.id, correction.target) == (void, lost)


def test_a_file_moved_over_that_of_another_entry_is_listed(register: Register):
    mistake = register.write('decision', _question('Grammar')).id
    register.write('correction', _corrects('PARSE-D1'))
    covered = register.write('decision', _question('Cache')).id
    answer = register.write('answer', _chosen('PARSE-D2')).id

    register.path(mistake).replace(register.path(covered))

    assert register.problems() == [
        (WRONG_PLACE, f'entries/{covered}.json'),
        (NAMES_NOTHING, f'entries/{answer}.json'),
        (CODE_WITHOUT_ENTRY, 'PARSE-D2'),
    ]
    assert len(register.state().corrections) == 1


# Entries of another register in the folder


def _answers_shown(register: Register, section: str = 'every-change') -> list[str]:
    """The lines of the answers in one part of the long form, by the marker of the part."""
    page = StatusPage(register.state(), Rules(), register.clock).long_form()
    part = page.split(f'<!-- keel:section {section} -->', 1)[1].split('<!-- keel:section ', 1)[0]
    return [line for line in part.splitlines() if 'answer' in line and ' \u00b7 ' in line]


def test_what_is_copied_in_changes_nothing_of_the_program(tmp_path: Path):
    register = Register(tmp_path / 'ours')
    foreign = Register(tmp_path / 'theirs', BEGIN - timedelta(days=9))
    ids = {}
    for each, names in ((register, ('Tokenizer', 'Grammar')), (foreign, ('Emitter', 'Cache'))):
        each.write('program', PROGRAM)
        series = each.write('series', _series(names[0])).id
        each.write('state', _state('PARSE-S1', 'active' if each is register else 'done'))
        asked = each.write('decision', _question(names[1], 'PARSE-S1')).id
        each.write('decision', _question(f'{names[1]} two', 'PARSE-S1'))
        each.write('decision', _question(f'{names[1]} three'))
        first = each.write('answer', _chosen('PARSE-D1')).id
        each.write('answer', _chosen('PARSE-D2'))
        again = each.write('answer', _chosen('PARSE-D1', 'b')).id
        returned = {'decision': 'PARSE-D2', 'outcome': 'returned', 'words': 'Which one?'}
        each.write('answer', returned)
        entry = _question(f'{names[1]} new', 'PARSE-S1')
        each.write('correction', _corrects('PARSE-D2', entry=entry))
        each.write('correction', _corrects('PARSE-D3'))
        each.write('correction', _corrects('PARSE', entry=PROGRAM))
        ids[each] = {'series': series, 'asked': asked, 'first': first, 'again': again}
    before, page, changes = register.state(), register.page(), _answers_shown(register)
    (decided,) = _answers_shown(register, 'decided')
    assert before.problems == []

    for path in (foreign.folder / 'entries').iterdir():
        (register.folder / 'entries' / path.name).write_bytes(path.read_bytes())
    other = json.loads(register.path(ids[register]['asked']).read_text(encoding='utf-8'))
    text = json.dumps({**other, 'program': 'LEXER'})
    name = '20261201T000000000Z-decision-0000000a'
    register.path(name).write_text(text, encoding='utf-8')

    after = register.state()
    assert before.program
    assert [(problem.kind, problem.where) for problem in after.problems] == [
        (WRONG_PLACE, f'entries/{name}.json'),
        *((CODE_HELD_TWICE, code) for code in ('PARSE-D1', 'PARSE-D2', 'PARSE-S1')),
        (SECOND_PROGRAM, f'entries/{before.program.id}.json'),
    ]
    marked = {item.id: item for item in (*after.series, *after.decisions) if item.code_held_twice}
    for item in (*before.series, *before.decisions):
        kept = marked[item.id]
        assert kept == type(item)(**{**vars(item), 'code_held_twice': True})
    assert {*before.corrections} <= {*after.corrections}
    shown = _answers_shown(register)
    assert [line for line in shown if 'Grammar' in line] == changes
    # What was decided stands as it was; its line says that the code is now held twice.
    asked = ids[register]['asked']
    mark = f'Grammar (two entries hold this code; this is `{asked}`): answered, (b)'
    assert 'Grammar: answered, (b)' in decided
    assert [line for line in _answers_shown(register, 'decided') if 'Grammar' in line] == [
        decided.replace('Grammar: answered, (b)', mark)
    ]
    assert [sum('answer changed to' in line for line in each) for each in (changes, shown)] == [
        1,
        2,
    ]
    waiting = '1 decision waits for you, 1 blocks work'
    assert waiting in page
    # The question of the other register blocks a series that is done.
    assert '2 decisions wait for you, 1 blocks work' in register.page()
    mine, theirs = ids[register]['series'], ids[foreign]['series']
    question = next(item for item in after.decisions if item.name == 'Grammar new')
    in_full = StatusPage(after, Rules(), register.clock).decision_in_full(question)
    assert mine in in_full
    assert theirs not in in_full


def test_the_page_and_the_legend_follow_the_series_and_the_question_meant(register: Register):
    first, second = _two(register, 'series')
    register.write('state', _state(first, 'done'))
    register.write('state', _state(second))
    blocks = register.write('decision', _question('Name', second)).id
    asked, other = _two_questions(register)
    register.write('answer', _chosen(asked))
    register.write('answer', _chosen(other))
    voided = register.write('answer', _chosen(asked, 'b')).id
    register.write('correction', _corrects(voided))

    page = register.page()

    assert '1 blocks work' in page
    now = page.split('## Now')[1].split('\n## ')[0]
    assert 'Waits on PARSE-D1 \u2014 Name' in now
    assert page.count('answer changed to') == 1
    line = next(line for line in page.splitlines() if 'answer changed to' in line)
    assert 'The second of Rule.' in line and line.endswith('Voided later.')
    legend = legend_of_codes([register.state()], Rules(), register.clock, ['PARSE-D1'], Path())
    assert second in legend.text and first not in legend.text
    assert blocks in legend.text


def _two_questions(register: Register) -> tuple[str, str]:
    first = register.write('decision', _question('Rule')).id
    return first, register.put('decision', code='PARSE-D2', **_question('Emitter'))
