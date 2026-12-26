"""Where a work register is on a machine, and the rules file at its root.

No CLI and no printing. `resolve_root` finds the register's folder and `read_rules` reads its
optional `register.toml`; neither creates anything. The fields of `PageRules` and `DecisionRules`
are the one declaration of each rule: its key, its type and its default.
"""

import os
import re
import string
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, fields
from pathlib import Path
from types import MappingProxyType
from typing import Any

from keel.errors import format_error

ROOT_VARIABLE = 'KEEL_WORK_REGISTER'
MACHINE_SCHEMA = 'work-register-machine/v1'
RULES_SCHEMA = 'work-register-rules/v1'
RULES_FILE = 'register.toml'

# Every fixed string of the page and of the legend, by key, in `str.format` syntax.
DEFAULT_LABELS: Mapping[str, str] = MappingProxyType({})

# What `datetime.timezone` accepts: less than a day either way.
_UTC_OFFSET = re.compile(r'[+-](?:[01][0-9]|2[0-3]):[0-5][0-9]')


@dataclass(frozen=True)
class PageRules:
    stale_days: int = 30
    quiet_days: int = 7
    changed_window_days: int = 7
    changed_max_lines: int = 15
    full_decisions: int = 3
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
    except FileNotFoundError:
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
        default = DEFAULT_LABELS[name]
        try:
            fits = _placeholders(text) <= _placeholders(default)
        except ValueError:
            fits = False
        if not fits:
            raise _file_error(
                path,
                f'`{key}.{name}` has a placeholder its default does not have, or a brace alone',
                f'use only the placeholders of the default, `{default}`, and double other braces',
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
