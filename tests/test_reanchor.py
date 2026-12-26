"""`keel re-anchor`: the correction the gate already computes, applied instead of described.

The load-bearing property is not that it rewrites — it is WHAT it refuses. A repair that guesses
is worse than the manual `sed` it replaces, because the row then passes the gate while pointing
somewhere the fold never happened. Every refusal below is a case where the correction would be a
guess, and each is reported by name rather than silently skipped.
"""

import subprocess

import pytest
from typer.testing import CliRunner

from keel.check_ready import check_spec_ready, spec_hash
from keel.cli import app
from keel.reanchor import CertifiedBodyError, reanchor

runner = CliRunner()

MODULE = '\n'.join(
    [
        '"""A tiny module."""',
        '',
        'import re',
        '',
        '',
        'def load_orders(rows):',
        '    """Keep the rows that carry every column."""',
        '    return [row for row in rows if row]',
        '',
        '',
        'def rollup(orders):',
        '    """Total per key."""',
        '    return len(orders)',
        '',
    ]
)

SPEC_HEAD = """# Spec — widget

- **Status:** ready (DoR passed)

## Numbered sections

### §1 Add the widget
Introduce the widget. **Acceptance criterion:** the widget exists and a unit test
asserts it returns a Widget instance.

## Pre-mortem certification

- **Reviewer:** review-panel (non-author)
- **Verdict:** CERTIFIED
- **Date:** 2026-08-28
- **Failure modes considered & folded in:** one

### Fold ledger

| Finding | Target | Confirmed at | Applied? |
|---|---|---|---|
"""


def _spec(tmp_path, rows, body_extra='', verdict='CERTIFIED'):
    (tmp_path / '.git').mkdir(exist_ok=True)
    (tmp_path / 'mod.py').write_text(MODULE, encoding='utf-8')
    spec = tmp_path / 'spec.md'
    head = SPEC_HEAD.replace('Introduce the widget.', f'Introduce the widget.{body_extra}')
    head = head.replace('- **Verdict:** CERTIFIED', f'- **Verdict:** {verdict}')
    spec.write_text(head + rows, encoding='utf-8')
    return spec


DRIFTED = '| FM-1 | §1 | `mod.py:3` `def load_orders(rows):` | yes |\n'


def test_a_drifted_row_is_repointed(tmp_path):
    spec = _spec(tmp_path, DRIFTED)
    report = reanchor(spec)
    assert [(r.anchor, r.corrected) for r in report.applied] == [('mod.py:3', 'mod.py:6')]
    assert '`mod.py:6`' in spec.read_text(encoding='utf-8')


def test_the_repair_leaves_the_certified_hash_unmoved(tmp_path):
    # The whole reason the ledger is the default scope: it sits inside the span `spec_hash`
    # removes, so repairing it cannot invalidate the certification it serves.
    spec = _spec(tmp_path, DRIFTED)
    before = spec_hash(spec)
    reanchor(spec)
    assert spec_hash(spec) == before


def test_the_repair_is_idempotent(tmp_path):
    spec = _spec(tmp_path, DRIFTED)
    reanchor(spec)
    after_first = spec.read_text(encoding='utf-8')
    second = reanchor(spec)
    assert not second.applied
    assert spec.read_text(encoding='utf-8') == after_first


def test_the_repair_clears_the_warning_it_answers(tmp_path):
    spec = _spec(tmp_path, DRIFTED)
    assert any(w.check == 'W6' for w in check_spec_ready(spec).warnings)
    reanchor(spec)
    assert not any(w.check == 'W6' for w in check_spec_ready(spec).warnings)


def test_a_weak_snippet_is_refused_by_name(tmp_path):
    spec = _spec(tmp_path, '| FM-1 | §1 | `mod.py:1` `import re` | yes |\n')
    report = reanchor(spec)
    assert not report.applied
    assert report.refused and 'too short' in report.refused[0].refused


def test_a_weak_snippet_still_on_its_claimed_line_is_kept_silently(tmp_path):
    # SW2: the claimed line is tested before the snippet's strength, as A12 tests it. A short
    # snippet that still sits where the row says is a correct anchor, not a refusal.
    spec = _spec(tmp_path, '| FM-1 | §1 | `mod.py:3` `import re` | yes |\n')
    before = spec.read_bytes()
    report = reanchor(spec)
    assert report.applied == []
    assert report.refused == []
    assert spec.read_bytes() == before
    result = runner.invoke(app, ['re-anchor', str(spec), '--check'])
    assert result.exit_code == 0
    assert 'nothing to repoint' in result.output


