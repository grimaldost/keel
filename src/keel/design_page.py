"""The design page: its reader, its checks and its saved readings (ADR-0022).

A design page is one page, written from the template `design-page.md` before anyone specifies or
builds. `parse_page` turns its text into a `Page`; `judge` holds a page and its saved readings to
P1-P6, which are about form (ADR-0002): whether a design is good is for the reader and the owner.
Both are pure. `check_design` and `save_reading` open the files, each once, and are what
`keel check-design`, `keel save-reading` and A15 of `keel check-ready` call.
"""

import hashlib
import json
import os
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from itertools import count, groupby
from pathlib import Path

from keel.check_ready import (
    _EMPTY_CELL_RE,
    _anchor_shaped,
    _field,
    _field_lines,
    _mask_fenced,
    _mask_inline_spans,
    _plain_cell,
    _split_cells,
)
from keel.errors import format_error
from keel.models import Violation, Warning

Row = tuple[str, ...]
Rows = tuple[Row, ...]

# What the check reads of the template, spelled as the template spells it;
# tests/test_design_page_details.py holds these to the packaged file.
PROBLEM = 'Problem'
PARTS = 'How it works'
CHANGES = 'What changes or goes away'
OWNERS = "What else is the owner's"
OPTIONS = 'Options'
KNOWN = 'How we will know'
READING = 'Reading'
ANSWERS = 'Answers'
HEADINGS = (PROBLEM, PARTS, CHANGES, OWNERS, OPTIONS, KNOWN, READING, ANSWERS)
HEADERS: Mapping[str, Row] = {
    PARTS: (
        'Part',
        'What it does',
        'Where it lives',
        'What it reads',
        'Who writes what it reads',
        'Reaches someone who has only what is published?',
    ),
    CHANGES: ('Today', 'Becomes', 'Does the replacement work today?', 'Question for the owner'),
    OWNERS: ('Kind', 'Question for the owner'),
    OPTIONS: ('Option', 'What it gains', 'What it loses'),
    READING: ('Reading', 'Finding', 'What was done'),
    ANSWERS: ('Question', "Answer, in the owner's words", 'Date'),
}
COUPLING = 'One part coming to depend on another'
KINDS = ('Money', 'Credentials or private data', 'Public, or hard to undo', COUPLING)
VALUES = 'Values shipped'
DECISIONS = 'Earlier decisions on where these parts live'
VERSION_READ = 'Current version read'
NOTHING_CHANGES = 'Nothing in use changes.'
MARK_RE = re.compile(r'\(recommended\)', re.IGNORECASE)
PATHS = '<paths>'
PLACEHOLDERS = (
    '<name>',
    '<What is wrong today, for whom, with the evidence. No solution here.>',
    '<The steps, in order, as someone using it sees them.>',
    '<each default, and whose it is; a personal limit, path or preference is never a default>',
    '<each by link, followed or asked to change; or none>',
    PATHS,
    '<The problem reproduced before and after, and the number that accepts the result.>',
)

WORD_LIMIT = 1500
_REASON_WORDS = 3
_FRESH_READER = (
    'send the page to a fresh reader (the `design-reader` agent) and save its report with '
    '`keel save-reading`'
)


# --- the page, as the checks read it ------------------------------------------


def _one_line(text: str) -> str:
    return ' '.join(text.split())


def _mask_comments(text: str) -> str:
    """Space-fill each HTML comment, so that every line keeps its number and its length.

    A comment is looked for where a reader would see its mark: `<!--` inside code opens none, and
    a fence inside a comment opens no block. One that nothing closes runs to the end.
    """
    while True:
        prose = _mask_inline_spans(_mask_fenced(text)).split('\n')
        number = next((i for i, line in enumerate(prose) if '<!--' in line), None)
        if number is None:
            return text
        above = sum(len(line) + 1 for line in text.split('\n')[:number])
        start = above + prose[number].index('<!--')
        closing = text.find('-->', start + 4)
        end = len(text) if closing < 0 else closing + 3
        text = text[:start] + re.sub(r'[^\n]', ' ', text[start:end]) + text[end:]


