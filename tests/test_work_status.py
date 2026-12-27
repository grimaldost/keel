"""`keel status`: the status page of a program, and what `keel record` prints from it.

The tests drive the command line only. A register is built in one of two ways: through
`keel record`, where the rule under test is about the command, or as files in the
`work-register/v1` layout, where only the page is under test. The clock is replaced where the
processes read it (`datetime`, `time`), so no test needs the name of an internal parameter.

The one warning about a page left behind is recognised by the word "refreshed", which it holds once.
"""

import ast
import contextlib
import datetime as datetime_module
import importlib
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Mapping
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from typer.testing import CliRunner

from keel.cli import app

runner = CliRunner()

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'work_register'
EXPECTED_PARSER_PAGE = FIXTURES / 'parser' / 'expected-status.md'
CLI_REFERENCE = ROOT / 'docs' / 'cli-reference.md'
WORK_MODULES = ('keel.work_register', 'keel.work_register_store', 'keel.work_status')
NOW = '2026-12-25T20:40'
NEVER = 36500
CHANGE_LINE = re.compile(r'^- \d{4}-\d{2}-\d{2} · ')


# The clock and the seams


class _Clock:
    """A clock set by the test. It keeps running, so a deadline read from it still passes."""

    def __init__(self) -> None:
        self.set(NOW)

    def set(self, moment: str | datetime) -> None:
        if isinstance(moment, str):
            moment = datetime.fromisoformat(moment).replace(tzinfo=UTC)
        self._base = moment
        self._started = time.monotonic_ns()

    def now(self) -> datetime:
        elapsed = (time.monotonic_ns() - self._started) // 1000
        return self._base + timedelta(microseconds=elapsed)


class _AsReal(type):
    """A stand-in class whose instance and subclass checks answer for the class it replaces."""

    def __instancecheck__(cls, instance: object) -> bool:
        return isinstance(instance, cls.__bases__[0])

    def __subclasscheck__(cls, subclass: type) -> bool:
        return issubclass(subclass, cls.__bases__[0])


def _load_work_modules() -> None:
    for name in WORK_MODULES:
        with contextlib.suppress(ImportError):
            importlib.import_module(name)


def _patch_everywhere(
    monkeypatch: pytest.MonkeyPatch, module: object, name: str, fake: object
) -> None:
    """Replace `module.name`, and every global of a keel module that is the same object."""
    _load_work_modules()
    original = getattr(module, name)
    for key, loaded in list(sys.modules.items()):
        if key == 'keel' or key.startswith('keel.'):
            for attribute, value in list(vars(loaded).items()):
                if value is original:
                    monkeypatch.setattr(loaded, attribute, fake)
    monkeypatch.setattr(module, name, fake)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> _Clock:
    """The system clock of this process, set by the test and starting at `NOW`."""
    fixed = _Clock()
    real_gmtime, real_localtime = time.gmtime, time.localtime

    class FrozenDatetime(datetime, metaclass=_AsReal):
        @classmethod
        def now(cls, tz=None):
            local = fixed.now().astimezone(tz)
            return local if tz else local.replace(tzinfo=None)

        @classmethod
        def utcnow(cls):
            return fixed.now().replace(tzinfo=None)

        @classmethod
        def today(cls):
            return cls.now()

    class FrozenDate(date, metaclass=_AsReal):
        @classmethod
        def today(cls):
            return FrozenDatetime.now().date()

    def seconds() -> float:
        return fixed.now().timestamp()

    _patch_everywhere(monkeypatch, datetime_module, 'datetime', FrozenDatetime)
    _patch_everywhere(monkeypatch, datetime_module, 'date', FrozenDate)
    _patch_everywhere(monkeypatch, time, 'time', seconds)
    _patch_everywhere(monkeypatch, time, 'time_ns', lambda: int(seconds() * 1000) * 1_000_000)
    _patch_everywhere(
        monkeypatch,
        time,
        'gmtime',
        lambda secs=None: real_gmtime(seconds() if secs is None else secs),
    )
    _patch_everywhere(
        monkeypatch,
        time,
        'localtime',
        lambda secs=None: real_localtime(seconds() if secs is None else secs),
    )
    return fixed


def _on_page_replace(
    monkeypatch: pytest.MonkeyPatch, handler: Callable[[Path, Path, Callable[[], None]], None]
) -> None:
    """Hand each replace of a STATUS.md to `handler`; every other replace goes through."""
    real = os.replace

    def fake(src, dst, **options):
        if Path(dst).name != 'STATUS.md':
            return real(src, dst, **options)
        return handler(Path(src), Path(dst), lambda: real(src, dst, **options))

    _patch_everywhere(monkeypatch, os, 'replace', fake)


# The register


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty place for a register, named by the environment; the folder does not exist yet."""
    path = tmp_path / 'register'
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(path))
    return path


class _Disk:
    """One program written as files in the layout and the fields of `work-register/v1`."""

    def __init__(
        self,
        root: Path,
        prefix: str = 'PARSE',
        name: str = 'Parser rewrite',
        opened: str = '2026-11-02T09:00',
        summary: str = 'Replaces the hand-written parser by a generated one.',
        governed_by: str = 'docs/specs/brief.md',
    ) -> None:
        self.prefix = prefix
        self.folder = root / prefix
        self.entries = self.folder / 'entries'
        self.codes = self.folder / 'codes'
        self.page = self.folder / 'STATUS.md'
        self.names: dict[str, str] = {}
        self._serial = 0
        self._numbers = {'S': 0, 'D': 0}
        self.entries.mkdir(parents=True)
        self.codes.mkdir()
        self.add('program', opened, name=name, summary=summary, governed_by=governed_by)

    def add(self, kind: str, at: str, **fields: object) -> str:
        """Write one entry as a finished file; return its id."""
        moment = datetime.fromisoformat(at)
        self._serial += 1
        stamp = f'{moment:%Y%m%dT%H%M%S}{moment.microsecond // 1000:03d}Z'
        ident = f'{stamp}-{kind}-{self._serial:08x}'
        entry = {
            'schema': 'work-register/v1',
            'id': ident,
            'kind': kind,
            'program': self.prefix,
            'by': 'zed',
            **{key: value for key, value in fields.items() if value is not None},
        }
        body = json.dumps(entry, ensure_ascii=False, indent=2) + '\n'
        (self.entries / f'{ident}.json').write_bytes(body.encode('utf-8'))
        return ident

    def _coded(self, letter: str, kind: str, at: str, name: str, fields: dict[str, object]) -> str:
        self._numbers[letter] += 1
        code = f'{self.prefix}-{letter}{self._numbers[letter]}'
        (self.codes / code).touch()
        self.names[code] = name
        self.add(kind, at, code=code, name=name, **fields)
        return code

    def series(self, at: str, name: str, **fields: object) -> str:
        return self._coded('S', 'series', at, name, {'summary': f'the {name} part.', **fields})

    def state(self, at: str, series: str, state: str, **fields: object) -> str:
        return self.add(
            'state', at, series=series, state=state, **{'evidence': 'example/parser#1', **fields}
        )

    def decision(self, at: str, name: str, **fields: object) -> str:
        return self._coded('D', 'decision', at, name, _question(**fields))

    def answer(self, at: str, decision: str, outcome: str, **fields: object) -> str:
        return self.add('answer', at, decision=decision, outcome=outcome, **fields)

    def stems(self, kind: str = '') -> set[str]:
        return {path.stem for path in self.entries.glob(f'*-{kind}*.json')}


def _question(**fields: object) -> dict[str, object]:
    """The fields of a decision but for its name; a field given as None is left out."""
    question = {
        'context': 'The cache can sit in one of two places.',
        'example': 'A cold start reads it once.',
        'terms': [],
        'options': [
            {'label': 'a', 'text': 'Keep it beside the source.'},
            {'label': 'b', 'text': 'Move it to the build folder.'},
        ],
        'recommendation': {'option': 'a', 'reason': 'Nothing has to move.'},
        'if_it_waits': 'The folder stays as it is.',
        **fields,
    }
    return {key: value for key, value in question.items() if value is not None}


def _rules(
    root: Path,
    page: Mapping[str, object] | None = None,
    labels: Mapping[str, str] | None = None,
) -> None:
    """Write the register's rules file, or remove it when there is nothing to rule."""
    path = root / 'register.toml'
    if not page and not labels:
        path.unlink(missing_ok=True)
        return
    root.mkdir(parents=True, exist_ok=True)
    lines = ['schema = "work-register-rules/v1"', '', '[page]']
    lines += [f'{key} = {json.dumps(value)}' for key, value in (page or {}).items()]
    if labels:
        lines += ['', '[page.labels]']
        lines += [
            f'{json.dumps(key)} = {json.dumps(value, ensure_ascii=False)}'
            for key, value in labels.items()
        ]
    path.write_bytes(('\n'.join(lines) + '\n').encode('utf-8'))


