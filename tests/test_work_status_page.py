"""The renderer on its own, its labels, and the refresh of `STATUS.md`."""

import json
import os
import re
import string
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from keel import work_register_store as store
from keel.cli import app
from keel.work_register import (
    NAMES_NOTHING,
    PROBLEMS,
    UNOPENED,
    Problem,
    State,
    fold,
    read_folder,
)
from keel.work_register_store import DEFAULT_LABELS, DecisionRules, PageRules, Rules, refresh_page
from keel.work_status import StatusPage, legend_of_codes, legend_of_text, overview

FIXTURE = Path(__file__).parent / 'fixtures' / 'work_register' / 'parser'
DOCUMENT = Path(__file__).parents[1] / 'docs' / 'work-register.md'
CLOCK = datetime(2026, 12, 25, 20, 40, tzinfo=UTC)

runner = CliRunner()


def _rules(**page: object) -> Rules:
    return Rules(page=PageRules(**page), decision=DecisionRules())


def _name(word: str, number: int) -> str:
    """A name of its own for each: a name that two hold is a problem."""
    return word if number == 1 else f'{word}{number}'


class _Register:
    """The folder of one program, written as files."""

    def __init__(self, root: Path, program: str = 'PARSE') -> None:
        self.folder = root / program
        self.program = program
        self.entries = self.folder / 'entries'
        self.entries.mkdir(parents=True)

    def add(self, kind: str, day: str, **fields: object) -> str:
        ident = f'{day.replace("-", "")}T090000000Z-{kind}-{len(list(self.entries.iterdir())):08x}'
        common = {'schema': 'work-register/v1', 'id': ident, 'kind': kind, 'by': 'zed'}
        entry = {**common, 'program': self.program, **fields}
        (self.entries / f'{ident}.json').write_text(json.dumps(entry), encoding='utf-8')
        return ident

    def open(self) -> '_Register':
        self.add('program', '2026-11-02', name='Zorb', summary='Zum.', governed_by='zocs')
        return self

    def series(self, number: int, day: str = '2026-11-03', **fields: object) -> str:
        code, name = f'{self.program}-S{number}', _name('Zart', number)
        self.add('series', day, **{'code': code, 'name': name, 'summary': 'zum.', **fields})
        return code

    def state(self, series: str, state: str, day: str, **fields: object) -> str:
        return self.add(
            'state', day, **{'series': series, 'state': state, 'evidence': 'zex', **fields}
        )

    def decision(self, number: int, day: str = '2026-12-20', **fields: object) -> str:
        code = f'{self.program}-D{number}'
        question: dict[str, object] = {
            'code': code,
            'name': _name('Zask', number),
            'context': 'Zon.',
            'example': 'Zex.',
            'terms': [],
            'options': [{'label': 'a', 'text': 'Zone.'}, {'label': 'b', 'text': 'Ztwo.'}],
            'recommendation': {'option': 'a', 'reason': 'Zis.'},
            'if_it_waits': 'Zaits.',
        }
        self.add('decision', day, **{**question, **fields})
        return code

    def chosen(self, decision: str, day: str, option: str = 'a') -> str:
        text = {'text': 'Zown.'} if option == 'other' else {'option_text': 'Zone.'}
        fields = {'decision': decision, 'outcome': 'chosen', 'option': option, 'words': 'z', **text}
        return self.add('answer', day, **fields)

    def page(self, rules: Rules | None = None) -> StatusPage:
        return StatusPage(fold(self.folder, CLOCK), rules or Rules(), CLOCK)


@pytest.fixture
def register(tmp_path: Path) -> _Register:
    return _Register(tmp_path / 'register').open()


def _lines(text: str, start: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith(start)]


def _part(text: str, heading: str) -> str:
    """One part of a page, from its heading to the next of its level."""
    return text.split(f'## {heading}', 1)[1].split('\n## ', 1)[0]


def test_the_fixture_renders_to_the_expected_page() -> None:
    page = StatusPage(fold(FIXTURE / 'PARSE', CLOCK), _rules(full_decisions=1), CLOCK).page()
    assert page.encode('utf-8') == (FIXTURE / 'expected-status.md').read_bytes()


# Labels


