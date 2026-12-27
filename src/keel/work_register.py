"""The work register's format and its reader: a program's entries in, the program's state out.

No CLI, no printing. An entry is one JSON file that records one fact and is never edited; a mistake
is fixed by a later entry of kind `correction`. `docs/work-register.md` is the public description.

`fold` reads a program's folder. Its two halves are apart, so that a caller can fold an entry it
has not written yet, or refresh what it read, without opening a file twice: `read_folder` opens the
files, and `fold_folder` is a pure function of what was read and of a clock.
"""

import codecs
import json
import math
import re
import stat
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, tzinfo
from pathlib import Path, PurePosixPath
from typing import Any

SCHEMA = 'work-register/v1'
STATES = ('planned', 'active', 'waiting', 'done', 'dropped')
OUTCOMES = ('chosen', 'returned', 'withdrawn')
# An answer's `option` when the owner chose none of the listed ones, and a recommendation of none.
OTHER, NONE = 'other', 'none'

# A code file or a temporary file younger than this belongs to a write in progress.
IN_PROGRESS_SECONDS = 60
# How long the files that could not be opened are tried again, all of them together, unless the
# caller asks for longer.
REOPEN_SECONDS = 0.25
_REOPEN_PAUSE = 0.05


# The kinds of entry and their fields


@dataclass(frozen=True)
class Field:
    """One field of an entry: what it holds and what is checked of it alone."""

    # `text`, `date`, `texts` (a list of texts), `object`, `objects`, `entry` or `ids` (an id by
    # code).
    shape: str = 'text'
    required: bool = True
    max_chars: int | None = None
    single_line: bool = True
    choices: tuple[str, ...] = ()
    # The fields of an `object`, or of each of the `objects`.
    fields: Mapping[str, 'Field'] = field(default_factory=dict)
    # Filled in by the command that writes the entry, never by the session.
    given: bool = False


COMMON_FIELDS: dict[str, Field] = {
    'schema': Field(given=True),
    'id': Field(given=True),
    'kind': Field(given=True),
    'program': Field(given=True),
    'by': Field(max_chars=80),
    'happened_on': Field('date', required=False),
    'refers_to': Field('ids', required=False, given=True),
}

# `required` is False for a field that only some entries of the kind need; `_CONDITIONS` says which.
KINDS: dict[str, dict[str, Field]] = {
    'program': {
        'name': Field(max_chars=60),
        'summary': Field(max_chars=400),
        'governed_by': Field(),
    },
    'series': {
        'code': Field(given=True),
        'name': Field(max_chars=60),
        'summary': Field(max_chars=160),
        'spec': Field(required=False),
    },
    'decision': {
        'code': Field(given=True),
        'name': Field(max_chars=60),
        'context': Field(),
        'example': Field(),
        'terms': Field('objects', fields={'term': Field(), 'means': Field()}),
        'options': Field('objects', fields={'label': Field(), 'text': Field()}),
        'recommendation': Field('object', fields={'option': Field(), 'reason': Field()}),
        'if_it_waits': Field(),
        'blocks': Field('texts', required=False),
        'risk': Field(required=False),
        'cites': Field('object', required=False, fields={'document': Field(), 'label': Field()}),
    },
    'answer': {
        'decision': Field(),
        'outcome': Field(choices=OUTCOMES),
        'option': Field(required=False),
        'text': Field(required=False, max_chars=160),
        'words': Field(required=False, single_line=False),
        'words_at': Field(required=False),
        'option_text': Field(required=False, given=True),
        'reason': Field(required=False, max_chars=160),
    },
    'state': {
        'series': Field(),
        'state': Field(choices=STATES),
        'evidence': Field(max_chars=160),
        'note': Field(required=False, max_chars=160),
    },
    'term': {
        'code': Field(max_chars=40),
        'name': Field(max_chars=60),
        'where': Field(),
    },
    'correction': {
        'replaces': Field(),
        'reason': Field(max_chars=160),
        'entry': Field('entry', required=False),
    },
}


# Problems


@dataclass(frozen=True)
class ProblemKind:
    """A short key for a kind of problem, and the words that say how one is repaired."""

    key: str
    repair: str


_PUT_THE_FILE_BACK = (
    'the file is put back from a backup; without one, a `correction` whose `replaces` is the '
    "file's name without `.json`, and then the fact is recorded again, with the fields of its last "
    '`correction` when it has one'
)

UNOPENED = 'a file in `entries/` that cannot be opened'
NOT_JSON = 'a file that is not UTF-8 or not valid JSON'
UNKNOWN_FORMAT = 'a `schema`, a `kind` or a field this keel does not know'
BAD_FIELD = 'a missing, over-long or multi-line field, or a value the format does not take'
WRONG_PLACE = 'an `id` that differs from the file name, or a `program` that differs from the folder'
CODE_HELD_TWICE = 'a code held by two entries'
NAME_HELD_TWICE = 'a name held by two series or decisions'
NAMES_NOTHING = 'an entry that names a series, a decision, an option or an entry the state lacks'
ANSWERED_REWRITTEN = (
    'a `correction` with `entry` written while the latest answer of the decision it names was '
    '`chosen`'
)
SECOND_PROGRAM = 'a second `program` entry'
CODE_WITHOUT_ENTRY = 'a code file with no entry, older than one minute'
TEMPORARY_FILE = 'a temporary file older than one minute'
NO_PROGRAM = 'a program folder with no `program` entry the reader accepts'
STRAY_FILE = 'a file in `entries/` whose name does not end in `.json`'

# Every kind of problem, in the words of the description's table and in its order.
PROBLEMS: dict[str, ProblemKind] = {
    UNOPENED: ProblemKind('unopened', 'the operator fixes its permissions'),
    NOT_JSON: ProblemKind('not_json', _PUT_THE_FILE_BACK),
    UNKNOWN_FORMAT: ProblemKind(
        'unknown_format', f'a newer keel, which may have written it; or {_PUT_THE_FILE_BACK}'
    ),
    BAD_FIELD: ProblemKind('bad_field', _PUT_THE_FILE_BACK),
    WRONG_PLACE: ProblemKind('wrong_place', _PUT_THE_FILE_BACK),
    CODE_HELD_TWICE: ProblemKind(
        'code_held_twice',
        'a `correction` voids one of them, named by its id; a series or a decision is then '
        'recorded again and takes a new code',
    ),
    NAME_HELD_TWICE: ProblemKind(
        'name_held_twice',
        'when they record the same thing, the open questions are corrected first, a returned one '
        'together with its new text, so that the one that stays blocks what the repeated one does '
        'and none blocks a repeated series; then the repeated one is taken back, a decision by an '
        '`answer` with `withdrawn`, a series by a `state` with `dropped`; otherwise a '
        '`correction` with `entry` gives one that is not an answered decision another name',
    ),
    NAMES_NOTHING: ProblemKind(
        'names_nothing', 'a `correction` voids it, also when it is itself a `correction`'
    ),
    ANSWERED_REWRITTEN: ProblemKind('answered_rewritten', 'a `correction` voids it'),
    SECOND_PROGRAM: ProblemKind('second_program', 'a `correction` voids the second'),
    CODE_WITHOUT_ENTRY: ProblemKind(
        'code_without_entry', 'a `correction` whose `replaces` is the code'
    ),
    TEMPORARY_FILE: ProblemKind('temporary_file', 'the operator deletes it; it was never an entry'),
    NO_PROGRAM: ProblemKind(
        'no_program',
        'the program is recorded; when its first file is among the problems, a `correction` then '
        'voids that file',
    ),
    STRAY_FILE: ProblemKind('stray_file', 'the operator takes it out of the folder'),
}
_PROBLEM_ORDER = {kind: rank for rank, kind in enumerate(PROBLEMS)}


