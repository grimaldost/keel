"""An entry of the work register says by id which entries it means.

The tests drive the command line and read the files, the page and the legend. A register is built
through `keel record`, or as files when the rule is about what a folder may already hold.
"""

import os
import time
from pathlib import Path

import pytest

from tests import test_work_status
from tests.test_work_record import (
    ACTIVE,
    GRAMMAR,
    PROGRAM,
    TERM,
    TOKENIZER,
    Register,
    _chosen,
    _decision,
    _under_way,
)
from tests.test_work_register_first_reading import (
    KEEP,
    _damage,
    _label,
    _legend,
    _problems,
    _rewrite,
)
from tests.test_work_status import _Clock, _Disk, _question, _render, _section

# The system clock of the process, set by the test and starting at `NOW`.
clock = test_work_status.clock


@pytest.fixture
def register(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Register:
    made = Register(tmp_path)
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(made.root))
    return made


def _held(register: Register, code: str) -> str:
    """The id of the one entry whose file holds a code as its own."""
    found = [name for name in register.names() if register.read(name).get('code') == code]
    assert len(found) == 1, f'{len(found)} files hold {code}'
    return found[0]


def _facts(page: str) -> str:
    """The page without its problems, its counts and the line that says when it was made."""
    lines = page.split('## Problems')[0].splitlines()
    return '\n'.join(line for line in lines if 'Generated ' not in line and ' problem' not in line)


# What the file holds


def test_an_entry_holds_the_code_and_the_id_of_what_it_names(register: Register) -> None:
    _under_way(register)
    grammar, tokenizer = _held(register, 'PARSE-S1'), _held(register, 'PARSE-S2')
    package = _held(register, 'PARSE-D2')

    state = register.accept('state', {**ACTIVE, 'note': 'Two of five tasks merged.'})
    asked = register.accept(
        'decision', _decision(name='Order', blocks=['PARSE-S2', 'PARSE-S1', 'PARSE-S2'])
    )
    answer = register.accept('answer', _chosen(decision='PARSE-D2'))
    void = register.accept('correction', {'replaces': 'PARSE-D3', 'reason': 'Not a question.'})

    assert (state['series'], state['refers_to']) == ('PARSE-S2', {'PARSE-S2': tokenizer})
    assert asked['blocks'] == ['PARSE-S2', 'PARSE-S1', 'PARSE-S2']
    assert asked['refers_to'] == {'PARSE-S2': tokenizer, 'PARSE-S1': grammar}
    assert (answer['decision'], answer['refers_to']) == ('PARSE-D2', {'PARSE-D2': package})
    assert (void['replaces'], void['refers_to']) == ('PARSE-D3', {'PARSE-D3': asked['id']})


def test_the_prefix_and_the_label_of_a_term_are_stored_by_id_too(register: Register) -> None:
    _under_way(register)
    opened, term = register.names()[0], _held(register, TERM['code'])

    renamed = register.accept(
        'correction',
        {'replaces': 'PARSE', 'reason': 'A new name.', 'entry': {**PROGRAM, 'name': 'Parser'}},
    )
    void = register.accept('correction', {'replaces': TERM['code'], 'reason': 'Not used.'})

    assert renamed['refers_to'] == {'PARSE': opened}
    assert void['refers_to'] == {TERM['code']: term}


