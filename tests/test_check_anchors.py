"""`keel check-anchors`: the anchor findings of a spec, read-only, for a project's CI (SW67a).

Certified specs' anchors rot after merges nobody gates, and the anchor checks ran only inside
`check-ready`, which a CI job cannot bind (it records a ledger line and demands a certification).
The command runs the anchor family on each spec and prints what it finds. It holds three
contracts, each pinned here:

- it reports exactly the A6, A11, A12, W3, W6 and W12 findings `check-ready --structure-only`
  reports on the same spec: the same masking of fenced examples, the fold ledger and waived
  anchors, and none of the other arms (R1 is a fold-ledger finding that is not an anchor);
- it exits 0 when every spec was read, findings or not, and 2 when one cannot be, so drift
  reports without failing a merge;
- it writes no gate-ledger line and does not run B1.
"""

import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from keel.check_ready import check_spec_ready
from keel.cli import _ANCHOR_FINDINGS, app

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]
ANCHOR_CHECKS = frozenset({'A6', 'A11', 'A12', 'W3', 'W6', 'W12'})

MODULE = 'def moved_on():\n    pass\n'

# A single-change spec: a stale prose anchor (A6), a stale example inside a fence, which is
# illustrative and masked, a waived anchor to a file that does not exist, and a fold ledger whose
# rows are stale (A12 and W6), beside a non-anchor defect (a `TBD` placeholder, A3).
SPEC = """# Spec - anchors

- **Kind:** single-change

## Numbered sections

### §1 Cite code

The function is at `src/mod.py:1` `def original():` today, and `src/mod.py:2` `pass` still.
The rest is TBD.

```
An example anchor, stale on purpose: `src/mod.py:1` `def never_there():`
```

The waived citation is `missing/mod.py:9`.
Acceptance criterion: the citation still describes the code after other merges.

## Anchor waivers

| Anchor | Reason |
|---|---|
| `missing/mod.py:9` | the module lives in a repository this gate cannot read |

## Pre-mortem certification

- **Verdict:** CERTIFIED
- **Folded in:** FM-1, FM-2, FM-3

### Fold ledger

| Finding | Target section | artifact:line | Confirmed |
|---|---|---|---|
| FM-1 | §1 | `src/mod.py:1` `def original():` | yes |
| FM-2 | §1 | `src/mod.py:1-2` `def original():` | yes |
| FM-3 | §1 | `src/mod.py:2` `pass` | yes |
"""


def _git(repo: Path, *args: str) -> None:
    identity = ('-c', 'user.email=t@example.invalid', '-c', 'user.name=test')
    subprocess.run(['git', '-C', str(repo), *identity, *args], capture_output=True, check=True)


def _repo(tmp_path: Path) -> Path:
    (tmp_path / '.git').mkdir()
    (tmp_path / 'src').mkdir()
    (tmp_path / 'src' / 'mod.py').write_text(MODULE, encoding='utf-8')
    return tmp_path


def _spec(repo: Path, text: str, name: str = 'spec.md') -> Path:
    path = repo / name
    path.write_text(text, encoding='utf-8')
    return path


def _anchor_findings(spec: Path) -> list[tuple[str, str]]:
    """(check, where-or-message) of the anchor findings check-ready --structure-only reports."""
    result = check_spec_ready(spec, structure_only=True)
    return sorted(
        [(v.check, v.where) for v in result.violations if v.check in ANCHOR_CHECKS]
        + [(w.check, w.message) for w in result.warnings if w.check in ANCHOR_CHECKS]
    )


def _reported(output: str, spec: Path) -> list[str]:
    """The finding lines of the command's output: the ones that open with the spec's path."""
    return [
        line
        for line in output.splitlines()
        if line.startswith(f'{spec}: ') and 'no anchor' not in line
    ]


@pytest.fixture(autouse=True)
def _ledger(tmp_path, monkeypatch):
    path = tmp_path.parent / f'{tmp_path.name}-ledger.jsonl'
    monkeypatch.setenv('KEEL_GATE_LEDGER', str(path))
    return path


def _assert_reports_exactly(spec: Path, must_include: set[str]) -> None:
    """The command's finding lines are check-ready --structure-only's anchor findings, no more."""
    expected = _anchor_findings(spec)
    # The fixture is only evidence if it has something to find, in the arms the contract names.
    assert {check for check, _ in expected} >= must_include, expected
    result = runner.invoke(app, ['check-anchors', str(spec)])
    assert result.exit_code == 0, result.output
    lines = _reported(result.output, spec)
    assert len(lines) == len(expected), (lines, expected)
    # Each finding carries its check id and its coordinate (a violation's `where`, or the
    # warning's own prose, which names it).
    for check, where in expected:
        assert any(
            f': {check}' in line and where.removeprefix('WARN: ') in line for line in lines
        ), (check, where, lines)