def _rich_register(root: Path) -> tuple[list[State], State]:
    """States that need every label: a full program and an idle one, then the full one alone."""
    full = _Register(root).open()
    for number, state in enumerate(('planned', 'active', 'waiting', 'done', 'dropped'), start=1):
        code = full.series(number)
        full.state(code, state, '2026-11-04', note='Zote.')
    full.state('PARSE-S2', 'active', '2026-11-05')
    full.series(6, day='2026-12-20', happened_on='2026-11-30')
    cites = {'document': 'zocs', 'label': 'zq'}
    terms = [{'term': 'zerm', 'means': 'zeans'}, {'term': 'zord', 'means': 'zeans'}]
    full.decision(1, day='2026-11-05', blocks=['PARSE-S2', 'PARSE-S3'], cites=cites, terms=terms)
    full.decision(2, risk='Zisk.', cites=cites)
    full.decision(3, risk='Zisk.')
    # A name held twice, once by a question that was returned.
    full.decision(4, name='Zask5', recommendation={'option': 'none', 'reason': 'Zis.'})
    returned = full.decision(5, day='2026-11-05', blocks=['PARSE-S2'])
    full.add('answer', '2026-12-21', decision=returned, outcome='returned', words='z')
    withdrawn = full.decision(6)
    full.add('answer', '2026-12-21', decision=withdrawn, outcome='withdrawn', reason='Zis.')
    answered = full.decision(7)
    for option in ('a', 'other', 'a', 'b'):
        text = {'text': 'Zown.'} if option == 'other' else {'option_text': 'Zone.'}
        fields = {'decision': answered, 'outcome': 'chosen', 'option': option, 'words': 'z'}
        last = full.add('answer', '2026-12-22', **fields, **text)
    own = full.decision(8)
    full.chosen(own, '2026-12-22', option='other')
    # Two that stand answered, one of them by none of the options and with its words elsewhere.
    aside = {'option': 'other', 'text': 'Zown.', 'words_at': 'zocs'}
    full.add('answer', '2026-12-22', decision=full.decision(9), outcome='chosen', **aside)
    long = {'option': 'a', 'option_text': 'Zone.', 'words': 'z z'}
    full.add('answer', '2026-12-22', decision=full.decision(10), outcome='chosen', **long)
    # One code held twice, then a correction of each sort.
    full.decision(3, day='2026-12-22', name='Zother')
    voided = full.add('state', '2026-12-22', series='PARSE-S2', state='done', evidence='zex')
    full.add('correction', '2026-12-23', replaces=voided, reason='Zis.')
    rewritten = {'decision': answered, 'outcome': 'withdrawn', 'reason': 'Zis.'}
    full.add('correction', '2026-12-23', replaces=last, reason='Zis.', entry=rewritten)
    full.series(7, day='2026-12-22')
    full.add('correction', '2026-12-23', replaces='PARSE-S7', reason='Zis.')
    six = {'name': 'Zart6', 'summary': 'zum.'}
    full.add('correction', '2026-12-23', replaces='PARSE-S6', reason='Zis.', entry=six)
    full.add('answer', '2026-12-22', decision=own, outcome='returned', words_at='zocs')
    full.add('term', '2026-12-22', code='Z-1', name='Zule', where='zocs')
    full.series(8, day='2026-12-22', spec='zocs')
    (full.entries / '20261221T130000000Z-state-0badf00d.json').write_bytes(b'{')
    (full.entries / '20261221T130000000Z-series-0badf00d.json').write_bytes(b'{"code": "PARSE-S9"')
    state = fold(full.folder, CLOCK)
    return [state, fold(_Register(root, 'IDLE').open().folder, CLOCK)], state


class _Recorder(dict[str, str]):
    """Labels that remember which of them were asked for."""

    def __init__(self, labels: Mapping[str, str]) -> None:
        super().__init__(labels)
        self.used: set[str] = set()

    def __getitem__(self, key: str) -> str:
        self.used.add(key)
        return super().__getitem__(key)


def _everything(root: Path, labels: Mapping[str, str]) -> str:
    """Every form of the page, of pages with one thing of each and of none, in these labels."""
    states, full = _rich_register(root)
    found = []
    own = [f'PARSE-{kind}{number}' for kind in 'SD' for number in range(1, 11)]
    codes = ['PARSE', *own, 'Z-1']
    plain = _rules(labels=labels)
    found.append(legend_of_codes(states, plain, CLOCK, codes, Path('z')).text)
    found.append(legend_of_text(states, plain, CLOCK, ' '.join(codes)).text)
    found += [legend_of_text(some, plain, CLOCK, '').text for some in ([], states[1:])]
    # A term two programs hold, and a code given out: a write in progress, or a file kept closed.
    given = replace(full, prefix='TWO', given=('PARSE-S10',))
    kept = [Problem(UNOPENED, 'entries/20261221T130000000Z-series-0badf00d.json', 'z')]
    for some in ([full, given], [full, replace(given, problems=kept)]):
        found.append(legend_of_text(some, plain, CLOCK, 'Z-1 PARSE-S10').text)
    held = len(full.series) + len(full.decisions) + len(full.terms) + len(full.unreadable)
    for rules in (
        _rules(full_decisions=1, labels=labels),
        _rules(full_decisions=9, changed_max_lines=5, stale_days=1, labels=labels),
        _rules(changed_max_lines=17, labels=labels),
        # Each limit passed by one and by several, and words longer than the page prints.
        _rules(decided_max_lines=1, words_max_chars=1, codes_max_lines=held - 1, labels=labels),
        _rules(decided_max_lines=0, codes_max_lines=1, labels=labels),
    ):
        page = StatusPage(full, rules, CLOCK)
        found += [page.page(), page.long_form(), page.reference(Path('z'))]
        found += [page.problem(Problem(kind, 'zile', 'left out')) for kind in PROBLEMS]
        # An entry that names nothing: an open question, a settled one, and an answer.
        questions = {item.standing: item for item in full.decisions}
        for item in (questions['open'], questions['withdrawn'], full.series[1].states[0]):
            found.append(page.problem(Problem(NAMES_NOTHING, f'entries/{item.id}.json', 'z')))
        found.append(page.problem(Problem(NAMES_NOTHING, 'zile', 'z', corrects='z')))
        found += [overview(states, rules, CLOCK), overview([], rules, CLOCK)]
    for name, count in (('ONE', 1), ('TWO', 2)):
        small = _Register(root, name).open()
        for state in ('planned', 'active', 'waiting', 'done', 'dropped'):
            for _ in range(count):
                code = small.series(len(list(small.entries.iterdir())))
                small.state(code, state, '2026-12-20', note='Zote.')
        for number in range(1, 2 * count + 1):
            question = small.decision(number, blocks=[f'{name}-S1'])
            if number > count:
                small.add('answer', '2026-12-21', decision=question, outcome='returned', words='z')
        for number in range(count):
            (small.entries / f'z{number}.json').write_bytes(b'{')
        found += [small.page(_rules(labels=labels)).page()]
        found += [small.page(_rules(labels=labels)).overview()]
    single = _Register(root, 'SINGLE').open()
    single.series(1)
    found.append(single.page(_rules(labels=labels, changed_max_lines=0)).page())
    found.append(StatusPage(states[1], _rules(labels=labels), CLOCK).page())
    empty = _Register(root, 'EMPTY')
    found.append(empty.page(_rules(labels=labels)).page())
    (empty.entries / 'z.json').write_bytes(b'{')
    found.append(empty.page(_rules(labels=labels)).page())
    closed = replace(full, problems=[Problem(kind, 'zile', 'left out') for kind in PROBLEMS])
    found.append(StatusPage(closed, _rules(labels=labels), CLOCK).page())
    newer = replace(closed, problems=[item for item in closed.problems if item.kind != UNOPENED])
    found.append(StatusPage(newer, _rules(labels=labels), CLOCK).page())
    return '\n'.join(found)


