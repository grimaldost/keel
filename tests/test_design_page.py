"""`keel save-reading`, `keel check-design`, and a spec that names its design page (A15).

The pages here are one good page and small named changes to it, so a failing page differs from a
passing one in one thing, and a test compares the whole set of ids that fires. What a test reads in
the output is what the commands promise: the exit code, the ids P1 to P6 as words, the `WARN: `,
`words: ` and `owner: ` lines, and the few words a message must hold.
"""

import hashlib
import importlib.util
import itertools
import json
import re
import subprocess
import sys
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from typer.testing import CliRunner

from keel import __version__, models
from keel.cli import app

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / 'src' / 'keel' / 'templates'

PARTS_HEADER = (
    'Part',
    'What it does',
    'Where it lives',
    'What it reads',
    'Who writes what it reads',
    'Reaches someone who has only what is published?',
)
CHANGES_HEADER = (
    'Today',
    'Becomes',
    'Does the replacement work today?',
    'Question for the owner',
)
OWNERS_HEADER = ('Kind', 'Question for the owner')
OPTIONS_HEADER = ('Option', 'What it gains', 'What it loses')
READING_HEADER = ('Reading', 'Finding', 'What was done')
ANSWERS_HEADER = ('Question', "Answer, in the owner's words", 'Date')
NOTHING_CHANGES = 'Nothing in use changes.'
MARK = ' (recommended)'

Row = tuple[str, ...]
Rows = tuple[Row, ...]

# --- the page -------------------------------------------------------------------


def table_line(cells: Row) -> str:
    return f'| {" | ".join(cells)} |'


def table(header: Row, rows: Rows) -> str:
    return ''.join(f'{table_line(cells)}\n' for cells in (header, ('---',) * len(header), *rows))


# What a page filled from the template may still carry at its top.
GUIDE = """<!--
A cell of a question column holds a question, or `none: ` and the reason. The headings, the column
headers and the fixed words (`yes`, `no`, `not published`, `none:`, `(recommended)`, `folded`,
`refused:`, `Option`, `Nothing in use changes.`) stay in English.
-->"""


def assemble(title: str, sections: dict[str, str]) -> str:
    blocks = [f'# {title}: design\n', f'{GUIDE}\n']
    blocks += [f'## {heading}\n\n{body}' for heading, body in sections.items()]
    return '\n'.join(blocks)


@dataclass(frozen=True)
class Page:
    """The good page: nothing in it is the owner's, and it answers a reading with two findings."""

    title: str = 'Weekly report'
    problem: str = 'The weekly report is copied by hand, and two of the last ten had an old number.'
    steps: str = (
        '1. The team runs `report build` on Monday.\n'
        '2. The command reads the three pages and writes one file.'
    )
    parts: Rows = (
        ('Reader', 'reads the pages', '`src/read.py`', 'three pages', 'the team', 'yes'),
        ('Builder', 'writes the report', '`src/build.py`', 'the rows', 'the reader', 'yes, always'),
    )
    values: str = 'the folder `pages/`, chosen by the project;\n  the file name, chosen by the team'
    decisions: str = '[ADR 4](docs/adr/0004.md), followed;\n  [ADR 7](docs/adr/0007.md), followed'
    current: str = 'src/build.py'
    changes: Rows = (
        ('`report.txt`', '`report.md`', 'yes, it lands here too', 'none: the old name is a link'),
        ('the copy by hand', 'the command', 'yes', 'none: nobody depends on it'),
    )
    under_changes: str = ''
    owners: Rows = (
        ('Money', 'none: no service is paid'),
        ('Credentials or private data', 'none: only public pages are read'),
        ('Public, or hard to undo', 'none: the report stays in the folder'),
        ('One part coming to depend on another', 'none: the parts ship together'),
    )
    options: Rows = (
        ('One command (recommended)', 'one step', 'a second file to keep'),
        ('A checklist', 'nothing to install', 'the copy stays by hand'),
    )
    known: str = 'Ten reports built twice, before and after: no old number in the second ten.'
    # The readings are saved of this same page, so the row says where the change was made.
    reading: Rows = (
        ('1', 'R1', 'folded, in `docs/rules.md`'),
        ('1', 'R2', 'refused: the team already has that page'),
    )
    answers: Rows = ()

    def sections(self) -> dict[str, str]:
        return {
            'Problem': f'{self.problem}\n',
            'How it works': (
                f'{self.steps}\n\n{table(PARTS_HEADER, self.parts)}\n'
                f'- **Values shipped:** {self.values}\n'
                f'- **Earlier decisions on where these parts live:** {self.decisions}\n'
            ),
            'What changes or goes away': (
                f'Current version read: {self.current}\n\n'
                f'{table(CHANGES_HEADER, self.changes)}{self.under_changes}'
            ),
            "What else is the owner's": table(OWNERS_HEADER, self.owners),
            'Options': table(OPTIONS_HEADER, self.options),
            'How we will know': f'{self.known}\n',
            'Reading': table(READING_HEADER, self.reading),
            'Answers': table(ANSWERS_HEADER, self.answers),
        }

    def text(self) -> str:
        return assemble(self.title, self.sections())


def with_section(page: Page, heading: str, body: str | None) -> str:
    """The page with the body of one section replaced, or, for None, without the section."""
    sections = page.sections()
    assert heading in sections
    if body is None:
        del sections[heading]
    else:
        sections[heading] = body
    return assemble(page.title, sections)


def edited(text: str, old: str, new: str) -> str:
    """`text` with its one occurrence of `old` replaced."""
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)


def cell(page: Page, field: str, row: int, column: int, value: str) -> Page:
    """The page with one cell of one table replaced."""
    rows = [list(cells) for cells in getattr(page, field)]
    rows[row][column] = value
    return replace(page, **{field: tuple(tuple(cells) for cells in rows)})


SETTLED = Page()
# The same page before "Reading" has a row: what a reader reads, and what a report is saved for.
UNREAD = replace(SETTLED, reading=())

QUESTION_1 = 'May the old file go before the new one is there?'
QUESTION_2 = 'Who tells the readers that the address changes?'
# The same page with two questions, one in each of the tables that can hold one.
ASKING = replace(
    cell(SETTLED, 'owners', 2, 1, QUESTION_2),
    changes=(
        ('`report.txt`', '`report.md`', 'no, it comes a release later', QUESTION_1),
        SETTLED.changes[1],
    ),
)
ANSWER_ROWS: Rows = (
    (QUESTION_1, 'Yes, nobody opens it in between.', '2026-03-02'),
    (QUESTION_2, 'I do, on the first Monday.', '2026-03-02'),
    ('Option', 'One command, as proposed', '2026-03-02'),
)
ANSWERED = replace(ASKING, answers=ANSWER_ROWS)


def without(rows: Rows, index: int) -> Rows:
    return rows[:index] + rows[index + 1 :]


# --- the reader's report ----------------------------------------------------------


def report(findings: int = 2, note: str = 'first') -> str:
    """A report in the form the reader gives. Another note makes another text."""
    lines = [f'My own arrangement ({note}): one part reads and one writes. I opened the page.', '']
    for number in range(1, findings + 1):
        lines += [f'R{number}. The part number {number} has no file, so it cannot run.', '']
    noun = 'finding' if findings == 1 else 'findings'
    return '\n'.join([*lines, f'DESIGN-READING: {findings} {noun}']) + '\n'


# --- the commands -----------------------------------------------------------------


def one_line(text: str) -> str:
    """`text` with each run of white space, line breaks included, as one space."""
    return ' '.join(text.split())


@dataclass(frozen=True)
class Outcome:
    code: int
    output: str

    @property
    def lines(self) -> list[str]:
        return [line.rstrip() for line in self.output.splitlines() if line.strip()]

    @property
    def ids(self) -> set[str]:
        """The ids of the page's rules, wherever a line names them."""
        return set(re.findall(r'\bP[1-6]\b', self.output))

    def faults(self, rule: str) -> list[str]:
        """The violations of one rule: a line for each."""
        named = [line for line in self.lines if re.search(rf'\b{rule}\b', line)]
        return [line for line in named if line not in self.warnings]

    @property
    def prose(self) -> str:
        return one_line(self.output)

    @property
    def warnings(self) -> list[str]:
        return [line for line in self.lines if line.startswith('WARN: ')]

    @property
    def length_warnings(self) -> list[str]:
        return [line for line in self.warnings if re.search(r'\b1,?500\b', line)]

    @property
    def reading_warnings(self) -> list[str]:
        return [line for line in self.warnings if line not in self.length_warnings]

    @property
    def owner_lines(self) -> list[str]:
        return [line for line in self.lines if line.startswith('owner: ')]

    @property
    def words(self) -> int:
        """The number of the one `words: ` line."""
        counts = [line for line in self.lines if line.startswith('words: ')]
        assert len(counts) == 1, self.output
        assert re.fullmatch(r'words: \d+', counts[0]), self.output
        return int(counts[0].removeprefix('words: '))


def keel(*args: object, given: bytes | None = None, ledger: Path | None = None) -> Outcome:
    env = {} if ledger is None else {'KEEL_GATE_LEDGER': str(ledger)}
    result = runner.invoke(app, [str(arg) for arg in args], input=given, env=env)
    # An unknown command exits with 2 as well, so the exit code alone would not tell them apart.
    assert 'No such command' not in result.output, result.output
    assert result.exception is None or isinstance(result.exception, SystemExit), result.exception
    return Outcome(result.exit_code, result.output)


def before_its_rows(raw: bytes, number: int) -> bytes:
    """The page as it was before "Reading" got the rows of this reading, or of a later one."""
    above, heading, rest = raw.partition(b'## Reading')
    section, following, below = rest.partition(b'\n## ')
    kept = [
        line
        for line in section.split(b'\n')
        if (row := re.match(rb'[\s|]*(\d+)\s*\|', line)) is None or int(row[1]) < number
    ]
    return above + heading + b'\n'.join(kept) + following + below


@dataclass(frozen=True)
class Desk:
    """A folder with a page and the readings saved beside it."""

    folder: Path
    stem: str = 'page'

    @property
    def page(self) -> Path:
        return self.folder / f'{self.stem}.md'

    def write(self, page: Page | str | bytes) -> 'Desk':
        text = page.text() if isinstance(page, Page) else page
        self.folder.mkdir(parents=True, exist_ok=True)
        self.page.write_bytes(text if isinstance(text, bytes) else text.encode('utf-8'))
        return self

    @property
    def next_reading(self) -> int:
        """The number that the next report gets: one more than the highest one saved."""
        name = re.compile(rf'{re.escape(self.stem)}\.reading(?:-r(\d+))?\.md')
        saved = [match for file in self.folder.iterdir() if (match := name.fullmatch(file.name))]
        return 1 + max((int(match[1] or 1) for match in saved), default=0)

    def save_as_it_stands(self, text: str) -> Outcome:
        """Save a report whose file is outside the page's folder."""
        source = self.folder.parent / f'{self.folder.name}-report.txt'
        source.write_bytes(text.encode('utf-8'))
        return keel('save-reading', self.page, source)

    def save(self, text: str) -> Outcome:
        """Save a report in the order the guide gives: first the save, then its rows.

        A page is written here with the rows that answer the report, so they are taken out for the
        save and put back after it. The command leaves the page as it found it.
        """
        written = self.page.read_bytes()
        unanswered = before_its_rows(written, self.next_reading)
        self.page.write_bytes(unanswered)
        outcome = self.save_as_it_stands(text)
        assert self.page.read_bytes() == unanswered
        self.page.write_bytes(written)
        return outcome

    def read(self, findings: int = 2, note: str = 'first') -> 'Desk':
        """A reading of the page as it stands but for the rows that answer it, saved."""
        outcome = self.save(report(findings, note))
        assert outcome.code == 0, outcome.output
        return self

    def check(self) -> Outcome:
        return keel('check-design', self.page)

    def files(self) -> dict[str, bytes]:
        return {path.name: path.read_bytes() for path in self.folder.iterdir()}

    def saved(self, name: str = 'page.reading.md') -> str:
        return (self.folder / name).read_bytes().decode('utf-8')

    def header(self, field: str, name: str = 'page.reading.md') -> str:
        """The sha256 in the first line of a saved reading, or in its second."""
        line = self.saved(name).split('\n')[{'Parts-hash': 0, 'Answers': 1}[field]]
        match = re.fullmatch(rf'{field}: ([0-9a-f]{{64}})', line)
        assert match is not None, line
        return match.group(1)


@pytest.fixture(scope='module')
def places(tmp_path_factory) -> Iterator[Path]:
    # One temporary folder for the module: making one for each test takes longer than the tests.
    base = tmp_path_factory.mktemp('desks')
    return (base / f'desk-{number}' for number in itertools.count())


@pytest.fixture
def desk(places) -> Desk:
    folder = next(places) / 'design'
    folder.mkdir(parents=True)
    return Desk(folder)


def assert_fires(outcome: Outcome, *ids: str) -> None:
    assert outcome.code == 1, outcome.output
    assert outcome.ids == set(ids), outcome.output
    assert not outcome.owner_lines, outcome.output
    assert outcome.words > 0


def assert_passes(
    outcome: Outcome, owner: str, unanswered: Iterable[str] = (), *, warns: bool = False
) -> None:
    """Exit 0, the last lines that say who decides, and a warning about the reading or none."""
    assert outcome.code == 0, outcome.output
    assert outcome.owner_lines == [f'owner: {owner}'], outcome.output
    assert outcome.words > 0
    after = outcome.lines[outcome.lines.index(f'owner: {owner}') + 1 :]
    expected = list(unanswered)
    assert len(after) == len(expected), outcome.output
    for line, question in zip(after, expected, strict=True):
        assert one_line(question) in one_line(line), outcome.output
    assert bool(outcome.reading_warnings) is warns, outcome.output


def assert_says(text: str, *words: str) -> None:
    """Each of these words is in `text`, in any case."""
    missing = [word for word in words if word.lower() not in text.lower()]
    assert not missing, (missing, text)


def assert_asks_both(outcome: Outcome) -> None:
    """`owner: yes` with both questions, in the order of the page.

    With the Option row missing too, the spec leaves open whether `Option` is listed after them.
    """
    listed = [QUESTION_1, QUESTION_2]
    if 'Option' in outcome.lines[-1]:
        listed.append('Option')
    assert_passes(outcome, 'yes', listed)


# --- the catalogue ----------------------------------------------------------------


def test_the_rules_are_a_catalogue_of_their_own():
    catalogue = getattr(models, 'DESIGN_CHECK_IDS', None)
    assert catalogue == {'P1', 'P2', 'P3', 'P4', 'P5', 'P6'}
    assert models.DOR_CHECK_IDS.isdisjoint(catalogue)
    assert 'A15' in models.DOR_CHECK_IDS
    assert importlib.util.find_spec('keel.design_page') is not None


# --- a page that passes, and who decides --------------------------------------------


def test_a_page_with_no_question_is_not_the_owners(desk):
    assert_passes(desk.write(SETTLED).read().check(), 'no')


def test_a_page_goes_to_the_owner_until_its_answers_are_written(desk):
    assert_asks_both(desk.write(ASKING).read().check())
    assert_passes(desk.write(ANSWERED).check(), 'answered')


@pytest.mark.parametrize(
    ('row', 'missing'),
    [
        pytest.param(0, QUESTION_1, id='first-question'),
        pytest.param(1, QUESTION_2, id='second-question'),
        pytest.param(2, 'Option', id='option'),
    ],
)
@pytest.mark.parametrize('lack', ['row', 'answer', 'date', 'both'])
def test_an_answer_counts_only_when_its_answer_and_its_date_are_filled(desk, row, missing, lack):
    if lack == 'row':
        page = replace(ANSWERED, answers=without(ANSWER_ROWS, row))
    else:
        page = ANSWERED
        for column in {'answer': (1,), 'date': (2,), 'both': (1, 2)}[lack]:
            page = cell(page, 'answers', row, column, '')
    assert_passes(desk.write(page).read().check(), 'yes', [missing])


def test_answer_rows_that_hold_only_the_questions_leave_the_page_with_the_owner(desk):
    rows = tuple((question, '', '') for question, _, _ in ANSWER_ROWS)
    assert_asks_both(desk.write(replace(ASKING, answers=rows)).read().check())


def test_a_question_matches_its_answer_with_white_space_collapsed(desk):
    spaced = QUESTION_1.replace(' ', '   ')
    desk.write(cell(ANSWERED, 'answers', 0, 0, spaced)).read()
    assert_passes(desk.check(), 'answered')
    assert_passes(desk.write(cell(ANSWERED, 'changes', 0, 3, spaced)).check(), 'answered')


def test_a_changed_question_needs_a_new_answer(desk):
    changed = QUESTION_1.replace('the old file', 'the old folder')
    outcome = desk.write(cell(ANSWERED, 'changes', 0, 3, changed)).read().check()
    assert_passes(outcome, 'yes', [changed], warns=True)
    assert_warns_once(outcome, '"Answers", row 1')


def test_the_answers_may_come_in_any_order(desk):
    desk.write(ANSWERED).read()
    for rows in itertools.permutations(ANSWER_ROWS):
        assert_passes(desk.write(replace(ANSWERED, answers=rows)).check(), 'answered')


def test_a_choice_recorded_on_a_page_with_no_question_asks_for_nothing(desk):
    page = replace(SETTLED, answers=(('Option', 'One command', '2026-03-02'),))
    assert_passes(desk.write(page).read().check(), 'no')


DATE = '2026-03-02'


