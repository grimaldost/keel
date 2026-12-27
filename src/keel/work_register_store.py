"""Where a work register is on a machine, its rules file, and the writes of an entry and a page.

No CLI and no printing. `resolve_root` finds the register's folder and `read_rules` reads its
optional `register.toml`; neither creates anything. The fields of `PageRules` and `DecisionRules`
are the one declaration of each rule: its key, its type and its default. `write_entry` checks one
entry and puts it in its program's folder. `refresh_page` writes a program's `STATUS.md`; the text
of the page comes from `keel.work_status`.
"""

import contextlib
import json
import os
import re
import secrets
import string
import time
import tomllib
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, fields, replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import MappingProxyType
from typing import Any

from keel.errors import format_error
from keel.work_register import (
    ANSWERED_REWRITTEN,
    CODE_HELD_TWICE,
    COMMON_FIELDS,
    IN_PROGRESS_SECONDS,
    KINDS,
    NAME_HELD_TWICE,
    NAMES_NOTHING,
    NO_PROGRAM,
    OTHER,
    PROBLEMS,
    SCHEMA,
    Entry,
    EntryFile,
    Folder,
    State,
    corrected_defects,
    entries_named,
    entry_defects,
    fold_folder,
    is_prefix,
    make_code,
    make_id,
    name_entries,
    names_held,
    options_answered,
    parse_code,
    read_folder,
    written_at,
)

ROOT_VARIABLE = 'KEEL_WORK_REGISTER'
MACHINE_SCHEMA = 'work-register-machine/v1'
RULES_SCHEMA = 'work-register-rules/v1'
RULES_FILE = 'register.toml'
PAGE_FILE = 'STATUS.md'

# How many times one run renders the page while the folder keeps changing under it.
MAX_RENDERS = 5

