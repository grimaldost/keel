"""The page of a program says what the owner decided, and what each of its codes and terms is."""

import re
from pathlib import Path

import pytest

from tests import test_work_status
from tests.test_work_status import (
    _changes,
    _Clock,
    _default_labels,
    _disguise,
    _Disk,
    _keel,
    _large_register,
    _ok,
    _render,
    _rules,
    _section,
)

# The system clock of the process, set by the test and starting at `NOW`, and an empty register.
clock = test_work_status.clock
root = test_work_status.root

DECIDED = '## What you decided'
CODES = '## Codes and terms'
ALL = '`keel status PARSE --all`.'


def _choice(option: str, words: str = 'Go on.', **fields: str) -> dict[str, str]:
    text = {'a': 'One file.', 'b': 'Many files.'}.get(option)
    return {'option': option, **({'option_text': text} if text else {}), 'words': words, **fields}


def _part(page: str, heading: str) -> list[str]:
    """The lines of a part that are not blank; none when the page does not have it."""
    if heading not in page.splitlines():
        return []
    return [line for line in _section(page, heading) if line]


def _items(lines: list[str]) -> list[str]:
    return [line for line in lines if line.startswith('- ')]


def _long_form() -> str:
    return _ok(_keel('status', 'PARSE', '--all')).stdout


# What you decided