def _table(body: str, header: Row) -> Rows | None:
    """The rows of every table of `body` that has this header, or None when no table has it."""
    rows: Rows | None = None
    for in_table, lines in groupby(body.split('\n'), lambda line: line.strip().startswith('|')):
        if not in_table:
            continue
        cells = [tuple(_one_line(cell) for cell in _split_cells(line)) for line in lines]
        ruled = len(cells) > 1 and all(re.fullmatch(':?-+:?', cell) for cell in cells[1])
        if ruled and cells[0] == header:
            rows = (rows or ()) + tuple(cells[2:])
    return rows


def _listed(body: str, label: str) -> str:
    """What the page writes under a label such as `**Values shipped:**`, on one line.

    That is the rest of the label's line and the lines below it: wrapped text and the items of a
    list. The next label, a table, a heading, or a paragraph of its own ends it.
    """
    found: list[str] = []
    inside = after_blank = False
    for line in body.split('\n'):
        if any(_field_lines(line, name) for name in (VALUES, DECISIONS, VERSION_READ)):
            inside = bool(_field_lines(line, label))
            if inside:
                found.append(_field(line, label))
        elif line.lstrip().startswith(('|', '#')) or (
            after_blank and re.match(r'(?![-*+] |\d+[.)] )\S', line)
        ):
            inside = False
        elif inside:
            found.append(line)
        after_blank = not line.strip()
    return _one_line(' '.join(found))


@dataclass(frozen=True, slots=True)
class Page:
    """A design page: its sections, its tables by heading (None for one that is not there)."""

    # Heading -> its text with fenced blocks blank; a section with nothing written has ''.
    sections: Mapping[str, str]
    tables: Mapping[str, Rows | None]
    values: str
    decisions: str
    current: str
    placeholders: tuple[str, ...]
    words: int

    @property
    def parts(self) -> Rows | None:
        return self.tables[PARTS]

    @property
    def changes(self) -> Rows | None:
        return self.tables[CHANGES]

    @property
    def owners(self) -> Rows | None:
        return self.tables[OWNERS]

    @property
    def reading(self) -> Rows | None:
        return self.tables[READING]

    @property
    def answers(self) -> Rows | None:
        return self.tables[ANSWERS]

    @property
    def options(self) -> list[tuple[str, bool]]:
        """Each option's name, without the mark, and whether it is the recommended one."""
        cells = [row[0] for row in self.tables[OPTIONS] or ()]
        named = [(_option_name(cell), MARK_RE.search(cell) is not None) for cell in cells]
        return [(name, marked) for name, marked in named if name]

    @property
    def questions(self) -> list[str]:
        """The questions for the owner, in the order of the page, each once."""
        found: dict[str, str] = {}
        for heading in self.sections:
            if heading in (CHANGES, OWNERS):
                for row in self.tables[heading] or ():
                    if len(row) == len(HEADERS[heading]) and _is_question(row[-1]):
                        found.setdefault(_key(row[-1]), row[-1])
        return list(found.values())

    @property
    def answered(self) -> list[Row]:
        """The rows of "Answers" whose answer and date are both filled."""
        return [
            row for row in self.answers or () if len(row) == 3 and all(_filled(c) for c in row[1:])
        ]

    @property
    def counted(self) -> list[Row]:
        """The answered rows that count: the one of `Option` has to name an option of the page."""
        return [
            row for row in self.answered if not _is_option(row) or self.option_named(row[1]) != ''
        ]

    @property
    def unanswered(self) -> list[str]:
        """What the owner still owes: his questions, then `Option`. Empty with no question."""
        given = {_key(row[0]) for row in self.counted}
        owed = [question for question in self.questions if _key(question) not in given]
        if self.questions and not any(_is_option(row) for row in self.counted):
            owed.append('Option')
        return owed

    def option_named(self, answer: str) -> str:
        """The option whose name the answer begins with, the longest where several do, or ''."""
        said = _option_name(answer)
        named = [name for name, _ in self.options if re.match(rf'{re.escape(name)}(?![\w-])', said)]
        return max(named, key=len, default='')

    @property
    def lacks(self) -> tuple[str, ...]:
        """The tables and lists that the hash covers and the page does not have."""
        tables = [
            f'the table `{_header_line(heading)}` under "{heading}"'
            for heading in (PARTS, CHANGES, OWNERS, OPTIONS)
            if self.tables[heading] is None
        ]
        return (*tables, *(f'the list "{name}" under the parts table' for name in self.no_list))

    @property
    def no_list(self) -> list[str]:
        """The lists under the parts table that are missing or have nothing written."""
        return [
            name for name, text in ((VALUES, self.values), (DECISIONS, self.decisions)) if not text
        ]

    @property
    def parts_hash(self) -> str:
        """The hash of what decides the design, or '' for a page that lacks some of it."""
        if self.lacks:
            return ''
        marked = [name for name, marked in self.options if marked]
        tables = [self.parts, self.changes, self.owners]
        return _digest([tables, self.values, self.decisions, marked])

    @property
    def answers_hash(self) -> str:
        """The hash of the answers that count, in any order, or of the empty text with none."""
        return _digest(sorted(self.counted))