def test_a_correction_holds_the_ids_of_what_its_entry_names(register: Register) -> None:
    _under_way(register)
    grammar, package = _held(register, 'PARSE-S1'), _held(register, 'PARSE-D2')
    states = [name for name in register.names() if '-state-' in name]
    answers = [name for name in register.names() if '-answer-' in name]

    question = register.accept(
        'correction',
        {
            'replaces': 'PARSE-D2',
            'reason': 'It stops a series.',
            'entry': _decision(name='Name of the package', blocks=['PARSE-S1']),
        },
    )
    state = register.accept(
        'correction',
        {'replaces': states[0], 'reason': 'Wrong one.', 'entry': {**ACTIVE, 'series': 'PARSE-S1'}},
    )
    answer = register.accept(
        'correction',
        {
            'replaces': answers[0],
            'reason': 'It was the other question.',
            'entry': _chosen(decision='PARSE-D2'),
        },
    )

    assert question['refers_to'] == {'PARSE-D2': package, 'PARSE-S1': grammar}
    assert state['refers_to'] == {'PARSE-S1': grammar}
    assert answer['refers_to'] == {'PARSE-D2': package}
    assert 'refers_to' not in answer['entry']


def test_the_input_may_give_the_id_itself(register: Register) -> None:
    _under_way(register)
    tokenizer, package = _held(register, 'PARSE-S2'), _held(register, 'PARSE-D2')

    state = register.accept('state', {**ACTIVE, 'series': tokenizer, 'note': 'One more merged.'})
    answer = register.accept('answer', _chosen(decision=package))

    assert (state['series'], state['refers_to']) == ('PARSE-S2', {'PARSE-S2': tokenizer})
    assert (answer['decision'], answer['refers_to']) == ('PARSE-D2', {'PARSE-D2': package})
    assert answer['option_text']
    page = _render(register.root)
    assert '## Problems' not in page
    assert 'PARSE-D2 — Name of the package: answered' in page


