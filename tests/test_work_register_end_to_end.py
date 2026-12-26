"""The work register from end to end: the problem it exists for, reproduced.

A person who follows a program asks how it stands. Starting from an empty root, one program, three
series and six decisions are recorded through `keel record` alone; then one page has to say what
the program is, what runs now, what waits for the owner and in which order, and what changed, and
`keel legend --for` has to find every code that page prints.

The commands run on the system's clock, so nothing here asserts today's date.
"""

import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from keel.cli import app

runner = CliRunner()

CODE = re.compile(r'\bPARSE-[SD]\d+\b')

SUMMARY = 'Replaces the hand-written parser by a generated one, in three series.'
GOVERNED_BY = 'docs/specs/2026-11-02-parser-rewrite-brief.md'

NAMES = {
    'PARSE-S1': 'Grammar file',
    'PARSE-S2': 'Tokenizer',
    'PARSE-S3': 'Emitter',
    'PARSE-D1': 'Format of the grammar file',
    'PARSE-D2': 'Name of the package',
    'PARSE-D3': 'Layout of the cache',
    'PARSE-D4': 'Name of the test folder',
    'PARSE-D5': 'Target of the emitter',
    'PARSE-D6': 'Which grammar the tokenizer follows',
}


def _decision(code: str, **more) -> dict:
    return {
        'name': NAMES[code],
        'context': f'One thing is settled here: {NAMES[code][0].lower()}{NAMES[code][1:]}.',
        'example': 'The old one accepts a trailing comma and the new one does not.',
        'terms': [],
        'options': [
            {'label': 'a', 'text': f'Keep what {code[-2:]} describes today.'},
            {'label': 'b', 'text': f'Change what {code[-2:]} describes now.'},
        ],
        'recommendation': {'option': 'a', 'reason': 'Nothing breaks today.'},
        'if_it_waits': 'The next task starts on the old form.',
        **more,
    }


# In writing order. The four decisions left open are asked in the reverse of the order in which
# they have to be printed, so that neither the order of writing nor the order of the codes passes.
RECORDS: list[tuple[str, str | None, dict]] = [
    (
        'program',
        None,
        {'name': 'Parser rewrite', 'summary': SUMMARY, 'governed_by': GOVERNED_BY},
    ),
    (
        'series',
        'PARSE-S1',
        {'name': NAMES['PARSE-S1'], 'summary': 'the grammar written down in one file.'},
    ),
    (
        'series',
        'PARSE-S2',
        {'name': NAMES['PARSE-S2'], 'summary': 'the tokenizer generated from the grammar file.'},
    ),
    (
        'series',
        'PARSE-S3',
        {'name': NAMES['PARSE-S3'], 'summary': 'the code emitter for the new tree.'},
    ),
    ('decision', 'PARSE-D1', _decision('PARSE-D1', happened_on='2026-11-05')),
    ('decision', 'PARSE-D2', _decision('PARSE-D2', happened_on='2026-11-06')),
    ('decision', 'PARSE-D3', _decision('PARSE-D3', happened_on='2026-11-20')),
    ('decision', 'PARSE-D4', _decision('PARSE-D4', happened_on='2026-11-10')),
    (
        'decision',
        'PARSE-D5',
        _decision('PARSE-D5', happened_on='2026-11-25', risk='The old tree gains new callers.'),
    ),
    (
        'decision',
        'PARSE-D6',
        _decision('PARSE-D6', happened_on='2026-12-01', blocks=['PARSE-S2']),
    ),
    ('state', None, {'series': 'PARSE-S1', 'state': 'done', 'evidence': 'example/parser#12'}),
    ('state', None, {'series': 'PARSE-S2', 'state': 'active', 'evidence': 'example/parser#41'}),
    (
        'answer',
        None,
        {
            'decision': 'PARSE-D1',
            'outcome': 'chosen',
            'option': 'b',
            'words': 'Pode mudar já; não há razão para esperar.',
        },
    ),
    (
        'answer',
        None,
        {'decision': 'PARSE-D2', 'outcome': 'withdrawn', 'reason': 'The package was removed.'},
    ),
]
OPEN_IN_ORDER = ['PARSE-D6', 'PARSE-D5', 'PARSE-D4', 'PARSE-D3']