@pytest.mark.parametrize(
    ('asked', 'written'),
    [
        pytest.param('May the **old** file go?', 'May the old file go?', id='strong'),
        pytest.param('_May the old file go?_', 'May the old file go?', id='underscore'),
        pytest.param('May the old file go?', '_May the old file go?_', id='in-the-answer'),
        pytest.param('May `report.txt` go?', 'May report.txt go?', id='code-marks'),
        pytest.param('May the team\u2019s file go?', "May the team's file go?", id='apostrophe'),
        pytest.param('May the \u201cold\u201d file go?', 'May the "old" file go?', id='quotes'),
        pytest.param("May the 'old' file go?", 'May the \u2018old\u2019 file go?', id='single'),
    ],
)
def test_a_question_matches_its_answer_whatever_its_emphasis_code_or_quotes(desk, asked, written):
    page = cell(cell(ANSWERED, 'changes', 0, 3, asked), 'answers', 0, 0, written)
    assert_passes(desk.write(page).read().check(), 'answered')


def assert_warns_once(outcome: Outcome, *words: str) -> str:
    """One warning about the page, not its length, with these words in it."""
    assert len(outcome.reading_warnings) == 1, outcome.output
    assert_says(outcome.reading_warnings[0], *words)
    return outcome.reading_warnings[0]


@pytest.mark.parametrize(
    ('row', 'missing'), [(0, QUESTION_1), (2, 'Option')], ids=['question', 'option']
)
def test_a_date_with_no_digit_leaves_the_question_unanswered_and_warns(desk, row, missing):
    outcome = desk.write(cell(ANSWERED, 'answers', row, 2, 'when he is back')).read().check()
    assert_passes(outcome, 'yes', [missing], warns=True)
    warning = assert_warns_once(outcome, 'Answers', 'date')
    assert row + 1 in numbers(warning) or missing in warning, outcome.output


def test_a_choice_with_no_digit_in_its_date_is_not_judged_and_warns(desk):
    page = replace(SETTLED, answers=(('Option', 'A checklist', 'soon'),))
    outcome = desk.write(page).read().check()
    assert_passes(outcome, 'no', warns=True)
    assert_warns_once(outcome, 'Answers', 'date')


def test_a_date_in_words_counts_and_one_with_no_answer_does_not_warn(desk):
    page = cell(cell(ANSWERED, 'answers', 0, 2, 'March 2'), 'answers', 1, 1, '')
    outcome = desk.write(cell(page, 'answers', 1, 2, 'soon')).read().check()
    assert_passes(outcome, 'yes', [QUESTION_2])


@pytest.mark.parametrize('answer', ['<waiting for him>', '&nbsp;', '<br>'])
def test_an_answer_with_no_text_is_not_an_answer(desk, answer):
    # P1 does not look in "Answers", so the page waits for the owner and does not fail.
    outcome = desk.write(cell(ANSWERED, 'answers', 0, 1, answer)).read().check()
    assert_passes(outcome, 'yes', [QUESTION_1])


# --- P1 ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ('heading', 'may_follow'),
    [
        ('Problem', set()),
        ('How it works', {'P2', 'P6'}),
        ('What changes or goes away', {'P3', 'P6'}),
        ("What else is the owner's", {'P4', 'P6'}),
        ('Options', {'P5', 'P6'}),
        ('How we will know', set()),
        ('Reading', {'P6'}),
        ('Answers', set()),
    ],
)
def test_a_missing_section_fires_p1(desk, heading, may_follow):
    # The rule that reads the section may fire with P1, and P6 where the hash covers the section.
    desk.write(SETTLED).read().read(0, 'second').write(with_section(SETTLED, heading, None))
    outcome = desk.check()
    assert outcome.code == 1, outcome.output
    assert 'P1' in outcome.ids, outcome.output
    assert outcome.ids <= {'P1'} | may_follow, outcome.output
    assert outcome.words > 0


@pytest.mark.parametrize('text', ['', '# Weekly report: design\n'], ids=['empty', 'title-alone'])
def test_a_page_with_no_section_is_judged_and_not_a_failure_to_run(desk, text):
    outcome = desk.write(text).check()
    assert outcome.code == 1, outcome.output
    assert 'P1' in outcome.ids, outcome.output
    assert outcome.words == len(text.split())


@pytest.mark.parametrize('heading', ['Problem', 'How we will know'])
def test_a_section_with_no_text_fires_p1(desk, heading):
    assert_fires(desk.write(with_section(SETTLED, heading, '')).read().check(), 'P1')


@pytest.mark.parametrize('heading', ['Problem', 'How we will know'])
def test_a_heading_in_other_words_fires_p1(desk, heading):
    text = edited(SETTLED.text(), f'## {heading}\n', '## Contexto\n')
    assert_fires(desk.write(text).read().check(), 'P1')


@pytest.mark.parametrize(
    ('line', 'written'),
    [
        pytest.param(
            "## What else is the owner's",
            '## What else is the owner\u2019s',
            id='curly-apostrophe-in-a-heading',
        ),
        pytest.param(
            table_line(ANSWERS_HEADER),
            table_line(ANSWERS_HEADER).replace("'", '\u2019'),
            id='curly-apostrophe-in-a-column-header',
        ),
        pytest.param('## Options', ' ## Options', id='one-space-before'),
        pytest.param('## Options', '   ## Options', id='three-spaces-before'),
        pytest.param('## Options', '## Options ##', id='closing-marks'),
    ],
)
def test_a_heading_in_another_usual_form_is_the_same_heading(desk, line, written):
    text = edited(ANSWERED.text(), f'\n{line}\n', f'\n{written}\n')
    assert_passes(desk.write(text).read().check(), 'answered')


def test_four_spaces_before_it_leave_no_heading(desk):
    text = edited(SETTLED.text(), '## How we will know\n', '    ## How we will know\n')
    assert_fires(desk.write(text).read().check(), 'P1')


PROBLEM_PLACEHOLDER = '<What is wrong today, for whom, with the evidence. No solution here.>'


@pytest.mark.parametrize(
    'changes',
    [
        pytest.param({'title': '<name>'}, id='title'),
        pytest.param({'problem': PROBLEM_PLACEHOLDER}, id='problem'),
        pytest.param(
            {'problem': f'{SETTLED.problem}\n\n{PROBLEM_PLACEHOLDER}'}, id='under-a-filled-section'
        ),
        pytest.param(
            {'steps': '<The steps, in order, as someone using it sees them.>'}, id='steps'
        ),
        pytest.param(
            {
                'values': '<each default, and whose it is; a personal limit, path or preference '
                'is never a default>'
            },
            id='values',
        ),
        pytest.param(
            {'decisions': '<each by link, followed or asked to change; or none>'}, id='decisions'
        ),
        pytest.param(
            {
                'known': '<The problem reproduced before and after, and the number that accepts '
                'the result.>'
            },
            id='how-we-will-know',
        ),
    ],
)
def test_a_placeholder_of_the_template_fires_p1(desk, changes):
    assert_fires(desk.write(replace(SETTLED, **changes)).read().check(), 'P1')


def test_the_placeholder_of_the_version_read_fires_p1(desk):
    # `<paths>` names no path either, so P3 may fire with it.
    outcome = desk.write(replace(SETTLED, current='<paths>')).read().check()
    assert outcome.code == 1, outcome.output
    assert 'P1' in outcome.ids, outcome.output
    assert outcome.ids <= {'P1', 'P3'}, outcome.output


def test_other_text_between_angle_brackets_is_not_a_placeholder(desk):
    problem = f'{SETTLED.problem} See <https://example.org/notes> and `report build <week>`.'
    assert_passes(desk.write(replace(SETTLED, problem=problem)).read().check(), 'no')


# What a page may still hold where something is to be written: a mark, and text in brackets.
HOLE = 'TBD, <what it is>'
UNFINISHED = {
    'title': replace(SETTLED, title=HOLE),
    'problem': replace(SETTLED, problem=f'{SETTLED.problem} {HOLE}'),
    'steps': replace(SETTLED, steps=f'{SETTLED.steps}\n3. {HOLE}'),
    'parts': cell(SETTLED, 'parts', 0, 1, f'reads {HOLE}'),
    'values': replace(SETTLED, values=f'{SETTLED.values}\n  {HOLE}'),
    'decisions': replace(SETTLED, decisions=f'{SETTLED.decisions}\n  {HOLE}'),
    'version-read': replace(SETTLED, current=f'src/build.py, {HOLE}'),
    'changes': cell(SETTLED, 'changes', 0, 1, f'a file, {HOLE}'),
    'owners': cell(SETTLED, 'owners', 0, 1, f'none: no service is paid, {HOLE}'),
    'options': cell(SETTLED, 'options', 1, 2, f'the copy, {HOLE}'),
    'how-we-will-know': replace(SETTLED, known=f'{SETTLED.known} {HOLE}'),
    'reading': cell(SETTLED, 'reading', 0, 2, f'folded, {HOLE}'),
    'another-section': f'{SETTLED.text()}\n## Appendix\n\nThe rest is {HOLE}\n',
}


@pytest.mark.parametrize('place', UNFINISHED)
def test_p1_looks_for_what_is_not_finished_in_the_title_and_in_every_section(desk, place):
    outcome = desk.write(UNFINISHED[place]).read().check()
    assert_fires(outcome, 'P1')
    # It quotes both, and says that code is the place for what is only quoted.
    assert_says(' '.join(outcome.faults('P1')), 'TBD', '<what it is>', 'code')


@pytest.mark.parametrize(
    ('text', 'mark'),
    [
        pytest.param('FIXME', 'FIXME', id='fixme'),
        pytest.param('Two of the last ???', '???', id='question-marks'),
        pytest.param('TODO', 'TODO', id='todo'),
        pytest.param('TODO: count them', 'TODO', id='todo-and-a-colon'),
        pytest.param('TODO\nand the rest of the paragraph', 'TODO', id='todo-that-ends-a-line'),
        pytest.param('TODO `report.txt` too', 'TODO', id='todo-before-code'),
        pytest.param('Old numbers. # TODO count them', 'TODO', id='todo-as-a-comment-of-code'),
    ],
)
def test_the_marks_of_unfinished_text_fire_p1_where_a3_refuses_them(desk, text, mark):
    page = replace(SETTLED, problem=f'{SETTLED.problem}\n\n{text}')
    outcome = desk.write(page).read().check()
    assert_fires(outcome, 'P1')
    assert len(outcome.faults('P1')) == 1, outcome.output
    assert mark in outcome.faults('P1')[0], outcome.output


@pytest.mark.parametrize(
    'text',
    [
        pytest.param('<limit>', id='one-word'),
        pytest.param('<Who pays for it>', id='capital-letter'),
        pytest.param('<\u00e1rea nova>', id='a-letter-of-another-script'),
        pytest.param('The number is <the number\nof old pages>.', id='over-two-lines'),
        pytest.param('It stops at <the limit -> the rest>.', id='past-an-arrow'),
        pytest.param('<details of the plan>', id='begins-with-the-name-of-an-element'),
        pytest.param('<a limit of ten>', id='begins-with-the-name-of-a-short-element'),
    ],
)
def test_text_in_angle_brackets_fires_p1(desk, text):
    page = replace(SETTLED, problem=f'{SETTLED.problem}\n\n{text}')
    outcome = desk.write(page).read().check()
    assert_fires(outcome, 'P1')
    assert len(outcome.faults('P1')) == 1, outcome.output


FINISHED = {
    'elements': (
        '<details>\n<summary>The ten</summary>\n\nTwo were wrong.<br>One<br/> of them<br /> twice.'
        '\n\n</details>\n\n<details open>\n<summary>More</summary>\n\nPress <kbd>Enter</kbd> on '
        '<a href="notes.md">the notes</a>.\n\n<img src="old.png" alt="the old file">\n\n</details>'
    ),
    'addresses': 'See <https://example.org/notes>, or write to <team@example.org>.',
    'no-bracket-that-closes': (
        'The limit is a <limit\nthat nobody set.\n\nA mark > closes nothing here. It stops at '
        '<limit, and the reader -> the writer, or the reader => the writer.\n\nIt is a < b > c.'
    ),
    'code-and-comments': (
        'It prints `report build <week>`, `TBD`, `???` and `TODO`.\n\n```\nFIXME: <the week>\n'
        '# TODO count\n```\n\n<!-- TBD: <the week> -->'
    ),
    'words': 'TODO o time copia. A todo list, tbd, is that so?? Two of the ten were wrong.',
}


@pytest.mark.parametrize('kind', FINISHED)
def test_a_page_that_only_looks_unfinished_passes(desk, kind):
    page = replace(SETTLED, problem=f'{SETTLED.problem}\n\n{FINISHED[kind]}')
    if kind == 'no-bracket-that-closes':
        # And none that closes it in the same cell.
        page = cell(cell(page, 'options', 1, 1, 'nothing, <old'), 'options', 1, 2, 'the> copy')
    assert_passes(desk.write(page).read().check(), 'no')


def test_a_mark_with_a_backslash_before_it_opens_no_brackets(desk):
    page = replace(SETTLED, problem=rf'{SETTLED.problem} It prints \<name>, and not a name.')
    assert_passes(desk.write(page).read().check(), 'no')


def test_p1_does_not_look_in_the_answers(desk):
    page = cell(ANSWERED, 'answers', 0, 1, 'Yes. The day is TBD, <he says it later>.')
    assert_passes(desk.write(page).read().check(), 'answered')


# --- what is not text ----------------------------------------------------------------


@pytest.mark.parametrize(
    ('page', 'ids'),
    [
        pytest.param(cell(SETTLED, 'parts', 1, 1, '<br>'), 'P2', id='cell-of-a-tag'),
        pytest.param(cell(SETTLED, 'parts', 1, 1, '<kbd></kbd>'), 'P2', id='cell-of-two-tags'),
        pytest.param(cell(SETTLED, 'options', 1, 2, '&nbsp;'), 'P5', id='cell-of-a-space'),
        # Text in brackets is refused by itself too.
        pytest.param(cell(SETTLED, 'parts', 1, 1, '<what it does>'), 'P1 P2', id='cell-to-fill'),
        pytest.param(
            cell(SETTLED, 'changes', 1, 3, '<what is lost?>'), 'P1 P3', id='question-to-fill'
        ),
        pytest.param(
            cell(SETTLED, 'changes', 1, 3, 'none: <br> <br> <br>'), 'P3', id='reason-of-tags'
        ),
        pytest.param(
            cell(SETTLED, 'changes', 1, 3, 'none: too new <br>'), 'P3', id='two-words-and-a-tag'
        ),
        pytest.param(
            cell(SETTLED, 'owners', 0, 1, 'none: &nbsp; &nbsp; &nbsp;'), 'P4', id='of-spaces'
        ),
        pytest.param(
            cell(SETTLED, 'changes', 1, 3, 'none: <nobody uses it>'), 'P1 P3', id='reason-to-fill'
        ),
        pytest.param(
            cell(SETTLED, 'reading', 1, 2, 'refused: <br>'), 'P6', id='reason-of-a-refusal'
        ),
        pytest.param(
            replace(
                SETTLED,
                changes=(),
                under_changes=f'\n{NOTHING_CHANGES}\n',
                current='none: <br> <br> <br>',
            ),
            'P3',
            id='reason-for-no-version-read',
        ),
        pytest.param(replace(SETTLED, problem='<br>'), 'P1', id='section-of-a-tag'),
        pytest.param(replace(SETTLED, known='&nbsp;\n\n<br>'), 'P1', id='section-of-spaces'),
        pytest.param(
            replace(SETTLED, problem='<details>\n\n</details>'), 'P1', id='section-of-two-tags'
        ),
    ],
)
def test_a_tag_brackets_or_a_space_in_code_is_not_text(desk, page, ids):
    assert_fires(desk.write(page).read().check(), *ids.split())


def test_an_image_is_text(desk):
    page = cell(SETTLED, 'changes', 0, 0, '<img src="old.png">')
    page = replace(cell(page, 'changes', 0, 1, '<img src="new.png">'), known='<img src="ten.png">')
    assert_passes(desk.write(page).read().check(), 'no')


def test_a_tag_beside_text_takes_nothing_from_it(desk):
    page = cell(SETTLED, 'changes', 1, 3, 'none:<br>nobody uses it')
    page = cell(page, 'parts', 1, 1, 'writes<br>the report')
    assert_passes(desk.write(page).read().check(), 'no')


@pytest.mark.parametrize('body', ['', table(ANSWERS_HEADER, ())], ids=['nothing', 'header'])
def test_answers_may_be_empty(desk, body):
    assert_passes(desk.write(with_section(SETTLED, 'Answers', body)).read().check(), 'no')


@pytest.mark.parametrize('body', ['', table(READING_HEADER, ())], ids=['nothing', 'header'])
def test_reading_may_be_empty_when_every_reading_has_no_finding(desk, body):
    desk.write(with_section(SETTLED, 'Reading', body)).read(0)
    assert_passes(desk.check(), 'no')
    assert_passes(desk.read(0, 'second').check(), 'no')


@pytest.mark.parametrize('body', ['', table(READING_HEADER, ())], ids=['nothing', 'header'])
def test_reading_may_not_be_empty_when_a_reading_has_findings(desk, body):
    # The finding has no row, which is P6; the empty section may fire P1 as well.
    desk.write(with_section(SETTLED, 'Reading', body)).read(1).read(0, 'second')
    outcome = desk.check()
    assert outcome.code == 1, outcome.output
    assert 'P6' in outcome.ids, outcome.output
    assert outcome.ids <= {'P1', 'P6'}, outcome.output


# --- no line of a table is lost ------------------------------------------------------