@dataclass(frozen=True)
class Problem:
    """One thing the reader could not place, with the file, code or name it is about.

    `kind` is a key of `PROBLEMS`. `where` is a code, a name that two hold, the program's folder
    name, or a file's path under the program's folder, written with `/` on every system. `detail`
    says what was found. `about` holds what is wrong there when that can be more than one thing:
    what the state lacks, or the ids that hold a code or a name. The problem is larger once the set
    has a new member. `corrects` is the entry in place whose newest fields a listed correction
    holds, None for any other problem.
    """

    kind: str
    where: str
    detail: str
    about: frozenset[str] = frozenset()
    corrects: str | None = None

    @property
    def key(self) -> str:
        return PROBLEMS[self.kind].key

    @property
    def repair(self) -> str:
        return PROBLEMS[self.kind].repair


# Prefixes, codes and ids

# The names Windows keeps for devices; a register has to be readable on every system.
_RESERVED = frozenset(
    ('CON', 'PRN', 'AUX', 'NUL', *(f'{port}{n}' for port in ('COM', 'LPT') for n in range(1, 10)))
)
_PREFIX = re.compile(r'[A-Z][A-Z0-9]{1,7}')
_CODE_LETTERS = {'series': 'S', 'decision': 'D'}
# Nine digits are ample, and Python refuses to read a number of thousands of digits.
_CODE = re.compile(r'(?P<program>[A-Z][A-Z0-9]{1,7})-(?P<letter>[SD])(?P<number>[1-9][0-9]{0,8})')
_ID = re.compile(r'(?P<time>[0-9]{8}T[0-9]{9})Z-(?P<kind>[a-z]+)-[0-9a-f]{8}')
_DATE = re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}')


def is_prefix(text: str) -> bool:
    """Whether a program may take `text` as its prefix, which also names its folder."""
    return _PREFIX.fullmatch(text) is not None and text not in _RESERVED


def make_code(program: str, kind: str, number: int) -> str:
    """The code of a program's series or decision of that number."""
    return f'{program}-{_CODE_LETTERS[kind]}{number}'


def parse_code(text: str) -> tuple[str, str, int] | None:
    """The program, the kind and the number of a code of the register's own shape, or None."""
    match = _CODE.fullmatch(text)
    if match is None:
        return None
    kind = next(kind for kind, letter in _CODE_LETTERS.items() if letter == match['letter'])
    return match['program'], kind, int(match['number'])


def _code_order(code: str) -> tuple[int, int]:
    """Series before decisions, each in the order of their numbers."""
    parsed = parse_code(code)
    return (list(_CODE_LETTERS).index(parsed[1]), parsed[2]) if parsed else (0, 0)


def make_id(kind: str, written: datetime, digits: str) -> str:
    """The id of an entry of `kind` written at `written`; `digits` are eight hexadecimal ones."""
    time_ = written.astimezone(UTC)
    return f'{time_:%Y%m%dT%H%M%S}{time_.microsecond // 1000:03d}Z-{kind}-{digits}'


def written_at(entry_id: str) -> datetime | None:
    """The time of writing an id holds, in UTC; None when the id is malformed."""
    match = _ID.fullmatch(entry_id)
    if match is None:
        return None
    try:
        # `%f` takes the three digits of the milliseconds as a fraction of a second.
        return datetime.strptime(match['time'], '%Y%m%dT%H%M%S%f').replace(tzinfo=UTC)
    except ValueError:
        return None


# The checks of one entry

# Everything `str.splitlines` breaks a line at.
_LINE_BREAK = re.compile('[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]')


def _quoted(value: object) -> str:
    """A value found in an entry, short and on one line whatever it holds."""
    if isinstance(value, dict | list):
        return 'an object' if isinstance(value, dict) else 'a list'
    text = value if isinstance(value, str) else json.dumps(value)
    text = ' '.join(_LINE_BREAK.sub(' ', text).split())
    text = text.encode('utf-8', 'replace').decode('utf-8')
    return f'`{text if len(text) <= 60 else text[:57] + "..."}`'


def _text_defects(name: str, spec: Field, value: object) -> Iterator[str]:
    if not isinstance(value, str):
        yield f'`{name}` must be text'
        return
    if not value.strip():
        yield f'`{name}` is empty'
        return
    if spec.single_line and _LINE_BREAK.search(value):
        yield f'`{name}` holds a line break'
    if spec.max_chars is not None and len(value) > spec.max_chars:
        yield f'`{name}` has {len(value)} characters and takes at most {spec.max_chars}'
    if any('\ud800' <= char <= '\udfff' for char in value):
        yield f'`{name}` holds half of a character, which UTF-8 cannot write'
    if spec.choices and value not in spec.choices:
        yield f'`{name}` is {_quoted(value)}, not one of {", ".join(spec.choices)}'


def _is_date(value: object) -> bool:
    if not isinstance(value, str) or _DATE.fullmatch(value) is None:
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _ids_defects(name: str, value: Mapping[str, object]) -> Iterator[str]:
    if not value:
        yield f'`{name}` is empty'
    for code, entry_id in value.items():
        if not isinstance(entry_id, str) or written_at(entry_id) is None:
            yield f'`{name}` gives {_quoted(code)} {_quoted(entry_id)}, which is no id of an entry'


def _value_defects(name: str, spec: Field, value: object) -> Iterator[str]:
    if spec.shape == 'text':
        yield from _text_defects(name, spec, value)
    elif spec.shape == 'date':
        if not _is_date(value):
            yield f'`{name}` is not a date written YYYY-MM-DD'
    elif spec.shape in ('object', 'entry', 'ids'):
        if not isinstance(value, dict):
            yield f'`{name}` must be an object'
        elif spec.shape == 'ids':
            yield from _ids_defects(name, value)
        elif spec.shape == 'object':
            yield from _table_defects(spec.fields, value, f'{name}.')
    elif not isinstance(value, list):
        yield f'`{name}` must be a list'
    else:
        for index, item in enumerate(value, start=1):
            where = f'{name} {index}'
            if spec.shape == 'texts':
                yield from _text_defects(where, spec, item)
            elif isinstance(item, dict):
                yield from _table_defects(spec.fields, item, f'{where}.')
            else:
                yield f'`{where}` must be an object'


_UNKNOWN_FIELD = 'is not a field the format has here'


def _kind_of_defects(defects: Iterable[str]) -> str:
    """The kind of problem these defects are; a field a later keel added is no damage."""
    unknown = any(defect.endswith(_UNKNOWN_FIELD) for defect in defects)
    return UNKNOWN_FORMAT if unknown else BAD_FIELD


def _table_defects(
    table: Mapping[str, Field], values: Mapping[str, Any], where: str = ''
) -> Iterator[str]:
    for name in values:
        if name not in table:
            yield f'{_quoted(where + name)} {_UNKNOWN_FIELD}'
    for name, spec in table.items():
        if name in values:
            yield from _value_defects(where + name, spec, values[name])
        elif spec.required:
            yield f'`{where}{name}` is missing'


def _decision_defects(fields: Mapping[str, Any]) -> Iterator[str]:
    labels = [option['label'] for option in fields['options']]
    if len(labels) < 2:
        yield '`options` needs two options or more'
    if len(set(labels)) < len(labels):
        yield '`options` has two options under one label'
    for label in (OTHER, NONE):
        if label in labels:
            yield f'`options` has an option labelled `{label}`, a word the format keeps'
    recommended = fields['recommendation']['option']
    if recommended not in (*labels, NONE):
        yield f'`recommendation.option` is {_quoted(recommended)}, not a label of `options`'


def _answer_defects(fields: Mapping[str, Any]) -> Iterator[str]:
    outcome = fields['outcome']
    if outcome == 'withdrawn':
        needed, allowed = {'reason'}, {'reason'}
    else:
        needed, allowed = set(), {'words', 'words_at'}
        if outcome == 'chosen':
            needed = {'option', 'text' if fields.get('option') == OTHER else 'option_text'}
            allowed |= needed
        if not {'words', 'words_at'} & set(fields):
            yield '`words` and `words_at` are both missing, and one of them is needed'
    for name in KINDS['answer']:
        if name in needed and name not in fields:
            yield f'`{name}` is missing'
        elif name in fields and name not in allowed | {'decision', 'outcome'}:
            yield f'`{name}` has no place in this answer, whose outcome is `{outcome}`'