def test_every_label_has_a_use(tmp_path: Path) -> None:
    labels = _Recorder(DEFAULT_LABELS)
    _everything(tmp_path, labels)
    assert sorted(set(DEFAULT_LABELS) - labels.used) == []


def test_no_word_of_any_form_comes_from_outside_the_labels(tmp_path: Path) -> None:
    # Labels cut to their placeholders leave what the entries hold, whose words start with z.
    bare = {
        key: ' '.join(f'{{{name}}}' for _, name, _, _ in string.Formatter().parse(text) if name)
        for key, text in DEFAULT_LABELS.items()
    }
    given = r'entries/\S+\.json|\d{8}T\d{9}Z-\w+-\w+|keel status \w+ --all|\bz\W\w+\WSTATUS\.md'
    # Without a separator the codes of a list stand side by side.
    given += r'|(PARSE|ONE|TWO|SINGLE)-[SD]\d+|<!-- keel:section [a-z-]+ -->'
    text = re.sub(given, '', _everything(tmp_path, bare))
    text = re.sub(r'\b(PARSE|IDLE|ONE|TWO|SINGLE|EMPTY)+\b', '', text)
    assert [word for word in re.findall(r'[A-Za-z]{2,}', text) if word[0] not in 'zZ'] == []


def _label_rows() -> dict[str, str]:
    """The key and the default of each row of the document's table of labels."""
    section = DOCUMENT.read_text(encoding='utf-8').split('### The labels', 1)[1]
    table = section.split('| Label |', 1)[1].split('\n\n', 1)[0]
    rows = {}
    for line in table.splitlines()[2:]:
        key, default = re.fullmatch(r'\| `(\w+)` \| (.*) \| [^|]+ \|', line).groups()
        rows[key] = default[3:-3] if default.startswith('``') else default[1:-1]
    return rows


def test_the_document_lists_every_label_with_its_default() -> None:
    of_problems = {
        f'{part}_{kind.key}': text
        for problem, kind in PROBLEMS.items()
        for part, text in (('problem', problem), ('repair', kind.repair))
    }
    assert {**_label_rows(), **of_problems} == dict(DEFAULT_LABELS)
    section = DOCUMENT.read_text(encoding='utf-8').split('### The labels', 1)[1]
    for problem, kind in PROBLEMS.items():
        assert f'| `{kind.key}` | {problem} |' in section


@pytest.mark.parametrize('text', ['Now\n', 'No\rw', 'No\u2028w', '\n'])
def test_a_label_with_a_line_break_is_refused(tmp_path: Path, text: str) -> None:
    path = tmp_path / 'register.toml'
    body = f'schema = "work-register-rules/v1"\n[page.labels]\nheading_now = {json.dumps(text)}\n'
    path.write_text(body, encoding='utf-8')
    with pytest.raises(store.WorkRegisterError) as caught:
        store.read_rules(tmp_path)
    assert str(path) in str(caught.value)
    assert 'page.labels.heading_now' in str(caught.value)
    assert 'line break' in str(caught.value)


def test_a_label_with_a_placeholder_its_default_lacks_stops_the_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / 'register'
    register = _Register(root).open()
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(root))
    path = root / 'register.toml'
    path.write_text(
        'schema = "work-register-rules/v1"\n[page.labels]\nheading_now = "Now {count}"\n',
        encoding='utf-8',
    )
    result = runner.invoke(app, ['status', 'PARSE'])
    assert result.exit_code == 2
    assert str(path) in result.output
    assert 'page.labels.heading_now' in result.output
    assert not (register.folder / 'STATUS.md').exists()


# The rules of the page


def test_a_count_of_any_size_means_never_or_everything(register: _Register) -> None:
    code = register.series(1)
    register.state(code, 'active', '2026-11-04')
    register.decision(1, day='2026-11-04')
    huge = 10**30
    rules = _rules(stale_days=huge, quiet_days=huge, changed_window_days=huge)

    text = register.page(rules).page()

    assert 'Gone quiet' not in text
    assert 'Asked more than' not in text
    assert f'## Changed since {date.min}' in text
    assert len(_lines(text, '- 2026-')) == 4
    assert 'earlier' not in text


@pytest.mark.parametrize(('day', 'marked'), [('2026-12-18', False), ('2026-12-17', True)])
def test_an_entry_dated_quiet_days_ago_still_counts(
    register: _Register, day: str, marked: bool
) -> None:
    register.state(register.series(1), 'active', day)
    assert ('Gone quiet since' in register.page().page()) is marked


@pytest.mark.parametrize(('day', 'marked'), [('2026-11-25', False), ('2026-11-24', True)])
def test_a_decision_asked_stale_days_ago_is_not_marked_yet(
    register: _Register, day: str, marked: bool
) -> None:
    register.decision(1, day=day)
    assert ('Asked more than 30 days ago.' in register.page().page()) is marked


@pytest.mark.parametrize('state', ['planned', 'active', 'waiting', 'done', 'dropped'])
def test_a_question_that_blocks_only_closed_series_blocks_no_work(
    register: _Register, state: str
) -> None:
    closed = state in ('done', 'dropped')
    register.state(register.series(1), state, '2026-12-20', note='Zis.')
    register.state(register.series(2), 'done', '2026-12-20')
    register.decision(1, blocks=['PARSE-S2', 'PARSE-S1'])
    register.decision(2, risk='Zisk.')

    text = register.page().page()

    assert ('blocks work' in text) is not closed
    headings = [line.split(' — ')[0] for line in _lines(text, '### PARSE-D')]
    assert headings == [f'### PARSE-D{number}' for number in ((2, 1) if closed else (1, 2))]
    assert 'Blocks PARSE-S2 — Zart2, PARSE-S1 — Zart.' in text