def test_a_snippet_on_no_line_is_refused_by_name(tmp_path):
    spec = _spec(tmp_path, '| FM-1 | §1 | `mod.py:3` `def nothing_like_this(rows):` | yes |\n')
    report = reanchor(spec)
    assert not report.applied
    assert report.refused and 'on no line' in report.refused[0].refused


def test_a_range_row_is_never_touched(tmp_path):
    # A range's snippet could have sat anywhere inside the window, so the shift is
    # underdetermined; the gate keeps failing it and this pass leaves it alone.
    rows = '| FM-1 | §1 | `mod.py:1-4` `def load_orders(rows):` | yes |\n'
    spec = _spec(tmp_path, rows)
    before = spec.read_text(encoding='utf-8')
    report = reanchor(spec)
    assert not report.applied
    assert spec.read_text(encoding='utf-8') == before


def test_body_anchors_are_left_alone_by_default(tmp_path):
    extra = ' See `mod.py:3` `def load_orders(rows):`.'
    spec = _spec(tmp_path, DRIFTED, body_extra=extra)
    before_hash = spec_hash(spec)
    report = reanchor(spec)
    assert [r.corrected for r in report.applied] == ['mod.py:6']
    assert 'See `mod.py:3`' in spec.read_text(encoding='utf-8')
    assert spec_hash(spec) == before_hash


UNCERTIFIED = 'not yet certified'


def test_body_flag_repoints_the_body_and_moves_the_hash(tmp_path):
    extra = ' See `mod.py:3` `def load_orders(rows):`.'
    spec = _spec(tmp_path, DRIFTED, body_extra=extra, verdict=UNCERTIFIED)
    before_hash = spec_hash(spec)
    reanchor(spec, body=True)
    assert 'See `mod.py:6`' in spec.read_text(encoding='utf-8')
    assert spec_hash(spec) != before_hash


# --- SW5: --body refuses a certified spec ------------------------------------
#
# `--body` rewrites content the certification hash covers. Drift after certification goes through
# an `## Amendment`, so the verb refuses (exit 2, the not-runnable code) before reading anything
# it could write, in --check mode too, so a refused run is a run that did nothing.

BODY_EXTRA = ' See `mod.py:3` `def load_orders(rows):`.'


@pytest.mark.parametrize('verdict', ['CERTIFIED', 'CONDITIONAL-CERTIFY (one open item)'])
@pytest.mark.parametrize('flags', [[], ['--check']])
def test_cli_body_flag_refuses_a_certified_spec(tmp_path, verdict, flags):
    spec = _spec(tmp_path, DRIFTED, body_extra=BODY_EXTRA, verdict=verdict)
    before = spec.read_bytes()
    result = runner.invoke(app, ['re-anchor', str(spec), '--body', *flags])
    assert result.exit_code == 2
    assert spec.read_bytes() == before
    assert '## Amendment' in result.output
    assert 'without --body' in result.output


def test_cli_body_flag_refuses_a_certified_spec_in_by_content_mode(tmp_path):
    spec = _spec(tmp_path, DRIFTED, body_extra=BODY_EXTRA)
    before = spec.read_bytes()
    result = runner.invoke(app, ['re-anchor', str(spec), '--body', '--by-content', 'HEAD'])
    assert result.exit_code == 2
    assert spec.read_bytes() == before


def test_reanchor_raises_a_dedicated_error_before_writing(tmp_path):
    spec = _spec(tmp_path, DRIFTED, body_extra=BODY_EXTRA)
    before = spec.read_bytes()
    with pytest.raises(CertifiedBodyError):
        reanchor(spec, body=True)
    assert spec.read_bytes() == before


def _sample_certification_above(spec, verdict):
    sample = f'```markdown\n## Pre-mortem certification\n\n- **Verdict:** {verdict}\n```\n\n'
    text = spec.read_text(encoding='utf-8')
    spec.write_text(text.replace('## Numbered', f'{sample}## Numbered'), encoding='utf-8')