def _state_defects(fields: Mapping[str, Any]) -> Iterator[str]:
    if fields['state'] in ('waiting', 'dropped') and 'note' not in fields:
        yield f'`note` is missing, which the state `{fields["state"]}` needs'


# The kind of entry these two are about, which is also the field that names it by its code.
_ABOUT = {'state': 'series', 'answer': 'decision'}


def _codes_named(kind: str, fields: Mapping[str, Any]) -> tuple[str, tuple[str, ...]]:
    """The codes these fields name, and the kind of the entries that hold them."""
    if kind == 'decision':
        return 'series', tuple(dict.fromkeys(fields.get('blocks', ())))
    if kind in _ABOUT:
        return _ABOUT[kind], (fields[_ABOUT[kind]],)
    return '', ()


def _names_in(fields: Mapping[str, Any]) -> Iterator[str]:
    """Every text in a field that names an entry, whatever the kind; `fields` may be malformed."""
    blocks = fields.get('blocks')
    named = [fields.get(name) for name in ('replaces', 'decision', 'series')]
    for name in (*named, *(blocks if isinstance(blocks, list) else ())):
        if isinstance(name, str):
            yield name


# What one field alone cannot say. Each function gets fields that have passed the tables above.
_CONDITIONS: dict[str, Callable[[Mapping[str, Any]], Iterator[str]]] = {
    'decision': _decision_defects,
    'answer': _answer_defects,
    'state': _state_defects,
}


def _defects(kind: str, table: Mapping[str, Field], values: Mapping[str, Any]) -> list[str]:
    found = list(_table_defects(table, values))
    if not found and kind in _CONDITIONS:
        found = list(_CONDITIONS[kind](values))
    return found


# Every field the `entry` of a correction can hold, of whatever kind the corrected entry is.
_REWRITABLE = frozenset(('happened_on', *(name for table in KINDS.values() for name in table)))


def entry_defects(entry: Mapping[str, Any]) -> list[str]:
    """Every way one whole entry of a known kind breaks the format, in words; empty when none.

    This judges the entry alone. What an entry says of others (a series that does not exist) shows
    only when the program is folded.
    """
    kind = entry['kind']
    found = _defects(kind, {**COMMON_FIELDS, **KINDS[kind]}, entry)
    if not found:
        rewritten = entry.get('entry', {})
        named = {*_names_in(entry), *_names_in(rewritten)}
        # A field a later keel added to what is corrected may be what names the code.
        if _REWRITABLE.issuperset(rewritten):
            found += [
                f'`refers_to` has a line for {_quoted(code)}, which the entry does not name'
                for code in entry.get('refers_to', {})
                if code not in named
            ]
    entry_id, code, program = entry.get('id'), entry.get('code'), entry.get('program')
    if isinstance(entry_id, str):
        match = _ID.fullmatch(entry_id)
        if match is None or match['kind'] != kind or written_at(entry_id) is None:
            found.append('`id` is not a time, the kind and eight hexadecimal digits')
    if kind in _CODE_LETTERS and isinstance(code, str):
        parsed = parse_code(code)
        if parsed is None or parsed[:2] != (program, kind):
            found.append(f'`code` is {_quoted(code)}, not a code of a {kind} of this program')
    return found


def corrected_defects(kind: str, fields: Mapping[str, Any]) -> list[str]:
    """Every way the `entry` of a correction breaks the format, for a corrected entry of `kind`.

    It holds the kind's own fields. The code of a series or a decision stays as it was given, and
    `happened_on` is the one common field it may carry.
    """
    table = {
        name: spec
        for name, spec in KINDS[kind].items()
        if not (name == 'code' and kind in _CODE_LETTERS)
    }
    return _defects(kind, {**table, 'happened_on': COMMON_FIELDS['happened_on']}, fields)


# Reading the files


@dataclass(frozen=True)
class Entry:
    """One entry as its file holds it: the common fields, and the kind's own in `fields`.

    `refers_to` gives the id of the entry meant by a code the fields name. A code without one is
    read by the rules for what held it when the entry was written.
    """

    id: str
    kind: str
    by: str
    written: datetime
    happened_on: date | None
    fields: Mapping[str, Any]
    refers_to: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class EntryFile:
    """One file of `entries/` once read: its entry, or the problem that leaves it out.

    The rest is what a file left out still shows. `code` is a code: that of a series or a decision
    in its bytes, or that of a term when the file is still a JSON object. `ids` are the ids its name
    holds, then those its bytes show; the fold tells from them which entry the file was.
    """

    name: str
    entry: Entry | None = None
    problem: Problem | None = None
    code: str | None = None
    ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class Folder:
    """What one reading of a program's folder found; `fold_folder` needs nothing else.

    `codes` and `temporary` give each file's time of modification, in seconds since the epoch.
    `temporary` is keyed by the file's path under the program's folder.
    """

    program: str
    files: tuple[EntryFile, ...] = ()
    codes: Mapping[str, float] = field(default_factory=dict)
    temporary: Mapping[str, float] = field(default_factory=dict)

    @property
    def listing(self) -> tuple[frozenset[str], frozenset[str]]:
        """The names in `entries/` and in `codes/`: two readings that differ here differ."""
        return frozenset(file.name for file in self.files), frozenset(self.codes)

    @property
    def unopened(self) -> frozenset[str]:
        """The files that could not be opened, which another reading may find readable."""
        return frozenset(
            file.name for file in self.files if file.problem and file.problem.kind == UNOPENED
        )

    def with_entry(self, name: str, raw: bytes) -> 'Folder':
        """This folder as it would be with one more file in `entries/`."""
        return replace(self, files=(*self.files, read_entry(self.program, name, raw)))


def _path(name: str) -> str:
    return str(PurePosixPath('entries') / name)


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    found = dict(pairs)
    if len(found) < len(pairs):
        raise ValueError('a field is written twice')
    return found


def load_object(raw: bytes) -> dict[str, Any]:
    """The JSON object these bytes hold; ValueError says why they hold none."""
    if raw.startswith(codecs.BOM_UTF8):
        raise ValueError('the file starts with a byte-order mark')
    try:
        found = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique)
    except UnicodeDecodeError as exc:
        raise ValueError(f'the file is not UTF-8 (byte {exc.start})') from exc
    except ValueError as exc:
        raise ValueError(f'the file is not valid JSON ({exc})') from exc
    except RecursionError as exc:
        raise ValueError('the file is not valid JSON that can be read: it nests too deep') from exc
    if not isinstance(found, dict):
        raise ValueError('the file holds no JSON object')
    return found


def _code_in(raw: bytes, program: str) -> str | None:
    """The first code of `program` these bytes give as the value of `code`."""
    for match in re.finditer(rb'"code"\s*:\s*"([A-Z0-9]+-[SD][0-9]+)"', raw):
        code = match[1].decode('ascii')
        parsed = parse_code(code)
        if parsed is not None and parsed[0] == program:
            return code
    return None


def _ids_in(name: str, raw: bytes = b'') -> tuple[str, ...]:
    """The ids a file's name holds, anywhere in it, then those its bytes give as `id`."""
    named = [match[0] for match in _ID.finditer(name)]
    shown = [match[1].decode('ascii') for match in re.finditer(rb'"id"\s*:\s*"([\w-]+)"', raw)]
    return tuple(text for text in (*named, *shown) if written_at(text))