@dataclass(frozen=True)
class Owned:
    """A section that holds a table: the rule that owns it, and one more good row for it."""

    heading: str
    field: str
    header: Row
    rule: str
    row: Row


OWNED = (
    Owned(
        'How it works',
        'parts',
        PARTS_HEADER,
        'P2',
        ('Sender', 'mails it', '`src/send.py`', 'the report', 'the builder', 'yes'),
    ),
    Owned(
        'What changes or goes away',
        'changes',
        CHANGES_HEADER,
        'P3',
        ('CSV export', 'nothing', 'no', 'Do you accept losing the export?'),
    ),
    Owned(
        "What else is the owner's",
        'owners',
        OWNERS_HEADER,
        'P4',
        ('Money', 'May the service be paid for?'),
    ),
    Owned('Options', 'options', OPTIONS_HEADER, 'P5', ('A script', 'two steps', 'a file to keep')),
    Owned('Reading', 'reading', READING_HEADER, 'P6', ('1', 'R2', 'folded after all')),
    Owned('Answers', 'answers', ANSWERS_HEADER, 'P5', ('Who mails it?', 'I do.', '2026-03-02')),
)
every_table = pytest.mark.parametrize('owned', OWNED, ids=lambda owned: owned.field)


def under_the_table(page: Page, owned: Owned, lines: str) -> str:
    """The page with these lines put directly under the last row of one table."""
    last = f'{table_line(getattr(page, owned.field)[-1])}\n'
    return edited(page.text(), last, f'{last}{lines}\n')


def line_of(text: str, start: str) -> int:
    """The number, in the file, of the one line that begins so."""
    found = [n for n, line in enumerate(text.split('\n'), 1) if line.startswith(start)]
    assert len(found) == 1, (start, found)
    return found[0]


def numbers(line: str) -> set[int]:
    return {int(number) for number in re.findall(r'(?<![\w.])\d+(?!\w)', line)}


def assert_stray(outcome: Outcome, rule: str, *lines: int) -> None:
    """One violation of the rule for each run, which gives the number of its first line."""
    assert_fires(outcome, rule)
    faults = outcome.faults(rule)
    assert len(faults) == len(lines), outcome.output
    for fault, line in zip(faults, lines, strict=True):
        assert line in numbers(fault), (line, outcome.output)


@every_table
@pytest.mark.parametrize(
    ('lines', 'start'),
    [
        pytest.param('\nROW', 'ROW', id='after-a-blank-line'),
        pytest.param('<!-- one more -->\nROW', 'ROW', id='after-a-comment'),
        pytest.param('BARE', 'BARE', id='no-pipe-at-its-start'),
        pytest.param('\n    ROW', '    ROW', id='indented'),
        pytest.param('And one more, by mail.', 'And one', id='no-pipe-at-all'),
        pytest.param('\n<TABLE><tr><td>one more</td></tr></TABLE>', '<TABLE>', id='html'),
    ],
)
def test_a_line_outside_the_table_of_its_section_is_a_violation(desk, owned, lines, start):
    # The rest of the page passes, so the line is all that is wrong with it.
    row = table_line(owned.row)
    shown = [part.replace('ROW', row).replace('BARE', row[2:]) for part in (lines, start)]
    text = under_the_table(ANSWERED, owned, shown[0])
    outcome = desk.write(text).read().check()
    assert_stray(outcome, owned.rule, line_of(text, shown[1]))


LOSSES = OWNED[1]
LOSS = table_line(LOSSES.row)
OTHER_LOSS = table_line(('the archive', 'nothing', 'no', 'Do you accept losing the archive?'))


def test_a_run_of_stray_lines_is_one_violation_and_two_runs_are_two(desk):
    one = under_the_table(SETTLED, LOSSES, f'\n{LOSS}\n{OTHER_LOSS}')
    assert_stray(desk.write(one).read().check(), 'P3', line_of(one, LOSS))
    two = under_the_table(SETTLED, LOSSES, f'\n{LOSS}\n\n{OTHER_LOSS}')
    outcome = desk.write(two).read(0, 'second').check()
    assert_stray(outcome, 'P3', line_of(two, LOSS), line_of(two, OTHER_LOSS))


def test_the_line_number_is_that_of_the_file_whatever_its_form(desk):
    text = under_the_table(SETTLED, LOSSES, f'\n{LOSS}')
    raw = b'\xef\xbb\xbf' + text.encode().replace(b'\n', b'\r\n')
    assert_stray(desk.write(raw).read().check(), 'P3', line_of(text, LOSS))


@pytest.mark.parametrize(
    ('lines', 'words'),
    [
        pytest.param(f'\n{LOSS}', ('join', 'blank line'), id='row'),
        pytest.param('\nIt prints old | new.', (r'\|', 'code'), id='pipe-that-is-text'),
        pytest.param(
            '\n| Week | Old numbers |\n|---|---|\n| ten | two |',
            ('Problem', 'How we will know', 'Values shipped'),
            id='table-of-another-kind',
        ),
        pytest.param('The export goes too.', ('row', 'blank line'), id='line-with-no-pipe'),
    ],
)
def test_the_message_on_a_stray_line_says_what_to_do_with_it(desk, lines, words):
    outcome = desk.write(under_the_table(SETTLED, LOSSES, lines)).read().check()
    assert_fires(outcome, 'P3')
    (fault,) = outcome.faults('P3')
    assert_says(fault, *words)


def test_a_pipe_in_the_prose_of_a_section_with_a_table_is_a_violation(desk):
    text = replace(SETTLED, steps=f'{SETTLED.steps}\n3. It prints old | new.').text()
    assert_stray(desk.write(text).read().check(), 'P2', line_of(text, '3. It prints'))


@pytest.mark.parametrize(
    'lines',
    [
        pytest.param('\nIt prints `old | new`, and `<table>`.', id='code-span'),
        pytest.param('\n' + r'It prints old \| new.', id='escaped-pipe'),
        pytest.param(f'\n```\n{LOSS}\n```', id='code-block'),
        pytest.param(f'```\n{LOSS}\n```', id='code-block-directly-under'),
        pytest.param(f'~~~\n{LOSS}\n~~~', id='code-block-of-tildes'),
        pytest.param(f'<!--\n{LOSS}\n-->', id='comment'),
        pytest.param('\nA note on the table.', id='text-after-a-blank-line'),
        pytest.param('### Notes', id='heading'),
        pytest.param('- a note', id='list-item'),
        pytest.param('1. a note', id='numbered-item'),
    ],
)
def test_a_line_that_is_no_row_is_left_alone(desk, lines):
    # Under each of the six tables at once.
    text = ANSWERED.text()
    for owned in OWNED:
        last = f'{table_line(getattr(ANSWERED, owned.field)[-1])}\n'
        text = edited(text, last, f'{last}{lines}\n')
    assert_passes(desk.write(text).read().check(), 'answered')


def test_the_labels_and_the_fixed_sentence_may_stand_directly_under_a_table(desk):
    lists = under_the_table(SETTLED, OWNED[0], '- **Values shipped:** none')
    kept = edited(lists, f'\n- **Values shipped:** {SETTLED.values}\n', '\n')
    assert_passes(desk.write(kept).read().check(), 'no')
    label = f'Current version read: {SETTLED.current}'
    moved = edited(under_the_table(SETTLED, LOSSES, label), f'\n{label}\n\n|', '\n|')
    assert_passes(desk.write(moved).read(0, 'second').check(), 'no')
    nothing = replace(SETTLED, changes=(), under_changes=f'{NOTHING_CHANGES}\n')
    assert_passes(desk.write(nothing).read(0, 'third').check(), 'no')


@pytest.mark.parametrize('field', ['problem', 'known'])
def test_a_table_of_another_kind_may_stand_where_no_table_is_owed(desk, field):
    week = table(('Week', 'Old numbers'), (('first', 'two'), ('second', 'none')))
    page = replace(SETTLED, **{field: f'{getattr(SETTLED, field)}\n\n{week}'})
    assert_passes(desk.write(page).read().check(), 'no')


@pytest.mark.parametrize('owned', OWNED[:4], ids=lambda owned: owned.field)
@pytest.mark.parametrize('form', ['other-words', 'no-pipe-at-its-start', 'in-code'])
def test_a_section_with_no_table_of_its_own_is_one_violation(desk, owned, form):
    # And none for the lines that would be stray. P6 may fire too, for a page with no hash.
    header, rows = owned.header, getattr(SETTLED, owned.field)
    written = table(header, rows)
    if form == 'other-words':
        shown = f'{table(("Outra", *header[1:]), rows)}\n{table_line(owned.row)}\n'
    elif form == 'no-pipe-at-its-start':
        shown = ''.join(f'{line[2:]}\n' for line in written.splitlines())
    else:
        shown = f'```\n{written}```\n'
    outcome = desk.write(SETTLED).read().write(edited(SETTLED.text(), written, shown)).check()
    assert outcome.code == 1, outcome.output
    assert outcome.ids - {'P6'} == {owned.rule}, outcome.output
    assert len(outcome.faults(owned.rule)) == 1, outcome.output
    assert 'header' in outcome.faults(owned.rule)[0]


@pytest.mark.parametrize('owned', OWNED[4:], ids=lambda owned: owned.field)
@pytest.mark.parametrize(
    'body',
    [
        pytest.param('ROW\n', id='row-with-no-pipe-at-its-start'),
        pytest.param('ROW\n\nROW\n', id='two-runs'),
        pytest.param('<table><tr><td>one</td></tr></table>\n', id='html'),
    ],
)
def test_a_section_that_may_be_empty_owes_its_table_once_a_line_is_stray(desk, owned, body):
    body = body.replace('ROW', table_line(owned.row)[2:])
    outcome = desk.write(with_section(SETTLED, owned.heading, body)).read(0).check()
    assert_fires(outcome, owned.rule)
    assert len(outcome.faults(owned.rule)) == 1, outcome.output
    assert 'header' in outcome.faults(owned.rule)[0]


@pytest.mark.parametrize('heading', ['Reading', 'Answers'])
@pytest.mark.parametrize(
    'body', ['Nothing yet.\n', 'Nothing yet: `a | b` is code.\n'], ids=['text', 'code']
)
def test_a_section_that_may_be_empty_may_hold_a_sentence(desk, heading, body):
    assert_passes(desk.write(with_section(SETTLED, heading, body)).read(0).check(), 'no')


@every_table
@pytest.mark.parametrize(
    'place',
    ['above-the-headings', 'problem', 'third-level-heading', 'how-we-will-know', 'appendix'],
)
def test_a_table_where_none_is_owed_is_a_violation_of_its_own_rule(desk, owned, place):
    lost = table(owned.header, (owned.row,))
    if place == 'third-level-heading':
        lost = f'### Losses\n\n{lost}'
    if place == 'appendix':
        text = f'{SETTLED.text()}\n## Appendix\n\n{lost}'
    else:
        # At the end of the section above this heading.
        following = {'above-the-headings': 'Problem', 'how-we-will-know': 'Reading'}
        mark = f'\n## {following.get(place, "How it works")}\n'
        text = edited(SETTLED.text(), mark, f'\n{lost}{mark}')
    outcome = desk.write(text).read().check()
    assert_fires(outcome, owned.rule)
    assert len(outcome.faults(owned.rule)) == 1, outcome.output


@every_table
def test_a_table_in_the_section_of_another_is_a_violation_of_its_own_rule(desk, owned):
    # At the end of "Options", or of the section above it for the table of options itself.
    mark = f'\n## {"Options" if owned.field == "options" else "How we will know"}\n'
    lost = table(owned.header, (owned.row,))
    outcome = desk.write(edited(SETTLED.text(), mark, f'\n{lost}{mark}')).read().check()
    assert_fires(outcome, owned.rule)
    assert len(outcome.faults(owned.rule)) == 1, outcome.output


@pytest.mark.parametrize('field', ['values', 'decisions'])
@pytest.mark.parametrize('owned', OWNED[1:], ids=lambda owned: owned.field)
def test_the_table_of_another_section_in_a_list_is_a_violation_of_its_own_rule(desk, owned, field):
    lost = table(owned.header, (owned.row,))
    page = replace(SETTLED, **{field: f'{getattr(SETTLED, field)}\n\n{lost}'})
    outcome = desk.write(page).read().check()
    assert_fires(outcome, owned.rule)
    assert len(outcome.faults(owned.rule)) == 1, outcome.output


def test_a_second_table_under_a_third_level_heading_of_its_section_is_read(desk):
    more = f'\n### Losses\n\n{table(CHANGES_HEADER, (LOSSES.row,))}'
    page = replace(SETTLED, under_changes=more, answers=ANSWER_ROWS[2:])
    assert_passes(desk.write(page).read().check(), 'yes', [LOSSES.row[-1]])


# --- the cells of a row ----------------------------------------------------------------


@every_table
def test_a_pipe_in_code_ends_the_cell(desk, owned):
    # In a cell of words, with a row of the good page around it.
    column = {'owners': 1, 'reading': 2, 'answers': 1}.get(owned.field, 1)
    value = f'{getattr(ANSWERED, owned.field)[1][column]}, as in `a|b`'
    outcome = desk.write(cell(ANSWERED, owned.field, 1, column, value)).read().check()
    assert_fires(outcome, owned.rule)


@every_table
def test_a_second_pipe_at_the_start_of_a_row_makes_an_empty_cell(desk, owned):
    row = table_line(getattr(ANSWERED, owned.field)[1])
    outcome = desk.write(edited(ANSWERED.text(), row, f'|{row}')).read().check()
    assert_fires(outcome, owned.rule)


def test_a_second_pipe_at_the_end_of_a_row_makes_an_empty_cell(desk):
    row = table_line(SETTLED.changes[1])
    assert_fires(desk.write(edited(SETTLED.text(), row, f'{row}|')).read().check(), 'P3')


@pytest.mark.parametrize(
    'line', [table_line(CHANGES_HEADER), table_line(('---',) * 4)], ids=['header', 'dashes']
)
def test_a_second_pipe_counts_in_the_header_and_in_the_line_of_dashes(desk, line):
    # The section is left with no table that is read, and the page with no hash.
    desk.write(SETTLED).read()
    outcome = desk.write(edited(SETTLED.text(), f'\n{line}\n', f'\n|{line}\n')).check()
    assert outcome.code == 1, outcome.output
    assert outcome.ids - {'P6'} == {'P3'}, outcome.output


@pytest.mark.parametrize(
    ('field', 'row', 'rule'),
    [
        pytest.param('reading', ('2',), 'P6', id='reading-fewer'),
        pytest.param('reading', ('1', 'R2', 'folded', 'by the team'), 'P6', id='reading-more'),
        pytest.param('answers', ('Who mails it', 'I do.'), 'P5', id='answers-fewer'),
        pytest.param(
            'answers', ('Who mails it', 'I do.', DATE, 'by mail'), 'P5', id='answers-more'
        ),
    ],
)
def test_a_row_of_reading_or_answers_has_a_cell_for_each_column(desk, field, row, rule):
    # The rest of the page passes, so nothing asks for this row.
    if row[0] == '2':
        desk.write(ANSWERED).read().read(0, 'second')
        outcome = desk.write(replace(ANSWERED, reading=(*ANSWERED.reading, row))).check()
    else:
        page = replace(ANSWERED, **{field: (*getattr(ANSWERED, field), row)})
        outcome = desk.write(page).read().check()
    assert_fires(outcome, rule)


def test_an_empty_cell_of_reading_or_answers_is_allowed(desk):
    page = replace(
        ANSWERED,
        reading=(*ANSWERED.reading, ('', 'R2', '')),
        answers=(*ANSWER_ROWS, ('Who mails it', '', '')),
    )
    assert_passes(desk.write(page).read().check(), 'answered')


# --- a question outside the question column ----------------------------------------------


@pytest.mark.parametrize(
    ('field', 'column'),
    [
        *(('parts', column) for column in range(6)),
        *(('changes', column) for column in range(3)),
        *(('options', column) for column in range(3)),
    ],
)
def test_a_question_outside_the_question_column_warns_and_names_the_row(desk, field, column):
    value = f'{getattr(SETTLED, field)[1][column]}, is it?'
    outcome = desk.write(cell(SETTLED, field, 1, column, value)).read().check()
    assert_passes(outcome, 'no', warns=True)
    (heading,) = [owned.heading for owned in OWNED if owned.field == field]
    # The owner is not asked this: move it to a question column, or put the mark in code.
    warning = assert_warns_once(outcome, heading, 'owner', 'question', 'code')
    assert 2 in numbers(warning), outcome.output


def test_a_question_in_the_kind_of_an_owners_row_warns(desk):
    row = ('The archive: may we delete it?', 'none: as we said before')
    outcome = desk.write(replace(SETTLED, owners=(*SETTLED.owners, row))).read().check()
    assert_passes(outcome, 'no', warns=True)
    assert 5 in numbers(assert_warns_once(outcome, "What else is the owner's"))


@pytest.mark.parametrize(
    ('field', 'label'),
    [('values', 'Values shipped'), ('decisions', 'Earlier decisions')],
)
@pytest.mark.parametrize(
    'form',
    [
        '{}\n  a limit of ten, or of nine\uff1f',
        '{}\n\n  | Value | Default |\n  |---|---|\n  | limit | ten? |',
    ],
    ids=['item', 'table'],
)
def test_a_question_in_a_list_under_the_parts_table_warns_and_names_the_list(
    desk, field, label, form
):
    page = replace(SETTLED, **{field: form.format(getattr(SETTLED, field))})
    outcome = desk.write(page).read().check()
    assert_passes(outcome, 'no', warns=True)
    assert_warns_once(outcome, label)