def _digest(value: list) -> str:
    text = json.dumps(value, ensure_ascii=False) if value else ''
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def parse_page(text: str) -> Page:
    """Read a design page from its text."""
    shown = _mask_comments('\n'.join(text.splitlines()))
    # Fenced text is an example: it fills a section and it counts as words, and no heading, table
    # or label is read from it.
    live = _mask_fenced(shown)
    bodies: dict[str, list[str]] = {}
    written: set[str] = set()
    words = 0
    heading = ''
    for line, seen in zip(live.split('\n'), shown.split('\n'), strict=False):
        if (match := re.match(r'##[ \t]+(.+?)[ \t]*$', line)) is not None:
            heading = match.group(1)
            bodies.setdefault(heading, [])
        elif heading:
            bodies[heading].append(line)
            if seen.strip():
                written.add(heading)
        if heading not in (READING, ANSWERS):
            words += len(seen.split())
    sections = {name: '\n'.join(lines) if name in written else '' for name, lines in bodies.items()}
    # A section whose only text is fenced has text, and no line of it is live.
    sections |= {name: '\n' for name in written if not sections[name]}
    prose = _one_line(_mask_inline_spans(live))
    parts, changes = sections.get(PARTS, ''), sections.get(CHANGES, '')
    return Page(
        sections=sections,
        tables={name: _table(sections.get(name, ''), header) for name, header in HEADERS.items()},
        values=_listed(parts, VALUES),
        decisions=_listed(parts, DECISIONS),
        current=_listed(changes, VERSION_READ),
        placeholders=tuple(found for found in PLACEHOLDERS if found in prose),
        words=words,
    )


# --- one cell -----------------------------------------------------------------


def _key(cell: str) -> str:
    """The text two cells are compared by: an escaped pipe is the pipe it shows."""
    return _one_line(cell.replace('\\|', '|'))


def _filled(cell: str) -> bool:
    """Whether a cell says something; a dash alone does not."""
    return _EMPTY_CELL_RE.fullmatch(cell) is None


def _begins(cell: str, *words: str) -> bool:
    """Whether a cell begins with one of the words, whole, whatever its case and emphasis."""
    either = '|'.join(re.escape(word) for word in words)
    return re.match(rf'(?:{either})(?![\w-])', _plain_cell(cell), re.IGNORECASE) is not None


def _reason(cell: str, word: str) -> str | None:
    """What a cell says after `none:` or `refused:`, or None when it does not begin with it."""
    match = re.match(rf'{word}:(.*)', _plain_cell(cell), re.IGNORECASE)
    return match.group(1) if match is not None else None


def _count_words(text: str) -> int:
    return sum(1 for word in text.split() if any(char.isalnum() for char in word))


def _is_question(cell: str) -> bool:
    return '?' in cell and _reason(cell, 'none') is None


def _question_fault(cell: str) -> str:
    """What is wrong with a cell of a question column, or '' for a question or a reason."""
    if _is_question(cell):
        return ''
    reason = _reason(cell, 'none')
    if reason is None:
        return (
            'the question cell holds neither a question nor `none:` and a reason: write the '
            'question, with its question mark, or say why there is none.'
        )
    if _count_words(reason) < _REASON_WORDS:
        return f'the reason after `none:` is too short: give it in {_REASON_WORDS} words or more.'
    return ''


def _option_name(cell: str) -> str:
    return _key(_plain_cell(MARK_RE.sub(' ', cell)))


def _is_option(row: Row) -> bool:
    """Whether a row of "Answers" is the one that holds the owner's choice."""
    return _plain_cell(row[0]).lower() == 'option'