def read_entry(program: str, name: str, raw: bytes) -> EntryFile:
    """Read the bytes of the file `name` of `entries/`, in the folder of `program`."""

    found: dict[str, Any] = {}

    def left_out(kind: str, detail: str) -> EntryFile:
        code = _code_in(raw, program)
        if found.get('kind') == 'term':
            label = found.get('code')
            code = None if any(_text_defects('code', KINDS['term']['code'], label)) else label
        problem = Problem(kind, _path(name), detail)
        return EntryFile(name, problem=problem, code=code, ids=_ids_in(name, raw))

    try:
        found = load_object(raw)
    except ValueError as exc:
        return left_out(NOT_JSON, str(exc))
    for key, known in (('schema', (SCHEMA,)), ('kind', tuple(KINDS))):
        if key not in found:
            return left_out(BAD_FIELD, f'`{key}` is missing')
        if found[key] not in known:
            return left_out(UNKNOWN_FORMAT, f'`{key}` is {_quoted(found[key])}')
    for key, place in (('id', name.removesuffix('.json')), ('program', program)):
        if isinstance(found.get(key), str) and found[key] != place:
            return left_out(WRONG_PLACE, f'`{key}` is {_quoted(found[key])}')
    defects = entry_defects(found)
    written = written_at(found['id']) if not defects else None
    if written is None:
        return left_out(_kind_of_defects(defects), '; '.join(defects))
    return EntryFile(
        name,
        Entry(
            id=found['id'],
            kind=found['kind'],
            by=found['by'],
            written=written,
            happened_on=_happened_on(found),
            fields={key: value for key, value in found.items() if key not in COMMON_FIELDS},
            refers_to=found.get('refers_to', {}),
        ),
    )


def _happened_on(fields: Mapping[str, Any]) -> date | None:
    return date.fromisoformat(fields['happened_on']) if 'happened_on' in fields else None


def _listed(folder: Path) -> list[Path]:
    try:
        return sorted(folder.iterdir())
    except (FileNotFoundError, NotADirectoryError):
        return []


def _modified(paths: Iterable[Path]) -> Iterator[tuple[Path, float]]:
    """Each file with its time of modification; one that went away meanwhile is left out."""
    for path in paths:
        try:
            found = path.stat()
        except FileNotFoundError:
            continue
        except OSError:
            # Its age is unknown, so it counts as a write in progress.
            yield path, math.inf
            continue
        if stat.S_ISREG(found.st_mode):
            yield path, found.st_mtime


def _open_all(paths: list[Path], patience: float) -> dict[str, bytes | OSError]:
    """The bytes of each file, or the error that kept it closed.

    Windows refuses to open a file while its writer is still moving it into place, so what fails is
    tried again for `patience` seconds.
    """
    found: dict[str, bytes | OSError] = {}
    deadline: float | None = None
    while paths:
        failed = []
        for path in paths:
            try:
                found[path.name] = path.read_bytes()
            except OSError as exc:
                found[path.name] = exc
                failed.append(path)
        now = time.monotonic()
        deadline = now + patience if deadline is None else deadline
        if not failed or now >= deadline:
            break
        time.sleep(_REOPEN_PAUSE)
        paths = failed
    return found


def read_folder(
    folder: Path, known: Iterable[EntryFile] = (), patience: float = REOPEN_SECONDS
) -> Folder:
    """Read a program's folder; one with no files, or that does not exist, reads as empty.

    An entry is never edited, so a file already read is not opened again: pass the `files` of an
    earlier reading as `known`. A file that cannot be opened is tried again for `patience` seconds.
    OSError when the folder exists and cannot be listed.
    """
    program = folder.name
    entries = _listed(folder / 'entries')
    dotted = [path for path in (*entries, *_listed(folder)) if path.name.startswith('.')]
    entries = [path for path in entries if not path.name.startswith('.')]
    files = {file.name: file for file in known if not file.problem or file.problem.kind != UNOPENED}
    to_open = [path for path in entries if path.suffix == '.json' and path.name not in files]
    for name, raw in _open_all(to_open, patience).items():
        if isinstance(raw, bytes):
            files[name] = read_entry(program, name, raw)
        else:
            detail = raw.strerror or type(raw).__name__
            closed = Problem(UNOPENED, _path(name), detail)
            files[name] = EntryFile(name, problem=closed, ids=_ids_in(name))
    for path in entries:
        if path.suffix != '.json':
            stray = Problem(STRAY_FILE, _path(path.name), 'an entry is a `.json` file')
            files[path.name] = EntryFile(path.name, problem=stray, ids=_ids_in(path.name))
    codes = {path.name: seen for path, seen in _modified(_listed(folder / 'codes'))}
    return Folder(
        program=program,
        files=tuple(files[path.name] for path in entries),
        codes={
            name: seen
            for name, seen in codes.items()
            if (parsed := parse_code(name)) and parsed[0] == program
        },
        temporary={path.relative_to(folder).as_posix(): seen for path, seen in _modified(dotted)},
    )


# The state of a program


@dataclass(frozen=True, kw_only=True)
class Recorded:
    """What every item of the state keeps of the entry behind it.

    `corrected_by` holds the ids of the corrections whose `entry` replaced its fields, oldest
    first.
    """

    id: str
    by: str
    written: datetime
    happened_on: date | None = None
    corrected_by: tuple[str, ...] = ()

    @property
    def ids(self) -> tuple[str, ...]:
        """The ids of every entry behind this item."""
        return (self.id, *self.corrected_by)

    def day(self, zone: tzinfo) -> date:
        """The date of the entry: the day it happened when it says so, else the day of writing."""
        return self.happened_on or self.written_day(zone)

    def written_day(self, zone: tzinfo) -> date:
        """The day of writing."""
        try:
            return self.written.astimezone(zone).date()
        except OverflowError:
            # The first or the last day of the calendar, which the offset would leave.
            return self.written.date()


@dataclass(frozen=True, kw_only=True)
class Program(Recorded):
    name: str
    summary: str
    governed_by: str


@dataclass(frozen=True, kw_only=True)
class StateEntry(Recorded):
    series: str
    state: str
    evidence: str
    note: str | None = None


@dataclass(frozen=True, kw_only=True)
class Series(Recorded):
    """A series with its `state` entries, oldest first."""

    code: str
    name: str
    summary: str
    spec: str | None = None
    states: tuple[StateEntry, ...] = ()
    # Another entry holds the same code, which is also a problem of the state.
    code_held_twice: bool = False

    @property
    def state(self) -> str:
        return self.states[-1].state if self.states else 'planned'

    @property
    def began(self) -> StateEntry | None:
        """The entry the current state began with: the first of the latest run that gives it."""
        first = None
        for entry in reversed(self.states):
            if entry.state != self.state:
                break
            first = entry
        return first


@dataclass(frozen=True)
class Word:
    term: str
    means: str


@dataclass(frozen=True)
class Option:
    label: str
    text: str


@dataclass(frozen=True)
class Recommendation:
    """`option` is the label of an option, or `none`."""

    option: str
    reason: str


@dataclass(frozen=True)
class Citation:
    document: str
    label: str


@dataclass(frozen=True, kw_only=True)
class Answer(Recorded):
    """`decision` is a code, and `question` the id of the decision it means, None when lacking."""

    decision: str
    outcome: str
    option: str | None = None
    text: str | None = None
    words: str | None = None
    words_at: str | None = None
    option_text: str | None = None
    reason: str | None = None
    question: str | None = None


@dataclass(frozen=True, kw_only=True)
class Decision(Recorded):
    """A question to the owner with its answers, oldest first.

    `standing` is `open`, `answered`, `returned` or `withdrawn`. `blocks` holds only codes of
    series the state has, and `blocked` the ids of those series in the same order.
    """

    code: str
    name: str
    context: str
    example: str
    terms: tuple[Word, ...]
    options: tuple[Option, ...]
    recommendation: Recommendation
    if_it_waits: str
    blocks: tuple[str, ...] = ()
    blocked: tuple[str, ...] = ()
    risk: str | None = None
    cites: Citation | None = None
    answers: tuple[Answer, ...] = ()
    standing: str = 'open'
    code_held_twice: bool = False

    @property
    def chosen(self) -> str | None:
        """What an answered decision shows as chosen, in the words its latest answer holds."""
        if self.standing != 'answered':
            return None
        latest = self.answers[-1]
        return latest.text if latest.option == OTHER else latest.option_text