def test_an_answer_is_listed_with_its_day_its_text_and_the_words_of_the_owner(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    code = disk.decision('2026-12-01T09:00', 'Place of the cache')
    disk.answer('2026-12-02T09:00', code, 'chosen', **_choice('a', 'One file is enough.'))

    page = _render(root)

    assert _part(page, DECIDED) == [
        f'- 2026-12-02 · {code} — Place of the cache: answered, (a) One file.',
        '  - Your words: One file is enough.',
    ]
    # The window of the changes is over, so nothing else on the page says it.
    assert _changes(page) == []


def test_a_changed_answer_is_listed_once_as_it_stands(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    code = disk.decision('2026-12-01T09:00', 'Place of the cache')
    disk.answer('2026-12-02T09:00', code, 'chosen', **_choice('a'))
    disk.answer('2026-12-04T09:00', code, 'chosen', **_choice('b', 'Many, after all.'))

    assert _part(_render(root), DECIDED) == [
        f'- 2026-12-04 · {code} — Place of the cache: answered, (b) Many files.',
        '  - Your words: Many, after all.',
    ]


def test_an_answer_with_none_of_the_options_shows_its_text(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    code = disk.decision('2026-12-01T09:00', 'Place of the cache')
    own = _choice('other', 'No cache.', text='The cache goes away.')
    disk.answer('2026-12-02T09:00', code, 'chosen', **own)

    (line,) = _items(_part(_render(root), DECIDED))
    assert line.endswith(': answered, with none of the options: The cache goes away.')


def test_only_what_the_owner_decided_and_still_stands_is_listed(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    codes = [disk.decision(f'2026-12-01T0{n}:00', f'Question {n}') for n in range(5)]
    _, returned, withdrawn, voided, reopened = codes
    disk.answer('2026-12-02T09:00', returned, 'returned', words='What is it for?')
    disk.answer('2026-12-02T10:00', withdrawn, 'chosen', **_choice('a'))
    disk.answer('2026-12-03T10:00', withdrawn, 'withdrawn', reason='The folder is gone.')
    disk.answer('2026-12-02T11:00', reopened, 'chosen', **_choice('a'))
    disk.answer('2026-12-03T11:00', reopened, 'returned', words='I read it wrong.')
    disk.add('correction', '2026-12-02T12:00', replaces=voided, reason='Asked by mistake.')

    page = _render(root)

    assert DECIDED not in page
    listed = _part(page, CODES)
    assert f'- {withdrawn} — Question 2: withdrawn. The folder is gone.' in listed
    assert voided not in '\n'.join(listed)


LONGER = 'Your words are longer than fits here: `keel legend PARSE-D1`.'


@pytest.mark.parametrize(
    ('words', 'limit', 'line'),
    [
        ('w' * 200, None, f'Your words: {"w" * 200}'),
        ('w' * 200 + '\n', None, f'Your words: {"w" * 200}'),
        ('w' * 201, None, LONGER),
        ('Go on.\n', None, 'Your words: Go on.'),
        ('Go on.\nBut slowly.', None, LONGER),
        ('Go on.\u2028But slowly.', None, LONGER),
        ('Go on.', 6, 'Your words: Go on.'),
        ('Go on.', 5, LONGER),
        ('Go on.', 0, None),
    ],
)
def test_the_words_of_the_owner_are_shown_whole_or_said_to_be_elsewhere(
    root: Path, clock: _Clock, words: str, limit: int | None, line: str | None
) -> None:
    disk = _Disk(root)
    code = disk.decision('2026-12-01T09:00', 'Place of the cache')
    disk.answer('2026-12-02T09:00', code, 'chosen', **_choice('a', words))
    if limit is not None:
        _rules(root, {'words_max_chars': limit})

    item, *nested = _part(_render(root), DECIDED)

    assert item.endswith('answered, (a) One file.')
    assert nested == ([f'  - {line}'] if line else [])


@pytest.mark.parametrize('limit', [200, 0])
def test_the_place_of_the_words_stands_for_them(root: Path, clock: _Clock, limit: int) -> None:
    disk = _Disk(root)
    code = disk.decision('2026-12-01T09:00', 'Place of the cache')
    fields = {'option': 'a', 'option_text': 'One file.', 'words_at': 'docs/answers.md'}
    disk.answer('2026-12-02T09:00', code, 'chosen', **fields)
    _rules(root, {'words_max_chars': limit})

    nested = _part(_render(root), DECIDED)[1:]
    assert nested == (['  - Your words are in docs/answers.md.'] if limit else [])


def test_the_newest_answers_stay_and_the_others_are_counted(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    codes = [disk.decision(f'2026-11-10T{n:02}:00', f'Question {n}') for n in range(1, 13)]
    for number, code in enumerate(codes, start=1):
        disk.answer(f'2026-12-{number:02}T09:00', code, 'chosen', **_choice('a'))
    # Written last, and decided before every other one: the day it happened gives its place.
    late = disk.decision('2026-11-10T00:00', 'Question 0')
    disk.answer('2026-12-24T09:00', late, 'chosen', happened_on='2026-11-11', **_choice('a'))

    lines = _part(_render(root), DECIDED)
    everything = _part(_long_form(), DECIDED)

    assert [line[2:12] for line in _items(lines)] == [
        f'2026-12-{day:02}' for day in range(12, 2, -1)
    ]
    assert lines[-1] == f'3 more that you decided: {ALL}'
    assert len(_items(everything)) == 13
    assert _items(everything)[-1].startswith(f'- 2026-11-11 · {late} ')
    assert ALL not in '\n'.join(everything)


def test_two_answers_of_one_day_are_in_the_order_of_writing(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    codes = [disk.decision(f'2026-12-01T0{n}:00', f'Question {n}') for n in range(3)]
    for hour, code in zip((11, 9, 10), codes, strict=True):
        disk.answer(f'2026-12-02T{hour:02}:00', code, 'chosen', **_choice('a'))

    found = [line.split(' ')[3] for line in _items(_part(_render(root), DECIDED))]
    assert found == [codes[0], codes[2], codes[1]]


# Codes and terms


def test_every_code_and_term_is_listed_with_how_it_stands(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    series = [disk.series(f'2026-11-03T0{n}:00', f'Part {n}') for n in range(1, 6)]
    for code, state in zip(series[1:], ('active', 'waiting', 'done', 'dropped'), strict=True):
        disk.state('2026-11-04T09:00', code, state, note='As planned.')
    asked = [disk.decision(f'2026-11-05T0{n}:00', f'Question {n}') for n in range(1, 6)]
    disk.answer('2026-11-06T09:00', asked[1], 'returned', words='What is it for?')
    disk.answer('2026-11-06T10:00', asked[2], 'chosen', **_choice('b'))
    disk.answer('2026-11-06T11:00', asked[3], 'chosen', **_choice('other', text='No cache.'))
    disk.answer('2026-11-06T12:00', asked[4], 'withdrawn', reason='The folder is gone.')
    disk.add('term', '2026-11-07T10:00', code='G-2', name='A second rule', where='docs/b.md')
    disk.add('term', '2026-11-07T11:00', code='G-1', name='A first rule', where='docs/a.md')

    page = _render(root)

    assert _part(page, CODES) == [
        f'- {series[0]} — Part 1: planned.',
        f'- {series[1]} — Part 2: active.',
        f'- {series[2]} — Part 3: waiting.',
        f'- {series[3]} — Part 4: done.',
        f'- {series[4]} — Part 5: dropped.',
        f'- {asked[0]} — Question 1: open.',
        f'- {asked[1]} — Question 2: returned by you, being rewritten.',
        f'- {asked[2]} — Question 3: answered, (b).',
        f'- {asked[3]} — Question 4: answered, with none of the options.',
        f'- {asked[4]} — Question 5: withdrawn. The folder is gone.',
        '- G-1 — A first rule: Defined in docs/a.md.',
        '- G-2 — A second rule: Defined in docs/b.md.',
    ]
    assert _items(_part(_long_form(), CODES)) == _part(page, CODES)


def test_the_codes_go_by_their_numbers(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    codes = [disk.series(f'2026-11-03T{n:02}:00', f'Part {n}') for n in range(11)]

    found = [line.split(' ')[1] for line in _part(_render(root), CODES)]
    assert found == codes
    assert found[-2:] == ['PARSE-S10', 'PARSE-S11']


def test_what_matters_least_is_left_out_first_and_counted(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    done, planned, dropped, active, waiting, planned_too = (
        disk.series(f'2026-11-03T0{n}:00', f'Part {n}') for n in range(6)
    )
    disk.state('2026-11-04T09:00', done, 'done')
    disk.state('2026-11-04T10:00', dropped, 'dropped', note='Not needed.')
    disk.state('2026-11-04T11:00', active, 'active')
    disk.state('2026-11-04T12:00', waiting, 'waiting', note='For the first one.')
    answered, returned, opened, withdrawn, opened_too = (
        disk.decision(f'2026-11-05T0{n}:00', f'Question {n}') for n in range(5)
    )
    disk.answer('2026-11-06T09:00', answered, 'chosen', **_choice('a'))
    disk.answer('2026-11-06T10:00', returned, 'returned', words='What is it for?')
    disk.answer('2026-11-06T11:00', withdrawn, 'withdrawn', reason='The folder is gone.')
    # What is closed goes by the day it was recorded, whether a series or a decision.
    early = disk.decision('2026-11-03T00:30', 'An early question')
    disk.answer('2026-11-06T12:00', early, 'chosen', **_choice('a'))
    # The first one recorded is the last one by its text.
    for hour, code in enumerate(('G-2', 'G-1')):
        disk.add('term', f'2026-11-07T0{hour}:00', code=code, name='A rule', where='docs/a.md')
    damaged = disk.series('2026-11-08T09:00', 'Part 6')
    damaged_first = disk.decision('2026-11-08T08:00', 'A lost question')
    for path in disk.entries.glob('20261108*'):
        path.write_text(path.read_text().split('"name"')[0])

    def shown(limit: int) -> tuple[set[str], list[str]]:
        """The codes on the page under a limit, and what comes after them."""
        _rules(root, {'codes_max_lines': limit})
        lines = _part(_render(root), CODES)
        items = _items(lines)
        assert lines[: len(items)] == items
        return {re.split('[ :]', item)[1] for item in items}, lines[len(items) :]

    leaves = [done, early, dropped, answered, withdrawn, 'G-2', 'G-1', planned, planned_too]
    leaves += [active, waiting, returned, opened, opened_too, damaged_first, damaged]
    for limit in range(len(leaves) + 1):
        out = len(leaves) - limit
        counted = f'{out} more code or term' if out == 1 else f'{out} more codes and terms'
        assert shown(limit) == (set(leaves[out:]), [f'{counted}: {ALL}'] if out else [])


def test_the_long_form_knows_no_limit(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    codes = [disk.decision(f'2026-11-05T0{n}:00', f'Question {n}') for n in range(3)]
    for hour, code in enumerate(codes):
        disk.answer(f'2026-11-06T0{hour}:00', code, 'chosen', **_choice('a'))
    _rules(root, {'decided_max_lines': 0, 'codes_max_lines': 1})

    page, everything = _render(root), _long_form()

    # A limit of 0 leaves the count, so the reader knows that there is something.
    assert _part(page, DECIDED) == [f'3 more that you decided: {ALL}']
    assert len(_items(_part(page, CODES))) == 1
    assert len(_items(_part(everything, DECIDED))) == 3
    assert len(_items(_part(everything, CODES))) == 3


def test_two_terms_with_one_code_are_in_the_order_of_their_ids(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    for hour, name in enumerate(('A first rule', 'A second rule')):
        disk.add('term', f'2026-11-07T0{hour}:00', code='G-1', name=name, where='docs/a.md')

    first, second = _part(_render(root), CODES)
    assert 'A first rule' in first
    assert 'A second rule' in second


def test_the_name_of_a_file_breaks_no_line_of_the_page(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    disk.series('2026-11-05T09:00', 'Part')
    (path,) = disk.entries.glob('*-series-*')
    text = path.read_text().split('"name"')[0]
    path.unlink()
    breaks = '\u2028'
    (disk.entries / f'copy{breaks}## Now{breaks}.json').write_text(text)

    (line,) = _part(_render(root), CODES)
    assert line == '- PARSE-S1: its entry cannot be read (`entries/copy ## Now .json`).'


def test_a_code_whose_entry_cannot_be_read_is_listed_with_its_file(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    code = disk.decision('2026-11-05T09:00', 'Place of the cache')
    (path,) = disk.entries.glob('*-decision-*')
    path.write_text(path.read_text().split('"name"')[0])

    assert _part(_render(root), CODES) == [
        f'- {code}: its entry cannot be read (`entries/{path.name}`).'
    ]


# The page as a whole


def test_the_parts_stand_where_the_reader_looks_for_them(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    disk.series('2026-12-20T09:00', 'Part')
    first = disk.decision('2026-12-20T10:00', 'Place of the cache')
    disk.decision('2026-12-20T11:00', 'Name of the package')
    disk.answer('2026-12-21T09:00', first, 'chosen', **_choice('a'))
    (disk.entries / '20261221T130000000Z-state-0badf00d.json').write_bytes(b'{')

    for page in (_render(root), _long_form()):
        headings = [line for line in page.splitlines() if line.startswith('## ')]
        assert headings.index(DECIDED) == headings.index('## Waiting for you') + 1
        assert headings[-2:] == [CODES, '## Problems']


# The names are a contract with the tools that copy the page: none is ever renamed or used again.
ON_THE_PAGE = ['what', 'now', 'waiting', 'decided', 'changed', 'next', 'legend', 'problems']
IN_FULL = ['what', 'every-series', 'waiting', 'decided', 'every-change', 'legend', 'problems']


def _marked(page: str) -> list[tuple[str, str]]:
    """The parts as a tool that copies the page finds them: the name and the heading of each."""
    return re.findall(r'^<!-- keel:section ([a-z-]+) -->\n## (.+)$', page, re.M)


def _full_program(root: Path, **program: str) -> None:
    """A program whose page has every part."""
    disk = _Disk(root, **program)
    active = disk.series('2026-12-20T09:00', 'Part')
    disk.state('2026-12-20T10:00', active, 'active')
    disk.series('2026-12-20T09:30', 'Next part')
    first = disk.decision('2026-12-20T10:00', 'Place of the cache')
    disk.decision('2026-12-20T11:00', 'Name of the package')
    disk.answer('2026-12-21T09:00', first, 'chosen', **_choice('a'))
    (disk.entries / '20261221T130000000Z-state-0badf00d.json').write_bytes(b'{')


@pytest.mark.parametrize('labels', [False, True])
def test_each_part_has_a_marker_that_no_label_changes(
    root: Path, clock: _Clock, labels: bool
) -> None:
    _full_program(root)
    if labels:
        own = {key: _disguise(text) for key, text in _default_labels(root).items()}
        _rules(root, {}, own)

    for page, names in ((_render(root), ON_THE_PAGE), (_long_form(), IN_FULL)):
        found = _marked(page)
        assert [name for name, _ in found] == names
        # Every heading of the second level has its marker.
        assert [line for line in page.splitlines() if line.startswith('## ')] == [
            f'## {heading}' for _, heading in found
        ]


@pytest.mark.parametrize('summary', ['<!-- keel:section now -->', '## Now', '## What it is'])
def test_no_text_of_an_entry_passes_for_a_part(root: Path, clock: _Clock, summary: str) -> None:
    _full_program(root, summary=summary)

    page = _render(root)

    assert summary in page.splitlines()
    assert [name for name, _ in _marked(page)] == ON_THE_PAGE


def test_a_program_with_nothing_but_its_own_entry_has_neither_part(
    root: Path, clock: _Clock
) -> None:
    _Disk(root)
    page = _render(root)
    assert DECIDED not in page
    assert CODES not in page


def test_a_large_page_keeps_its_bound_and_the_codes_have_their_own(
    root: Path, clock: _Clock
) -> None:
    disk = _large_register(root)
    for number in range(30):
        code = disk.decision(f'2026-11-10T{number % 24:02}:{number:02}', f'Settled {number}')
        fields = _choice('a') if number % 2 else {'reason': 'Gone.'}
        outcome = 'chosen' if number % 2 else 'withdrawn'
        disk.answer(f'2026-11-20T{number % 24:02}:{number:02}', code, outcome, **fields)

    page = _render(root)

    codes = _part(page, CODES)
    assert len(_items(codes)) == 40
    assert len(codes) == 41
    # Ten answers with the words under each, and the count.
    decided = _part(page, DECIDED)
    assert len(decided) == 21
    lines = [line for line in page.splitlines() if line.strip() and not line.startswith('<!-- ')]
    assert len(lines) - (len(codes) + 1) - (len(decided) + 1) <= 100
    text = '\n'.join(codes)
    waiting = re.findall(r'PARSE-D\d+', '\n'.join(_section(page, '## Waiting for you')))
    assert waiting
    assert all(f'- {code} ' in text for code in waiting)