# The commands


def _keel(command: str, *arguments: object):
    """Run a command of the app; a command that does not exist yet is a failed assertion."""
    names = {registered.name for registered in app.registered_commands}
    assert command in names, f'keel has no command `{command}`'
    return runner.invoke(app, [command, *(str(argument) for argument in arguments)])


def _ok(result):
    assert result.exit_code == 0, f'exit {result.exit_code}: {result.output}\n{result.exception!r}'
    return result


def _record(tmp_path: Path, kind: str, fields: Mapping[str, object], prefix: str = 'PARSE'):
    source = tmp_path / 'input.json'
    source.write_bytes(json.dumps(fields, ensure_ascii=False).encode('utf-8'))
    by = [] if 'by' in fields else ['--by', 'zed']
    return _keel('record', prefix, kind, '--from', source, *by)


def _render(root: Path, prefix: str = 'PARSE') -> str:
    """Run `keel status PREFIX` and return the page it wrote."""
    _ok(_keel('status', prefix))
    return (root / prefix / 'STATUS.md').read_bytes().decode('utf-8')


def _warned(output: str) -> bool:
    return 'refreshed' in output.lower()


def _assert_one_warning(result, ident: str = '') -> None:
    """The run said once that the page was not refreshed, and named `ident` in saying it."""
    assert result.output.lower().count('refreshed') == 1, result.output
    warning = result.stderr
    if not _warned(warning):
        warning = next(line for line in result.stdout.splitlines() if _warned(line))
    assert ident in warning, f'the warning does not name {ident}: {warning}'


# Reading a page


def _section(page: str, heading: str) -> list[str]:
    """The lines under the heading that starts with `heading`, up to the next of its level."""
    lines = page.splitlines()
    starts = [index for index, line in enumerate(lines) if line.startswith(heading)]
    assert starts, f'the page has no heading {heading!r}:\n{page}'
    level = len(heading) - len(heading.lstrip('#'))
    found = []
    for line in lines[starts[0] + 1 :]:
        if line.startswith('#') and len(line) - len(line.lstrip('#')) <= level:
            # The line before a heading of the second level is its marker, and no part of this one.
            return found[:-1] if found and found[-1].startswith('<!-- ') else found
        found.append(line)
    return found


def _now_item(page: str, code: str) -> str:
    """The list item of a series in the Now part, with the lines nested under it."""
    lines = _section(page, '## Now')
    starts = [index for index, line in enumerate(lines) if line.startswith(f'- {code} ')]
    assert len(starts) == 1, f'{code} is not one item of Now:\n{page}'
    item = [lines[starts[0]]]
    for line in lines[starts[0] + 1 :]:
        if not line.startswith(' '):
            break
        item.append(line)
    return '\n'.join(item)


def _full_form(page: str, code: str) -> str:
    """A decision printed in full: its heading, then its list."""
    lines = page.splitlines()
    starts = [index for index, line in enumerate(lines) if line.startswith(f'### {code} ')]
    assert len(starts) == 1, f'{code} is not printed in full once:\n{page}'
    block = [lines[starts[0]]]
    for line in lines[starts[0] + 1 :]:
        if line and not line.lstrip().startswith('- '):
            break
        block.append(line)
    return '\n'.join(block).strip()


def _line(lines: list[str], start: str) -> str:
    found = [line for line in lines if line.startswith(start)]
    assert len(found) == 1, f'{len(found)} lines start with {start!r}: {lines}'
    return found[0]


def _changes(page: str) -> list[str]:
    return [line for line in _section(page, '## Changed since') if CHANGE_LINE.match(line)]


def _is_marked(root: Path, rule: str, part: Callable[[str], str]) -> bool:
    """Whether a part of the page carries the mark of `rule`.

    The text of a mark is a label the specification does not spell, so the part is rendered twice:
    under the default rule, and under a limit nothing in the register can pass.
    """
    _rules(root)
    by_default = part(_render(root))
    _rules(root, {rule: NEVER})
    unmarked = part(_render(root))
    _rules(root)
    assert len(by_default) >= len(unmarked)
    return by_default != unmarked


def _assert_reference_line(line: str, page: Path, prefix: str, name: str) -> None:
    assert prefix in line
    assert name in line
    assert str(page).replace('\\', '/') in line.replace('\\', '/')
    assert 'keel legend' in line


# The fixtures that the reader's section ships


def _fixture_entries(name: str) -> tuple[str, list[dict[str, object]]]:
    """The prefix and the stored entries of a fixture register, in the order of their ids."""
    base = FIXTURES / name
    folders = [path for path in base.rglob('entries') if path.is_dir()] if base.is_dir() else []
    assert len(folders) == 1, f'the fixture {name!r} holds {len(folders)} entries folders'
    files = sorted(folders[0].glob('*.json'), key=lambda path: path.stem)
    return folders[0].parent.name, [json.loads(path.read_bytes()) for path in files]


def _as_input(stored: dict[str, object], ids: dict[str, str]) -> dict[str, object]:
    """What a session hands to `keel record`: the stored entry less what the command adds."""
    added = {'schema', 'id', 'kind', 'program', 'option_text'}
    if stored['kind'] in ('series', 'decision'):
        added.add('code')
    fields = {key: value for key, value in stored.items() if key not in added}
    if stored['kind'] == 'correction':
        replaces = str(stored['replaces'])
        fields['replaces'] = ids.get(replaces, replaces)
        inner = stored.get('entry')
        if isinstance(inner, dict):
            fields['entry'] = {k: v for k, v in inner.items() if k != 'option_text'}
    return fields


def _replay(name: str, root: Path, tmp_path: Path, clock: _Clock) -> str:
    """Build a fixture's register through `keel record` alone; return its prefix."""
    prefix, entries = _fixture_entries(name)
    folder = root / prefix / 'entries'
    ids: dict[str, str] = {}
    for stored in entries:
        ident = str(stored['id'])
        written = datetime.strptime(ident[:15], '%Y%m%dT%H%M%S').replace(tzinfo=UTC)
        clock.set(written + timedelta(milliseconds=int(ident[15:18])))
        before = {path.stem for path in folder.glob('*.json')}
        _ok(_record(tmp_path, str(stored['kind']), _as_input(stored, ids), prefix))
        new = {path.stem for path in folder.glob('*.json')} - before
        assert len(new) == 1
        ids[ident] = new.pop()
        if stored['kind'] in ('series', 'decision'):
            recorded = json.loads((folder / f'{ids[ident]}.json').read_bytes())
            assert recorded['code'] == stored['code']
    return prefix


def _parser_page(root: Path, tmp_path: Path, clock: _Clock) -> bytes:
    """The page of the `parser` fixture, recorded entry by entry, on 2026-12-25 at 20:40."""
    _rules(root, {'full_decisions': 1})
    assert _replay('parser', root, tmp_path, clock) == 'PARSE'
    clock.set(NOW)
    _ok(_keel('status', 'PARSE'))
    return (root / 'PARSE' / 'STATUS.md').read_bytes()


# The page of the `parser` fixture