# Every fixed string of the page and of the legend, by key, in `str.format` syntax. A key that ends
# in `_one` is used for a count of 1 and its `_many` for any other count. `docs/work-register.md`
# has the same table.
DEFAULT_LABELS: Mapping[str, str] = MappingProxyType(
    {
        # The parts that several lines share
        'named': '{code} — {name}',
        'named_twice': '{code} — {name} (two entries hold this code; this is `{id}`)',
        'item': '{subject}: {text}',
        'separator': ', ',
        'with_note': '{text}: {note}',
        'without_note': '{text}.',
        # The title and the list under it
        'title': '{name} ({program})',
        'series_one': '{count} series: {states}',
        'series_many': '{count} series: {states}',
        'no_series': 'No series yet',
        'planned_one': '{count} planned',
        'planned_many': '{count} planned',
        'active_one': '{count} active',
        'active_many': '{count} active',
        'waiting_one': '{count} waiting',
        'waiting_many': '{count} waiting',
        'done_one': '{count} done',
        'done_many': '{count} done',
        'dropped_one': '{count} dropped',
        'dropped_many': '{count} dropped',
        'decisions_one': '{count} decision waits for you',
        'decisions_many': '{count} decisions wait for you',
        'blocking_one': ', {count} blocks work',
        'blocking_many': ', {count} block work',
        'returned_one': '; {count} was returned and is being rewritten',
        'returned_many': '; {count} were returned and are being rewritten',
        'problems_one': '{count} problem in the register, at the end of this page',
        'problems_many': '{count} problems in the register, at the end of this page',
        'newest': 'Newest entry {date}. This page shows only what sessions recorded.',
        'no_entry': 'No entry yet. This page shows only what sessions recorded.',
        'no_entry_used': 'No entry could be used; the problems say why.',
        'generated': 'Generated {date} {time}. Dates are at UTC{offset}.',
        # The headings
        'heading_about': 'What it is',
        'heading_now': 'Now',
        'heading_waiting': 'Waiting for you',
        'heading_also_open': 'Also open',
        'heading_returned': 'Returned by you, being rewritten',
        'heading_changed': 'Changed since {date}',
        'heading_next': 'Next and closed',
        'heading_problems': 'Problems',
        'heading_every_series': 'Every series',
        'heading_every_change': 'Every change',
        # What the program is
        'governed_by': 'Governed by {document}.',
        # A series
        'since_planned': 'Planned since {date} ({evidence})',
        'since_active': 'Active since {date} ({evidence})',
        'since_waiting': 'Waiting since {date} ({evidence})',
        'since_done': 'Done since {date} ({evidence})',
        'since_dropped': 'Dropped since {date} ({evidence})',
        'since_opened': 'Planned since {date}',
        'last_entry': 'Last entry {date} ({evidence})',
        'quiet': 'Gone quiet since {date}; no later entry names it.',
        'waits_on': 'Waits on {decision}.',
        'waits_on_returned': 'Waits on {decision}, returned by you and being rewritten.',
        # A decision
        'first_asked': 'First asked {date}.',
        'cited_as': 'First asked as {label} of {document}.',
        'blocks': 'Blocks {series}.',
        'stale_one': 'Asked more than {count} day ago.',
        'stale_many': 'Asked more than {count} days ago.',
        'example': 'Example: {text}',
        'words_used': 'Words used: {words}',
        'word': '{term} — {means}',
        'word_separator': '; ',
        'option': '({label}) {text}',
        'recommended': 'Recommended: ({label}).',
        'recommended_text': 'Recommended: ({label}) {text}',
        'recommended_none': 'No option is recommended.',
        'risk': 'Risk while it waits: {text}',
        'if_it_waits': 'If it waits: {text}',
        'asked': 'first asked {date}.',
        'asked_as': 'first asked {date}, as {label} of {document}.',
        'returned_on': 'returned {date}.',
        'how_to_answer': 'In full: `keel legend <code>`. To answer, give a session the code and '
        'the option; it records your words.',
        # What the owner decided
        'heading_decided': 'What you decided',
        'more_decided_one': '{count} more that you decided',
        'more_decided_many': '{count} more that you decided',
        'your_words_long': 'Your words are longer than fits here: `keel legend {code}`.',
        # The changes
        'change': '{date} · {subject}: {what}',
        'change_program': 'program opened.',
        'change_series': 'series opened.',
        'change_decision': 'asked.',
        'change_state': '{state} ({evidence}).',
        'state_planned': 'planned',
        'state_active': 'active',
        'state_waiting': 'waiting',
        'state_done': 'done',
        'state_dropped': 'dropped',
        'change_answered': 'answered, ({option}) {text}',
        'change_answered_other': 'answered, with none of the options: {text}',
        'change_answer_changed': 'answer changed to ({option}) {text}',
        'change_answer_changed_other': 'answer changed, to none of the options: {text}',
        'change_returned': 'returned by you.',
        'change_withdrawn': 'withdrawn.',
        'change_voided': 'voided.',
        'change_voided_entry': 'its entry of {date} was voided.',
        'change_corrected': 'corrected.',
        'change_corrected_entry': 'its entry of {date} was corrected.',
        'happened_on': 'It happened on {date}.',
        'change_voided_later': 'Voided later.',
        'unlisted_one': '{count} more change in these days',
        'unlisted_many': '{count} more changes in these days',
        'earlier_one': '{count} earlier change',
        'earlier_many': '{count} earlier changes',
        'other_changes': '{counts}: `{command}`.',
        # The closed series
        'closed': 'Done: {done}. Dropped: {dropped}. `{command}` lists them.',
        # The codes and the terms, each with how it stands; a series by the words of its state
        'heading_codes': 'Codes and terms',
        'code_open': 'open',
        'code_returned': 'returned by you, being rewritten',
        'code_answered': 'answered, ({option})',
        'code_answered_other': 'answered, with none of the options',
        'more_codes_one': '{count} more code or term',
        'more_codes_many': '{count} more codes and terms',
        # The problems, each kind by its key
        'problem': '`{where}`: {problem}. Repair: {repair}.',
        'held_by': 'Held by {ids}.',
        'name_repeated': 'The repeated one, when they record the same thing: {codes}.',
        'name_of_returned': 'Returned by you: {codes}; a new name there comes together with a new '
        'text.',
        **{f'problem_{kind.key}': text for text, kind in PROBLEMS.items()},
        **{f'repair_{kind.key}': kind.repair for kind in PROBLEMS.values()},
        # In the place of `repair_names_nothing`, which is for a correction: for a question that is
        # open or returned, for one that is answered or withdrawn, for an answer or a state, and for
        # a correction that holds the newest fields of one
        'repair_names_nothing_question': 'a `correction` with `entry`, whose `replaces` is the '
        'code of the question, gives it again with `blocks` put right',
        'repair_names_nothing_settled': 'what it names is put right, as listed for it or from a '
        'backup; this question and its answer stay',
        'repair_names_nothing_fact': 'a `correction` voids it; then the fact is recorded again, '
        'with the fields of its last `correction` when it has one',
        'repair_names_nothing_correction': 'a `correction` voids it; then what it corrected is '
        'corrected again, with the same fields and what they name put right',
        # In the place of `repair_name_held_twice`, for a series and a decision with one name
        'repair_name_held_twice_apart': 'a `correction` with `entry` gives one that is not an '
        'answered decision another name',
        # In the place of a repair that records something, while a file cannot be opened
        'repair_after_opening': 'the file that cannot be opened is put right first, and nothing is '
        'recorded for this until then',
        # The same, while a file is listed that a newer keel may have written
        'repair_after_newer_keel': 'the file that a newer keel may have written is put right '
        'first, and nothing is recorded for this until then',
        # And for the program itself: nothing can void that file before the program is open
        'repair_no_program_newer_keel': 'a newer keel, which may have written its first file; or '
        + PROBLEMS[NO_PROGRAM].repair,
        # The legend
        'with_ids': '{text} ({ids})',
        'stands': 'How it stands: {text}',
        'stands_open': 'open, first asked {date}.',
        'your_words': 'Your words: {words}',
        'your_words_at': 'Your words are in {place}.',
        'spec': 'Spec: {document}.',
        'defined_in': 'Defined in {document}.',
        'not_held': '{code}: the register does not hold this code.',
        'unreadable': '{code}: its entry cannot be read (`{file}`).',
        'given': '{code}: given out, and its entry cannot be read.',
        'given_in_files': 'It may be in a file that cannot be opened: {files}.',
        'given_in_progress': 'The write may be in progress.',
        'of_program': '{subject} (program {program})',
        'looked_for_one': 'Looked for the codes of {programs} and for {count} term. Other labels '
        'are not checked.',
        'looked_for_many': 'Looked for the codes of {programs} and for {count} terms. Other labels '
        'are not checked.',
        'looked_for_nothing': 'Looked for no code, because the register holds no program. Labels '
        'are not checked.',
        # What the commands print beside a page
        'program_line': '{program}: {series}; {decisions}',
        'problems_here_one': '; {count} problem in the register',
        'problems_here_many': '; {count} problems in the register',
        'nothing_running': 'Nothing running or waiting: {programs}.',
        'no_program': 'The register holds no program yet.',
        'reference': 'Page of {program}: {path} (any code in full: `keel legend <code>`)',
    }
)

# What `datetime.timezone` accepts: less than a day either way.
_UTC_OFFSET = re.compile(r'[+-](?:[01][0-9]|2[0-3]):[0-5][0-9]')