def test_a_fenced_sample_certification_does_not_let_body_rewrite_a_certified_spec(tmp_path):
    spec = _spec(tmp_path, DRIFTED, body_extra=BODY_EXTRA)
    _sample_certification_above(spec, UNCERTIFIED)
    before = spec.read_bytes()
    with pytest.raises(CertifiedBodyError):
        reanchor(spec, body=True)
    assert spec.read_bytes() == before


def test_a_fenced_sample_that_reads_certified_still_refuses_body(tmp_path):
    spec = _spec(tmp_path, DRIFTED, body_extra=BODY_EXTRA, verdict=UNCERTIFIED)
    _sample_certification_above(spec, 'CERTIFIED')
    before = spec.read_bytes()
    with pytest.raises(CertifiedBodyError):
        reanchor(spec, body=True)
    assert spec.read_bytes() == before


SAMPLE_LEDGER = (
    '\n\n```markdown\n### Fold ledger\n\n'
    '| FM-9 | §1 | `mod.py:3` `def load_orders(rows):` | yes |\n'
    '```\n\nSee `mod.py:3` `def load_orders(rows):`.'
)


@pytest.mark.parametrize('newline', [b'\n', b'\r\n'], ids=['lf', 'crlf'])
def test_a_fenced_sample_ledger_leaves_a_certified_body_alone(tmp_path, newline):
    # The blank last line leaves the masked text one line shorter than the file.
    spec = _spec(tmp_path, DRIFTED + '\n', body_extra=SAMPLE_LEDGER)
    before = spec.read_text(encoding='utf-8').encode('utf-8').replace(b'\n', newline)
    spec.write_bytes(before)
    report = reanchor(spec)
    assert [(r.anchor, r.corrected) for r in report.applied] == [('mod.py:3', 'mod.py:6')]
    row = DRIFTED.strip().encode('utf-8')
    assert spec.read_bytes() == before.replace(row, row.replace(b'mod.py:3', b'mod.py:6'))


def test_a_ledger_only_repair_of_a_certified_spec_is_unchanged(tmp_path):
    spec = _spec(tmp_path, DRIFTED, body_extra=BODY_EXTRA)
    result = runner.invoke(app, ['re-anchor', str(spec)])
    assert result.exit_code == 0
    assert 'repointed mod.py:3 -> mod.py:6' in result.output


def test_check_mode_writes_nothing(tmp_path):
    spec = _spec(tmp_path, DRIFTED)
    before = spec.read_text(encoding='utf-8')
    report = reanchor(spec, write=False)
    assert report.applied
    assert spec.read_text(encoding='utf-8') == before


def test_cli_reports_each_repair_and_each_refusal(tmp_path):
    rows = DRIFTED + '| FM-2 | §1 | `mod.py:1` `import re` | yes |\n'
    spec = _spec(tmp_path, rows)
    result = runner.invoke(app, ['re-anchor', str(spec), '--check'])
    assert result.exit_code == 0
    assert 'would repoint mod.py:3 -> mod.py:6' in result.output
    assert 'left mod.py:1 alone' in result.output


def test_cli_says_so_when_there_is_nothing_to_do(tmp_path):
    spec = _spec(tmp_path, '| FM-1 | §1 | `mod.py:6` `def load_orders(rows):` | yes |\n')
    result = runner.invoke(app, ['re-anchor', str(spec)])
    assert result.exit_code == 0
    assert 'nothing to repoint' in result.output


def test_cli_body_flag_warns_that_the_hash_moved(tmp_path):
    extra = ' See `mod.py:3` `def load_orders(rows):`.'
    spec = _spec(tmp_path, DRIFTED, body_extra=extra, verdict=UNCERTIFIED)
    result = runner.invoke(app, ['re-anchor', str(spec), '--body'])
    assert 'spec-hash` has moved' in result.output
    # A re-stamp is not what clears it: the saved pass records the hash it read.
    assert result.output.rstrip().endswith('A new pass on the current spec clears it.')
    assert 'stamp' not in result.output.lower()


def test_cli_missing_spec_exits_two(tmp_path):
    assert runner.invoke(app, ['re-anchor', str(tmp_path / 'nope.md')]).exit_code == 2


# --- E1b: repair by content, for the shape the template actually emits -------
#
# The snippet strategy cannot touch a row the template produces: its ledger block calls the
# backticked snippet optional, so two programmes hit a drifted ledger with no snippet to repair
# from and wrote the same throwaway difflib script (8 of 35 rows wrong, then 90 of 125). The
# content the row cited is recoverable from the tree it was written against, which is what a git
# ref is; `--by-content <ref>` reads the line it cited THEN and finds where that line sits now.