def test_a_decision_in_one_line_carries_the_mark_of_its_age(register: _Register) -> None:
    register.decision(1, day='2026-11-20')
    page = register.page(_rules(full_decisions=0)).page()
    (line,) = _lines(_part(page, 'Waiting for you'), '- PARSE-D1 ')
    assert ': first asked 2026-11-20. Asked more than 30 days ago. ' in line


def test_an_answered_decision_in_full_carries_no_mark_of_its_age(register: _Register) -> None:
    register.chosen(register.decision(1, day='2026-11-20'), '2026-12-20')
    page = register.page()
    assert 'Asked more than' not in page.decision_in_full(page.state.decisions[0])


def test_a_code_held_twice_is_marked_with_the_id_of_each_entry(register: _Register) -> None:
    register.decision(1, name='Zone')
    register.decision(1, name='Ztwo')
    page = register.page()
    ids = [decision.id for decision in page.state.decisions]
    text = page.page()

    for name, ident in zip(('Zone', 'Ztwo'), ids, strict=True):
        (heading,) = _lines(text, f'### PARSE-D1 — {name}')
        assert ident in heading
    (problem,) = _lines(text, '- `PARSE-D1`')
    assert all(ident in problem for ident in ids)


def test_a_voided_state_does_not_read_as_a_voided_series(register: _Register) -> None:
    code = register.series(1)
    wrong = register.state(code, 'done', '2026-12-20')
    register.add('correction', '2026-12-21', replaces=wrong, reason='Zoo soon.')
    text = register.page().page()
    assert (
        '- 2026-12-21 · PARSE-S1 — Zart: its entry of 2026-12-20 was voided. Zoo soon.'
        in text.splitlines()
    )


def test_the_line_of_a_voided_answer_or_state_says_so_at_its_end(register: _Register) -> None:
    code = register.decision(1)
    register.chosen(code, '2026-12-21')
    wrong = register.chosen(code, '2026-12-21', option='other')
    register.add('correction', '2026-12-22', replaces=wrong, reason='Zis.')
    series = register.series(1)
    state = register.state(series, 'done', '2026-12-23', happened_on='2026-12-20')
    register.add('correction', '2026-12-24', replaces=state, reason='Zis.')
    register.series(2, day='2026-12-19')
    register.add('correction', '2026-12-24', replaces='PARSE-S2', reason='Zis.')

    text = _part(register.page().page(), 'Changed since')

    later, first = _lines(text, '- 2026-12-21 ')
    assert later.endswith('to none of the options: Zown. Voided later.')
    assert first.endswith(': answered, (a) Zone.')
    (line,) = _lines(text, '- 2026-12-23 ')
    assert line.endswith(': done (zex). It happened on 2026-12-20. Voided later.')
    # The line of a series or a question that was voided stays as it was.
    assert text.count('Voided later.') == 2


def test_a_correction_of_a_damaged_file_names_the_file(register: _Register) -> None:
    stem = '20261220T130000000Z-state-0badf00d'
    (register.entries / f'{stem}.json').write_bytes(b'{')
    register.add('correction', '2026-12-21', replaces=stem, reason='Zut off.')
    assert f'- 2026-12-21 · {stem}: voided. Zut off.' in register.page().page().splitlines()


def test_an_answer_after_a_voided_one_is_no_change_of_answer(register: _Register) -> None:
    code = register.decision(1)
    wrong = register.chosen(code, '2026-12-21')
    register.add('correction', '2026-12-22', replaces=wrong, reason='Zis.')
    register.chosen(code, '2026-12-23', option='other')
    (line,) = _lines(_part(register.page().page(), 'Changed since'), '- 2026-12-23 ')
    assert line.endswith(': answered, with none of the options: Zown.')


def test_a_folder_with_no_program_entry_still_has_a_page_with_its_problem(tmp_path: Path) -> None:
    text = _Register(tmp_path).page().page()
    assert text.startswith('# PARSE\n')
    assert _lines(text, '- `PARSE`')
    assert '## What it is' not in text


def _take_code(register: _Register, code: str) -> None:
    """Create the file of a code, two minutes before the clock of the tests."""
    path = register.folder / 'codes' / code
    path.parent.mkdir(exist_ok=True)
    path.touch()
    os.utime(path, (CLOCK.timestamp() - 120,) * 2)


@pytest.mark.parametrize('held', ['decision', 'program'])
def test_no_repair_records_anything_while_a_file_cannot_be_opened(
    register: _Register, held: str
) -> None:
    code = register.decision(1, blocks=[register.series(1)])
    register.chosen(code, '2026-12-21')
    _take_code(register, code)
    (register.entries / '20261222T090000000Z-state-0badf00d.json').write_bytes(b'{')
    (register.entries / 'notes.txt').touch()
    before = fold(register.folder, CLOCK)

    with pytest.MonkeyPatch.context() as patch:
        _refuse_to_open(patch, lambda path: f'-{held}-' in path.name)
        page = register.page()
    text = page.page()

    problems = text.split('## Problems\n\n', 1)[1].splitlines()
    assert len(problems) == len(page.state.problems) > 3
    assert 'the operator fixes its permissions' in problems[0]
    for line in problems[1:]:
        if 'notes.txt' in line:
            assert 'takes it out of the folder' in line
        else:
            assert 'the file that cannot be opened is put right first' in line
        assert '`correction` voids' not in line
        assert '`replaces`' not in line
        assert 'the program is recorded' not in line
    assert fold(register.folder, CLOCK) == before
    assert 'is put right first' not in register.page().page()


QUESTION_REPAIR = (
    'a `correction` with `entry`, whose `replaces` is the code of the question, gives it again '
    'with `blocks` put right'
)
SETTLED_REPAIR = (
    'what it names is put right, as listed for it or from a backup; this question and its answer '
    'stay'
)
FACT_REPAIR = (
    'a `correction` voids it; then the fact is recorded again, with the fields of its last '
    '`correction` when it has one'
)