def _record_the_program(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Record everything through the command, from a root that does not exist yet."""
    root = tmp_path / 'register'
    assert not root.exists()
    monkeypatch.setenv('KEEL_WORK_REGISTER', str(root))
    for number, (kind, code, fields) in enumerate(RECORDS):
        source = tmp_path / f'{number:02}-{kind}.json'
        source.write_bytes(json.dumps(fields, ensure_ascii=False).encode('utf-8'))
        result = runner.invoke(
            app, ['record', 'PARSE', kind, '--from', str(source), '--by', 'parser session']
        )
        assert result.exit_code == 0, f'{source.name}: {result.output}'
        if code is not None:
            assert code in result.stdout
    assert len(list((root / 'PARSE' / 'entries').glob('*.json'))) == len(RECORDS)
    return root


def _page(root: Path) -> str:
    """The page `keel status PARSE` prints, which is the one it stores."""
    result = runner.invoke(app, ['status', 'PARSE'])
    assert result.exit_code == 0, result.output
    page = (root / 'PARSE' / 'STATUS.md').read_text(encoding='utf-8')
    assert page.strip() in result.stdout
    return page


def _part(page: str, heading: str) -> str:
    """The text under the second-level heading that starts with HEADING."""
    parts = re.split(r'^## ', page, flags=re.MULTILINE)[1:]
    found = [part for part in parts if part.startswith(heading)]
    assert len(found) == 1, f'{heading!r} heads {len(found)} parts of the page'
    return found[0].partition('\n')[2]


def test_the_page_says_what_the_program_is_and_what_runs_now(tmp_path, monkeypatch) -> None:
    page = _page(_record_the_program(tmp_path, monkeypatch))

    assert page.startswith('# Parser rewrite (PARSE)\n')
    assert '3 series: 1 done, 1 active, 1 planned' in page
    what_it_is = _part(page, 'What it is')
    assert SUMMARY in what_it_is
    assert GOVERNED_BY in what_it_is

    now = _part(page, 'Now')
    items = [line for line in now.splitlines() if line.startswith('- ')]
    assert len(items) == 1, items
    assert 'PARSE-S2' in items[0]
    assert NAMES['PARSE-S2'] in items[0]
    assert 'the tokenizer generated from the grammar file.' in items[0]
    assert 'example/parser#41' in now
    assert any('PARSE-D6' in line and NAMES['PARSE-D6'] in line for line in now.splitlines())


def test_the_page_says_what_waits_for_the_owner_and_in_which_order(tmp_path, monkeypatch) -> None:
    page = _page(_record_the_program(tmp_path, monkeypatch))

    assert '4 decisions wait for you, 1 blocks work' in page
    waiting = _part(page, 'Waiting for you')
    printed = list(dict.fromkeys(re.findall(r'\bPARSE-D\d+\b', waiting)))
    assert printed == OPEN_IN_ORDER
    # the first three in full, by default, and the fourth in one line
    headed = re.findall(r'^### (PARSE-D\d+) ', waiting, flags=re.MULTILINE)
    assert headed == OPEN_IN_ORDER[:3]


def test_the_page_says_what_changed(tmp_path, monkeypatch) -> None:
    page = _page(_record_the_program(tmp_path, monkeypatch))

    changed = [line for line in _part(page, 'Changed since').splitlines() if line.startswith('- ')]
    for code, name in NAMES.items():
        happened = 'series opened' if code.startswith('PARSE-S') else 'asked'
        assert any(code in line and name in line and happened in line for line in changed), code
    assert any('PARSE-S1' in line and 'example/parser#12' in line for line in changed)
    assert any('PARSE-S2' in line and 'example/parser#41' in line for line in changed)
    assert any('PARSE-D1' in line and 'Change what D1 describes now.' in line for line in changed)
    # newest first: the last entry recorded opens the list
    assert 'PARSE-D2' in changed[0]
    assert 'The package was removed.' in changed[0]


def test_the_legend_finds_every_code_the_page_prints(tmp_path, monkeypatch) -> None:
    root = _record_the_program(tmp_path, monkeypatch)
    cited = set(CODE.findall(_page(root)))
    assert cited == set(NAMES)

    result = runner.invoke(app, ['legend', '--for', str(root / 'PARSE' / 'STATUS.md')])

    # exit 1 would say that a code of the page is not in the register
    assert result.exit_code == 0, result.output
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    led_by = [found.group() for line in lines if (found := CODE.search(line))]
    assert sorted(led_by) == sorted(NAMES)
    for code, name in NAMES.items():
        assert any(code in line and name in line for line in lines), code
    assert CODE.search(lines[-1]) is None
