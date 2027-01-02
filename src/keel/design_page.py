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
from itertools import pairwise
from pathlib import Path

from keel.check_ready import (
    _EMPTY_CELL_RE,
    _FENCE_RE,
    _INLINE_SPAN_RE,
    _PLACEHOLDER_RE,
    _anchor_shaped,
    _field,
    _field_lines,
    _mask_inline_spans,
    _plain_cell,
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
# The rule that owns each of the six sections with a table, and every line in it.
RULES: Mapping[str, str] = {
    PARTS: 'P2',
    CHANGES: 'P3',
    OWNERS: 'P4',
    OPTIONS: 'P5',
    READING: 'P6',
    ANSWERS: 'P5',
}
COUPLING = 'One part coming to depend on another'
KINDS = ('Money', 'Credentials or private data', 'Public, or hard to undo', COUPLING)
VALUES = 'Values shipped'
DECISIONS = 'Earlier decisions on where these parts live'
VERSION_READ = 'Current version read'
# Each label, and the section where what it holds is read.
LABELS: Mapping[str, str] = {VALUES: PARTS, DECISIONS: PARTS, VERSION_READ: CHANGES}
NOTHING_CHANGES = 'Nothing in use changes.'
MARK_RE = re.compile(r'\(recommended\)', re.IGNORECASE)

WORD_LIMIT = 1500
_REASON_WORDS = 3
_FRESH_READER = (
    'send the page to a fresh reader (the `design-reader` agent) and save its report with '
    '`keel save-reading`'
)


# --- the page, as the checks read it ------------------------------------------


def _one_line(text: str) -> str:
    return ' '.join(text.split())


_STRAIGHT = str.maketrans('\u2018\u2019\u201c\u201d', '\'\'""')


def _straight(text: str) -> str:
    """A text on one line, with straight apostrophes and quotation marks, to be compared by."""
    return _one_line(text).translate(_STRAIGHT)


# The marker of a list item that has text on its line, and what continues no paragraph above it.
_MARKER_RE = re.compile(r' {0,3}(?:[-*+]|\d{1,9}[.)]) {1,4}(?=\S)')
_NO_TEXT_RE = re.compile(r' {4}| {0,3}(?:[-*+] |\d+[.)] |[#>|<]|```|~~~|[-*_= ]*$)')


def _read_code(text: str) -> tuple[str, int]:
    """Blank each block of fenced code, as `_mask_fenced` does, and follow the lists it stands in.

    The number is that of the line that opened a block which goes on to the end, or 0.

    A fence opens and closes at the depth of the text of its list item, or up to three columns
    deeper. A line that stands less far in ends the item and its block, unless it goes on with the
    paragraph above it. Where the depth of an item is in doubt the line ends it, so that a fence
    below stands too deep, opens nothing and hides nothing.
    """
    out: list[str] = []
    items: list[int] = []  # the column where the text of each open item begins
    fence = ''  # the mark that opened the block
    opened = 0
    in_text = False  # whether the line above is text
    for number, line in enumerate(text.split('\n'), 1):
        wide = line.expandtabs(4)
        indent = len(wide) - len(wide.lstrip(' '))
        in_text = in_text and _NO_TEXT_RE.match(wide.lstrip(' ')) is None
        while wide.strip() and items and indent < items[-1] and not in_text:
            items.pop()
            fence = ''
        rest = wide[min(items[-1] if items else 0, indent) :]
        while not fence and (marker := _MARKER_RE.match(rest)):
            items.append((items[-1] if items else 0) + marker.end())
            rest = rest[marker.end() :]
        match = _FENCE_RE.match(rest)
        mark, after = match.group(2, 3) if match is not None and not match.group(1) else ('', '')
        if fence or (mark and not (mark[0] == '`' and '`' in after)):
            out.append('')
            opened = opened if fence else number
            closes = fence and mark.startswith(fence) and not after.strip()
            fence = '' if closes else fence or mark
        else:
            out.append(line)
        in_text = bool(out[-1].strip()) and _NO_TEXT_RE.match(rest) is None
    return '\n'.join(out), opened if fence else 0


def _mask_code(text: str) -> str:
    return _read_code(text)[0]


def _mask_comments(text: str) -> str:
    """Space-fill each HTML comment, so that every line keeps its number and its length.

    A comment is looked for where a reader would see its mark: `<!--` inside code opens none, and
    a fence inside a comment opens no block. At the start of a line, one that nothing closes runs
    to the end. After other text, one that is still open at a blank line or at a row is text.
    """
    for _ in range(text.count('<!--')):  # each turn takes one mark out
        prose = _mask_inline_spans(_mask_code(text)).split('\n')
        number = next((i for i, line in enumerate(prose) if '<!--' in line), None)
        if number is None:
            break
        above = sum(len(line) + 1 for line in text.split('\n')[:number])
        before = prose[number].partition('<!--')[0]
        start = above + len(before)
        closing = text.find('-->', start + 2)
        end = len(text) if closing < 0 else closing + 3
        if before.strip() and re.search(r'\n[ \t]*[\n|]', text[start:end]):
            end = start + 4
        text = text[:start] + re.sub(r'[^\n]', ' ', text[start:end]) + text[end:]
    return text


# Text in angle brackets, or a tag: from `<` and a letter to the next `>` of its paragraph that is
# not the end of an arrow, with no `<` between.
_BRACKETS_RE = re.compile(r'(?<!\\)</?(?=[^\W\d_])(?:[^<>\n]|(?<=[-=])>|\n(?![ \t]*\n))*(?<![-=])>')
# The elements of HTML: alone or followed by `/`, by `open` or by an attribute with its value.
_TAG_RE = re.compile(
    r'</?(a|abbr|address|area|article|aside|audio|b|base|bdi|bdo|blockquote|body|br|button|canvas|'
    r'caption|center|cite|code|col|colgroup|data|datalist|dd|del|details|dfn|dialog|div|dl|dt|em|'
    r'embed|fieldset|figcaption|figure|font|footer|form|h[1-6]|head|header|hgroup|hr|html|i|'
    r'iframe|img|input|ins|kbd|label|legend|li|link|main|map|mark|menu|meta|meter|nav|noscript|'
    r'object|ol|optgroup|option|output|p|picture|pre|progress|q|rp|rt|ruby|s|samp|script|search|'
    r'section|select|slot|small|source|span|strike|strong|style|sub|summary|sup|table|tbody|td|'
    r'template|textarea|tfoot|th|thead|time|title|tr|track|tt|u|ul|var|video|wbr)'
    r'(?:\s*/|\s+open|\s[^<]*=[^<]*)?\s*>',
    re.IGNORECASE,
)
_SHOWN_RE = re.compile(rf'{_INLINE_SPAN_RE.pattern}|{_BRACKETS_RE.pattern}|&nbsp;')


def _to_fill(found: str) -> bool:
    """Whether what `_BRACKETS_RE` found is text to be written: no tag, web or mail address."""
    return re.match(r'</|<\S*(?:://|@)\S*>$', found) is None and _TAG_RE.fullmatch(found) is None


def _text(line: str) -> str:
    """What a line shows: without tags other than `<img>`, text in brackets and `&nbsp;`."""

    def shown(match: re.Match[str]) -> str:
        found = match.group()
        tag = _TAG_RE.fullmatch(found)
        blank = tag.group(1).lower() != 'img' if tag else found[0] != '`' and _to_fill(found)
        return ' ' if blank else found

    return _SHOWN_RE.sub(shown, line).strip()


# One to six `#` and a space, after three spaces at most, with or without closing marks.
_HEADING_RE = re.compile(r' {0,3}(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$')
_ITEM_RE = re.compile(r'\s*(?:[-*+]|\d+[.)])\s')


def _cells(line: str) -> Row:
    """The cells of a row, as GitHub ends them: at each pipe not written `\\|`, in code too.

    One pipe at each end is the border of the row, and a second one makes an empty cell.
    """
    row = re.sub(r'^\||(?<!\\)\|$', '', line.strip())
    return tuple(_one_line(cell) for cell in re.split(r'(?<!\\)\|', row))


_DASHES_RE = re.compile(r'\s*:?-+:?\s*')


def _is_dashes(line: str) -> bool:
    """Whether a line is the one under a table's header."""
    return '|' in line and all(re.fullmatch(':?-+:?', cell) for cell in _cells(line))


def _has_hidden_pipe(as_written: str, shown: str) -> bool:
    """Whether a row has a pipe in a comment before its last border, where it ends a cell.

    GitHub drops what comes after the border. `shown` is the row with its comments blank.
    """
    row = shown.rstrip()
    end = len(row) if re.search(r'(?<!\\)\|$', row) else len(as_written)
    pipes = re.finditer(r'(?<!\\)\|', as_written)
    return any(shown[pipe.start()] == ' ' for pipe in pipes if pipe.start() < end)


def _header_cells(line: str) -> Row:
    """The cells of a line, to be compared with a header."""
    return tuple(_key(cell) for cell in _cells(line))


def _is_paragraph(lines: list[str], i: int) -> bool:
    """Whether a paragraph of its own begins on this line: after a blank one, and in no list."""
    return (
        i > 0
        and not lines[i - 1].strip()
        and re.match(r'(?![-*+] |\d+[.)] )\S', lines[i]) is not None
    )


def _shows_pipe(line: str, in_text: str) -> bool:
    """Whether a line has a pipe or a `<table` that is neither code nor written `\\|`.

    `in_text` is the line with the code spans of the whole page blank. The line is read by itself
    too, because a backtick with no pair in its own row, item or heading opens no code there. So a
    code span that goes on to the next line does not cover its pipe.
    """
    seen = f'{in_text} {_mask_inline_spans(line)}'.replace('\\|', '').lower()
    return '|' in seen or '<table' in seen


@dataclass(frozen=True, slots=True)
class Stray:
    """A run of lines that a person may take for rows and that no table read holds."""

    line: int  # the number, in the file, of the first one
    has_pipe: bool  # the first one: without a pipe, it stands directly under the table


@dataclass(frozen=True, slots=True)
class OpenBlock:
    """A block of code that nothing closes."""

    line: int  # the number, in the file, of the line that opens it
    heading: str  # the one it stands under
    hides: tuple[str, ...]  # the headings of the template that stand in it and nowhere else


@dataclass(frozen=True, slots=True)
class Page:
    """A design page: its sections, its tables by heading (None for one that is not there)."""

    # Heading -> whether something is written under it.
    sections: Mapping[str, bool]
    tables: Mapping[str, Rows | None]
    # The lines of each section that are in no table read, and the tables that stand in the wrong
    # place: the section that owns the header, and the number of the line.
    strays: Mapping[str, tuple[Stray, ...]]
    misplaced: tuple[tuple[str, int], ...]
    # What GitHub shows in another way, each with its section and the number of the line: a line of
    # dashes, with its count of cells and the header's as GitHub counts them, comments included; and
    # a row with a pipe in a comment.
    uneven: tuple[tuple[str, int, int, int], ...]
    hidden_pipes: tuple[tuple[str, int], ...]
    open_block: OpenBlock | None
    nothing_changes: bool
    values: str
    decisions: str
    current: str
    # The lists under the parts table, and the sections with text in no table, that have a question.
    asking: tuple[str, ...]
    unfinished: tuple[str, ...]  # the marks of unfinished text, and the text in angle brackets
    words: int
    # Without comments, "Reading" and "Answers", with each run of white space as one space, and with
    # one dash for each cell of a line of dashes.
    text: str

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
        """The rows of "Answers" whose answer is filled and whose date has a digit."""
        return [row for _, row, dated in self.given if dated]

    @property
    def given(self) -> list[tuple[int, Row, bool]]:
        """The rows with an answer and a date: the number, the row, and whether a digit is there."""
        return [
            (number, row, any(char.isdigit() for char in row[2]))
            for number, row in enumerate(self.answers or (), 1)
            if len(row) == 3 and all(_filled(cell) for cell in row[1:])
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
        said = _option_key(answer)
        named = [
            name
            for name, _ in self.options
            if re.match(rf'{re.escape(_option_key(name))}(?![\w-])', said)
        ]
        return max(named, key=len, default='')

    @property
    def lacks(self) -> tuple[str, ...]:
        """The tables and lists that the hash covers and the page does not have."""
        tables = [
            f'the table `{_header_line(heading)}` under "{heading}"'
            for heading in (PARTS, CHANGES, OWNERS, OPTIONS)
            if self.tables[heading] is None
        ]
        lists = (f'the list {_label_form(name)} under the parts table' for name in self.no_list)
        return (*tables, *lists)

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

    @property
    def page_hash(self) -> str:
        """The hash of the text, which sees what `parts_hash` does not cover."""
        return _sha256(self.text)


def _digest(value: list) -> str:
    return _sha256(json.dumps(value, ensure_ascii=False) if value else '')


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def parse_page(text: str) -> Page:
    """Read a design page from its text, in one pass over its lines.

    In the six sections that hold a table, each line is part of a table that is read, or stray when
    a person could take it for part of one, or text. Nothing else drops a line.
    """
    written = '\n'.join(text.splitlines())
    shown = _mask_comments(written).split('\n')
    # Fenced text is an example: it fills a section, counts as words and is part of the list that it
    # stands in, and no heading, label or table is read from it.
    masked, opened = _read_code('\n'.join(shown))
    live = masked.split('\n')
    in_text = _mask_inline_spans('\n'.join(live)).split('\n')
    owners = {header: heading for heading, header in HEADERS.items()}
    sections: dict[str, bool] = {}
    tables: dict[str, list[Row]] = {}
    strays: dict[str, list[Stray]] = {heading: [] for heading in HEADERS}
    misplaced: list[tuple[str, int]] = []
    uneven: list[tuple[str, int, int, int]] = []
    hidden_pipes: list[tuple[str, int]] = []
    opened_under = ''
    held: dict[str, list[str]] = {name: [] for name in LABELS}
    nothing_changes = False
    asking: list[str] = []
    unfinished: list[str] = []
    prose = ''  # with a blank line around each cell and heading, and above each item
    words = 0
    text_lines: list[str] = []
    heading = label = ''  # the section and the label that the line is under
    under = ''  # the table directly above the line: 'read', 'misplaced', or none
    rows: list[Row] = []  # of the table being read; those of a table of values go nowhere
    dashes = last_stray = -1
    raw = written.split('\n')
    for i, (line, as_written) in enumerate(zip(live, raw, strict=True)):
        bare = line.strip()
        title = _HEADING_RE.match(line)
        if title is not None and len(title.group(1)) == 2:
            heading = _straight(title.group(2))
            sections.setdefault(heading, False)
        elif heading and (_text(line) if bare else shown[i].strip()):
            sections[heading] = True
        if i + 1 == opened:
            opened_under = heading
        if heading != ANSWERS:
            marks = _PLACEHOLDER_RE.finditer(as_written)
            unfinished += [m.group() for m in marks if in_text[i][m.start() :][:1].strip()]
            row = bare.startswith('|')
            said = '\n\n'.join(_cells(in_text[i])) if row else in_text[i]
            below = '\n' if row or title is not None else ''
            above = '\n' if below or _ITEM_RE.match(line) else ''
            prose += f'{above}{said}{below}\n'
        if heading not in (READING, ANSWERS):
            words += len(shown[i].split())
            text_lines.append(_DASHES_RE.sub('-', line) if _is_dashes(line) else shown[i])
        named = next((name for name in LABELS if _field_lines(line, name)), '')
        if title is not None or named:
            label = named if LABELS.get(named) == heading else ''
        elif label == VERSION_READ and (bare.startswith('|') or _is_paragraph(live, i)):
            label = ''
        below = live[i + 1] if i + 1 < len(live) else ''
        owner = owners.get(_header_cells(line)) if _is_dashes(below) else None
        has_header = _is_dashes(below) and bare.startswith('|') and below.strip().startswith('|')
        if i == dashes:
            pass
        elif owner is not None and owner != heading:
            misplaced.append((owner, i + 1))
            under, dashes = 'misplaced', i + 1
        elif has_header and (owner is not None or label in (VALUES, DECISIONS)):
            rows = [] if owner is None else tables.setdefault(owner, [])
            under, dashes = 'read', i + 1
            under_it = raw[i + 1]
            counts = len(_cells(under_it)), len(_cells(as_written))
            if counts[0] != counts[1] or not _is_dashes(under_it):
                uneven.append((heading, i + 2, *counts))
            if owner == PARTS:
                label = ''
        else:
            fixed = _key(bare) == NOTHING_CHANGES
            nothing_changes |= fixed and heading == CHANGES and CHANGES in tables
            if not bare or title is not None or named or fixed or _ITEM_RE.match(line):
                under = ''
            if under == 'read' and bare.startswith('|'):
                rows.append(_cells(line))
                if _has_hidden_pipe(as_written, shown[i]):
                    hidden_pipes.append((heading, i + 1))
            elif under != 'misplaced' and heading in HEADERS:
                has_pipe = _shows_pipe(line, in_text[i])
                if has_pipe or under:
                    if last_stray != i - 1:
                        strays[heading].append(Stray(i + 1, has_pipe))
                    last_stray = i
                elif heading in (CHANGES, OWNERS) and _asks(in_text[i]) and heading not in asking:
                    asking.append(heading)
        if label:
            # The version read is a claim about files, and an example in code makes none.
            source = live if label == VERSION_READ else shown
            if label != VERSION_READ and _asks(in_text[i]) and label not in asking:
                asking.append(label)
            held[label].append(_field(line, label) if named else source[i])
    unfinished += [found for found in _BRACKETS_RE.findall(prose) if _to_fill(found)]
    in_block = map(_HEADING_RE.match, shown[opened:] if opened else ())
    hidden = {_straight(title.group(2)) for title in in_block if title and len(title.group(1)) == 2}
    hides = tuple(name for name in HEADINGS if name in hidden and name not in sections)
    return Page(
        sections=sections,
        tables={name: tuple(tables[name]) if name in tables else None for name in HEADERS},
        strays={name: tuple(found) for name, found in strays.items()},
        misplaced=tuple(misplaced),
        uneven=tuple(uneven),
        hidden_pipes=tuple(hidden_pipes),
        open_block=OpenBlock(opened, opened_under, hides) if opened else None,
        nothing_changes=nothing_changes,
        values=_one_line(' '.join(held[VALUES])),
        decisions=_one_line(' '.join(held[DECISIONS])),
        current=_one_line(' '.join(held[VERSION_READ])),
        asking=tuple(asking),
        unfinished=tuple(dict.fromkeys(_one_line(found) for found in unfinished)),
        words=words,
        text=_one_line(' '.join(text_lines)),
    )


# --- one cell -----------------------------------------------------------------


def _key(cell: str) -> str:
    """The text two cells are compared by: an escaped pipe is the pipe it shows.

    Emphasis, code marks and curly marks make no difference.
    """
    return _straight(re.sub(r'[*_`]', '', cell.replace('\\|', '|')))


def _filled(cell: str) -> bool:
    """Whether a cell says something; a dash or a tag alone does not."""
    return _EMPTY_CELL_RE.fullmatch(_text(cell)) is None


def _begins(cell: str, *words: str) -> bool:
    """Whether a cell begins with one of the words, whole, whatever its case and emphasis."""
    either = '|'.join(re.escape(word) for word in words)
    return re.match(rf'(?:{either})(?![\w-])', _key(cell), re.IGNORECASE) is not None


# `yes` and `no` joined, where the cell ends or goes on with punctuation: in `yes and no one asks`
# the second word is part of the reason.
_BOTH_RE = re.compile(
    r'(?:yes(?: and | or | ?/ ?)no|no(?: and | or | ?/ ?)yes)(?!\w|[-\']\w)\s*(?:$|[^\w\s])',
    re.IGNORECASE,
)


def _says_both(cell: str) -> bool:
    return _BOTH_RE.match(_key(cell)) is not None


def _reason(cell: str, word: str) -> str | None:
    """What a cell says after `none:` or `refused:`, or None when it does not begin with it."""
    match = re.match(rf'{word}:(.*)', _key(_text(cell)), re.IGNORECASE)
    return match.group(1) if match is not None else None


# The letters of the scripts that put no space between words: Han, Hiragana, Katakana, Thai, Lao,
# Myanmar, Khmer. Each one counts as a word.
_NO_SPACE_RE = re.compile(
    '([\u3005\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003ffff'
    '\u3041-\u30ff\u31f0-\u31ff\uff66-\uff9d\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff])'
)


def _count_words(text: str) -> int:
    words = _NO_SPACE_RE.sub(r' \1 ', text).split()
    return sum(1 for word in words if any(char.isalnum() for char in word))


def _has_mark(text: str) -> bool:
    return any(mark in text for mark in '?\uff1f\u061f')


def _asks(text: str) -> bool:
    """Whether a text has a question mark outside code, and outside an address it does not end."""
    prose = _mask_inline_spans(text)
    ends = (
        word.rstrip('.)]}>"\'\u2019\u201d\u00bb')[-1:] if '://' in word else word
        for word in prose.split()
    )
    return any(map(_has_mark, ends))


def _is_question(cell: str) -> bool:
    return _has_mark(_text(cell)) and _reason(cell, 'none') is None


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
    """An option's name as the hash holds it, so it keeps more marks than `_option_key`."""
    return _one_line(_plain_cell(MARK_RE.sub(' ', cell)).replace('\\|', '|'))


def _option_key(name: str) -> str:
    """The text an option's name is compared by, with no quotation marks around it."""
    return _key(MARK_RE.sub(' ', name)).strip('"\'\u00ab\u00bb ').casefold()


def _is_option(row: Row) -> bool:
    """Whether a row of "Answers" is the one that holds the owner's choice."""
    return _key(row[0]).lower() == 'option'


def _names_a_path(text: str) -> bool:
    tokens = [token.rstrip('.:') for token in re.split(r'[\s,;()<>`*"\']+', text)]
    return any(
        _anchor_shaped(token.replace('\\', '/'))
        and any(char.isalnum() for char in token)
        and token.lower() not in ('n/a', 'e.g', 'i.e')
        for token in tokens
    )


_FILE_RE = re.compile(r'\.[A-Za-z][A-Za-z0-9]*(?:#.*|:\d+(?:-\d+)?)?$')
_ABBREVIATION_RE = re.compile(r'(?:[^\W\d_]\.)+[^\W\d_]')  # `e.g`


def _names_a_file(cell: str) -> bool:
    """Whether a cell has a word with a file's extension, or a code span with one or with a `/`.

    Stricter than `_names_a_path`: `and/or` is a path there.
    """
    in_code = [span.group(2) for span in _INLINE_SPAN_RE.finditer(cell)]
    words = [word.rstrip('.:') for word in re.split(r'[\s,;()<>*"\']+', _mask_inline_spans(cell))]
    plain = [word for word in words if '://' not in word and not _ABBREVIATION_RE.fullmatch(word)]
    return any('/' in code for code in in_code) or any(map(_FILE_RE.search, in_code + plain))


# --- the saved readings -------------------------------------------------------

# The number of a reading, in the name of its file and in the rows of "Reading".
_NUMBER = '[1-9][0-9]{0,2}'
_SAVED_RE = re.compile(
    r'Parts-hash: ([0-9a-f]{64})\nAnswers: ([0-9a-f]{64})\n'
    r'(?:Page-hash: ([0-9a-f]{64})\n|(Page-hash:.*))?\n*'  # the second form is a damaged line
)
_FINDING_RE = re.compile(r'^R([0-9]+)\. ', re.MULTILINE)
_LAST_LINE_RE = re.compile(r'DESIGN-READING: (?:([0-9]+) findings|1 finding)')


@dataclass(frozen=True, slots=True)
class SavedReading:
    """One saved reading of a page. `text` is None when its file cannot be read as text."""

    number: int
    name: str
    text: str | None

    @property
    def hashes(self) -> tuple[str, str, str] | None:
        """The page's hashes when it was read, or None for a file that has lost them.

        The third, of the whole text, is '' in a reading saved before keel took it, and in one whose
        third line is damaged.
        """
        match = _SAVED_RE.match(self.text or '')
        return (match.group(1), match.group(2), match.group(3) or '') if match else None

    @property
    def has_damaged_line(self) -> bool:
        match = _SAVED_RE.match(self.text or '')
        return match is not None and match.group(4) is not None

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
    answers: tuple[Row, ...]  # the rows of "Answers" with an answer and a date
    note: str  # one line of information, which is no warning, or ''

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
    rules: tuple[tuple[str, Callable[[Page], Iterable[Finding]]], ...] = (
        (PARTS, _check_parts),
        (CHANGES, _check_changes),
        (OWNERS, _check_owners),
        (OPTIONS, _check_options),
        (ANSWERS, _check_answers),
    )
    found = [('P1', finding) for finding in _check_text(page)]
    for heading, rule in rules:
        # A section that is missing or empty is P1's, and the rule that reads it stays silent.
        if page.sections.get(heading):
            found += [(RULES[heading], finding) for finding in rule(page)]
    found += _check_lines(page)
    found += [('P6', finding) for finding in _check_findings(page, saved)]
    changed, unread = _check_hash(page, saved)
    found += [('P6', finding) for finding in changed]
    return DesignReport(
        violations=tuple(Violation(where, message, check) for check, (where, message) in found),
        warnings=(
            *_check_places(page),
            *_check_contradictions(page),
            *_check_shown(page),
            *_check_dates(page),
            *_check_matches(page),
            *_check_second_answers(page),
            *(
                Warning('P6', message)
                for message in (
                    *_check_files(page, saved),
                    *_check_third_lines(saved),
                    *_check_copies(saved),
                    *_check_folded(page, saved),
                    *unread,
                )
            ),
        ),
        words=page.words,
        questions=tuple(page.questions),
        unanswered=tuple(page.unanswered),
        answers=tuple(row for _, row, _ in page.given),
        note=_note(page, saved),
    )


def _header_line(heading: str) -> str:
    return f'| {" | ".join(HEADERS[heading])} |'


def _label_form(name: str) -> str:
    """How the label of a list is written, as the template has it."""
    return f'`- **{name}:** ...`'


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
            'for each column, and a pipe inside a cell as `\\|`, in code too.'
        )
    empty = [name for name, cell in zip(header, row, strict=True) if not _filled(cell)]
    if empty:
        return f'nothing is written in {_quoted(empty)}: fill each cell.'
    return ''


def _check_widths(page: Page, heading: str) -> Iterable[Finding]:
    """A row of "Reading" or "Answers" has a cell for each column, and any may be empty."""
    for number, row in enumerate(page.tables[heading] or (), 1):
        if len(row) != len(HEADERS[heading]):
            yield _row(heading, number), _row_shape(heading, row)


def _check_repeats(heading: str, rows: Rows) -> Iterable[Finding]:
    """A question in two rows of one table, where one answer would settle both."""
    asked: dict[str, list[str]] = {}
    for number, row in enumerate(rows, 1):
        if len(row) == len(HEADERS[heading]) and _is_question(row[-1]):
            asked.setdefault(_key(row[-1]), []).append(str(number))
    for numbers in asked.values():
        if len(numbers) > 1:
            yield (
                f'"{heading}", rows {" and ".join(numbers)}',
                'the question is the same, so one answer would settle them all: say in each '
                'question what is lost, or what it is about.',
            )


def _check_lines(page: Page) -> Iterable[tuple[str, Finding]]:
    """The lines that no table holds, and the tables in the wrong place, each with its rule."""
    for heading, strays in page.strays.items():
        if page.tables[heading] is None:
            continue  # said once, by the rule of the section
        for stray in strays:
            what = (
                'the check does not read this line as part of the table: join it to the table, '
                'with a pipe at its start and no blank line or comment above it; or write a pipe '
                'that is only text as `\\|` or in code, on one line; or move a table of another '
                f'kind to "{PROBLEM}" or "{KNOWN}", or into the list "{VALUES}" when it holds them.'
                if stray.has_pipe
                else 'this line has no pipe and stands directly under the table, where it is shown '
                'as a row: make it a row, or put a blank line above it when it is text.'
            )
            yield RULES[heading], (f'"{heading}", line {stray.line}', what)
    for heading, line in page.misplaced:
        yield (
            RULES[heading],
            (
                f'line {line}',
                f'the table with the header of "{heading}" is not read here: move its rows to the '
                'table under that heading.',
            ),
        )


def _quoted(names: Iterable[str]) -> str:
    return ', '.join(f'"{name}"' for name in names)


_CLOSE_IT = (
    'close it under its last line, with a line that has only the marks that open it; or, when that '
    'line was meant to close a block, close the one above it'
)


def _check_text(page: Page) -> Iterable[Finding]:
    """P1: the eight headings, each with text, and nothing left to be written."""
    hidden = page.open_block.hides if page.open_block is not None else ()
    if page.open_block is not None and hidden:
        yield (
            f'line {page.open_block.line}',
            f'the block of code that opens here is never closed, and hides {_quoted(hidden)}: '
            f'{_CLOSE_IT}.',
        )
    for heading in HEADINGS:
        if heading in hidden:
            continue
        if heading not in page.sections:
            yield (
                f'"{heading}"',
                f"the heading `## {heading}` is missing: add it, in the template's words.",
            )
        elif not page.sections[heading] and heading not in (READING, ANSWERS):
            yield f'"{heading}"', 'nothing is written under the heading: write the section.'
    for found in page.unfinished:
        yield (
            'the page',
            f'`{found}` stands for something not written yet: write what is missing or, when it is '
            'only quoted, put it in code.',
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
    elif not page.changes and not page.nothing_changes:
        yield (
            f'"{CHANGES}"',
            'the table has no row: write one for each change, or, alone on a line under it, '
            f'`{NOTHING_CHANGES}`',
        )
    reason = '' if page.changes else _reason(page.current, 'none') or ''
    if not (_names_a_path(page.current) or _count_words(reason) >= _REASON_WORDS):
        yield (
            f'"{CHANGES}"',
            f'the line `{VERSION_READ}:` names no path: name the files you read as they are today, '
            f'or, when the table has no row, write `none:` and a reason of {_REASON_WORDS} words '
            'or more.',
        )
    yield from _check_repeats(CHANGES, page.changes or ())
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


def _check_owners(page: Page) -> Iterable[Finding]:
    """P4: each of the four kinds has a question or a reason."""
    if page.owners is None:
        yield _no_table(OWNERS)
        return
    kinds = {_key(row[0]) for row in page.owners}
    if missing := [kind for kind in KINDS if kind not in kinds]:
        yield f'"{OWNERS}"', f'no row for {_quoted(missing)}: add it, with its question or `none:`.'
    yield from _check_repeats(OWNERS, page.owners)
    unreached = any(_begins(row[-1], 'no') for row in page.parts or ())
    for number, row in enumerate(page.owners, 1):
        where = _row(OWNERS, number)
        if fault := _row_shape(OWNERS, row) or _question_fault(row[1]):
            yield where, fault
        elif unreached and _key(row[0]) == COUPLING and not _is_question(row[1]):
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
    for number, row in enumerate(page.tables[OPTIONS] or (), 1):
        if fault := _row_shape(OPTIONS, row):
            yield _row(OPTIONS, number), fault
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
            names = _quoted(name.replace('|', '\\|') for name, _ in page.options)
            yield (
                f'"{ANSWERS}"',
                'the answer of `Option` begins with the name of no option of the page, which has '
                f'{names or "none"}: write the option as its first cell has it or, when the owner '
                f'chose something else, add that to "{OPTIONS}".',
            )
        elif len(marked) == 1 and named != marked[0]:
            yield (
                f'"{ANSWERS}"',
                f'the owner chose "{named}" and the page recommends "{marked[0]}": rewrite the '
                f'tables for the choice, move the mark `(recommended)` to it, and {_FRESH_READER}.',
            )


def _check_answers(page: Page) -> Iterable[Finding]:
    if page.answers is None and page.strays[ANSWERS]:
        yield _no_table(ANSWERS)
    yield from _check_widths(page, ANSWERS)


def _check_places(page: Page) -> Iterable[Warning]:
    """A warning for each row, list and section's text with a question the owner is not asked."""
    found = [
        (PARTS, f'the list "{name}"') if name in LABELS else (name, f'the text of "{name}"')
        for name in page.asking
    ]
    for heading in (PARTS, CHANGES, OWNERS, OPTIONS, READING):
        for number, row in enumerate(page.tables[heading] or (), 1):
            cells = row[2:] if heading == READING else row
            if heading in (CHANGES, OWNERS) and _reason(row[-1], 'none') is None:
                cells = row[:-1]  # the last cell is the one that asks the owner
            if any(map(_asks, cells)):
                found.append((heading, _row(heading, number)))
    for heading, where in found:
        yield Warning(
            RULES[heading],
            f'WARN: {where}: the owner is not asked the question that stands here: write it in '
            'a question column, without `none:`, or, when it is only text, put it in code.',
        )


def _check_contradictions(page: Page) -> Iterable[Warning]:
    """A warning where the page says one thing and its contrary in the same place."""
    for heading, column in ((PARTS, -1), (CHANGES, 2)):
        for number, row in enumerate(page.tables[heading] or (), 1):
            if len(row) == len(HEADERS[heading]) and _says_both(row[column]):
                yield Warning(
                    RULES[heading],
                    f'WARN: {_row(heading, number)}: "{HEADERS[heading][column]}" says both `yes` '
                    'and `no`: begin the cell with the one that holds, and say the rest after it. '
                    'After that change, a page with one reading needs another.',
                )
    if page.nothing_changes and page.changes:
        yield Warning(
            RULES[CHANGES],
            f'WARN: "{CHANGES}": `{NOTHING_CHANGES}` stands under a table that has rows: take out '
            'the sentence, or the rows when nothing changes.',
        )


def _check_shown(page: Page) -> Iterable[Warning]:
    """A warning for each line that a person sees in another way than it is read here."""
    for heading, line, dashes, header in page.uneven:
        what = (
            'the line of dashes holds a comment'
            if dashes == header
            else f'the count of cells in the line of dashes is {dashes} and in the header {header}'
        )
        yield Warning(
            RULES[heading],
            f'WARN: "{heading}", line {line}: {what}, so GitHub shows no table: write one `---` '
            'for each column, and leave both lines with no pipe in a comment and nothing after the '
            'last border.',
        )
    for heading, line in page.hidden_pipes:
        yield Warning(
            RULES[heading],
            f'WARN: "{heading}", line {line}: a comment in this row holds a pipe, and GitHub ends '
            'the cell there: take the pipe out of the comment, or write it as `\\|`.',
        )
    if page.open_block is not None and not page.open_block.hides:
        heading = page.open_block.heading
        under = f'"{heading}", ' if heading else ''
        yield Warning(
            RULES.get(heading, 'P1'),
            f'WARN: {under}line {page.open_block.line}: the block of code that opens here is never '
            f'closed, so all that is below it is code: {_CLOSE_IT}.',
        )


def _check_dates(page: Page) -> Iterable[Warning]:
    """A warning for each answer that does not count because its date is not a date."""
    for number, _, dated in page.given:
        if not dated:
            yield Warning(
                RULES[ANSWERS],
                f'WARN: {_row(ANSWERS, number)}: the date has no digit, so the answer does not '
                'count: write the day the owner answered.',
            )


def _check_matches(page: Page) -> Iterable[Warning]:
    """A warning for each answer to no question of the page, while the owner still owes one.

    With nothing owed, such a row is the record of an earlier question.
    """
    if not page.unanswered:
        return
    asked = {_key(question) for question in page.questions}
    for number, row, dated in page.given:
        if dated and not _is_option(row) and _key(row[0]) not in asked:
            yield Warning(
                RULES[ANSWERS],
                f'WARN: {_row(ANSWERS, number)}: the row answers no question of the page, so the '
                'answer does not count: if it is for one of them, write the question word for word '
                'as the page has it, or `Option` when it is the choice. A question that changed '
                'after the answer has to be asked again.',
            )


def _check_second_answers(page: Page) -> Iterable[Warning]:
    """A warning for each question, and for `Option`, that has an answer in two rows."""
    rows: dict[str, list[str]] = {}
    for number, row, _ in page.given:
        rows.setdefault('Option' if _is_option(row) else _key(row[0]), []).append(str(number))
    for question, numbers in rows.items():
        if len(numbers) > 1:
            what = '`Option`' if question == 'Option' else 'the same question'
            yield Warning(
                RULES[ANSWERS],
                f'WARN: "{ANSWERS}", rows {" and ".join(numbers)}: they all answer {what}: keep '
                'the row with the answer that holds, and take out the others. When the page '
                'changed after its latest reading, taking a row out counts as an answer and asks '
                'for one more reading.',
            )


def _done(page: Page) -> dict[tuple[str, str], list[str]]:
    """What "What was done" says of each finding: by the number of its reading, and its own."""
    said: dict[tuple[str, str], list[str]] = {}
    for row in page.reading or ():
        reading_number, finding, done = (*row, '', '')[:3]
        said.setdefault((_key(reading_number), _key(finding)), []).append(done)
    return said


def _check_findings(page: Page, readings: list[SavedReading]) -> Iterable[Finding]:
    """P6: the page was read, and each finding has a row that folds it or refuses it."""
    where = f'"{READING}"'
    if not readings:
        yield where, f'no reading of the page is saved: {_FRESH_READER}.'
    for reading in readings:
        if reading.hashes is None:
            yield (
                where,
                f'`{reading.name}` is not as `keel save-reading` left it: restore the file or, '
                f'where that cannot be done, delete it with its rows in "{READING}" and '
                f'{_FRESH_READER}.',
            )
    findings = [(reading, number) for reading in readings for number in reading.findings]
    if READING not in page.sections:
        return
    if page.reading is None and (findings or page.strays[READING]):
        yield _no_table(READING)
        return
    yield from _check_widths(page, READING)
    said = _done(page)
    for reading in readings:
        cells = {
            number: said.get((str(reading.number), f'R{number}')) for number in reading.findings
        }
        if missing := [f'R{number}' for number, done in cells.items() if done is None]:
            yield (
                where,
                f'reading {reading.number}: no row for {", ".join(missing)}: give each finding a '
                'row of its own, with `folded`, or `refused:` and the reason. "Finding" takes the '
                'number alone, as in `R1`.',
            )
        for number, done in cells.items():
            if done is not None and not any(_settles(_key(cell)) for cell in done):
                yield (
                    where,
                    f'reading {reading.number}, R{number}: "{HEADERS[READING][2]}" says neither '
                    '`folded` nor `refused:` with a reason: write one of the two.',
                )


def _settles(done: str) -> bool:
    return _begins(done, 'folded') or _count_words(_reason(done, 'refused') or '') > 0


def _reading_numbers(page: Page) -> list[int]:
    """The numbers that the rows of "Reading" give to their readings."""
    cells = [_key(row[0]) for row in page.reading or ()]
    return [int(cell) for cell in cells if re.fullmatch(_NUMBER, cell)]


def _check_files(page: Page, readings: list[SavedReading]) -> Iterable[str]:
    """A warning for each run of readings that the names or the rows tell of, with no file."""
    there = [0, *(reading.number for reading in readings)]
    gone = [(low + 1, high - 1) for low, high in pairwise(there) if high - low > 1]
    for number in dict.fromkeys(_reading_numbers(page)):
        if number > there[-1]:
            gone.append((number, number))
    for first, last in gone:
        which = f'reading {first} has' if first == last else f'readings {first} to {last} have'
        yield (
            f'WARN: {which} no file beside the page: restore what is gone, or remove its rows from '
            f'"{READING}" before the next reading is saved.'
        )


def _check_folded(page: Page, readings: list[SavedReading]) -> Iterable[str]:
    """A warning for what the latest reading found and the page says it folded, with no change.

    A row that names a file says where its change was made.
    """
    if not readings or (hashes := readings[-1].hashes) is None or hashes[2] != page.page_hash:
        return
    said, latest = _done(page), readings[-1]
    folded = [
        f'R{number}'
        for number in latest.findings
        for done in said.get((str(latest.number), f'R{number}'), ())
        if _begins(done, 'folded') and not _names_a_file(done)
    ]
    if folded:
        names = ', '.join(dict.fromkeys(folded))
        yield (
            f'WARN: "{READING}": reading {latest.number}: {names} marked `folded`, and '
            'the page is as that reader read it: make the change, or name in '
            f'"{HEADERS[READING][2]}" the file where it was made, or write `refused:` and the '
            'reason.'
        )


def _note(page: Page, readings: list[SavedReading]) -> str:
    """The line on a change since the latest reading that the parts hash does not cover, or ''."""
    if not readings or (hashes := readings[-1].hashes) is None:
        return ''
    parts, _, text = hashes
    if not text or text == page.page_hash or parts != page.parts_hash:
        return ''
    return (
        f'note: reading {readings[-1].number} saw another text of this page, with the same parts, '
        'changes, questions and recommended option; no other reading is needed.'
    )


def _check_third_lines(readings: list[SavedReading]) -> Iterable[str]:
    """A warning for each reading whose `Page-hash:` line holds no hash."""
    for reading in readings:
        if reading.has_damaged_line:
            yield (
                f'WARN: the `Page-hash:` line of `{reading.name}` is not as `keel save-reading` '
                'left it, so the reading counts as one without that hash: restore the file or, '
                'where that cannot be done, take the line out.'
            )


def _check_copies(readings: list[SavedReading]) -> Iterable[str]:
    """A warning for each reading with the words of an earlier one, which may be its copy."""
    seen: dict[str, int] = {}
    for reading in readings:
        words = reading.report.strip()
        if words in seen:
            yield (
                f'WARN: reading {reading.number} has the words of reading {seen[words]}: make sure '
                f'that another reader wrote reading {reading.number}, and that it is not the same '
                'report saved again.'
            )
        if words:
            seen[words] = reading.number


def _check_hash(page: Page, readings: list[SavedReading]) -> tuple[list[Finding], list[str]]:
    """P6: the page is as its latest reader read it. Violations, and warnings.

    From the second reading on, a change is a warning, so that readings end; an answer written
    since then makes it a violation again.
    """
    if page.sections.get(PARTS) and page.no_list:
        return [
            (
                f'"{PARTS}"',
                f'nothing is written for {_quoted(page.no_list)} under the parts table: write '
                f'{" and ".join(map(_label_form, page.no_list))} there, with the list or `none` '
                'after the label.',
            )
        ], []
    if not readings or not page.parts_hash or (hashes := readings[-1].hashes) is None:
        return [], []
    parts, answers, _ = hashes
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
    except (OSError, ValueError) as exc:  # a path with a NUL in it is a ValueError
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
    name_re = re.compile(rf'{stem}\.reading(?:-r(?!1\.)({_NUMBER}))?\.md')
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
    """Save a reader's report beside the page at `path`, under the page's three hashes.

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
    saved = _read_saved(path)
    latest = max(saved, key=lambda reading: reading.number, default=None)
    hashes = (page.parts_hash, page.answers_hash, page.page_hash)
    # Two readers of two states of a page may both find nothing, in the same words. A reading saved
    # before the third hash says nothing of the rest of the page.
    unchanged = (None, hashes, (*hashes[:2], ''))
    is_new = latest is not None and latest.hashes not in unchanged and not _findings(report)
    for reading in saved:
        if reading.report.strip() == report.strip() and not is_new:
            raise ReadingRefusedError(
                format_error(
                    what=f'This report is already saved as {reading.name}; nothing saved.',
                    why='A second copy would pass for a second reading of the page.',
                    fix='Send the page to a fresh reader (the `design-reader` agent) for another '
                    'reading.',
                )
            )
    number = max((reading.number for reading in saved), default=0) + 1
    if number in _reading_numbers(page):
        raise ReadingRefusedError(
            format_error(
                what=f'"{READING}" already has rows for reading {number}; nothing saved.',
                why='The page was edited before this report was saved, so its hash would call the '
                'edit read.',
                fix='Take the page back to what the reader read and save the report then, or '
                'remove those rows and send the page to a fresh reader.',
            )
        )
    text = (
        f'Parts-hash: {page.parts_hash}\nAnswers: {page.answers_hash}\n'
        f'Page-hash: {page.page_hash}\n\n{report}'
    )
    try:
        written = text.encode('utf-8')
    except UnicodeEncodeError as exc:
        raise ReadingRefusedError(
            format_error(
                what='The report cannot be written as UTF-8; nothing saved.',
                why=f'It holds half of a character ({exc}).',
                fix='Take that character out of the report, and save it from a file.',
            )
        ) from exc
    target = path.with_name(_reading_name(path.stem, number))
    try:
        with open(target, 'xb') as handle:
            handle.write(written)
    except OSError as exc:
        raise OSError(
            format_error(
                what=f'{target} cannot be written.',
                why=f'The save failed ({exc}).',
                fix='A reading is saved beside its page: give the folder write access.',
            )
        ) from exc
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