def _repair_of(page: StatusPage, ident: str) -> str:
    (line,) = _lines(page.page(), f'- `entries/{ident}.json`: an entry that names ')
    return line.split(' Repair: ', 1)[1]


@pytest.mark.parametrize('rewritten', [False, True], ids=['as asked', 'rewritten'])
@pytest.mark.parametrize(
    ('outcome', 'repair'),
    [
        (None, QUESTION_REPAIR),
        ('returned', QUESTION_REPAIR),
        ('chosen', SETTLED_REPAIR),
        ('withdrawn', SETTLED_REPAIR),
    ],
)
def test_the_repair_of_a_question_whose_series_is_lost_depends_on_how_it_stands(
    register: _Register, outcome: str | None, repair: str, rewritten: bool
) -> None:
    code = register.decision(1, blocks=[register.series(1)])
    if rewritten:
        (path,) = register.entries.glob('*-decision-*.json')
        given = json.loads(path.read_text(encoding='utf-8'))
        common = ('schema', 'id', 'kind', 'by', 'program', 'code')
        entry = {name: value for name, value in given.items() if name not in common}
        register.add('correction', '2026-12-20', replaces=code, reason='Zis.', entry=entry)
    fields = {
        'returned': {'words': 'z'},
        'chosen': {'option': 'a', 'option_text': 'Zone.', 'words': 'z'},
        'withdrawn': {'reason': 'Zis.'},
    }
    if outcome:
        register.add(
            'answer', '2026-12-21', decision=code, outcome=outcome, **fields.get(outcome, {})
        )
    (path,) = register.entries.glob('*-series-*.json')
    path.write_bytes(b'{')
    page = register.page()

    # The file listed is the one that gave the question the text it has now.
    assert _repair_of(page, page.state.decisions[0].ids[-1]) == f'{repair}.'


def test_the_repair_of_a_fact_whose_subject_is_lost_records_it_again(register: _Register) -> None:
    answer = register.chosen(register.decision(1), '2026-12-21')
    state = register.state(register.series(1), 'active', '2026-12-21')
    void = register.add('correction', '2026-12-22', replaces='PARSE-D7', reason='Zis.')
    for path in (*register.entries.glob('*-series-*'), *register.entries.glob('*-decision-*')):
        path.write_bytes(b'{')
    page = register.page()

    assert _repair_of(page, answer) == f'{FACT_REPAIR}.'
    assert _repair_of(page, state) == f'{FACT_REPAIR}.'
    # A correction itself keeps the text it had.
    assert _repair_of(page, void) == PROBLEMS[NAMES_NOTHING].repair + '.'


@pytest.mark.parametrize('kind', ['answer', 'state'])
def test_the_repair_of_a_correction_that_moved_a_fact_corrects_it_again(
    register: _Register, kind: str
) -> None:
    if kind == 'answer':
        fact = register.chosen(register.decision(1), '2026-12-21')
        lost = register.decision(2)
        entry = {'decision': lost, 'outcome': 'returned', 'words': 'z'}
    else:
        fact = register.state(register.series(1), 'active', '2026-12-21')
        entry = {'series': register.series(2), 'state': 'active', 'evidence': 'zex'}
    subject = 'decision' if kind == 'answer' else 'series'
    moved = register.add('correction', '2026-12-22', replaces=fact, reason='Zis.', entry=entry)
    assert register.page().state.problems == []
    sorted(register.entries.glob(f'*-{subject}-*'))[-1].write_bytes(b'{')

    assert _repair_of(register.page(), moved) == (
        'a `correction` voids it; then what it corrected is corrected again, with the same fields '
        'and what they name put right.'
    )
    with pytest.MonkeyPatch.context() as patch:
        _refuse_to_open(patch, lambda path: '-program-' in path.name)
        assert 'cannot be opened is put right first' in _repair_of(register.page(), moved)


def test_a_sentence_after_a_text_with_no_final_period_stands_apart(register: _Register) -> None:
    code = register.decision(
        1,
        day='2026-11-20',
        blocks=[register.series(1)],
        risk='Zalls break',
        options=[{'label': 'a', 'text': 'Zeep it'}, {'label': 'b', 'text': 'Zove it'}],
    )
    register.state('PARSE-S1', 'active', '2026-12-20', note='Zalf done', happened_on='2026-12-18')
    register.state('PARSE-S1', 'active', '2026-12-21', note='Zone?', happened_on='2026-12-18')
    register.state('PARSE-S1', 'active', '2026-12-22', note='Zalf done')
    text = register.page(_rules(full_decisions=0)).page()

    (short,) = _lines(_part(text, 'Waiting for you'), f'- {code} ')
    assert short.endswith(
        ': first asked 2026-11-20. Asked more than 30 days ago. Recommended: (a) Zeep it. '
        'Blocks PARSE-S1 — Zart. Risk while it waits: Zalls break'
    )
    assert _lines(text, '- 2026-12-20 ')[0].endswith(' Zalf done. It happened on 2026-12-18.')
    assert _lines(text, '- 2026-12-21 ')[0].endswith(' Zone? It happened on 2026-12-18.')
    assert _lines(text, '- 2026-12-22 ')[0].endswith(' Zalf done')


@pytest.mark.parametrize(
    ('text', 'ended'),
    [
        ('Zone', 'Zone.'),
        ('Zone ', 'Zone.'),
        ('Zone.', 'Zone.'),
        ('Zone…', 'Zone…'),
        ('Zay "zo!"', 'Zay "zo!"'),
        ('Zone (z)', 'Zone (z).'),
        ('終わり。', '終わり。'),
    ],
)
def test_a_text_is_ended_only_when_it_does_not_end_a_sentence(
    register: _Register, text: str, ended: str
) -> None:
    register.state(register.series(1), 'waiting', '2026-12-20', note=text, happened_on='2026-12-18')
    (line,) = _lines(register.page().page(), '- 2026-12-20 ')
    assert line.endswith(f'(zex). {ended} It happened on 2026-12-18.')