@dataclass(frozen=True)
class PageRules:
    stale_days: int = 30
    quiet_days: int = 7
    changed_window_days: int = 7
    changed_max_lines: int = 15
    full_decisions: int = 3
    decided_max_lines: int = 10
    words_max_chars: int = 200
    codes_max_lines: int = 40
    utc_offset: str = '+00:00'
    labels: Mapping[str, str] = field(default_factory=lambda: DEFAULT_LABELS)


@dataclass(frozen=True)
class DecisionRules:
    request_max_chars: int = 900


@dataclass(frozen=True)
class Rules:
    """The rules in force; each attribute is a table of the rules file."""

    page: PageRules = field(default_factory=PageRules)
    decision: DecisionRules = field(default_factory=DecisionRules)


class WorkRegisterError(Exception):
    """A location or a file keel cannot use; the message names the variable or the file."""


class WorkRegisterOffError(WorkRegisterError):
    """The register is switched off on this machine, which is a choice and not a defect."""


_FILE_WHY = 'a defective file is never treated as absent, or its settings would be lost unseen'


def _file_error(path: Path, defect: str, fix: str) -> WorkRegisterError:
    return WorkRegisterError(format_error(what=f'{path}: {defect}', why=_FILE_WHY, fix=fix))


def _home() -> Path:
    try:
        return Path.home()
    except RuntimeError as exc:
        raise WorkRegisterError(
            format_error(
                what='the home folder of this account is not known',
                why=f'the location of the work register is looked for under it ({exc})',
                fix=f'set {ROOT_VARIABLE} to the absolute path of the register',
            )
        ) from exc


def _absolute(text: str, source: str) -> Path:
    """`text` as an absolute path, a leading `~` being this account's home folder."""
    if '\0' in text:
        raise WorkRegisterError(
            format_error(
                what=f'{source}: the path holds a null character',
                why='no system can open such a path',
                fix='write the path without it',
            )
        )
    path = Path(text)
    if path.parts[:1] == ('~',):
        path = _home().joinpath(*path.parts[1:])
    if not path.is_absolute():
        raise WorkRegisterError(
            format_error(
                what=f'{source}: `{text}` is not an absolute path',
                why='sessions in two folders would read a relative path as two registers',
                fix='write the whole path, or start it with `~/` for the home folder',
            )
        )
    return path


def _base_folder(variable: str, *default: str) -> Path:
    """The folder an XDG variable names, or `default` under the home folder when it is unset."""
    value = os.environ.get(variable, '').strip()
    return _absolute(value, variable) if value else _home().joinpath(*default)


def _load(path: Path, schema: str, known: tuple[str, ...]) -> dict[str, Any] | None:
    """The keys of one TOML file, its schema and their names checked; None when it is absent."""
    try:
        data = tomllib.loads(path.read_bytes().decode('utf-8-sig'))
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as exc:
        raise _file_error(path, f'the file cannot be read ({exc})', 'make it readable') from exc
    except UnicodeDecodeError as exc:
        raise _file_error(path, f'the file is not UTF-8 ({exc})', 'save it as UTF-8') from exc
    except (ValueError, RecursionError) as exc:
        # TOMLDecodeError is a ValueError; the parser lets a number too long for `int` and nesting
        # too deep for the interpreter out as they are.
        raise _file_error(path, f'the file is not valid TOML ({exc})', 'fix the TOML') from exc

    found = data.pop('schema', None)
    if found != schema:
        # Only a string is quoted: a long number or a deep table may have no text form.
        if found is None:
            defect = 'missing `schema`'
        elif isinstance(found, str):
            defect = f'unknown schema `{found}`'
        else:
            defect = '`schema` must be a string'
        raise _file_error(path, defect, f'write schema = "{schema}"')
    _check_keys(path, '', data, known)
    return data


def _check_keys(path: Path, prefix: str, data: Mapping[str, Any], known: tuple[str, ...]) -> None:
    for key in data:
        if key not in known:
            taken = f'the keys here are {", ".join(known)}' if known else 'no key is taken here'
            raise _file_error(
                path, f'unknown key `{prefix}{key}`', f'remove or correct `{key}`; {taken}'
            )


def _machine_root() -> Path | None:
    """The root the per-machine file names, or None when there is no such file."""
    path = _base_folder('XDG_CONFIG_HOME', '.config') / 'keel' / 'work-register.toml'
    data = _load(path, MACHINE_SCHEMA, ('root',))
    if data is None:
        return None
    root = data.get('root')
    if not isinstance(root, str):
        defect = 'missing `root`' if root is None else '`root` must be a string'
        raise _file_error(path, defect, 'write `root` as the absolute path of the register')
    return _absolute(root, f'{path}: `root`')


def resolve_root() -> Path:
    """The register's root: the environment variable, else the per-machine file, else the default.

    The folder may not exist. Raises WorkRegisterOffError when the variable is `off`, and
    WorkRegisterError naming the variable or the file when the one that decides cannot be used.
    """
    value = os.environ.get(ROOT_VARIABLE, '').strip()
    if value.lower() == 'off':
        raise WorkRegisterOffError(
            format_error(
                what=f'the work register is off on this machine ({ROOT_VARIABLE} is `off`)',
                why='that value turns the register commands off, whatever any file says',
                fix=f'unset {ROOT_VARIABLE}, or set it to the absolute path of the register',
            )
        )
    if value:
        return _absolute(value, ROOT_VARIABLE)
    root = _machine_root()
    if root is not None:
        return root
    return _base_folder('XDG_DATA_HOME', '.local', 'share') / 'keel' / 'work-register'


def _placeholders(text: str) -> set[tuple[str, str | None, str | None]]:
    """The placeholders of a label, each with its format and conversion; ValueError when broken."""
    return {
        (name, spec, conversion)
        for _, name, spec, conversion in string.Formatter().parse(text)
        if name is not None
    }