def _names_a_path(text: str) -> bool:
    tokens = [token.rstrip('.:') for token in re.split(r'[\s,;()<>`*"\']+', text)]
    return any(
        _anchor_shaped(token.replace('\\', '/'))
        and any(char.isalnum() for char in token)
        and token.lower() not in ('n/a', 'e.g', 'i.e')
        for token in tokens
    )


# --- the saved readings -------------------------------------------------------

_SAVED_RE = re.compile(r'Parts-hash: ([0-9a-f]{64})\nAnswers: ([0-9a-f]{64})\n+')
_FINDING_RE = re.compile(r'^R([0-9]+)\. ', re.MULTILINE)
_LAST_LINE_RE = re.compile(r'DESIGN-READING: (?:([0-9]+) findings|1 finding)')


@dataclass(frozen=True, slots=True)
class SavedReading:
    """One saved reading of a page. `text` is None when its file cannot be read as text."""

    number: int
    name: str
    text: str | None

    @property
    def hashes(self) -> tuple[str, str] | None:
        """The page's two hashes when it was read, or None for a file that has lost them."""
        match = _SAVED_RE.match(self.text or '')
        return (match.group(1), match.group(2)) if match is not None else None

    @property
    def report(self) -> str:
        return _SAVED_RE.sub('', self.text or '', count=1)

    @property
    def findings(self) -> list[int]:
        return _findings(self.report)


def _findings(report: str) -> list[int]:
    """The number of each finding of a report: a line that begins with `R<n>. ` opens one."""
    return [int(number) for number in _FINDING_RE.findall(report)]


# --- the checks ---------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class DesignReport:
    """What the checks found on a page, and who decides when they found nothing."""

    violations: tuple[Violation, ...]
    warnings: tuple[Warning, ...]
    words: int
    questions: tuple[str, ...]
    unanswered: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return not self.violations

    @property
    def owner(self) -> str:
        """`no` with no question, else `yes` until every answer is written, then `answered`."""
        if not self.questions:
            return 'no'
        return 'yes' if self.unanswered else 'answered'


def describe(violation: Violation) -> str:
    """A violation as one line: the rule, the place, what is wrong and what to do."""
    return f'{violation.check}: {violation.where}: {violation.message}'


# (where, message), before a rule's id is put on it.
Finding = tuple[str, str]


def judge(page: Page, readings: Iterable[SavedReading]) -> DesignReport:
    """Hold a page and its saved readings to P1-P6."""
    saved = sorted(readings, key=lambda reading: reading.number)
    rules: tuple[tuple[str, str, Callable[[Page], Iterable[Finding]]], ...] = (
        ('P2', PARTS, _check_parts),
        ('P3', CHANGES, _check_changes),
        ('P4', OWNERS, _check_owners),
        ('P5', OPTIONS, _check_options),
    )
    found = [('P1', finding) for finding in _check_text(page)]
    for check, heading, rule in rules:
        # A section that is missing or empty is P1's, and the rule that reads it stays silent.
        if page.sections.get(heading):
            found += [(check, finding) for finding in rule(page)]
    found += [('P5', finding) for finding in _check_answers_header(page)]
    found += [('P6', finding) for finding in _check_findings(page, saved)]
    changed, unread = _check_hash(page, saved)
    found += [('P6', finding) for finding in changed]
    return DesignReport(
        violations=tuple(Violation(where, message, check) for check, (where, message) in found),
        warnings=tuple(Warning('P6', message) for message in unread),
        words=page.words,
        questions=tuple(page.questions),
        unanswered=tuple(page.unanswered),
    )


def _header_line(heading: str) -> str:
    return f'| {" | ".join(HEADERS[heading])} |'


def _no_table(heading: str) -> Finding:
    return (
        f'"{heading}"',
        f'no table has the header `{_header_line(heading)}`: add the table, with its header in '
        "the template's words.",
    )


def _row(heading: str, number: int) -> str:
    return f'"{heading}", row {number}'


def _row_shape(heading: str, row: Row) -> str:
    """What is wrong with the cells of a row before what they say is read, or ''."""
    header = HEADERS[heading]
    if len(row) != len(header):
        return (
            f'the row has {len(row)} cells and the table {len(header)} columns: write one cell '
            'for each column, and a pipe inside a cell as `\\|`.'
        )
    empty = [name for name, cell in zip(header, row, strict=True) if not _filled(cell)]
    if empty:
        return f'nothing is written in {_quoted(empty)}: fill each cell.'
    return ''