def _git(tmp_path, *args):
    return subprocess.run(
        ['git', '-C', str(tmp_path), *args],
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        check=True,
    )


def _committed_spec(tmp_path, rows, module=MODULE):
    """A real one-commit repo: the spec and its module as the ledger was written against them."""
    (tmp_path / 'mod.py').write_text(module, encoding='utf-8')
    spec = tmp_path / 'spec.md'
    spec.write_text(SPEC_HEAD + rows, encoding='utf-8')
    _git(tmp_path, 'init', '-q')
    _git(tmp_path, 'add', '-A')
    _git(
        tmp_path,
        '-c',
        'user.email=t@example.invalid',
        '-c',
        'user.name=test',
        'commit',
        '-qm',
        'the tree the ledger was anchored against',
    )
    return spec


SNIPPETLESS = '| FM-1 | §1 | mod.py:6 | yes |\n'


def test_by_content_repoints_a_snippetless_unbackticked_row(tmp_path):
    spec = _committed_spec(tmp_path, SNIPPETLESS)
    (tmp_path / 'mod.py').write_text('# two\n# new\n' + MODULE, encoding='utf-8')
    report = reanchor(spec, by_content='HEAD')
    assert [(r.anchor, r.corrected) for r in report.applied] == [('mod.py:6', 'mod.py:8')]
    assert '| mod.py:8 |' in spec.read_text(encoding='utf-8')


def test_by_content_repoints_a_row_anchored_into_the_spec_itself(tmp_path):
    # The measured case: a self-anchored ledger, and a later fold that inserts above it.
    rows = '| FM-1 | §1 | spec.md:7 | yes |\n'
    spec = _committed_spec(tmp_path, rows)
    spec.write_text(
        spec.read_text(encoding='utf-8').replace('# Spec', '<!-- a fold -->\n# Spec'),
        encoding='utf-8',
    )
    report = reanchor(spec, by_content='HEAD')
    assert [(r.anchor, r.corrected) for r in report.applied] == [('spec.md:7', 'spec.md:8')]


def test_by_content_repairs_a_range_row(tmp_path):
    # The one repair the snippet strategy refuses outright: both ends move by content.
    spec = _committed_spec(tmp_path, '| FM-1 | §1 | `mod.py:6-8` | yes |\n')
    (tmp_path / 'mod.py').write_text('# one\n' + MODULE, encoding='utf-8')
    report = reanchor(spec, by_content='HEAD')
    assert [(r.anchor, r.corrected) for r in report.applied] == [('mod.py:6-8', 'mod.py:7-9')]


def test_by_content_refuses_a_line_that_no_longer_exists(tmp_path):
    spec = _committed_spec(tmp_path, SNIPPETLESS)
    (tmp_path / 'mod.py').write_text(
        MODULE.replace('def load_orders(rows):', 'def load_every_order(rows):'), encoding='utf-8'
    )
    before = spec.read_text(encoding='utf-8')
    report = reanchor(spec, by_content='HEAD')
    assert not report.applied
    assert report.refused and 'changed or removed' in report.refused[0].refused
    assert spec.read_text(encoding='utf-8') == before


def test_by_content_refuses_a_ref_that_does_not_carry_the_file(tmp_path):
    spec = _committed_spec(tmp_path, '| FM-1 | §1 | later.py:2 | yes |\n')
    (tmp_path / 'later.py').write_text('one\ntwo\n', encoding='utf-8')
    report = reanchor(spec, by_content='HEAD')
    assert not report.applied
    assert report.refused and 'HEAD' in report.refused[0].refused


def test_by_content_refuses_a_snippet_the_move_would_falsify(tmp_path):
    # A row whose snippet and coordinate already disagreed: remapping the coordinate would carry
    # the disagreement forward under a repaired-looking row. Refused by name instead.
    rows = '| FM-1 | §1 | `mod.py:6` `import re` | yes |\n'
    spec = _committed_spec(tmp_path, rows)
    (tmp_path / 'mod.py').write_text('# one\n' + MODULE, encoding='utf-8')
    report = reanchor(spec, by_content='HEAD')
    assert not report.applied
    assert report.refused and 'snippet' in report.refused[0].refused