def _labels(path: Path, key: str, value: Any) -> Mapping[str, str]:
    """The labels in force: the default ones, with those the file sets in their place."""
    if not isinstance(value, dict):
        raise _file_error(path, f'`{key}` must be a table of strings', f'write it as [{key}]')
    _check_keys(path, f'{key}.', value, tuple(DEFAULT_LABELS))
    for name, text in value.items():
        if not isinstance(text, str):
            raise _file_error(
                path, f'`{key}.{name}` must be a string', f'write `{name}` as a TOML string'
            )
        if text and text.splitlines() != [text]:
            raise _file_error(
                path,
                f'`{key}.{name}` holds a line break',
                'write it on one line: the page gives each label a place inside a line',
            )
        default = DEFAULT_LABELS[name]
        known = _placeholders(default)
        # A label for a count of 1 may say it in words.
        may_go = {('count', '', None)} if name.endswith('_one') else set()
        try:
            fits = known - may_go <= _placeholders(text) <= known
        except ValueError:
            fits = False
        if not fits:
            spare = '; `{count}` may be left out' if may_go else ''
            raise _file_error(
                path,
                f'`{key}.{name}` does not have the placeholders of its default, or has a brace '
                'alone',
                f'use every placeholder of the default, `{default}`, and no other{spare}; write '
                'any other brace twice',
            )
    return MappingProxyType({**DEFAULT_LABELS, **value})


def _utc_offset(path: Path, key: str, value: Any) -> str:
    if not isinstance(value, str) or not _UTC_OFFSET.fullmatch(value):
        raise _file_error(
            path,
            f'`{key}` must be an offset from UTC such as "-03:00"',
            f'write `{key}` as a sign, hours from 00 to 23, a colon and minutes from 00 to 59',
        )
    return value


def _count(path: Path, key: str, value: Any) -> int:
    # A TOML boolean is a Python int, and is not a number here.
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise _file_error(
            path, f'`{key}` must be a whole number, 0 or more', f'write `{key}` as one, such as 7'
        )
    return value


# How the rules that are not counts are read, by dotted key; every other rule is a count.
_READERS: Mapping[str, Callable[[Path, str, Any], Any]] = {
    'page.utc_offset': _utc_offset,
    'page.labels': _labels,
}


def _table(
    path: Path, name: str, data: Mapping[str, Any], rules: type[PageRules | DecisionRules]
) -> dict[str, Any]:
    """The values one table of the file sets, by the field of `rules` each belongs to."""
    table = data.get(name, {})
    if not isinstance(table, dict):
        raise _file_error(path, f'`{name}` must be a table', f'write it as [{name}]')
    _check_keys(path, f'{name}.', table, tuple(rule.name for rule in fields(rules)))
    values: dict[str, Any] = {}
    for key, value in table.items():
        dotted = f'{name}.{key}'
        values[key] = _READERS.get(dotted, _count)(path, dotted, value)
    return values


def read_rules(root: Path) -> Rules:
    """The rules of the register at `root`; the defaults where its file, or a key, is absent.

    Raises WorkRegisterError naming the file, and the key when one is at fault.
    """
    path = root / RULES_FILE
    data = _load(path, RULES_SCHEMA, tuple(table.name for table in fields(Rules)))
    if data is None:
        return Rules()
    return Rules(
        page=PageRules(**_table(path, 'page', data, PageRules)),
        decision=DecisionRules(**_table(path, 'decision', data, DecisionRules)),
    )


# The write of one entry
#
# Several processes may write to one program at once and there is no lock. The exclusive create of
# a code's file is what gives a code to one writer, and one replace is what makes an entry appear.

# How long a move or a removal is tried again while another program holds the file.
HELD_SECONDS = 2.0
_HELD_PAUSE = 0.05


class EntryRefusedError(WorkRegisterError):
    """An entry that may not be written: it breaks the format or a rule, or adds a problem."""


class ProgramNotOpenError(WorkRegisterError):
    """The program has no `program` entry that can be read, so it takes no other entry."""


@dataclass(frozen=True)
class Written:
    """An entry in place, with what the run that wrote it had read.

    `entry` is the object its file holds. `folder` is the one reading of the program's folder, with
    this entry in it: pass its `files` to `read_folder` as `known`, and no file is opened twice.
    """

    id: str
    code: str | None
    path: Path
    entry: Mapping[str, Any]
    root: Path
    folder: Folder
    rules: Rules

    @property
    def option_text(self) -> str | None:
        """The text of the option of a chosen answer, also of one a correction puts in place."""
        return self.entry.get('entry', self.entry).get('option_text')


def write_entry(
    root: Path,
    program: str,
    kind: str,
    fields: Mapping[str, Any],
    *,
    by: str | None = None,
    clock: datetime,
) -> Written:
    """Check one entry against the format, the rules and its program, and write it.

    `fields` are those of the kind, and may hold `by` and `happened_on`; the argument `by` wins.
    Raises EntryRefusedError when the entry may not be written, and WorkRegisterError when the
    register cannot take one; no entry was written in either case.
    """
    if kind not in KINDS:
        raise WorkRegisterError(
            format_error(
                what=f'`{kind}` is not a kind of entry',
                why='the format of the work register has a closed list of kinds',
                fix=f'use one of {", ".join(KINDS)}',
            )
        )
    # What a correction without `entry` voids. It may be a file nothing can be read from.
    voids = fields.get('replaces') if kind == 'correction' and 'entry' not in fields else None
    rules = read_rules(root)
    folder, state = _open_program(root, program, kind, voids, clock)
    coded = _is_given('code', KINDS[kind])
    number = _next_number(program, kind, _codes_seen(folder)) if coded else None
    entry = _whole_entry(
        {
            'schema': SCHEMA,
            'id': make_id(kind, _time_after(folder, state, voids, clock), secrets.token_hex(4)),
            'kind': kind,
            'program': program,
            # Another writer may take this code first: the one given is known once it is taken.
            **({'code': make_code(program, kind, number)} if number else {}),
        },
        fields if by is None else {**fields, 'by': by},
        state,
        folder,
    )
    _check_rules(rules, state, folder, entry, clock)
    _check_fold(folder, state, entry, clock)
    path = _put_in_place(root / program, entry, _codes_seen(folder) if coded else None)

    folder = folder.with_entry(path.name, _encoded(entry))
    code = entry.get('code')
    if coded and code:
        folder = replace(folder, codes={**folder.codes, code: clock.timestamp()})
    return Written(entry['id'], code, path, entry, root, folder, rules)