def _quoted(names: Iterable[str]) -> str:
    return ', '.join(f'"{name}"' for name in names)


def _check_text(page: Page) -> Iterable[Finding]:
    """P1: the eight headings, each with text, and no placeholder of the template."""
    for heading in HEADINGS:
        if heading not in page.sections:
            yield (
                f'"{heading}"',
                f"the heading `## {heading}` is missing: add it, in the template's words.",
            )
        elif not page.sections[heading] and heading not in (READING, ANSWERS):
            yield f'"{heading}"', 'nothing is written under the heading: write the section.'
    for placeholder in page.placeholders:
        yield (
            'the page',
            f"the template's placeholder {placeholder} is still there: write what it asks for in "
            'its place.',
        )


def _check_parts(page: Page) -> Iterable[Finding]:
    """P2: the parts table has a row, and each row says whether the part reaches everyone."""
    if page.parts is None:
        yield _no_table(PARTS)
        return
    if not page.parts:
        yield f'"{PARTS}"', 'the parts table has no row: write one for each part.'
    for number, row in enumerate(page.parts, 1):
        if fault := _row_shape(PARTS, row):
            yield _row(PARTS, number), fault
        elif not _begins(row[-1], 'yes', 'no', 'not published'):
            yield (
                _row(PARTS, number),
                f'the last cell reads {row[-1]!r}: begin it with `yes`, `no` or `not published`.',
            )


def _check_changes(page: Page) -> Iterable[Finding]:
    """P3: each change says whether its replacement works today, and what the owner is asked."""
    if page.changes is None:
        yield _no_table(CHANGES)
    elif not page.changes and not _says_nothing_changes(page.sections[CHANGES]):
        yield (
            f'"{CHANGES}"',
            f'the table has no row: write one for each change, or `{NOTHING_CHANGES}` under it.',
        )
    if not _names_a_path(page.current) and PATHS not in page.current:
        yield (
            f'"{CHANGES}"',
            f'the line `{VERSION_READ}:` names no path: name the files you read as they are today.',
        )
    for number, row in enumerate(page.changes or (), 1):
        where = _row(CHANGES, number)
        if fault := _row_shape(CHANGES, row):
            yield where, fault
            continue
        if not _begins(row[2], 'yes', 'no'):
            yield where, f'"{HEADERS[CHANGES][2]}" reads {row[2]!r}: begin it with `yes` or `no`.'
        if _begins(row[2], 'no') and _reason(row[3], 'none') is not None:
            yield (
                where,
                'the replacement does not work today, so `none:` is refused: ask the owner '
                'about what is lost until it does.',
            )
        elif fault := _question_fault(row[3]):
            yield where, fault


def _says_nothing_changes(section: str) -> bool:
    """Whether the fixed sentence stands under the table, and not above it."""
    return NOTHING_CHANGES in _one_line(re.split(r'\n[ \t]*\|', section)[-1])


def _check_owners(page: Page) -> Iterable[Finding]:
    """P4: each of the four kinds has a question or a reason."""
    if page.owners is None:
        yield _no_table(OWNERS)
        return
    kinds = {_key(_plain_cell(row[0])) for row in page.owners}
    if missing := [kind for kind in KINDS if kind not in kinds]:
        yield f'"{OWNERS}"', f'no row for {_quoted(missing)}: add it, with its question or `none:`.'
    unreached = any(_begins(row[-1], 'no') for row in page.parts or ())
    for number, row in enumerate(page.owners, 1):
        where = _row(OWNERS, number)
        if fault := _row_shape(OWNERS, row) or _question_fault(row[1]):
            yield where, fault
        elif unreached and _key(_plain_cell(row[0])) == COUPLING and not _is_question(row[1]):
            yield (
                where,
                'a part of the parts table answers `no`, so `none:` is refused: ask the owner '
                'whether the design may depend on what is not published.',
            )


