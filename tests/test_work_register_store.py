"""Where a work register is on a machine, and the rules file at its root.

The store is called through two names: `resolve_root()`, which reads the environment and the
per-machine file and returns the root as a `Path`, and `read_rules(root)`, which returns the rules
in force, reachable by their dotted keys (`_rule` below says how). Both refuse by raising an error
whose message is a `keel.errors.format_error` text. The module is imported inside each test, so a
missing module fails tests by name and never the collection.
"""

import importlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCUMENT = ROOT / 'docs' / 'work-register.md'

VARIABLE = 'KEEL_WORK_REGISTER'
MACHINE_SCHEMA = 'work-register-machine/v1'
RULES_SCHEMA = 'work-register-rules/v1'

# Every rule but `page.labels`, whose default is a table of English strings and not one value.
DEFAULTS: dict[str, int | str] = {
    'page.stale_days': 30,
    'page.quiet_days': 7,
    'page.changed_window_days': 7,
    'page.changed_max_lines': 15,
    'page.full_decisions': 3,
    'page.decided_max_lines': 10,
    'page.words_max_chars': 200,
    'page.codes_max_lines': 40,
    'page.utc_offset': '+00:00',
    'decision.request_max_chars': 900,
}
LABELS = 'page.labels'

# The shape `format_error` gives a message; it tells a refusal from a crash.
REFUSAL = r'\n\nWhy: .+\nFix: .+'


def _store() -> ModuleType:
    return importlib.import_module('keel.work_register_store')


def _refusal(function: str, *args: Any) -> str:
    """The message with which the store's `function` refuses."""
    call = getattr(_store(), function)
    with pytest.raises(Exception, match=REFUSAL) as caught:
        call(*args)
    return str(caught.value)


def _rule(rules: Any, key: str) -> Any:
    """One rule by its dotted key, from a flat mapping, nested mappings or nested attributes."""
    if isinstance(rules, Mapping) and key in rules:
        return rules[key]
    value = rules
    for part in key.split('.'):
        value = value[part] if isinstance(value, Mapping) else getattr(value, part)
    return value