def test_the_mark_of_an_old_question_follows_the_day_it_was_asked(register: _Register) -> None:
    cites = {'document': 'zocs', 'label': 'zq'}
    register.decision(1, day='2026-11-20', blocks=[register.series(1)], cites=cites)
    assert (
        '- First asked 2026-11-20. Asked more than 30 days ago. Blocks PARSE-S1 — Zart. '
        'First asked as zq of zocs.'
    ) in register.page().page().splitlines()


@pytest.mark.parametrize('rewrites', [False, True], ids=['voided', 'corrected'])
def test_a_corrected_entry_is_named_by_the_day_it_is_listed_under(
    register: _Register, rewrites: bool
) -> None:
    code = register.series(1)
    register.state(code, 'active', '2026-12-20')
    wrong = register.state(code, 'done', '2026-12-21', happened_on='2026-12-20')
    entry = {'entry': {'series': code, 'state': 'active', 'evidence': 'zex'}} if rewrites else {}
    register.add('correction', '2026-12-22', replaces=wrong, reason='Zis.', **entry)

    (line,) = _lines(register.page().page(), '- 2026-12-22 ')

    word = 'corrected' if rewrites else 'voided'
    assert line.endswith(f': its entry of 2026-12-21 was {word}. Zis.')


@pytest.mark.parametrize('state', ['planned', 'active', 'waiting', 'done', 'dropped'])
def test_only_a_series_that_is_not_closed_waits_on_a_decision(
    register: _Register, state: str
) -> None:
    code = register.series(1)
    register.state(code, state, '2026-12-20', note='Zis.')
    register.decision(1, blocks=[code])
    returned = register.decision(2, blocks=[code])
    register.add('answer', '2026-12-21', decision=returned, outcome='returned', words='z')
    waits = _lines(register.page().long_form(), '  - Waits on ')
    assert len(waits) == (0 if state in ('done', 'dropped') else 2)


def test_a_decision_blocks_only_the_first_of_two_series_that_hold_one_code(
    register: _Register,
) -> None:
    for name in ('Zone', 'Ztwo'):
        register.series(1, day='2026-12-01', name=name)
    register.state('PARSE-S1', 'active', '2026-12-02')
    register.decision(1, day='2026-12-24', blocks=['PARSE-S1'])
    page = register.page()
    one, two = page.state.series
    assert (one.name, two.name) == ('Zone', 'Ztwo')

    items = page.long_form().split('## Every series\n\n', 1)[1].split('\n\n', 1)[0].split('\n- ')

    assert ['Waits on PARSE-D1' in item for item in items] == [True, False]
    assert [one.id in items[0], two.id in items[1]] == [True, True]


def test_a_decision_keeps_from_going_quiet_only_the_series_it_blocks(
    register: _Register,
) -> None:
    for name in ('Zone', 'Ztwo'):
        register.series(1, day='2026-12-01', name=name)
    register.state('PARSE-S1', 'active', '2026-12-02')
    register.decision(1, day='2026-12-24', blocks=['PARSE-S1'])
    state = fold(register.folder, CLOCK)
    # The reader gives a state to one of the two alone; here both are active.
    one, two = state.series
    both = replace(state, series=(one, replace(two, states=one.states)))

    items = StatusPage(both, Rules(), CLOCK).page().split('## Now\n\n', 1)[1].split('\n- ')

    assert ['Gone quiet since 2026-12-02' in item for item in items[:2]] == [False, True]


def test_a_folder_whose_files_are_all_damaged_is_not_said_to_have_no_entry(tmp_path: Path) -> None:
    register = _Register(tmp_path)
    assert 'No entry yet.' in register.page().page()
    (register.entries / 'notes.txt').touch()
    assert 'No entry yet.' in register.page().page()
    (register.entries / '20261222T090000000Z-program-0badf00d.json').write_bytes(b'{')
    text = register.page().page()
    assert 'No entry yet.' not in text
    assert '- No entry could be used; the problems say why.' in text


@pytest.mark.parametrize('offset', ['-23:59', '+00:00', '+23:59'])
@pytest.mark.parametrize('time', ['00010101T000000000Z', '99991231T235959999Z'])
def test_an_id_at_the_edge_of_the_calendar_renders(
    register: _Register, time: str, offset: str
) -> None:
    ident = register.add('series', '2026-12-20', code='PARSE-S1', name='Zart', summary='zum.')
    path = register.entries / f'{ident}.json'
    edge = f'{time}-series-0000000a'
    raw = path.read_text(encoding='utf-8').replace(ident, edge)
    path.unlink()
    (register.entries / f'{edge}.json').write_text(raw, encoding='utf-8')
    register.state('PARSE-S1', 'active', '2026-12-20')
    register.add(
        'correction',
        '2026-12-21',
        replaces=edge,
        reason='Zis.',
        entry={'name': 'Zart', 'summary': 'zum.', 'happened_on': '2026-12-01'},
    )
    page = register.page(_rules(utc_offset=offset, changed_window_days=10**6))
    assert page.overview()
    for text in (page.page(), page.long_form()):
        assert 'PARSE-S1 — Zart' in text


def test_the_problem_of_a_code_held_twice_names_each_entry(register: _Register) -> None:
    register.series(1, name='Zone')
    register.series(1, name='Ztwo')
    page = register.page()
    one, two = page.state.series
    (line,) = _lines(page.page(), '- `PARSE-S1`')
    assert line.endswith(f' Held by `{one.id}` — Zone, `{two.id}` — Ztwo.')


# The list of programs