def test_a_code_with_no_entry_and_a_file_that_shows_no_id_stay_as_given(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    (disk.codes / 'PARSE-D1').touch()
    (disk.entries / 'notes.json').write_bytes(b'{')
    clock.set('2030-01-01T00:00')

    code = register.accept('correction', {'replaces': 'PARSE-D1', 'reason': 'It was stopped.'})
    file = register.accept('correction', {'replaces': 'notes', 'reason': 'Not an entry.'})

    assert code['replaces'] == 'PARSE-D1'
    assert file['replaces'] == 'notes'
    assert 'refers_to' not in {**code, **file}
    assert '## Problems' not in _render(register.root)


def test_a_damaged_entry_voided_by_its_code_is_named_by_its_id(register: Register) -> None:
    _under_way(register)
    package = _held(register, 'PARSE-D2')
    path = register.entries / f'{package}.json'
    path.write_bytes(path.read_bytes()[:-30])

    void = register.accept('correction', {'replaces': 'PARSE-D2', 'reason': 'It is damaged.'})

    assert void['refers_to'] == {'PARSE-D2': package}
    assert '## Problems' not in _render(register.root)
    path.unlink()
    assert '## Problems' not in _render(register.root)
    assert 'It is damaged.' in _legend('PARSE-D2')


# What is refused


@pytest.fixture
def twice(register: Register, clock: _Clock) -> dict[str, list[str]]:
    """Two series under PARSE-S1 and two questions under PARSE-D1, with the ids of each."""
    disk = _Disk(register.root)
    disk.series('2026-12-10T09:00', 'Grammar file')
    disk.decision('2026-12-10T10:00', 'Place of the cache')
    first_answer = disk.answer('2026-12-10T11:00', 'PARSE-D1', 'returned', words='What is it for?')
    series = {'code': 'PARSE-S1', 'name': 'Linter', 'summary': 'a second one.'}
    disk.add('series', '2026-12-11T09:00', **series)
    disk.add('decision', '2026-12-11T10:00', code='PARSE-D1', name='Linter rules', **_question())
    return {
        'S': sorted(disk.stems('series')),
        'D': sorted(disk.stems('decision')),
        'A': [first_answer],
    }


def _naming(kind: str, series: str, decision: str, answer: str) -> tuple[str, dict]:
    """An input of each sort that names a series or a decision."""
    if kind == 'state':
        return 'state', {**ACTIVE, 'series': series}
    if kind == 'answer':
        return 'answer', _chosen(decision=decision)
    if kind == 'blocks':
        return 'decision', _decision(name='A new question', blocks=[series])
    if kind == 'void':
        return 'correction', {'replaces': series, 'reason': 'Recorded twice.'}
    entry = _decision(name='Linter rules', blocks=[series])
    return 'correction', {'replaces': decision, 'reason': 'It stops a series.', 'entry': entry}


@pytest.mark.parametrize('kind', ['state', 'answer', 'blocks', 'void', 'rewrite'])
def test_a_code_that_two_entries_hold_is_refused_and_either_id_is_taken(
    register: Register, twice: dict[str, list[str]], kind: str
) -> None:
    second = twice['S'][1], twice['D'][1]
    by_code = ('PARSE-S1', second[1] if kind == 'rewrite' else 'PARSE-D1')

    message = register.refuse(*_naming(kind, *by_code, twice['A'][0]))
    entry = register.accept(*_naming(kind, *second, twice['A'][0]))

    assert 'two entries hold' in message
    assert ' id' in message.split('Fix:', 1)[1]
    meant = {'PARSE-S1': second[0], 'PARSE-D1': second[1]}
    given = {} if kind == 'void' else entry['refers_to']
    assert all(meant[code] == name for code, name in given.items())
    assert given or kind == 'void'
    assert all(name in message for name in twice['D' if kind == 'answer' else 'S'])


def test_a_code_the_corrected_entry_already_names_stands_for_the_same_entry(
    register: Register, twice: dict[str, list[str]]
) -> None:
    fields = {'decision': 'PARSE-D1', 'outcome': 'returned', 'words': 'What is the cache for?'}

    entry = register.accept(
        'correction', {'replaces': twice['A'][0], 'reason': 'His whole words.', 'entry': fields}
    )

    assert entry['refers_to'] == {'PARSE-D1': twice['D'][0]}


@pytest.mark.parametrize(
    ('kind', 'field', 'letter'),
    [('answer', 'decision', 'S1'), ('state', 'series', 'D2'), ('decision', 'blocks', 'D2')],
)
def test_the_id_of_an_entry_of_another_kind_names_nothing(
    register: Register, kind: str, field: str, letter: str
) -> None:
    _under_way(register)
    wrong = _held(register, f'PARSE-{letter}')
    fields = {'answer': _chosen(), 'state': ACTIVE, 'decision': _decision(name='New')}[kind]

    message = register.refuse(kind, {**fields, field: [wrong] if field == 'blocks' else wrong})

    assert f'PARSE-{letter}' in message or wrong in message


def test_the_input_does_not_hold_what_the_command_gives(register: Register) -> None:
    _under_way(register)
    package = _held(register, 'PARSE-D2')

    message = register.refuse(
        'answer', {**_chosen(decision='PARSE-D2'), 'refers_to': {'PARSE-D2': package}}
    )

    assert 'refers_to' in message


def test_an_answer_takes_the_option_text_of_the_question_its_id_names(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    disk.decision('2026-12-10T10:00', 'Place of the cache')
    options = [{'label': 'a', 'text': 'Tabs.'}, {'label': 'b', 'text': 'Spaces.'}]
    second = disk.add(
        'decision',
        '2026-12-11T10:00',
        code='PARSE-D1',
        name='Linter rules',
        **_question(options=options),
    )

    entry = register.accept('answer', _chosen(decision=second))

    assert entry['option_text'] == 'Tabs.'
    page = _render(register.root)
    assert 'Linter rules' not in '\n'.join(_section(page, '## Waiting for you'))
    assert 'Place of the cache' in '\n'.join(_section(page, '## Waiting for you'))


# What is put in the folder later changes nothing


def _another_register(tmp_path: Path) -> _Disk:
    """A register with the same prefix and the same codes, all of it older."""
    other = _Disk(tmp_path / 'other', name='Another program', opened='2025-01-02T09:00')
    other.series('2025-01-03T09:00', 'Another grammar')
    other.series('2025-01-03T10:00', 'Another tokenizer')
    other.decision('2025-01-04T09:00', 'Another question')
    other.decision('2025-01-04T10:00', 'Another package')
    other.add('term', '2025-01-05T09:00', code=TERM['code'], name='Another', where='docs/a.md')
    return other


def test_entries_of_an_older_register_with_the_same_codes_move_no_fact(
    register: Register, tmp_path: Path
) -> None:
    _under_way(register)
    register.accept('decision', _decision(name='Order', blocks=['PARSE-S1', 'PARSE-S2']))
    opened = register.names()[0]
    register.accept('answer', _chosen(decision='PARSE-D2', option='b', words='Prefiro b.'))
    register.accept(
        'correction',
        {'replaces': 'PARSE-S1', 'reason': 'Clearer.', 'entry': {**GRAMMAR, 'name': 'Grammar'}},
    )
    register.accept(
        'correction',
        {'replaces': TERM['code'], 'reason': 'Clearer.', 'entry': TERM | {'name': 'R'}},
    )
    mine = {name: register.read(name) for name in register.names()}
    before = _legend('PARSE-D2')
    other = _another_register(tmp_path)

    copied = sorted(other.entries.glob('*.json'))
    for path in copied:
        (register.entries / path.name).write_bytes(path.read_bytes())

    page = _render(register.root)
    # Every fact of the program is where it was: none of its files is listed but the first, since
    # the earliest `program` entry is the one that stands.
    assert set(_problems(page)) & set(mine) <= {opened}
    assert {'PARSE-S1', 'PARSE-S2', 'PARSE-D1', 'PARSE-D2'} <= set(_problems(page))
    assert '1 blocks work' in page
    answered = [line for line in _section(page, '## Changed since') if 'answered' in line]
    assert len([line for line in answered if 'Name of the package' in line]) == 1
    assert 'answer changed' not in page
    # Following what is printed for the copied files, each is voided by its id.
    for name in sorted((path.stem for path in copied), reverse=True):
        register.accept('correction', {'replaces': name, 'reason': 'Of another register.'})
    assert '## Problems' not in _render(register.root)
    assert _legend('PARSE-D2').splitlines()[:4] == before.splitlines()[:4]
    assert 'Prefiro b.' in _legend('PARSE-D2')
    after = _render(register.root)
    assert 'PARSE-S2 — Tokenizer' in '\n'.join(_section(after, '## Now'))
    assert 'Blocks PARSE-S1 — Grammar, PARSE-S2 — Tokenizer.' in after


@pytest.mark.parametrize('replaces', ['PARSE', 'G-14'])
def test_a_file_of_another_program_undoes_no_correction(
    register: Register, tmp_path: Path, replaces: str
) -> None:
    _under_way(register)
    entry = {**PROGRAM, 'name': 'Clear'} if replaces == 'PARSE' else {**TERM, 'name': 'Clear'}
    mine = register.accept(
        'correction', {'replaces': replaces, 'reason': 'Clearer.', 'entry': entry}
    )
    other = _Disk(tmp_path / 'other', prefix='CACHE', opened='2025-01-02T09:00')
    other.add('term', '2025-01-05T09:00', code='G-14', name='Another', where='docs/a.md')

    for path in other.entries.glob('*.json'):
        (register.entries / path.name).write_bytes(path.read_bytes())

    assert mine['id'] not in _problems(_render(register.root))
    assert 'Clear' in _legend(replaces)


def test_a_settled_question_is_cleared_when_the_file_of_its_series_is_gone(
    register: Register,
) -> None:
    _under_way(register)
    register.accept('decision', _decision(name='Order', blocks=['PARSE-S1']))
    register.accept('answer', _chosen(decision='PARSE-D3'))
    (register.entries / f'{_held(register, "PARSE-S1")}.json').unlink()
    old = time.time() - 3600
    os.utime(register.program / 'codes' / 'PARSE-S1', (old, old))
    assert 'PARSE-S1' in _problems(_render(register.root))

    register.accept('correction', {'replaces': 'PARSE-S1', 'reason': 'Its file is lost.'})

    assert '## Problems' not in _render(register.root)
    assert 'PARSE-S3' == register.accept('series', GRAMMAR)['code']


def test_an_entry_voided_by_its_file_is_voided_for_what_means_it_by_id(
    register: Register, twice: dict[str, list[str]]
) -> None:
    first, second = twice['S']
    asked = register.accept('decision', _decision(name='Order', blocks=[first]))
    register.accept('answer', _chosen(decision=asked['code']))
    (register.entries / f'{first}.json').write_bytes(b'{')

    register.accept('correction', {'replaces': first, 'reason': 'It is damaged.'})

    assert not {asked['id'], first, second} & set(_problems(_render(register.root)))


def test_an_answer_whose_question_is_damaged_says_the_code_and_comes_back_with_it(
    register: Register,
) -> None:
    _under_way(register)
    format_ = _held(register, 'PARSE-D1')
    facts = _facts(_render(register.root))
    answer = next(name for name in register.names() if '-answer-' in name)

    whole = _damage(register, format_)

    listed = _problems(_render(register.root))
    assert {format_, answer} <= set(listed)
    line = next(line for line in _render(register.root).splitlines() if answer in line)
    assert format_ in line or 'PARSE-D1' in line or 'names' in line
    (register.entries / f'{format_}.json').write_bytes(whole)
    assert _facts(_render(register.root)) == facts


# What is printed


def test_no_id_stands_in_the_place_of_a_code(register: Register) -> None:
    _under_way(register)
    register.accept('decision', _decision(name='Order', blocks=['PARSE-S1']))
    register.accept('state', {**ACTIVE, 'note': 'One more.'})
    register.accept('answer', _chosen(decision='PARSE-D2'))
    register.accept('correction', _rewrite('PARSE-D3'))

    page = _render(register.root)

    assert not [name for name in register.names() if name in page]
    assert 'PARSE-S2 — Tokenizer: active' in page


def test_a_program_whose_files_name_codes_reads_as_before(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    disk.series('2026-12-19T09:00', 'Tokenizer')
    disk.state('2026-12-19T10:00', 'PARSE-S1', 'active')
    disk.decision('2026-12-20T09:00', 'Place of the cache', blocks=['PARSE-S1'])
    disk.answer('2026-12-21T09:00', 'PARSE-D1', 'chosen', **KEEP)
    disk.add(
        'correction', '2026-12-21T10:00', replaces='PARSE-S1', reason='Clearer.', entry=TOKENIZER
    )

    page = _render(register.root)

    assert '## Problems' not in page
    assert 'PARSE-D1 — Place of the cache: answered, (a) Keep it beside the source.' in page
    assert 'PARSE-S1 — Tokenizer' in page


# A file another program wrote


def test_the_id_of_an_entry_with_another_code_names_nothing(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    first = disk.decision('2026-12-20T09:00', 'Place of the cache')
    second = disk.decision('2026-12-20T10:00', 'Name of the package')
    series = disk.series('2026-12-20T11:00', 'Tokenizer')
    ids = {code: _held(register, code) for code in (first, second, series)}
    answer = disk.answer(
        '2026-12-21T09:00', first, 'chosen', refers_to={first: ids[second]}, **KEEP
    )
    voids = [
        disk.add(
            'correction',
            f'2026-12-21T1{number}:00',
            replaces=code,
            reason='Not needed.',
            refers_to={code: ids[held]},
        )
        for number, (code, held) in enumerate(((first, second), ('PARSE', series)))
    ]

    page = _render(register.root)

    assert set(_problems(page)) == {answer, *voids}
    waiting = '\n'.join(_section(page, '## Waiting for you'))
    assert f'{first} — Place of the cache' in waiting
    assert f'{second} — Name of the package' in waiting
    assert 'voided' not in _legend(series)


def test_the_id_of_a_damaged_entry_with_another_code_hides_nothing(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    first = disk.decision('2026-12-20T09:00', 'Place of the cache')
    second = disk.decision('2026-12-20T10:00', 'Name of the package')
    meant = _held(register, second)
    fields = {'replaces': first, 'reason': 'Not needed.', 'refers_to': {first: meant}}
    void = disk.add('correction', '2026-12-21T09:00', **fields)
    path = register.entries / f'{meant}.json'
    path.write_bytes(path.read_bytes().replace(b'"Name of the package"', b'""'))

    assert set(_problems(_render(register.root))) == {void, meant}


@pytest.mark.parametrize('place', ['option', 'entry of a correction', 'a code it names'])
def test_an_unknown_field_is_said_to_come_from_a_newer_keel(
    register: Register, clock: _Clock, place: str
) -> None:
    disk = _Disk(register.root)
    option = {'label': 'a', 'text': 'Keep it beside the source.', 'cost': 'none'}
    asked = _question(options=[option, {'label': 'b', 'text': 'Move it.'}])
    if place == 'option':
        listed = disk.add(
            'decision', '2026-12-20T09:00', code='PARSE-D1', name='Place of the cache', **asked
        )
    else:
        code = disk.decision('2026-12-20T09:00', 'Place of the cache')
        listed = disk.add(
            'correction',
            '2026-12-21T09:00',
            replaces=code,
            reason='Clearer.',
            entry={'name': 'Place of the cache', **asked},
        )
    if place == 'a code it names':
        series = disk.series('2026-12-20T10:00', 'Tokenizer')
        listed = disk.add(
            'correction',
            '2026-12-21T10:00',
            replaces=code,
            reason='Clearer.',
            entry={'name': 'Place of the cache', **_question(), 'follows': series},
            refers_to={code: _held(register, code), series: _held(register, series)},
        )

    repair = _problems(_render(register.root))[listed]

    assert repair.startswith('a newer keel, which may have written it; or ')


@pytest.mark.parametrize('kind', ['decision', 'program', 'answer'])
def test_nothing_is_voided_for_a_file_of_a_newer_keel(
    register: Register, clock: _Clock, kind: str
) -> None:
    disk = _Disk(register.root)
    code = disk.decision('2026-12-20T09:00', 'Place of the cache')
    disk.answer('2026-12-21T09:00', code, 'chosen', **KEEP)
    before = _facts(_render(register.root))
    # What a later keel adds to one entry leaves out what names it, or what it had settled.
    (stem,) = disk.stems(kind)
    path = register.entries / f'{stem}.json'
    whole = path.read_bytes()
    path.write_bytes(whole.replace(b'"by": "zed"', b'"by": "zed", "seen_by": "yan"'))

    listed = _problems(_render(register.root))

    assert listed.pop(stem).startswith('a newer keel, which may have written it; or ')
    if kind == 'program':
        repair = listed.pop('PARSE')
        assert repair.startswith('a newer keel, which may have written its first file; or ')
    assert set(listed.values()) <= {_label('repair_after_newer_keel')}
    assert bool(listed) == (kind == 'decision')
    path.write_bytes(whole)
    assert _facts(_render(register.root)) == before


def test_a_question_that_blocks_two_series_with_one_code_is_told_why_not(
    register: Register, clock: _Clock
) -> None:
    disk = _Disk(register.root)
    ids = [
        disk.add('series', f'2026-12-20T1{n}:00', code='PARSE-S1', name=name, summary='A part.')
        for n, name in enumerate(('Grammar', 'Tokenizer'))
    ]

    message = register.refuse('decision', _decision(blocks=ids))

    assert 'only one of them until' in message