def test_a_question_that_ends_with_an_address_warns(desk):
    value = 'nothing; who still needs https://old.example/feed?'
    outcome = desk.write(cell(SETTLED, 'changes', 1, 1, value)).read().check()
    assert_passes(outcome, 'no', warns=True)
    assert_warns_once(outcome, 'What changes or goes away')


def test_two_rows_with_a_question_in_the_wrong_place_are_two_warnings(desk):
    page = cell(ASKING, 'options', 0, 2, 'a second file; is that fine?')
    page = cell(page, 'options', 1, 2, 'the copy stays; is that fine?')
    outcome = desk.write(replace(page, answers=ANSWER_ROWS[1:])).read().check()
    # What the owner is asked stays as it was.
    assert_passes(outcome, 'yes', [QUESTION_1], warns=True)
    assert len(outcome.reading_warnings) == 2, outcome.output


def test_a_question_mark_that_asks_nothing_does_not_warn(desk):
    page = replace(
        cell(ANSWERED, 'changes', 1, 1, '`report build?`, as in https://example.org/a?week=1 now'),
        problem=f'{SETTLED.problem} Who reads it?',
        steps=f'{SETTLED.steps}\n3. Is it right?',
        values='<https://example.org/b?week=1>, and\n\n  ```\n  limit = ?\n  ```',
        decisions='[ADR 4](https://example.org/adr?id=4), followed',
        known=f'{SETTLED.known} Is that so?',
    )
    page = cell(page, 'answers', 0, 1, 'Yes, why not?')
    assert_passes(desk.write(page).read().check(), 'answered')


OWNERS = "What else is the owner's"


def beside_the_table(page: Page, heading: str, text: str) -> Page | str:
    """The page with this text under the table of one of the two sections that ask the owner."""
    if heading == OWNERS:
        return with_section(page, heading, f'{table(OWNERS_HEADER, page.owners)}\n{text}\n')
    return replace(page, under_changes=f'\n{text}\n')


def assert_only_warns(outcome: Outcome, owner: str, *words: str) -> str:
    """The page passes as it did, names no rule, and one warning says what to do."""
    assert_passes(outcome, owner, warns=True)
    assert not outcome.ids, outcome.output
    # The owner is not asked this: a question column without `none:`, or code when it is text.
    return assert_warns_once(outcome, 'owner', 'question', '`none:`', 'code', *words)


@pytest.mark.parametrize(
    'value',
    [
        pytest.param('none: the bucket is deleted, is that fine?', id='one-mark'),
        pytest.param('none: is the bucket used? by whom\uff1f', id='two-marks'),
    ],
)
@pytest.mark.parametrize(
    ('field', 'column', 'heading'),
    [('changes', 3, 'What changes or goes away'), ('owners', 1, OWNERS)],
    ids=['changes', 'owners'],
)
def test_a_question_in_a_reason_asks_nothing_and_warns(desk, field, column, heading, value):
    outcome = desk.write(cell(SETTLED, field, 1, column, value)).read().check()
    assert 2 in numbers(assert_only_warns(outcome, 'no', heading)), outcome.output


@pytest.mark.parametrize(
    'value',
    [
        pytest.param('folded in `docs/rules.md`, is that fine?', id='folded'),
        pytest.param('refused: who would open it?', id='refused'),
        pytest.param('refused: is it read? by whom?', id='two-marks'),
    ],
)
def test_a_question_in_what_was_done_warns_and_names_the_row(desk, value):
    outcome = desk.write(cell(SETTLED, 'reading', 1, 2, value)).read().check()
    warning = assert_only_warns(outcome, 'no', '"Reading"')
    # The row by its number in the table, or by the finding it answers.
    assert 2 in numbers(warning) or re.search(r'\bR2\b', warning), outcome.output


@pytest.mark.parametrize('heading', ['What changes or goes away', OWNERS])
@pytest.mark.parametrize(
    'text',
    [
        pytest.param('The old bucket is deleted, is that fine?', id='paragraph'),
        pytest.param('- the archive stays\n- the bucket goes, is that fine?', id='list-item'),
        pytest.param(
            'The archive stays.\n\nIs the bucket used\uff1f Who opens https://old.example/feed?',
            id='two-marks-in-a-second-paragraph',
        ),
        pytest.param('Is the bucket used?\n\nWho opens it?', id='two-paragraphs'),
    ],
)
def test_a_question_beside_the_table_warns_once_and_names_the_section(desk, heading, text):
    outcome = desk.write(beside_the_table(SETTLED, heading, text)).read().check()
    assert_only_warns(outcome, 'no', heading)


def test_a_question_beside_each_of_the_two_tables_is_a_warning_for_each_section(desk):
    page = beside_the_table(SETTLED, 'What changes or goes away', 'Is it used?\n\nBy whom?')
    outcome = desk.write(beside_the_table(page, OWNERS, 'Who pays?\n\nSince when?')).read().check()
    assert_passes(outcome, 'no', warns=True)
    assert not outcome.ids, outcome.output
    assert len(outcome.reading_warnings) == 2, outcome.output
    for heading in ('What changes or goes away', OWNERS):
        assert len([line for line in outcome.reading_warnings if heading in line]) == 1


@pytest.mark.parametrize('place', ['reason', 'what-was-done', 'text'])
def test_such_a_warning_leaves_who_decides_as_it_was(desk, place):
    page = replace(ASKING, answers=ANSWER_ROWS[1:])
    page = {
        'reason': cell(page, 'changes', 1, 3, 'none: nobody uses it, or do they?'),
        'what-was-done': cell(page, 'reading', 0, 2, 'folded in `docs/rules.md`, is that fine?'),
        'text': replace(page, under_changes='\nIs that fine?\n'),
    }[place]
    waiting = desk.write(page).read().check()
    assert_passes(waiting, 'yes', [QUESTION_1], warns=True)
    assert_warns_once(waiting)
    settled = desk.write(replace(page, answers=ANSWER_ROWS)).read(0, 'second').check()
    assert_only_warns(settled, 'answered')


# A question mark that asks nothing: in code, inside an address, in a comment.
NOT_ASKED = (
    pytest.param('it prints `report build?` as before', id='code'),
    pytest.param('it is at https://example.org/a?week=1 as before', id='address'),
    pytest.param('it stays as it was <!-- is that so? -->', id='comment'),
    pytest.param('it stays as it was', id='no-mark'),
)


@pytest.mark.parametrize('text', NOT_ASKED)
@pytest.mark.parametrize(
    'place', ['changes', 'owners', 'folded', 'refused', 'text-of-changes', 'text-of-owners']
)
def test_a_mark_that_asks_nothing_in_these_places_does_not_warn(desk, place, text):
    page = {
        'changes': cell(SETTLED, 'changes', 1, 3, f'none: {text}'),
        'owners': cell(SETTLED, 'owners', 1, 1, f'none: {text}'),
        'folded': cell(SETTLED, 'reading', 1, 2, f'folded in `docs/rules.md`: {text}'),
        'refused': cell(SETTLED, 'reading', 1, 2, f'refused: {text}'),
        'text-of-changes': beside_the_table(
            SETTLED, 'What changes or goes away', f'- so {text}\n\nAnd so {text}.'
        ),
        'text-of-owners': beside_the_table(SETTLED, OWNERS, f'- so {text}\n\nAnd so {text}.'),
    }[place]
    outcome = desk.write(page).read().check()
    assert_passes(outcome, 'no')
    assert not outcome.ids, outcome.output


@pytest.mark.parametrize('heading', ['What changes or goes away', OWNERS])
@pytest.mark.parametrize(
    'block',
    ['```\nlimit = ?\n```', '- the command:\n\n  ```\n  report build?\n  ```'],
    ids=['block', 'block-in-an-item'],
)
def test_a_code_block_beside_these_tables_asks_nothing(desk, heading, block):
    outcome = desk.write(beside_the_table(SETTLED, heading, block)).read().check()
    assert_passes(outcome, 'no')


@pytest.mark.parametrize(
    'page',
    [
        pytest.param(
            cell(SETTLED, 'reading', 1, 2, 'refused: who would open it?'), id='what-was-done'
        ),
        pytest.param(
            beside_the_table(SETTLED, 'What changes or goes away', 'Is it used?'),
            id='text-of-changes',
        ),
        pytest.param(beside_the_table(SETTLED, OWNERS, 'Is it used?'), id='text-of-owners'),
    ],
)
def test_a_question_added_there_after_the_reading_asks_for_no_new_one(desk, hash_of, page):
    assert hash_of(page) == hash_of(SETTLED)
    outcome = desk.write(SETTLED).read().write(page).check()
    assert (outcome.code, outcome.ids) == (0, set()), outcome.output
    assert outcome.owner_lines == ['owner: no'], outcome.output


# --- code in a list item -------------------------------------------------------------------


@pytest.mark.parametrize(
    'step',
    [
        pytest.param(
            '3. Look at it:\n\n    ```\n    cat report.md | grep total\n    ```',
            id='one-column-more',
        ),
        pytest.param(
            '- Look at it:\n\n     ```\n     cat report.md | grep total\n     ```',
            id='three-columns-more',
        ),
        pytest.param(
            '10. Look at it:\n\n    ```\n    cat report.md | grep total\n    ```',
            id='a-number-of-two-digits',
        ),
        pytest.param(
            '3. Look at it:\n\n   ```\n   cat report.md | grep total\n    ```', id='closed-deeper'
        ),
        pytest.param(
            '3. Build:\n   - the reader\n   - the writer\n\n    ```\n    cat a | grep b\n    ```',
            id='the-outer-item-goes-on',
        ),
        pytest.param(
            '3. Look at the file that the\ncommand wrote:\n\n    ```\n    cat a | grep b\n    ```',
            id='a-line-right-below-the-text',
        ),
        pytest.param(
            '3. Look at it:\n\n    ```\n    <!-- the mark\n\n    the rest\n    ```',
            id='the-mark-of-a-comment',
        ),
        pytest.param('3. Look at it:\n\n   ```\n   cat a | grep b', id='ended-by-the-item'),
    ],
)
def test_a_code_block_at_the_depth_of_its_list_item_is_code(desk, step):
    page = replace(SETTLED, steps=f'{SETTLED.steps}\n{step}')
    assert_passes(desk.write(page).read().check(), 'no')


def test_a_code_block_in_a_list_under_the_parts_table_may_stand_deeper(desk):
    page = replace(SETTLED, values='below\n\n    ```toml\n    kind = "a | b"\n    ```')
    assert_passes(desk.write(page).read().check(), 'no')


def test_the_end_of_an_item_ends_its_code_and_what_follows_is_read(desk):
    text = replace(
        SETTLED, steps=f'{SETTLED.steps}\n\n   ```\n   report show\n\nIt prints old | new.'
    ).text()
    assert_stray(desk.write(text).read().check(), 'P2', line_of(text, 'It prints'))


def test_a_fence_four_columns_deeper_than_its_item_opens_no_block(desk):
    page = replace(SETTLED, steps=f'{SETTLED.steps}\n\n       ```\n       cat a | b\n       ```')
    assert_fires(desk.write(page).read().check(), 'P2')


# --- P2 ---------------------------------------------------------------------------


def test_a_parts_table_with_no_row_fires_p2(desk):
    desk.write(SETTLED).read().read(0, 'second')
    assert_fires(desk.write(replace(SETTLED, parts=())).check(), 'P2')


@pytest.mark.parametrize('column', range(len(PARTS_HEADER)))
def test_an_empty_cell_of_the_parts_table_fires_p2(desk, column):
    assert_fires(desk.write(cell(SETTLED, 'parts', 1, column, '')).read().check(), 'P2')


def test_a_short_row_of_the_parts_table_fires_p2(desk):
    # Its last cell begins with `yes`, so only the number of cells is wrong.
    short = (*SETTLED.parts[1][:4], 'yes')
    page = replace(SETTLED, parts=(SETTLED.parts[0], short))
    assert_fires(desk.write(page).read().check(), 'P2')


@pytest.mark.parametrize('value', ['maybe', 'not yet', 'only the package', 'sim'])
def test_a_reach_cell_that_begins_with_another_word_fires_p2(desk, value):
    assert_fires(desk.write(cell(SETTLED, 'parts', 1, 5, value)).read().check(), 'P2')


@pytest.mark.parametrize('value', ['yes', 'yes: in the package', 'not published', 'no', 'no: ours'])
def test_a_reach_cell_begins_with_one_of_three_answers(desk, value):
    question = 'May the builder depend on a file that is not published?'
    page = replace(
        cell(cell(SETTLED, 'parts', 1, 5, value), 'owners', 3, 1, question),
        answers=((question, 'Yes.', '2026-03-02'), ('Option', 'One command', '2026-03-02')),
    )
    assert_passes(desk.write(page).read().check(), 'answered')


def test_a_fixed_word_counts_with_the_emphasis_of_an_underscore(desk):
    page = replace(
        ANSWERED,
        parts=tuple(
            (*row[:5], reach)
            for row, reach in zip(ANSWERED.parts, ('_yes_', '_not published_'), strict=True)
        ),
        changes=(
            (*ANSWERED.changes[0][:2], '_no_, it comes a release later', QUESTION_1),
            (*ANSWERED.changes[1][:2], '_yes_', '_none:_ nobody depends on it'),
        ),
        reading=(('1', 'R1', '_folded_ in `docs/rules.md`'), ('1', 'R2', '_refused:_ it is there')),
        answers=(*ANSWER_ROWS[:2], ('_Option_', 'One command', DATE)),
    )
    assert_passes(desk.write(page).read().check(), 'answered')


def test_a_no_with_the_emphasis_of_an_underscore_owes_its_question(desk):
    assert_fires(desk.write(cell(SETTLED, 'parts', 0, 5, '_no_')).read().check(), 'P4')


# --- P3 ---------------------------------------------------------------------------


@pytest.mark.parametrize('value', ['not yet', 'maybe', 'nobody knows', 'não', ''])
def test_a_replacement_cell_that_begins_with_another_word_fires_p3(desk, value):
    assert_fires(desk.write(cell(SETTLED, 'changes', 1, 2, value)).read().check(), 'P3')


@pytest.mark.parametrize('value', ['not yet', 'não'])
def test_a_question_does_not_excuse_another_word(desk, value):
    page = cell(cell(SETTLED, 'changes', 1, 2, value), 'changes', 1, 3, QUESTION_1)
    assert_fires(desk.write(page).read().check(), 'P3')


@pytest.mark.parametrize('value', ['no', 'no, it comes a release later'])
def test_none_is_refused_where_the_replacement_does_not_work_today(desk, value):
    assert_fires(desk.write(cell(SETTLED, 'changes', 1, 2, value)).read().check(), 'P3')


@pytest.mark.parametrize(
    'value',
    ['', 'The owner is told later.', 'none', 'none:', 'none: not needed', 'nobody depends on it'],
)
def test_a_cell_with_neither_a_question_nor_a_reason_fires_p3(desk, value):
    assert_fires(desk.write(cell(SETTLED, 'changes', 1, 3, value)).read().check(), 'P3')


def test_a_reason_of_three_words_is_enough(desk):
    page = cell(SETTLED, 'changes', 1, 3, 'none: nobody uses it')
    assert_passes(desk.write(page).read().check(), 'no')


def test_a_short_row_of_what_changes_fires_p3(desk):
    page = replace(SETTLED, changes=(SETTLED.changes[0], SETTLED.changes[1][:3]))
    assert_fires(desk.write(page).read().check(), 'P3')


def test_a_table_with_no_change_passes_only_with_its_sentence(desk):
    silent = replace(SETTLED, changes=())
    assert_fires(desk.write(silent).read().check(), 'P3')
    said = replace(silent, under_changes=f'\n{NOTHING_CHANGES}\n')
    assert_passes(desk.write(said).check(), 'no')
    elsewhere = replace(silent, known=f'{SETTLED.known} {NOTHING_CHANGES}')
    assert_fires(desk.write(elsewhere).check(), 'P3')


@pytest.mark.parametrize('rows', [SETTLED.changes, ()], ids=['with-rows', 'no-row'])
@pytest.mark.parametrize('current', ['', 'nothing yet', None], ids=['empty', 'words', 'no-line'])
def test_the_version_read_names_a_path_in_both_cases(desk, rows, current):
    page = replace(SETTLED, changes=rows, under_changes='' if rows else f'\n{NOTHING_CHANGES}\n')
    if current is None:
        text = edited(page.text(), f'Current version read: {page.current}\n', '')
    else:
        text = replace(page, current=current).text()
    assert_fires(desk.write(text).read().check(), 'P3')


@pytest.mark.parametrize('current', ['`src/build.py`', 'README.md', 'src/read.py, src/build.py'])
def test_the_version_read_may_name_its_paths_in_any_usual_form(desk, current):
    assert_passes(desk.write(replace(SETTLED, current=current)).read().check(), 'no')


@pytest.mark.parametrize(
    'under',
    [
        'I cannot write "Nothing in use changes." since the export goes.',
        'Nothing in use changes. The export goes too.',
    ],
    ids=['quoted', 'more-words'],
)
def test_the_sentence_of_no_change_counts_only_alone_on_its_line(desk, under):
    page = replace(SETTLED, changes=(), under_changes=f'\n{under}\n')
    assert_fires(desk.write(page).read().check(), 'P3')


@pytest.mark.parametrize('mark', ['**', '_', '*'], ids=['strong', 'underscore', 'star'])
def test_the_sentence_of_no_change_may_carry_emphasis(desk, mark):
    page = replace(SETTLED, changes=(), under_changes=f'\n{mark}{NOTHING_CHANGES}{mark}\n')
    assert_passes(desk.write(page).read().check(), 'no')