def _check_options(page: Page) -> Iterable[Finding]:
    """P5: a choice between two options or more, one recommended, and the owner's answer is it."""
    if page.tables[OPTIONS] is None:
        yield _no_table(OPTIONS)
        return
    if len(page.options) < 2:
        yield (
            f'"{OPTIONS}"',
            'there are not two options: write at least one more, and make one of them much '
            'smaller.',
        )
    marked = [name for name, is_marked in page.options if is_marked]
    if len(marked) != 1:
        yield (
            f'"{OPTIONS}"',
            f'{len(marked)} options carry `(recommended)`: put it on exactly one, the one the '
            'tables describe.',
        )
    for row in page.answered:
        if not _is_option(row):
            continue
        if not (named := page.option_named(row[1])):
            yield (
                f'"{ANSWERS}"',
                f'the answer of `Option` begins with the name of no option: ask the owner which '
                f'one it is, and add it to "{OPTIONS}" if it is not there.',
            )
        elif len(marked) == 1 and named != marked[0]:
            yield (
                f'"{ANSWERS}"',
                f'the owner chose "{named}" and the page recommends "{marked[0]}": rewrite the '
                f'tables for the choice, move the mark `(recommended)` to it, and {_FRESH_READER}.',
            )


def _has_other_table(page: Page, heading: str) -> bool:
    """Whether a section has a table and none with the header the check reads."""
    lines = page.sections.get(heading, '').split('\n')
    return page.tables[heading] is None and any(line.strip().startswith('|') for line in lines)


def _check_answers_header(page: Page) -> Iterable[Finding]:
    if _has_other_table(page, ANSWERS):
        yield _no_table(ANSWERS)


def _check_findings(page: Page, readings: list[SavedReading]) -> Iterable[Finding]:
    """P6: the page was read, and each finding has a row that folds it or refuses it."""
    where = f'"{READING}"'
    if not readings:
        yield where, f'no reading of the page is saved: {_FRESH_READER}.'
    for reading in readings:
        if reading.hashes is None:
            yield (
                where,
                f'`{reading.name}` is not as `keel save-reading` left it: put it back, or delete '
                'it and save the report again.',
            )
    findings = [(reading, number) for reading in readings for number in reading.findings]
    if READING not in page.sections:
        return
    if _has_other_table(page, READING) or (findings and page.reading is None):
        yield _no_table(READING)
        return
    said: dict[tuple[str, str], list[str]] = {}
    for row in page.reading or ():
        reading_number, finding, done = (*(_plain_cell(cell) for cell in row), '', '')[:3]
        said.setdefault((reading_number, finding), []).append(done)
    for reading in readings:
        cells = {
            number: said.get((str(reading.number), f'R{number}')) for number in reading.findings
        }
        if missing := [f'R{number}' for number, done in cells.items() if done is None]:
            yield (
                where,
                f'reading {reading.number}: no row for {", ".join(missing)}: give each finding a '
                'row of its own, with `folded`, or `refused:` and the reason.',
            )
        for number, done in cells.items():
            if done is not None and not any(_settles(cell) for cell in done):
                yield (
                    where,
                    f'reading {reading.number}, R{number}: "{HEADERS[READING][2]}" says neither '
                    '`folded` nor `refused:` with a reason: write one of the two.',
                )


def _settles(done: str) -> bool:
    return _begins(done, 'folded') or _count_words(_reason(done, 'refused') or '') > 0


def _check_hash(page: Page, readings: list[SavedReading]) -> tuple[list[Finding], list[str]]:
    """P6: the page is as its latest reader read it. Violations, and warnings.

    From the second reading on, a change is a warning, so that readings end; an answer written
    since then makes it a violation again.
    """
    if page.sections.get(PARTS) and page.no_list:
        return [
            (
                f'"{PARTS}"',
                f'nothing is written for {_quoted(page.no_list)} under the parts table: add the '
                "list, with its label in the template's words, or say `none` in it.",
            )
        ], []
    if not readings or not page.parts_hash or (hashes := readings[-1].hashes) is None:
        return [], []
    parts, answers = hashes
    if parts == page.parts_hash:
        return [], []
    if len(readings) > 1 and answers == page.answers_hash:
        return [], [
            'WARN: the page changed after its latest reading, and nobody has read that change. Put '
            "this line in the message to the owner, or in the session's report."
        ]
    since = ', and the owner answered,' if answers != page.answers_hash else ''
    return [('the page', f'the page changed{since} after its latest reading: {_FRESH_READER}.')], []


# --- the files ----------------------------------------------------------------