def names_held(
    series: Iterable[Series], decisions: Iterable[Decision]
) -> dict[str, list[Series | Decision]]:
    """Each name in use with what holds it; what was dropped or withdrawn leaves its name free."""
    in_use = [item for item in series if item.state != 'dropped']
    found: dict[str, list[Series | Decision]] = {}
    for item in (*in_use, *(item for item in decisions if item.standing != 'withdrawn')):
        found.setdefault(item.name, []).append(item)
    return found


def repeated(held: Iterable[Series | Decision]) -> list[Series | Decision]:
    """Those to take back when what holds one name records one thing more than once.

    A decision with the owner's choice stays, else the lowest of those he sent back, else the
    lowest of all, so that sessions that read the same entries take back the same one. A series
    and a decision are never one thing.
    """
    found: list[Series | Decision] = []
    for sort in (Series, Decision):
        alike = [item for item in held if isinstance(item, sort)]
        alike.sort(key=lambda item: (_code_order(item.code), item.id))
        seen = [item for item in alike if isinstance(item, Decision) and item.answers]
        chosen = [item for item in seen if item.chosen]
        found += [item for item in alike if item not in (chosen or seen[:1] or alike[:1])]
    return found


@dataclass(frozen=True, kw_only=True)
class Term(Recorded):
    code: str
    name: str
    where: str
    code_held_twice: bool = False


@dataclass(frozen=True, kw_only=True)
class Correction(Recorded):
    """A correction that took effect. It voids what it names unless it `rewrites` it.

    `target` is the id of the entry it names, None when it names a file left out or a code with no
    entry.
    """

    replaces: str
    reason: str
    rewrites: bool = False
    target: str | None = None


@dataclass(frozen=True)
class Voided:
    """A code that was voided and stays taken, with the latest correction that voided it.

    `name` and `entry` (an id) are None when no readable entry held the code.
    """

    code: str
    correction: Correction
    name: str | None = None
    entry: str | None = None

    @property
    def reason(self) -> str:
        return self.correction.reason


@dataclass(frozen=True)
class Unreadable:
    """A code whose entry cannot be read, with a file left out that shows it."""

    code: str
    file: str


@dataclass(frozen=True)
class Change:
    """One entry of the history, with the code and the name of what it is about.

    The name is None when no readable entry gives one. `voided` says that the entry left the state.
    """

    entry: Recorded
    code: str | None
    name: str | None
    voided: bool = False


@dataclass(frozen=True)
class State:
    """A program as its entries tell it.

    Series and decisions are in the order of their numbers, the rest in the order of writing.
    `given` holds the codes with a file in `codes/` and nothing else to say what they are, whatever
    their age: no entry that could be read holds them, no file left out shows them and none was
    voided. `changes` is every entry in the order of writing, the voided ones and the corrections
    included, but for those listed under `problems` as naming nothing or as a second program.
    """

    prefix: str
    program: Program | None
    series: tuple[Series, ...]
    decisions: tuple[Decision, ...]
    terms: tuple[Term, ...]
    voided: tuple[Voided, ...]
    unreadable: tuple[Unreadable, ...]
    given: tuple[str, ...]
    corrections: tuple[Correction, ...]
    changes: tuple[Change, ...]
    problems: list[Problem]


# The fold


@dataclass
class _Kept:
    """An entry while the fold runs: its fields as each correction left them."""

    entry: Entry
    happened_on: date | None
    # The id of the entry that gave them, and the fields; the last one stands.
    versions: list[tuple[str, Mapping[str, Any]]]
    voided: bool = False

    @property
    def now(self) -> Mapping[str, Any]:
        return self.versions[-1][1]

    @property
    def since(self) -> str:
        return self.versions[-1][0]

    def fields_at(self, entry_id: str) -> Mapping[str, Any]:
        """The fields as they stood when `entry_id`, a later entry, was written."""
        return [fields for version, fields in self.versions if version <= entry_id][-1]


@dataclass(frozen=True)
class _Tie:
    """What a code stands for in the fields of one entry."""

    # The entry meant; None when no entry that could be read was it as the fields were written.
    kept: _Kept | None = None
    # The id `refers_to` gives; None for a code with no line there.
    line: str | None = None

    @property
    def id(self) -> str | None:
        return self.kept.entry.id if self.kept else self.line