def _is_given(name: str, table: Mapping[str, Any]) -> bool:
    return name in table and table[name].given


def _open_program(
    root: Path, program: str, kind: str, voids: object, clock: datetime
) -> tuple[Folder, State]:
    """The program's folder and its state, once it is known that it can take an entry of `kind`."""
    opening = kind == 'program'
    if not is_prefix(program):
        shape = 'a prefix is a capital letter, then one to seven capital letters or digits'
        if opening:
            raise EntryRefusedError(
                format_error(
                    what=f'`{program}` cannot be the prefix of a program',
                    why=f'{shape}, and the names Windows keeps for devices are not taken: the '
                    'prefix names a folder that every system has to read',
                    fix='choose another prefix, such as PARSE',
                )
            )
        raise WorkRegisterError(
            format_error(
                what=f'no program `{program}` is open',
                why=shape,
                fix='name the program by its prefix, the name of its folder in the register',
            )
        )
    if not opening and not root.is_dir():
        raise WorkRegisterError(
            format_error(
                what=f'there is no work register at {root}',
                why='only the first `program` entry creates a register',
                fix=f'record the program first (`keel record {program} program --from FILE`), or '
                f'point {ROOT_VARIABLE} or the per-machine file at the register',
            )
        )
    try:
        folder = read_folder(root / program, patience=HELD_SECONDS)
    except OSError as exc:
        raise WorkRegisterError(
            format_error(
                what=f'the folder of the program cannot be read: {root / program}',
                why=f'an entry is checked against what the program holds ({exc})',
                fix='make the folder readable and writable by this account',
            )
        ) from exc
    state = fold_folder(folder, clock)
    # One that a correction voided is out of the program whatever it holds.
    unread = [
        file.name
        for file in folder.files
        if file.name in folder.unopened and file.problem in state.problems
    ]
    named = voids if isinstance(voids, str) and f'{voids}.json' in unread else ''
    of_correction = '-correction-' in named
    of_program = state.program is None and any('-program-' in name for name in unread)
    if unread and (not named or of_correction or of_program):
        why = 'an entry is checked against all the others, and what these hold is not known'
        if of_correction:
            why = (
                'a correction in force is not voided by another, so this one would take effect '
                'again once its file opens'
            )
        elif of_program:
            why = 'the `program` entry has to be read before anything else is recorded'
        raise WorkRegisterError(
            format_error(
                what=f'no entry was written: {", ".join(unread)} in '
                f'{root / program / "entries"} cannot be opened',
                why=why,
                fix='close the program that holds the file or make it readable by this account, '
                'and run the command again',
            )
        )
    if opening and state.program is not None:
        raise EntryRefusedError(
            format_error(
                what=f'the program {program} is already open: {state.program.name}',
                why='a program has one `program` entry',
                fix='use another prefix for another program; to change this one, record a '
                f'`correction` that replaces `{state.program.id}`',
            )
        )
    if not opening and state.program is None:
        raise ProgramNotOpenError(
            format_error(
                what=f'the program {program} is not open in {root}',
                why='its folder holds no `program` entry that can be read, and nothing else is '
                'recorded before one',
                fix=f'check the prefix, or run `keel record {program} program --from FILE` first',
            )
        )
    return folder, state


# What an entry may hold


def _refused(kind: str, defects: Iterable[str], fix: str) -> EntryRefusedError:
    return EntryRefusedError(
        format_error(
            what=f'the `{kind}` entry is refused, and nothing was written: {"; ".join(defects)}',
            why='an entry is never edited once it is written, so a defect is stopped before',
            fix=fix,
        )
    )


def _whole_entry(
    head: Mapping[str, Any], given: Mapping[str, Any], state: State, folder: Folder
) -> dict[str, Any]:
    """The entry as its file will hold it, once it is known to keep to the format."""
    kind = head['kind']
    known = {**COMMON_FIELDS, **KINDS[kind]}
    defects = [
        f'`{name}` is a field the command gives, and the input may not hold it'
        for name in given
        if _is_given(name, known)
    ]
    named = name_entries(folder, kind, given, head['id'])
    given, refers_to = named.fields, named.refers_to
    # The fields come in the format's order; the unknown ones stay, to be named as defects.
    taken = {name: given[name] for name in (*known, *given) if name in given}
    entry = {**head, **{name: taken[name] for name in taken if not _is_given(name, known)}}
    if kind == 'answer':
        meant = refers_to.get(str(entry.get('decision')))
        asked = next((item for item in state.decisions if item.id == meant), None)
        options = {item.label: item.text for item in asked.options} if asked else {}
        entry |= _option_text(options, entry)
    rewritten = entry.get('entry')
    if kind == 'correction' and isinstance(rewritten, dict):
        target = _target(folder, entry.get('replaces'))
        if target is None:
            defects.append('`entry` rewrites nothing: `replaces` names no entry that has fields')
        else:
            if target.kind == 'answer':
                if 'option_text' in rewritten:
                    defects.append('`entry.option_text` is a field the command gives')
                code = rewritten.get('decision')
                options = (
                    options_answered(folder, target.id, code, refers_to, entry['id'])
                    if isinstance(code, str)
                    else {}
                )
                rewritten = {**rewritten, **_option_text(options, rewritten)}
                entry['entry'] = rewritten
            found = corrected_defects(target.kind, rewritten)
            defects += [f'in `entry`: {defect}' for defect in found]
    if refers_to:
        entry['refers_to'] = refers_to
    defects += entry_defects(entry)
    if named.unclear and not defects:
        raise _refused(kind, named.unclear, 'name the one that is meant by its id')
    if defects:
        fix = (
            f'correct the input; docs/work-register.md lists the fields of a `{kind}` entry, and '
            '`by` may come from `--by`'
        )
        raise _refused(kind, defects, fix)
    return entry