NEW_PROJECT = replace(SETTLED, changes=(), under_changes=f'\n{NOTHING_CHANGES}\n')


def test_a_page_that_changes_nothing_may_say_why_no_version_was_read(desk):
    page = replace(NEW_PROJECT, current='none: the project is new')
    assert_passes(desk.write(page).read().check(), 'no')


@pytest.mark.parametrize(
    'page',
    [
        pytest.param(replace(NEW_PROJECT, current='none: too new'), id='a-reason-of-two-words'),
        pytest.param(replace(SETTLED, current='none: the project is new'), id='a-table-with-rows'),
    ],
)
def test_no_version_read_needs_its_reason_and_a_table_with_no_row(desk, page):
    assert_fires(desk.write(page).read().check(), 'P3')


@pytest.mark.parametrize(
    'below', ['See src/build.py.', '```\nsrc/build.py\n```'], ids=['paragraph', 'code-block']
)
def test_the_line_of_the_version_read_ends_where_it_ended(desk, below):
    page = replace(SETTLED, current=f'nothing yet\n\n{below}')
    assert_fires(desk.write(page).read().check(), 'P3')


@pytest.mark.parametrize(
    ('page', 'rule'),
    [
        pytest.param(
            replace(
                SETTLED,
                changes=(
                    ('CSV export', 'nothing', 'no', 'Can it go?'),
                    ('five years of history', 'nothing', 'no', 'Can it go?'),
                ),
                answers=(('Can it go?', 'Yes, nobody uses the export.', '2026-03-02'),),
            ),
            'P3',
            id='changes',
        ),
        pytest.param(
            cell(cell(SETTLED, 'owners', 0, 1, 'May it go on?'), 'owners', 2, 1, 'May it go on?'),
            'P4',
            id='owners',
        ),
    ],
)
def test_the_same_question_in_two_rows_of_a_table_is_a_violation(desk, page, rule):
    # One answer would settle both.
    outcome = desk.write(page).read().check()
    assert_fires(outcome, rule)
    assert len(outcome.faults(rule)) == 1, outcome.output
    assert re.search(r'\b(?:lost|about)\b', outcome.faults(rule)[0]), outcome.output


def test_the_same_question_once_in_each_table_is_one_question(desk):
    page = replace(cell(ASKING, 'owners', 2, 1, QUESTION_1), answers=ANSWER_ROWS[2:])
    assert_passes(desk.write(page).read().check(), 'yes', [QUESTION_1])


@pytest.mark.parametrize(('field', 'column'), [('changes', 3), ('owners', 1)])
def test_the_same_reason_may_stand_in_two_rows(desk, field, column):
    page = cell(SETTLED, field, 0, column, 'none: nobody uses it')
    page = cell(page, field, 1, column, 'none: nobody uses it')
    assert_passes(desk.write(page).read().check(), 'no')


@pytest.mark.parametrize('mark', ['\uff1f', '\u061f'], ids=['full-width', 'arabic'])
def test_the_question_marks_of_other_scripts_count(desk, mark):
    first, second = (question.replace('?', mark) for question in (QUESTION_1, QUESTION_2))
    page = cell(cell(ASKING, 'changes', 0, 3, first), 'owners', 2, 1, second)
    page = replace(page, answers=ANSWER_ROWS[2:])
    assert_passes(desk.write(page).read().check(), 'yes', [first, second])


@pytest.mark.parametrize(('field', 'column'), [('changes', 3), ('owners', 1)])
@pytest.mark.parametrize(
    'reason',
    [
        pytest.param('\u6ca1\u4eba\u7528', id='han'),
        pytest.param('\u3044\u306a\u3044', id='hiragana'),
        pytest.param('\u30ca\u30b7\u30c0', id='katakana'),
        pytest.param('\u0e21\u0e14\u0e01', id='thai'),
        pytest.param('\u0ea1\u0e94\u0e81', id='lao'),
        pytest.param('\u1780\u1781\u1782', id='khmer'),
        pytest.param('\u1000\u1001\u1002', id='myanmar'),
    ],
)
def test_each_letter_of_a_script_with_no_spaces_is_a_word_of_the_reason(
    desk, field, column, reason
):
    page = cell(SETTLED, field, 1, column, f'none: {reason}')
    assert_passes(desk.write(page).read().check(), 'no')


@pytest.mark.parametrize(
    'reason',
    [
        pytest.param('\u6ca1\u6709', id='two-letters'),
        # Korean writes spaces, so this is one word.
        pytest.param('\uc544\ubb34\ub3c4\uc548\uc368', id='korean'),
    ],
)
def test_a_reason_in_another_script_may_still_be_too_short(desk, reason):
    page = cell(SETTLED, 'changes', 1, 3, f'none: {reason}')
    assert_fires(desk.write(page).read().check(), 'P3')


@pytest.mark.parametrize(
    ('field', 'column', 'rule', 'first', 'second'),
    [
        pytest.param('changes', 3, 'P3', 'Can it go?', '**Can it go?**', id='changes-strong'),
        pytest.param('changes', 3, 'P3', 'Can `it` go?', '_Can it go?_', id='changes-code'),
        pytest.param(
            'owners',
            1,
            'P4',
            "Is the team's page paid?",
            'Is the team\u2019s page paid?',
            id='owners',
        ),
    ],
)
def test_the_same_question_in_another_form_is_the_same_question(
    desk, field, column, rule, first, second
):
    page = cell(cell(SETTLED, field, 0, column, first), field, 1, column, second)
    outcome = desk.write(replace(page, answers=((first, 'Yes.', DATE),))).read().check()
    assert_fires(outcome, rule)
    assert len(outcome.faults(rule)) == 1, outcome.output


def test_a_question_in_two_forms_in_the_two_tables_is_listed_once(desk):
    page = replace(cell(ASKING, 'owners', 2, 1, f'_{QUESTION_1}_'), answers=ANSWER_ROWS[2:])
    assert_passes(desk.write(page).read().check(), 'yes', [QUESTION_1])


# --- P4 ---------------------------------------------------------------------------


@pytest.mark.parametrize('row', range(4))
def test_each_of_the_four_rows_is_owed(desk, row):
    page = replace(SETTLED, owners=without(SETTLED.owners, row))
    assert_fires(desk.write(page).read().check(), 'P4')


@pytest.mark.parametrize('row', range(4))
@pytest.mark.parametrize('value', ['', 'none:', 'The team pays.'])
def test_a_row_with_neither_a_question_nor_a_reason_fires_p4(desk, row, value):
    assert_fires(desk.write(cell(SETTLED, 'owners', row, 1, value)).read().check(), 'P4')


@pytest.mark.parametrize('value', ['no', 'no: it reads a file of ours'])
def test_a_part_that_does_not_reach_owes_a_question(desk, value):
    page = cell(SETTLED, 'parts', 0, 5, value)
    assert_fires(desk.write(page).read().check(), 'P4')
    question = 'May the reader depend on a file of ours?'
    asked = desk.write(cell(page, 'owners', 3, 1, question)).read(0, 'second').check()
    assert (asked.code, asked.owner_lines) == (0, ['owner: yes']), asked.output


def test_a_part_that_is_not_published_owes_no_question(desk):
    page = cell(SETTLED, 'parts', 0, 5, 'not published')
    assert_passes(desk.write(page).read().check(), 'no')


# --- P5 ---------------------------------------------------------------------------


def test_one_option_is_not_a_choice(desk):
    page = replace(SETTLED, options=SETTLED.options[:1])
    assert_fires(desk.write(page).read().check(), 'P5')


def test_exactly_one_option_is_recommended(desk):
    # The mark is under the hash, so both pages are changed after a second reading.
    desk.write(SETTLED).read().read(0, 'second')
    assert_fires(desk.write(cell(SETTLED, 'options', 0, 0, 'One command')).check(), 'P5')
    assert_fires(desk.write(cell(SETTLED, 'options', 1, 0, f'A checklist{MARK}')).check(), 'P5')


def choosing(answer: str, recommended: str = 'One command', other: str = 'A checklist') -> Page:
    """The answered page with these two options and this answer in its Option row."""
    page = cell(ANSWERED, 'options', 0, 0, f'{recommended}{MARK}')
    return cell(cell(page, 'options', 1, 0, other), 'answers', 2, 1, answer)


LONGER = 'One command for each page'


@pytest.mark.parametrize(
    'page',
    [
        pytest.param(choosing('A checklist'), id='name'),
        pytest.param(choosing('A checklist, since it installs nothing'), id='name-and-words'),
        pytest.param(choosing(LONGER, other=LONGER), id='begins-with-the-recommended-name'),
        pytest.param(
            choosing('One command', recommended=LONGER, other='One command'),
            id='the-recommended-name-begins-with-it',
        ),
    ],
)
def test_an_answer_that_names_another_option_fires_p5(desk, page):
    outcome = desk.write(page).read().check()
    assert_fires(outcome, 'P5')
    # Rewrite the tables for it, move the mark to it, send the page to a fresh reader.
    for word in ('tables', 'mark', 'fresh reader'):
        assert word in outcome.prose, outcome.output


@pytest.mark.parametrize('answer', ['Do as you think best', 'The checklist', 'yes'])
def test_an_answer_that_names_no_option_fires_p5(desk, answer):
    outcome = desk.write(choosing(answer)).read().check()
    assert_fires(outcome, 'P5')
    # Write one of the names, or add to "Options" what the owner chose.
    for words in ('"One command", "A checklist"', 'first cell', 'add that to "Options"'):
        assert words in outcome.prose, outcome.output
    assert 'ask the owner' not in outcome.prose, outcome.output


@pytest.mark.parametrize(
    'page',
    [
        pytest.param(choosing('One command'), id='name'),
        pytest.param(choosing('One command, and soon'), id='name-and-words'),
        pytest.param(
            choosing(f'{LONGER}, as proposed', recommended=LONGER, other='One command'),
            id='the-longest-name-counts',
        ),
    ],
)
def test_an_answer_that_names_the_recommended_option_passes(desk, page):
    assert_passes(desk.write(page).read().check(), 'answered')


@pytest.mark.parametrize(
    'row',
    [
        pytest.param(('A script', 'two steps'), id='cell-missing'),
        pytest.param(('A script', 'two steps', 'a file', 'a day'), id='cell-extra'),
        pytest.param(('A script', '', 'a file'), id='gain-empty'),
        pytest.param(('A script', 'two steps', ''), id='loss-empty'),
        pytest.param(('', 'two steps', 'a file'), id='name-empty'),
    ],
)
def test_a_row_of_the_options_with_a_cell_missing_extra_or_empty_fires_p5(desk, row):
    # The other two rows are a choice by themselves.
    page = replace(SETTLED, options=(*SETTLED.options, row))
    assert_fires(desk.write(page).read().check(), 'P5')


@pytest.mark.parametrize(
    'page',
    [
        pytest.param(choosing('ONE command, and soon'), id='case'),
        pytest.param(
            choosing("The team's script", recommended='The team\u2019s script'),
            id='curly-in-the-table',
        ),
        pytest.param(
            choosing('The team\u2019s script', recommended="The team's script"),
            id='curly-in-the-answer',
        ),
    ],
)
def test_the_name_of_an_option_is_compared_without_case_or_form_of_apostrophe(desk, page):
    assert_passes(desk.write(page).read().check(), 'answered')


def test_another_option_named_in_another_case_is_that_option(desk):
    outcome = desk.write(choosing('a checklist')).read().check()
    assert_fires(outcome, 'P5')
    assert 'mark' in outcome.prose, outcome.output


def test_a_choice_on_a_page_with_no_question_is_held_to_the_options(desk):
    page = replace(SETTLED, answers=(('Option', 'A checklist', '2026-03-02'),))
    assert_fires(desk.write(page).read().check(), 'P5')


@pytest.mark.parametrize(
    'page',
    [
        pytest.param(choosing('"One command", as you say'), id='double'),
        pytest.param(choosing('\u201cOne command\u201d, as you say'), id='double-curly'),
        pytest.param(choosing("'One command'"), id='single'),
        pytest.param(choosing('\u2018One command\u2019, and soon'), id='single-curly'),
        pytest.param(choosing('\u00abOne command\u00bb'), id='angle'),
        pytest.param(choosing('One command', recommended='"One command"'), id='in-the-table'),
        pytest.param(choosing('_One command_, and soon'), id='underscore'),
    ],
)
def test_the_name_of_an_option_is_compared_without_quotes_or_emphasis(desk, page):
    assert_passes(desk.write(page).read().check(), 'answered')


def test_another_option_named_in_quotes_is_that_option(desk):
    outcome = desk.write(choosing('"A checklist", it installs nothing')).read().check()
    assert_fires(outcome, 'P5')
    assert 'mark' in outcome.prose, outcome.output


# --- P6: the rows that answer the findings ----------------------------------------


def test_a_page_that_no_reader_has_read_fires_p6(desk):
    assert_fires(desk.write(SETTLED).check(), 'P6')


def test_a_reading_of_another_page_does_not_count(desk):
    Desk(desk.folder, 'page-two').write(SETTLED).read()
    assert_fires(desk.write(SETTLED).check(), 'P6')


@pytest.mark.parametrize('row', range(2))
def test_a_finding_without_its_row_fires_p6(desk, row):
    page = replace(SETTLED, reading=without(SETTLED.reading, row))
    assert_fires(desk.write(page).read().check(), 'P6')


def test_one_row_does_not_answer_two_findings(desk):
    page = replace(SETTLED, reading=(('1', 'R1, R2', 'folded into the parts table'),))
    assert_fires(desk.write(page).read().check(), 'P6')


@pytest.mark.parametrize('value', ['', 'done', 'refused', 'refused:'])
def test_a_row_that_neither_folds_nor_refuses_with_a_reason_fires_p6(desk, value):
    assert_fires(desk.write(cell(SETTLED, 'reading', 1, 2, value)).read().check(), 'P6')


def test_the_message_on_a_finding_with_no_row_says_what_its_cell_holds(desk):
    page = cell(SETTLED, 'reading', 0, 1, 'R1. The part has no file')
    outcome = desk.write(page).read().check()
    assert_fires(outcome, 'P6')
    assert_says(outcome.prose, 'number alone')


def test_a_second_reading_owes_rows_of_its_own(desk):
    desk.write(SETTLED).read().read(1, 'second')
    assert_fires(desk.check(), 'P6')
    for number, passes in (('3', False), ('2', True)):
        row = (number, 'R1', 'folded, in `docs/rules.md`')
        outcome = desk.write(replace(SETTLED, reading=(*SETTLED.reading, row))).check()
        if passes:
            assert_passes(outcome, 'no')
        else:
            assert_fires(outcome, 'P6')


def test_the_rows_of_a_first_reading_stay_owed_after_a_second(desk):
    page = replace(SETTLED, reading=(SETTLED.reading[0], ('2', 'R1', 'folded into the options')))
    assert_fires(desk.write(page).read().read(1, 'second').check(), 'P6')


def test_the_rows_may_come_in_any_order(desk):
    rows = (*SETTLED.reading, ('2', 'R1', 'folded, in `docs/rules.md`'))
    desk.write(SETTLED).read().read(1, 'second')
    for order in itertools.permutations(rows):
        assert_passes(desk.write(replace(SETTLED, reading=order)).check(), 'no')


def test_twelve_findings_are_twelve_rows(desk):
    rows = tuple(('1', f'R{number}', 'folded, in `docs/rules.md`') for number in range(1, 13))
    assert_passes(desk.write(replace(SETTLED, reading=rows)).read(12).check(), 'no')
    for dropped in (0, 9, 11):
        outcome = desk.write(replace(SETTLED, reading=without(rows, dropped))).check()
        assert_fires(outcome, 'P6')


# --- P6: a page that changed after it was read --------------------------------------


def with_part(page: Page, name: str) -> Page:
    """The page with its first part renamed: a change that the hash covers."""
    return cell(page, 'parts', 0, 0, name)


def assert_says_the_change_was_not_read(warnings: list[str]) -> None:
    """The last change was not read; the line goes to the owner, or in the session's report."""
    assert len(warnings) == 1, warnings
    for word in ('change', 'read', 'owner', 'report'):
        assert word in warnings[0], warnings


def test_a_part_changed_after_the_only_reading_fires_p6(desk):
    outcome = desk.write(SETTLED).read().write(with_part(SETTLED, 'Collector')).check()
    assert_fires(outcome, 'P6')
    assert 'fresh reader' in outcome.prose, outcome.output


def test_a_change_after_the_second_reading_passes_with_a_warning(desk):
    desk.write(SETTLED).read().read(0, 'second')
    assert_passes(desk.check(), 'no')
    outcome = desk.write(with_part(SETTLED, 'Collector')).check()
    assert_passes(outcome, 'no', warns=True)
    assert_says_the_change_was_not_read(outcome.reading_warnings)
    # A third reading, of the page as it now is, ends the warning.
    assert_passes(desk.read(0, 'third').check(), 'no')
    # After a later reading the way out is the same.
    assert_passes(desk.write(with_part(SETTLED, 'Gatherer')).check(), 'no', warns=True)


def test_the_hash_is_compared_with_the_latest_reading_only(desk):
    changed = with_part(SETTLED, 'Collector')
    desk.write(SETTLED).read().write(changed).read(0, 'second')
    assert_passes(desk.check(), 'no')
    # Back to what the first reading read, which is not what the latest did.
    assert_passes(desk.write(SETTLED).check(), 'no', warns=True)


