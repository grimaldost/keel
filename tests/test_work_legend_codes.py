"""The legend beyond its command: which codes a text cites, and the codes in an unusual place."""

import json
import os
import re
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from keel.cli import app
from keel.work_register import State, fold
from keel.work_register_store import Rules
from keel.work_status import cited_codes, legend_of_codes, legend_of_text

CLOCK = datetime(2026, 12, 25, 20, 40, tzinfo=UTC)

runner = CliRunner()


class _Register:
    """A register written as files; `add` takes the fields of an entry and returns its id."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.count = 0

    def add(self, kind: str, *, program: str = 'PARSE', by: str = 'zed', **fields: object) -> str:
        self.count += 1
        ident = f'20261201T09{self.count:02}00000Z-{kind}-{self.count:08x}'
        common = {'schema': 'work-register/v1', 'id': ident, 'kind': kind, 'program': program}
        self.path(ident, program).parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps({**common, 'by': by, **fields})
        self.path(ident, program).write_text(text, encoding='utf-8')
        return ident

    def path(self, ident: str, program: str = 'PARSE') -> Path:
        return self.root / program / 'entries' / f'{ident}.json'

    def open(self, program: str = 'PARSE', name: str = 'Parser rewrite') -> str:
        return self.add(
            'program', program=program, name=name, summary='A new parser.', governed_by='docs/p.md'
        )

    def series(self, code: str = 'PARSE-S1', name: str = 'Grammar file') -> str:
        return self.add('series', code=code, name=name, summary='one file.')

    def decision(self, code: str = 'PARSE-D1', name: str = 'Form of a rule') -> str:
        return self.add('decision', code=code, **_question(name))

    def answer(self, option: str, text: str, code: str = 'PARSE-D1', words: str = 'Yes.') -> str:
        fields = {'outcome': 'chosen', 'option': option, 'option_text': text, 'words': words}
        return self.add('answer', decision=code, **fields)

    def term(self, code: str, name: str = 'No comma') -> str:
        return self.add('term', code=code, name=name, where='docs/grammar.md')

    def states(self) -> list[State]:
        return [fold(folder, CLOCK) for folder in sorted(self.root.iterdir())]

    def legend(self, *codes: str) -> str:
        return legend_of_codes(self.states(), Rules(), CLOCK, codes, self.root).text


def _question(name: str = 'Form of a rule', **fields: object) -> dict[str, object]:
    return {
        'name': name,
        'context': 'One form is settled.',
        'example': 'A comma at the end.',
        'terms': [],
        'options': [{'label': 'a', 'text': 'The old.'}, {'label': 'b', 'text': 'The new.'}],
        'recommendation': {'option': 'a', 'reason': 'Nothing breaks.'},
        'if_it_waits': 'The series stops.',
        **fields,
    }


@pytest.fixture
def register(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> _Register:
    found = _Register(tmp_path / 'register')
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(found.root))
    found.open()
    return found


# The codes a text cites


@pytest.mark.parametrize(
    ('text', 'cited'),
    [
        ('PARSE-D2, then PARSE-S1 and PARSE-D2 again', ['PARSE-D2', 'PARSE-S1']),
        ('**PARSE-D1** _PARSE-D2_ __PARSE-D3__ `PARSE-D4` [PARSE-D5](#PARSE-D6)', None),
        ('_PARSE-D1 and PARSE-D2_', None),
        ('"PARSE-D1"; PARSE-D2. (PARSE-D3)? PARSE-D4\u2014PARSE-D5\u2013PARSE-D6', None),
        ('settled--PARSE-D1--today', ['PARSE-D1']),
        ('-PARSE-D1\n|PARSE-D2|PARSE-D3/PARSE-D4|', None),
        ('PARSE-S2-related work', ['PARSE-S2']),
        # A number the register would not give is of the shape all the same.
        ('PARSE-D0 PARSE-D02 PARSE-D12345678901', ['PARSE-D0', 'PARSE-D02', 'PARSE-D12345678901']),
        # Longer words, and the prefix of another program that ends in this one.
        ('XPARSE-D1 PARSE-D1x PARSE-D1_old old_PARSE-D1 MY-PARSE-D1 \u00e9PARSE-D1', []),
        ('SPARSE-D1', ['SPARSE-D1']),
        ('parse-d1 PARSE-X1 PARSE-D PARSE D1 PARSE', []),
    ],
)
def test_the_codes_of_the_register_are_found_by_their_shape(
    register: _Register, text: str, cited: list[str] | None
) -> None:
    register.open('SPARSE', 'Sparse rewrite')
    expected = re.findall(r'PARSE-D\d', text) if cited is None else cited
    assert cited_codes(text, register.states()) == expected


@pytest.mark.parametrize(
    ('text', 'cited'),
    [
        ('G-14, "G-14" and _G-14_.', ['G-14']),
        ('G-145 AG-14 X-G-14 G-14-b G-14.2 2.G-14 G-14_b', []),
        ('C++ is not C++11; see (b).', ['C++', '(b)']),
        ('the parts A.1 and A.1.2', ['A.1', 'A.1.2']),
        ('A.1.', ['A.1']),
        ('A.1.3 and 2.A.1', []),
        ('under Rule 14 and Rule\n14', ['Rule 14']),
        # The longer label is what the text names.
        ('PARSE-S2/T3 is merged', ['PARSE-S2/T3']),
        ('PARSE-S2/T4 is not', ['PARSE-S2']),
        ('g-14 rule 14', []),
    ],
)
def test_the_code_of_a_term_is_found_as_a_whole_word(
    register: _Register, text: str, cited: list[str]
) -> None:
    for code in ('G-14', 'C++', '(b)', 'A.1', 'A.1.2', 'Rule 14', 'PARSE-S2/T3'):
        register.term(code)
    assert cited_codes(text, register.states()) == cited


def test_the_program_is_named_when_one_of_two_terms_is_voided_or_damaged(
    register: _Register,
) -> None:
    for program in ('LEXER', 'EMIT'):
        register.open(program, 'Zorb')
    fields = {'code': 'G-14', 'name': 'No token', 'where': 'docs/lexer.md'}
    damaged = register.path(register.add('term', program='EMIT', **fields), 'EMIT')
    damaged.write_bytes(damaged.read_bytes().replace(b'register/v1', b'register/v2'))
    register.add('term', program='LEXER', **fields)
    register.add('correction', program='LEXER', replaces='G-14', reason='Gone.')
    register.term('G-14')
    found = legend_of_text(register.states(), Rules(), CLOCK, 'See G-14.')
    assert found.text.splitlines()[:3] == [
        f'- G-14 (program EMIT): its entry cannot be read (`entries/{damaged.name}`).',
        '- G-14 \u2014 No token (program LEXER): voided. Gone.',
        '- G-14 \u2014 No comma (program PARSE): Defined in docs/grammar.md.',
    ]


def test_no_program_leaves_nothing_to_look_for() -> None:
    assert cited_codes('PARSE-D1', []) == []
    found = legend_of_text([], Rules(), CLOCK, 'PARSE-D1')
    assert found.complete
    assert found.text.count('\n') == 1
    assert 'no program' in found.text


def test_a_voided_term_is_still_looked_for(register: _Register) -> None:
    register.term('G-14')
    register.add('correction', replaces='G-14', reason='The rule is gone.')
    found = legend_of_text(register.states(), Rules(), CLOCK, 'See G-14.')
    assert found.complete
    assert '- G-14 \u2014 No comma: voided. The rule is gone.' in found.text.splitlines()
    assert '1 term.' in found.text


def test_two_programs_that_hold_one_term_give_a_line_each(register: _Register) -> None:
    register.open('LEXER', 'Lexer cleanup')
    register.term('G-14')
    register.add('term', program='LEXER', code='G-14', name='No token', where='docs/lexer.md')
    found = legend_of_text(register.states(), Rules(), CLOCK, 'See G-14.')
    lines = [line for line in found.text.splitlines() if line.startswith('- G-14')]
    assert lines == [
        '- G-14 \u2014 No token (program LEXER): Defined in docs/lexer.md.',
        '- G-14 \u2014 No comma (program PARSE): Defined in docs/grammar.md.',
    ]
    text = register.legend('G-14')
    assert '### G-14 \u2014 No token (program LEXER)' in text.splitlines()
    assert '### G-14 \u2014 No comma (program PARSE)' in text.splitlines()
    assert 'LEXER, PARSE' in found.text
    assert '1 term.' in found.text


def test_a_missing_code_comes_after_the_known_ones_wherever_it_is_cited(
    register: _Register,
) -> None:
    register.decision()
    register.series()
    text = 'PARSE-D9 comes first, then PARSE-D1 and PARSE-S1.'
    lines = legend_of_text(register.states(), Rules(), CLOCK, text).text.splitlines()
    starts = [line.removeprefix('- ')[:8] for line in lines if line]
    assert starts[:3] == ['PARSE-D1', 'PARSE-S1', 'PARSE-D9']


# What a code stands for


def test_a_decision_shows_every_answer_with_the_ids_a_correction_names(
    register: _Register,
) -> None:
    asked = register.decision()
    sent_back = register.add('answer', decision='PARSE-D1', outcome='returned', words='Too long.')
    rewritten = register.add(
        'correction', replaces='PARSE-D1', reason='In plain words.', entry=_question()
    )
    first = register.answer('a', 'The old.')
    second = register.answer('b', 'The new.', words='Change it.\n\nIt is time.')

    text = register.legend('PARSE-D1')

    lines = text.splitlines()
    assert 'How it stands: answered, (b) The new.' in lines
    start = lines.index(f'- 2026-12-01: asked. (`{asked}`)')
    assert lines[start + 1 : start + 11] == [
        f'- 2026-12-01: returned by you. (`{sent_back}`)',
        '  - Your words: Too long.',
        f'- 2026-12-01: corrected. In plain words. (`{rewritten}`)',
        f'- 2026-12-01: answered, (a) The old. (`{first}`)',
        '  - Your words: Yes.',
        f'- 2026-12-01: answer changed to (b) The new. (`{second}`)',
        '  - Your words: Change it.',
        '',
        '    It is time.',
        '',
    ]


def test_an_open_decision_says_that_it_is_open(register: _Register) -> None:
    register.decision()
    assert 'How it stands: open, first asked 2026-12-01.' in register.legend('PARSE-D1')
    found = legend_of_text(register.states(), Rules(), CLOCK, 'See PARSE-D1.')
    line = '- PARSE-D1 \u2014 Form of a rule: open, first asked 2026-12-01.'
    assert line in found.text.splitlines()


def test_a_code_two_entries_hold_prints_both(register: _Register) -> None:
    ids = [register.decision(name=name) for name in ('Form of a rule', 'Form of a name')]
    text = register.legend('PARSE-D1')
    headings = [line for line in text.splitlines() if line.startswith('### ')]
    assert len(headings) == 2
    assert all(ident in heading for ident, heading in zip(ids, headings, strict=True))


def test_two_entries_that_hold_a_code_do_not_share_what_names_it(register: _Register) -> None:
    series = [register.series(name=name) for name in ('Grammar file', 'Emitter')]
    asked = register.add('decision', code='PARSE-D1', **_question(blocks=['PARSE-S1']))
    register.decision(name='Form of a name')
    answer = register.answer('a', 'The old.')

    first, second = register.legend('PARSE-D1').split('\n### ')[:2]

    assert asked in first
    assert (
        f'Blocks PARSE-S1 \u2014 Grammar file (two entries hold this code; this is `{series[0]}`)'
        in first
    )
    assert series[1] not in first
    assert 'How it stands: answered, (a) The old.' in first
    assert answer in first
    assert 'How it stands: open' in second
    assert answer not in second


def test_a_code_given_twice_is_printed_once(register: _Register) -> None:
    register.series()
    assert register.legend('PARSE-S1', 'PARSE-S1') == register.legend('PARSE-S1')


def test_a_voided_program_says_when_and_why(register: _Register) -> None:
    register.add('correction', replaces='PARSE', reason='Opened under the wrong prefix.')
    found = legend_of_codes(register.states(), Rules(), CLOCK, ['PARSE'], register.root)
    assert found.complete
    assert '### PARSE \u2014 Parser rewrite' in found.text
    assert '- 2026-12-01: voided. Opened under the wrong prefix. (`' in found.text


def test_a_program_whose_entry_cannot_be_read_is_not_a_missing_code(register: _Register) -> None:
    (path,) = (register.root / 'PARSE' / 'entries').iterdir()
    path.write_bytes(b'{')
    found = legend_of_codes(register.states(), Rules(), CLOCK, ['PARSE'], register.root)
    assert not found.complete
    assert f'PARSE: its entry cannot be read (`entries/{path.name}`).' in found.text.splitlines()

    path.unlink()
    (path.parent / f'.{path.stem}.tmp').touch()
    found = legend_of_codes(register.states(), Rules(), CLOCK, ['PARSE'], register.root)
    assert not found.complete
    assert '`PARSE`: a program folder with no `program` entry' in found.text


# A code that was given out and whose entry is not there to read


def _given(register: _Register, code: str, age: int) -> None:
    path = register.root / 'PARSE' / 'codes' / code
    path.parent.mkdir(exist_ok=True)
    path.touch()
    os.utime(path, (CLOCK.timestamp() - age,) * 2)


def _both_forms(register: _Register, code: str) -> list[str]:
    """The one line on CODE in each form of the legend, neither of which is complete."""
    states = register.states()
    lines = []
    for found in (
        legend_of_codes(states, Rules(), CLOCK, [code], register.root),
        legend_of_text(states, Rules(), CLOCK, f'See {code}.'),
    ):
        assert not found.complete
        assert 'does not hold' not in found.text
        (line,) = [line for line in found.text.splitlines() if code in line]
        lines.append(line.removeprefix('- '))
    assert lines[0] == lines[1]
    return lines


def test_a_code_with_no_entry_is_not_a_missing_code(register: _Register) -> None:
    _given(register, 'PARSE-D7', age=300)
    line = _both_forms(register, 'PARSE-D7')[0]
    assert line.startswith('PARSE-D7: given out, and its entry cannot be read. ')
    assert '`PARSE-D7`: a code file with no entry, older than one minute. Repair: ' in line


def test_a_code_given_a_moment_ago_may_be_a_write_in_progress(register: _Register) -> None:
    _given(register, 'PARSE-D7', age=1)
    assert _both_forms(register, 'PARSE-D7')[0] == (
        'PARSE-D7: given out, and its entry cannot be read. The write may be in progress.'
    )


@pytest.mark.parametrize('age', [1, 300], ids=['young', 'old'])
def test_the_files_that_may_hold_a_code_are_named_while_they_cannot_be_opened(
    register: _Register, monkeypatch: pytest.MonkeyPatch, age: int
) -> None:
    held = [register.path(register.decision(f'PARSE-D{number}')).name for number in (1, 2)]
    other = register.path(register.series()).name
    _given(register, 'PARSE-D1', age)
    real = Path.read_bytes

    def refuse(path: Path) -> bytes:
        if path.name in (*held, other):
            raise PermissionError(13, 'held by another program', str(path))
        return real(path)

    monkeypatch.setattr(Path, 'read_bytes', refuse)
    line = _both_forms(register, 'PARSE-D1')[0]
    assert line.startswith('PARSE-D1: given out, and its entry cannot be read. ')
    assert all(f'`entries/{name}`' in line for name in held)
    assert other not in line


def test_a_damaged_term_is_found_with_its_file(register: _Register) -> None:
    path = register.path(register.term('G-14'))
    path.write_bytes(path.read_bytes().replace(b'work-register/v1', b'work-register/v2'))
    line = _both_forms(register, 'G-14')[0]
    assert line == f'G-14: its entry cannot be read (`entries/{path.name}`).'
    found = legend_of_text(register.states(), Rules(), CLOCK, 'See G-14.')
    assert '1 term.' in found.text


# How a thing stands, and what was corrected


def test_a_series_in_full_says_how_it_stands(register: _Register) -> None:
    register.series()
    assert 'How it stands: Planned since 2026-12-01.' in register.legend('PARSE-S1').splitlines()
    register.add('state', series='PARSE-S1', state='active', evidence='example/parser#1')
    assert (
        'How it stands: Active since 2026-12-01 (example/parser#1).'
        in register.legend('PARSE-S1').splitlines()
    )


def test_each_correction_has_a_line_beside_what_it_corrected(register: _Register) -> None:
    series = register.series()
    first, second = (
        register.add('state', series='PARSE-S1', state='active', evidence=f'example/parser#{n}')
        for n in (1, 2)
    )
    renamed = register.add(
        'correction',
        replaces='PARSE-S1',
        reason='A clearer name.',
        entry={'name': 'Grammar', 'summary': 'one file.'},
    )
    state = {'series': 'PARSE-S1', 'state': 'active', 'evidence': 'example/parser#3'}
    fixed = register.add('correction', replaces=first, reason='Wrong number.', entry=state)

    lines = register.legend('PARSE-S1').splitlines()

    start = lines.index(f'- 2026-12-01: series opened. (`{series}`)')
    assert lines[start + 1 : start + 5] == [
        f'- 2026-12-01: active (example/parser#3). (`{first}`)',
        f'  - 2026-12-01: corrected. Wrong number. (`{fixed}`)',
        f'- 2026-12-01: active (example/parser#2). (`{second}`)',
        f'- 2026-12-01: corrected. A clearer name. (`{renamed}`)',
    ]


def test_a_corrected_answer_term_and_program_say_so(register: _Register) -> None:
    register.decision()
    answer = {
        'decision': 'PARSE-D1',
        'outcome': 'chosen',
        'option': 'b',
        'option_text': 'The new.',
        'words': 'The new.',
    }
    wrong = register.answer('a', 'The old.')
    register.term('G-14')
    term = {'code': 'G-14', 'name': 'No comma', 'where': 'docs/rules.md'}
    program = {'name': 'Parser', 'summary': 'A parser.', 'governed_by': 'docs/p.md'}
    for code, replaces, entry in (
        ('PARSE-D1', wrong, answer),
        ('G-14', 'G-14', term),
        ('PARSE', 'PARSE', program),
    ):
        fixed = register.add('correction', replaces=replaces, reason=f'For {code}.', entry=entry)
        line = f'- 2026-12-01: corrected. For {code}. (`{fixed}`)'
        assert line in [found.strip() for found in register.legend(code).splitlines()]


def test_a_code_with_a_line_break_in_it_stays_on_one_line(register: _Register) -> None:
    text = register.legend('Q-7\nQ-8')
    assert text.count('\n') == 1


# The line that says a register has problems


@pytest.fixture
def run(register: _Register, tmp_path: Path) -> Callable[..., Result]:
    def record(kind: str, **fields: object) -> Result:
        source = tmp_path / 'input.json'
        source.write_text(json.dumps(fields), encoding='utf-8')
        return runner.invoke(app, ['record', 'PARSE', kind, '--from', str(source), '--by', 'zed'])

    return record


def test_status_says_it_once_for_each_program_with_problems(register: _Register) -> None:
    for program in ('LEXER', 'EMIT'):
        register.open(program, 'Zorb')
    for program in ('PARSE', 'LEXER'):
        (register.root / program / 'entries' / 'zorb.json').write_bytes(b'{')
    result = runner.invoke(app, ['status'])
    assert result.exit_code == 0, result.output
    lines = result.stderr.splitlines()
    assert len(lines) == 2
    assert 'keel status LEXER' in lines[0]
    assert 'keel status PARSE' in lines[1]
    assert all('1 problem ' in line for line in lines)


def test_the_long_form_says_it_too(register: _Register) -> None:
    (register.root / 'PARSE' / 'entries' / 'zorb.json').write_bytes(b'{')
    result = runner.invoke(app, ['status', 'PARSE', '--all'])
    assert result.stderr.count('keel status PARSE') == 1


def test_a_refused_entry_still_says_that_the_register_has_problems(
    register: _Register, run: Callable[..., Result]
) -> None:
    # The entry is refused because the file that holds what it names is damaged.
    register.path(register.series()).write_bytes(b'{')
    refused = run('state', series='PARSE-S1', state='active', evidence='example/parser#1')
    assert refused.exit_code == 1, refused.output
    assert refused.stderr.count('keel status PARSE') == 1


def test_a_refused_program_that_has_no_folder_says_nothing_of_problems(tmp_path: Path) -> None:
    source = tmp_path / 'input.json'
    source.write_text('{}', encoding='utf-8')
    result = runner.invoke(app, ['record', 'PARSE', 'program', '--from', str(source)])
    assert result.exit_code == 1, result.output
    assert result.stderr == ''


def test_a_folder_that_cannot_be_listed_stops_the_legend(
    register: _Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    listed = Path.iterdir

    def refuse(path: Path):
        if path.name == 'entries':
            raise PermissionError(13, 'Permission denied', str(path))
        return listed(path)

    monkeypatch.setattr(Path, 'iterdir', refuse)
    result = runner.invoke(app, ['legend', 'PARSE'])
    assert result.exit_code == 2, result.output
    assert 'cannot be read' in result.output