class _Fold:
    """One pass over the entries in the order of their ids, then the state it left.

    A correction is judged against what stood when it was written. Every other entry is judged
    against the state at the end, so one that names what was voided later is a problem too.
    """

    def __init__(self, folder: Folder) -> None:
        self.folder = folder
        self.kept: dict[str, _Kept] = {}
        self.by_code: dict[str, list[_Kept]] = {}
        self.answers: list[_Kept] = []
        # For the id that gave an entry its fields, what each code those fields name stands for.
        self.belongs: dict[str, dict[str, _Tie]] = {}
        self.left_out = [file for file in folder.files if file.problem is not None]
        self.readable = {file.entry.id for file in folder.files if file.entry is not None}
        # Which entry each file left out was: one that can be read when it shows its id (a copy),
        # else the one it is named after, since one changed byte can make another valid id.
        self.own_id = {
            file.name: next((i for i in file.ids if i in self.readable), next(iter(file.ids), None))
            for file in self.left_out
        }
        self.corrections: dict[str, Correction] = {}
        self.refused: dict[str, Problem] = {}
        # For each correction refused because its new fields name nothing, the entry they are for.
        self.unplaced: dict[str, _Kept] = {}
        self.voided: dict[str, Voided] = {}
        # The ids of the entries voided without being read.
        self.voided_unread: set[str] = set()
        # The code of each correction that voided a file left out or a code with no entry.
        self.cleared: dict[str, str] = {}
        entries = [file.entry for file in folder.files if file.entry is not None]
        for entry in sorted(entries, key=lambda entry: entry.id):
            if entry.kind == 'correction':
                self._correct(entry)
            else:
                self._keep(entry)

    def _keep(self, entry: Entry) -> None:
        kept = _Kept(entry, entry.happened_on, [(entry.id, entry.fields)])
        self.kept[entry.id] = kept
        if 'code' in entry.fields:
            self.by_code.setdefault(entry.fields['code'], []).append(kept)
        if entry.kind == 'answer':
            self.answers.append(kept)
        self._bind(entry.id, entry.kind, entry.fields, entry.refers_to, {})

    def _bind(
        self,
        since: str,
        kind: str,
        fields: Mapping[str, Any],
        refers_to: Mapping[str, str],
        earlier: Mapping[str, _Tie],
    ) -> None:
        """Tie each code these fields name to one entry, as they are written.

        That is the entry `refers_to` gives the code. For a code with no line there, it is what the
        fields they replace meant by it, which `earlier` holds, else the entry that holds it now.
        No later entry changes a tie, also when no readable entry is behind it.
        """
        held_by, codes = _codes_named(kind, fields)
        ties = self.belongs[since] = {}
        for code in codes:
            if code in refers_to:
                kept = self._given(refers_to[code], code)
                of_the_kind = kept if kept and kept.entry.kind == held_by else None
                ties[code] = _Tie(of_the_kind, refers_to[code])
            else:
                ties[code] = earlier.get(code) or _Tie(self._first(code, held_by))

    # What an entry names

    def _given(self, entry_id: str, code: str) -> _Kept | None:
        """The entry of the id `refers_to` gives a code; None when it does not hold that code."""
        kept = self.kept.get(entry_id)
        if kept is None:
            return None
        held = self.folder.program if kept.entry.kind == 'program' else kept.now.get('code')
        return kept if held == code else None

    def _holders(self, code: str) -> list[_Kept]:
        return [kept for kept in self.by_code.get(code, ()) if not kept.voided]

    def _holder(self, code: str, kind: str) -> _Kept | None:
        """The entry a series' or a decision's code stands for: the first, when two hold it."""
        return next((kept for kept in self._holders(code) if kept.entry.kind == kind), None)

    def named(self, name: str) -> list[_Kept]:
        """The entries in force a correction names, by an id or a code; the prefix is the program's.

        A correction is never among them.
        """
        by_id = self.kept.get(name)
        if by_id and not by_id.voided:
            return [by_id]
        if name != self.folder.program:
            return self._holders(name)
        programs = [kept for kept in self.kept.values() if kept.entry.kind == 'program']
        return [*(kept for kept in programs if not kept.voided), *self._holders(name)]

    def _unread(self, code: str, before: str | None = None) -> set[str]:
        """The ids of the entries that hold a code and cannot be read, whatever files each has.

        A code is held by entries, never by files. A copy of an entry that can be read holds none,
        nor does a file that does not say which entry it was. A `program` entry holds the prefix,
        which its file does not show as a code. With `before`, only the entries written before that
        id count.
        """
        found = set()
        for file in self.left_out:
            own_id = self.own_id[file.name]
            if own_id is None or own_id in self.readable or (before and own_id >= before):
                continue
            if file.code == code or (code == self.folder.program and '-program-' in own_id):
                found.add(own_id)
        return found

    def _first(self, code: str, kind: str) -> _Kept | None:
        """The first entry that holds a code now; None too when that one cannot be read."""
        holder = self._holder(code, kind)
        return None if holder and self._unread(code, holder.entry.id) else holder

    def _target(self, since: str, code: str) -> _Kept | None:
        """The entry a code stands for in the fields given by `since`, None when the state lacks it.

        It is the entry that held the code when those fields were written, and never another that
        holds the same code: what the owner answered to one question says nothing of another.
        """
        kept = self._tie(since, code).kept
        return None if kept is None or kept.voided else kept

    def _tie(self, since: str, code: str) -> _Tie:
        return self.belongs[since].get(code, _Tie())

    def asked(self, answer: _Kept, code: str, since: str) -> Mapping[str, Any] | None:
        """The fields of the question an answer is about, as they stood when it was answered.

        `since` is the id that gave the answer the fields that name `code`. A correction that keeps
        the answer with its question does not move the time: it is that of the first fields that
        named the same entry.
        """
        question = self._target(since, code)
        if question is None:
            return None
        for version, fields in answer.versions:
            if self._tie(version, fields['decision']).kept is question:
                return question.fields_at(version)
        return question.fields_at(since)

    def _lacks(self, kept: _Kept, fields: Mapping[str, Any], since: str) -> dict[str, str]:
        """What these fields of an entry name that the state lacks, each with the words for it.

        `since` is the id that gave the fields.
        """
        found = {}
        kind = kept.entry.kind
        held_by, codes = _codes_named(kind, fields)
        for code in codes:
            if self._target(since, code) is None:
                lacking = f'the {held_by} {_quoted(code)}'
                if other := self._holder(code, held_by):
                    bound = self._tie(since, code).kept
                    lacking += (
                        f' that `{bound.entry.id}` held'
                        if bound
                        else f' that an entry other than `{other.entry.id}` held'
                    )
                found[code] = lacking
        asked = self.asked(kept, fields['decision'], since) if kind == 'answer' else None
        if asked and fields['outcome'] == 'chosen':
            labels = [option['label'] for option in asked['options']]
            if fields['option'] not in (*labels, OTHER):
                lacking = f'the option {_quoted(fields["option"])} of {_quoted(fields["decision"])}'
                found[lacking] = lacking
        return found

    def _answers_of(self, decision: _Kept) -> list[_Kept]:
        return [
            answer
            for answer in self.answers
            if not answer.voided
            and self._target(answer.since, answer.now['decision']) is decision
            and not self._lacks(answer, answer.now, answer.since)
        ]

    def _settled(self, decision: _Kept) -> bool:
        """Whether a question is answered or withdrawn, so that nothing waits on it any more."""
        answers = self._answers_of(decision)
        return bool(answers) and answers[-1].now['outcome'] != 'returned'

    def _was_voided(self, since: str, code: str) -> bool:
        """Whether what a code stood for in the fields given by `since` was voided, and not lost.

        While an entry of that time that held the code cannot be read, it is taken as lost: another
        one with the same code, voided, says nothing of it. The same goes for an entry given by its
        id, until its files are gone: then only the code is left to say what became of it.
        """
        tie = self._tie(since, code)
        if tie.kept is not None:
            return tie.kept.voided
        if tie.line is None:
            return code in self.voided and not self._unread(code, since)
        has_a_file = tie.line in self.readable or tie.line in self.own_id.values()
        return tie.line in self.voided_unread or (code in self.voided and not has_a_file)

    # Corrections

    def _correct(self, entry: Entry) -> None:
        replaces, rewritten = entry.fields['replaces'], entry.fields.get('entry')
        if replaces in entry.refers_to:
            kept = self._given(entry.refers_to[replaces], replaces)
            named, several = ([kept] if kept and not kept.voided else []), False
        else:
            named = self.named(replaces)
            several = len(named) + len(self._unread(replaces, entry.id)) > 1
        if several:
            detail = f'two entries hold {_quoted(replaces)}: name an id'
            self._refuse(entry, NAMES_NOTHING, detail, [replaces])
        elif named:
            if rewritten is None:
                self._void(named[0], entry)
            else:
                self._rewrite(named[0], entry, rewritten)
        elif rewritten is not None or not self._clear(entry):
            self._refuse(entry, NAMES_NOTHING, self._names_nothing(replaces), [replaces])

    def _names_nothing(self, replaces: str) -> str:
        """Why a correction cannot name `replaces`, and what it can name when that is known."""
        other = self.corrections.get(replaces)
        if other is None:
            return f'names {_quoted(replaces)}, not in the state'
        subject = _quoted(other.target or other.replaces)
        if other.rewrites:
            return f'names the correction `{other.id}`, which corrected {subject}: name that id'
        return (
            f'names the correction `{other.id}`, which voided {subject} and cannot be undone: '
            'record the fact again'
        )

    def _refuse(self, entry: Entry, kind: str, detail: str, about: Iterable[str] = ()) -> None:
        where = _path(f'{entry.id}.json')
        self.refused[entry.id] = Problem(kind, where, detail, frozenset(about))

    def _accept(self, entry: Entry, target: str | None) -> Correction:
        correction = Correction(
            id=entry.id,
            by=entry.by,
            written=entry.written,
            happened_on=entry.happened_on,
            replaces=entry.fields['replaces'],
            reason=entry.fields['reason'],
            rewrites='entry' in entry.fields,
            target=target,
        )
        self.corrections[entry.id] = correction
        return correction

    def _void(self, kept: _Kept, entry: Entry) -> None:
        kept.voided = True
        correction = self._accept(entry, kept.entry.id)
        if 'code' in kept.now:
            code = kept.now['code']
            self.voided[code] = Voided(code, correction, kept.now['name'], kept.entry.id)

    def _clear(self, entry: Entry) -> bool:
        """Void what holds no place in the state; False when nothing has that name.

        That is a correction listed as a problem, an entry that cannot be read (by its id or its
        code, with all its files), one file left out (by its stem) or a code with no entry. The id
        of an entry that can be read names that entry alone, and none of its copies.
        """
        replaces = entry.fields['replaces']
        if replaces in entry.refers_to:
            return self._clear_meant(entry, entry.refers_to[replaces])
        if replaces in self.refused:
            del self.refused[replaces]
            self._accept(entry, replaces)
            return True
        if replaces in self.readable:
            return False
        ids = {replaces, *self._unread(replaces, entry.id)}
        files = [
            file
            for file in self.left_out
            if self.own_id[file.name] in ids or PurePosixPath(file.name).stem == replaces
        ]
        if files:
            shown = {file.code: self.own_id[file.name] for file in files if file.code}
            held = {code: own_id for code, own_id in shown.items() if own_id in self._unread(code)}
            self.left_out = [file for file in self.left_out if file not in files]
            # An entry with another file left is not voided yet, and neither is its code.
            rest = {self.own_id[file.name] for file in self.left_out}
            code = next((code for code, own_id in held.items() if own_id not in rest), None)
            cleared = {own_id for file in files if (own_id := self.own_id[file.name])}
            self.voided_unread |= cleared - rest - self.readable
        elif replaces in self.folder.codes and replaces not in self.voided:
            code = replaces
        else:
            return False
        self._accept_clear(entry, code)
        return True

    def _clear_meant(self, entry: Entry, meant: str) -> bool:
        """Void the entry of the id a correction gives its code, when that cannot be read.

        Its files may be gone: the correction named it when it was written, so it stays in effect.
        """
        took_it = meant < entry.id and '-correction-' not in meant
        if not took_it or meant in self.readable or meant in self.voided_unread:
            return False
        shown = {file.code for file in self.left_out if self.own_id[file.name] == meant}
        if shown - {None, entry.fields['replaces']}:
            return False
        self.left_out = [file for file in self.left_out if self.own_id[file.name] != meant]
        self.voided_unread.add(meant)
        code = entry.fields['replaces']
        # The prefix is no code of an entry: a program that was voided leaves none behind.
        self._accept_clear(entry, None if code == self.folder.program else code)
        return True

    def _accept_clear(self, entry: Entry, code: str | None) -> None:
        correction = self._accept(entry, None)
        if code is not None:
            self.cleared[entry.id] = code
            # A readable entry voided under this code says more than a file left out.
            self.voided.setdefault(code, Voided(code, correction))

    def _rewrite(self, kept: _Kept, entry: Entry, fields: Mapping[str, Any]) -> None:
        kind = kept.entry.kind
        defects = corrected_defects(kind, fields)
        if not defects and kind == 'term' and fields['code'] != kept.now['code']:
            defects = [f'`code` is not {_quoted(kept.now["code"])}, the one the term has']
        if defects:
            detail = f'in `entry`: {"; ".join(defects)}'
            self._refuse(entry, _kind_of_defects(defects), detail)
            return
        if kind == 'decision':
            answers = self._answers_of(kept)
            if answers and answers[-1].now['outcome'] == 'chosen':
                code = kept.entry.fields['code']
                self._refuse(entry, ANSWERED_REWRITTEN, f'rewrites `{code}`, already answered')
                return
        self._bind(entry.id, kind, fields, entry.refers_to, self.belongs[kept.since])
        # A question takes its new text although a series it blocks is lacking, as when it is asked.
        if kind != 'decision' and (lacking := self._lacks(kept, fields, entry.id)):
            detail = f'names {", ".join(lacking.values())}, not in the state'
            self._refuse(entry, NAMES_NOTHING, detail, lacking)
            self.unplaced[entry.id] = kept
            return
        own = {name: value for name, value in fields.items() if name != 'happened_on'}
        if kind in _CODE_LETTERS:
            own['code'] = kept.entry.fields['code']
        kept.versions.append((entry.id, own))
        kept.happened_on = _happened_on(fields) or kept.happened_on
        self._accept(entry, kept.entry.id)

    # The state

    def state(self, clock: datetime) -> State:
        problems = [file.problem for file in self.left_out if file.problem is not None]
        in_force = [kept for kept in self.kept.values() if not kept.voided]
        programs = [kept for kept in in_force if kept.entry.kind == 'program']
        out_of_place = {kept.entry.id for kept in programs[1:]}
        for kept in programs[1:]:
            detail = f'the program is already open, by `{programs[0].entry.id}`'
            problems.append(Problem(SECOND_PROGRAM, _path(f'{kept.entry.id}.json'), detail))
        for kept in in_force:
            asks = kept.entry.kind == 'decision'
            lacking = self._lacks(kept, kept.now, kept.since)
            if asks and self._settled(kept):
                lacking = {
                    code: words
                    for code, words in lacking.items()
                    if not self._was_voided(kept.since, code)
                }
            if lacking:
                detail = f'names {", ".join(lacking.values())}, not in the state'
                # A question is listed by the file that gave it the text it has now.
                where = _path(f'{kept.since if asks else kept.entry.id}.json')
                problems.append(Problem(NAMES_NOTHING, where, detail, frozenset(lacking)))
                # A question stays in sight although a series it blocks is gone.
                if not asks:
                    out_of_place.add(kept.entry.id)
        newest = self._newest_unplaced(out_of_place)
        problems += [
            replace(problem, corrects=newest.get(entry_id))
            for entry_id, problem in self.refused.items()
        ]

        twice = {code for code in self.by_code if len(self._holders(code)) > 1}
        for code in twice:
            ids = [kept.entry.id for kept in self._holders(code)]
            detail = f'held by {" and ".join(f"`{entry_id}`" for entry_id in ids)}'
            problems.append(Problem(CODE_HELD_TWICE, code, detail, frozenset(ids)))

        unreadable: dict[str, Unreadable] = {}
        for file in self.left_out:
            if file.code and not self._holders(file.code):
                held, own_id = self._unread(file.code), self.own_id[file.name]
                # A file that does not say which entry it was explains a code nothing else does.
                last = own_id is None and not held and file.code not in self.voided
                if own_id in held or last:
                    unreadable[file.code] = Unreadable(file.code, _path(file.name))
        voided = [
            item
            for code, item in self.voided.items()
            if code not in unreadable and not self._holders(code)
        ]
        explained = {*unreadable, *self.voided}
        given = [
            code
            for code in sorted(self.folder.codes, key=_code_order)
            if code not in explained and not self._holders(code)
        ]
        problems += self._leftovers(clock, given)
        if not programs:
            detail = 'no `program` entry could be read in it'
            problems.append(Problem(NO_PROGRAM, self.folder.program, detail))

        placed = [kept for kept in in_force if kept.entry.id not in out_of_place]
        built = self._build(placed, twice)
        items = [built[kept.entry.id] for kept in placed]
        series = [item for item in items if isinstance(item, Series)]
        decisions = [item for item in items if isinstance(item, Decision)]
        for name, held in names_held(series, decisions).items():
            # An answered decision keeps its name: no correction rewrites it.
            fixed = [isinstance(item, Decision) and item.standing == 'answered' for item in held]
            if len(held) > 1 and not all(fixed):
                detail = f'held by {" and ".join(f"`{item.code}`" for item in held)}'
                about = frozenset(item.id for item in held)
                problems.append(Problem(NAME_HELD_TWICE, name, detail, about))
        return State(
            prefix=self.folder.program,
            program=next((item for item in items if isinstance(item, Program)), None),
            series=tuple(sorted(series, key=lambda item: _code_order(item.code))),
            decisions=tuple(sorted(decisions, key=lambda item: _code_order(item.code))),
            terms=tuple(item for item in items if isinstance(item, Term)),
            voided=tuple(voided),
            unreadable=tuple(sorted(unreadable.values(), key=lambda item: item.file)),
            given=tuple(given),
            corrections=tuple(self.corrections.values()),
            changes=self._changes(built),
            problems=sorted(problems, key=lambda item: (_PROBLEM_ORDER[item.kind], item.where)),
        )

    def _newest_unplaced(self, out_of_place: set[str]) -> dict[str, str]:
        """The listed corrections that hold the newest fields of an entry in place, with its id."""
        last: dict[str, str] = {}
        for entry_id, kept in self.unplaced.items():
            in_place = not kept.voided and kept.entry.id not in out_of_place
            if entry_id in self.refused and in_place and entry_id > kept.since:
                last[kept.entry.id] = entry_id
        return {entry_id: corrected for corrected, entry_id in last.items()}

    def _leftovers(self, clock: datetime, given: list[str]) -> Iterator[Problem]:
        """The code files with no entry and the temporary files that no write still owns."""
        oldest = clock.timestamp() - IN_PROGRESS_SECONDS
        closed = any(file.problem and file.problem.kind == UNOPENED for file in self.left_out)
        for code in given:
            if self.folder.codes[code] < oldest:
                detail = 'no entry that could be read holds it'
                if closed:
                    detail += '; a file that cannot be opened may, so open that one first'
                yield Problem(CODE_WITHOUT_ENTRY, code, detail)
        for name, modified in self.folder.temporary.items():
            if modified < oldest:
                yield Problem(TEMPORARY_FILE, name, 'left behind by a write that did not finish')

    def _build(self, placed: list[_Kept], twice: set[str]) -> dict[str, Recorded]:
        """The item of each entry in place, and of each voided one, by id."""
        found: dict[str, Recorded] = {}
        about: dict[str, list[Any]] = {}
        whole = [*placed, *(kept for kept in self.kept.values() if kept.voided)]
        # Series and decisions come last: they hold the entries that name them.
        for kept in sorted(whole, key=lambda kept: kept.entry.kind in _CODE_LETTERS):
            entry, kind = kept.entry, kept.entry.kind
            fields: dict[str, Any] = {
                **kept.now,
                'id': entry.id,
                'by': entry.by,
                'written': entry.written,
                'happened_on': kept.happened_on,
                'corrected_by': tuple(version for version, _ in kept.versions[1:]),
            }
            if kind in ('state', 'answer'):
                target = self._target(kept.since, kept.now[_ABOUT[kind]])
                if kind == 'state':
                    item = StateEntry(**fields)
                else:
                    item = Answer(**fields, question=target.entry.id if target else None)
                if not kept.voided and target is not None:
                    about.setdefault(target.entry.id, []).append(item)
            elif kind == 'program':
                item = Program(**fields)
            else:
                code = fields['code']
                fields['code_held_twice'] = not kept.voided and code in twice
                if kind == 'series':
                    item = Series(**fields, states=tuple(about.get(entry.id, ())))
                elif kind == 'decision':
                    item = self._decision(kept, fields, about.get(entry.id, []))
                else:
                    item = Term(**fields)
            found[entry.id] = item
        return found

    def _decision(self, kept: _Kept, fields: dict[str, Any], answers: list[Answer]) -> Decision:
        standing = 'open'
        if answers:
            latest = answers[-1]
            standing = 'answered' if latest.outcome == 'chosen' else latest.outcome
            # A question the owner sent back is open again once its text was replaced.
            if standing == 'returned' and kept.since > latest.id:
                standing = 'open'
        cites = fields.get('cites')
        _, codes = _codes_named('decision', fields)
        blocks = {
            code: target.entry.id for code in codes if (target := self._target(kept.since, code))
        }
        fields |= {
            'terms': tuple(Word(**word) for word in fields['terms']),
            'options': tuple(Option(**option) for option in fields['options']),
            'recommendation': Recommendation(**fields['recommendation']),
            'cites': Citation(**cites) if cites else None,
            'blocks': tuple(blocks),
            'blocked': tuple(blocks.values()),
        }
        return Decision(**fields, answers=tuple(answers), standing=standing)

    def _changes(self, built: Mapping[str, Recorded]) -> tuple[Change, ...]:
        found = []
        for entry_id, item in built.items():
            kept = self.kept[entry_id]
            found.append(Change(item, *self._about(kept), voided=kept.voided))
        for correction in self.corrections.values():
            target = self.kept.get(correction.target or '')
            about = self._about(target) if target else (self.cleared.get(correction.id), None)
            found.append(Change(correction, *about))
        return tuple(sorted(found, key=lambda change: change.entry.id))

    def _about(self, kept: _Kept) -> tuple[str | None, str | None]:
        """The code and the name of what an entry is about."""
        kind, fields = kept.entry.kind, kept.now
        if kind == 'program':
            return self.folder.program, fields['name']
        if 'code' in fields:
            return fields['code'], fields['name']
        code = fields[_ABOUT[kind]]
        bound = self._tie(kept.since, code).kept
        return code, bound.now['name'] if bound else None