def test_by_content_check_mode_writes_nothing(tmp_path):
    spec = _committed_spec(tmp_path, SNIPPETLESS)
    (tmp_path / 'mod.py').write_text('# one\n' + MODULE, encoding='utf-8')
    before = spec.read_text(encoding='utf-8')
    report = reanchor(spec, by_content='HEAD', write=False)
    assert report.applied
    assert spec.read_text(encoding='utf-8') == before


def test_by_content_leaves_the_certified_hash_unmoved(tmp_path):
    spec = _committed_spec(tmp_path, SNIPPETLESS)
    (tmp_path / 'mod.py').write_text('# one\n' + MODULE, encoding='utf-8')
    before = spec_hash(spec)
    reanchor(spec, by_content='HEAD')
    assert spec_hash(spec) == before


def test_by_content_clears_the_a12_failure_it_answers(tmp_path):
    # The end-to-end claim: a drifted snippetless ledger fails the gate, and one pass repairs it.
    spec = _committed_spec(tmp_path, SNIPPETLESS)
    (tmp_path / 'mod.py').write_text('# one\n' + MODULE, encoding='utf-8')
    reanchor(spec, by_content='HEAD')
    result = check_spec_ready(spec)
    assert not [v for v in result.violations if v.check == 'A12'], [
        v.message for v in result.violations
    ]


def test_cli_by_content_reports_each_repair(tmp_path):
    spec = _committed_spec(tmp_path, SNIPPETLESS)
    (tmp_path / 'mod.py').write_text('# one\n' + MODULE, encoding='utf-8')
    result = runner.invoke(app, ['re-anchor', str(spec), '--by-content', 'HEAD', '--check'])
    assert result.exit_code == 0
    assert 'would repoint mod.py:6 -> mod.py:7' in result.output


def test_cli_by_content_on_an_unknown_ref_says_so(tmp_path):
    spec = _committed_spec(tmp_path, SNIPPETLESS)
    result = runner.invoke(app, ['re-anchor', str(spec), '--by-content', 'no-such-ref'])
    assert result.exit_code == 0
    assert 'no-such-ref' in result.output
    assert 'does not resolve to a commit' in result.output, result.output
    assert 'does not carry that file' not in result.output, result.output


# git exits 128 both for "not a git repository" and for "path does not exist in <ref>", so a
# refusal read from `git show`'s exit status alone told an author outside any repository that
# HEAD "does not carry that file" — a fault in the setup reported as a fact about the file.