class ReadingRefusedError(Exception):
    """The page and the report were read, and saving the report would break the record."""


def _read_page(path: Path) -> Page:
    """The page at `path`, or the not-runnable FileNotFoundError contract."""
    try:
        return parse_page(path.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeDecodeError) as exc:
        raise FileNotFoundError(
            format_error(
                what=f'The design page cannot be read: {path}.',
                why=f'It has to be a file of UTF-8 text ({exc}).',
                fix='Pass the path of a page written from design-page.md, saved as UTF-8.',
            )
        ) from exc


def _reading_name(stem: str, number: int) -> str:
    return f'{stem}.reading.md' if number == 1 else f'{stem}.reading-r{number}.md'


def _read_saved(path: Path) -> list[SavedReading]:
    """The readings saved beside the page at `path`, in no order."""
    stem = re.escape(os.path.normcase(path.stem))
    name_re = re.compile(rf'{stem}\.reading(?:-r([2-9]|[1-9][0-9]+))?\.md')
    found: list[SavedReading] = []
    for file in path.parent.iterdir():
        if (match := name_re.fullmatch(os.path.normcase(file.name))) is None:
            continue
        try:
            text = file.read_text(encoding='utf-8-sig')
        except (OSError, UnicodeDecodeError):
            text = None
        found.append(SavedReading(int(match.group(1) or 1), file.name, text))
    return found


def check_design(path: Path) -> DesignReport:
    """Judge the page at `path` with its saved readings. FileNotFoundError when it is not read."""
    return judge(_read_page(path), _read_saved(path))


def save_reading(path: Path, report: str) -> SavedReading:
    """Save a reader's report beside the page at `path`, under the page's two hashes.

    Raises ReadingRefusedError, with nothing written, for a page or a report that cannot make a
    reading, and OSError when the page cannot be read or the file cannot be written.
    """
    page = _read_page(path)
    report = report.removeprefix('\ufeff')
    if page.lacks:
        raise ReadingRefusedError(
            format_error(
                what=f'{path} lacks {" and ".join(page.lacks)}; nothing saved.',
                why='A reading is saved with a hash of what the page decides, so a later change '
                'is seen, and this page has no such hash.',
                fix="Add what is missing, in the template's words, and save the reading then.",
            )
        )
    _refuse_other_forms(report)
    for reading in _read_saved(path):
        if reading.report.strip() == report.strip():
            raise ReadingRefusedError(
                format_error(
                    what=f'This report is already saved as {reading.name}; nothing saved.',
                    why='A second copy would pass for a second reading of the page.',
                    fix='Send the page to a fresh reader (the `design-reader` agent) for another '
                    'reading.',
                )
            )
    text = f'Parts-hash: {page.parts_hash}\nAnswers: {page.answers_hash}\n\n{report}'
    for number in count(1):
        target = path.with_name(_reading_name(path.stem, number))
        try:
            with open(target, 'xb') as handle:
                handle.write(text.encode('utf-8'))
        except FileExistsError:
            continue
        except OSError as exc:
            raise OSError(
                format_error(
                    what=f'{target} cannot be written.',
                    why=f'The save failed ({exc}).',
                    fix='A reading is saved beside its page: give the folder write access.',
                )
            ) from exc
        break
    return SavedReading(number, target.name, text)


def _refuse_other_forms(report: str) -> None:
    """Raise ReadingRefusedError for a report that is not in the form the reader gives."""
    last = (report.rstrip().splitlines() or [''])[-1].strip()
    match = _LAST_LINE_RE.fullmatch(last)
    if match is None:
        raise ReadingRefusedError(
            format_error(
                what='The report does not end as a reading does; nothing saved.',
                why='Its last line has to be `DESIGN-READING: <n> findings`, and it reads: '
                f'{last[:120]!r}.',
                fix='Pass the whole report, as the `design-reader` agent returned it.',
            )
        )
    said, numbers = int(match.group(1) or 1), _findings(report)
    if len(numbers) != said or len(set(numbers)) != said:
        raise ReadingRefusedError(
            format_error(
                what=f'The report says {said} findings and numbers {len(numbers)}; nothing saved.',
                why='Each finding opens a line with a number of its own, as in `R1. `, and the '
                'last line gives their count, so that each one gets its row on the page.',
                fix='Pass the whole report, or ask the reader for it again in that form.',
            )
        )