def fold_folder(folder: Folder, clock: datetime) -> State:
    """The state of a program from what one reading of its folder found.

    `clock` is an aware datetime; it only tells a write in progress from one that was left behind.
    """
    return _Fold(folder).state(clock)


def entries_named(folder: Folder, name: str) -> list[Entry]:
    """The entries in force that a correction written now would name with `name`."""
    return [kept.entry for kept in _Fold(folder).named(name)]


@dataclass(frozen=True)
class Named:
    """The fields of a new entry as its file will hold them, with the entries they name.

    A series or a decision that the input named by its id is named by its code in `fields`.
    `refers_to` has the id of the entry meant by each code that has one. `unclear` says of each code
    why no single entry is meant by it.
    """

    fields: dict[str, Any]
    refers_to: dict[str, str]
    unclear: list[str]


def name_entries(folder: Folder, kind: str, fields: Mapping[str, Any], since: str) -> Named:
    """Find the entries that a new entry of `kind` names; `since` is its id.

    `fields` are those of the input and may be malformed: what is no text is left as it is. A name
    that stands for nothing stays too, without an id: folding the program with the entry refuses it.
    """
    fold = _Fold(folder)
    found = Named(dict(fields), {}, [])

    def tell(name: str, code: str, kept: list[_Kept], unread: Iterable[str] = ()) -> str:
        """Note the one entry that `code` means, and return the code."""
        ids = {item.entry.id: f' ({item.now["name"]})' for item in kept}
        ids |= dict.fromkeys(sorted(unread), ' (its file cannot be read)')
        if len(ids) > 1:
            count = 'two' if len(ids) == 2 else len(ids)
            held = ', '.join(f'`{entry_id}`{named}' for entry_id, named in ids.items())
            found.unclear.append(f'{count} entries hold {_quoted(name)}: {held}')
        elif ids and found.refers_to.setdefault(code, *ids) not in ids:
            found.unclear.append(
                f'two series that hold {_quoted(code)} are named, and an entry takes only one '
                'of them until each has a code of its own'
            )
        return code

    def code_of(name: object, held_by: str, earlier: Mapping[str, _Tie]) -> object:
        if not isinstance(name, str):
            return name
        if name in earlier:
            meant = earlier[name]
            unread = [meant.line] if meant.line and not meant.kept else []
            return tell(name, name, [meant.kept] if meant.kept else [], unread)
        by_id = fold.kept.get(name)
        if by_id and not by_id.voided and by_id.entry.kind == held_by:
            return tell(name, by_id.entry.fields['code'], [by_id])
        holders = [kept for kept in fold._holders(name) if kept.entry.kind == held_by]
        return tell(name, name, holders, fold._unread(name, since))

    def with_codes(
        kind: str, fields: Mapping[str, Any], earlier: Mapping[str, _Tie]
    ) -> dict[str, Any]:
        told = dict(fields)
        if (about := _ABOUT.get(kind, '')) in fields:
            told[about] = code_of(fields[about], about, earlier)
        if kind == 'decision' and isinstance(blocks := fields.get('blocks'), list):
            told['blocks'] = [code_of(name, 'series', earlier) for name in blocks]
        return told

    found.fields.update(with_codes(kind, fields, {}))
    replaces, rewritten = fields.get('replaces'), fields.get('entry')
    if kind == 'correction' and isinstance(replaces, str):
        named = fold.named(replaces)
        # An id is stored as it is given, and so is the name of a file, which no entry holds.
        if replaces not in fold.kept:
            tell(replaces, replaces, named, fold._unread(replaces, since))
        if len(named) == 1 and isinstance(rewritten, dict):
            target = named[0]
            ties = fold.belongs[target.since]
            found.fields['entry'] = with_codes(target.entry.kind, rewritten, ties)
    return found


def options_answered(
    folder: Folder, answer: str, code: str, refers_to: Mapping[str, str], since: str
) -> dict[str, str]:
    """The texts, by label, of the options a corrected answer has to choose from.

    `answer` is the id of an answer in force, `code` the decision its new fields name, and `since`
    the id of the correction that gives them with `refers_to`, not written yet. They are the options
    the decision had when it was answered; empty when the state lacks it.
    """
    fold = _Fold(folder)
    kept = fold.kept[answer]
    fold._bind(since, 'answer', {'decision': code}, refers_to, fold.belongs[kept.since])
    asked = fold.asked(kept, code, since)
    return {option['label']: option['text'] for option in asked['options']} if asked else {}


def fold(folder: Path, clock: datetime) -> State:
    """Read a program's folder and return the program's state; nothing in the folder changes."""
    return fold_folder(read_folder(folder), clock)