def test_the_way_out_does_not_cover_a_finding_with_no_row(desk):
    desk.write(SETTLED).read().read(1, 'second')
    assert_fires(desk.write(with_part(SETTLED, 'Collector')).check(), 'P6')


@pytest.mark.parametrize('row', range(3), ids=['question', 'other-question', 'option'])
def test_an_answer_written_since_the_second_reading_closes_the_way_out(desk, row):
    before = without(ANSWER_ROWS, row)
    desk.write(replace(ANSWERED, answers=before)).read().read(0, 'second')
    # An answer alone does not ask for a reading, and neither does a change alone.
    assert_passes(desk.write(ANSWERED).check(), 'answered')
    changed = with_part(ANSWERED, 'Collector')
    missing = (QUESTION_1, QUESTION_2, 'Option')[row]
    unread = desk.write(replace(changed, answers=before)).check()
    assert_passes(unread, 'yes', [missing], warns=True)
    outcome = desk.write(changed).check()
    assert_fires(outcome, 'P6')
    assert 'fresh reader' in outcome.prose, outcome.output
    # One more reading, and the way out is open again for these answers.
    assert_passes(desk.read(0, 'third').check(), 'answered')
    assert_passes(desk.write(with_part(ANSWERED, 'Gatherer')).check(), 'answered', warns=True)


def test_an_answer_replaced_after_a_later_reading_closes_the_way_out_again(desk):
    desk.write(ANSWERED).read().read(0, 'second').read(0, 'third')
    changed = with_part(ANSWERED, 'Collector')
    assert_passes(desk.write(changed).check(), 'answered', warns=True)
    replaced = cell(changed, 'answers', 0, 1, 'No, wait for the new one.')
    assert_fires(desk.write(replaced).check(), 'P6')


def test_rows_with_no_answer_do_not_close_the_way_out(desk):
    desk.write(ASKING).read().read(0, 'second')
    rows = tuple((question, '', '') for question, _, _ in ANSWER_ROWS)
    outcome = desk.write(replace(with_part(ASKING, 'Collector'), answers=rows)).check()
    assert outcome.code == 0, outcome.output
    assert_says_the_change_was_not_read(outcome.reading_warnings)


def test_the_tenth_reading_is_later_than_the_ninth(desk):
    desk.write(SETTLED).read()
    for number in range(2, 10):
        desk.read(0, f'number {number}')
    assert_passes(desk.write(with_part(SETTLED, 'Collector')).check(), 'no', warns=True)
    assert_passes(desk.read(0, 'number 10').check(), 'no')


# --- P6: a saved reading that is gone or damaged ---------------------------------------


def assert_names_a_reading_that_is_gone(warnings: list[str], number: int) -> None:
    """One warning, which gives the number, and says to restore the file or remove its rows."""
    named = [line for line in warnings if re.search(rf'(?<!\d){number}(?!\d)', line)]
    assert len(named) == 1, warnings
    assert_says(named[0], 'restore', 'rows')


@pytest.mark.parametrize('number', [1, 2])
def test_a_number_below_the_highest_with_no_file_is_a_warning(desk, number):
    desk.write(UNREAD).read(0).read(0, 'second').read(0, 'third')
    (desk.folder / reading_name(number)).unlink()
    outcome = desk.check()
    assert_passes(outcome, 'no', warns=True)
    assert len(outcome.reading_warnings) == 1, outcome.output
    assert_names_a_reading_that_is_gone(outcome.reading_warnings, number)


def test_rows_of_a_reading_with_no_file_are_a_warning(desk):
    rows = (*SETTLED.reading, ('3', 'R1', 'folded into the options'))
    outcome = desk.write(replace(SETTLED, reading=rows)).read().check()
    assert_passes(outcome, 'no', warns=True)
    assert_names_a_reading_that_is_gone(outcome.reading_warnings, 3)


def test_a_reading_that_is_gone_and_has_rows_is_one_warning(desk):
    desk.write(SETTLED).read().read(0, 'second')
    (desk.folder / reading_name(1)).unlink()
    outcome = desk.check()
    assert_passes(outcome, 'no', warns=True)
    assert len(outcome.reading_warnings) == 1, outcome.output
    assert_names_a_reading_that_is_gone(outcome.reading_warnings, 1)


def test_the_way_out_counts_the_readings_that_are_there(desk):
    desk.write(UNREAD).read(0).read(0, 'second').read(0, 'third')
    desk.write(with_part(UNREAD, 'Collector'))
    # Two are left, the second and the third.
    (desk.folder / reading_name(1)).unlink()
    assert_passes(desk.check(), 'no', warns=True)
    # The third is the only one left.
    (desk.folder / reading_name(2)).unlink()
    assert_fires(desk.check(), 'P6')


def test_the_message_on_a_damaged_reading_does_not_ask_to_save_it_again(desk):
    desk.write(SETTLED).read()
    saved = desk.folder / 'page.reading.md'
    saved.write_text(report(), encoding='utf-8')
    outcome = desk.check()
    assert_fires(outcome, 'P6')
    assert 'save the report again' not in outcome.prose, outcome.output
    # Restore the file, or delete it with its rows and send the page to a fresh reader.
    assert_says(outcome.prose, 'restore', 'delete', 'rows', 'fresh reader')


# --- the hash -----------------------------------------------------------------------


@pytest.fixture
def hash_of(tmp_path) -> Callable[[Page | str | bytes], str]:
    """The `Parts-hash` that `save-reading` gives a page, each page in a folder of its own."""
    numbers = itertools.count()

    def parts_hash(page: Page | str | bytes) -> str:
        return Desk(tmp_path / f'hash-{next(numbers)}').write(page).read().header('Parts-hash')

    return parts_hash


@pytest.mark.parametrize(
    ('field', 'columns'),
    [('parts', range(6)), ('changes', range(4)), ('owners', range(1, 2))],
)
def test_every_cell_of_the_three_tables_moves_the_hash(hash_of, field, columns):
    seen = {hash_of(SETTLED)}
    rows = getattr(SETTLED, field)
    for row, column in itertools.product(range(len(rows)), columns):
        moved = hash_of(cell(SETTLED, field, row, column, f'{rows[row][column]} indeed'))
        assert moved not in seen, (field, row, column)
        seen.add(moved)


@pytest.mark.parametrize('field', ['parts', 'changes', 'owners'])
def test_white_space_in_a_cell_does_not_move_the_hash(hash_of, field):
    rows = getattr(SETTLED, field)
    spaced = tuple(tuple('  ' + value.replace(' ', ' \t ') + ' ' for value in row) for row in rows)
    assert hash_of(replace(SETTLED, **{field: spaced})) == hash_of(SETTLED)


def test_words_that_move_from_one_cell_to_the_next_move_the_hash(hash_of):
    one = cell(cell(SETTLED, 'parts', 0, 1, 'reads the old pages'), 'parts', 0, 2, '`read.py`')
    two = cell(cell(SETTLED, 'parts', 0, 1, 'reads the old'), 'parts', 0, 2, 'pages `read.py`')
    assert hash_of(one) != hash_of(two)


@pytest.mark.parametrize('field', ['parts', 'changes'])
def test_a_row_more_or_less_moves_the_hash(hash_of, field):
    rows = getattr(SETTLED, field)
    more = replace(SETTLED, **{field: (*rows, rows[1])})
    less = replace(SETTLED, **{field: rows[:1]})
    assert len({hash_of(SETTLED), hash_of(more), hash_of(less)}) == 3


@pytest.mark.parametrize('field', ['values', 'decisions'])
def test_both_lists_under_the_parts_table_move_the_hash(hash_of, field):
    text = getattr(SETTLED, field)
    first, second = text.split('\n')
    changed = (
        f'{first} now\n{second}',
        f'{first}\n{second} now',
        f'{text}\n  - a limit of ten pages, chosen by the project',
    )
    seen = {hash_of(SETTLED), *(hash_of(replace(SETTLED, **{field: new})) for new in changed)}
    assert len(seen) == 4


# Ways to write a value in a list, each with the value as LIMIT.
VALUE_FORMS = {
    'code-block': 'below\n\n  ```toml\n  limit = LIMIT\n  ```',
    'code-block-not-indented': 'below\n\n```toml\nlimit = LIMIT\n```',
    'code-with-a-line-like-a-heading': 'below\n\n```toml\n# the limit\nlimit = LIMIT\n```',
    'code-with-a-line-like-a-label': (
        'below\n\n```markdown\nCurrent version read: none\nlimit LIMIT\n```'
    ),
    'table': 'below\n\n  | Value | Default |\n  |---|---|\n  | limit | LIMIT |',
    'table-not-indented': 'below\n\n| Value | Default |\n|---|---|\n| limit | LIMIT |',
    'paragraph': 'below\n\nThe limit is LIMIT, chosen by the project.',
    'line-that-begins-with-a-number-sign': 'kept by\n  #123, which holds LIMIT',
}


@pytest.mark.parametrize('field', ['values', 'decisions'])
@pytest.mark.parametrize('form', VALUE_FORMS)
def test_a_value_written_anywhere_in_a_list_moves_the_hash(hash_of, field, form):
    one, other = (
        replace(SETTLED, **{field: VALUE_FORMS[form].replace('LIMIT', limit)})
        for limit in ('thirty', 'ninety')
    )
    assert hash_of(one) != hash_of(other)


@pytest.mark.parametrize('form', VALUE_FORMS)
def test_both_lists_may_hold_paragraphs_code_and_tables(desk, form):
    shown = VALUE_FORMS[form].replace('LIMIT', 'thirty')
    page = replace(SETTLED, values=shown, decisions=shown)
    assert_passes(desk.write(page).read().check(), 'no')


def test_a_list_may_hold_a_code_block_and_nothing_else(desk):
    page = replace(SETTLED, values='\n\n  ```toml\n  limit = 30\n  ```')
    assert_passes(desk.write(page).read().check(), 'no')


@pytest.mark.parametrize('marks', ['###', '######'])
def test_a_heading_ends_a_list(hash_of, marks):
    below = f'{SETTLED.decisions}\n\n{marks} Notes\n\nThe limit is'
    one, other = (replace(SETTLED, decisions=f'{below} {limit}.') for limit in ('ten', 'nine'))
    assert hash_of(one) == hash_of(other)


@pytest.mark.parametrize('field', ['values', 'decisions'])
@pytest.mark.parametrize(
    ('lines', 'start'),
    [
        pytest.param('  | limit | thirty |', '  | limit', id='no-line-of-dashes'),
        pytest.param('TABLE\n\n| rate | two |', '| rate', id='row-after-a-blank-line'),
        pytest.param('TABLE\nrate | two', 'rate |', id='row-with-no-pipe-at-its-start'),
        pytest.param('TABLE\nand no more', 'and no', id='line-with-no-pipe'),
    ],
)
def test_a_line_outside_a_table_of_values_is_a_violation(desk, field, lines, start):
    values = table(('Value', 'Default'), (('limit', 'thirty'),)).rstrip('\n')
    shown = f'below\n\n{lines.replace("TABLE", values)}'
    text = replace(SETTLED, **{field: shown}).text()
    assert_stray(desk.write(text).read().check(), 'P2', line_of(text, start))


def test_the_recommended_option_moves_the_hash(hash_of):
    unmarked = cell(SETTLED, 'options', 0, 0, 'One command')
    moved = cell(unmarked, 'options', 1, 0, f'A checklist{MARK}')
    renamed = cell(SETTLED, 'options', 0, 0, f'One script{MARK}')
    assert len({hash_of(SETTLED), hash_of(moved), hash_of(renamed)}) == 3


@pytest.mark.parametrize(
    'page',
    [
        pytest.param(replace(SETTLED, title='The weekly report'), id='title'),
        pytest.param(replace(SETTLED, problem='The report has old numbers.'), id='problem'),
        pytest.param(replace(SETTLED, steps='1. The team runs one command.'), id='steps'),
        pytest.param(replace(SETTLED, current='src/read.py'), id='version-read'),
        pytest.param(replace(SETTLED, known='Ten reports, none wrong.'), id='how-we-will-know'),
        pytest.param(cell(SETTLED, 'options', 1, 0, 'A list on paper'), id='another-option'),
        pytest.param(cell(SETTLED, 'options', 0, 1, 'one step less'), id='gain'),
        pytest.param(cell(SETTLED, 'reading', 1, 2, 'folded, in rules.md'), id='reading'),
        pytest.param(replace(SETTLED, answers=ANSWER_ROWS), id='answers'),
    ],
)
def test_what_is_outside_the_deciding_tables_does_not_move_the_hash(desk, hash_of, page):
    assert hash_of(page) == hash_of(SETTLED)
    # And so the page needs no new reading.
    assert_passes(desk.write(SETTLED).read().write(page).check(), 'no')


def test_a_reading_saved_before_these_comparisons_still_finds_its_page(desk):
    # The two hashes were taken from the version of `save-reading` that compared texts as written.
    page = replace(
        ANSWERED,
        parts=(
            ('Reader', '_reads_ each page', '`src/my_reader.py`', r'`a \| b`', 'the team', 'yes'),
            ('Builder', 'the team\u2019s "one" file', '`src/build.py`', 'rows', 'us', '**yes**'),
        ),
        options=(
            ('**`report_build`**, the \u201cone\u201d command (recommended)', 'one step', 'a file'),
            SETTLED.options[1],
        ),
        values='a limit of "ten",\n  chosen by _us_\n\n  ```toml\n  limit = 10\n  ```',
        answers=(*ANSWER_ROWS[:2], ('Option', 'report_build, the \u201cone\u201d command', DATE)),
    )
    parts = '9686f82312ef988976a0c3329be3e9de86f24c551578855f029dabf62e5f3a00'
    answers = 'ea51684f6dfb009b1c7da4f8912b9d70e8bbebb244c4d8ad55164962b35134e4'
    desk.write(page)
    (desk.folder / 'page.reading.md').write_text(
        f'Parts-hash: {parts}\nAnswers: {answers}\n\n{report()}', encoding='utf-8'
    )
    assert_passes(desk.check(), 'answered')
    # The page is held to that hash: another part is a page that changed.
    assert_fires(desk.write(with_part(page, 'Collector')).check(), 'P6')


# --- the form of the file -------------------------------------------------------------


@pytest.mark.parametrize('mark', [b'', b'\xef\xbb\xbf'], ids=['no-mark', 'byte-order-mark'])
@pytest.mark.parametrize('ending', [b'\n', b'\r\n'], ids=['lf', 'crlf'])
@pytest.mark.parametrize(
    ('page', 'owner', 'unanswered'),
    [
        pytest.param(SETTLED, 'no', (), id='no'),
        pytest.param(cell(ANSWERED, 'answers', 1, 1, ''), 'yes', (QUESTION_2,), id='yes'),
        pytest.param(ANSWERED, 'answered', (), id='answered'),
    ],
)
def test_line_endings_and_a_byte_order_mark_change_nothing(
    desk, hash_of, mark, ending, page, owner, unanswered
):
    raw = mark + page.text().encode().replace(b'\n', ending)
    assert hash_of(raw) == hash_of(page)
    # Read in one form and checked in the other.
    outcome = desk.write(page).read().write(raw).check()
    assert_passes(outcome, owner, unanswered)
    assert outcome.words == counted(page)


def test_a_byte_order_mark_does_not_hide_a_heading_on_the_first_line(desk):
    text = SETTLED.text()
    first_heading = text[text.index('## Problem') :]
    plain = desk.write(first_heading).read().check()
    marked = desk.write(b'\xef\xbb\xbf' + first_heading.encode()).check()
    assert 'P1' not in plain.ids, plain.output
    assert marked == plain


@pytest.mark.parametrize(
    'value', [r'`str \| None`', r'the rows \| the notes'], ids=['in-a-code-span', 'escaped']
)
def test_a_pipe_inside_a_cell_does_not_split_it(desk, value):
    question = f'May {value} go away?'
    page = replace(
        cell(cell(ASKING, 'changes', 0, 0, value), 'changes', 0, 3, question),
        options=((f'Keep {value}{MARK}', 'one type', 'nothing'), *ASKING.options[1:]),
        answers=(
            (question, f'Yes, {value} may go.', '2026-03-02'),
            ANSWER_ROWS[1],
            ('Option', f'Keep {value}', '2026-03-02'),
        ),
        reading=(
            ('1', 'R1', f'folded in `docs/rules.md`: {value}'),
            ('1', 'R2', f'refused: {value} is in use'),
        ),
    )
    page = cell(cell(page, 'parts', 0, 3, value), 'owners', 0, 1, f'none: {value} costs nothing')
    assert_passes(desk.write(page).read().check(), 'answered')


def test_accents_in_cells_are_read_and_printed(desk):
    question = 'A equipe já não lê o relatório à mão?'
    page = replace(
        cell(ASKING, 'changes', 0, 3, question),
        answers=ANSWER_ROWS[1:],
        reading=(
            ('1', 'R1', 'folded: a seção mudou em `docs/regras.md`'),
            ('1', 'R2', 'refused: não há ação'),
        ),
    )
    page = cell(page, 'parts', 0, 1, 'lê as três páginas')
    desk.write(page).read()
    assert_passes(desk.check(), 'yes', [question])
    # A process of its own, whose output does not go through this one's text layer.
    run = subprocess.run(
        [sys.executable, '-m', 'keel', 'check-design', str(desk.page)],
        capture_output=True,
        check=False,
    )
    assert run.returncode == 0, run.stderr.decode(errors='replace')
    assert question in run.stdout.decode('utf-8')
    answers = ((question, 'Não, ninguém lê.', '2026-03-02'), *page.answers)
    assert_passes(desk.write(replace(page, answers=answers)).check(), 'answered')