def _values(rules: Any) -> dict[str, Any]:
    return {key: _rule(rules, key) for key in DEFAULTS}


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An account with an empty home folder and none of the variables the resolver reads."""
    folder = tmp_path / 'home'
    folder.mkdir()
    monkeypatch.setenv('HOME', str(folder))
    monkeypatch.setenv('USERPROFILE', str(folder))
    for name in (VARIABLE, 'XDG_CONFIG_HOME', 'XDG_DATA_HOME'):
        monkeypatch.delenv(name, raising=False)
    return folder


def _machine_file(config: Path, body: str, schema: str = MACHINE_SCHEMA) -> Path:
    path = config / 'keel' / 'work-register.toml'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'schema = "{schema}"\n{body}', encoding='utf-8')
    return path


def _root_key(root: Path | str) -> str:
    # A JSON string is a TOML basic string, so a backslash in a Windows path is escaped.
    return f'root = {json.dumps(str(root))}\n'


def _rules_file(root: Path, body: str, schema: str = RULES_SCHEMA) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    path = root / 'register.toml'
    path.write_text(f'schema = "{schema}"\n{body}', encoding='utf-8')
    return path


# The root


def test_the_root_is_the_first_of_the_variable_the_machine_file_and_the_default(
    home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    machine = _machine_file(home / '.config', _root_key(tmp_path / 'from-file'))
    monkeypatch.setenv(VARIABLE, str(tmp_path / 'from-variable'))
    store = _store()

    assert store.resolve_root() == tmp_path / 'from-variable'
    monkeypatch.delenv(VARIABLE)
    assert store.resolve_root() == tmp_path / 'from-file'
    machine.unlink()
    assert store.resolve_root() == home / '.local' / 'share' / 'keel' / 'work-register'


def test_the_default_root_is_under_xdg_data_home_when_set(
    home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path / 'data'))
    assert _store().resolve_root() == tmp_path / 'data' / 'keel' / 'work-register'


def test_the_machine_file_wins_over_xdg_data_home(
    home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path / 'data'))
    _machine_file(home / '.config', _root_key(tmp_path / 'from-file'))
    assert _store().resolve_root() == tmp_path / 'from-file'


def test_the_machine_file_is_under_xdg_config_home_when_set_and_only_there(
    home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _machine_file(home / '.config', _root_key(tmp_path / 'from-home'))
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path / 'config'))
    store = _store()

    # ~/.config is read only when the variable is not set, so its file is not a fallback.
    assert store.resolve_root() == home / '.local' / 'share' / 'keel' / 'work-register'
    _machine_file(tmp_path / 'config', _root_key(tmp_path / 'from-xdg'))
    assert store.resolve_root() == tmp_path / 'from-xdg'


def test_a_leading_tilde_in_the_variable_is_the_home_folder(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(VARIABLE, '~/shared/register')
    assert _store().resolve_root() == home / 'shared' / 'register'


def test_a_leading_tilde_in_the_machine_file_is_the_home_folder(home: Path) -> None:
    _machine_file(home / '.config', _root_key('~/shared/register'))
    assert _store().resolve_root() == home / 'shared' / 'register'


def test_off_is_reported_with_the_variable_named(
    home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A machine file that names a root does not turn the register back on.
    _machine_file(home / '.config', _root_key(tmp_path / 'from-file'))
    monkeypatch.setenv(VARIABLE, 'off')
    message = _refusal('resolve_root')
    assert VARIABLE in message
    assert 'off' in message


@pytest.mark.parametrize('value', ['OFF', 'Off'])
def test_off_is_read_whatever_its_case(
    home: Path, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv(VARIABLE, 'off')
    message = _refusal('resolve_root')
    monkeypatch.setenv(VARIABLE, value)
    # Read as a path it would be refused too, as a relative one and in other words.
    assert _refusal('resolve_root').lower() == message.lower()


@pytest.mark.parametrize('name', [VARIABLE, 'XDG_CONFIG_HOME', 'XDG_DATA_HOME'])
def test_an_empty_variable_counts_as_unset(
    home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setenv(name, '')
    store = _store()

    assert store.resolve_root() == home / '.local' / 'share' / 'keel' / 'work-register'
    _machine_file(home / '.config', _root_key(tmp_path / 'from-file'))
    assert store.resolve_root() == tmp_path / 'from-file'


@pytest.mark.parametrize('value', ['work-register', './work-register', '../work-register'])
def test_a_relative_root_in_the_variable_is_refused_with_the_variable_named(
    home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    # The folder exists from here, and the path is refused all the same.
    (tmp_path / 'here').mkdir()
    monkeypatch.chdir(tmp_path / 'here')
    Path(value).mkdir(exist_ok=True)
    monkeypatch.setenv(VARIABLE, value)
    assert VARIABLE in _refusal('resolve_root')


@pytest.mark.skipif(
    sys.platform != 'win32', reason='only Windows has a path relative to the folder of a drive'
)
def test_a_drive_relative_root_is_refused(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, f'{Path.cwd().drive}work-register')
    assert VARIABLE in _refusal('resolve_root')


def test_a_relative_root_in_the_machine_file_is_refused_with_the_file_named(home: Path) -> None:
    path = _machine_file(home / '.config', _root_key('work-register'))
    assert str(path) in _refusal('resolve_root')


def test_an_unknown_key_in_the_machine_file_is_refused_with_the_file_named(
    home: Path, tmp_path: Path
) -> None:
    # `root` is the file's only key: a rule belongs to the register, not to a machine.
    path = _machine_file(home / '.config', _root_key(tmp_path / 'register') + 'stale_days = 3\n')
    message = _refusal('resolve_root')
    assert str(path) in message
    assert 'stale_days' in message


@pytest.mark.parametrize('schema', ['work-register-machine/v9', RULES_SCHEMA])
def test_a_wrong_schema_in_the_machine_file_is_refused_with_the_file_named(
    home: Path, tmp_path: Path, schema: str
) -> None:
    path = _machine_file(home / '.config', _root_key(tmp_path / 'register'), schema)
    message = _refusal('resolve_root')
    assert str(path) in message
    assert 'schema' in message.replace(str(path), '')


def test_a_machine_file_without_its_schema_is_refused_with_the_file_named(
    home: Path, tmp_path: Path
) -> None:
    path = _machine_file(home / '.config', '')
    path.write_text(_root_key(tmp_path / 'register'), encoding='utf-8')
    message = _refusal('resolve_root')
    assert str(path) in message
    assert 'schema' in message.replace(str(path), '')


def test_a_machine_file_without_root_is_refused_with_the_file_named(home: Path) -> None:
    path = _machine_file(home / '.config', '')
    message = _refusal('resolve_root')
    assert str(path) in message
    assert 'root' in message.replace(str(path), '')


# Added to a file that is good without them.
UNREADABLE = {'not-toml': b'= 3\n', 'not-utf-8': b'# caf\xe9\n'}


@pytest.mark.parametrize('tail', UNREADABLE.values(), ids=UNREADABLE)
def test_a_machine_file_that_is_not_utf8_toml_is_refused_with_the_file_named(
    home: Path, tmp_path: Path, tail: bytes
) -> None:
    path = _machine_file(home / '.config', _root_key(tmp_path / 'register'))
    assert _store().resolve_root() == tmp_path / 'register'
    path.write_bytes(path.read_bytes() + tail)
    assert str(path) in _refusal('resolve_root')


def test_a_root_of_the_wrong_type_is_refused_with_the_file_named(home: Path) -> None:
    path = _machine_file(home / '.config', 'root = 3\n')
    message = _refusal('resolve_root')
    assert str(path) in message
    assert 'root' in message.replace(str(path), '')


def test_finding_the_root_and_reading_its_rules_creates_nothing(
    home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Only the first `program` entry creates the root.
    store = _store()

    store.read_rules(store.resolve_root())
    assert list(home.iterdir()) == []

    monkeypatch.setenv(VARIABLE, str(tmp_path / 'from-variable'))
    store.read_rules(store.resolve_root())
    assert not (tmp_path / 'from-variable').exists()

    monkeypatch.delenv(VARIABLE)
    _machine_file(home / '.config', _root_key(tmp_path / 'from-file'))
    store.read_rules(store.resolve_root())
    assert not (tmp_path / 'from-file').exists()


def test_the_store_does_not_branch_on_the_operating_system() -> None:
    origin = _store().__file__
    assert origin is not None
    source = Path(origin).read_text(encoding='utf-8')
    assert 'sys.platform' not in source
    assert 'os.name' not in source


# The suite's own isolation


def test_the_suite_points_the_register_at_a_folder_of_its_own(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    value = os.environ.get(VARIABLE, '')
    assert value, f'tests/conftest.py sets no {VARIABLE}'
    folder = Path(value)
    assert folder.is_relative_to(tmp_path_factory.getbasetemp())
    assert not folder.exists() or list(folder.iterdir()) == []
    assert _store().resolve_root() == folder


# Two tests of one process, each leaving the value it saw in a file beside this one.
TWO_TESTS = f"""
import os
from pathlib import Path