def _option_text(options: Mapping[str, str], answer: Mapping[str, Any]) -> dict[str, str]:
    """The `option_text` of an answer, for a chosen one: the text `options` gives to its label.

    An option that is missing, or that the decision lacks, gets a `?`, so that no defect asks the
    session for this field. Such an answer is never written: the format refuses the first, and
    folding the program with the answer refuses the second.
    """
    option = answer.get('option')
    if answer.get('outcome') != 'chosen' or option == OTHER:
        return {}
    return {'option_text': next((text for label, text in options.items() if label == option), '?')}


def _target(folder: Folder, replaces: object) -> Entry | None:
    """The entry whose fields a correction may replace; the fold refuses a name two entries hold."""
    found = entries_named(folder, replaces) if isinstance(replaces, str) else []
    return found[0] if found else None


def _check_rules(
    rules: Rules, state: State, folder: Folder, entry: Mapping[str, Any], clock: datetime
) -> None:
    """Refuse what the reader would take and a writer may not write."""
    kind, values, own = entry['kind'], entry, entry['id']
    today = clock.astimezone(UTC).date()
    for where, dated in (('', entry), ('in `entry`: ', entry.get('entry', {}))):
        day = dated.get('happened_on')
        # One day more than the clock's: it may be the next day already where the session is.
        if day is not None and (date.fromisoformat(day) - today).days > 1:
            defect = f'{where}`happened_on` is {day}, over one day after today, {today} in UTC'
            fix = 'write the day the fact happened'
            if not where:
                fix += ', or leave `happened_on` out when that is today'
            raise _refused(kind, [defect], fix)
    if 'entry' in entry:
        target = _target(folder, entry['replaces'])
        if target is not None:
            kind, values, own = target.kind, entry['entry'], target.id
        for item in state.decisions:
            if item.id == own and item.standing == 'withdrawn':
                defect = f'{item.code} was withdrawn, and a withdrawn question is not rewritten'
                fix = 'record a new `decision` for a new question; the name of this one is free'
                raise _refused(entry['kind'], [defect], fix)
    if kind == 'decision':
        length, most = _request_chars(values), rules.decision.request_max_chars
        if length > most:
            defect = f'the text of the decision has {length} characters and takes at most {most}'
            fix = (
                'shorten its context, example, terms, options, reason, risk or `if_it_waits`; the '
                f'limit is `decision.request_max_chars` in {RULES_FILE}'
            )
            raise _refused(kind, [defect], fix)
    if kind in ('series', 'decision'):
        # A correction that keeps the name its entry has brings no new clash.
        mine = {item.name for item in (*state.series, *state.decisions) if item.id == own}
        for item in names_held(state.series, state.decisions).get(values['name'], ()):
            if item.id != own and values['name'] not in mine:
                defect = f'`{item.name}` is already the name of {item.code}'
                fix = f'choose another name, or record what is new about {item.code} itself'
                raise _refused(kind, [defect], fix)
    if kind == 'term' and (parse_code(values['code']) or values['code'] == entry['program']):
        defect = f'`{values["code"]}` is a code of the register, or has the shape of one'
        fix = (
            'use the label as its document writes it; the program, a series or a decision needs no '
            '`term`'
        )
        raise _refused(kind, [defect], fix)
    if kind == 'state' and 'note' not in values:
        meant = entry.get('refers_to', {}).get(values['series'])
        series = next((item for item in state.series if item.id == meant), None)
        if series is not None:
            before = [item.state for item in series.states if item.id < own]
            if values['state'] == (before[-1] if before else 'planned'):
                defect = f'{series.code} is already `{values["state"]}`, and there is no `note`'
                fix = 'add a `note` of what was finished and what is being done, or correct `state`'
                raise _refused(kind, [defect], fix)


def _request_chars(decision: Mapping[str, Any]) -> int:
    """The characters the owner has to read before he can answer a decision."""
    texts = [decision[name] for name in ('context', 'example', 'if_it_waits')]
    texts += [decision.get('risk', ''), decision['recommendation']['reason']]
    for item in (*decision['terms'], *decision['options']):
        texts += item.values()
    return sum(len(text) for text in texts)


# How a new entry is put right when the program would have a new problem with it.
_FOLD_FIXES: Mapping[str, str] = MappingProxyType(
    {
        NAMES_NOTHING: 'name a code, an id or an option the program has now',
        ANSWERED_REWRITTEN: 'record a new `decision` for a new question; what was answered stays',
        CODE_HELD_TWICE: 'the label has a `term` entry; record a `correction` of it to change it',
        NO_PROGRAM: 'to change the program, give the `correction` an `entry` with all its fields',
    }
)