@pytest.mark.parametrize(
    ('header', 'translated', 'rule'),
    [
        pytest.param(PARTS_HEADER, 'Parte', 'P2', id='parts'),
        pytest.param(CHANGES_HEADER, 'Hoje', 'P3', id='changes'),
        pytest.param(OWNERS_HEADER, 'Tipo', 'P4', id='owners'),
        pytest.param(OPTIONS_HEADER, 'Caminho', 'P5', id='options'),
    ],
)
def test_a_table_with_another_header_is_not_the_table(desk, header, translated, rule):
    # The headers are exact. P6 may fire too, where the page is left with no hash to compare.
    desk.write(SETTLED).read().read(0, 'second')
    other = table_line((translated, *header[1:]))
    outcome = desk.write(edited(SETTLED.text(), table_line(header), other)).check()
    assert outcome.code == 1, outcome.output
    assert outcome.ids - {'P6'} == {rule}, outcome.output


@pytest.mark.parametrize('kind', ['missing', 'folder', 'not-utf-8'])
def test_a_page_that_cannot_be_read_is_not_judged(desk, kind):
    if kind == 'folder':
        desk.page.mkdir()
    elif kind == 'not-utf-8':
        desk.write(SETTLED.text().replace('Weekly', 'Relatório').encode('latin-1'))
    outcome = desk.check()
    assert outcome.code == 2, outcome.output
    assert not outcome.ids, outcome.output
    assert not outcome.owner_lines, outcome.output


# --- the length of the page -------------------------------------------------------------


def counted(page: Page) -> int:
    """The runs of characters without white space, table marks included, that the count takes in."""
    sections = page.sections()
    kept = {name: body for name, body in sections.items() if name not in ('Reading', 'Answers')}
    text = assemble(page.title, kept).replace(GUIDE, '')
    assert '<!--' not in text
    return len(text.split())


def of_length(page: Page, words: int) -> Page:
    """The page with its problem made longer, until it counts so many words."""
    missing = words - counted(page)
    assert missing > 0
    longer = replace(page, problem=page.problem + ' again' * missing)
    assert counted(longer) == words
    return longer


def test_the_words_of_the_page_are_counted(desk):
    assert desk.write(SETTLED).read().check().words == counted(SETTLED)
    longer = replace(SETTLED, known=f'{SETTLED.known} It is done.')
    assert desk.write(longer).check().words == counted(SETTLED) + 3
    # A row of three cells is its words and four table marks.
    options = (*SETTLED.options, ('Nothing', 'no work', 'no report'))
    assert desk.write(replace(SETTLED, options=options)).check().words == counted(SETTLED) + 9


NOTE = f'<!-- a note\n{"left out " * 40}\n\n-->\n'


@pytest.mark.parametrize(
    'text',
    [
        pytest.param(edited(SETTLED.text(), '## Options\n', f'{NOTE}\n## Options\n'), id='comment'),
        pytest.param(
            with_section(
                SETTLED,
                'Reading',
                f'Two findings {"in all " * 40}\n\n{table(READING_HEADER, SETTLED.reading)}',
            ),
            id='reading',
        ),
        pytest.param(
            with_section(
                SETTLED,
                'Answers',
                f'{table(ANSWERS_HEADER, ())}\nNothing to ask {"at all " * 40}\n',
            ),
            id='answers',
        ),
    ],
)
def test_comments_the_reading_and_the_answers_do_not_move_the_count(desk, text):
    outcome = desk.write(text).read().check()
    assert_passes(outcome, 'no')
    assert outcome.words == counted(SETTLED)


@pytest.mark.parametrize('page', [SETTLED, ANSWERED], ids=['no-question', 'answered'])
def test_a_page_above_1500_words_passes_with_a_warning(desk, page):
    owner = 'answered' if page.answers else 'no'
    at_limit = desk.write(of_length(page, 1500)).read().check()
    assert_passes(at_limit, owner)
    assert (at_limit.words, at_limit.length_warnings) == (1500, [])
    above = desk.write(of_length(page, 1501)).check()
    assert_passes(above, owner)
    assert (above.words, len(above.length_warnings)) == (1501, 1), above.output
    assert 'short' in above.length_warnings[0]


def test_a_page_that_fails_has_the_same_two_lines(desk):
    failing = cell(SETTLED, 'parts', 1, 5, 'maybe')
    outcome = desk.write(failing).read().check()
    assert_fires(outcome, 'P2')
    assert (outcome.words, outcome.length_warnings) == (counted(failing), [])
    longer = desk.write(of_length(failing, 1501)).check()
    assert_fires(longer, 'P2')
    assert (longer.words, len(longer.length_warnings)) == (1501, 1), longer.output


# --- save-reading ------------------------------------------------------------------------


def reading_name(number: int) -> str:
    return 'page.reading.md' if number == 1 else f'page.reading-r{number}.md'


def test_a_reading_is_saved_verbatim_under_its_three_lines(desk):
    text = report(2, 'a seção → “três”')
    before = desk.write(SETTLED).page.read_bytes()
    outcome = desk.save(text)
    assert outcome.code == 0, outcome.output
    assert set(desk.files()) == {'page.md', 'page.reading.md'}
    assert desk.page.read_bytes() == before
    assert desk.header('Parts-hash') != desk.header('Answers')
    rest = desk.saved().split('\n', 3)[3]
    assert rest.endswith(text)
    assert not rest.removesuffix(text).strip()


def test_the_second_line_is_the_hash_of_the_answered_rows(desk):
    empty = hashlib.sha256(b'').hexdigest()
    unanswered = replace(ASKING, answers=tuple((row[0], '', '') for row in ANSWER_ROWS))
    other = cell(ANSWERED, 'answers', 0, 1, 'No, wait.')
    pages = (ASKING, unanswered, ANSWERED, with_part(ANSWERED, 'Collector'), other)
    hashes = []
    for number, page in enumerate(pages, start=1):
        desk.write(page).read(0, f'number {number}')
        hashes.append(desk.header('Answers', reading_name(number)))
    assert hashes[:2] == [empty, empty]
    assert hashes[2] == hashes[3]
    assert len({empty, hashes[2], hashes[4]}) == 3


def test_a_reading_gets_the_number_after_the_highest_one_saved(desk):
    desk.write(SETTLED)
    for number in range(1, 11):
        desk.read(0, f'number {number}')
        assert set(desk.files()) == {'page.md', *(reading_name(n) for n in range(1, number + 1))}
        assert f'(number {number})' in desk.saved(reading_name(number))
    # The number after the last, and not the first name that is free.
    (desk.folder / reading_name(4)).unlink()
    desk.read(0, 'another')
    assert not (desk.folder / reading_name(4)).exists()
    assert '(another)' in desk.saved(reading_name(11))


@pytest.mark.parametrize('number', [1, 2])
def test_a_report_is_refused_when_the_page_already_has_its_rows(desk, number):
    # The page was edited before the report was saved, so its hash would call the edit read.
    if number == 2:
        desk.write(SETTLED).read()
    rows = (*SETTLED.reading, ('2', 'R1', 'folded into the options'))
    before = desk.write(replace(SETTLED, reading=rows[: number + 1])).files()
    outcome = desk.save_as_it_stands(report(note='another'))
    assert outcome.code == 1, outcome.output
    assert desk.files() == before
    # Take the page back to what was read, or remove the rows and send it to a fresh reader.
    assert_says(outcome.prose, 'rows', 'fresh reader')


def test_the_rows_of_an_earlier_reading_do_not_stop_a_save(desk):
    desk.write(SETTLED).read()
    outcome = desk.save_as_it_stands(report(0, 'second'))
    assert outcome.code == 0, outcome.output
    assert_passes(desk.check(), 'no')


def test_a_report_that_cannot_be_written_as_utf_8_is_refused(desk):
    before = desk.write(UNREAD).files()
    transcript = desk.folder.parent / 'agent.jsonl'
    # Half of a pair of code units, which a transcript can carry as an escape.
    line = json.dumps(json.loads(handback(report(0, 'half \ud83d'))))
    transcript.write_text(f'{line}\n', encoding='ascii')
    outcome = keel('save-reading', desk.page, transcript)
    assert outcome.code == 1, outcome.output
    assert desk.files() == before


def test_a_page_named_without_its_folder_is_saved_beside_and_checked(desk, monkeypatch):
    desk.write(UNREAD)
    (desk.folder.parent / 'report.txt').write_text(report(), encoding='utf-8')
    monkeypatch.chdir(desk.folder)
    saved = keel('save-reading', 'page.md', '../report.txt')
    assert saved.code == 0, saved.output
    assert set(desk.files()) == {'page.md', 'page.reading.md'}
    desk.write(SETTLED)
    assert_passes(keel('check-design', 'page.md'), 'no')


def handback(text: str) -> str:
    """A line of a subagent's transcript that hands `text` back."""
    block = {'type': 'tool_use', 'name': 'SubagentHandback', 'input': {'message': text}}
    return json.dumps({'type': 'assistant', 'message': {'content': [block]}}, ensure_ascii=False)


def test_a_transcript_and_the_standard_input_work_as_a_file_does(desk):
    desk.write(UNREAD)
    transcript = desk.folder.parent / 'agent.jsonl'
    lines = (handback(report(1, 'superseded')), handback(report(2, 'the last, ação')))
    transcript.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    outcome = keel('save-reading', desk.page, transcript)
    assert outcome.code == 0, outcome.output
    assert desk.saved().endswith(report(2, 'the last, ação'))
    piped = keel('save-reading', desk.page, '-', given=report(0, 'piped, ação').encode())
    assert piped.code == 0, piped.output
    assert desk.saved(reading_name(2)).endswith(report(0, 'piped, ação'))


# A finding is counted by the line that begins with its number, a full stop and a space, and holds
# everything up to the next such line.
SPREAD = """My own arrangement: one part. I opened the page.

R1. The reader has three gaps, and each stops the team:
- the first page moved;
1. the second page has no owner;
R2 of an older report said so, and its text began with R2. too.

The smallest change is to name an owner.

R2. The builder has no test.

DESIGN-READING: 2 findings
"""


@pytest.mark.parametrize(
    'text',
    [
        pytest.param(SPREAD, id='a-finding-that-holds-a-list'),
        pytest.param(report().replace('\n', '\r\n'), id='crlf'),
        pytest.param(f'{report()}\n  \n\n', id='blank-lines-at-the-end'),
        pytest.param(report().rstrip('\n'), id='no-line-break-at-the-end'),
    ],
)
def test_a_report_in_the_readers_form_is_saved(desk, text):
    outcome = desk.write(SETTLED).save(text)
    assert outcome.code == 0, outcome.output
    # Two findings, which the two rows of the page answer.
    assert_passes(desk.check(), 'no')


def assert_refused(desk: Desk, text: str) -> None:
    """Exit 1, with the page's folder as it was."""
    before = desk.files()
    outcome = desk.save(text)
    assert outcome.code == 1, outcome.output
    assert desk.files() == before


@pytest.mark.parametrize(
    'text',
    [
        pytest.param('', id='empty'),
        pytest.param(edited(report(), 'DESIGN-READING: 2 findings\n', ''), id='no-last-line'),
        pytest.param(f'{report()}\nThat is all.\n', id='text-after-it'),
        pytest.param(edited(report(), ': 2 findings', ': two findings'), id='count-in-words'),
        pytest.param(edited(report(), ': 2 findings', ': 2 findings, all small'), id='more-words'),
        pytest.param(edited(report(), ': 2 findings', ': findings'), id='no-count'),
        pytest.param(edited(report(), ': 2 findings', ': 3 findings'), id='count-above'),
        pytest.param(edited(report(), ': 2 findings', ': 1 finding'), id='count-below'),
        pytest.param(edited(report(), ': 2 findings', ': 0 findings'), id='count-of-none'),
        pytest.param(edited(report(0), ': 0 findings', ': 1 finding'), id='no-finding-numbered'),
        pytest.param(edited(SPREAD, ': 2 findings', ': 3 findings'), id='list-counted-as-one-more'),
    ],
)
def test_a_report_in_another_form_is_refused(desk, text):
    assert_refused(desk.write(SETTLED), text)


def test_the_same_text_is_not_a_second_reading(desk):
    desk.write(SETTLED).read()
    assert_refused(desk, report())
    assert_refused(desk, report().replace('\n', '\r\n'))
    desk.read(0, 'second')
    assert_refused(desk, report(0, 'second'))
    # Not only the latest: with findings, any reading already saved, whatever the page is by now.
    assert_refused(desk.write(with_part(SETTLED, 'Collector')), report())
    # For another page the same text is a reading.
    Desk(desk.folder, 'page-two').write(SETTLED).read()


VALUES_ITEM = f'- **Values shipped:** {SETTLED.values}\n'
DECISIONS_ITEM = f'- **Earlier decisions on where these parts live:** {SETTLED.decisions}\n'


@pytest.mark.parametrize(
    'gone',
    [
        pytest.param(table(PARTS_HEADER, SETTLED.parts), id='parts'),
        pytest.param(table(CHANGES_HEADER, SETTLED.changes), id='what-changes'),
        pytest.param(table(OWNERS_HEADER, SETTLED.owners), id='what-else'),
        pytest.param(VALUES_ITEM, id='values'),
        pytest.param(DECISIONS_ITEM, id='decisions'),
    ],
)
def test_a_page_that_lacks_what_the_hash_covers_gets_no_reading(desk, gone):
    assert_refused(desk.write(edited(SETTLED.text(), gone, '')), report())


@pytest.mark.parametrize('kind', ['missing', 'folder'])
@pytest.mark.parametrize('which', ['page', 'report'])
def test_a_save_with_a_file_that_cannot_be_read_cannot_run(desk, which, kind):
    good = desk.folder.parent / 'report.txt'
    good.write_text(report(), encoding='utf-8')
    bad = desk.folder.parent / 'other.md'
    if kind == 'folder':
        bad.mkdir()
    desk.write(UNREAD)
    before = desk.files()
    outcome = keel('save-reading', *((bad, good) if which == 'page' else (desk.page, bad)))
    assert outcome.code == 2, outcome.output
    assert desk.files() == before
    assert not list(desk.folder.parent.glob('*.reading*'))


# --- A15: a spec that names its page -------------------------------------------------------

SPEC = f"""# Spec: weekly report

- **Status:** ready
- **Kit:** {__version__}
- **Kind:** single-change
- **Requirements:** none
DESIGN
## What is built

The command writes the report. **Acceptance criterion:** running the command writes one file
and exits zero in a test.
"""


@dataclass(frozen=True)
class Gate:
    """One run of `keel check-ready`: what it printed, and what it counted for each check."""

    outcome: Outcome
    probes: dict[str, list[int]]

    @property
    def fired(self) -> set[str]:
        return {check for check, (_, fired, _) in self.probes.items() if fired}

    @property
    def candidates(self) -> int:
        assert 'A15' in self.probes, 'check-ready has no check A15'
        return self.probes['A15'][0]


def run_gate(path: Path, *, full: bool = False) -> Gate:
    ledger = path.parent / 'gate-ledger.jsonl'
    options = [] if full else ['--structure-only']
    outcome = keel('check-ready', path, *options, ledger=ledger)
    last = ledger.read_text(encoding='utf-8').splitlines()[-1]
    return Gate(outcome, json.loads(last)['probes'])


def check_ready(folder: Path, value: str | None, *, full: bool = False) -> Gate:
    """Judge a spec whose header has this `Design:` value, or no such field for None."""
    field = '' if value is None else f'- **Design:** {value}\n'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'spec.md'
    path.write_text(edited(SPEC, 'DESIGN\n', f'{field}\n'), encoding='utf-8')
    return run_gate(path, full=full)


def assert_silent(gate: Gate) -> None:
    """A15 had nothing to look at, and nothing fires."""
    assert gate.candidates == 0, gate.outcome.output
    assert (gate.outcome.code, gate.fired) == (0, set()), gate.outcome.output


def assert_ready(gate: Gate) -> None:
    """A15 looked at the page and found nothing."""
    assert gate.candidates > 0, gate.outcome.output
    assert (gate.outcome.code, gate.fired) == (0, set()), gate.outcome.output


def assert_a15(gate: Gate, *ids: str) -> None:
    """A15 fires, no other check does, and its text names these rules of the page."""
    assert gate.candidates > 0, gate.outcome.output
    assert (gate.outcome.code, gate.fired) == (1, {'A15'}), gate.outcome.output
    assert gate.outcome.ids == set(ids), gate.outcome.output


@pytest.mark.parametrize('page', [SETTLED, ANSWERED], ids=['no-question', 'answered'])
def test_a_spec_whose_page_passes_is_ready(desk, page):
    desk.write(page).read()
    assert_ready(check_ready(desk.folder, 'page.md'))


@pytest.mark.parametrize(
    'value',
    [
        pytest.param(None, id='no-field'),
        pytest.param('none', id='none'),
        pytest.param('none, the choice was made in the issue', id='none-and-words'),
        pytest.param('none | agreed in the meeting', id='none-before-other-words'),
        pytest.param('none\n  see absent.md', id='none-before-a-path-on-the-next-line'),
        pytest.param('', id='empty'),
        pytest.param('none, see absent.md', id='none-before-a-sentence'),
        pytest.param('https://example.org/design', id='link'),
        pytest.param('https://example.org/design.md', id='link-to-a-markdown-file'),
        pytest.param('absent.txt', id='another-suffix'),
        pytest.param('absent.mdx', id='a-suffix-that-only-begins-so'),
        pytest.param('agreed in the meeting of March', id='words'),
    ],
)
def test_a_field_that_names_no_markdown_path_is_silent(desk, value):
    assert_silent(check_ready(desk.folder, value))