def test_parser_page_equals_the_expected_page_byte_for_byte(
    root: Path, tmp_path: Path, clock: _Clock
) -> None:
    parser_page = _parser_page(root, tmp_path, clock)
    expected = EXPECTED_PARSER_PAGE.read_bytes()

    assert parser_page.decode('utf-8') == expected.decode('utf-8')
    assert parser_page == expected


def test_parser_page_has_its_parts_in_order(root: Path, tmp_path: Path, clock: _Clock) -> None:
    parser_page = _parser_page(root, tmp_path, clock)
    headings = [line for line in parser_page.decode('utf-8').splitlines() if line.startswith('#')]

    assert headings == [
        '# Parser rewrite (PARSE)',
        '## What it is',
        '## Now',
        '## Waiting for you',
        '### PARSE-D3 — Which grammar the tokenizer follows',
        '### Also open',
        '### Returned by you, being rewritten',
        '## What you decided',
        '## Changed since 2026-12-19',
        '## Next and closed',
        '## Codes and terms',
    ]


def test_every_code_on_the_parser_page_is_followed_by_its_name(
    root: Path, tmp_path: Path, clock: _Clock
) -> None:
    parser_page = _parser_page(root, tmp_path, clock)
    _, entries = _fixture_entries('parser')
    names = {entry['code']: entry['name'] for entry in entries if 'code' in entry}
    seen = set()

    for line in parser_page.decode('utf-8').splitlines():
        for match in re.finditer(r'\bPARSE-[SD]\d+\b', line):
            name = str(names[match.group()])
            assert re.match(rf'\W*{re.escape(name)}', line[match.end() :]), line
            seen.add(match.group())
    assert {'PARSE-S2', 'PARSE-S3', 'PARSE-D3', 'PARSE-D4', 'PARSE-D5'} <= seen


@pytest.mark.parametrize('name', ['parser', 'rewrite'])
def test_a_line_of_text_stands_between_blank_lines(
    name: str, root: Path, tmp_path: Path, clock: _Clock
) -> None:
    prefix = _replay(name, root, tmp_path, clock)

    lines = ['', *_render(root, prefix).splitlines(), '']

    for index, line in enumerate(lines):
        if not line or line.startswith('#') or line.lstrip().startswith('- '):
            continue
        # The marker of a part stands on the line before its heading.
        if line.startswith('<!-- ') and lines[index + 1].startswith('## '):
            assert lines[index - 1] == '', f'no blank line before {line!r}'
            continue
        assert lines[index - 1] == '', f'no blank line before {line!r}'
        assert lines[index + 1] == '', f'no blank line after {line!r}'


# What the commands print and write