def _check_fold(folder: Folder, state: State, entry: Mapping[str, Any], clock: datetime) -> None:
    """Refuse an entry that would add a problem to the program, or make one it has larger.

    A name held twice refuses none. An entry that writes a name in use was refused before; one that
    brings a name back in another way, as an answer to a withdrawn question does, weighs more.
    """
    name = f'{entry["id"]}.json'
    after = fold_folder(folder.with_entry(name, _encoded(entry)), clock)
    # The words of a problem may change with an entry that leaves it there or makes it smaller.
    known = {(problem.kind, problem.where): problem.about for problem in state.problems}
    added = [
        item
        for item in after.problems
        if item.kind != NAME_HELD_TWICE
        and ((item.kind, item.where) not in known or item.about - known[item.kind, item.where])
    ]
    if not added:
        return
    own = [item for item in added if item.where.endswith(name)]
    defects = [item.detail for item in own]
    defects += [
        f'{item.where} would be a problem: {item.detail}' for item in added if item not in own
    ]
    named = next((item for item in state.corrections if item.id == entry.get('replaces')), None)
    asked = entry.get('entry', {}).get('decision')
    if named:
        fix = 'record the fact again, as a new entry'
        if named.rewrites:
            fix = f'name `{named.target}` in `replaces`'
    elif not own and added[0].kind == NAMES_NOTHING:
        settled = {
            f'entries/{item.ids[-1]}.json'
            for item in state.decisions
            if item.standing in ('answered', 'withdrawn')
        }
        if any(item.where in settled for item in added):
            fix = (
                'record a new `decision`; this one names a series that was voided, so it does not '
                'wait for an answer again'
            )
        else:
            fix = (
                'when this one repeats another, take it back instead: a decision by an `answer` '
                'with `withdrawn`, a series by a `state` with `dropped`; to void it, record a '
                '`correction` of each entry listed above first, since it names this one'
            )
            if any('-correction-' in item.where for item in added):
                fix += (
                    '; for the file of a `correction`, a `correction` of the question it rewrote, '
                    'by its code'
                )
    elif added[0].kind == NAMES_NOTHING and asked and asked not in added[0].about:
        # The question is there, so it is the option that it lacks.
        fix = 'name an option that question has now'
        meant = entry.get('refers_to', {}).get(asked)
        if _was_with(folder, state, entry['replaces'], asked, meant):
            fix = 'name an option the question had when it was answered'
    else:
        fix = _FOLD_FIXES.get(added[0].kind, 'correct what is listed above')
    raise _refused(entry['kind'], defects, fix)


def _was_with(folder: Folder, state: State, answer: str, code: str, meant: str | None) -> bool:
    """Whether an answer in force was with a decision in any of the fields it has had.

    `code` is the decision's, and `meant` its id: a file that gives the code another id named
    another decision.
    """
    given = {answer, *(item.id for item in state.corrections if item.target == answer)}
    entries = [file.entry for file in folder.files if file.entry and file.entry.id in given]
    return any(
        item.fields.get('entry', item.fields).get('decision') == code
        and item.refers_to.get(code, meant) == meant
        for item in entries
    )


# Codes, the time of an id, and the files


def _next_number(program: str, kind: str, codes: Iterable[str]) -> int:
    parsed = (parse_code(code) for code in codes)
    return 1 + max(
        (found[2] for found in parsed if found and found[:2] == (program, kind)), default=0
    )


def _codes_seen(folder: Folder) -> set[str]:
    """Every code one reading found, in `codes/` and in the entries.

    The codes an entry only names count too: were both files of a code lost, giving it again would
    make one code stand for two things in what was said of them.
    """
    found = {*folder.codes, *(file.code for file in folder.files if file.code)}
    for file in folder.files:
        values = file.entry.fields if file.entry else {}
        named = [values.get(name) for name in ('code', 'series', 'decision', 'replaces')]
        found.update(code for code in (*named, *values.get('blocks', ())) if code)
        # Those named inside the `entry` of a correction are among these.
        found.update(file.entry.refers_to if file.entry else ())
    return found


def take_code(folder: Path, kind: str, known: Iterable[str]) -> str:
    """Take the next code of a program's `kind` by creating its file, and return it.

    `folder` is the program's, and `known` holds the codes read elsewhere. The exclusive create
    decides alone: a code another writer took since the listing is passed over.
    """
    codes = folder / 'codes'
    codes.mkdir(parents=True, exist_ok=True)
    seen = (*known, *(path.name for path in codes.iterdir()))
    number = _next_number(folder.name, kind, seen)
    while True:
        code = make_code(folder.name, kind, number)
        try:
            (codes / code).open('xb').close()
        except FileExistsError:
            number += 1
        else:
            return code


# An entry later than this leaves no time for the next one.
_LAST_TIME = datetime.max.replace(tzinfo=UTC) - timedelta(milliseconds=1)


def _time_after(folder: Folder, state: State, voids: object, clock: datetime) -> datetime:
    """The clock, or one millisecond after the newest entry when the clock is behind it.

    A file that was left out counts by its name, for it may be read one day, and then the
    correction that voids it has to come after it. It counts no more once it is voided, or for that
    correction when nothing can come after it.
    """
    times: dict[datetime, str] = {}
    for file in folder.files:
        stem = file.name.removesuffix('.json')
        written = written_at(stem)
        if written is None or (file.problem and file.problem not in state.problems):
            continue
        if not (file.problem and stem == voids and written > _LAST_TIME):
            times[written] = file.name
    if not times:
        return clock
    newest = max(times)
    try:
        return max(clock, newest + timedelta(milliseconds=1))
    except OverflowError as exc:
        raise WorkRegisterError(
            format_error(
                what=f'no entry was written: {times[newest]} in {folder.program} holds the last '
                'time there is',
                why='a new entry sorts after every other one, and nothing sorts after that file',
                fix='when the file is listed as a problem, record a `correction` whose `replaces` '
                'is its name without `.json`; otherwise the operator takes it out of the folder',
            )
        ) from exc