def test_reports_exactly_the_anchor_findings_of_check_ready_structure_only(tmp_path):
    repo = _repo(tmp_path)
    spec = _spec(repo, SPEC)
    _assert_reports_exactly(spec, {'A6', 'A12'})


# The warnings half of the family and A11, which SPEC does not reach: a basename-only anchor
# (W3), a fold-ledger row whose strong snippet sits on another line (W6), and a range anchor that
# stops inside a bracket (A11).
BRACKETS = 'VALUES = (' + chr(10) + '    1,' + chr(10) + '    2,' + chr(10) + ')' + chr(10)
WARNING_SPEC = """# Spec - anchors

- **Kind:** single-change

## Numbered sections

### §1 Cite code

The helper at `mod.py:2` `pass` is found by its basename only. The table opens at
`src/brackets.py:1-2`.
Acceptance criterion: the citations still describe the code.

## Pre-mortem certification

- **Verdict:** CERTIFIED
- **Folded in:** FM-1

### Fold ledger

| Finding | Target section | artifact:line | Confirmed |
|---|---|---|---|
| FM-1 | §1 | `src/mod.py:2` `def moved_on():` | yes |
"""


def _warning_repo(tmp_path: Path) -> Path:
    repo = _repo(tmp_path)
    (repo / 'src' / 'brackets.py').write_text(BRACKETS, encoding='utf-8')
    return repo


def test_reports_the_warnings_and_a11_check_ready_structure_only_reports(tmp_path):
    spec = _spec(_warning_repo(tmp_path), WARNING_SPEC)
    _assert_reports_exactly(spec, {'A11', 'W3', 'W6'})


def test_reports_w12_from_a_linked_worktree_as_check_ready_does(tmp_path):
    root = tmp_path / 'root'
    sibling = root / 'sib' / 'src' / 'mod.py'
    sibling.parent.mkdir(parents=True)
    sibling.write_text(MODULE, encoding='utf-8')
    main = root / 'main'
    main.mkdir()
    _git(main, 'init', '-q')
    _git(main, 'commit', '-q', '--allow-empty', '-m', 'one')
    worktree = main / '.claude' / 'worktrees' / 'wt'
    _git(main, 'worktree', 'add', '-q', '-b', 'wt', str(worktree))
    body = SPEC.split('## Anchor waivers')[0].replace(
        'The rest is TBD.', 'The sibling is `../sib/src/mod.py:1` `def moved_on():`.'
    )
    spec = _spec(worktree, body.replace('src/mod.py', '../sib/src/mod.py'))
    _assert_reports_exactly(spec, {'W12'})


def test_the_family_the_command_filters_on_is_the_one_the_spec_names():
    assert _ANCHOR_FINDINGS == ANCHOR_CHECKS


def test_masks_what_check_ready_masks(tmp_path):
    repo = _repo(tmp_path)
    spec = _spec(repo, SPEC)
    result = runner.invoke(app, ['check-anchors', str(spec)])
    out = result.output
    assert result.exit_code == 0 and _reported(out, spec), out
    assert 'def never_there' not in out, 'a fenced example anchor was read as live'
    assert 'missing/mod.py:9' not in out, 'a waived anchor was reported'
    # The ledger's rows are A12's: A6 does not read them a second time.
    ledger_a6 = [line for line in out.splitlines() if ': A6' in line and 'Fold ledger' in line]
    assert not ledger_a6, ledger_a6


def test_a_stale_fenced_example_is_not_a_finding(tmp_path):
    repo = _repo(tmp_path)
    live = (
        'The function is at `src/mod.py:1` `def original():` today, '
        'and `src/mod.py:2` `pass` still.' + chr(10)
    )
    assert live in SPEC
    body = SPEC.split('## Pre-mortem certification')[0].replace(live, 'The function.' + chr(10))
    spec = _spec(repo, body, 'fenced.md')
    assert _anchor_findings(spec) == []
    result = runner.invoke(app, ['check-anchors', str(spec)])
    assert result.exit_code == 0, result.output
    assert 'no anchor findings' in result.output and 'A6' not in result.output


def test_leaves_the_other_arms_of_check_ready_to_check_ready(tmp_path):
    repo = _repo(tmp_path)
    # `Folded in` names a fold and there is no ledger: R1, a fold-ledger finding that is not an
    # anchor finding. The placeholder is A3's. B1 is not run at all.
    body = SPEC.split('### Fold ledger')[0].replace('def original():', 'def moved_on():')
    spec = _spec(repo, body)
    structure = check_spec_ready(spec, structure_only=True)
    assert {'R1', 'A3'} <= {v.check for v in structure.violations}, structure.violations
    assert _anchor_findings(spec) == []
    result = runner.invoke(app, ['check-anchors', str(spec)])
    out = result.output
    assert result.exit_code == 0 and 'no anchor findings' in out, out
    for other in ('R1', 'A3', 'B1', 'TBD'):
        assert other not in out, (other, out)