def test_the_word_design_outside_the_header_is_not_the_field(desk):
    path = desk.folder / 'spec.md'
    text = f'{edited(SPEC, "DESIGN", "")}\n## Notes\n\n- **Design:** absent.md\n'
    path.write_text(text, encoding='utf-8')
    assert_silent(run_gate(path))


@pytest.mark.parametrize('value', ['page.md', '`page.md`', 'page.md (approved in March)'])
def test_the_field_reads_its_first_word_as_the_path(desk, value):
    # Changed after its only reading, so the page fires where it is found and read.
    desk.write(SETTLED).read().write(with_part(SETTLED, 'Collector'))
    assert_a15(check_ready(desk.folder, value), 'P6')


@pytest.mark.parametrize(
    'value',
    [
        'page.md#problem',
        '`page.md#problem`',
        'page.md:12',
        'page.md:12-20',
        '`page.md:12` (approved in March)',
    ],
)
def test_what_points_inside_the_page_is_not_part_of_its_path(desk, value):
    desk.write(SETTLED).read().write(with_part(SETTLED, 'Collector'))
    assert_a15(check_ready(desk.folder, value), 'P6')


@pytest.mark.parametrize('after', ['', '#problem', ', approved'])
def test_a_path_in_a_code_span_may_have_spaces(desk, after):
    spaced = Desk(desk.folder / 'my design', 'the page').write(SETTLED).read()
    spaced.write(with_part(SETTLED, 'Collector'))
    tail = f'{after}`' if after.startswith('#') else f'`{after}'
    assert_a15(check_ready(desk.folder, f'`my design/the page.md{tail}'), 'P6')


@pytest.mark.parametrize(
    'value',
    [
        pytest.param('see absent.md', id='a-path-that-is-not-the-first-word'),
        pytest.param('my design/page.md', id='spaces-and-no-code-span'),
        pytest.param('[the page](page.md)', id='link'),
        pytest.param('"page.md"', id='quotes'),
        pytest.param('none | page.md', id='none-and-a-path-beside-it'),
        pytest.param('none |\n  page.md', id='none-and-a-path-below-it'),
        pytest.param('the page of the report,\n  page.md', id='on-the-next-line'),
    ],
)
def test_a_value_that_holds_a_path_no_page_was_read_from_is_a_warning(desk, value):
    # The page is there and does not pass, so a check that opened it would fail.
    desk.write(SETTLED)
    gate = check_ready(desk.folder, value)
    assert (gate.outcome.code, gate.fired) == (0, {'A15'}), gate.outcome.output
    assert gate.candidates == 1
    assert not gate.outcome.ids, gate.outcome.output
    assert len(gate.outcome.warnings) == 1, gate.outcome.output
    assert_says(gate.outcome.warnings[0], 'no page', 'path')


@pytest.mark.parametrize(
    'value', ['page.md\n  (approved in March)', '\n  page.md', '`page.md`,\n  as approved?']
)
def test_the_field_goes_on_over_the_indented_lines_right_below_it(desk, value):
    desk.write(SETTLED).read()
    gate = check_ready(desk.folder, value)
    assert_ready(gate)
    assert not gate.outcome.warnings, gate.outcome.output
    desk.write(with_part(SETTLED, 'Collector'))
    assert_a15(check_ready(desk.folder, value), 'P6')


@pytest.mark.parametrize(
    'below',
    [
        pytest.param('\n  - absent.md', id='a-list-item'),
        pytest.param('\n\n  absent.md', id='after-a-blank-line'),
        pytest.param('\nabsent.md', id='not-indented'),
    ],
)
@pytest.mark.parametrize('value', ['', 'agreed in March,'], ids=['empty', 'words'])
def test_the_field_ends_where_no_indented_line_goes_on(desk, value, below):
    assert_silent(check_ready(desk.folder, f'{value}{below}'))


def test_the_path_starts_at_the_root_of_the_repository(tmp_path):
    (tmp_path / '.git').mkdir()
    Desk(tmp_path / 'docs' / 'design').write(SETTLED).read()
    assert_ready(check_ready(tmp_path / 'docs' / 'specs', 'docs/design/page.md'))


def test_a_page_that_is_missing_fires_a15(desk):
    gate = check_ready(desk.folder, 'absent.md')
    assert_a15(gate)
    assert 'absent.md' in gate.outcome.prose


def cannot_be_read(desk: Desk, kind: str) -> str:
    """What `check-ready` says of a page that is of this kind, with `/` in its paths."""
    if kind == 'folder':
        desk.page.mkdir()
    elif kind == 'not-utf-8':
        desk.write(SETTLED.text().replace('Weekly', 'Relatório').encode('latin-1'))
    gate = check_ready(desk.folder, 'page.md')
    assert_a15(gate)
    return re.sub(r'[\\/]+', '/', gate.outcome.prose)


@pytest.mark.parametrize('kind', ['missing', 'folder', 'not-utf-8'])
def test_a_page_that_cannot_be_read_is_named_by_the_full_path_that_was_tried(desk, kind):
    assert desk.page.as_posix() in cannot_be_read(desk, kind)


def test_a_page_that_cannot_be_read_comes_with_the_reason(desk):
    # The same path, missing and then not UTF-8: only the reason can tell the two apart.
    assert cannot_be_read(desk, 'missing') != cannot_be_read(desk, 'not-utf-8')


@pytest.mark.parametrize('rules', [('P2',), ('P2', 'P3')], ids=['one', 'two'])
def test_the_last_violation_says_how_the_page_came_to_be_checked(desk, rules):
    page = cell(SETTLED, 'parts', 1, 5, 'maybe')
    if 'P3' in rules:
        page = cell(page, 'changes', 1, 2, 'maybe')
    gate = check_ready(desk.write(page).read().folder, 'page.md')
    assert_a15(gate, *rules)
    named = [line for line in gate.outcome.lines if re.search(r'\bP[1-6]\b', line)]
    assert len(named) == len(rules), gate.outcome.output
    assert 'Design:' in named[-1] and '`none`' in named[-1], gate.outcome.output
    assert not [line for line in named[:-1] if 'Design:' in line], gate.outcome.output


@pytest.mark.parametrize('full', [False, True], ids=['structure-only', 'full'])
def test_each_violation_of_the_page_is_an_a15_with_its_own_id(desk, full):
    page = cell(cell(SETTLED, 'parts', 1, 5, 'maybe'), 'changes', 1, 2, 'maybe')
    desk.write(page).read()
    assert_fires(desk.check(), 'P2', 'P3')
    gate = check_ready(desk.folder, 'page.md', full=full)
    assert gate.candidates > 0
    assert gate.outcome.code == 1, gate.outcome.output
    assert gate.outcome.ids == {'P2', 'P3'}, gate.outcome.output
    assert gate.probes['A15'][1] == 2, gate.probes['A15']
    assert full or gate.fired == {'A15'}


def test_a_page_that_waits_for_the_owner_fires_a15(desk):
    desk.write(ASKING).read()
    assert_a15(check_ready(desk.folder, 'page.md'))
    desk.write(cell(ANSWERED, 'answers', 2, 1, ''))
    assert_a15(check_ready(desk.folder, 'page.md'))


def test_the_warning_of_the_way_out_is_passed_on(desk):
    desk.write(SETTLED).read().read(0, 'second').write(with_part(SETTLED, 'Collector'))
    gate = check_ready(desk.folder, 'page.md')
    assert (gate.outcome.code, gate.fired) == (0, {'A15'}), gate.outcome.output
    assert_says_the_change_was_not_read(gate.outcome.reading_warnings)
    assert 'page.md' in gate.outcome.reading_warnings[0], gate.outcome.output


def test_the_warning_of_a_reading_that_is_gone_is_passed_on(desk):
    desk.write(UNREAD).read(0).read(0, 'second')
    (desk.folder / reading_name(1)).unlink()
    gate = check_ready(desk.folder, 'page.md')
    assert (gate.outcome.code, gate.fired) == (0, {'A15'}), gate.outcome.output
    assert_names_a_reading_that_is_gone(gate.outcome.reading_warnings, 1)
    assert 'page.md' in gate.outcome.reading_warnings[0], gate.outcome.output


def test_the_warnings_about_a_question_and_a_date_are_passed_on(desk):
    page = cell(SETTLED, 'options', 0, 2, 'the searches; is that fine?')
    page = replace(page, answers=(('Option', 'One command', 'soon'),))
    gate = check_ready(desk.write(page).read().folder, 'page.md')
    assert (gate.outcome.code, gate.fired) == (0, {'A15'}), gate.outcome.output
    assert len(gate.outcome.reading_warnings) == 2, gate.outcome.output
    for heading in ('Options', 'Answers'):
        named = [line for line in gate.outcome.reading_warnings if heading in line]
        assert len(named) == 1, gate.outcome.output
        assert 'page.md' in named[0], gate.outcome.output


@pytest.mark.parametrize(
    ('page', 'heading'),
    [
        pytest.param(
            cell(SETTLED, 'changes', 1, 3, 'none: the bucket is deleted, is that fine?'),
            'What changes or goes away',
            id='reason-in-changes',
        ),
        pytest.param(
            cell(SETTLED, 'owners', 1, 1, 'none: the bucket is deleted, is that fine?'),
            OWNERS,
            id='reason-in-owners',
        ),
        pytest.param(
            cell(SETTLED, 'reading', 1, 2, 'refused: who would open it?'),
            '"Reading"',
            id='what-was-done',
        ),
        pytest.param(
            beside_the_table(SETTLED, 'What changes or goes away', 'Is it used?'),
            'What changes or goes away',
            id='text-of-changes',
        ),
        pytest.param(beside_the_table(SETTLED, OWNERS, 'Is it used?'), OWNERS, id='text-of-owners'),
    ],
)
def test_the_warning_about_a_question_nobody_is_asked_is_passed_on(desk, page, heading):
    gate = check_ready(desk.write(page).read().folder, 'page.md')
    assert (gate.outcome.code, gate.fired) == (0, {'A15'}), gate.outcome.output
    assert not gate.outcome.ids, gate.outcome.output
    assert_warns_once(gate.outcome, heading, 'page.md')


def test_a_spec_is_still_read_as_it_was(desk):
    # Its own check sees the mark in a block that stands deeper than its step.
    path = desk.folder / 'spec.md'
    block = '\n1. Run it:\n\n    ```\n    TBD\n    ```\n'
    path.write_text(f'{edited(SPEC, "DESIGN", "")}{block}', encoding='utf-8')
    gate = run_gate(path)
    assert (gate.outcome.code, gate.fired) == (1, {'A3'}), gate.outcome.output


def test_the_length_of_the_page_is_not_passed_on(desk):
    desk.write(of_length(SETTLED, 1501)).read()
    assert desk.check().length_warnings
    gate = check_ready(desk.folder, 'page.md')
    assert_ready(gate)
    assert not gate.outcome.warnings, gate.outcome.output
    assert not re.search(r'words:|\b1,?50[01]\b', gate.outcome.output), gate.outcome.output


def header_lines(path: Path) -> list[str]:
    return path.read_text(encoding='utf-8').split('\n## ', 1)[0].splitlines()


def test_both_spec_templates_have_the_field():
    full = header_lines(TEMPLATES / 'spec-template.md')
    core = header_lines(TEMPLATES / 'core' / 'spec-template.md')
    fields = [line for line in full if line.startswith('- **Design:** none | <')]
    assert len(fields) == 1
    assert full[full.index(fields[0]) - 1].startswith('- **Requirements:**')
    # The core template has no `Requirements:` field, so only the line itself is asked of it.
    assert fields[0] in core


def test_a_spec_fresh_from_the_template_names_no_page(tmp_path):
    path = tmp_path / 'spec.md'
    assert keel('new-spec', path).code == 0
    gate = run_gate(path)
    assert (gate.candidates, 'A15' in gate.fired) == (0, False), gate.outcome.output


# --- what the documents say ------------------------------------------------------------------


def test_the_changelog_says_what_a15_asks_of_a_consumer():
    entries = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8').split('\n- ')
    on_a15 = [one_line(entry) for entry in entries if re.search(r'\bA15\b', entry)]
    owed = ('(consumer-affecting)', 'Design:', '`none`')
    assert [entry for entry in on_a15 if all(words in entry for words in owed)], (
        'no entry of the changelog on A15 has the marker, the field and the way to turn it off'
    )


@pytest.mark.parametrize('command', ['keel save-reading', 'keel check-design'])
def test_the_reference_describes_the_command(command):
    assert command in (ROOT / 'docs' / 'cli-reference.md').read_text(encoding='utf-8')


def test_the_changelog_says_what_none_does_to_a_certified_spec():
    changelog = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')
    release = changelog.partition('\n## [0.30.0]')[2].partition('\n## [')[0]
    on_a15 = [entry for entry in release.split('\n- ') if re.search(r'\bA15\b', entry)]
    owed = ('`none`', 'certified', 'hash')
    assert [entry for entry in on_a15 if all(word in one_line(entry) for word in owed)]


@pytest.mark.parametrize('words', ['header is in bold', 'words of the first'])
def test_the_changelog_marks_the_fixes_that_move_an_exit_code(words):
    entries = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8').split('\n- ')
    (entry,) = [one_line(entry) for entry in entries if words in one_line(entry)]
    assert '(consumer-affecting)' in entry
    assert 'bold' not in words or 'anywhere else on the page' in entry.lower()


@pytest.mark.parametrize('sheet', ['definition-of-ready.md', 'core/definition-of-ready.md'])
def test_both_definition_of_ready_sheets_say_when_an_unread_change_fails(sheet):
    lines = (TEMPLATES / sheet).read_text(encoding='utf-8').splitlines()
    (a15,) = [line for line in lines if line.startswith('A15 ')]
    assert len(a15.split()) <= 61
    # After the only reading it fails; after a later one it warns, unless an answer came since.
    for words in ('only reading', 'later', 'answer', 'warn'):
        assert words in a15, a15
    assert 'P id' not in a15
    silent = a15.rpartition('. ')[2]
    assert '`none`' in silent and 'silent' in silent, silent
    # Text with `.md` in it is no longer silent.
    assert 'any other text' not in silent


def reference() -> str:
    return one_line((ROOT / 'docs' / 'cli-reference.md').read_text(encoding='utf-8'))


@pytest.mark.parametrize(
    'words',
    [
        pytest.param((r'\bloss', r'\bprose\b', r'\bcode\b', r'\bse(?:e|en|es)\b'), id='a-loss'),
        pytest.param((r'\bedit', r'\bno row\b', r'\bse(?:e|en|es)\b'), id='an-edit'),
        pytest.param((r'\bproof of form\b',), id='the-version-read'),
        pytest.param((r'\banswer says\b',), id='what-an-answer-says'),
        pytest.param((r'`folded`', r'\bchang'), id='what-a-finding-folded-changed'),
    ],
)
def test_the_reference_says_what_the_check_does_not_see(words):
    sentences = re.split(r'(?<=[.!?])\s+', reference())
    assert [said for said in sentences if all(re.search(word, said) for word in words)]


@pytest.mark.parametrize(
    'gone',
    [
        pytest.param('the first name that is free', id='the-number-of-a-reading'),
        pytest.param('the only sign is the count', id='a-path-that-was-not-read'),
        pytest.param(r'stands in a code span or is written `\|`', id='a-pipe-in-a-cell'),
    ],
)
def test_the_reference_no_longer_says_what_changed(gone):
    assert gone not in reference()


@pytest.mark.parametrize(
    'words',
    [
        pytest.param((r'\bquestion mark\b', r'(?i)\bwarn'), id='a-question-in-the-wrong-place'),
        pytest.param((r'\bbrackets\b',), id='text-in-brackets'),
        pytest.param((r'\bTBD\b',), id='the-marks-of-unfinished-text'),
        pytest.param((r'\bdate\b', r'\bdigit\b'), id='the-date-of-an-answer'),
        pytest.param((r'\bquotation marks?\b',), id='how-texts-are-compared'),
    ],
)
def test_the_reference_gives_the_rules_on_what_a_page_says(words):
    section = reference().partition('## The design page')[2].partition(' ## ')[0]
    sentences = re.split(r'(?<=[.!?])\s+', section)
    assert [said for said in sentences if all(re.search(word, said) for word in words)]


def test_the_reference_names_the_other_places_where_a_question_warns():
    page = (ROOT / 'docs' / 'cli-reference.md').read_text(encoding='utf-8')
    section = page.partition('\n## The design page\n')[2].partition('\n## ')[0]
    # The paragraphs and list items on a question that is not asked, and its warning.
    said = ' '.join(
        one_line(block)
        for block in re.split(r'\n\s*\n|\n- ', section)
        if re.search(r'(?i)\bquestion mark|\basked\b', block) and re.search(r'(?i)\bwarn', block)
    )
    places = {
        'a reason': r'`none:`',
        'what was done': r'(?i)\bwhat was done\b',
        'the text of the two sections': r'(?i)\b(?:text|prose|paragraphs?)\b',
    }
    assert [place for place, words in places.items() if not re.search(words, said)] == []


def test_the_disposition_of_a15_counts_a_value_that_names_no_page():
    page = (ROOT / 'docs' / 'evidence.md').read_text(encoding='utf-8')
    section = page.partition('\n### A15, pre-registered\n')[2].partition('\n### ')[0]
    # A value with `.md` in it from which no page was read is a candidate too.
    assert '`.md`' in section