def _encoded(entry: Mapping[str, Any]) -> bytes:
    return (json.dumps(entry, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def _put_in_place(folder: Path, entry: dict[str, Any], codes: Iterable[str] | None) -> Path:
    """Write the entry's file and return its path; what this run created goes when a step fails.

    `codes` are those already read, for a kind that takes one: the code taken is put in `entry`.
    """
    entries = folder / 'entries'
    code_file: Path | None = None
    path = entries / f'{entry["id"]}.json'
    temporary = entries / f'.{entry["id"]}.tmp'
    folders: list[Path] = []
    made: list[Path] = []

    def move() -> None:
        # Judged at each try: a machine that slept may wake up between two of them.
        if code_file and time.time() - code_file.stat().st_mtime >= IN_PROGRESS_SECONDS:
            raise _StalledError(
                f'the write took over {IN_PROGRESS_SECONDS} seconds, after which its code is '
                'listed as left behind and another session may have voided it'
            )
        os.replace(temporary, path)

    try:
        _make_folders(entries, folders)
        if codes is not None:
            entry['code'] = take_code(folder, entry['kind'], codes)
            code_file = folder / 'codes' / entry['code']
            made.append(code_file)
        with temporary.open('xb') as handle:
            made.append(temporary)
            handle.write(_encoded(entry))
            handle.flush()
            os.fsync(handle.fileno())
        _insist(move)
    except (OSError, _StalledError) as exc:
        stalled = isinstance(exc, _StalledError)
        if stalled and code_file:
            # Another session may have voided it, and that correction would then name nothing.
            made.remove(code_file)
        left = [str(item) for item in reversed(made) if not _removed(item)]
        for made_folder in reversed(folders):
            # One that holds something by now belongs to another writer too.
            with contextlib.suppress(OSError):
                made_folder.rmdir()
        kept = f'; {" and ".join(left)} could not be removed' if left else ''
        fix = 'check that this account can write there and that no program holds the files'
        if stalled:
            fix = (
                f'`{entry["code"]}` stays taken: record a `correction` whose `replaces` is '
                f'`{entry["code"]}`, unless another session did'
            )
        if left:
            fix += '; what was left is listed as a problem after a minute, with its repair'
        raise WorkRegisterError(
            format_error(
                what=f'no entry was written in {folder}{kept}',
                why=f'the file could not be put in place ({exc})',
                fix=f'{fix}; then run the command again',
            )
        ) from exc
    return path


class _StalledError(Exception):
    """A write that took so long that its code may no longer be its own."""


def _make_folders(folder: Path, made: list[Path]) -> None:
    """Create `folder` and the ones above it that are missing, adding to `made` those it created."""
    missing = [folder]
    for above in folder.parents:
        if above.exists():
            break
        missing.append(above)
    for item in reversed(missing):
        try:
            item.mkdir()
        except FileExistsError:
            continue
        made.append(item)


def _insist(act: Callable[[], object]) -> None:
    """Do `act`, and again for up to two seconds: Windows refuses it while a file is held open."""
    deadline = time.monotonic() + HELD_SECONDS
    while True:
        try:
            act()
            return
        except OSError:
            if time.monotonic() >= deadline:
                raise
        time.sleep(_HELD_PAUSE)


def _removed(path: Path) -> bool:
    try:
        _insist(lambda: path.unlink(missing_ok=True))
    except OSError:
        return False
    return True


# The write of a program's page


@dataclass(frozen=True)
class Refresh:
    """The last render of a page, with the state it shows.

    `failure` says why `STATUS.md` may be behind the register; it is None when the file holds what
    the folder held after the last write.
    """

    text: str
    state: State
    failure: str | None = None


def refresh_page(
    folder: Path,
    render: Callable[[State], str],
    clock: datetime,
    known: Iterable[EntryFile] = (),
) -> Refresh:
    """Render a program's page into its folder until the page holds what the folder holds.

    The folder is listed again after each write, and the page rendered again when a file came or
    went, or when an entry could not be opened: another writer may have been moving it into place.
    One that two renders running could not open is a problem the page lists, and no change. Pass
    the `files` of a reading the caller made as `known`, and none of them is opened again.

    A page that could not be written is a `failure` of the result. OSError when the program's
    folder cannot be listed.
    """
    page, temporary = folder / PAGE_FILE, folder / f'.{secrets.token_hex(4)}'
    found = read_folder(folder, known)
    unopened_before: frozenset[str] = frozenset()
    renders = 0

    def draw() -> Refresh:
        state = fold_folder(found, clock)
        return Refresh(render(state), state)

    def put(text: str) -> OSError | None:
        try:
            temporary.write_bytes(text.encode('utf-8', 'replace'))
            os.replace(temporary, page)
        except OSError as exc:
            return exc
        return None

    try:
        while True:
            renders += 1
            drawn = draw()
            deadline = time.monotonic() + HELD_SECONDS
            # Not `_insist`: each try takes in what was written while the page was held.
            while refused := put(drawn.text):
                if time.monotonic() >= deadline:
                    reason = f'{PAGE_FILE} cannot be replaced: {refused.strerror or refused}'
                    return replace(drawn, failure=reason)
                time.sleep(_HELD_PAUSE)
                found = read_folder(folder, found.files)
                drawn = draw()
            after = read_folder(folder, found.files)
            unchanged = after.listing == found.listing and after.unopened == found.unopened
            if unchanged and found.unopened <= unopened_before:
                return drawn
            if renders == MAX_RENDERS:
                reason = f'the folder changed during each of {MAX_RENDERS} renders'
                return replace(drawn, failure=reason)
            unopened_before, found = found.unopened, after
    finally:
        _removed(temporary)