def test_an_unstamped_uncertified_spec_reads_like_a_certified_one(tmp_path):
    repo = _repo(tmp_path)
    body = SPEC.split('## Pre-mortem certification')[0]
    spec = _spec(repo, body.replace('`def original():`', '`def moved_on():`'))
    result = runner.invoke(app, ['check-anchors', str(spec)])
    assert result.exit_code == 0, result.output
    out = result.output.replace(str(spec), 'SPEC')
    assert 'B1' not in out and 'certif' not in out.lower(), out


def test_exit_zero_when_every_spec_was_read_findings_or_not(tmp_path):
    repo = _repo(tmp_path)
    stale = _spec(repo, SPEC, 'stale.md')
    fresh = _spec(
        repo,
        SPEC.split('## Pre-mortem')[0].replace('def original():', 'def moved_on():'),
        'fresh.md',
    )
    result = runner.invoke(app, ['check-anchors', str(stale), str(fresh)])
    assert result.exit_code == 0, result.output
    assert any(line.startswith(f'{stale}: ') for line in result.output.splitlines())
    assert any(
        line.startswith(f'{fresh}: ') and 'no anchor' in line for line in result.output.splitlines()
    )


def test_a_spec_that_cannot_be_read_exits_two_and_the_others_are_still_read(tmp_path):
    repo = _repo(tmp_path)
    stale = _spec(repo, SPEC)
    result = runner.invoke(app, ['check-anchors', str(repo / 'missing.md'), str(stale)])
    assert result.exit_code == 2, result.output
    assert 'missing.md' in result.output
    assert 'check-anchors needs' in result.output, result.output
    assert _reported(result.output, stale), 'the readable spec was skipped after the unreadable one'
    directory = runner.invoke(app, ['check-anchors', str(repo)])
    assert directory.exit_code == 2, directory.output
    latin = repo / 'latin.md'
    latin.write_bytes('# Spec §'.encode('cp1252'))
    assert runner.invoke(app, ['check-anchors', str(latin)]).exit_code == 2


def test_needs_a_spec():
    result = runner.invoke(app, ['check-anchors'])
    assert result.exit_code == 2
    assert 'Missing argument' in result.output, result.output


def test_writes_no_gate_ledger_line_where_check_ready_writes_one(tmp_path, _ledger):
    repo = _repo(tmp_path)
    spec = _spec(repo, SPEC)
    assert runner.invoke(app, ['check-anchors', str(spec)]).exit_code == 0
    assert not _ledger.exists(), 'check-anchors recorded a run'
    runner.invoke(app, ['check-ready', str(spec), '--structure-only'])
    assert _ledger.exists(), 'the control did not write: this test would pass for any command'


def test_runs_as_a_module_from_the_repository(tmp_path):
    repo = _repo(tmp_path)
    spec = _spec(repo, SPEC)
    proc = subprocess.run(
        [sys.executable, '-m', 'keel', 'check-anchors', str(spec)],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
    )
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    assert 'A6' in proc.stdout


def test_the_bindings_gate_row_and_the_cli_reference_name_it():
    template = (ROOT / 'src' / 'keel' / 'templates' / 'method-bindings.md').read_text(
        encoding='utf-8'
    )
    row = next(line for line in template.splitlines() if 'Guardrails + gate commands' in line)
    assert 'keel check-anchors' in row
    reference = (ROOT / 'docs' / 'cli-reference.md').read_text(encoding='utf-8')
    line = next(line for line in reference.splitlines() if line.startswith('| `keel check-anchors'))
    assert 'check-ready' in line and 'ledger' in line


# The artifacts keel tells an author to save beside a spec (the pre-mortem passes, the series pass
# and the base-gate record). Their anchors are history and rot by nature, so a CI line that reads
# them as specs reports drift that is not a spec's.
SAVED_BESIDE_A_SPEC = (
    'docs/design/my-feature-spec.premortem.md',
    'docs/design/my-feature-spec.premortem-r2.md',
    'docs/design/my-feature-spec.series-premortem.md',
    'docs/design/my-feature-spec.base-gate.md',
)


def test_the_bindings_gate_row_does_not_suggest_reading_saved_passes_as_specs():
    import fnmatch

    template = (ROOT / 'src' / 'keel' / 'templates' / 'method-bindings.md').read_text(
        encoding='utf-8'
    )
    row = next(line for line in template.splitlines() if 'Guardrails + gate commands' in line)
    globs = [token.strip('`(),;') for token in row.split() if '*' in token]
    caught = [
        (pattern, path)
        for pattern in globs
        for path in SAVED_BESIDE_A_SPEC
        if fnmatch.fnmatch(path, pattern)
    ]
    assert not caught, caught
    assert 'pre-mortem' in row, row


def test_the_cli_reference_names_the_unreadable_count():
    reference = (ROOT / 'docs' / 'cli-reference.md').read_text(encoding='utf-8')
    line = next(line for line in reference.splitlines() if line.startswith('| `keel check-anchors'))
    assert 'U unreadable' in line, line