@pytest.mark.parametrize('git_marker', [False, True], ids=['no-dot-git', 'empty-dot-git'])
def test_by_content_outside_a_repository_says_so(tmp_path, monkeypatch, git_marker):
    # The ceiling keeps git from finding a repository above tmp_path on a machine whose temp
    # directory sits inside one; an empty `.git` is the suite's root marker, not a repository.
    monkeypatch.setenv('GIT_CEILING_DIRECTORIES', str(tmp_path.parent))
    if git_marker:
        (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text(MODULE, encoding='utf-8')
    spec = tmp_path / 'spec.md'
    spec.write_text(SPEC_HEAD + SNIPPETLESS, encoding='utf-8')
    report = reanchor(spec, by_content='HEAD')
    assert not report.applied
    reasons = [r.refused for r in report.refused]
    assert reasons and all('not a git repository' in reason for reason in reasons), reasons
    assert not any('does not carry that file' in reason for reason in reasons), reasons


def test_by_content_when_git_cannot_run_says_so(tmp_path, monkeypatch):
    spec = _committed_spec(tmp_path, SNIPPETLESS)

    def broken(*args, **kwargs):
        raise FileNotFoundError('git')

    monkeypatch.setattr('keel.reanchor.subprocess.run', broken)
    result = runner.invoke(app, ['re-anchor', str(spec), '--by-content', 'HEAD'])
    assert result.exit_code == 0, result.output
    assert 'git could not run' in result.output, result.output


# --- SW2/SW3: a correct anchor stays, a self-quoting row is not its own target, bytes survive --


SELF_QUOTING = '| FM-1 | §1 | `spec.md:7` `### §1 Add the widget` | yes |\n'


def test_a_correct_self_quoting_row_is_left_alone(tmp_path):
    # The row quotes the line it cites, so the snippet is on two lines of the spec (the target and
    # the row itself). The claimed line already carries it: nothing to repoint, nothing refused.
    spec = _spec(tmp_path, SELF_QUOTING)
    before = spec.read_bytes()
    report = reanchor(spec)
    assert report.applied == []
    assert report.refused == []
    assert spec.read_bytes() == before


def test_cli_check_says_nothing_to_repoint_for_a_correct_self_quoting_row(tmp_path):
    spec = _spec(tmp_path, SELF_QUOTING)
    result = runner.invoke(app, ['re-anchor', str(spec), '--check'])
    assert result.exit_code == 0
    assert 'nothing to repoint' in result.output
    assert 'left' not in result.output


def test_a_self_quoting_row_whose_target_moved_is_repointed_to_the_target(tmp_path):
    # Never to the row itself: the row is the citation, not the thing cited.
    rows = SELF_QUOTING.replace('spec.md:7', 'spec.md:5')
    spec = _spec(tmp_path, rows)
    report = reanchor(spec)
    assert [(r.anchor, r.corrected) for r in report.applied] == [('spec.md:5', 'spec.md:7')]
    assert report.refused == []
    assert '`spec.md:7` `### §1 Add the widget`' in spec.read_text(encoding='utf-8')


def test_a_row_citing_its_own_line_is_not_confirmed_by_itself(tmp_path):
    # The citing row sits on the line it claims, so the claimed-line test would find its own
    # snippet there. The row is the citation, not the thing cited: repoint to the real target.
    spec = _spec(tmp_path, SELF_QUOTING)
    row_line = len(spec.read_text(encoding='utf-8').splitlines())
    rows = SELF_QUOTING.replace('spec.md:7', f'spec.md:{row_line}')
    spec = _spec(tmp_path, rows)
    assert len(spec.read_text(encoding='utf-8').splitlines()) == row_line
    report = reanchor(spec)
    assert [(r.anchor, r.corrected) for r in report.applied] == [
        (f'spec.md:{row_line}', 'spec.md:7')
    ]
    assert report.refused == []
    assert '`spec.md:7` `### §1 Add the widget`' in spec.read_text(encoding='utf-8')


def test_an_anchor_whose_snippet_is_on_the_claimed_line_and_elsewhere_is_left_alone(tmp_path):
    spec = _spec(tmp_path, '| FM-1 | §1 | `mod.py:6` `def load_orders(rows):` | yes |\n')
    (tmp_path / 'mod.py').write_text(
        MODULE + '\ndef load_orders(rows):  # a second definition\n    return rows\n',
        encoding='utf-8',
    )
    before = spec.read_bytes()
    report = reanchor(spec)
    assert report.applied == []
    assert report.refused == []
    assert spec.read_bytes() == before


def _spec_bytes(tmp_path, newline):
    """The drifted fixture written byte-for-byte with `newline`, whatever the host OS."""
    (tmp_path / '.git').mkdir(exist_ok=True)
    (tmp_path / 'mod.py').write_bytes(MODULE.replace('\n', newline).encode('utf-8'))
    spec = tmp_path / 'spec.md'
    spec.write_bytes((SPEC_HEAD + DRIFTED).replace('\n', newline).encode('utf-8'))
    return spec


def test_an_lf_spec_gains_no_carriage_returns_and_changes_only_the_repointed_line(tmp_path):
    spec = _spec_bytes(tmp_path, '\n')
    before = spec.read_bytes()
    assert reanchor(spec).applied
    after = spec.read_bytes()
    assert b'\r\n' not in after
    changed = [
        (old, new)
        for old, new in zip(before.split(b'\n'), after.split(b'\n'), strict=True)
        if old != new
    ]
    assert changed == [
        (
            DRIFTED.rstrip('\n').encode('utf-8'),
            DRIFTED.rstrip('\n').replace('mod.py:3', 'mod.py:6').encode('utf-8'),
        )
    ]


def test_a_crlf_spec_keeps_a_carriage_return_on_every_line(tmp_path):
    spec = _spec_bytes(tmp_path, '\r\n')
    before = spec.read_bytes()
    assert reanchor(spec).applied
    after = spec.read_bytes()
    assert after.count(b'\n') == after.count(b'\r\n') == before.count(b'\r\n')
    changed = [
        (old, new)
        for old, new in zip(before.split(b'\r\n'), after.split(b'\r\n'), strict=True)
        if old != new
    ]
    assert changed == [
        (
            DRIFTED.rstrip('\n').encode('utf-8'),
            DRIFTED.rstrip('\n').replace('mod.py:3', 'mod.py:6').encode('utf-8'),
        )
    ]


# --- fences around the ledger: nothing is written that 0.27.1 would not write ---


def _only_the_row_moved(before):
    row = DRIFTED.strip().encode('utf-8')
    return before.replace(row, row.replace(b'mod.py:3', b'mod.py:6'))


@pytest.mark.parametrize('heading', ['### Conditions\n\n', ''], ids=['heading', 'no-heading'])
def test_a_sample_inside_the_ledger_is_left_alone(tmp_path, heading):
    row = '| FM-9 | §1 | `mod.py:3` `def load_orders(rows):` | yes |'
    spec = _spec(tmp_path, f'{DRIFTED}\n```markdown\n{heading}{row}\n```\n')
    before = spec.read_bytes()
    assert [r.corrected for r in reanchor(spec).applied] == ['mod.py:6']
    assert spec.read_bytes() == _only_the_row_moved(before)


PROSE = 'See `mod.py:3` `def load_orders(rows):`.\nOne more line.\n'
AMENDMENTS = f'\n## Amendments\n\n{PROSE}'
UNCLOSED = '- an item\n\n  ```\n  a\n'
# Two ordinary fences: after UNCLOSED, the first closes it and its closing line opens another.
BARE = '```\nx\n```\n'
TAGGED = '```text\ny\n```\n'
# The heading is hidden by whatever fence is open here, and the tagged pair closes it.
PAST_THE_PAIR = f'\n## Amendments\n\n{TAGGED}\n{PROSE}'

# What follows the real ledger row.
_AFTER_THE_LEDGER = {
    'unclosed-inside-a-list-item': f'{UNCLOSED}{AMENDMENTS}',
    'a-later-closed-fence': f'{UNCLOSED}{AMENDMENTS}\n{TAGGED}',
    'unclosed-at-the-margin': f'```\na\n{AMENDMENTS}',
    'closing-line-four-columns-in': f'{UNCLOSED}    ```\n{AMENDMENTS}',
    'fence-four-columns-in': f'- an item\n\n    ```\n    a\n  ```\n{AMENDMENTS}',
    'tab-then-space-after-the-marker': f'-\t ```\n\t a\n\t ```\n{AMENDMENTS}',
    'closed-at-the-margin': f'  ```\n  a\n```\n{AMENDMENTS}',
    'the-next-heading-hidden-and-no-fence-open': f'{UNCLOSED}\n{BARE}{AMENDMENTS}\n{TAGGED}',
    'a-tab-closes-a-fence-at-the-margin': f'```markdown\n\t```\na\n```\n{PAST_THE_PAIR}',
    'a-bare-fence-and-a-tagged-pair': f'```\n{PAST_THE_PAIR}',
    'a-fence-line-in-a-comment': f'<!--\n```\n-->\n{PAST_THE_PAIR}',
}


@pytest.mark.parametrize('name', list(_AFTER_THE_LEDGER))
def test_only_the_ledger_row_changes(tmp_path, name):
    spec = _spec(tmp_path, f'{DRIFTED}\n{_AFTER_THE_LEDGER[name]}')
    before = spec.read_bytes()
    reanchor(spec)
    assert spec.read_bytes() == _only_the_row_moved(before)


# (ledger rows and what follows them, text in §1)
_CERTIFIED = {
    **{name: (f'{DRIFTED}\n{after}', '') for name, after in _AFTER_THE_LEDGER.items()},
    'unclosed-above-the-certification': (DRIFTED, f'\n\n{UNCLOSED}'),
    'the-certification-hidden-and-no-fence-open': (
        f'{DRIFTED}\n{TAGGED}',
        f'\n\n{UNCLOSED}\n{BARE}',
    ),
}


@pytest.mark.parametrize('name', list(_CERTIFIED))
def test_body_refuses_a_certified_spec_whatever_the_fences(tmp_path, name):
    rows, body_extra = _CERTIFIED[name]
    spec = _spec(tmp_path, rows, body_extra=body_extra)
    before = spec.read_bytes()
    with pytest.raises(CertifiedBodyError):
        reanchor(spec, body=True)
    assert spec.read_bytes() == before