def test_a_program_with_a_problem_is_never_named_among_the_idle(tmp_path: Path) -> None:
    root = tmp_path / 'register'
    _Register(root, 'IDLE').open()
    one, two = (_Register(root, name).open() for name in ('ONE', 'TWO'))
    one.decision(1)
    (path,) = one.entries.glob('*-decision-*')
    for damaged in (path, two.entries / 'z0.json', two.entries / 'z1.json'):
        damaged.write_bytes(b'{')

    states = [fold(root / name, CLOCK) for name in ('IDLE', 'ONE', 'TWO')]
    first, second, last = overview(states, Rules(), CLOCK).strip().split('\n\n')

    assert first.startswith('ONE — Zorb: ')
    assert first.endswith('; 1 problem in the register')
    assert second.startswith('TWO — Zorb: ')
    assert second.endswith('; 2 problems in the register')
    assert last == 'Nothing running or waiting: IDLE — Zorb.'


def test_the_count_of_the_problems_ends_the_line_and_not_the_list(register: _Register) -> None:
    register.decision(1)
    assert 'problem' not in register.page().overview()
    (register.entries / 'z.json').write_bytes(b'{')

    head, *rest = register.page().overview().splitlines()

    assert head.endswith('1 decision waits for you; 1 problem in the register')
    assert _lines('\n'.join(rest), '- PARSE-D1 ')


def test_the_list_of_programs_writes_no_file(
    register: _Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = register.folder.parent
    register.decision(1)
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(root))
    before = {path: path.stat().st_mtime_ns for path in root.rglob('*')}

    result = runner.invoke(app, ['status'])

    assert result.exit_code == 0, result.output
    assert 'PARSE-D1' in result.stdout
    assert {path: path.stat().st_mtime_ns for path in root.rglob('*')} == before


# The command


def test_a_prefix_in_small_letters_is_no_program(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    register = _Register(tmp_path / 'register').open()
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(tmp_path / 'register'))
    for name in ('parse', '../register/PARSE', ''):
        assert runner.invoke(app, ['status', name]).exit_code == 2, name
    assert not (register.folder / 'STATUS.md').exists()


def test_a_folder_that_cannot_be_listed_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    register = _Register(tmp_path / 'register').open()
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(tmp_path / 'register'))
    listed = Path.iterdir

    def refuse(path: Path):
        if path == register.entries:
            raise PermissionError(13, 'Permission denied', str(path))
        return listed(path)

    monkeypatch.setattr(Path, 'iterdir', refuse)
    for arguments in ([], ['PARSE'], ['PARSE', '--all']):
        result = runner.invoke(app, ['status', *arguments])
        assert result.exit_code == 2, result.output
        assert 'cannot be read' in result.output


# The refresh


def _refuse_to_open(monkeypatch: pytest.MonkeyPatch, refused: Callable[[Path], bool]) -> None:
    real = Path.read_bytes

    def read_bytes(path: Path) -> bytes:
        if path.suffix == '.json' and refused(path):
            raise PermissionError(13, 'held by another program', str(path))
        return real(path)

    monkeypatch.setattr(Path, 'read_bytes', read_bytes)
    monkeypatch.setattr('keel.work_register.REOPEN_SECONDS', 0.0)


class _Renders:
    """A renderer that counts its calls and may act after one of them."""

    def __init__(self, act: Callable[[int], None] = lambda _: None) -> None:
        self.states: list[State] = []
        self.act = act

    def __call__(self, state: State) -> str:
        self.states.append(state)
        self.act(len(self.states))
        return StatusPage(state, Rules(), CLOCK).page()


def test_an_entry_no_render_can_open_is_listed_after_two_renders_with_no_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    register = _Register(tmp_path / 'register').open()
    register.series(1)
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(tmp_path / 'register'))
    _refuse_to_open(monkeypatch, lambda path: '-series-' in path.name)
    replaced = []
    real = store.os.replace
    monkeypatch.setattr(
        store.os, 'replace', lambda src, dst: (replaced.append(dst), real(src, dst))
    )

    result = runner.invoke(app, ['status', 'PARSE'])

    assert result.exit_code == 0
    assert len(replaced) == 2
    assert 'refreshed' not in result.output
    page = (register.folder / 'STATUS.md').read_text(encoding='utf-8')
    assert '1 problem in the register' in page
    assert 'cannot be opened' in page