def test_record_prints_a_decision_as_the_page_prints_it_in_full(
    root: Path, tmp_path: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    series = disk.series('2026-12-01T09:00', 'Tokenizer')
    fields = _question(
        name='Place of the cache',
        terms=[{'term': 'cache', 'means': 'the folder of parsed files'}],
        risk='Two copies can differ.',
        blocks=[series],
        cites={'document': 'docs/specs/cache.md', 'label': 'open question 4'},
    )

    result = _ok(_record(tmp_path, 'decision', fields))

    full = _full_form(disk.page.read_bytes().decode('utf-8'), 'PARSE-D1')
    assert full in result.stdout
    rest = [line for line in result.stdout.split(full, 1)[1].splitlines() if line.strip()]
    assert len(rest) == 1, 'only the reference line follows the text of the decision'
    _assert_reference_line(rest[0], disk.page, 'PARSE', 'Parser rewrite')


def test_record_renders_the_page_and_ends_with_the_reference_line(
    root: Path, tmp_path: Path, clock: _Clock
) -> None:
    disk = _Disk(root)

    result = _ok(_record(tmp_path, 'series', {'name': 'Emitter', 'summary': 'the emitter.'}))

    page = disk.page.read_bytes().decode('utf-8')
    assert 'PARSE-S1 — Emitter' in page
    last = [line for line in result.stdout.splitlines() if line.strip()][-1]
    _assert_reference_line(last, disk.page, 'PARSE', 'Parser rewrite')
    assert last not in page
    assert not _warned(result.output)


def test_status_prints_the_page_it_wrote_then_the_reference_line(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    disk.series('2026-12-01T09:00', 'Tokenizer')

    result = _ok(_keel('status', 'PARSE'))

    page = disk.page.read_bytes().decode('utf-8')
    assert page.startswith('# Parser rewrite (PARSE)\n')
    assert page in result.stdout
    rest = [line for line in result.stdout.split(page, 1)[1].splitlines() if line.strip()]
    assert len(rest) == 1
    _assert_reference_line(rest[0], disk.page, 'PARSE', 'Parser rewrite')
    assert rest[0] not in page
    assert str(root) not in page


def test_status_in_a_process_of_its_own_prints_utf8(root: Path) -> None:
    disk = _Disk(root)
    disk.series('2026-12-01T09:00', 'Análise léxica')

    done = subprocess.run(
        [sys.executable, '-m', 'keel', 'status', 'PARSE'],
        capture_output=True,
        env={**os.environ, 'PYTHONIOENCODING': 'cp1252'},
        check=False,
    )

    assert done.returncode == 0, done.stderr.decode('utf-8', 'replace')
    page = disk.page.read_bytes()
    assert 'PARSE-S1 — Análise léxica'.encode() in page
    assert b'\r' not in page
    assert page in done.stdout.replace(b'\r\n', b'\n')


def test_the_page_arrives_by_one_replace_from_a_name_of_the_writers_own(
    root: Path, clock: _Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    disk = _Disk(root)
    sources: list[Path] = []

    def handler(src: Path, dst: Path, replace: Callable[[], None]) -> None:
        sources.append(src)
        replace()

    _on_page_replace(monkeypatch, handler)
    _ok(_keel('status', 'PARSE'))
    _ok(_keel('status', 'PARSE'))

    assert len(sources) == 2, 'one replace for each run on a register nobody else writes'
    assert sources[0].name != sources[1].name
    for source in sources:
        assert source.parent.resolve() == disk.folder.resolve()
        assert source.name.startswith('.')
        assert re.search(r'(?<![0-9a-f])[0-9a-f]{8}(?![0-9a-f])', source.name), source.name
        assert not source.exists()


def test_two_renders_on_one_day_differ_only_in_the_generated_line(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    series = disk.series('2026-11-03T09:00', 'Tokenizer')
    disk.state('2026-11-04T09:00', series, 'active')
    disk.decision('2026-11-05T09:00', 'Place of the cache', blocks=[series])
    clock.set('2026-12-25T00:30')
    morning = _render(root).splitlines()
    clock.set('2026-12-25T23:30')
    evening = _render(root).splitlines()

    assert len(morning) == len(evening)
    different = [pair for pair in zip(morning, evening, strict=True) if pair[0] != pair[1]]
    assert len(different) == 1
    assert all(line.startswith('- Generated 2026-12-25 ') for line in different[0])


@pytest.mark.skipif(
    not sys.platform.startswith('linux'), reason='the group permission bits are read on Linux'
)
def test_the_page_can_be_read_by_the_accounts_group(root: Path) -> None:
    disk = _Disk(root)
    before = os.umask(0o022)
    try:
        _ok(_keel('status', 'PARSE'))
    finally:
        os.umask(before)

    assert disk.page.stat().st_mode & 0o040


# Labels


def _default_labels(root: Path) -> dict[str, str]:
    """The labels in force where the rules file sets none, as `read_rules` gives them."""
    found = importlib.import_module('keel.work_register_store').read_rules(root)
    if isinstance(found, Mapping) and 'page.labels' in found:
        return dict(found['page.labels'])
    for part in ('page', 'labels'):
        found = found[part] if isinstance(found, Mapping) else getattr(found, part)
    return dict(found)


def _disguise(label: str) -> str:
    """The label with each letter in its full-width form, its placeholders left as they are."""
    placeholder = re.compile(r'(\{[^{}]*\}|%\(\w+\)[sd]|%[sd]|\$\{\w+\}|\$\w+)')
    return ''.join(
        part
        if placeholder.fullmatch(part)
        else re.sub(r'[A-Za-z]', lambda found: chr(ord(found.group()) + 0xFEE0), part)
        for part in placeholder.split(label)
    )


def test_with_every_label_overridden_no_default_label_remains(root: Path, clock: _Clock) -> None:
    # Every word the sessions wrote here starts with z, so any other word is keel's own.
    disk = _Disk(root, name='Zorb', summary='Zeffa zil.', governed_by='zocs/zrief')
    active = disk.series('2026-11-03T09:00', 'Zarn', summary='zarn zil.')
    waiting = disk.series('2026-11-03T10:00', 'Zirn', summary='zirn zil.')
    disk.series('2026-11-03T11:00', 'Zurn', summary='zurn zil.')
    done = disk.series('2026-11-03T12:00', 'Zern', summary='zern zil.')
    disk.state('2026-11-04T09:00', active, 'active', evidence='zex#1')
    disk.state('2026-11-05T09:00', active, 'active', evidence='zex#2', note='Zote.')
    disk.state('2026-12-20T09:00', waiting, 'waiting', evidence='zex#3', note='Zote zo.')
    disk.state('2026-12-20T10:00', done, 'done', evidence='zex#4')
    question = {
        'context': 'Zontext.',
        'example': 'Zample.',
        'terms': [{'term': 'zerm', 'means': 'zeans'}],
        'options': [{'label': 'a', 'text': 'Zone.'}, {'label': 'b', 'text': 'Ztwo.'}],
        'recommendation': {'option': 'a', 'reason': 'Zeason.'},
        'if_it_waits': 'Zaits.',
        'risk': 'Zisk.',
        'cites': {'document': 'zocs/zspec', 'label': 'zq 1'},
    }
    unadvised = {**question, 'recommendation': {'option': 'none', 'reason': 'Zeason.'}}
    disk.decision('2026-11-05T10:00', 'Znone', blocks=[active], **unadvised)
    disk.decision('2026-11-06T09:00', 'Zfirst', blocks=[active], **question)
    disk.decision('2026-11-07T09:00', 'Zsecond', blocks=[waiting], **question)
    returned = disk.decision('2026-11-08T09:00', 'Zthird', blocks=[active], **question)
    answered = disk.decision('2026-12-20T12:00', 'Zfourth', **question)
    withdrawn = disk.decision('2026-12-20T13:00', 'Zfifth', **question)
    voided = disk.decision('2026-12-20T14:00', 'Zsixth', **question)
    disk.answer('2026-12-21T09:00', returned, 'returned', words='Zwords.')
    disk.answer(
        '2026-12-21T10:00', answered, 'chosen', option='a', option_text='Zone.', words='Zwords.'
    )
    disk.answer(
        '2026-12-21T11:00', answered, 'chosen', option='b', option_text='Ztwo.', words='Zwords.'
    )
    disk.answer('2026-12-21T12:00', withdrawn, 'withdrawn', reason='Zreason.')
    disk.series('2026-12-22T09:00', 'Zorn', summary='zorn zil.', happened_on='2026-12-01')
    disk.add('correction', '2026-12-22T10:00', replaces=voided, reason='Zoid.')
    damaged = '20261221T130000000Z-state-0badf00d'
    (disk.entries / f'{damaged}.json').write_bytes(b'{"schema": ')
    # Two in full, with a recommendation and with none; the window holds one change over the limit.
    page_rules = {'full_decisions': 2, 'changed_max_lines': 10}
    _rules(root, page_rules)
    assert 'Waiting for you' in _render(root)

    labels = {key: _disguise(text) for key, text in _default_labels(root).items()}
    _rules(root, page_rules, labels)
    page = _render(root)

    assert _disguise('What it is') in page
    assert damaged in page
    page = re.sub(rf'(entries[\\/])?{damaged}(\.json)?', '', page)
    # The markers of the parts are the same in every language.
    page = re.sub(r'<!-- keel:section [a-z-]+ -->', '', page)
    arguments = {'PARSE', 'UTC', 'keel', 'status', 'legend', 'all', 'code'}
    words = set(re.findall(r'[A-Za-z]{2,}', page))
    left = sorted(word for word in words - arguments if word[0] not in 'zZ')
    assert not left, f'default labels remain on the page: {left}\n{page}'


# The length of a large page


def _large_register(root: Path) -> _Disk:
    """Twenty series, ten open decisions, and two hundred entries written inside the window."""
    disk = _Disk(root, opened='2026-12-19T00:05')
    start = datetime(2026, 12, 19, 1, 0)
    minutes = iter(range(0, 9000, 40))

    def at() -> str:
        return (start + timedelta(minutes=next(minutes))).isoformat()

    codes = [disk.series(at(), f'Part {number}') for number in range(1, 21)]
    for code in codes[:12]:
        disk.state(at(), code, 'done')
    disk.state(at(), codes[12], 'dropped', note='The part was not needed.')
    for code in codes[13:15]:
        disk.state(at(), code, 'active')
    disk.state(at(), codes[15], 'waiting', note='It waits for the parts before it.')
    for number in range(1, 11):
        blocks = [codes[12 + number]] if number <= 3 else None
        disk.decision(at(), f'Question {number}', blocks=blocks, risk='Two copies can differ.')
    number = 0
    while len(disk.stems()) < 200:
        number += 1
        disk.state(at(), codes[13 + number % 2], 'active', note=f'Step {number} is finished.')
    return disk


def test_a_large_register_renders_within_its_bounds(root: Path, clock: _Clock) -> None:
    _large_register(root)

    page = _render(root)

    # The codes and terms have a limit of their own, and nothing was decided here.
    page = page[: page.index('## Codes and terms')]
    # A viewer shows no marker.
    lines = [line for line in page.splitlines() if line.strip() and not line.startswith('<!-- ')]
    first = next(index for index, line in enumerate(lines) if re.match(r'#+ .*PARSE-D\d', line))
    assert '12 done' in page
    assert '10 decisions wait for you' in page
    assert first <= 25, f'{first} lines before the first decision'
    assert len(lines) <= 100, f'{len(lines)} lines that are not blank'


# Now


def test_an_active_series_with_no_entry_for_eight_days_carries_the_quiet_mark(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    quiet = disk.series('2026-11-03T09:00', 'Tokenizer')
    busy = disk.series('2026-11-03T10:00', 'Emitter')
    disk.state('2026-12-10T09:00', quiet, 'active')
    disk.state('2026-12-10T10:00', busy, 'active')
    disk.state('2026-12-17T09:00', quiet, 'active', note='Half is merged.')
    disk.state('2026-12-24T09:00', busy, 'active', note='Half is merged.')

    assert _is_marked(root, 'quiet_days', lambda page: _now_item(page, quiet))
    assert not _is_marked(root, 'quiet_days', lambda page: _now_item(page, busy))


def test_a_series_recorded_today_with_facts_ten_days_old_carries_the_quiet_mark(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    series = disk.series('2026-12-25T09:00', 'Tokenizer', happened_on='2026-12-15')
    disk.state('2026-12-25T09:05', series, 'active', happened_on='2026-12-15')

    assert _is_marked(root, 'quiet_days', lambda page: _now_item(page, series))


def test_a_decision_that_blocks_a_series_counts_for_the_mark_and_is_not_its_last_entry(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    series = disk.series('2026-11-03T09:00', 'Tokenizer')
    disk.state('2026-12-01T09:00', series, 'active', evidence='example/parser#41')
    disk.state('2026-12-02T09:00', series, 'active', evidence='example/parser#42', note='Half.')
    disk.decision('2026-12-24T09:00', 'Place of the cache', blocks=[series])

    item = _now_item(_render(root), series)

    last = [line for line in item.splitlines() if 'Last entry' in line]
    assert len(last) == 1
    assert '2026-12-02' in last[0]
    assert 'example/parser#42' in last[0]
    assert 'Half.' in last[0]
    assert '2026-12-24' not in item
    assert 'PARSE-D1 — Place of the cache' in item
    assert not _is_marked(root, 'quiet_days', lambda page: _now_item(page, series))


def test_a_waiting_series_is_in_now_with_its_note_and_never_the_quiet_mark(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    series = disk.series('2026-11-03T09:00', 'Tokenizer')
    disk.state(
        '2026-11-04T09:00', series, 'waiting', evidence='example/parser#41', note='No grammar yet.'
    )

    item = _now_item(_render(root), series)

    assert item.splitlines()[0] == '- PARSE-S1 — Tokenizer: the Tokenizer part.'
    for text in ('2026-11-04', 'example/parser#41', 'No grammar yet.'):
        assert text in item
    assert 'Last entry' not in item, 'the entry that began the state is the latest one'
    assert not _is_marked(root, 'quiet_days', lambda page: _now_item(page, series))


def test_a_returned_decision_that_blocks_a_series_is_under_it_and_in_the_returned_list(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    series = disk.series('2026-12-20T09:00', 'Tokenizer')
    disk.state('2026-12-20T10:00', series, 'active')
    code = disk.decision('2026-12-21T09:00', 'Place of the cache', blocks=[series])
    disk.answer('2026-12-22T09:00', code, 'returned', words='What is a cache?')

    page = _render(root)

    under = [line for line in _now_item(page, series).splitlines() if code in line]
    assert len(under) == 1
    assert f'{code} — Place of the cache' in under[0]
    assert 'returned' in under[0].lower()
    listed = _line(_section(page, '### Returned by you'), f'- {code} ')
    assert '2026-12-22' in listed
    assert f'{series} — Tokenizer' in listed
    title = page.split('## What it is', 1)[0]
    assert '1 was returned' in title
    assert '### Also open' not in page


def test_an_old_fact_recorded_today_is_dated_by_the_day_it_happened(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    old = {'happened_on': '2026-10-25'}
    series = disk.series('2026-12-25T09:00', 'Tokenizer', **old)
    disk.state('2026-12-25T09:05', series, 'active', **old)
    code = disk.decision('2026-12-25T09:10', 'Place of the cache', **old)

    page = _render(root)

    item = _now_item(page, series)
    assert 'since 2026-10-25' in item
    assert '2026-12-25' not in item
    asked = _full_form(page, code)
    assert '2026-10-25' in asked
    assert '2026-12-25' not in asked
    changes = _changes(page)
    assert len(changes) == 3
    for line in changes:
        assert line.startswith('- 2026-12-25 · ')
        assert '2026-10-25' in line
    assert _is_marked(root, 'stale_days', lambda text: _full_form(text, code))


def test_the_offset_moves_the_dates_and_the_day_boundaries(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    series = disk.series('2026-12-20T12:00', 'Tokenizer')
    disk.state('2026-12-25T01:30', series, 'active')
    _rules(root, {'utc_offset': '-03:00'})

    page = _render(root)

    assert 'since 2026-12-24' in _now_item(page, series)
    assert _changes(page)[0].startswith('- 2026-12-24 · PARSE-S1 ')
    assert 'Newest entry 2026-12-24' in page
    assert 'Generated 2026-12-25 17:40' in page
    assert 'UTC-03:00' in page
    assert '## Changed since 2026-12-19' in page

    clock.set('2026-12-25T02:30')
    page = _render(root)

    assert 'Generated 2026-12-24 23:30' in page
    assert '## Changed since 2026-12-18' in page


# Waiting for you


def _six_decisions(root: Path) -> list[str]:
    """Six open decisions, returned in the order the page must give them."""
    disk = _Disk(root)
    series = disk.series('2026-11-03T09:00', 'Tokenizer')
    risk = 'Two copies can differ.'
    other_late = disk.decision('2026-12-01T09:00', 'Question one')
    risk_late = disk.decision('2026-12-10T09:00', 'Question two', risk=risk)
    block_late = disk.decision('2026-12-12T09:00', 'Question three', blocks=[series])
    risk_early = disk.decision(
        '2026-12-13T09:00', 'Question four', risk=risk, happened_on='2026-11-05'
    )
    block_early = disk.decision(
        '2026-12-14T09:00', 'Question five', blocks=[series], happened_on='2026-11-20'
    )
    other_early = disk.decision('2026-12-15T09:00', 'Question six', happened_on='2026-11-01')
    return [block_early, block_late, risk_early, risk_late, other_early, other_late]


def test_decisions_wait_in_the_order_of_what_waiting_costs(root: Path, clock: _Clock) -> None:
    order = _six_decisions(root)

    section = _section(_render(root), '## Waiting for you')

    found = [re.match(r'(### |- )(PARSE-D\d+) ', line) for line in section]
    printed = [(match.group(1), match.group(2)) for match in found if match]
    assert [code for _, code in printed] == order
    assert [form for form, _ in printed] == ['### '] * 3 + ['- '] * 3, 'three in full by default'


def test_the_number_of_decisions_in_full_is_a_rule(root: Path, clock: _Clock) -> None:
    order = _six_decisions(root)
    _rules(root, {'full_decisions': 5})

    page = _render(root)

    assert re.findall(r'^### (PARSE-D\d+) ', page, re.MULTILINE) == order[:5]
    _line(_section(page, '### Also open'), f'- {order[5]} ')


def test_the_full_form_prints_what_the_entry_holds_as_it_was_written(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    context = 'Use <name> and *stars*, or a_plain_word & more.'
    code = disk.decision('2026-12-20T09:00', 'Place of the cache', context=context)

    lines = _full_form(_render(root), code).splitlines()

    assert f'- {context}' in lines
    assert '- Example: A cold start reads it once.' in lines
    assert '- (a) Keep it beside the source.' in lines
    assert '- (b) Move it to the build folder.' in lines
    assert '- Recommended: (a). Nothing has to move.' in lines
    assert '- If it waits: The folder stays as it is.' in lines
    text = '\n'.join(lines)
    assert 'Words used' not in text, 'the decision lists no words'
    assert 'Risk while it waits' not in text, 'the decision names no risk'
    assert 'Blocks' not in text, 'the decision blocks nothing'


def test_the_full_form_says_when_nothing_is_recommended(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    code = disk.decision(
        '2026-12-20T09:00',
        'Place of the cache',
        recommendation={'option': 'none', 'reason': 'Both cost the same.'},
    )

    lines = _full_form(_render(root), code).splitlines()

    said = [line for line in lines if 'recommend' in line.lower()]
    assert len(said) == 1
    assert '(a)' not in said[0]
    assert '(b)' not in said[0]


def test_the_full_form_says_where_it_was_first_asked(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    cites = {'document': 'docs/specs/cache.md', 'label': 'open question 4'}
    code = disk.decision('2026-12-20T09:00', 'Place of the cache', cites=cites)

    first = _full_form(_render(root), code).splitlines()[2]

    assert first.startswith('- First asked 2026-12-20')
    assert 'open question 4' in first
    assert 'docs/specs/cache.md' in first


def test_the_short_form_holds_its_parts_in_order(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    series = disk.series('2026-12-01T09:00', 'Tokenizer')
    disk.decision('2026-12-02T09:00', 'Question one', blocks=[series])
    code = disk.decision(
        '2026-12-03T09:00',
        'Question two',
        blocks=[series],
        risk='Two copies can differ.',
        cites={'document': 'docs/specs/cache.md', 'label': 'open question 4'},
    )
    _rules(root, {'full_decisions': 1})

    line = _line(_section(_render(root), '### Also open'), f'- {code} ')

    parts = [
        f'{code} — Question two',
        '2026-12-03',
        'open question 4',
        '(a) Keep it beside the source.',
        f'{series} — Tokenizer',
        'Two copies can differ.',
    ]
    places = [line.find(part) for part in parts]
    assert -1 not in places, line
    assert places == sorted(places), line


@pytest.mark.parametrize('returned', [False, True], ids=['open', 'returned'])
def test_a_decision_older_than_the_limit_is_marked(
    returned: bool, root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    old = disk.decision('2026-11-10T09:00', 'Question one')
    recent = disk.decision('2026-12-10T09:00', 'Question two')
    if returned:
        for code in (old, recent):
            disk.answer('2026-12-20T09:00', code, 'returned', words='What is it for?')

    def part(code: str) -> Callable[[str], str]:
        if returned:
            return lambda page: _line(_section(page, '### Returned by you'), f'- {code} ')
        return lambda page: _full_form(page, code)

    assert _is_marked(root, 'stale_days', part(old))
    assert not _is_marked(root, 'stale_days', part(recent))


def test_no_heading_is_printed_with_nothing_under_it(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    pages = [_render(root)]
    code = disk.decision('2026-12-20T09:00', 'Place of the cache')
    pages.append(_render(root))
    assert '### Also open' not in pages[-1]
    assert '### Returned by you' not in pages[-1]
    disk.answer('2026-12-21T09:00', code, 'returned', words='What is a cache?')
    pages.append(_render(root))

    for page in pages:
        lines = [line for line in page.splitlines() if line.strip()]
        for line, following in zip(lines, [*lines[1:], '# end'], strict=True):
            if line.startswith('#') and following.startswith('#'):
                level = len(line) - len(line.lstrip('#'))
                below = len(following) - len(following.lstrip('#'))
                assert below > level, f'nothing under {line!r}:\n{page}'


# Changed, next and closed, problems


def test_the_change_list_says_what_happened(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    series = disk.series('2026-12-19T09:00', 'Tokenizer')
    voided = disk.series('2026-12-19T10:00', 'Emitter')
    disk.state('2026-12-20T09:00', series, 'waiting', evidence='example/parser#7', note='No file.')
    changed = disk.decision('2026-12-20T10:00', 'Question one')
    returned = disk.decision('2026-12-20T11:00', 'Question two')
    withdrawn = disk.decision('2026-12-20T12:00', 'Question three')
    first = {'option': 'a', 'option_text': 'Keep it beside the source.', 'words': 'a'}
    second = {'option': 'b', 'option_text': 'Move it to the build folder.', 'words': 'b'}
    disk.answer('2026-12-21T09:00', changed, 'chosen', **first)
    disk.answer('2026-12-22T09:00', changed, 'chosen', **second)
    disk.answer('2026-12-23T09:00', returned, 'returned', words='What is it for?')
    disk.answer('2026-12-24T09:00', withdrawn, 'withdrawn', reason='The folder is gone.')
    disk.add('correction', '2026-12-25T09:00', replaces=voided, reason='It was opened twice.')

    changes = _changes(_render(root))
    # two series, a state, three questions, four answers and the correction
    assert len(changes) == 11, 'one item per entry of the window, that of the voided series too'

    def one(day: str, code: str) -> str:
        return _line(changes, f'- {day} · {code} — {disk.names[code]}')

    state = one('2026-12-20', series)
    assert 'waiting' in state
    assert 'example/parser#7' in state
    assert 'No file.' in state
    assert one('2026-12-19', series).endswith(': series opened.')
    assert one('2026-12-20', changed).endswith(': asked.')
    answer = one('2026-12-21', changed)
    assert answer.endswith(': answered, (a) Keep it beside the source.')
    change = one('2026-12-22', changed)
    assert 'Move it to the build folder.' in change
    assert ': answered, (b)' not in change, 'a change of answer is said to be one'
    assert one('2026-12-23', returned).endswith(': returned by you.')
    assert one('2026-12-24', withdrawn).endswith(': withdrawn. The folder is gone.')
    correction = _line(changes, '- 2026-12-25 · ')
    assert f'{voided} — Emitter' in correction
    assert 'It was opened twice.' in correction
    assert [line[2:12] for line in changes] == sorted((c[2:12] for c in changes), reverse=True)


def test_the_change_list_stops_at_its_limit_and_counts_the_rest(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    series = disk.series('2026-11-03T09:00', 'Tokenizer')
    for number in range(1, 21):
        disk.state(f'2026-12-22T10:{number:02d}', series, 'active', note=f'Step {number}.')
    disk.add('term', '2026-12-23T09:00', code='G-14', name='A rule', where='docs/grammar.md')

    for limit, page in ((15, _render(root)), (4, _limited(root, 4))):
        changes = _changes(page)
        assert len(changes) == limit
        assert changes[0].endswith('Step 20.')
        assert changes[-1].endswith(f'Step {21 - limit}.')
        last = [line for line in _section(page, '## Changed since') if line.strip()][-1]
        assert not last.startswith('- ')
        assert 'keel status PARSE --all' in last
        assert {2, 20 - limit} <= {int(number) for number in re.findall(r'\d+', last)}, last


def _limited(root: Path, limit: int) -> str:
    _rules(root, {'changed_max_lines': limit})
    return _render(root)


def test_the_window_of_the_change_list_counts_today(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    disk.series('2026-12-24T23:59', 'Tokenizer')
    disk.series('2026-12-25T00:01', 'Emitter')
    _rules(root, {'changed_window_days': 1})

    page = _render(root)

    assert '## Changed since 2026-12-25' in page
    changes = _changes(page)
    assert len(changes) == 1
    assert 'PARSE-S2 — Emitter' in changes[0]


def test_planned_series_are_listed_and_closed_ones_are_counted(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    codes = [disk.series(f'2026-11-03T0{n}:00', f'Part {n}') for n in range(1, 6)]
    disk.state('2026-11-04T01:00', codes[0], 'done')
    disk.state('2026-11-04T02:00', codes[1], 'done')
    disk.state('2026-11-04T03:00', codes[2], 'dropped', note='Not needed.')

    lines = [line for line in _section(_render(root), '## Next and closed') if line.strip()]

    assert lines[:2] == [
        '- PARSE-S4 — Part 4: the Part 4 part.',
        '- PARSE-S5 — Part 5: the Part 5 part.',
    ]
    assert len(lines) == 3
    assert 'Done: 2. Dropped: 1.' in lines[2]
    assert 'keel status PARSE --all' in lines[2]


def test_a_problem_is_counted_in_the_title_and_listed_last_with_its_repair(
    root: Path, clock: _Clock
) -> None:
    disk = _Disk(root)
    disk.series('2026-12-20T09:00', 'Tokenizer')
    assert 'problem' not in _render(root).lower()
    stem = '20261221T090000000Z-state-0badf00d'
    (disk.entries / f'{stem}.json').write_bytes(b'{"schema": ')

    page = _render(root)

    title = page.split('## What it is', 1)[0]
    counted = [line for line in title.splitlines() if 'problem' in line.lower()]
    assert len(counted) == 1
    assert re.search(r'\b1\b', counted[0]), counted[0]
    after = page.split('## Next and closed', 1)[1]
    named = [line for line in after.splitlines() if stem in line]
    assert len(named) == 1
    assert named[0].startswith('- ')
    assert 'correction' in named[0]
    assert stem not in page.split('## Next and closed', 1)[0]


# Several writers


_WRITER = """\
import sys

from keel.cli import main

print('ready', flush=True)
sys.stdin.readline()
sys.argv = ['keel', 'record', 'PARSE', 'decision', '--from', sys.argv[1], '--by', 'writer']
main()
"""


def _same_page(one: str, other: str) -> bool:
    """Whether two pages are equal but for the generated line.

    Renders on two sides of a midnight differ in the first day of the change list as well.
    """
    days = [re.findall(r'^- Generated (\S+) ', page, re.MULTILINE) for page in (one, other)]
    varying = ('- Generated ',) if days[0] == days[1] else ('- Generated ', '## Changed since ')
    kept = [
        [line for line in page.splitlines() if not line.startswith(varying)]
        for page in (one, other)
    ]
    return kept[0] == kept[1]


def test_forty_writers_leave_a_page_that_equals_a_fresh_render_or_a_warning(
    root: Path, tmp_path: Path
) -> None:
    fields = {'name': 'Parser rewrite', 'summary': 'A parser.', 'governed_by': 'docs/brief.md'}
    _ok(_record(tmp_path, 'program', fields))
    folder = root / 'PARSE'
    writers = []
    outputs = []
    try:
        for number in range(1, 41):
            source = tmp_path / f'question-{number}.json'
            source.write_text(json.dumps(_question(name=f'Question {number}')), encoding='utf-8')
            writers.append(
                subprocess.Popen(
                    [sys.executable, '-c', _WRITER, str(source)],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                )
            )
        for writer in writers:
            assert writer.stdout.readline().strip() == b'ready'
        for writer in writers:
            writer.stdin.write(b'\n')
            writer.stdin.flush()
        for writer in writers:
            output, _ = writer.communicate(timeout=300)
            outputs.append(output.decode('utf-8'))
    finally:
        for writer in writers:
            if writer.poll() is None:
                writer.kill()
                writer.communicate()

    assert [writer.returncode for writer in writers] == [0] * 40, '\n'.join(outputs)
    assert len(list((folder / 'entries').glob('*-decision-*.json'))) == 40
    left = (folder / 'STATUS.md').read_bytes().decode('utf-8')
    fresh = _render(root)
    if not _same_page(left, fresh):
        assert any(_warned(output) for output in outputs), 'a page left behind with no warning'
        assert _same_page(_render(root), fresh)
    assert '40 decisions wait for you' in fresh


def test_a_listing_that_changes_after_each_of_five_renders_ends_in_a_warning(
    root: Path, tmp_path: Path, clock: _Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    disk = _Disk(root)
    renders: list[Path] = []

    def handler(src: Path, dst: Path, replace: Callable[[], None]) -> None:
        replace()
        renders.append(src)
        number = len(renders)
        if number <= 5:
            at = f'2026-12-25T20:4{number}'
            disk.add('term', at, code=f'G-{number}', name='A rule', where='docs/grammar.md')

    _on_page_replace(monkeypatch, handler)
    result = _ok(_record(tmp_path, 'decision', _question(name='Place of the cache')))

    (ident,) = disk.stems('decision')
    assert len(renders) == 5
    _assert_one_warning(result, ident)


@pytest.mark.parametrize(
    ('arrival', 'renders'),
    [
        ('entries/20261224T090000000Z-term-0000abcd.json', 2),
        ('codes/PARSE-S9', 2),
        ('entries/.20261224T090000000Z-term-0000abcd.tmp', 1),
        ('codes/.other', 1),
    ],
)
def test_the_page_is_rendered_again_only_when_the_listing_changed(
    arrival: str, renders: int, root: Path, clock: _Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    disk = _Disk(root)
    entry = {
        'schema': 'work-register/v1',
        'id': '20261224T090000000Z-term-0000abcd',
        'kind': 'term',
        'program': 'PARSE',
        'by': 'zed',
        'code': 'G-14',
        'name': 'A rule',
        'where': 'docs/grammar.md',
    }
    replaces: list[Path] = []

    def handler(src: Path, dst: Path, replace: Callable[[], None]) -> None:
        replace()
        replaces.append(src)
        if len(replaces) == 1:
            body = json.dumps(entry) if arrival.startswith('entries') else ''
            (disk.folder / arrival).write_text(body, encoding='utf-8')

    _on_page_replace(monkeypatch, handler)
    result = _ok(_keel('status', 'PARSE'))

    assert len(replaces) == renders
    assert not _warned(result.output)


def test_a_refused_replace_is_tried_again_with_a_new_fold(
    root: Path, clock: _Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    disk = _Disk(root)
    tries: list[str] = []

    def handler(src: Path, dst: Path, replace: Callable[[], None]) -> None:
        tries.append(src.read_bytes().decode('utf-8'))
        if len(tries) == 1:
            disk.series('2026-12-25T20:00', 'Emitter')
            raise PermissionError(13, 'held by another program', str(dst))
        replace()

    _on_page_replace(monkeypatch, handler)
    result = _ok(_keel('status', 'PARSE'))

    assert len(tries) == 2
    assert 'PARSE-S1 — Emitter' not in tries[0]
    assert 'PARSE-S1 — Emitter' in tries[1]
    assert not _warned(result.output)


@pytest.mark.parametrize('command', ['record', 'status'])
def test_a_page_that_cannot_be_replaced_is_a_warning_and_no_failure(
    command: str, root: Path, tmp_path: Path, clock: _Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    disk = _Disk(root)
    before = _render(root)
    tries: list[Path] = []

    def handler(src: Path, dst: Path, replace: Callable[[], None]) -> None:
        tries.append(src)
        raise PermissionError(13, 'held by another program', str(dst))

    _on_page_replace(monkeypatch, handler)
    if command == 'record':
        result = _record(tmp_path, 'decision', _question(name='Place of the cache'))
    else:
        result = _keel('status', 'PARSE')

    _ok(result)
    recorded = disk.stems('decision')
    assert len(recorded) == (1 if command == 'record' else 0)
    _assert_one_warning(result, *recorded)
    assert len(tries) >= 2, 'a refused replace is tried again'
    assert disk.page.read_bytes().decode('utf-8') == before
    assert not [path.name for path in disk.folder.iterdir() if path.name.startswith('.')]


_HOLDER = """\
import sys

with open(sys.argv[1], 'rb'):
    print('held', flush=True)
    sys.stdin.readline()
"""


@pytest.fixture
def hold(root: Path) -> Iterator[Callable[[Path], Callable[[], None]]]:
    """Hold a file open from a child process; the call returns what lets it go."""
    children: list[subprocess.Popen[bytes]] = []

    def start(path: Path) -> Callable[[], None]:
        child = subprocess.Popen(
            [sys.executable, '-c', _HOLDER, str(path)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        children.append(child)
        assert child.stdout.readline().strip() == b'held'

        def release() -> None:
            with contextlib.suppress(OSError, ValueError):
                child.stdin.write(b'\n')
                child.stdin.flush()

        return release

    yield start
    for child in children:
        child.kill()
        child.communicate()


def _count_refusals(monkeypatch: pytest.MonkeyPatch, on_first: Callable[[], None]) -> list[Path]:
    """Collect the replaces of the page that Windows itself refuses."""
    refused: list[Path] = []

    def handler(src: Path, dst: Path, replace: Callable[[], None]) -> None:
        try:
            replace()
        except PermissionError:
            refused.append(src)
            if len(refused) == 1:
                on_first()
            raise

    _on_page_replace(monkeypatch, handler)
    return refused


windows_only = pytest.mark.skipif(
    sys.platform != 'win32', reason='only Windows refuses to replace a file another process holds'
)


@windows_only
def test_a_page_held_for_less_than_two_seconds_is_replaced(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, hold
) -> None:
    disk = _Disk(root)
    _render(root)
    release = hold(disk.page)
    refused = _count_refusals(monkeypatch, release)

    result = _ok(_record(tmp_path, 'decision', _question(name='Place of the cache')))

    assert refused, 'the child process did not hold the page'
    assert not _warned(result.output)
    assert 'PARSE-D1 — Place of the cache' in disk.page.read_bytes().decode('utf-8')
    assert len(disk.stems('decision')) == 1


@windows_only
@pytest.mark.parametrize('command', ['record', 'status'])
def test_a_page_held_for_longer_is_a_warning_and_the_command_exits_as_it_would(
    command: str, root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, hold
) -> None:
    disk = _Disk(root)
    before = _render(root)
    disk.series('2026-12-20T09:00', 'Tokenizer')
    release = hold(disk.page)
    refused = _count_refusals(monkeypatch, lambda: None)

    if command == 'record':
        result = _record(tmp_path, 'decision', _question(name='Place of the cache'))
    else:
        result = _keel('status', 'PARSE')

    _ok(result)
    assert len(refused) >= 2, 'a refused replace is tried again'
    recorded = disk.stems('decision')
    assert len(recorded) == (1 if command == 'record' else 0)
    _assert_one_warning(result, *recorded)
    assert disk.page.read_bytes().decode('utf-8') == before

    release()
    assert not _warned(_ok(_keel('status', 'PARSE')).output)
    assert 'PARSE-S1 — Tokenizer' in disk.page.read_bytes().decode('utf-8')


# The long form and the list of programs


def test_all_lists_every_series_change_and_decision_and_writes_nothing(
    root: Path, clock: _Clock
) -> None:
    disk = _large_register(root)
    disk.add('term', '2026-12-25T19:00', code='G-14', name='A rule', where='docs/grammar.md')
    entries = len(disk.stems()) - len(disk.stems('term'))
    disk.page.write_bytes(b'kept as it was\n')

    lines = _ok(_keel('status', 'PARSE', '--all')).stdout.splitlines()

    assert disk.page.read_bytes() == b'kept as it was\n'
    assert not [path for path in disk.folder.iterdir() if path.name.startswith('.')]
    changes = [line for line in lines if CHANGE_LINE.match(line)]
    assert len(changes) == entries, 'every entry but the terms, with no window and no limit'
    assert lines.count('- (b) Move it to the build folder.') == 10, 'each open decision in full'
    states = ['done'] * 12 + ['dropped'] + ['active'] * 2 + ['waiting'] + ['planned'] * 4
    for number, state in enumerate(states, start=1):
        assert _says_state(lines, f'PARSE-S{number}', state), f'PARSE-S{number} is not {state}'


def test_all_ends_with_the_reference_line(root: Path, clock: _Clock) -> None:
    disk = _Disk(root)
    disk.series('2026-12-01T09:00', 'Tokenizer')

    lines = _ok(_keel('status', 'PARSE', '--all')).stdout.splitlines()

    _assert_reference_line(
        [line for line in lines if line.strip()][-1], disk.page, 'PARSE', 'Parser rewrite'
    )


def test_all_without_a_program_exits_2_and_says_to_name_one(root: Path, clock: _Clock) -> None:
    _Disk(root)

    result = _keel('status', '--all')

    assert result.exit_code == 2
    assert 'program' in result.output.lower()
    assert 'Parser rewrite' not in result.output, 'nothing is listed'


def _says_state(lines: list[str], code: str, state: str) -> bool:
    """Whether an item that names `code`, outside the change list, gives its state and a date."""
    for index, line in enumerate(lines):
        if CHANGE_LINE.match(line) or not re.search(rf'\b{code}\b', line):
            continue
        item = [line]
        for nested in lines[index + 1 :]:
            if not nested.startswith(' '):
                break
            item.append(nested)
        text = '\n'.join(item)
        if state in text.lower() and re.search(r'\d{4}-\d{2}-\d{2}', text):
            return True
    return False


def _busy_program(root: Path) -> _Disk:
    """One active series, two waiting, three planned, four done; five open decisions."""
    disk = _Disk(root)
    codes = [disk.series(f'2026-11-03T{n:02d}:00', f'Part {"abcdefghij"[n]}') for n in range(10)]
    disk.state('2026-11-04T09:00', codes[0], 'active')
    for code in codes[1:3]:
        disk.state('2026-11-04T10:00', code, 'waiting', note='No grammar yet.')
    for code in codes[6:]:
        disk.state('2026-11-04T11:00', code, 'done')
    disk.decision('2026-12-01T09:00', 'Question one')
    disk.decision('2026-12-02T09:00', 'Question two', risk='Two copies can differ.')
    disk.decision('2026-12-03T09:00', 'Question three', blocks=[codes[1]])
    disk.decision('2026-12-04T09:00', 'Question four')
    disk.decision('2026-12-05T09:00', 'Question five', risk='Two copies can differ.')
    returned = disk.decision('2026-12-06T09:00', 'Question six')
    disk.answer('2026-12-07T09:00', returned, 'returned', words='What is it for?')
    return disk


def test_status_with_no_program_lists_what_waits_in_each(root: Path, clock: _Clock) -> None:
    _busy_program(root)
    idle = _Disk(root, prefix='IDLE', name='Old importer')
    closed = idle.series('2026-11-03T09:00', 'Reader')
    idle.state('2026-11-04T09:00', closed, 'done')
    alpha = _Disk(root, prefix='ALPHA', name='Report export')
    alpha.series('2026-11-03T09:00', 'Layout')
    alpha.decision('2026-12-01T09:00', 'Size of the page')
    _rules(root, {'full_decisions': 1})
    short = [line for line in _section(_render(root), '### Also open') if line.startswith('- ')]

    output = _ok(_keel('status')).stdout

    lines = [line for line in output.splitlines() if line.strip()]
    heads = [
        next(i for i, line in enumerate(lines) if prefix in line and name in line)
        for prefix, name in (('ALPHA', 'Report export'), ('PARSE', 'Parser rewrite'))
    ]
    assert heads == sorted(heads), 'the programs come in the order of their prefixes'
    counts = re.findall(r'\d+', lines[heads[1]])
    assert [int(count) for count in counts[:5]] == [1, 2, 3, 4, 5], lines[heads[1]]
    assert any('ALPHA-D1 — Size of the page' in line for line in lines[heads[0] : heads[1]])
    under = '\n'.join(lines[heads[1] + 1 : -1])
    order = ['PARSE-D3', 'PARSE-D2', 'PARSE-D5', 'PARSE-D1', 'PARSE-D4']
    places = [under.find(f'{code} — ') for code in order]
    assert -1 not in places, under
    assert places == sorted(places), under
    assert len(short) == 4
    for line in short:
        assert line.removeprefix('- ') in under
    assert 'PARSE-D6 — Question six' in under
    assert 'IDLE' in lines[-1]
    assert not [line for line in lines[:-1] if 'IDLE' in line], 'an idle program is only named'


def test_status_with_no_program_carries_the_quiet_mark(root: Path, clock: _Clock) -> None:
    _busy_program(root)
    _rules(root, {'quiet_days': NEVER})
    unmarked = _ok(_keel('status')).stdout.splitlines()
    _rules(root)
    marked = _ok(_keel('status')).stdout.splitlines()

    added = [line for line in marked if line not in unmarked]
    assert added, 'the active series has had no entry for more than seven days'
    assert any('PARSE-S1 — Part a' in line for line in added)


# Exit codes, the module and the reference


@pytest.mark.parametrize('arguments', [(), ('PARSE',), ('PARSE', '--all')])
def test_status_exits_2_when_the_register_is_off(
    arguments: tuple[str, ...], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv('KEEL_WORK_REGISTER', 'off')

    result = _keel('status', *arguments)

    assert result.exit_code == 2
    assert 'KEEL_WORK_REGISTER' in result.output


@pytest.mark.parametrize('arguments', [(), ('PARSE',)])
def test_status_exits_2_when_the_root_is_missing_and_does_not_create_it(
    arguments: tuple[str, ...], root: Path
) -> None:
    result = _keel('status', *arguments)

    assert result.exit_code == 2
    assert result.output.strip()
    assert not root.exists()


def test_status_exits_2_when_the_program_is_missing(root: Path) -> None:
    _Disk(root)

    result = _keel('status', 'OTHER')

    assert result.exit_code == 2
    assert 'OTHER' in result.output
    assert not (root / 'OTHER').exists()


def test_the_renderer_reads_no_file_and_no_clock_and_prints_nothing() -> None:
    path = ROOT / 'src' / 'keel' / 'work_status.py'
    assert path.is_file(), 'src/keel/work_status.py does not exist'
    tree = ast.parse(path.read_text(encoding='utf-8'))

    imported = set()
    called = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split('.')[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or '').split('.')[0])
        elif isinstance(node, ast.Call):
            called.add(getattr(node.func, 'attr', getattr(node.func, 'id', '')))
    assert not imported & {'typer', 'subprocess', 'time'}
    assert not called & {
        'echo',
        'now',
        'open',
        'print',
        'read_bytes',
        'read_text',
        'today',
        'utcnow',
        'write_bytes',
        'write_text',
    }


def test_the_cli_reference_names_the_command() -> None:
    assert 'keel status' in CLI_REFERENCE.read_text(encoding='utf-8')