import pytest


@pytest.mark.parametrize('run', ['first', 'second'])
def test_leaves_what_it_saw(run):
    value = os.environ.get('{VARIABLE}', '')
    Path(__file__).with_name(run).write_text(value, encoding='utf-8')
"""


def test_each_test_gets_a_register_folder_of_its_own(tmp_path: Path) -> None:
    # The two run in a pytest of their own: this suite may give its tests to several processes.
    suite = tmp_path / 'suite'
    suite.mkdir()
    shutil.copy(Path(__file__).with_name('conftest.py'), suite)
    (suite / 'pytest.ini').write_text('[pytest]\n', encoding='utf-8')
    (suite / 'test_two.py').write_text(TWO_TESTS, encoding='utf-8')
    left_out = (VARIABLE, 'PYTEST_ADDOPTS')
    done = subprocess.run(
        [
            *(sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider'),
            *('--basetemp', str(tmp_path / 'base'), str(suite / 'test_two.py')),
        ],
        cwd=suite,
        env={name: value for name, value in os.environ.items() if name not in left_out},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=120,
        check=False,
    )

    assert done.returncode == 0, (done.stdout + done.stderr).decode('utf-8', 'replace')
    first, second = ((suite / run).read_text(encoding='utf-8') for run in ('first', 'second'))
    assert first, f'tests/conftest.py sets no {VARIABLE}'
    assert second, f'tests/conftest.py sets no {VARIABLE}'
    assert first != second


# The rules


def test_with_no_rules_file_the_defaults_apply(tmp_path: Path) -> None:
    root = tmp_path / 'register'
    root.mkdir()
    assert _values(_store().read_rules(root)) == DEFAULTS


def test_with_no_root_the_defaults_apply(tmp_path: Path) -> None:
    assert _values(_store().read_rules(tmp_path / 'missing')) == DEFAULTS


def test_the_default_labels_are_a_table_of_strings(tmp_path: Path) -> None:
    labels = _rule(_store().read_rules(tmp_path), LABELS)
    assert isinstance(labels, Mapping)
    assert all(isinstance(key, str) and isinstance(text, str) for key, text in labels.items())


def test_a_rules_file_with_only_its_schema_keeps_the_defaults(tmp_path: Path) -> None:
    _rules_file(tmp_path, '')
    assert _values(_store().read_rules(tmp_path)) == DEFAULTS


def test_the_rules_file_changes_every_rule_it_sets(tmp_path: Path) -> None:
    _rules_file(
        tmp_path,
        '[page]\n'
        'stale_days = 45\n'
        'quiet_days = 10\n'
        'changed_window_days = 14\n'
        'changed_max_lines = 20\n'
        'full_decisions = 1\n'
        'decided_max_lines = 5\n'
        'words_max_chars = 80\n'
        'codes_max_lines = 60\n'
        'utc_offset = "-03:00"\n'
        '\n'
        '[decision]\n'
        'request_max_chars = 1200\n',
    )
    assert _values(_store().read_rules(tmp_path)) == {
        'page.stale_days': 45,
        'page.quiet_days': 10,
        'page.changed_window_days': 14,
        'page.changed_max_lines': 20,
        'page.full_decisions': 1,
        'page.decided_max_lines': 5,
        'page.words_max_chars': 80,
        'page.codes_max_lines': 60,
        'page.utc_offset': '-03:00',
        'decision.request_max_chars': 1200,
    }


def test_a_rule_the_file_does_not_set_keeps_its_default(tmp_path: Path) -> None:
    _rules_file(tmp_path, '[page]\nstale_days = 45\n')
    assert _values(_store().read_rules(tmp_path)) == {**DEFAULTS, 'page.stale_days': 45}


def test_each_register_has_its_own_rules(tmp_path: Path) -> None:
    _rules_file(tmp_path / 'one', '[page]\nquiet_days = 2\n')
    _rules_file(tmp_path / 'two', '[page]\nquiet_days = 5\n')
    store = _store()
    assert _rule(store.read_rules(tmp_path / 'one'), 'page.quiet_days') == 2
    assert _rule(store.read_rules(tmp_path / 'two'), 'page.quiet_days') == 5
    assert _rule(store.read_rules(tmp_path / 'three'), 'page.quiet_days') == 7


@pytest.mark.parametrize(
    ('body', 'key'),
    [
        ('harbour = 3\n', 'harbour'),
        ('root = "~/register"\n', 'root'),
        ('[harbour]\nstale_days = 30\n', 'harbour'),
        ('[page]\nharbour = 3\n', 'harbour'),
        ('[decision]\nharbour = 3\n', 'harbour'),
        ('[page.labels]\nno_such_label = "x"\n', 'no_such_label'),
    ],
    ids=['top-level', 'machine-key', 'table', 'page', 'decision', 'label'],
)
def test_an_unknown_key_in_the_rules_is_refused_with_the_file_named(
    tmp_path: Path, body: str, key: str
) -> None:
    path = _rules_file(tmp_path, body)
    message = _refusal('read_rules', tmp_path)
    assert str(path) in message
    assert key in message.replace(str(path), '')


@pytest.mark.parametrize('schema', ['work-register-rules/v9', MACHINE_SCHEMA])
def test_a_wrong_schema_in_the_rules_is_refused_with_the_file_named(
    tmp_path: Path, schema: str
) -> None:
    path = _rules_file(tmp_path, '[page]\nstale_days = 45\n', schema)
    message = _refusal('read_rules', tmp_path)
    assert str(path) in message
    assert 'schema' in message.replace(str(path), '')


def test_a_rules_file_without_its_schema_is_refused_with_the_file_named(tmp_path: Path) -> None:
    path = tmp_path / 'register.toml'
    path.write_text('[page]\nstale_days = 45\n', encoding='utf-8')
    message = _refusal('read_rules', tmp_path)
    assert str(path) in message
    assert 'schema' in message.replace(str(path), '')


@pytest.mark.parametrize('tail', UNREADABLE.values(), ids=UNREADABLE)
def test_a_rules_file_that_is_not_utf8_toml_is_refused_with_the_file_named(
    tmp_path: Path, tail: bytes
) -> None:
    path = _rules_file(tmp_path, '[page]\nstale_days = 45\n')
    assert _rule(_store().read_rules(tmp_path), 'page.stale_days') == 45
    path.write_bytes(path.read_bytes() + tail)
    assert str(path) in _refusal('read_rules', tmp_path)


@pytest.mark.parametrize(
    ('key', 'value'),
    [
        *((key, '-1') for key, default in DEFAULTS.items() if isinstance(default, int)),
        *(('page.utc_offset', f'"{offset}"') for offset in ('', 'UTC', '03:00', '+3:00')),
    ],
)
def test_a_negative_number_and_a_malformed_offset_are_refused_with_the_file_named(
    tmp_path: Path, key: str, value: str
) -> None:
    table, name = key.split('.')
    path = _rules_file(tmp_path, f'[{table}]\n{name} = {value}\n')
    message = _refusal('read_rules', tmp_path)
    assert str(path) in message
    assert name in message.replace(str(path), '')


@pytest.mark.parametrize(
    ('key', 'value'),
    [
        ('page.stale_days', '"30"'),
        ('page.stale_days', 'true'),
        ('page.quiet_days', '7.5'),
        ('page.changed_window_days', '"7"'),
        ('page.changed_max_lines', '[15]'),
        ('page.full_decisions', 'false'),
        ('page.decided_max_lines', '"10"'),
        ('page.words_max_chars', 'true'),
        ('page.codes_max_lines', '4.5'),
        ('page.utc_offset', '0'),
        ('page.labels', '"English"'),
        ('decision.request_max_chars', '"900"'),
    ],
)
def test_a_rule_of_the_wrong_type_is_refused_with_the_file_named(
    tmp_path: Path, key: str, value: str
) -> None:
    table, name = key.split('.')
    path = _rules_file(tmp_path, f'[{table}]\n{name} = {value}\n')
    message = _refusal('read_rules', tmp_path)
    assert str(path) in message
    assert name in message


@pytest.mark.parametrize('table', ['page', 'decision'])
def test_a_table_of_rules_that_is_not_a_table_is_refused_with_the_file_named(
    tmp_path: Path, table: str
) -> None:
    path = _rules_file(tmp_path, f'{table} = 3\n')
    message = _refusal('read_rules', tmp_path)
    assert str(path) in message
    assert table in message


# The document


def _document() -> str:
    assert DOCUMENT.is_file(), 'docs/work-register.md does not exist'
    return DOCUMENT.read_text(encoding='utf-8')


def _documented_defaults() -> list[tuple[str, str]]:
    """The key and the default of each row whose first cell is the dotted key of a rule."""
    rows: list[tuple[str, str]] = []
    for line in _document().splitlines():
        if not line.startswith('|'):
            continue
        cells = [cell.strip().strip('`') for cell in line.strip().strip('|').split('|')]
        if len(cells) >= 2 and re.fullmatch(r'(page|decision)\.[a-z_]+', cells[0]):
            rows.append((cells[0], cells[1]))
    return rows


def test_the_document_lists_every_rule_once() -> None:
    assert sorted(key for key, _ in _documented_defaults()) == sorted([*DEFAULTS, LABELS])


def test_the_documented_defaults_are_the_modules_defaults(tmp_path: Path) -> None:
    documented = dict(_documented_defaults())
    assert 'English' in documented.pop(LABELS, '')
    rules = _store().read_rules(tmp_path)
    assert documented == {key: str(value) for key, value in _values(rules).items()}


def _headings(text: str) -> list[tuple[int, str, list[str]]]:
    """Each heading of a Markdown text: its level, its title and the lines under it."""
    found: list[tuple[int, str, list[str]]] = []
    fenced = False
    for line in text.splitlines():
        if line.lstrip().startswith(('```', '~~~')):
            fenced = not fenced
        match = None if fenced else re.match(r'(#{1,6})\s+(.+)', line)
        if match:
            found.append((len(match[1]), match[2].strip(), []))
        elif found:
            found[-1][2].append(line)
    return found


def _operating_items() -> dict[str, str]:
    """The items of the operating part: each heading directly under it, with its whole text."""
    headings = _headings(_document())
    titles = [title.lower() for _, title, _ in headings]
    start = next((i for i, title in enumerate(titles) if 'operating a register' in title), None)
    assert start is not None, 'the document has no heading `Operating a register`'
    top = headings[start][0]
    items: dict[str, str] = {}
    item_level = 0
    current = ''
    for level, title, lines in headings[start + 1 :]:
        if level <= top:
            break
        if not items or level <= item_level:
            item_level = level
            current = title
            items[current] = ''
        items[current] = ' '.join([items[current], title, *lines])
    return {title: ' '.join(text.split()) for title, text in items.items()}


@pytest.mark.parametrize(
    ('heading', 'said'),
    [
        (r'live folder', [r'\bcopy\b', r'\bcommits?\b', r'\bentries\b']),
        (r'where to put', [r'\bopen', r'\bback(ed)?[ -]?up']),
        (
            r'second account',
            [r'\babsolute\b', r'\bLinux\b', r'\bgroup\b', r'\bWindows\b', r'\binherit'],
        ),
        (
            r'\bversion\b|\bclock',
            [r'\bversion\b', r'\bclocks?\b', r'\bnetwork share\b', r'\b(untested|not tested)\b'],
        ),
        (r'\brepair', [r'\bproblem']),
        (r'\bno answer\b', [r'\bpage\b', r'\bbefore\b', r'\brecord']),
    ],
    ids=['live-folder', 'where', 'second-account', 'version-and-clock', 'repairs', 'no-answer'],
)
def test_the_operating_part_has_each_of_its_six_items(heading: str, said: list[str]) -> None:
    items = _operating_items()
    texts = [text for title, text in items.items() if re.search(heading, title, re.IGNORECASE)]
    assert texts, f'no heading matches {heading!r} among {list(items)}'
    for pattern in said:
        assert any(re.search(pattern, text, re.IGNORECASE) for text in texts), pattern