def test_an_entry_that_opens_later_reaches_the_page(
    register: _Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    register.series(1)
    renders = _Renders()
    _refuse_to_open(monkeypatch, lambda path: '-series-' in path.name and len(renders.states) < 2)

    done = refresh_page(register.folder, renders, CLOCK)

    assert done.failure is None
    assert len(renders.states) == 3
    assert (register.folder / 'STATUS.md').read_text(encoding='utf-8') == done.text
    assert 'PARSE-S1 — Zart' in done.text


def test_a_new_entry_that_cannot_be_opened_at_each_render_ends_in_a_failure(
    register: _Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    renders = _Renders(lambda number: register.series(number) and None)
    _refuse_to_open(monkeypatch, lambda path: '-series-' in path.name)

    done = refresh_page(register.folder, renders, CLOCK)

    assert len(renders.states) == 5
    assert done.failure is not None


def test_an_entry_already_read_is_not_opened_again(
    register: _Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    known = read_folder(register.folder).files
    register.series(1)
    opened: list[str] = []
    _refuse_to_open(monkeypatch, lambda path: bool(opened.append(path.name)))

    renders = _Renders(lambda number: register.series(2) and None if number == 1 else None)
    done = refresh_page(register.folder, renders, CLOCK, known)

    assert done.failure is None
    assert len(done.state.series) == 2
    assert len(opened) == len(set(opened)) == 2


def test_a_page_that_cannot_be_written_leaves_no_temporary_file(
    register: _Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(store, 'HELD_SECONDS', 0.2)
    # A folder in the place of the page: no replace of it can succeed.
    (register.folder / 'STATUS.md').mkdir()
    (register.folder / 'STATUS.md' / 'kept').touch()
    renders = _Renders()

    done = refresh_page(register.folder, renders, CLOCK)

    assert done.failure is not None
    assert len(renders.states) > 1, 'each try has a fold of its own'
    assert sorted(path.name for path in register.folder.iterdir()) == ['STATUS.md', 'entries']


def test_an_error_of_the_renderer_leaves_the_page_and_no_temporary_file(
    register: _Register,
) -> None:
    def fail(state: State) -> str:
        raise ValueError(state.prefix)

    (register.folder / 'STATUS.md').write_text('as it was', encoding='utf-8')
    with pytest.raises(ValueError, match='PARSE'):
        refresh_page(register.folder, fail, CLOCK)
    assert (register.folder / 'STATUS.md').read_text(encoding='utf-8') == 'as it was'
    assert sorted(path.name for path in register.folder.iterdir()) == ['STATUS.md', 'entries']


def test_a_temporary_file_held_for_a_moment_is_removed_at_the_end(
    register: _Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(store, 'HELD_SECONDS', 0.2)
    unlink = Path.unlink
    refused: list[Path] = []

    def refuse(src: Path, dst: Path) -> None:
        raise PermissionError(13, 'held by another program', str(dst))

    def unlink_later(path: Path, missing_ok: bool = False) -> None:
        if not refused:
            refused.append(path)
            raise PermissionError(13, 'held by another program', str(path))
        unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(store.os, 'replace', refuse)
    monkeypatch.setattr(Path, 'unlink', unlink_later)

    assert refresh_page(register.folder, _Renders(), CLOCK).failure is not None
    assert len(refused) == 1
    assert [path.name for path in register.folder.iterdir()] == ['entries']


# What `keel record` prints and leaves


@pytest.fixture
def record(
    register: _Register, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[..., Result]:
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(register.folder.parent))

    def run(kind: str, **fields: object) -> Result:
        source = tmp_path / 'input.json'
        source.write_text(json.dumps(fields), encoding='utf-8')
        arguments = ['record', 'PARSE', kind, '--from', str(source), '--by', 'zed']
        return runner.invoke(app, arguments)

    return run


def _question(**fields: object) -> dict[str, object]:
    return {
        'name': 'Zask',
        'context': 'Zon.',
        'example': 'Zex.',
        'terms': [],
        'options': [{'label': 'a', 'text': 'Zone.'}, {'label': 'b', 'text': 'Ztwo.'}],
        'recommendation': {'option': 'a', 'reason': 'Zis.'},
        'if_it_waits': 'Zaits.',
        **fields,
    }


def test_a_rewritten_decision_is_printed_with_its_new_text(
    register: _Register, record: Callable[..., Result]
) -> None:
    code = register.decision(1)
    register.add('answer', '2026-12-21', decision=code, outcome='returned', words='z')

    done = record(
        'correction', replaces=code, reason='Zis.', entry=_question(context='Zon in plain words.')
    )

    assert done.exit_code == 0, done.output
    page = (register.folder / 'STATUS.md').read_text(encoding='utf-8')
    block = page[page.index('### PARSE-D1') : page.index('\n\nIn full:')]
    assert '- Zon in plain words.' in block
    assert block in done.stdout


@pytest.mark.parametrize('blocks', [[], ['PARSE-S1']], ids=['taken out', 'left as they were'])
def test_the_printed_repair_of_an_open_question_keeps_it_waiting(
    register: _Register, record: Callable[..., Result], blocks: list[str]
) -> None:
    code = register.decision(1, blocks=[register.series(1)])
    (path,) = register.entries.glob('*-series-*.json')
    path.write_bytes(b'{')
    fields = _question(**({'blocks': blocks} if blocks else {}))

    done = record('correction', replaces=code, reason='Zis.', entry=fields)

    # With the lost series still in `blocks`, nothing would be put right.
    assert done.exit_code == (1 if blocks else 0), done.output
    page = register.page()
    assert [item.code for item in page.waiting] == [code]
    listed = [item.where for item in page.state.problems if item.kind == NAMES_NOTHING]
    assert len(listed) == (1 if blocks else 0)


def test_record_opens_each_entry_file_once_with_the_page(
    register: _Register, record: Callable[..., Result], monkeypatch: pytest.MonkeyPatch
) -> None:
    register.series(1)
    opened: list[str] = []
    _refuse_to_open(
        monkeypatch, lambda path: path.parent == register.entries and bool(opened.append(path.name))
    )
    assert record('series', name='Zother', summary='zum.').exit_code == 0
    assert len(opened) == len(set(opened)) == 2


def test_a_folder_that_cannot_be_listed_after_the_write_still_prints_the_decision(
    register: _Register, record: Callable[..., Result], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise PermissionError(13, 'Permission denied')

    monkeypatch.setattr('keel.cli.refresh_page', refuse)
    done = record('decision', **_question())

    assert done.exit_code == 0
    (path,) = register.entries.glob('*-decision-*')
    assert '- (b) Ztwo.' in done.stdout
    assert 'keel legend' in done.stdout.splitlines()[-1]
    assert done.output.count('refreshed') == 1
    assert path.stem in done.stderr


def test_an_error_of_the_renderer_after_the_write_is_one_warning(
    register: _Register, record: Callable[..., Result], monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(self: StatusPage, *_: object) -> str:
        raise ValueError('no such thing')

    monkeypatch.setattr(StatusPage, 'page', fail)
    monkeypatch.setattr(StatusPage, 'decision_in_full', fail)
    done = record('decision', **_question())

    assert done.exit_code == 0
    (path,) = register.entries.glob('*-decision-*')
    assert done.stderr.count('WARN') == 1
    assert done.output.count('refreshed') == 1
    assert path.stem in done.stderr
    printed = [f'recorded: {path.stem}', 'code: PARSE-D1', f'path: {path}']
    assert done.stdout.splitlines() == printed


def test_a_window_of_no_day_leaves_only_the_count(register: _Register) -> None:
    register.series(1, day='2026-12-25')
    text = register.page(_rules(changed_window_days=0)).page()
    section = text.split('## Changed since ', 1)[1].split('\n<!-- ', 1)[0]
    assert section.strip().split('\n\n') == [
        '2026-12-25',
        '2 earlier changes: `keel status PARSE --all`.',
    ]
