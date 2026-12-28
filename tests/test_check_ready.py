"""Behaviour of the Definition-of-Ready gate (check_spec_ready)."""

import re
import subprocess

import pytest

from keel import __version__, check_ready
from keel.check_ready import (
    _mask_fenced,
    check_spec_ready,
    declared_amendment_edits,
    spec_hash,
)
from keel.models import RETIRED_CHECK_IDS
from keel.templates import templates_root
from tests.test_design_page import ASKING, SETTLED, Desk, cell

# A well-formed, pre-mortem-certified spec in the spec-template.md shape. It carries the header
# `Kit:` stamp the template ships (T0.3), so the W1 unstamped nudge is not the ambient state of
# every fixture here — the unstamped case has its own tests.
READY_SPEC = f"""# Spec — widget

- **Status:** ready (DoR passed)
- **Kit:** {__version__}

## Numbered sections

### §1 Add the widget module
Introduce `src/widget.py`. **Acceptance criterion:** `src/widget.py` exposes `make()`
and a unit test asserts it returns a Widget instance.

### §2 Wire the widget into the CLI
Expose the widget. **Acceptance criterion:** running `app widget` prints the widget
id and exits zero in an integration test.

## Concept → module map

| Concept | Module / file it lives in |
|---|---|
| widget | `src/widget.py` (to be created) |

## PR ↔ section manifest

| PR | Implements section | One concern? |
|---|---|---|
| PR01 | §1 | yes |
| PR02 | §2 | yes |

## Pre-mortem certification

- **Reviewer:** review-panel (non-author)
- **Verdict:** CERTIFIED
- **Date:** 2026-06-05
- **Failure modes considered & folded in:** none outstanding
"""


def _write(tmp_path, text):
    spec = tmp_path / 'spec.md'
    spec.write_text(text, encoding='utf-8')
    return spec


def test_ready_spec_passes(tmp_path):
    result = check_spec_ready(_write(tmp_path, READY_SPEC))
    assert result.passed, [(v.where, v.message) for v in result.violations]
    assert result.violations == ()


def test_unnumbered_section_fails_a1(tmp_path):
    bad = READY_SPEC.replace(
        '### §2 Wire the widget into the CLI', '### Wire the widget into the CLI'
    )
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    assert any('number' in v.message.lower() for v in result.violations)


def test_trivial_acceptance_criterion_fails_a2(tmp_path):
    bad = READY_SPEC.replace(
        '**Acceptance criterion:** `src/widget.py` exposes `make()`\nand a unit test '
        'asserts it returns a Widget instance.',
        '**Acceptance criterion:** done.',
    )
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    assert any('acceptance criterion' in v.message.lower() for v in result.violations)


def test_wrapped_acceptance_marker_is_found_a2(tmp_path):
    # §1: the **Acceptance criterion:** marker hard-wrapped across a newline must still be found.
    spec = READY_SPEC.replace(
        '**Acceptance criterion:** `src/widget.py` exposes `make()`',
        '**Acceptance\ncriterion:** `src/widget.py` exposes `make()`',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_wrapped_marker_counts_criterion_after_newline_a2(tmp_path):
    # FM-6: marker wrapped across a newline; the >=5-word criterion that follows is still counted.
    spec = READY_SPEC.replace(
        '**Acceptance criterion:** `src/widget.py` exposes `make()`\nand a unit test '
        'asserts it returns a Widget instance.',
        '**Acceptance\ncriterion:** the module exposes make and a unit test asserts a Widget.',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_missing_acceptance_marker_still_fails_a2(tmp_path):
    # widening to \\s+ must not pass a section that has no acceptance marker at all.
    bad = READY_SPEC.replace(
        '**Acceptance criterion:** `src/widget.py` exposes `make()`\nand a unit test '
        'asserts it returns a Widget instance.',
        'The module is added.',
    )
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    assert any('acceptance criterion' in v.message.lower() for v in result.violations)


def test_placeholder_token_fails_a3(tmp_path):
    bad = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. TODO: finalize.'
    )
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    assert any('TODO' in v.message for v in result.violations)


_A3_PROSE = 'Introduce `src/widget.py`.'


def _a3(tmp_path, replacement):
    bad = READY_SPEC.replace(_A3_PROSE, replacement)
    assert bad != READY_SPEC
    return [v for v in check_spec_ready(_write(tmp_path, bad)).violations if v.check == 'A3']


@pytest.mark.parametrize(
    'replacement',
    [
        _A3_PROSE + ' TODO: finalize.',
        _A3_PROSE + ' TODO(owner) finalize.',
        _A3_PROSE + '\n\n# TODO\n\n',
        _A3_PROSE + '\n\nTODO\n\n',
        _A3_PROSE + '\n\n- TODO\n\n',
        _A3_PROSE + '\n\n1. TODO\n\n',
        _A3_PROSE + '\n\n| TODO |\n\n',
        _A3_PROSE + '\n\n| a | TODO\n\n',
        _A3_PROSE + ' A backticked `TODO` still counts.',
        # The token ending a field value, a task item or a sentence is a placeholder too: only a
        # TODO with a word after it on the same line is prose.
        _A3_PROSE + '\n\n- **Owner:** TODO\n\n',
        _A3_PROSE + '\n\n**Rollback:** TODO\n\n',
        _A3_PROSE + '\n\nOwner: TODO\n\n',
        _A3_PROSE + '\n\n- [ ] TODO\n\n',
        _A3_PROSE + ' The rollback plan is TODO.',
        _A3_PROSE + ' TBD later.',
        _A3_PROSE + ' FIXME later.',
        _A3_PROSE + ' ??? later.',
    ],
)
def test_a3_fires_on_marker_forms(tmp_path, replacement):
    assert _a3(tmp_path, replacement)


@pytest.mark.parametrize(
    'replacement',
    [
        _A3_PROSE + ' TODO o sistema usa o widget.',
        _A3_PROSE + ' Cobre TODO caso de borda.',
        _A3_PROSE + ' TODO list items are tracked elsewhere.',
        _A3_PROSE + ' The TODO marker is discussed in prose.',
    ],
)
def test_a3_ignores_todo_followed_by_a_word(tmp_path, replacement):
    assert not _a3(tmp_path, replacement)


def test_a3_reports_one_violation_per_todo_marker(tmp_path):
    found = _a3(tmp_path, _A3_PROSE + ' # TODO: finalize.')
    assert len(found) == 1
    assert 'TODO' in found[0].message


def test_uncovered_section_fails_a4(tmp_path):
    bad = READY_SPEC.replace('| PR02 | §2 | yes |\n', '')
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    assert any('§2' in v.message and 'cover' in v.message.lower() for v in result.violations)


# E3c: a manifest may carry an optional `Repo` (or `Repository`) column, and with it A4 keys on
# (section, repo) — a section that spans two repositories takes one PR row per repository. The
# relaxation is the only change: the same (section, repo) twice still fails, every section still
# needs a row, and a manifest without the column (a `Wave` column alone included) is unchanged.
_MANIFEST_ROWS = (
    '| PR | Implements section | One concern? |\n|---|---|---|\n'
    '| PR01 | §1 | yes |\n| PR02 | §2 | yes |\n'
)


def _manifest_a4(tmp_path, manifest):
    spec = READY_SPEC.replace(_MANIFEST_ROWS, manifest)
    assert spec != READY_SPEC
    return [v for v in check_spec_ready(_write(tmp_path, spec)).violations if v.check == 'A4']


@pytest.mark.parametrize(
    'repo_header', ['Repo', 'Repository', 'repo', 'REPOSITORY', '**Repo**', '`Repo`']
)
def test_repo_column_lets_a_section_take_one_row_per_repository_a4(tmp_path, repo_header):
    manifest = (
        f'| PR | {repo_header} | Implements section | Wave | One concern? |\n'
        '|---|---|---|---|---|\n'
        '| PR01 | a | §1 | 1 | yes |\n| PR02 | a | §2 | 2 | yes |\n| PR03 | b | §2 | 2 | yes |\n'
    )
    assert _manifest_a4(tmp_path, manifest) == []


def test_repo_column_still_fails_one_section_twice_in_one_repository_a4(tmp_path):
    manifest = (
        '| PR | Repo | Implements section | One concern? |\n|---|---|---|---|\n'
        '| PR01 | a | §1 | yes |\n| PR02 | a | §2 | yes |\n| PR03 | a | §2 | yes |\n'
    )
    found = _manifest_a4(tmp_path, manifest)
    assert len(found) == 1
    assert '§2' in found[0].message and 'not a bijection' in found[0].message
    assert "'a'" in found[0].message


def test_repo_column_still_fails_an_uncovered_section_a4(tmp_path):
    manifest = (
        '| PR | Repo | Implements section | One concern? |\n|---|---|---|---|\n'
        '| PR01 | a | §1 | yes |\n| PR02 | b | §1 | yes |\n'
    )
    found = _manifest_a4(tmp_path, manifest)
    assert [v.message for v in found] == ['section §2 is not covered by any PR.']


def test_blank_repo_cells_are_one_key_a4(tmp_path):
    # A blank Repo cell is its own key, so a column left empty checks exactly as no column does.
    manifest = (
        '| PR | Repo | Implements section | One concern? |\n|---|---|---|---|\n'
        '| PR01 |  | §1 | yes |\n| PR02 |  | §2 | yes |\n| PR03 |  | §2 | yes |\n'
    )
    found = _manifest_a4(tmp_path, manifest)
    assert len(found) == 1
    assert '§2' in found[0].message and 'not a bijection' in found[0].message


def test_a_repo_cell_is_read_without_its_markdown_a4(tmp_path):
    # `a` and a are one repository, so the same section in both is still one too many.
    manifest = (
        '| PR | Repo | Implements section | One concern? |\n|---|---|---|---|\n'
        '| PR01 | a | §1 | yes |\n| PR02 | `a` | §2 | yes |\n| PR03 | **a** | §2 | yes |\n'
    )
    found = _manifest_a4(tmp_path, manifest)
    assert len(found) == 1
    assert '§2' in found[0].message and "'a'" in found[0].message


def test_a_blank_repo_cell_counts_as_one_more_repository_a4(tmp_path):
    # Stated in the CHANGELOG: a blank cell may mean the spec's own repository, which the gate
    # cannot tell from a named one, so it is a separate key rather than a collision.
    manifest = (
        '| PR | Repo | Implements section | One concern? |\n|---|---|---|---|\n'
        '| PR01 | a | §1 | yes |\n| PR02 | a | §2 | yes |\n| PR03 |  | §2 | yes |\n'
    )
    assert _manifest_a4(tmp_path, manifest) == []


@pytest.mark.parametrize(
    'manifest',
    [
        # no Repo column: one section in two rows is the many-to-one A4 forbids, as before
        '| PR | Implements section | One concern? |\n|---|---|---|\n'
        '| PR01 | §1 | yes |\n| PR02 | §2 | yes |\n| PR03 | §2 | yes |\n',
        # a Wave column alone relaxes nothing
        '| PR | Implements section | Wave | One concern? |\n|---|---|---|---|\n'
        '| PR01 | §1 | 1 | yes |\n| PR02 | §2 | 1 | yes |\n| PR03 | §2 | 2 | yes |\n',
    ],
)
def test_without_a_repo_column_one_section_in_two_rows_still_fails_a4(tmp_path, manifest):
    found = _manifest_a4(tmp_path, manifest)
    assert [v.message for v in found] == ['section §2 is covered by 2 PRs (not a bijection).']


def test_spec_template_names_the_optional_repo_and_wave_columns():
    text = (templates_root() / 'spec-template.md').read_text(encoding='utf-8')
    manifest = text.split('## PR ↔ section manifest', 1)[1].split('\n## ', 1)[0]
    assert '`Repo`' in manifest and '`Wave`' in manifest


def test_missing_path_fails_a5(tmp_path):
    (tmp_path / '.git').mkdir()  # pin the path-resolution base to tmp_path
    bad = READY_SPEC.replace(
        '| widget | `src/widget.py` (to be created) |', '| widget | `src/ghost.py` |'
    )
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    assert any('ghost.py' in v.message for v in result.violations)


def test_existing_path_passes_a5(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'real.py').write_text('', encoding='utf-8')
    good = READY_SPEC.replace(
        '| widget | `src/widget.py` (to be created) |', '| widget | `real.py` |'
    )
    good = good.replace('Introduce `src/widget.py`.', 'Introduce `real.py`.')
    good = good.replace('`src/widget.py` exposes', '`real.py` exposes')
    result = check_spec_ready(_write(tmp_path, good))
    assert result.passed, [v.message for v in result.violations]


def test_uncertified_premortem_fails_b1(tmp_path):
    bad = READY_SPEC.replace('- **Verdict:** CERTIFIED', '- **Verdict:** not yet certified')
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    assert any(
        'certif' in v.message.lower() or 'pre-mortem' in v.message.lower()
        for v in result.violations
    )


def test_missing_certification_block_fails_b1(tmp_path):
    bad = READY_SPEC.split('## Pre-mortem certification')[0]
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    assert any(
        'certif' in v.message.lower() or 'pre-mortem' in v.message.lower()
        for v in result.violations
    )


def test_verdict_certified_with_trailing_prose_passes_b1(tmp_path):
    # §2: a bare leading CERTIFIED token followed by prose is accepted.
    good = READY_SPEC.replace(
        '- **Verdict:** CERTIFIED',
        '- **Verdict:** CERTIFIED. All round-1 blockers addressed.',
    )
    result = check_spec_ready(_write(tmp_path, good))
    assert result.passed, [v.message for v in result.violations]


def test_verdict_non_leading_or_compound_fails_b1(tmp_path):
    # §2: a hyphenated compound or a non-leading token must NOT pass (no new hole).
    # CONDITIONAL-CERTIFY is here because READY_SPEC carries NO `Operator:` field — without an
    # operator it is not recordable and still fails B1 (the 0.7.0 widen accepts it ONLY with one;
    # the positive path is test_conditional_certify_with_operator_passes_b1 below).
    for bad_verdict in ('CERTIFIED-NOT', 'CERTIFIEDISH', 'CONDITIONAL-CERTIFY', 'NEEDS-REVISION'):
        bad = READY_SPEC.replace('- **Verdict:** CERTIFIED', f'- **Verdict:** {bad_verdict}')
        result = check_spec_ready(_write(tmp_path, bad))
        assert not result.passed, bad_verdict
        assert any('certif' in v.message.lower() for v in result.violations), bad_verdict


def test_conditional_certify_with_operator_passes_b1(tmp_path):
    # §2 / T1b: CONDITIONAL-CERTIFY + a named Operator passes B1 (operator-accepted), with a WARN.
    good = READY_SPEC.replace(
        '- **Verdict:** CERTIFIED',
        '- **Verdict:** CONDITIONAL-CERTIFY — ready modulo a named fix\n- **Operator:** grimaldo',
    )
    result = check_spec_ready(_write(tmp_path, good))
    assert result.passed, [v.message for v in result.violations]
    assert any('grimaldo' in w.message for w in result.warnings)


def test_conditional_certify_without_operator_fails_b1(tmp_path):
    # §2 / T1b: CONDITIONAL-CERTIFY with no Operator is not recordable — fails, names the contract.
    bad = READY_SPEC.replace(
        '- **Verdict:** CERTIFIED', '- **Verdict:** CONDITIONAL-CERTIFY — ready modulo a named fix'
    )
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    assert any('operator' in v.message.lower() for v in result.violations)


def _with_verdict_source(verdict: str, source: str | None, operator: str = '') -> str:
    """READY_SPEC with the Verdict line replaced and, when given, a Verdict source line after it."""
    lines = f'- **Verdict:** {verdict}'
    if source is not None:
        lines += f'\n- **Verdict source:** {source}'
    if operator:
        lines += f'\n- **Operator:** {operator}'
    return READY_SPEC.replace('- **Verdict:** CERTIFIED', lines)


def test_verdict_source_blind_round_on_certified_passes_b1(tmp_path):
    # E7a: the optional `Verdict source:` line is read; on a CERTIFIED spec it changes nothing, and
    # it is not a second Verdict line (its label does not match the verdict-line scan).
    result = check_spec_ready(_write(tmp_path, _with_verdict_source('CERTIFIED', 'blind-round')))
    assert result.passed, [v.message for v in result.violations]
    assert not any('Verdict lines' in v.message for v in result.violations)
    assert not any(w.check == 'B1' for w in result.warnings)


def test_verdict_source_is_echoed_in_the_conditional_certify_warn(tmp_path):
    # E7a: the conditional-certify WARN names the recorded source; pass/fail is unchanged.
    spec = _with_verdict_source('CONDITIONAL-CERTIFY', 'operator-close', operator='grimaldo')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]
    b1 = [w.message for w in result.warnings if w.check == 'B1']
    assert len(b1) == 1 and '(verdict source: operator-close)' in b1[0]


def test_verdict_source_unknown_value_is_echoed_not_rejected(tmp_path):
    # E7a: the vocabulary is record-only; an unknown value is echoed, never a new failure.
    spec = _with_verdict_source('CONDITIONAL-CERTIFY', 'some-new-form', operator='grimaldo')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]
    assert any('(verdict source: some-new-form)' in w.message for w in result.warnings)


def test_verdict_source_record_only_values_do_not_rescue_needs_revision(tmp_path):
    # SW23 (owner decision 2, built as "no"): oracle-accepted and waived are recorded reasons, not
    # a pass. A NEEDS-REVISION spec still fails B1, and the message now says why it was recorded.
    for source in ('oracle-accepted: the render parity fixture', 'waived: no reviewer available'):
        spec = _with_verdict_source('NEEDS-REVISION', source)
        result = check_spec_ready(_write(tmp_path, spec))
        assert not result.passed, source
        b1 = [v.message for v in result.violations if v.check == 'B1']
        assert b1 and f'(verdict source: {source})' in b1[0], source


def test_verdict_source_conditional_certify_without_operator_still_fails(tmp_path):
    # SW23: a record-only source does not stand in for the named Operator.
    spec = _with_verdict_source('CONDITIONAL-CERTIFY', 'waived: not needed')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('operator' in v.message.lower() for v in result.violations)


def test_spec_without_verdict_source_is_unchanged(tmp_path):
    # E7a: a missing field passes as before and adds no echo to any message.
    spec = _with_verdict_source('CONDITIONAL-CERTIFY', None, operator='grimaldo')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed
    assert not any('verdict source' in w.message for w in result.warnings)
    bad = _with_verdict_source('NEEDS-REVISION', None)
    failed = check_spec_ready(_write(tmp_path, bad))
    assert not failed.passed
    assert not any('verdict source' in v.message for v in failed.violations)


def test_clean_certified_emits_only_the_b2_adoption_warn(tmp_path):
    # 0.12.0 §1: a plain CERTIFIED with no artifact reference passes; the single delta vs 0.11.1
    # is the B2 adoption WARN (verify-when-present nudge) — no other warning.
    result = check_spec_ready(_write(tmp_path, READY_SPEC))
    assert result.passed
    assert len(result.warnings) == 1
    assert 'artifact' in result.warnings[0].message.lower()


def test_b1_error_states_bare_token_contract(tmp_path):
    # §2: the B1 error names the bare-token contract (mentions both "token" and "certified").
    bad = READY_SPEC.replace('- **Verdict:** CERTIFIED', '- **Verdict:** not yet certified')
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    assert any(
        'token' in v.message.lower() and 'certified' in v.message.lower() for v in result.violations
    )


def test_missing_spec_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        check_spec_ready(tmp_path / 'nope.md')


_MOD = 'line one\ndef make():\n    return 1\n'


def test_valid_anchor_resolves_and_passes(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text(_MOD, encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `mod.py:2`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_valid_anchor_with_matching_snippet_passes(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text(_MOD, encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `mod.py:2` `def make():`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_anchor_missing_file_fails(tmp_path):
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `ghost.py:2`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('ghost.py' in v.message for v in result.violations)


def test_anchor_line_out_of_range_fails(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('only one line\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `mod.py:99`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('out of range' in v.message.lower() for v in result.violations)


def test_anchor_snippet_mismatch_fails(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text(_MOD, encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `mod.py:2` `return 42`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('snippet' in v.message.lower() for v in result.violations)


def test_anchor_snippet_mismatch_names_the_parse_a6(tmp_path):
    # §3 (P4a): the A6 failure states the parse it made — the adjacent backticked token was read
    # as a snippet — so an author who meant prose emphasis or `...` elision sees why it fired.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text(_MOD, encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `mod.py:2` `return 42`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('as a snippet to match against line 2' in v.message for v in result.violations)


def _wrapped(tmp_path, cite: str):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text(_MOD, encoding='utf-8')
    spec = READY_SPEC.replace('Introduce `src/widget.py`.', f'Introduce `src/widget.py`. {cite}')
    return check_spec_ready(_write(tmp_path, spec))


def test_a_wrong_wrapped_snippet_fails_a6_in_a_crlf_spec(tmp_path):
    # Written as bytes: on Windows, write_text would turn \r\n into \r\r\n, a blank line.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text(_MOD, encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `mod.py:2`\n`return 42`.'
    )
    path = tmp_path / 'spec.md'
    path.write_bytes(spec.replace('\n', '\r\n').encode('utf-8'))
    result = check_spec_ready(path)
    assert [v.where for v in result.violations if v.check == 'A6'] == ['mod.py:2']


def test_a_right_snippet_wrapped_to_the_next_line_passes_a6(tmp_path):
    result = _wrapped(tmp_path, 'See `mod.py:2`\n`def make():` for the body.')
    assert result.passed, [v.message for v in result.violations]


_ANCHOR_POSITIONS = {
    'same line': 'See `mod.py:2` `{}` for the body.',
    'next line': 'See `mod.py:2`\n`{}` for the body.',
    'after a full stop': 'See `mod.py:2`.\n`{}` is unchanged.',
    'after a blank line': 'See `mod.py:2`\n\n`{}` is unchanged.',
    'under a heading': '\n\n#### The body `mod.py:2`\n`{}` is unchanged.',
}

# Each second token in each position after a first anchor `mod.py:2`, with the snippet A6 reads
# there, or None. A snippet sits on the anchor's line, or opens the next line when the anchor ends
# its own (SW68a). Another anchor, a range or a `host:port` is never one, nor is a code term that
# starts a new sentence or block: after a full stop, a blank line or a heading.
_ANCHOR_SHAPES = (
    ('mod.py:3', 'same line', None),
    ('mod.py:3', 'next line', None),
    ('mod.py:3', 'after a full stop', None),
    ('mod.py:3', 'after a blank line', None),
    ('mod.py:3', 'under a heading', None),
    ('mod.py:2-3', 'same line', None),
    ('mod.py:2-3', 'next line', None),
    ('mod.py:2-3', 'after a full stop', None),
    ('mod.py:2-3', 'after a blank line', None),
    ('mod.py:2-3', 'under a heading', None),
    ('localhost:8080', 'same line', None),
    ('localhost:8080', 'next line', None),
    ('localhost:8080', 'after a full stop', None),
    ('localhost:8080', 'after a blank line', None),
    ('localhost:8080', 'under a heading', None),
    ('return 42', 'same line', 'return 42'),
    ('return 42', 'next line', 'return 42'),
    ('return 42', 'after a full stop', None),
    ('return 42', 'after a blank line', None),
    ('return 42', 'under a heading', None),
)


def _shape_violations(tmp_path, token: str, position: str):
    return _wrapped(tmp_path, _ANCHOR_POSITIONS[position].format(token)).violations


def _is_stated_shape(violations, snippet: str | None) -> bool:
    if snippet is None:
        return not violations
    return [(v.check, v.where) for v in violations] == [('A6', 'mod.py:2')] and (
        repr(snippet) in violations[0].message
    )


@pytest.mark.parametrize(('token', 'position', 'snippet'), _ANCHOR_SHAPES)
def test_anchor_shape_by_position(tmp_path, token, position, snippet):
    violations = _shape_violations(tmp_path, token, position)
    assert _is_stated_shape(violations, snippet), [
        (v.check, v.where, v.message) for v in violations
    ]


@pytest.mark.parametrize(
    ('fragment', 'changed', 'expected'),
    [
        (
            r'(?:-\d+)?',
            '',
            {('mod.py:2-3', 'same line'), ('mod.py:2-3', 'next line')},
        ),
        (
            r'(?!\S*:\d+(?:-\d+)?`)',
            '',
            {
                ('mod.py:3', 'same line'),
                ('mod.py:3', 'next line'),
                ('mod.py:2-3', 'same line'),
                ('mod.py:2-3', 'next line'),
                ('localhost:8080', 'same line'),
                ('localhost:8080', 'next line'),
            },
        ),
        (r'[ \t]*\r?\n', r'\.?[ \t]*\r?\n', {('return 42', 'after a full stop')}),
        (r'\r?\n[ \t]*', r'\r?\n\s*', {('return 42', 'after a blank line')}),
        (None, None, {('return 42', 'under a heading')}),
    ],
    ids=[
        'range-not-excluded',
        'no-exclusion',
        'after-a-full-stop',
        'after-a-blank-line',
        'no-heading-rule',
    ],
)
def test_anchor_shape_table_bites(tmp_path, monkeypatch, fragment, changed, expected):
    if fragment is None:
        monkeypatch.setattr(check_ready, '_wrapped_under_heading', lambda text, match: False)
    else:
        pattern = check_ready._ANCHOR_RE.pattern
        assert pattern.count(fragment) == 1
        altered = re.compile(pattern.replace(fragment, changed))
        monkeypatch.setattr(check_ready, '_ANCHOR_RE', altered)
    missed = set()
    for index, (token, position, snippet) in enumerate(_ANCHOR_SHAPES):
        row_path = tmp_path / str(index)
        row_path.mkdir()
        if not _is_stated_shape(_shape_violations(row_path, token, position), snippet):
            missed.add((token, position))
    assert missed == expected


# `_LEDGER_ANCHOR_RE` over one fold-ledger cell: (path, first line, range end, snippet). The
# expression ends at the cell's end, so a second anchor in the same cell is read as the first one's
# snippet and the row fails A12. That is today's reading: recorded here, not endorsed.
@pytest.mark.parametrize(
    ('cell', 'groups'),
    [
        ('`mod.py:3`', ('mod.py', '3', None, None)),
        ('`mod.py:2-3`', ('mod.py', '2', '3', None)),
        ('`localhost:8080`', None),
        ('`return 42`', None),
        ('`mod.py:2` `mod.py:3`', ('mod.py', '2', None, 'mod.py:3')),
        ('`mod.py:2` `mod.py:2-3`', ('mod.py', '2', None, 'mod.py:2-3')),
        ('`mod.py:2` `localhost:8080`', ('mod.py', '2', None, 'localhost:8080')),
        ('`mod.py:2` `return 42`', ('mod.py', '2', None, 'return 42')),
    ],
)
def test_ledger_anchor_shape(cell, groups):
    match = check_ready._LEDGER_ANCHOR_RE.match(cell)
    assert (match.groups() if match else None) == groups


def test_dotfile_anchor_resolves_passes_a6(tmp_path):
    # A dotfile anchor (leading dot, no extension) is path-like and must resolve like any path.
    (tmp_path / '.git').mkdir()
    (tmp_path / '.gitignore').write_text('first\nsecond\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `.gitignore:2`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_dotfile_anchor_out_of_range_fails_a6(tmp_path):
    # ... and it is genuinely RESOLVED, not silently ignored: an out-of-range line still fires.
    (tmp_path / '.git').mkdir()
    (tmp_path / '.gitignore').write_text('only one line\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `.gitignore:99`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('out of range' in v.message.lower() for v in result.violations)


def test_bare_colon_number_is_not_an_anchor_a6(tmp_path):
    # The false-positive guard holds: a backticked `N:M` with no dot/slash is not a path anchor.
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. A `3:4` ratio at `9:30`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def _with_adr(tmp_path, existing_name, declared_ref):
    (tmp_path / '.git').mkdir()
    adr = tmp_path / 'docs' / 'adr'
    adr.mkdir(parents=True)
    (adr / existing_name).write_text('# adr\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', f'Introduce `src/widget.py`. Decision: `{declared_ref}`.'
    )
    return check_spec_ready(_write(tmp_path, spec))


def test_adr_number_collision_warns(tmp_path):
    # A7 was demoted to WARN in 0.22.0 by the rule docs/evidence.md pre-registered for it: on the
    # field rows of the gate ledger it had 79 candidates across 42 revisions in 12 repo names, at
    # least 3 of them distinct repositories, and never fired, while its positive control fires.
    # The check still looks and still names the collision; it no longer rejects the spec.
    result = _with_adr(tmp_path, '0001-existing-decision.md', 'docs/adr/0001-new-thing.md')
    assert result.passed, [v.message for v in result.violations]
    assert not [v for v in result.violations if v.check == 'A7']
    assert any(
        w.check == 'A7' and '0001' in w.message and 'already used' in w.message.lower()
        for w in result.warnings
    )


def test_adr_number_free_passes(tmp_path):
    result = _with_adr(tmp_path, '0001-existing-decision.md', 'docs/adr/0099-new-thing.md')
    assert result.passed, [v.message for v in result.violations]


def test_adr_number_self_reference_passes(tmp_path):
    result = _with_adr(tmp_path, '0007-the-decision.md', 'docs/adr/0007-the-decision.md')
    assert result.passed, [v.message for v in result.violations]


# --- A9: Model-on / Reuse reference resolution ------------------------------


def test_reuse_missing_path_fails_a9(tmp_path):
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.',
        'Introduce `src/widget.py`.\n- **Model-on:** `ghost.py`',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('ghost.py' in v.message for v in result.violations)


def test_reuse_undefined_symbol_fails_a9(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('def make():\n    return 1\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.',
        'Introduce `src/widget.py`.\n- **Reuse:** `mod.py::nope`',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('nope' in v.message for v in result.violations)


def test_reuse_defined_symbol_passes_a9(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('def make():\n    return 1\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.',
        'Introduce `src/widget.py`.\n- **Reuse:** `mod.py::make`',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


# --- A8: intra-spec section-reference resolution ----------------------------


def test_section_ref_dangling_fails_a8(tmp_path):
    bad = READY_SPEC.replace(
        'Expose the widget.', 'Expose the widget. See §9 for the rollback plan.'
    )
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    assert any('§9' in v.message for v in result.violations)


def test_section_ref_resolves_passes_a8(tmp_path):
    good = READY_SPEC.replace('Expose the widget.', 'Expose the widget. See §1 for context.')
    result = check_spec_ready(_write(tmp_path, good))
    assert result.passed, [v.message for v in result.violations]


def test_section_ref_subdecimal_and_crossdoc_dont_false_fail_a8(tmp_path):
    good = READY_SPEC.replace(
        'Expose the widget.',
        'Expose the widget. Per doctrine §6 and §1.4 the cutover is staged.',
    )
    result = check_spec_ready(_write(tmp_path, good))
    assert result.passed, [v.message for v in result.violations]


def test_section_ref_quoted_crossdoc_ignored_a8(tmp_path):
    # a cue word keeps its surrounding punctuation: "doctrine §6" must still be ignored
    good = READY_SPEC.replace(
        'Expose the widget.',
        'Expose the widget. The cross-doc "doctrine §6" reference must be ignored.',
    )
    result = check_spec_ready(_write(tmp_path, good))
    assert result.passed, [v.message for v in result.violations]


# --- A10 and A14 are retired (docs/evidence.md, 2026-10-19) -------------------

_ENFORCE_TABLE = """
## Enforcement status

| Invariant | Status | Gate/mechanism |
|---|---|---|
| boundary-rule | review-only | reviewer judgment |
"""


def test_a_retired_check_no_longer_rejects_or_presents_a_candidate(tmp_path):
    # A10 failed an "enforced" claim against a non-enforced status row; A14 failed a `Profile:`
    # token no sheet answers to. Both had 0 fires in the field and were retired by the owner's
    # decision, so the spec that used to trip each now passes, and neither letter is probed.
    overclaim = READY_SPEC + _ENFORCE_TABLE + '\nThe boundary-rule is enforced at every commit.\n'
    bad_profile = READY_SPEC.replace('- **Kit:**', '- **Profile:** pipeline\n- **Kit:**')
    for spec in (overclaim, bad_profile):
        result = check_spec_ready(_write(tmp_path, spec))
        assert result.passed, [(v.check, v.message) for v in result.violations]
        assert RETIRED_CHECK_IDS.isdisjoint(probe.check for probe in result.probes)


# --- A11: anchor-range closes-structure -------------------------------------

# a 5-line set literal: the brace opens on line 1 and closes on line 5.
_LITERAL = 'ALLOWED = {\n    "a",\n    "b",\n    "c",\n}\n'


def test_anchor_range_unclosed_fails_a11(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'lit.py').write_text(_LITERAL, encoding='utf-8')
    spec = READY_SPEC.replace('Expose the widget.', 'Expose the widget. See `lit.py:1-3` for it.')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('1-3' in v.message and 'close' in v.message.lower() for v in result.violations)


def test_anchor_range_balanced_passes_a11(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'lit.py').write_text(_LITERAL, encoding='utf-8')
    spec = READY_SPEC.replace('Expose the widget.', 'Expose the widget. See `lit.py:1-5` for it.')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_anchor_range_bracket_in_string_or_comment_passes_a11(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 's.py').write_text('label = "a ] b"\nz = 10  # ) not real\n', encoding='utf-8')
    spec = READY_SPEC.replace('Expose the widget.', 'Expose the widget. See `s.py:1-2` here.')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_single_line_anchor_untouched_by_a11(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'lit.py').write_text(_LITERAL, encoding='utf-8')
    spec = READY_SPEC.replace('Expose the widget.', 'Expose the widget. See `lit.py:1` here.')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


# --- A12: fold-ledger anchor-resolution -------------------------------------


def _ledger(rows: str) -> str:
    return (
        '\n\n### Fold ledger\n\n'
        '| Finding | Target | artifact:line | Confirmed |\n'
        '|---|---|---|---|\n' + rows
    )


def test_fold_ledger_blank_anchor_fails_a12(tmp_path):
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC + _ledger('| FM-1 | §1 |  | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('ledger' in v.message.lower() for v in result.violations)


def test_fold_ledger_bad_anchor_fails_a12(tmp_path):
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `ghost.py:5` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('ghost.py' in v.message for v in result.violations)


def test_fold_ledger_resolves_passes_a12(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('line one\nline two\n', encoding='utf-8')
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `mod.py:2` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


# --- E1a: the row's target section is part of the assertion ------------------
#
# A12 resolved the anchor and stopped, so a row could name §1 and be confirmed against a blank
# line, a heading, or a line three sections away — the row's own `Target` cell was never read.
# Two programmes measured the consequence (8 of 35 rows wrong, then 90 of 125) while the gate
# printed OK. The blank-span refusal holds for any target file; membership and the heading
# refusal hold where the named span exists, which is the spec that carries the ledger.


def _line_of(text: str, needle: str) -> int:
    """The 1-based line number of the one line carrying `needle` (the fixture's own coordinate)."""
    hits = [n for n, line in enumerate(text.splitlines(), 1) if needle in line]
    assert len(hits) == 1, f'{needle!r} is on {len(hits)} lines; the fixture coordinate is unstable'
    return hits[0]


def test_fold_ledger_row_anchored_on_a_blank_line_fails_a12(tmp_path):
    # The measured shape: the coordinate resolves, and confirms nothing.
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `spec.md:LINE` | yes |\n')
    blank = _line_of(spec, 'Introduce `src/widget.py`') + 2  # the blank line before `### §2`
    assert spec.splitlines()[blank - 1].strip() == ''
    result = check_spec_ready(_write(tmp_path, spec.replace('spec.md:LINE', f'spec.md:{blank}')))
    assert not result.passed, 'a fold confirmed against a blank line passed the gate'
    assert any(v.check == 'A12' and 'blank' in v.message.lower() for v in result.violations), [
        (v.check, v.message) for v in result.violations
    ]


def test_fold_ledger_row_anchored_outside_its_named_section_fails_a12(tmp_path):
    # The row says §1; the anchor lands in §2. Both resolve, and only one of them is the record.
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `spec.md:LINE` | yes |\n')
    elsewhere = _line_of(spec, 'Expose the widget.')  # §2's body
    result = check_spec_ready(
        _write(tmp_path, spec.replace('spec.md:LINE', f'spec.md:{elsewhere}'))
    )
    assert not result.passed, 'a fold recorded against another section passed the gate'
    assert any(v.check == 'A12' and '§2' in v.message for v in result.violations), [
        (v.check, v.message) for v in result.violations
    ]


def test_fold_ledger_row_anchored_on_another_sections_heading_fails_a12(tmp_path):
    # The drifted row's other landing place: a heading that belongs to some other section.
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `spec.md:LINE` | yes |\n')
    heading = _line_of(spec, '### §2 Wire the widget into the CLI')
    result = check_spec_ready(_write(tmp_path, spec.replace('spec.md:LINE', f'spec.md:{heading}')))
    assert not result.passed, "a fold confirmed against another section's heading passed the gate"
    assert any(v.check == 'A12' and 'heading of §2' in v.message for v in result.violations), [
        (v.check, v.message) for v in result.violations
    ]


def test_fold_ledger_row_anchored_on_its_own_section_heading_passes_a12(tmp_path):
    # The boundary this repository's own ledgers drew before the rule existed: three of its specs
    # anchor every row at the heading of the section the row names. That is a correct record of
    # where the fold went, and a check that accused it would be reporting its own convention.
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `spec.md:LINE` | yes |\n')
    heading = _line_of(spec, '### §1 Add the widget module')
    result = check_spec_ready(_write(tmp_path, spec.replace('spec.md:LINE', f'spec.md:{heading}')))
    assert result.passed, [(v.check, v.message) for v in result.violations]


def test_fold_ledger_row_inside_its_named_section_passes_a12(tmp_path):
    # The control: the same shape, landed where the row says it landed.
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `spec.md:LINE` | yes |\n')
    inside = _line_of(spec, 'Introduce `src/widget.py`')
    result = check_spec_ready(_write(tmp_path, spec.replace('spec.md:LINE', f'spec.md:{inside}')))
    assert result.passed, [(v.check, v.message) for v in result.violations]


def test_fold_ledger_row_naming_no_section_keeps_the_anchor_contract(tmp_path):
    # Verify-when-present: a row that names no §N presents no membership candidate and is held to
    # the anchor contract alone — silence here, not an invented target.
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC + _ledger('| FM-1 | (none) | `spec.md:LINE` | yes |\n')
    elsewhere = _line_of(spec, 'Expose the widget.')
    result = check_spec_ready(
        _write(tmp_path, spec.replace('spec.md:LINE', f'spec.md:{elsewhere}'))
    )
    assert result.passed, [(v.check, v.message) for v in result.violations]


def test_fold_ledger_row_anchored_on_a_blank_line_of_another_file_fails_a12(tmp_path):
    # The blank refusal is not a spec-only rule: a fold confirmed against an empty line of the
    # module it changed confirms nothing there either.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('line one\n\nline three\n', encoding='utf-8')
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `mod.py:2` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any(v.check == 'A12' and 'blank' in v.message.lower() for v in result.violations)


# --- E6a: a new-instrument row records its grounding command -----------------
#
# Folds that wrote a new test instrument by analogy carried the defect class into the next round,
# four rounds running in one field report, while each row's Confirmed cell said "yes". A row that
# introduces a new instrument now says so with a `new-instrument:` marker, and A12 holds the rest of
# that cell to a backticked command and the output it printed. Unmarked rows are untouched.

_INSTRUMENT_FORM = 'new-instrument: `<command>` <its output>'


def _instrument_ledger(tmp_path, confirmed: str):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('line one\nline two\n', encoding='utf-8')
    spec = READY_SPEC + _ledger(f'| FM-1 | §1 | `mod.py:2` | {confirmed} |\n')
    return check_spec_ready(_write(tmp_path, spec))


@pytest.mark.parametrize(
    'rest',
    [
        'yes',
        'done',
        '`pytest`',  # one token is a name, not a command
        '`git grep -n load_run_id src/`',  # a command with nothing after it records no output
    ],
)
def test_fold_ledger_new_instrument_row_without_command_and_output_fails_a12(tmp_path, rest):
    result = _instrument_ledger(tmp_path, f'new-instrument: {rest}')
    assert not result.passed, f'a new-instrument row confirmed by {rest!r} passed the gate'
    hits = [v for v in result.violations if v.check == 'A12' and 'new-instrument' in v.message]
    assert hits, [(v.check, v.message) for v in result.violations]
    assert _INSTRUMENT_FORM in hits[0].message, hits[0].message
    assert rest in hits[0].message


@pytest.mark.parametrize(
    'confirmed',
    [
        'new-instrument: `git grep -n load_run_id src/` → 1 hit, src/run.py:41',
        '**new-instrument:** `uv run pytest tests/test_run.py -q` → 3 passed',
        'new-instrument: ran `rg -n "a | b" src/` and it printed 0 matches',
    ],
)
def test_fold_ledger_new_instrument_row_with_command_and_output_passes_a12(tmp_path, confirmed):
    result = _instrument_ledger(tmp_path, confirmed)
    assert result.passed, [(v.check, v.message) for v in result.violations]


def test_fold_ledger_unmarked_row_keeps_its_one_word_confirmation_a12(tmp_path):
    # Verify-when-present: every ledger written before the marker existed confirms with a word.
    result = _instrument_ledger(tmp_path, 'yes')
    assert result.passed, [(v.check, v.message) for v in result.violations]


def test_the_templates_fold_ledger_documents_the_new_instrument_marker_a12(tmp_path):
    # CONTRIBUTING 2a: the rule is read through the shipped template's own ledger block, so the
    # documented marker is the one the gate reads, and the line that documents it neither breaks
    # the table parse beneath it nor fires a check of its own in a filled-in spec. The form is
    # stated in prose there (a nested backtick span would leave `<…>` exposed to A3).
    template = (templates_root() / 'spec-template.md').read_text(encoding='utf-8')
    found = re.search(r'^### Fold ledger\n.*?(?=^### )', template, re.MULTILINE | re.DOTALL)
    assert found is not None, 'spec-template.md carries no `### Fold ledger` block'
    block = found.group(0)
    prose = ' '.join(block.split())
    assert '`new-instrument:`' in prose and 'backticked command' in prose, prose
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('line one\nline two\n', encoding='utf-8')
    for confirmed, ok in (
        ('new-instrument: `git grep -n two mod.py` → mod.py:2', True),
        ('new-instrument: yes', False),
    ):
        # The template's ledger carries a Sibling sweep column (SW13), so the row fills it.
        row = f'| FM-1 | §1 | `mod.py:2` | {confirmed} | none |\n'
        spec = READY_SPEC + '\n' + block.rstrip('\n') + '\n' + row
        result = check_spec_ready(_write(tmp_path, spec))
        assert result.passed is ok, (confirmed, [(v.check, v.message) for v in result.violations])


# --- SW13: a `Sibling sweep` column records the sweep over the fact's other statements ---------
#
# A fold changes one statement of a fact; the fact's other statements stay as they were, and the
# next round's finding is the stale sibling the fold created. A ledger whose header carries a
# `Sibling sweep` column records, per row, the command run over those statements and the lines it
# changed, or `none`. A12 fails a row whose cell in that column is empty. A ledger without the
# column is checked exactly as before (verify-when-present).

_SWEEP_HEADER = (
    '| Finding | Target section | artifact:line | Confirmed | Sibling sweep |\n'
    '|---|---|---|---|---|\n'
)


def _sweep_ledger(tmp_path, table: str):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('line one\nline two\n', encoding='utf-8')
    return check_spec_ready(_write(tmp_path, READY_SPEC + '\n\n### Fold ledger\n\n' + table))


def _sweep_hits(result) -> list:
    return [v for v in result.violations if v.check == 'A12' and 'Sibling sweep' in v.message]


@pytest.mark.parametrize('sweep', ['', '   ', '**', '-', '\u2013', '—'])
def test_fold_ledger_empty_sibling_sweep_cell_fails_a12(tmp_path, sweep):
    # A dash is how a markdown table writes an empty cell; `none` is the declaration.
    result = _sweep_ledger(
        tmp_path, _SWEEP_HEADER + f'| FM-1 | §1 | `mod.py:2` | yes | {sweep} |\n'
    )
    assert not result.passed, f'a Sibling sweep cell reading {sweep!r} passed the gate'
    hits = _sweep_hits(result)
    assert hits, [(v.check, v.message) for v in result.violations]
    assert '`none`' in hits[0].message, hits[0].message


def test_fold_ledger_row_short_of_the_sibling_sweep_column_fails_a12(tmp_path):
    # A row that stops before the column renders with that cell empty, and is read that way.
    result = _sweep_ledger(tmp_path, _SWEEP_HEADER + '| FM-1 | §1 | `mod.py:2` | yes |\n')
    assert not result.passed
    assert _sweep_hits(result), [(v.check, v.message) for v in result.violations]


@pytest.mark.parametrize(
    'sweep',
    [
        'none',
        '`none`',
        'None',
        '`git grep -n "line two" .` → mod.py:2 only; no other statement changed',
        "`rg -n 'two' docs/ src/` → changed docs/a.md:4, src/b.py:9",
    ],
)
def test_fold_ledger_filled_sibling_sweep_cell_passes_a12(tmp_path, sweep):
    result = _sweep_ledger(
        tmp_path, _SWEEP_HEADER + f'| FM-1 | §1 | `mod.py:2` | yes | {sweep} |\n'
    )
    assert result.passed, [(v.check, v.message) for v in result.violations]


def test_fold_ledger_sibling_sweep_column_is_found_by_header_name_a12(tmp_path):
    # Any position, any case: the column is read by its header, as the target section is.
    table = (
        '| Finding | **sibling sweep** | Target section | artifact:line | Confirmed |\n'
        '|---|---|---|---|---|\n'
        '| FM-1 | none | §1 | `mod.py:2` | yes |\n'
        '| FM-2 |  | §1 | `mod.py:1` | yes |\n'
    )
    result = _sweep_ledger(tmp_path, table)
    hits = _sweep_hits(result)
    assert [v.where for v in hits] == ['Fold ledger FM-2'], [
        (v.check, v.where, v.message) for v in result.violations
    ]


def test_fold_ledger_sibling_sweep_column_keeps_the_target_section_read_a12(tmp_path):
    # The new column must not displace the `§N` membership read: the row names §1, the anchor
    # lands in §2, and that still fails even with the sweep column ahead of the target column.
    (tmp_path / '.git').mkdir()
    table = (
        '| Finding | Sibling sweep | Target section | artifact:line | Confirmed |\n'
        '|---|---|---|---|---|\n'
        '| FM-1 | none | §1 | `spec.md:LINE` | yes |\n'
    )
    spec = READY_SPEC + '\n\n### Fold ledger\n\n' + table
    elsewhere = _line_of(spec, 'Expose the widget.')  # §2's body
    result = check_spec_ready(
        _write(tmp_path, spec.replace('spec.md:LINE', f'spec.md:{elsewhere}'))
    )
    assert not result.passed
    assert any(v.check == 'A12' and '§2' in v.message for v in result.violations), [
        (v.check, v.message) for v in result.violations
    ]


def test_fold_ledger_sibling_sweep_row_wider_than_its_header_is_a_column_break_a12(tmp_path):
    # The column-break rule counts the new column like any other.
    result = _sweep_ledger(
        tmp_path, _SWEEP_HEADER + '| FM-1 | §1 | `mod.py:2` | yes | rg -n a | b src/ |\n'
    )
    assert not result.passed
    assert any(v.check == 'A12' and 'column break' in v.message for v in result.violations)


@pytest.mark.parametrize(
    'table',
    [
        '| Finding | Target | artifact:line |\n|---|---|---|\n| FM-1 | §1 | `mod.py:2` |\n',
        '| Finding | Target | artifact:line | Confirmed |\n|---|---|---|---|\n'
        '| FM-1 | §1 | `mod.py:2` | yes |\n',
        '| Finding | Target | artifact:line | Confirmed | Round |\n|---|---|---|---|---|\n'
        '| FM-1 | §1 | `mod.py:2` | yes |  |\n',
    ],
    ids=['three-column', 'four-column', 'other-fifth-column'],
)
def test_fold_ledger_without_a_sibling_sweep_column_is_checked_as_before_a12(tmp_path, table):
    # Verify-when-present: every ledger written before the column existed keeps passing.
    result = _sweep_ledger(tmp_path, table)
    assert result.passed, [(v.check, v.message) for v in result.violations]


def test_the_dor_reference_line_states_the_sibling_sweep_rule_a12():
    # The rule is a contract, so it lives in the A12 line of the reference block; the core sheet
    # carries the same block (test_core_variants), and the line's cap is test_body_budgets'.
    sheet = (templates_root() / 'definition-of-ready.md').read_text(encoding='utf-8')
    a12 = next(line for line in sheet.splitlines() if line.startswith('A12 '))
    assert '`Sibling sweep`' in a12 and '`none`' in a12, a12


def test_the_templates_fold_ledger_carries_the_sibling_sweep_column_a12(tmp_path):
    # CONTRIBUTING 2a: read through the shipped template's own ledger block, in both arms, so the
    # column the template documents is the one the gate reads.
    for template_path in (
        templates_root() / 'spec-template.md',
        templates_root() / 'core' / 'spec-template.md',
    ):
        template = template_path.read_text(encoding='utf-8')
        found = re.search(
            r'^### Fold ledger\n.*?(?=^---$|^### )', template, re.MULTILINE | re.DOTALL
        )
        assert found is not None, f'{template_path} carries no `### Fold ledger` block'
        block = found.group(0)
        assert '| Finding | Target section | artifact:line | Confirmed | Sibling sweep |' in block
        for sweep, ok in (
            ('none', True),
            ('`git grep -n two mod.py` → mod.py:2', True),
            ('', False),
        ):
            row = f'| FM-1 | §1 | `mod.py:2` | yes | {sweep} |\n'
            work = tmp_path / template_path.parent.name / (sweep[:4].strip('`') or 'empty')
            work.mkdir(parents=True)
            (work / '.git').mkdir()
            (work / 'mod.py').write_text('line one\nline two\n', encoding='utf-8')
            spec = READY_SPEC + '\n' + block.rstrip('\n') + '\n' + row
            result = check_spec_ready(_write(work, spec))
            assert result.passed is ok, (
                template_path.name,
                sweep,
                [(v.check, v.message) for v in result.violations],
            )


# --- T1.4: a confirmation cell may name a RANGE ------------------------------
#
# The standing field ask: a reviewer confirming a fold that spans several lines had to either
# drop the range or record a single line the fix does not live on. Two independent reports, one
# behaviour change. Accepting ranges must not accept TRUNCATED ranges, so A11's bracket-balance
# guarantee comes with it — a citation that stops mid-literal is truncated wherever it sits.


def _staged_module(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text(
        'COLUMNS = (\n    "a",\n    "b",\n)\n\n\ndef total(rows):\n    return sum(rows)\n',
        encoding='utf-8',
    )


def test_fold_ledger_accepts_a_balanced_range_cell_a12(tmp_path):
    _staged_module(tmp_path)
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `mod.py:1-4` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_fold_ledger_rejects_a_truncated_range_cell_a12(tmp_path):
    _staged_module(tmp_path)
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `mod.py:1-3` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('bracket' in v.message for v in result.violations), [
        v.message for v in result.violations
    ]


def test_fold_ledger_range_snippet_matches_anywhere_in_the_range_a12(tmp_path):
    _staged_module(tmp_path)
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `mod.py:1-4` `"b"` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_fold_ledger_range_snippet_outside_the_range_still_fails_a12(tmp_path):
    _staged_module(tmp_path)
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `mod.py:1-4` `def total` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('drift' in v.message for v in result.violations)


def test_fold_ledger_backwards_range_cell_is_malformed_a12(tmp_path):
    _staged_module(tmp_path)
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `mod.py:4-2` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('malformed' in v.message for v in result.violations)


def test_fold_ledger_dotfile_anchor_resolves_passes_a12(tmp_path):
    # The 0.10.0 self-build friction: a fold-ledger anchor to a dotfile (`.gitignore:N`) was
    # rejected as "no resolving anchor" because the parser required a name.ext shape.
    (tmp_path / '.git').mkdir()
    (tmp_path / '.gitignore').write_text('line one\nline two\n', encoding='utf-8')
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `.gitignore:2` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_no_fold_ledger_dozes_a12(tmp_path):
    result = check_spec_ready(_write(tmp_path, READY_SPEC))
    assert result.passed, [v.message for v in result.violations]


def test_fold_ledger_snippet_matches_passes_a12(tmp_path):
    # 0.12.0 §8: an optional backticked snippet after the anchor is verified against the line.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('line one\nline two\n', encoding='utf-8')
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `mod.py:2` `line two` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_fold_ledger_snippet_mismatch_fails_a12(tmp_path):
    # 0.12.0 §8: in-range drift becomes detectable — a stale snippet fires, a bare anchor cannot.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('line one\nline two\n', encoding='utf-8')
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `mod.py:2` `moved text` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('snippet' in v.message.lower() for v in result.violations)


def test_anchor_range_non_code_file_passes_a11(tmp_path):
    # A11's bracket-balance is Python-only; a range into prose with a stray { must not fire.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'doc.md').write_text(
        'Use {placeholder and ${VAR}\nmore prose here\n', encoding='utf-8'
    )
    spec = READY_SPEC.replace('Expose the widget.', 'Expose the widget. See `doc.md:1-2` here.')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


_MULTILINE_STR = 's = """\n[ a bracket inside a multi-line string\n"""\nx = 1\n'


def test_anchor_range_multiline_string_passes_a11(tmp_path):
    # a [ inside a triple-quoted string spanning the range must not count as unclosed.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'ml.py').write_text(_MULTILINE_STR, encoding='utf-8')
    spec = READY_SPEC.replace('Expose the widget.', 'Expose the widget. See `ml.py:1-4` now.')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_fold_ledger_header_word_in_data_cell_still_fails_a12(tmp_path):
    # the header skip is positional, so a data row whose cell is the word "artifact" still fires.
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC + _ledger('| FM-1 | §1 | artifact | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('ledger' in v.message.lower() for v in result.violations)


def test_fold_ledger_error_teaches_path_line_format_a12(tmp_path):
    # §5(b) / T4b: the A12 error teaches the accepted format with a concrete path:line example.
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC + _ledger('| FM-1 | §1 |  | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    msg = ' '.join(v.message for v in result.violations)
    assert 'e.g.' in msg.lower() and ':' in msg


# --- R1: a claimed fold must carry a ledger ---------------------------------


def test_fold_claimed_without_ledger_fails_r1(tmp_path):
    # a CERTIFIED spec whose "folded in" field claims a fold but has no ledger fails (R1).
    bad = READY_SPEC.replace(
        '- **Failure modes considered & folded in:** none outstanding',
        '- **Failure modes considered & folded in:** 3 findings folded (1 BLOCKER, 2 MINOR).',
    )
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    assert any('ledger' in v.message.lower() for v in result.violations)


def test_fold_claimed_with_resolving_ledger_passes_r1(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('a\nb\n', encoding='utf-8')
    good = READY_SPEC.replace(
        '- **Failure modes considered & folded in:** none outstanding',
        '- **Failure modes considered & folded in:** 1 finding folded.',
    ) + _ledger('| FM-1 | §1 | `mod.py:2` | yes |\n')
    result = check_spec_ready(_write(tmp_path, good))
    assert result.passed, [v.message for v in result.violations]


def test_clean_certify_dozes_r1(tmp_path):
    # "none outstanding" claims no fold, so no ledger is required (clean certs do not retro-break).
    result = check_spec_ready(_write(tmp_path, READY_SPEC))
    assert result.passed, [v.message for v in result.violations]


# --- §4/U3b: first-table-only fold-ledger parse -----------------------------


def test_fold_ledger_ignores_sibling_table_in_subsection_a12(tmp_path):
    # §4/U3b: a 4-col sibling table AFTER the ledger in the same `### Fold ledger` subsection must
    # NOT be parsed as ledger rows. The OLD whole-span sweep read its cells (3rd col not an
    # artifact:line) and failed A12; first-table-only reads only the ledger.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('a\nb\n', encoding='utf-8')
    sibling = (
        '\n| Finding | Round | Disposition | Note |\n'
        '|---|---|---|---|\n'
        '| FM-9 | R1 | rejected | out of scope |\n'
    )
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `mod.py:2` | yes |\n') + sibling
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_fold_ledger_stops_at_prose_before_sibling_table_a12(tmp_path):
    # §4/U3b: a prose line ends the ledger table; a later table is not parsed as ledger rows.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('a\nb\n', encoding='utf-8')
    trailer = (
        '\nRound-1 dispositions (historical):\n\n'
        '| Finding | Round | Disposition | Note |\n'
        '|---|---|---|---|\n'
        '| FM-9 | R1 | rejected | out of scope |\n'
    )
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `mod.py:2` | yes |\n') + trailer
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_fold_ledger_header_only_dozes_a12(tmp_path):
    # §4/U3b: a `### Fold ledger` with a header row but no data rows dozes (clean certify).
    spec = (
        READY_SPEC
        + '\n\n### Fold ledger\n\n'
        + '| Finding | Target | artifact:line | Confirmed |\n|---|---|---|---|\n'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


# --- §4/U3a + U3c: error-string teaching ------------------------------------


def test_absent_sections_error_names_parent_and_child_a1(tmp_path):
    # §4/U3a: the absent-sections error names the `## Numbered sections` parent AND the `### §N`
    # child shape, and keeps its leading "no " token (the CLI template pointer depends on it).
    bad = '# Spec — empty\n\nNo numbered sections here.\n'
    result = check_spec_ready(_write(tmp_path, bad))
    nv = [v for v in result.violations if v.where == 'Numbered sections']
    assert nv, [v.where for v in result.violations]
    assert nv[0].message.startswith('no ')
    assert '## Numbered sections' in nv[0].message and '### §' in nv[0].message


def test_anchor_error_teaches_repo_root_relative_a6(tmp_path):
    # §4/U3c: the A6 anchor error teaches the repo-root-relative rule.
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `ghost.py:2`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    nv = [v for v in result.violations if 'ghost.py' in v.message]
    assert nv and 'repo-root-relative' in nv[0].message.lower()


def test_concept_to_be_created_error_teaches_body_mention_a5(tmp_path):
    # §4/U3c: the A5 'to be created' error teaches the path must also appear in a section body.
    (tmp_path / '.git').mkdir()
    bad = READY_SPEC.replace(
        '| widget | `src/widget.py` (to be created) |',
        '| widget | `src/ghost.py` (to be created) |',
    )
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    nv = [v for v in result.violations if 'ghost.py' in v.message]
    assert nv and 'body' in nv[0].message.lower()


# --- §11 (0.12.0): the Phases header convention (A4 relaxation) --------------

_NO_MANIFEST = READY_SPEC.replace(
    """## PR ↔ section manifest

| PR | Implements section | One concern? |
|---|---|---|
| PR01 | §1 | yes |
| PR02 | §2 | yes |

""",
    '',
)


def test_phases_decompose_skipped_relaxes_manifest_a4(tmp_path):
    spec = _NO_MANIFEST.replace(
        '- **Status:** ready (DoR passed)',
        '- **Status:** ready (DoR passed)\n- **Phases:** Decide+Specify (Decompose: skipped)',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_missing_manifest_without_declaration_still_fails_a4(tmp_path):
    result = check_spec_ready(_write(tmp_path, _NO_MANIFEST))
    assert not result.passed
    assert any('manifest' in v.message.lower() for v in result.violations)


def test_phases_without_skip_does_not_relax_a4(tmp_path):
    spec = _NO_MANIFEST.replace(
        '- **Status:** ready (DoR passed)',
        '- **Status:** ready (DoR passed)\n- **Phases:** all 8',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('manifest' in v.message.lower() for v in result.violations)


def test_declared_skip_with_present_manifest_still_checked_a4(tmp_path):
    # The declaration is not a blanket escape: a manifest that IS present gets the full bijection.
    spec = READY_SPEC.replace(
        '- **Status:** ready (DoR passed)',
        '- **Status:** ready (DoR passed)\n- **Phases:** Decide+Specify (Decompose: skipped)',
    ).replace('| PR02 | §2 | yes |\n', '')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('§2' in v.message and 'cover' in v.message.lower() for v in result.violations)


# --- KEEL-B03: field extraction reads a token, and violations name it --------


def test_certification_artifact_reads_the_leading_path_token(tmp_path):
    # The field consumed more text than the field it names: everything after the path was
    # stripped of backticks and resolved as part of the path, so recording a prior round in the
    # same cell reddened the gate. The parser takes the leading path token and ignores the prose.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'spec.premortem.md').write_text(
        'PREMORTEM-VERDICT: CERTIFIED pre-mortem-review@0.13.1\n', encoding='utf-8'
    )
    spec = READY_SPEC.replace(
        '- **Verdict:** CERTIFIED',
        '- **Verdict:** CERTIFIED\n- **Certification artifact:** `spec.premortem.md` '
        '(round 2; round 1 is kept at `spec.premortem-r1.md`)',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [(v.where, v.message) for v in result.violations]


def test_certification_naming_a_later_round_first_reads_that_round(tmp_path):
    # Characterization (passes on the base): the field leads with the LATEST round's file, and B2
    # reads that leading token. Round 1 is kept at the unsuffixed name and disagrees on purpose,
    # so a reader that took any other token would fail this spec.
    spec = _write(
        tmp_path, _with_artifact_field('`spec.premortem-r2.md` (round 1 at `spec.premortem.md`)')
    )
    (tmp_path / 'spec.premortem.md').write_text(
        _artifact_text('PREMORTEM-VERDICT: NEEDS-REVISION'), encoding='utf-8'
    )
    (tmp_path / 'spec.premortem-r2.md').write_text(
        _artifact_text('PREMORTEM-VERDICT: CERTIFIED', spec_hash(spec)), encoding='utf-8'
    )
    result = check_spec_ready(spec)
    assert result.passed, [(v.where, v.message) for v in result.violations]
    assert result.warnings == ()


def test_certification_artifact_missing_file_still_fails_and_names_the_token(tmp_path):
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC.replace(
        '- **Verdict:** CERTIFIED',
        '- **Verdict:** CERTIFIED\n- **Certification artifact:** `ghost.premortem.md` (round 2)',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    nv = [v for v in result.violations if v.where == 'Certification artifact']
    assert nv and 'ghost.premortem.md' in nv[0].message
    assert 'round 2' not in nv[0].message  # the prose was never part of the path


def test_fold_ledger_anchor_is_found_in_any_column(tmp_path):
    # A12 read cells[2] positionally, so a ledger with a round column (or any other shape) failed
    # on a row whose anchor was perfectly good — it just was not the third cell.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('a\nb\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        '- **Failure modes considered & folded in:** none outstanding',
        '- **Failure modes considered & folded in:** 1 finding folded.',
    ) + (
        '\n### Fold ledger\n\n'
        '| Finding | Round | Target section | artifact:line | Confirmed |\n'
        '|---|---|---|---|---|\n'
        '| FM-1 | r2 | §1 | `mod.py:2` | yes |\n'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [(v.where, v.message) for v in result.violations]


def test_fold_ledger_row_without_an_anchor_names_the_cell_it_read(tmp_path):
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC.replace(
        '- **Failure modes considered & folded in:** none outstanding',
        '- **Failure modes considered & folded in:** 1 finding folded.',
    ) + _ledger('| FM-1 | §1 | folded, see the section | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    nv = [v for v in result.violations if v.where.startswith('Fold ledger')]
    assert nv and 'folded, see the section' in nv[0].message


def test_section_refs_in_a_references_section_are_skipped(tmp_path):
    # A References section cites other documents by their own section numbers; the § glyph there
    # is not a claim about this spec's sections.
    spec = READY_SPEC + '\n## References\n\nThe orchestrator contract, §4 and §9.\n'
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [(v.where, v.message) for v in result.violations]


def test_parenthesised_section_ref_keeps_its_cross_doc_cue(tmp_path):
    # `docs/doctrine.md` (§6) — the cue lookback saw the '(' and lost the document token.
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`, per `docs/doctrine.md` (§6).'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [(v.where, v.message) for v in result.violations]


def test_dangling_intra_spec_ref_still_fails_a8(tmp_path):
    # The lenient directions above must not swallow a real dangler in ordinary prose.
    spec = READY_SPEC.replace('Introduce `src/widget.py`.', 'Introduce it, as §9 requires.')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('§9' in v.message for v in result.violations)


# --- KEEL-B01: the declared spec kind (the Part-A structural trio) -----------

# A legitimate small spec: one change, no decomposition, so no trio at all. The compensating
# control is that it must still carry a non-trivial acceptance criterion somewhere.
_SINGLE_CHANGE = """# Spec — retire the compatibility shim

- **Status:** ready (DoR passed)
- **Kind:** single-change

## Goal

Delete the compatibility shim now that every caller is migrated.

## Change

Remove the shim module and the import that reaches it. **Acceptance criterion:** the module is
gone and the suite passes with no importer of it left in the tree.

## Pre-mortem certification

- **Reviewer:** review-panel (non-author)
- **Verdict:** CERTIFIED
- **Date:** 2026-08-11
- **Failure modes considered & folded in:** none outstanding
"""


def test_declared_single_change_relaxes_the_trio(tmp_path):
    result = check_spec_ready(_write(tmp_path, _SINGLE_CHANGE))
    assert result.passed, [(v.where, v.message) for v in result.violations]


def test_undeclared_small_spec_still_fails_the_trio(tmp_path):
    # Without the declaration nothing is relaxed — the kind is a declaration, not a shape sniff.
    spec = _SINGLE_CHANGE.replace('- **Kind:** single-change\n', '')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    wheres = {v.where for v in result.violations}
    assert wheres >= {'Numbered sections', 'PR ↔ section manifest', 'Concept → module map'}


def test_declared_series_does_not_relax(tmp_path):
    spec = _SINGLE_CHANGE.replace('- **Kind:** single-change', '- **Kind:** series')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any(v.where == 'PR ↔ section manifest' for v in result.violations)


def test_unknown_kind_names_the_offending_token(tmp_path):
    spec = _SINGLE_CHANGE.replace('- **Kind:** single-change', '- **Kind:** smallish')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    nv = [v for v in result.violations if v.where == 'Kind']
    assert nv and 'smallish' in nv[0].message
    # and it relaxes nothing — an unreadable declaration is not a pass
    assert any(v.where == 'PR ↔ section manifest' for v in result.violations)


def test_single_change_still_checks_a_present_trio_section(tmp_path):
    # The declaration widens absence-tolerance only: a section that IS present is checked in full.
    spec = _SINGLE_CHANGE.replace(
        '## Pre-mortem certification',
        '## PR ↔ section manifest\n\n'
        '| PR | Implements section | One concern? |\n|---|---|---|\n| PR01 | §7 | yes |\n\n'
        '## Pre-mortem certification',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('§7' in v.message for v in result.violations)


def test_single_change_needs_an_acceptance_criterion(tmp_path):
    # With no numbered sections there is nothing for A2 to read, so the criterion floor moves to
    # the document: a relaxed spec that promises nothing observable is not Ready.
    spec = _SINGLE_CHANGE.replace(
        '**Acceptance criterion:** the module is\ngone and the suite passes with no importer of '
        'it left in the tree.',
        'It goes away.',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('acceptance criterion' in v.message.lower() for v in result.violations)


def test_single_change_trivial_acceptance_criterion_fails(tmp_path):
    spec = _SINGLE_CHANGE.replace(
        '**Acceptance criterion:** the module is\ngone and the suite passes with no importer of '
        'it left in the tree.',
        '**Acceptance criterion:** done.',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('acceptance criterion' in v.message.lower() for v in result.violations)


def test_missing_trio_sections_name_the_exact_heading(tmp_path):
    # The violation names the section to add and the declaration that would relax it, instead of
    # restating the generic requirement — the three consecutive operator overrides in the field
    # were all on this message.
    bad = '# Spec — empty\n\nNothing here yet.\n'
    result = check_spec_ready(_write(tmp_path, bad))
    by_where = {v.where: v.message for v in result.violations}
    assert '## PR ↔ section manifest' in by_where['PR ↔ section manifest']
    assert '## Concept → module map' in by_where['Concept → module map']
    assert '## Numbered sections' in by_where['Numbered sections']
    for message in by_where.values():
        assert message.startswith('no ')  # the CLI template pointer depends on this token
    assert 'single-change' in by_where['PR ↔ section manifest']


# --- §10 (0.12.0): Status x Verdict currency ---------------------------------


def test_status_draft_with_certified_warns(tmp_path):
    spec = READY_SPEC.replace('- **Status:** ready (DoR passed)', '- **Status:** draft')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed
    assert any(
        'status' in w.message.lower() and 'draft' in w.message.lower() for w in result.warnings
    )


def test_status_ready_no_currency_warn(tmp_path):
    result = check_spec_ready(_write(tmp_path, READY_SPEC))
    assert not any('draft' in w.message.lower() for w in result.warnings)


def test_no_status_field_no_currency_warn(tmp_path):
    # FM-19: pre-template specs (and the CLI fixtures) carry no Status header at all.
    spec = READY_SPEC.replace('- **Status:** ready (DoR passed)\n', '')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed
    assert not any('draft' in w.message.lower() for w in result.warnings)


def test_status_currency_warn_not_in_structure_only(tmp_path):
    spec = READY_SPEC.replace('- **Status:** ready (DoR passed)', '- **Status:** draft')
    result = check_spec_ready(_write(tmp_path, spec), structure_only=True)
    assert not any('draft' in w.message.lower() for w in result.warnings)


def test_uncertified_spec_no_currency_warn(tmp_path):
    spec = READY_SPEC.replace('- **Status:** ready (DoR passed)', '- **Status:** draft').replace(
        '- **Verdict:** CERTIFIED', '- **Verdict:** not yet certified'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert not any('draft' in w.message.lower() for w in result.warnings)


# --- §4 (0.12.0): unique-basename resolution --------------------------------


def test_anchor_unique_basename_resolves_with_a_warning_a6(tmp_path):
    # KEEL-B04: the shorthand keel's own reviewer emits. The gate already computed the expansion
    # and offered it as a hint; it now applies it, and names what it applied.
    (tmp_path / '.git').mkdir()
    pkg = tmp_path / 'src' / 'pkg'
    pkg.mkdir(parents=True)
    (pkg / 'mod.py').write_text('one\ntwo\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `mod.py:2`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [(v.where, v.message) for v in result.violations]
    assert any('src/pkg/mod.py:2' in w.message for w in result.warnings), result.warnings


def test_anchor_ambiguous_basename_still_fails_and_names_the_candidates_a6(tmp_path):
    (tmp_path / '.git').mkdir()
    for sub in ('a', 'b'):
        d = tmp_path / sub
        d.mkdir()
        (d / 'mod.py').write_text('one\ntwo\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `mod.py:2`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    nv = [v for v in result.violations if 'mod.py' in v.message]
    assert nv and 'a/mod.py' in nv[0].message and 'b/mod.py' in nv[0].message


def test_anchor_no_basename_match_still_fails_a6(tmp_path):
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `ghost.py:2`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('ghost.py' in v.message for v in result.violations)


def test_anchor_vendor_tree_excluded_from_uniqueness_a6(tmp_path):
    # FM-12: a .venv copy must not defeat exactly-one; the expansion names the real file.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'src').mkdir()
    (tmp_path / 'src' / 'mod.py').write_text('one\ntwo\n', encoding='utf-8')
    venv = tmp_path / '.venv' / 'lib'
    venv.mkdir(parents=True)
    (venv / 'mod.py').write_text('one\ntwo\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `mod.py:2`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [(v.where, v.message) for v in result.violations]
    assert any('src/mod.py:2' in w.message for w in result.warnings), result.warnings


def test_basename_expansion_still_verifies_the_snippet_a6(tmp_path):
    # The expansion is a resolution, not a pass: the snippet is checked against the file it found.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'src').mkdir()
    (tmp_path / 'src' / 'mod.py').write_text('one\ntwo\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `mod.py:2` `three`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('snippet' in v.message.lower() for v in result.violations)


def test_basename_expansion_still_range_checks_the_line_a6(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'src').mkdir()
    (tmp_path / 'src' / 'mod.py').write_text('one\ntwo\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `mod.py:99`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('out of range' in v.message for v in result.violations)


def test_fold_ledger_bare_basename_resolves_with_a_warning_a12(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'src').mkdir()
    (tmp_path / 'src' / 'mod.py').write_text('one\ntwo\n', encoding='utf-8')
    spec = READY_SPEC + _ledger('| FM-1 | §1 | `mod.py:2` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [(v.where, v.message) for v in result.violations]
    assert any('src/mod.py:2' in w.message for w in result.warnings), result.warnings


def test_to_be_created_basename_claim_passes_a5(tmp_path):
    # A body naming the file by its unique basename claims the map's full path (0.12.0 §4).
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC.replace(
        '| widget | `src/widget.py` (to be created) |',
        '| widget | `src/pkg/server.py` (to be created) |',
    ).replace('Introduce `src/widget.py`.', 'Introduce `server.py` as the entry module.')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_to_be_created_ambiguous_basename_still_fails_a5(tmp_path):
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC.replace(
        '| widget | `src/widget.py` (to be created) |',
        '| widget | `a/server.py` (to be created) |\n| gadget | `b/server.py` (to be created) |',
    ).replace('Introduce `src/widget.py`.', 'Introduce `server.py` as the entry module.')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert sum('server.py' in v.message for v in result.violations) == 2


def test_to_be_created_basename_substring_does_not_claim_a5(tmp_path):
    # `server.py` inside `myserver.py` is not a claim of server.py.
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC.replace(
        '| widget | `src/widget.py` (to be created) |',
        '| widget | `src/pkg/server.py` (to be created) |',
    ).replace('Introduce `src/widget.py`.', 'Introduce `myserver.py` here.')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('server.py' in v.message for v in result.violations)


# --- B2: certification artifact + canonical spec hash (0.12.0 §1) ------------


def _with_artifact_field(ref: str) -> str:
    return READY_SPEC.replace(
        '- **Reviewer:** review-panel (non-author)',
        f'- **Reviewer:** review-panel (non-author)\n- **Certification artifact:** {ref}',
    )


def _artifact_text(verdict_line: str, hash_value: str = '') -> str:
    hash_line = f'- **Spec-hash:** {hash_value}\n' if hash_value else ''
    return (
        '# Pre-mortem artifact — widget\n\n'
        '- **Spec:** spec.md\n'
        '- **Reviewer:** review-panel (non-author)\n'
        f'{hash_line}\n'
        'Findings prose here.\n\n'
        f'{verdict_line}\n'
    )


def _operator_close_spec(ref: str) -> str:
    # An operator-accepted CONDITIONAL-CERTIFY + a named Operator + the artifact field.
    return READY_SPEC.replace(
        '- **Reviewer:** review-panel (non-author)\n- **Verdict:** CERTIFIED',
        '- **Reviewer:** review-panel (non-author)\n'
        f'- **Certification artifact:** {ref}\n'
        '- **Verdict:** CONDITIONAL-CERTIFY — COND-1 discharged by the Operator\n'
        '- **Operator:** grimaldo',
    )


def test_absent_artifact_field_warns_b2(tmp_path):
    result = check_spec_ready(_write(tmp_path, READY_SPEC))
    assert result.passed
    assert any('artifact' in w.message.lower() for w in result.warnings)


def test_empty_artifact_field_is_absent_b2(tmp_path):
    # FM-22: the template ships the field empty-valued; empty ≡ absent (WARN, no violation).
    result = check_spec_ready(_write(tmp_path, _with_artifact_field('').rstrip() + '\n'))
    assert result.passed, [v.message for v in result.violations]
    assert any('artifact' in w.message.lower() for w in result.warnings)


def test_artifact_missing_file_fails_b2(tmp_path):
    result = check_spec_ready(_write(tmp_path, _with_artifact_field('ghost.premortem.md')))
    assert not result.passed
    assert any('ghost.premortem.md' in v.message for v in result.violations)


def test_artifact_without_verdict_line_fails_b2(tmp_path):
    (tmp_path / 'premortem.md').write_text('# artifact\n\nno verdict here\n', encoding='utf-8')
    result = check_spec_ready(_write(tmp_path, _with_artifact_field('premortem.md')))
    assert not result.passed
    assert any('PREMORTEM-VERDICT' in v.message for v in result.violations)


def test_artifact_verdict_mismatch_fails_b2(tmp_path):
    (tmp_path / 'premortem.md').write_text(
        _artifact_text('PREMORTEM-VERDICT: NEEDS-REVISION'), encoding='utf-8'
    )
    result = check_spec_ready(_write(tmp_path, _with_artifact_field('premortem.md')))
    assert not result.passed
    assert any('disagrees' in v.message.lower() for v in result.violations)


def test_artifact_matching_hash_and_verdict_passes_clean_b2(tmp_path):
    spec = _write(tmp_path, _with_artifact_field('premortem.md'))
    (tmp_path / 'premortem.md').write_text(
        _artifact_text('PREMORTEM-VERDICT: CERTIFIED', spec_hash(spec)), encoding='utf-8'
    )
    result = check_spec_ready(spec)
    assert result.passed, [v.message for v in result.violations]
    assert result.warnings == ()


def test_artifact_hash_mismatch_warns_b2(tmp_path):
    spec = _write(tmp_path, _with_artifact_field('premortem.md'))
    (tmp_path / 'premortem.md').write_text(
        _artifact_text('PREMORTEM-VERDICT: CERTIFIED', 'deadbeef' * 8), encoding='utf-8'
    )
    result = check_spec_ready(spec)
    assert result.passed, [v.message for v in result.violations]
    assert any('earlier revision' in w.message.lower() for w in result.warnings)


def test_operator_close_hash_warn_names_the_close_b2(tmp_path):
    # §4: an operator-accepted CONDITIONAL-CERTIFY with a stale artifact hash passes with the B1
    # WARN and a B2 hash WARN that names the operator close (the expected honest state).
    spec = _write(tmp_path, _operator_close_spec('premortem.md'))
    (tmp_path / 'premortem.md').write_text(
        _artifact_text('PREMORTEM-VERDICT: CONDITIONAL-CERTIFY', 'deadbeef' * 8), encoding='utf-8'
    )
    result = check_spec_ready(spec)
    assert result.passed, [v.message for v in result.violations]
    assert any('operator close' in w.message.lower() for w in result.warnings)


def test_certified_hash_warn_omits_operator_close_b2(tmp_path):
    # §4: a plain CERTIFIED verdict's hash WARN must NOT carry the operator-close pointer — it
    # would bless arbitrary post-certification edits.
    spec = _write(tmp_path, _with_artifact_field('premortem.md'))
    (tmp_path / 'premortem.md').write_text(
        _artifact_text('PREMORTEM-VERDICT: CERTIFIED', 'deadbeef' * 8), encoding='utf-8'
    )
    result = check_spec_ready(spec)
    assert any('earlier revision' in w.message.lower() for w in result.warnings)
    assert not any('operator close' in w.message.lower() for w in result.warnings)


def test_recorded_certified_versus_conditional_artifact_still_fails_b2(tmp_path):
    # §4: the close's 'do not rewrite to CERTIFIED' rule stays gate-enforced — a recorded CERTIFIED
    # against an artifact whose token is CONDITIONAL-CERTIFY fails B2.
    spec = _write(tmp_path, _with_artifact_field('premortem.md'))
    (tmp_path / 'premortem.md').write_text(
        _artifact_text('PREMORTEM-VERDICT: CONDITIONAL-CERTIFY', spec_hash(spec)), encoding='utf-8'
    )
    result = check_spec_ready(spec)
    assert not result.passed
    assert any('disagrees' in v.message for v in result.violations)


def test_artifact_identity_suffixed_verdict_passes_b2(tmp_path):
    # FM-16 seventh case: §2's identity suffix after the token is inert trailing text.
    spec = _write(tmp_path, _with_artifact_field('premortem.md'))
    (tmp_path / 'premortem.md').write_text(
        _artifact_text('PREMORTEM-VERDICT: CERTIFIED — pre-mortem-review@0.12.0', spec_hash(spec)),
        encoding='utf-8',
    )
    result = check_spec_ready(spec)
    assert result.passed, [v.message for v in result.violations]
    assert result.warnings == ()


def test_artifact_column_zero_schema_quote_does_not_shadow_b2(tmp_path):
    # FM-8: B2 reads the LAST line-anchored verdict line; a column-0 schema quote above it is inert.
    spec = _write(tmp_path, _with_artifact_field('premortem.md'))
    body = _artifact_text('PREMORTEM-VERDICT: CERTIFIED', spec_hash(spec)).replace(
        'Findings prose here.',
        'Findings prose here.\nPREMORTEM-VERDICT: <CERTIFIED | CONDITIONAL-CERTIFY | '
        'NEEDS-REVISION> is the contract line.',
    )
    (tmp_path / 'premortem.md').write_text(body, encoding='utf-8')
    result = check_spec_ready(spec)
    assert result.passed, [v.message for v in result.violations]


def _unstamped(spec: str) -> str:
    """READY_SPEC without its header `Kit:` stamp — every corpus spec authored before T0.3."""
    return spec.replace(f'- **Kit:** {__version__}\n', '')


def test_kit_stamp_minor_skew_warns_even_structure_only(tmp_path):
    # 0.12.0 §9: a spec stamped from an older kit self-announces — and the author loop
    # (--structure-only) is where skew bites first, so the WARN reaches it. The legacy HTML-comment
    # form is still read: T0.3 retires it from the template, not from the specs already carrying it.
    spec = _unstamped(READY_SPEC) + '\n<!-- keel kit 0.10.0 -->\n'
    result = check_spec_ready(_write(tmp_path, spec), structure_only=True)
    assert result.passed, [v.message for v in result.violations]
    assert any('kit' in w.message.lower() for w in result.warnings)


def test_header_kit_stamp_minor_skew_warns_w1(tmp_path):
    # T0.3: the stamp's home is the visible header, so it survives the hand-copy that lost the
    # HTML comment (no authored spec in the census carried the comment form).
    spec = _unstamped(READY_SPEC).replace(
        '- **Status:** ready (DoR passed)', '- **Status:** ready (DoR passed)\n- **Kit:** 0.10.0'
    )
    result = check_spec_ready(_write(tmp_path, spec), structure_only=True)
    assert result.passed, [v.message for v in result.violations]
    assert any('0.10.0' in w.message for w in result.warnings), result.warnings


def test_kit_stamp_current_version_is_silent(tmp_path):
    spec = _unstamped(READY_SPEC) + f'\n<!-- keel kit {__version__} -->\n'
    result = check_spec_ready(_write(tmp_path, spec), structure_only=True)
    assert result.passed
    assert not any('kit' in w.message.lower() for w in result.warnings)


def test_header_kit_stamp_current_version_is_silent(tmp_path):
    result = check_spec_ready(_write(tmp_path, READY_SPEC), structure_only=True)
    assert result.passed
    assert result.warnings == ()


def test_unstamped_spec_warns_w1(tmp_path):
    # T0.3 widens W1 to the only case the census actually observed: NO authored spec carries a
    # stamp, so a check that only fires on a skewed stamp had zero material forever. The WARN names
    # the missing declaration, and reaches the author loop where the skew bites first.
    result = check_spec_ready(_write(tmp_path, _unstamped(READY_SPEC)), structure_only=True)
    assert result.passed, [v.message for v in result.violations]
    assert any(
        'unstamped' in w.message.lower() or 'no kit' in w.message.lower() for w in result.warnings
    ), result.warnings


def test_unstamped_warning_names_the_header_field(tmp_path):
    # An unstamped WARN that does not say what to write is a nag, not a nudge.
    result = check_spec_ready(_write(tmp_path, _unstamped(READY_SPEC)), structure_only=True)
    assert any('**Kit:**' in w.message for w in result.warnings), result.warnings


def test_structure_only_skips_b2(tmp_path):
    result = check_spec_ready(
        _write(tmp_path, _with_artifact_field('ghost.premortem.md')), structure_only=True
    )
    assert result.passed, [v.message for v in result.violations]
    assert result.warnings == ()


def test_spec_hash_stable_across_cert_block_growth(tmp_path):
    # FM-1: appending ledger rows CHANGES the cert section's line count; the hash must not move.
    before = spec_hash(_write(tmp_path, READY_SPEC))
    grown = READY_SPEC + (
        '\n### Fold ledger\n\n'
        '| Finding | Target | artifact:line | Confirmed |\n'
        '|---|---|---|---|\n'
        '| FM-1 | §1 | `spec.md:1` | yes |\n'
        '| FM-2 | §2 | `spec.md:1` | yes |\n'
    )
    after = spec_hash(_write(tmp_path, grown))
    assert before == after


def test_spec_hash_changes_on_body_edit(tmp_path):
    before = spec_hash(_write(tmp_path, READY_SPEC))
    after = spec_hash(_write(tmp_path, READY_SPEC.replace('Introduce', 'Rework')))
    assert before != after


def test_status_flip_does_not_move_the_spec_hash(tmp_path):
    # W2's self-defeat (T0.4): the warning tells the author to update the header `Status:`, and
    # doing so used to move the hash and invalidate the certification the same run just verified.
    # The header Status line is excluded from the hash exactly as the certification section is.
    draft = READY_SPEC.replace('- **Status:** ready (DoR passed)', '- **Status:** draft')
    assert spec_hash(_write(tmp_path, draft)) == spec_hash(_write(tmp_path, READY_SPEC))


def test_removing_the_header_status_line_entirely_does_not_move_the_hash(tmp_path):
    without = READY_SPEC.replace('- **Status:** ready (DoR passed)\n', '')
    assert spec_hash(_write(tmp_path, without)) == spec_hash(_write(tmp_path, READY_SPEC))


def test_a_status_line_in_the_body_still_moves_the_hash(tmp_path):
    # The exclusion is the HEADER field, not the word: a spec that discusses a `Status:` field in
    # a numbered section is discussing content, and content still binds the certification.
    edited = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`.\n- **Status:** rework'
    )
    assert spec_hash(_write(tmp_path, edited)) != spec_hash(_write(tmp_path, READY_SPEC))


def test_spec_hash_indifferent_to_crlf(tmp_path):
    lf = spec_hash(_write(tmp_path, READY_SPEC))
    crlf_spec = tmp_path / 'crlf.md'
    crlf_spec.write_bytes(READY_SPEC.replace('\n', '\r\n').encode('utf-8'))
    assert spec_hash(crlf_spec) == lf


def test_spec_hash_fenced_cert_heading_does_not_shift_span(tmp_path):
    # A fenced example `## Pre-mortem certification` heading must not truncate the hashed span.
    fenced = READY_SPEC.replace(
        'Introduce `src/widget.py`.',
        'Introduce `src/widget.py`.\n\n```\n## Pre-mortem certification\n```\n',
    )
    with_fence = spec_hash(_write(tmp_path, fenced))
    without = spec_hash(_write(tmp_path, READY_SPEC))
    assert with_fence != without  # the fence lines themselves are hashed (raw), but…
    # …the real cert section is still excluded: editing ITS content moves neither hash.
    grown = fenced.replace(
        '- **Failure modes considered & folded in:** none outstanding',
        '- **Failure modes considered & folded in:** none outstanding\n- extra cert line',
    )
    assert spec_hash(_write(tmp_path, grown)) == with_fence


# --- §1 (0.13.0): the shared text-segmentation layer ------------------------


def test_wrapped_inline_span_angle_passes_a3(tmp_path):
    # A `<...>`-shaped token inside an inline-code span that wraps a line is masked, not a leftover.
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.',
        'Introduce `src/widget.py`. It accepts `watermark=\n<info or None>` downstream.',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_wrapped_span_keeps_line_numbers_true_a3(tmp_path):
    # Space-fill (never deletion): a bare placeholder after a wrapped span reports its true line.
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.',
        'Introduce `src/widget.py`. A `spanning\nexample` then a bare <leftover thing here>.',
    )
    lines = spec.split('\n')
    expected = next(i for i, ln in enumerate(lines, 1) if '<leftover thing here>' in ln)
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any(
        v.where == f'line {expected}' and 'placeholder' in v.message.lower()
        for v in result.violations
    )


def test_fold_ledger_pipe_in_backticked_cell_passes_a12(tmp_path):
    # A required ledger cell containing a backticked type union (`... | None`) no longer misparses.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('line one\nline two\n', encoding='utf-8')
    spec = READY_SPEC + _ledger('| FM-1 | `-> pl.DataFrame | None` | `mod.py:2` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_fold_ledger_bare_pipe_names_column_break_a12(tmp_path):
    # A genuinely bare pipe still fails — the message now names the column break, not a lost anchor.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'mod.py').write_text('line one\nline two\n', encoding='utf-8')
    spec = READY_SPEC + _ledger('| FM-1 | -> a | b | `mod.py:2` | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('column break' in v.message.lower() for v in result.violations)


def test_slash_joined_docref_passes_a8(tmp_path):
    good = READY_SPEC.replace(
        'Expose the widget.', 'Expose the widget. Per ADR-0103 §3/§4 the cutover is staged.'
    )
    result = check_spec_ready(_write(tmp_path, good))
    assert result.passed, [v.message for v in result.violations]


def test_endash_joined_docref_passes_a8(tmp_path):
    good = READY_SPEC.replace(
        'Expose the widget.',
        'Expose the widget. Per ADR-0104 §1–§3 the plan holds.',  # noqa: RUF001 (en-dash under test)
    )
    result = check_spec_ready(_write(tmp_path, good))
    assert result.passed, [v.message for v in result.violations]


def test_intra_spec_joined_dangler_still_fails_a8(tmp_path):
    bad = READY_SPEC.replace('Expose the widget.', 'Expose the widget. See §1/§9 for the plan.')
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    assert any('§9' in v.message for v in result.violations)


def test_backticked_section_glyph_mention_passes_a8(tmp_path):
    good = READY_SPEC.replace(
        'Expose the widget.', 'Expose the widget. The `§9` glyph is quoted here.'
    )
    result = check_spec_ready(_write(tmp_path, good))
    assert result.passed, [v.message for v in result.violations]


def test_backticked_md_cue_before_dangling_section_passes_a8(tmp_path):
    # NF-2 / FM-1 blocker: a backticked `.md` doc-cue before an unbacked §N to a non-existent
    # section must NOT fire A8 — the cue lookback reads the unmasked line at the same offset.
    good = READY_SPEC.replace(
        'Expose the widget.',
        'Expose the widget. Per `docs/doctrine.md` §9 the rollback is staged.',
    )
    result = check_spec_ready(_write(tmp_path, good))
    assert result.passed, [v.message for v in result.violations]


def test_manifest_pipe_in_backticked_cell_passes_a4(tmp_path):
    spec = READY_SPEC.replace('| PR01 | §1 | yes |', '| PR01 (`A | B`) | §1 | yes |')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_concept_pipe_in_backticked_cell_passes_a5(tmp_path):
    spec = READY_SPEC.replace(
        '| widget | `src/widget.py` (to be created) |',
        '| widget (`A | B`) | `src/widget.py` (to be created) |',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [v.message for v in result.violations]


def test_acceptance_violation_names_the_marker_the_gate_reads_a2(tmp_path):
    # The field cost: a section carried its criterion under a different heading, and the message
    # said only what was missing — the accepted form was found by grepping a sibling spec.
    bad = READY_SPEC.replace('**Acceptance criterion:** running', '**Done when:** running')
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    missing = [v for v in result.violations if v.check == 'A2']
    assert missing and '`acceptance criterion`' in missing[0].message, missing


def test_trivial_acceptance_violation_names_the_paragraph_rule_a2(tmp_path):
    # The criterion is present and full, but a blank line splits it from the marker — which the
    # gate counts as an empty criterion. That rule is why the message now states it.
    bad = READY_SPEC.replace(
        '**Acceptance criterion:** running', '**Acceptance criterion:**\n\nrunning'
    )
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    trivial = [v for v in result.violations if v.check == 'A2']
    assert trivial and 'paragraph immediately after the marker' in trivial[0].message, trivial


def test_dangling_section_ref_names_the_cross_document_escape_a8(tmp_path):
    # Three field reports rewrote `§8` into prose to satisfy the linter. The escape ships; the
    # message never named it.
    bad = READY_SPEC.replace('Expose the widget.', 'Expose the widget. See §8 for the cutover.')
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    dangling = [v for v in result.violations if v.check == 'A8']
    assert dangling and 'ADR-0002' in dangling[0].message, dangling


def test_dangling_section_ref_names_the_fence_form_a8(tmp_path):
    # A verbatim quote that carries another document's §N cannot take a cue without altering the
    # quote; the form that fits is a fenced block, which is masked before every check. The
    # message named the cue and the backtick but not the fence (E2b).
    bad = READY_SPEC.replace('Expose the widget.', 'Expose the widget. See §9 for the cutover.')
    result = check_spec_ready(_write(tmp_path, bad))
    assert not result.passed
    dangling = [v for v in result.violations if v.check == 'A8']
    assert dangling and 'fenced' in dangling[0].message, dangling


def test_vendored_only_basename_match_is_refused_and_names_the_twin_a6(tmp_path):
    # KEEL-B04 made expansion possible; in an estate that vendors its dependencies the twin is
    # the likeliest unique match, so the WARN read "resolved, carry on" over the wrong file.
    (tmp_path / '.git').mkdir()
    vendored = tmp_path / 'dbt_packages' / 'fin_model' / 'docs'
    vendored.mkdir(parents=True)
    (vendored / 'contracts.py').write_text('one\ntwo\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `contracts.py:2`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    refused = [v for v in result.violations if 'contracts.py' in v.message]
    assert refused, [(v.where, v.message) for v in result.violations]
    assert 'vendored copy' in refused[0].message
    assert 'dbt_packages/fin_model/docs/contracts.py' in refused[0].message
    assert not any('contracts.py' in w.message for w in result.warnings), result.warnings


def test_vendored_twin_does_not_defeat_the_real_source_match_a6(tmp_path):
    # The partition must not change what already worked: a source file plus its vendored twin
    # still resolves to the source, with the expansion WARN.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'src').mkdir()
    (tmp_path / 'src' / 'contracts.py').write_text('one\ntwo\n', encoding='utf-8')
    vendored = tmp_path / 'vendor' / 'pkg'
    vendored.mkdir(parents=True)
    (vendored / 'contracts.py').write_text('one\ntwo\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `contracts.py:2`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [(v.where, v.message) for v in result.violations]
    assert any('src/contracts.py:2' in w.message for w in result.warnings), result.warnings


def test_a_parent_prefixed_anchor_resolves_when_the_sibling_is_on_disk_a6(tmp_path):
    # Half of the backlog row's premise was already true: the filesystem resolves the parent
    # segment and the file check succeeds, so this passed before the change and still does.
    repo = tmp_path / 'repo'
    (repo / '.git').mkdir(parents=True)
    sibling = tmp_path / 'sibling'
    sibling.mkdir()
    (sibling / 'mod.py').write_text('one\ntwo\nthree\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `../sibling/mod.py:2` `two`.'
    )
    path = repo / 'spec.md'
    path.write_text(spec, encoding='utf-8')
    result = check_spec_ready(path)
    assert result.passed, [(v.where, v.message) for v in result.violations]


def test_an_absent_sibling_is_never_expanded_to_an_in_repo_twin_a6(tmp_path):
    # The defect that actually existed: the basename search rglobs THIS repo and, on a unique hit,
    # silently retargets the citation to an unrelated file of the same name — with a WARN reading
    # "the expansion is unique today", which closes the question.
    (tmp_path / '.git').mkdir()
    (tmp_path / 'src').mkdir()
    (tmp_path / 'src' / 'mod.py').write_text('one\ntwo\nthree\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `../sibling/mod.py:2`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    left = [v for v in result.violations if 'leaves this repository' in v.message]
    assert left, [(v.where, v.message) for v in result.violations]
    assert not any('src/mod.py' in w.message for w in result.warnings), result.warnings


# --- E2a/E2b: a rejection names the shape it wants ---------------------------
#
# Six distinct field grammars were discovered by iteration in one rite, each costing its own
# run-read-fix cycle: the Operator line, the concept-map header, the ledger row, the artifact's
# verdict line, the kit stamp. The gate parses a form and, until now, only ever said what was
# wrong with what it read. A message that names the form it accepts ends the cycle in one run.


def test_the_operator_rejection_prints_the_line_it_parses_b1(tmp_path):
    # The parenthetical is the trap: `_field` reads `- **Label:** value`, so a label carrying a
    # gloss in brackets is not the field at all, and "names no Operator" was true and unhelpful.
    spec = READY_SPEC.replace(
        '- **Verdict:** CERTIFIED',
        '- **Verdict:** CONDITIONAL-CERTIFY\n- **Operator (the named owner):** Grimaldo',
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    message = ' '.join(v.message for v in result.violations if v.check == 'B1')
    assert '- **Operator:**' in message
    assert 'parenthes' in message.lower()


def test_the_verdict_rejection_prints_the_line_it_parses_b1(tmp_path):
    spec = READY_SPEC.replace('- **Verdict:** CERTIFIED', '- **Verdict:** looks good to me')
    result = check_spec_ready(_write(tmp_path, spec))
    assert any('- **Verdict:** CERTIFIED' in v.message for v in result.violations)


def test_the_reviewer_rejection_prints_the_line_it_parses_b1(tmp_path):
    spec = READY_SPEC.replace('- **Reviewer:** review-panel (non-author)', '')
    result = check_spec_ready(_write(tmp_path, spec))
    assert any('- **Reviewer:**' in v.message for v in result.violations)


@pytest.mark.parametrize(
    ('spec', 'says'),
    [
        (
            READY_SPEC.split('## Pre-mortem certification')[0],
            (
                'no "## Pre-mortem certification" block is recorded',
                'a reviewer other than the author certifies the spec (ADR-0002)',
            ),
        ),
        *(
            (
                READY_SPEC.replace('- **Reviewer:** review-panel (non-author)\n', line),
                (
                    'the `Reviewer:` field is missing or empty',
                    '`- **Reviewer:** <name>`',
                    'a reviewer other than the author certifies the spec (ADR-0002)',
                ),
            )
            for line in ('- **Reviewer:**\n', '', '- **Reviewer (non-author):** Alice\n')
        ),
    ],
    ids=['no-block', 'empty-reviewer', 'absent-line', 'parenthesised-label'],
)
def test_neither_b1_message_reads_as_an_authorship_check(tmp_path, spec, says):
    result = check_spec_ready(_write(tmp_path, spec))
    [message] = [
        v.message for v in result.violations if v.check == 'B1' and 'Verdict' not in v.message
    ]
    for phrase in (*says, 'cannot check authorship'):
        assert phrase in message
    assert 'must be a non-author' not in message


def test_the_concept_map_rejection_prints_its_header_a5(tmp_path):
    # A header whose module column does not name both words is read as a data row, and the gate
    # then complained that the word "Module" is not a path.
    spec = READY_SPEC.replace('| Module / file it lives in |', '| Module |')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any('| Concept | Module / file |' in v.message for v in result.violations)


def test_the_fold_ledger_rejection_prints_the_row_shape_a12(tmp_path):
    (tmp_path / '.git').mkdir()
    spec = READY_SPEC + _ledger('| FM-1 | §1 | folded | yes |\n')
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    assert any(
        '| Finding | Target section | artifact:line | Confirmed |' in v.message
        for v in result.violations
    )


def test_the_artifact_rejection_prints_the_verdict_line_it_reads_b2(tmp_path):
    (tmp_path / 'premortem.md').write_text('# artifact\n\nno verdict here\n', encoding='utf-8')
    result = check_spec_ready(_write(tmp_path, _with_artifact_field('premortem.md')))
    assert any('PREMORTEM-VERDICT: CERTIFIED' in v.message for v in result.violations)


def test_the_unstamped_warning_says_what_a_stamp_must_look_like_w1(tmp_path):
    # A `v`-prefixed stamp parses as no stamp at all: the value must be a bare x.y.z.
    spec = READY_SPEC.replace(f'- **Kit:** {__version__}', f'- **Kit:** v{__version__}')
    result = check_spec_ready(_write(tmp_path, spec))
    warning = next(w for w in result.warnings if w.check == 'W1')
    assert 'bare' in warning.message and f'`- **Kit:** {__version__}`' in warning.message


# --- E5a: a build output is a copy too ---------------------------------------
#
# `seeds/stg1_instrument.csv:2` resolved by unique basename into dbt's compiled `target/run/…`
# copy and passed as a WARN. A build tree is the same class `dbt_packages/` and `vendor/` already
# occupy: a file nobody edits, uniquely matched, and always the wrong answer.


@pytest.mark.parametrize('tree', ['target', 'build', 'dist', '_build'])
def test_build_output_only_basename_match_is_refused_and_names_the_copy_a6(tmp_path, tree):
    (tmp_path / '.git').mkdir()
    generated = tmp_path / tree / 'run' / 'models'
    generated.mkdir(parents=True)
    (generated / 'instruments.sql').write_text('one\ntwo\n', encoding='utf-8')
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', 'Introduce `src/widget.py`. See `instruments.sql:2`.'
    )
    result = check_spec_ready(_write(tmp_path, spec))
    assert not result.passed
    refused = [v for v in result.violations if 'instruments.sql' in v.message]
    assert refused, [(v.where, v.message) for v in result.violations]
    assert f'{tree}/run/models/instruments.sql' in refused[0].message
    assert 'cite the source it was copied from' in refused[0].message
    assert not any('instruments.sql' in w.message for w in result.warnings), result.warnings


# --- E4a: a criterion's grep scope vs a path another section creates (W8) -----
#
# The field case: a late section's acceptance criterion was a path-scoped grep that had to print
# nothing, over a directory in which an earlier section of the same wave created a render
# fixture. The scope grew when that section landed, and satisfying the criterion destroyed working
# data. The spec stated both halves — the concept map's "to be created" row and the grep — and
# nothing joined them. A warning, because a scope over existing structure can be deliberate.

_W8_CREATED = 'docs/render/sample.html'
_W8_FIELD = "`git grep -n 'legacy.example' docs/` prints nothing once the host is retired."


def _w8_spec(criterion: str, *, creator: int = 2) -> str:
    """Eight sections; `creator` creates the render fixture and §8 carries `criterion`."""
    sections = []
    for n in range(1, 9):
        body = (
            f'Step {n} of the wave. **Acceptance criterion:** a unit test asserts step {n} holds.'
        )
        if n == 8:
            body = f'Retire the legacy host. **Acceptance criterion:** {criterion}'
        if n == creator:
            body = f'Add the render fixture `{_W8_CREATED}`. {body}'
        sections.append(f'### §{n} Step {n}\n{body}\n')
    manifest = ''.join(f'| PR0{n} | §{n} | yes |\n' for n in range(1, 9))
    return (
        f'# Spec — legacy host retirement\n\n- **Status:** ready (DoR passed)\n'
        f'- **Kit:** {__version__}\n\n## Numbered sections\n\n'
        + '\n'.join(sections)
        + '\n## Concept → module map\n\n| Concept | Module / file it lives in |\n|---|---|\n'
        f'| render fixture | `{_W8_CREATED}` (to be created) |\n\n'
        '## PR ↔ section manifest\n\n| PR | Implements section | One concern? |\n|---|---|---|\n'
        + manifest
        + '\n## Pre-mortem certification\n\n- **Reviewer:** review-panel (non-author)\n'
        '- **Verdict:** CERTIFIED\n- **Date:** 2026-06-05\n'
        '- **Failure modes considered & folded in:** none outstanding\n'
    )


def _w8(tmp_path, criterion: str, **kwargs):
    result = check_spec_ready(_write(tmp_path, _w8_spec(criterion, **kwargs)))
    assert result.passed, [(v.check, v.where, v.message) for v in result.violations]
    return [w for w in result.warnings if w.check == 'W8']


def test_the_field_case_warns_w8_and_exits_zero(tmp_path):
    from typer.testing import CliRunner

    from keel.cli import app

    spec = _write(tmp_path, _w8_spec(_W8_FIELD))
    result = check_spec_ready(spec)
    assert result.passed, [(v.check, v.message) for v in result.violations]
    w8 = [w for w in result.warnings if w.check == 'W8']
    assert len(w8) == 1, result.warnings
    # Names the criterion's section, the scope, the path and the section that creates it.
    for needle in ('§8', '`docs/`', f'`{_W8_CREATED}`', '§2'):
        assert needle in w8[0].message, (needle, w8[0].message)
    run = CliRunner().invoke(app, ['check-ready', str(spec)])
    assert run.exit_code == 0, run.output
    assert _W8_CREATED in run.output


@pytest.mark.parametrize(
    'criterion',
    [
        _W8_FIELD,
        '`grep -rn legacy.example docs` prints nothing once the host is retired.',
        '`rg -n -e legacy.example docs/render/` prints nothing once the host is retired.',
        "`rg --glob '*.html' legacy.example docs/` prints nothing once the host is retired.",
        f'`! grep -q legacy.example {_W8_CREATED}` holds once the host is retired.',
        '`grep -rn legacy.example ./docs/ | wc -l` prints 0 once the host is retired.',
        '`git grep -n legacy.example -- docs/*.html` prints nothing once the host is retired.',
        '`grep -rn legacy.example .` prints nothing once the host is retired, repo wide.',
        # The "prints nothing" idiom: the grep sits inside a command substitution.
        '`test -z "$(grep -rn legacy.example docs/)"` holds once the host is retired.',
        '`[ -z "$(git grep -n legacy.example -- docs/)" ]` holds once the host is retired.',
        # A `)` inside the quoted pattern does not close the substitution.
        '`test -z "$(grep -rn \'f(x)\' docs/)"` holds once the host is retired.',
        # Each substitution is its own command.
        '`test -z "$(grep -rn a src/)" && test -z "$(rg legacy.example docs/)"` holds.',
    ],
)
def test_every_grep_form_over_the_created_path_warns_w8(tmp_path, criterion):
    assert len(_w8(tmp_path, criterion)) == 1


@pytest.mark.parametrize(
    'criterion',
    [
        # A scope with no overlap, including a prefix that stops inside a path segment.
        '`git grep -n legacy.example src/` prints nothing once the host is retired.',
        '`grep -rn legacy.example docs/rend` prints nothing once the host is retired.',
        # The pattern names the path; the scope is elsewhere.
        f"`grep -rn '{_W8_CREATED}' src/` prints nothing once the host is retired.",
        # No path argument at all: not a path-scoped criterion.
        '`git grep -n docs/render` prints nothing once the host is retired, as checked.',
        # A substituted grep whose scope misses, and one whose `)` sits inside its quoted pattern.
        '`test -z "$(grep -rn legacy.example src/)"` holds once the host is retired.',
        '`test -z "$(grep -rn \'docs/(old)\' src/)"` holds once the host is retired.',
        # A criterion with no command.
        'a reviewer confirms the legacy host appears nowhere in the published pages.',
    ],
)
def test_a_grep_scope_that_misses_the_created_path_is_silent_w8(tmp_path, criterion):
    assert _w8(tmp_path, criterion) == []


def test_a_grep_in_the_section_that_creates_the_path_is_silent_w8(tmp_path):
    assert _w8(tmp_path, _W8_FIELD, creator=8) == []


def test_w8_candidates_are_the_path_scoped_grep_criteria(tmp_path):
    def probe(criterion: str):
        result = check_spec_ready(_write(tmp_path, _w8_spec(criterion)))
        return next((p.candidates, p.fired) for p in result.probes if p.check == 'W8')

    assert probe(_W8_FIELD) == (1, 1)
    assert probe('`git grep -n legacy.example src/` prints nothing, as checked here.') == (1, 0)
    assert probe('a reviewer confirms the legacy host appears nowhere in the pages.') == (0, 0)
    # `2>/dev/null` lexes as `2` then `>`: a file descriptor, not a path argument.
    assert probe('`git grep -n legacy.example 2>/dev/null` prints nothing here.') == (0, 0)


# E5b (KEEL-B20): an `Anchor waivers` table exempts the anchors it lists from A6, matched by their
# exact `path:line` text. A row names a reason or fails; a spec with no block is unchanged.
_WAIVED = '`missing/mod.py:9`'
_WAIVER_REASON = 'the module lives in a sibling repository this gate cannot read'


def _waivers(*rows: str, level: str = '##') -> str:
    return f'{level} Anchor waivers\n\n| Anchor | Reason |\n|---|---|\n' + '\n'.join(rows) + '\n\n'


def _waiver_spec(tmp_path, cite: str, block: str):
    (tmp_path / '.git').mkdir(exist_ok=True)
    spec = READY_SPEC.replace(
        'Introduce `src/widget.py`.', f'Introduce `src/widget.py`. See {cite}.'
    ).replace('## PR ↔ section manifest', block + '## PR ↔ section manifest')
    return _write(tmp_path, spec)


def _a6(result):
    return [(v.where, v.message) for v in result.violations if v.check == 'A6']


def test_a_listed_anchor_with_a_reason_is_silent_a6(tmp_path):
    spec = _waiver_spec(tmp_path, _WAIVED, _waivers(f'| {_WAIVED} | {_WAIVER_REASON} |'))
    result = check_spec_ready(spec)
    assert result.passed, _a6(result) or result.violations


def test_an_unlisted_anchor_still_fails_beside_a_waiver_a6(tmp_path):
    # Exact `path:line` text: a waiver for line 9 says nothing about line 10 of the same file.
    spec = _waiver_spec(
        tmp_path,
        f'{_WAIVED} and `missing/mod.py:10`',
        _waivers(f'| {_WAIVED} | {_WAIVER_REASON} |'),
    )
    result = check_spec_ready(spec)
    assert [where for where, _ in _a6(result)] == ['missing/mod.py:10']


def test_a_waiver_row_without_a_reason_fails_a6(tmp_path):
    # A waiver with no reason is not a waiver: the row fails, and the anchor is not exempted.
    spec = _waiver_spec(tmp_path, _WAIVED, _waivers(f'| {_WAIVED} |  |'))
    result = check_spec_ready(spec)
    assert not result.passed
    messages = [message for _, message in _a6(result)]
    assert any('waiver names no reason' in m and 'missing/mod.py:9' in m for m in messages), (
        messages
    )
    assert 'missing/mod.py:9' in [where for where, _ in _a6(result)]


def test_the_waiver_table_is_not_scanned_as_anchors_a6_a11(tmp_path):
    # The block is the waiver's record, not prose: a reason may cite where the referent went, and
    # neither A6 nor A11 reads the block's cells (as `_mask_fold_ledger` does for A12's rows).
    reason = 'the §1 move puts it at `missing/new.py:4`, body `missing/new.py:4-6`'
    spec = _waiver_spec(tmp_path, _WAIVED, _waivers(f'| {_WAIVED} | {reason} |'))
    result = check_spec_ready(spec)
    assert result.passed, [(v.check, v.where, v.message) for v in result.violations]


def test_a_waiver_row_is_an_a6_candidate(tmp_path):
    # A check never fires without a counted candidate, so a row counts even when its anchor cell
    # is written unbackticked and no prose anchor exists.
    spec = _waiver_spec(tmp_path, 'the module', _waivers('| missing/mod.py:9 |  |'))
    probe = next(p for p in check_spec_ready(spec).probes if p.check == 'A6')
    assert (probe.candidates, probe.fired) == (1, 1)


def test_a_waiver_added_inside_an_amendment_warns_w7_not_w5(tmp_path):
    # Owner 2026-09-19: a certified body does not change. The waiver goes in `### Anchor waivers`
    # under `## Amendment`, so B2 reads the moved hash as an addition (W7), not a revision (W5).
    (tmp_path / '.git').mkdir()
    certified = READY_SPEC.replace(
        'Introduce `src/widget.py`.', f'Introduce `src/widget.py`. See {_WAIVED}.'
    ).replace(
        '- **Date:** 2026-06-05',
        '- **Certification artifact:** `spec.premortem.md`\n- **Date:** 2026-06-05',
    )
    spec = _write(tmp_path, certified)
    (tmp_path / 'spec.premortem.md').write_text(
        f'PREMORTEM-VERDICT: CERTIFIED\nSpec-hash: {spec_hash(spec)}\n', encoding='utf-8'
    )
    amendment = '\n## Amendment\n\n' + _waivers(f'| {_WAIVED} | {_WAIVER_REASON} |', level='###')
    spec.write_text(certified + amendment, encoding='utf-8')
    result = check_spec_ready(spec)
    assert result.passed, [(v.check, v.where, v.message) for v in result.violations]
    warned = {w.check for w in result.warnings}
    assert 'W7' in warned and 'W5' not in warned, result.warnings


def test_the_templates_waiver_block_is_the_one_the_gate_reads_a6(tmp_path):
    # CONTRIBUTING 2a: a parser tested only on synthetic fixtures can doze on the shipped template.
    # The scaffold's own block, given one row, must exempt that anchor and fire nothing else.
    template = (templates_root() / 'spec-template.md').read_text(encoding='utf-8')
    found = re.search(r'^## Anchor waivers\n.*?(?=^## )', template, re.MULTILINE | re.DOTALL)
    assert found is not None, 'spec-template.md documents no `## Anchor waivers` block'
    block = found.group(0).rstrip('\n') + f'\n| {_WAIVED} | {_WAIVER_REASON} |\n\n'
    result = check_spec_ready(_waiver_spec(tmp_path, _WAIVED, block))
    assert result.passed, [(v.check, v.where, v.message) for v in result.violations]


# --- Q5a (KEEL-B15): condition rows under a CONDITIONAL-CERTIFY (W9) -----------------------------
#
# The field miss: an operator-accepted CONDITIONAL-CERTIFY named a condition that gated §15, the
# condition was still open when work reached §15, and the gate printed only B1's generic
# conditional WARN, so nothing said which work the open condition held back. A `### Conditions`
# table under the certification records each condition with the section or commit it gates and
# its status; W9 quotes every row that is not met or waived. A warning: the verdict is already
# operator-accepted, and the table is new structure, so a spec without it is checked as before.

_W9_HEADER = '| Gates | Condition | Status | Evidence |\n|---|---|---|---|\n'
_W9_OPEN = '| §15 | the fixture is regenerated from the frozen sample | open |  |'
_W9_MET = '| §1 | the widget id is stable across runs | met | `make()` test pinned in PR01 |'


def _w9_text(rows: list[str] | None, *, verdict: str = 'CONDITIONAL-CERTIFY') -> str:
    """READY_SPEC with §2 renumbered §15, `verdict` (an Operator when conditional), a named
    artifact and, when `rows` is not None, a `### Conditions` table holding them."""
    cert = f'- **Verdict:** {verdict}\n'
    if verdict == 'CONDITIONAL-CERTIFY':
        cert += '- **Operator:** the release owner\n'
    cert += '- **Certification artifact:** `spec.premortem.md`'
    text = (
        READY_SPEC.replace('### §2 Wire', '### §15 Wire')
        .replace('| PR02 | §2 | yes |', '| PR02 | §15 | yes |')
        .replace('- **Verdict:** CERTIFIED', cert)
    )
    if rows is not None:
        text += '\n### Conditions\n\n' + _W9_HEADER + ''.join(f'{row}\n' for row in rows)
    return text


def _w9_write(tmp_path, text: str, *, verdict: str = 'CONDITIONAL-CERTIFY'):
    """Write the spec and its saved pass (verdict agreeing, hash current), so B2 stays silent."""
    (tmp_path / '.git').mkdir(exist_ok=True)
    spec = _write(tmp_path, text)
    (tmp_path / 'spec.premortem.md').write_text(
        f'PREMORTEM-VERDICT: {verdict}\nSpec-hash: {spec_hash(spec)}\n', encoding='utf-8'
    )
    return spec


def _w9_result(tmp_path, rows: list[str] | None, *, verdict: str = 'CONDITIONAL-CERTIFY'):
    result = check_spec_ready(_w9_write(tmp_path, _w9_text(rows, verdict=verdict), verdict=verdict))
    assert result.passed, [(v.check, v.where, v.message) for v in result.violations]
    return result


def _w9_probe(result) -> tuple[int, int]:
    return next((p.candidates, p.fired) for p in result.probes if p.check == 'W9')


def test_an_open_condition_gating_a_later_section_is_quoted_w9_and_exits_zero(tmp_path):
    from typer.testing import CliRunner

    from keel.cli import app

    spec = _w9_write(tmp_path, _w9_text([_W9_MET, _W9_OPEN]))
    result = check_spec_ready(spec)
    assert result.passed, [(v.check, v.message) for v in result.violations]
    w9 = [w.message for w in result.warnings if w.check == 'W9']
    assert len(w9) == 1, result.warnings
    assert w9[0].startswith('WARN: ') and w9[0].endswith(_W9_OPEN), w9[0]
    assert _w9_probe(result) == (2, 1)
    run = CliRunner().invoke(app, ['check-ready', str(spec)])
    assert run.exit_code == 0, run.output
    assert _W9_OPEN in run.output


def test_every_condition_met_or_waived_leaves_only_the_b1_warn(tmp_path):
    waived = '| abc1234 | the sample data is refreshed | waived | the operator accepts the gap |'
    result = _w9_result(tmp_path, [_W9_MET, waived])
    assert [w.check for w in result.warnings] == ['B1'], result.warnings
    assert _w9_probe(result) == (2, 0)


def test_each_open_condition_gives_its_own_warn_w9(tmp_path):
    second = '| §1 | the CLI help names the widget command | open | |'
    result = _w9_result(tmp_path, [_W9_OPEN, _W9_MET, second])
    w9 = [w.message for w in result.warnings if w.check == 'W9']
    assert len(w9) == 2 and w9[0].endswith(_W9_OPEN) and w9[1].endswith(second), w9


@pytest.mark.parametrize(
    'status',
    ['met', '**met**', '`met`', 'Met — 2026-10-01', 'waived', 'Waived: the operator accepts it'],
)
def test_a_met_or_waived_status_is_discharged_w9(tmp_path, status):
    row = f'| §15 | the fixture is regenerated from the frozen sample | {status} | PR02 |'
    result = _w9_result(tmp_path, [row])
    assert not [w for w in result.warnings if w.check == 'W9'], result.warnings


@pytest.mark.parametrize('status', ['open', '', 'done', 'not met', 'metadata pending', 'pending'])
def test_any_other_status_warns_w9(tmp_path, status):
    row = f'| §15 | the fixture is regenerated from the frozen sample | {status} |  |'
    result = _w9_result(tmp_path, [row])
    w9 = [w.message for w in result.warnings if w.check == 'W9']
    assert len(w9) == 1 and w9[0].endswith(row), w9


def test_a_row_that_stops_before_the_status_column_warns_w9(tmp_path):
    row = '| §15 | the fixture is regenerated from the frozen sample |'
    result = _w9_result(tmp_path, [row])
    w9 = [w.message for w in result.warnings if w.check == 'W9']
    assert len(w9) == 1 and w9[0].endswith(row), w9


def test_a_certified_spec_with_a_conditions_table_is_silent_w9(tmp_path):
    result = _w9_result(tmp_path, [_W9_OPEN], verdict='CERTIFIED')
    assert result.warnings == (), result.warnings
    assert _w9_probe(result) == (0, 0)


def test_a_conditional_certify_without_the_table_is_unchanged_w9(tmp_path):
    result = _w9_result(tmp_path, None)
    assert [w.check for w in result.warnings] == ['B1'], result.warnings
    assert _w9_probe(result) == (0, 0)


def test_structure_only_does_not_read_the_conditions_w9(tmp_path):
    spec = _w9_write(tmp_path, _w9_text([_W9_OPEN]))
    result = check_spec_ready(spec, structure_only=True)
    assert not [w for w in result.warnings if w.check == 'W9'], result.warnings
    assert _w9_probe(result) == (0, 0)


def test_the_templates_conditions_block_is_the_one_the_gate_reads_w9(tmp_path):
    # CONTRIBUTING 2a: the scaffold's own block, given one open row, must fire W9 and nothing new.
    # The fold ledger stays the first table of the certification, so the block follows it.
    template = (templates_root() / 'spec-template.md').read_text(encoding='utf-8')
    cert = template.split('## Pre-mortem certification', 1)[1]
    assert cert.index('### Fold ledger') < cert.index('### Conditions'), 'Conditions precede ledger'
    first_table = next(line for line in cert.splitlines() if line.startswith('|'))
    assert first_table.startswith('| Finding |'), first_table
    found = re.search(r'^### Conditions\n.*?(?=^### )', cert, re.MULTILINE | re.DOTALL)
    assert found is not None, 'spec-template.md documents no `### Conditions` block'
    block = found.group(0).rstrip('\n') + f'\n{_W9_OPEN}\n'
    assert _W9_HEADER in block, (
        'the template table is not `| Gates | Condition | Status | Evidence |`'
    )
    result = check_spec_ready(_w9_write(tmp_path, _w9_text(None) + '\n' + block))
    assert result.passed, [(v.check, v.where, v.message) for v in result.violations]
    assert [w.check for w in result.warnings] == ['B1', 'W9'], result.warnings
    assert result.warnings[1].message.endswith(_W9_OPEN)


# --- Q5b (KEEL-B15): the recorded Base commit is still in HEAD's history (W10) -------------------
#
# A certification records what the pass reviewed, and a rebase, a reset or a force-push can move
# the branch away from it: the spec still reads certified while the history the reviewer saw is
# gone. The full template records the reviewed commit as `- **Base:**`, and W10 asks git whether
# that commit is still an ancestor of HEAD. It is the gate's only subprocess call, so it fails
# open: no repository, no git, a git that cannot answer, or a placeholder value is silence. These
# controls need a real repository, which the adversarial corpus does not stage, so they live here
# and the corpus records W10 as a named exception.

_UNKNOWN_SHA = '0123456789abcdef0123456789abcdef01234567'


def _git(repo, *args: str) -> str:
    identity = ('-c', 'user.email=t@example.invalid', '-c', 'user.name=test')
    return subprocess.run(
        ['git', '-C', str(repo), *identity, *args],
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        check=True,
    ).stdout.strip()


def _commit(repo, message: str) -> str:
    _git(repo, 'commit', '-q', '--allow-empty', '-m', message)
    return _git(repo, 'rev-parse', 'HEAD')


def _two_commit_repo(repo) -> tuple[str, str]:
    """A real repository with two commits; (first, second), HEAD at the second."""
    _git(repo, 'init', '-q')
    return _commit(repo, 'one'), _commit(repo, 'two')


def _rewritten_repo(repo) -> str:
    """A repository whose second commit a reset and a new commit left out of HEAD's history."""
    first, second = _two_commit_repo(repo)
    _git(repo, 'reset', '-q', '--hard', first)
    _commit(repo, 'three, after the reset')
    return second


def _w10_spec(directory, base: str | None):
    """READY_SPEC, with `- **Base:** <base>` under its Verdict when `base` is not None."""
    cert = '- **Verdict:** CERTIFIED' + ('' if base is None else f'\n- **Base:** {base}')
    return _write(directory, READY_SPEC.replace('- **Verdict:** CERTIFIED', cert))


def _w10(result) -> list[str]:
    return [w.message for w in result.warnings if w.check == 'W10']


def _w10_probe(result) -> tuple[int, int]:
    return next((p.candidates, p.fired) for p in result.probes if p.check == 'W10')


def test_a_base_that_is_an_ancestor_of_head_is_silent_w10(tmp_path):
    first, _ = _two_commit_repo(tmp_path)
    result = check_spec_ready(_w10_spec(tmp_path, first))
    assert result.passed, [(v.check, v.message) for v in result.violations]
    assert _w10(result) == [], result.warnings
    assert _w10_probe(result) == (1, 0)


def test_a_base_left_behind_by_a_reset_warns_w10_and_exits_zero(tmp_path):
    from typer.testing import CliRunner

    from keel.cli import app

    orphaned = _rewritten_repo(tmp_path)
    spec = _w10_spec(tmp_path, orphaned)
    result = check_spec_ready(spec)
    assert result.passed, [(v.check, v.message) for v in result.violations]
    w10 = _w10(result)
    assert len(w10) == 1, result.warnings
    assert w10[0].startswith('WARN: ') and orphaned in w10[0], w10[0]
    assert 'not an ancestor of HEAD' in w10[0], w10[0]
    assert _w10_probe(result) == (1, 1)
    run = CliRunner().invoke(app, ['check-ready', str(spec)])
    assert run.exit_code == 0, run.output
    assert orphaned in run.output


def test_a_base_that_does_not_resolve_warns_w10(tmp_path):
    _two_commit_repo(tmp_path)
    result = check_spec_ready(_w10_spec(tmp_path, _UNKNOWN_SHA))
    assert result.passed, [(v.check, v.message) for v in result.violations]
    w10 = _w10(result)
    assert len(w10) == 1 and _UNKNOWN_SHA in w10[0], result.warnings
    assert 'does not resolve' in w10[0], w10[0]


@pytest.mark.parametrize('form', ['`{sha}`', '{sha} (main when the pass ran)', '{short}'])
def test_the_base_is_read_from_its_leading_token_w10(tmp_path, form):
    # The path-valued field rule (`_first_path_token`): a backticked value, trailing prose and an
    # abbreviated SHA all name the commit.
    orphaned = _rewritten_repo(tmp_path)
    value = form.format(sha=orphaned, short=orphaned[:10])
    w10 = _w10(check_spec_ready(_w10_spec(tmp_path, value)))
    assert len(w10) == 1 and orphaned[:10] in w10[0], w10


def test_a_spec_outside_any_repository_is_silent_w10(tmp_path):
    result = check_spec_ready(_w10_spec(tmp_path, _UNKNOWN_SHA))
    assert _w10(result) == [], result.warnings
    assert _w10_probe(result) == (0, 0)


def test_no_base_field_is_silent_w10(tmp_path):
    _two_commit_repo(tmp_path)
    result = check_spec_ready(_w10_spec(tmp_path, None))
    assert _w10(result) == [], result.warnings
    assert _w10_probe(result) == (0, 0)


@pytest.mark.parametrize('value', ['', 'main', 'v0.20.0', 'abc12', 'the reviewed tree'])
def test_a_base_that_is_not_a_commit_sha_is_not_read_w10(tmp_path, value):
    # Only a hex object name is a candidate: a ref name moves on its own, and a value that cannot
    # start with `-` cannot reach git as an option.
    _two_commit_repo(tmp_path)
    result = check_spec_ready(_w10_spec(tmp_path, value))
    assert _w10(result) == [], result.warnings
    assert _w10_probe(result) == (0, 0)


def test_the_templates_base_placeholder_is_silent_w10(tmp_path):
    template = (templates_root() / 'spec-template.md').read_text(encoding='utf-8')
    cert = template.split('## Pre-mortem certification', 1)[1]
    line = next((ln for ln in cert.splitlines() if ln.startswith('- **Base:**')), None)
    assert line is not None, 'spec-template.md records no `- **Base:**` in its certification'
    _two_commit_repo(tmp_path)
    spec = _write(
        tmp_path,
        READY_SPEC.replace('- **Verdict:** CERTIFIED', f'- **Verdict:** CERTIFIED\n{line}'),
    )
    result = check_spec_ready(spec)
    assert _w10(result) == [], result.warnings
    assert _w10_probe(result) == (0, 0)


def test_structure_only_does_not_read_the_base_w10(tmp_path):
    orphaned = _rewritten_repo(tmp_path)
    result = check_spec_ready(_w10_spec(tmp_path, orphaned), structure_only=True)
    assert _w10(result) == [], result.warnings
    assert _w10_probe(result) == (0, 0)


def test_a_git_directory_git_cannot_read_is_silent_w10(tmp_path):
    # The suite's own convention: an empty `.git` marks a repository root for path resolution
    # without being a repository. git refuses it (exit 128), and that is a fault, not a finding.
    (tmp_path / '.git').mkdir()
    result = check_spec_ready(_w10_spec(tmp_path, _UNKNOWN_SHA))
    assert _w10(result) == [], result.warnings


@pytest.mark.parametrize(
    'fault',
    [FileNotFoundError('git'), PermissionError('git'), subprocess.TimeoutExpired('git', 5)],
)
def test_a_git_that_cannot_run_is_silent_w10(tmp_path, monkeypatch, fault):
    orphaned = _rewritten_repo(tmp_path)

    def broken(*args, **kwargs):
        raise fault

    monkeypatch.setattr('keel.check_ready.subprocess.run', broken)
    result = check_spec_ready(_w10_spec(tmp_path, orphaned))
    assert _w10(result) == [], result.warnings


# --- SW51a: a `../` sibling cited from a linked worktree (W12) -----------------------------------
#
# Paths resolve against the spec's git root. In a linked worktree under the main checkout (an
# agent's `.claude/worktrees/NAME`), a `../sib/...` citation lands inside the main checkout rather
# than beside it, and failed A5, A6, A11 or A12 although the sibling was on disk. A `../` path that
# fails from a linked worktree's toplevel is now retried from the main worktree, which is read from
# the `.git` file's `gitdir:` and that directory's `commondir` (no subprocess), and W12 names the
# base it used. These controls need a repository with a linked worktree, which the adversarial
# corpus does not stage, so they live here and the corpus records W12 as a named exception.

_W12_SIBLING = '../sib/src/mod.py'
_W12_LEDGER = (
    '\n### Fold ledger\n\n'
    '| Finding | Target section | artifact:line | Confirmed |\n'
    '|---|---|---|---|\n'
    '| FM-1 | §1 | `{sibling}:2` `def sibling_function():` | yes |\n'
)


def _w12_sibling(root) -> None:
    """The sibling checkout beside the main one: `root/sib/src/mod.py`."""
    module = root / 'sib' / 'src' / 'mod.py'
    module.parent.mkdir(parents=True)
    module.write_text(
        '"""A sibling, checked out beside the main checkout."""\n'
        'def sibling_function():  # the cited line\n'
        '    return (\n'
        '        1\n'
        '    )\n',
        encoding='utf-8',
    )


def _w12_worktree(tmp_path):
    """(main, worktree): `root/main`, its linked worktree `.claude/worktrees/wt`, and `root/sib`."""
    root = tmp_path / 'root'
    _w12_sibling(root)
    main = root / 'main'
    main.mkdir()
    _git(main, 'init', '-q')
    _commit(main, 'one')
    worktree = main / '.claude' / 'worktrees' / 'wt'
    _git(main, 'worktree', 'add', '-q', '-b', 'wt', str(worktree))
    return main, worktree


def _w12_spec(toplevel, sibling: str = _W12_SIBLING, snippet: str = 'def sibling_function():'):
    """READY_SPEC citing `sibling` four ways: a concept row, an anchor, a range, a ledger row."""
    text = (
        READY_SPEC.replace(
            'Introduce `src/widget.py`.',
            f'Introduce `src/widget.py`, calling `{sibling}:2` `{snippet}`, whose body is '
            f'`{sibling}:3-5`.',
        )
        .replace(
            '| widget | `src/widget.py` (to be created) |',
            f'| widget | `src/widget.py` (to be created) |\n| sibling | `{sibling}` |',
        )
        .replace('none outstanding\n', 'none outstanding\n' + _W12_LEDGER.format(sibling=sibling))
    )
    docs = toplevel / 'docs'
    docs.mkdir(exist_ok=True)
    return _write(docs, text)


def _w12(result) -> list[str]:
    return [w.message for w in result.warnings if w.check == 'W12']


def _w12_probe(result) -> tuple[int, int]:
    return next((p.candidates, p.fired) for p in result.probes if p.check == 'W12')


def test_a_sibling_cited_from_a_linked_worktree_resolves_from_the_main_worktree_w12(tmp_path):
    from typer.testing import CliRunner

    from keel.cli import app

    main, worktree = _w12_worktree(tmp_path)
    spec = _w12_spec(worktree)
    result = check_spec_ready(spec)
    assert result.passed, [(v.check, v.where, v.message) for v in result.violations]
    w12 = _w12(result)
    # The concept row (A5), the anchor (A6), the range (A11) and the ledger row (A12).
    assert len(w12) == 4, result.warnings
    for message in w12:
        assert message.startswith('WARN: ') and _W12_SIBLING in message, message
        # It names the base it used, the main worktree, and the toplevel that failed.
        assert f'main worktree {main.resolve()} ' in message, message
        assert str(worktree.resolve()) in message, message
    assert _w12_probe(result) == (4, 4)
    run = CliRunner().invoke(app, ['check-ready', str(spec)])
    assert run.exit_code == 0, run.output
    assert str(main.resolve()) in run.output


def test_the_main_checkout_resolves_the_sibling_without_w12(tmp_path):
    main, _worktree = _w12_worktree(tmp_path)
    result = check_spec_ready(_w12_spec(main))
    assert result.passed, [(v.check, v.where, v.message) for v in result.violations]
    assert _w12(result) == [], result.warnings
    assert _w12_probe(result) == (0, 0)


def test_a_snippet_is_still_verified_against_the_main_worktrees_sibling_w12(tmp_path):
    _main, worktree = _w12_worktree(tmp_path)
    result = check_spec_ready(_w12_spec(worktree, snippet='def other():'))
    a6 = [v for v in result.violations if v.check == 'A6']
    assert [v.where for v in a6] == [f'{_W12_SIBLING}:2'], result.violations


def test_a_sibling_missing_beside_the_main_worktree_still_fails_w12(tmp_path):
    _main, worktree = _w12_worktree(tmp_path)
    missing = '../nowhere/src/mod.py'
    result = check_spec_ready(_w12_spec(worktree, sibling=missing))
    assert {v.check for v in result.violations} == {'A5', 'A6', 'A11', 'A12'}, result.violations
    assert _w12(result) == [], result.warnings
    # Each of the four was a candidate: a `../` path that failed from a linked worktree.
    assert _w12_probe(result) == (4, 0)


def test_relative_gitdir_and_commondir_resolve_against_their_files_w12(tmp_path):
    # git writes `commondir` as `../..`, and `worktree.useRelativePaths` makes `gitdir:` relative
    # too: each resolves against the directory of the file that holds it. Built by hand, no git.
    root = tmp_path / 'root'
    _w12_sibling(root)
    main = root / 'main'
    admin = main / '.git' / 'worktrees' / 'wt'
    admin.mkdir(parents=True)
    (admin / 'commondir').write_text('../..\n', encoding='utf-8')
    worktree = main / '.claude' / 'worktrees' / 'wt'
    worktree.mkdir(parents=True)
    (worktree / '.git').write_text('gitdir: ../../../.git/worktrees/wt\n', encoding='utf-8')
    result = check_spec_ready(_w12_spec(worktree))
    assert result.passed, [(v.check, v.where, v.message) for v in result.violations]
    w12 = _w12(result)
    assert len(w12) == 4 and all(f'main worktree {main.resolve()} ' in m for m in w12), w12


@pytest.mark.parametrize('kind', ['submodule', 'unreadable'])
def test_a_git_file_that_is_not_a_linked_worktree_behaves_as_before_w12(tmp_path, kind):
    # A submodule's `.git` is a file too, but its gitdir holds no `commondir`; a gitdir that does
    # not exist is unreadable. Neither is a linked worktree, so a `../` miss fails as it always has.
    root = tmp_path / 'root'
    _w12_sibling(root)
    superproject = root / 'super'
    gitdir = superproject / '.git' / 'modules' / 'sub'
    if kind == 'submodule':
        gitdir.mkdir(parents=True)
    checkout = superproject / 'mods' / 'sub'
    checkout.mkdir(parents=True)
    (checkout / '.git').write_text('gitdir: ../../.git/modules/sub\n', encoding='utf-8')
    result = check_spec_ready(_w12_spec(checkout))
    assert [v for v in result.violations if v.check == 'A6'], result.violations
    assert _w12(result) == [], result.warnings
    assert _w12_probe(result) == (0, 0)


def test_a9_keeps_resolving_against_the_toplevel_from_a_linked_worktree_w12(tmp_path):
    # W12 reaches A5 and the anchor resolution A6, A11 and A12 share; A9's `**Reuse:**` and
    # `**Model-on:**` references are out of its scope and keep toplevel resolution.
    _main, worktree = _w12_worktree(tmp_path)
    docs = worktree / 'docs'
    docs.mkdir()
    spec = _write(
        docs,
        READY_SPEC.replace(
            'Introduce `src/widget.py`.',
            f'Introduce `src/widget.py`.\n- **Reuse:** `{_W12_SIBLING}::sibling_function`',
        ),
    )
    result = check_spec_ready(spec)
    assert [v.check for v in result.violations] == ['A9'], result.violations
    assert _w12(result) == [], result.warnings


# --- KEEL-B14: the pass's `Unverified-offline: N` count on a CERTIFIED verdict (W11) -------------
#
# The directive has asked for an `Unverified-offline: <N>` count on the line before the verdict
# since ADR-0014, and nothing read it: a claim that needed execution the reviewer could not run
# rode to certification looking the same as a traced one. The count cannot tell a claim that
# needs a live environment from one a read-only agent could still trace, so W11 warns rather than
# fails; the Definition-of-Ready sheet holds the distinction for the reviewer.


def _w11_spec(tmp_path, count_line: str | None, *, verdict: str = 'CERTIFIED'):
    """A spec whose saved pass records `verdict` (hash current) and, when given, `count_line`."""
    if verdict == 'CONDITIONAL-CERTIFY':
        text = _operator_close_spec('premortem.md')
    else:
        text = _with_artifact_field('premortem.md')
    spec = _write(tmp_path, text)
    verdict_line = f'PREMORTEM-VERDICT: {verdict}'
    if count_line is not None:
        verdict_line = f'{count_line}\n{verdict_line}'
    (tmp_path / 'premortem.md').write_text(
        _artifact_text(verdict_line, spec_hash(spec)), encoding='utf-8'
    )
    return spec


def _w11(result) -> list[str]:
    return [w.message for w in result.warnings if w.check == 'W11']


def _w11_probe(result) -> tuple[int, int]:
    return next((p.candidates, p.fired) for p in result.probes if p.check == 'W11')


def test_a_certified_pass_with_unverified_claims_warns_w11_and_exits_zero(tmp_path):
    from typer.testing import CliRunner

    from keel.cli import app

    spec = _w11_spec(tmp_path, 'Unverified-offline: 3')
    result = check_spec_ready(spec)
    assert result.passed, [(v.check, v.message) for v in result.violations]
    assert len(_w11(result)) == 1, result.warnings
    assert _w11(result)[0].startswith('WARN: ') and ' 3 ' in _w11(result)[0], _w11(result)
    assert _w11_probe(result) == (1, 1)
    assert CliRunner().invoke(app, ['check-ready', str(spec)]).exit_code == 0


def test_a_zero_count_is_a_candidate_and_silent_w11(tmp_path):
    result = check_spec_ready(_w11_spec(tmp_path, 'Unverified-offline: 0'))
    assert _w11(result) == [], result.warnings
    assert result.warnings == ()
    assert _w11_probe(result) == (1, 0)


@pytest.mark.parametrize(
    'line',
    [
        '**Unverified-offline: 5** — post-parametrize collection counts not run',
        '- **Unverified-offline:** 6',
        'Unverified-offline: 2 (the autofixer simulation and one AST enumeration)',
        '  Unverified-offline: 4  # the generator was not executed',
    ],
)
def test_the_count_is_read_in_the_forms_passes_write_w11(tmp_path, line):
    count = re.search(r'\d+', line).group(0)  # type: ignore[union-attr]
    result = check_spec_ready(_w11_spec(tmp_path, line))
    assert len(_w11(result)) == 1, result.warnings
    assert f' {count} ' in _w11(result)[0], _w11(result)


@pytest.mark.parametrize(
    'line',
    [
        'an `Unverified-offline: <N>` count, as the directive asks',
        'Unverified-offline: <N>',
        'The claims tagged unverified-offline: none of them changed the fold.',
    ],
)
def test_a_line_with_no_count_is_not_a_candidate_w11(tmp_path, line):
    result = check_spec_ready(_w11_spec(tmp_path, line))
    assert _w11(result) == [], result.warnings
    assert _w11_probe(result) == (0, 0)


def test_the_last_count_in_the_artifact_is_the_one_read_w11(tmp_path):
    # Like the verdict: a quoted earlier round above the pass's own line is not its count.
    result = check_spec_ready(
        _w11_spec(tmp_path, 'Unverified-offline: 4\n\nRe-run after tracing.\nUnverified-offline: 0')
    )
    assert _w11(result) == [], result.warnings
    assert _w11_probe(result) == (1, 0)


def test_no_count_line_is_silent_and_uncounted_w11(tmp_path):
    result = check_spec_ready(_w11_spec(tmp_path, None))
    assert _w11(result) == [], result.warnings
    assert _w11_probe(result) == (0, 0)


def test_a_conditional_certify_is_not_read_w11(tmp_path):
    # The backlog row names the CERTIFIED verdict: a CONDITIONAL-CERTIFY already warns (B1) and
    # carries its open conditions in W9.
    result = check_spec_ready(
        _w11_spec(tmp_path, 'Unverified-offline: 2', verdict='CONDITIONAL-CERTIFY')
    )
    assert result.passed, [(v.check, v.message) for v in result.violations]
    assert _w11(result) == [], result.warnings
    assert _w11_probe(result) == (0, 0)


def test_no_artifact_named_is_silent_w11(tmp_path):
    result = check_spec_ready(_write(tmp_path, READY_SPEC))
    assert _w11(result) == [], result.warnings
    assert _w11_probe(result) == (0, 0)


def test_structure_only_does_not_read_the_count_w11(tmp_path):
    result = check_spec_ready(_w11_spec(tmp_path, 'Unverified-offline: 3'), structure_only=True)
    assert _w11(result) == [], result.warnings
    assert _w11_probe(result) == (0, 0)


# --- SW57a: an owner act on an agent step of a `## Close-out acts` table (W13) -------------------
#
# Series certified acts their executing session could not run: a release whose acceptance needed
# the owner's checkouts moved surfaced only at release time, and a DoR caught one only because a
# reviewer read for it. A `## Close-out acts` table after the manifest names each closing act, who
# runs it (`agent` or `owner`) and at which step (a manifest PR or `operator`, the final operator
# step); W13 warns on each owner act placed on a PR's step, which an agent's session runs. It reads
# text only and runs under `--structure-only` too, and a spec without the table owes nothing.

_W13_HEADER = '| Act | Execution | Step | Precondition |\n|---|---|---|---|\n'
_W13_AGENT = '| open the release PR | agent | PR02 | none |'
_W13_OWNER_ON_PR = '| push the tag v1.2.0 | owner | PR02 | the owner merged PR02 |'
_W13_OWNER_ON_OPERATOR = '| push the tag v1.2.0 | owner | operator | the owner merged PR02 |'


def _w13_text(rows: list[str] | None) -> str:
    """READY_SPEC with, when `rows` is not None, a `## Close-out acts` table after the manifest."""
    if rows is None:
        return READY_SPEC
    table = '## Close-out acts\n\n' + _W13_HEADER + ''.join(f'{row}\n' for row in rows)
    return READY_SPEC.replace(
        '## Pre-mortem certification', table + '\n## Pre-mortem certification'
    )


def _w13_result(tmp_path, rows: list[str] | None, *, structure_only: bool = False):
    (tmp_path / '.git').mkdir(exist_ok=True)
    result = check_spec_ready(_write(tmp_path, _w13_text(rows)), structure_only=structure_only)
    assert result.passed, [(v.check, v.where, v.message) for v in result.violations]
    return result


def _w13(result) -> list[str]:
    return [w.message for w in result.warnings if w.check == 'W13']


def _w13_probe(result) -> tuple[int, int]:
    return next((p.candidates, p.fired) for p in result.probes if p.check == 'W13')


def test_an_owner_act_on_a_manifest_pr_warns_once_quoting_act_and_pr_w13(tmp_path):
    from typer.testing import CliRunner

    from keel.cli import app

    result = _w13_result(tmp_path, [_W13_AGENT, _W13_OWNER_ON_PR])
    found = _w13(result)
    assert len(found) == 1, result.warnings
    assert found[0].startswith('WARN: '), found[0]
    assert "'push the tag v1.2.0'" in found[0] and "'PR02'" in found[0], found[0]
    # W4 is READY_SPEC's own nudge (it names no saved pass); nothing else may fire beside W13.
    assert [w.check for w in result.warnings if w.check != 'W4'] == ['W13'], result.warnings
    assert _w13_probe(result) == (2, 1)
    run = CliRunner().invoke(app, ['check-ready', str(tmp_path / 'spec.md')])
    assert run.exit_code == 0, run.output
    assert 'push the tag v1.2.0' in run.output


def test_owner_acts_on_the_operator_step_and_agent_acts_are_silent_w13(tmp_path):
    result = _w13_result(tmp_path, [_W13_AGENT, _W13_OWNER_ON_OPERATOR])
    assert _w13(result) == [], result.warnings
    assert _w13_probe(result) == (2, 0)


def test_a_step_naming_no_manifest_pr_is_silent_w13(tmp_path):
    # W13 reads the manifest's PR ids: a Step the manifest does not list is no agent step it knows.
    result = _w13_result(tmp_path, ['| push the tag v1.2.0 | owner | PR09 | none |'])
    assert _w13(result) == [], result.warnings
    assert _w13_probe(result) == (1, 0)


def test_execution_and_step_are_read_without_emphasis_w13(tmp_path):
    result = _w13_result(tmp_path, ['| reinstall the CLI | **owner** | `PR01` | the tag pushed |'])
    assert len(_w13(result)) == 1, result.warnings
    assert "'PR01'" in _w13(result)[0]


def test_each_owner_act_on_an_agent_step_gives_its_own_warn_w13(tmp_path):
    second = '| publish the package | owner | PR01 | the tag pushed |'
    result = _w13_result(tmp_path, [_W13_OWNER_ON_PR, second])
    assert len(_w13(result)) == 2, result.warnings
    assert _w13_probe(result) == (2, 2)


def test_no_close_out_table_is_silent_and_uncounted_w13(tmp_path):
    result = _w13_result(tmp_path, None)
    assert _w13(result) == [], result.warnings
    assert _w13_probe(result) == (0, 0)


def test_structure_only_still_reads_the_close_out_acts_w13(tmp_path):
    # Unlike W9, W13 is a Part A warning: the table is structure, not certification.
    result = _w13_result(tmp_path, [_W13_AGENT, _W13_OWNER_ON_PR], structure_only=True)
    assert len(_w13(result)) == 1, result.warnings
    assert _w13_probe(result) == (2, 1)


def test_the_templates_close_out_block_is_the_one_the_gate_reads_w13(tmp_path):
    # CONTRIBUTING 2a: the scaffold's own block, given one owner row on a PR, must fire W13 and
    # nothing new. The section follows the manifest, and its table is the block's last lines.
    template = (templates_root() / 'spec-template.md').read_text(encoding='utf-8')
    assert template.index('## PR ↔ section manifest') < template.index('## Close-out acts')
    found = re.search(r'^## Close-out acts\n.*?(?=^## )', template, re.MULTILINE | re.DOTALL)
    assert found is not None, 'spec-template.md documents no `## Close-out acts` section'
    block = found.group(0).rstrip('\n')
    assert block.endswith(_W13_HEADER.rstrip('\n')), (
        'the template table is not `| Act | Execution | Step | Precondition |`, last in the block'
    )
    assert '*' not in block, 'the guidance is non-italic prose, outside the italic-notes cap'
    text = READY_SPEC.replace(
        '## Pre-mortem certification', f'{block}\n{_W13_OWNER_ON_PR}\n\n## Pre-mortem certification'
    )
    (tmp_path / '.git').mkdir()
    result = check_spec_ready(_write(tmp_path, text))
    assert result.passed, [(v.check, v.where, v.message) for v in result.violations]
    assert [w.check for w in result.warnings if w.check != 'W4'] == ['W13'], result.warnings


# --- One reading of fenced text ---------------------------------------------

# Two specs whose fences are all ordinary ones: a fence on its own line, up to three spaces in, a
# longer closing line, tildes around backticks, one that is never closed. Each hash is the value
# `spec_hash` gave before the mask learned list markers and inline code.
_ORDINARY_FENCES = {
    'backticks': (
        '# Spec\n\n- **Status:** draft\n\n## Numbered sections\n\n'
        '```markdown\n## Pre-mortem certification\n```\n\n'
        '- an item\n\n   ```\n   ## Amendment\n   ````\n\n'
        '## Pre-mortem certification\n\n- **Verdict:** CERTIFIED\n\n'
        '```\n## Not a section\n```\n',
        '876616693f9e17630fd74de24ef9a9c66340ec56f5086b9ae7f91219be0247ed',
    ),
    'tildes': (
        '# Spec\n\n## Numbered sections\n\n'
        '~~~~\n```\n## Pre-mortem certification\n~~~\n~~~~\n\n'
        '## Pre-mortem certification\n\n- **Verdict:** CERTIFIED\n\n'
        '## Notes\n\nkept\n\n```\n## Pre-mortem certification\n',
        '840512a9ae59527d0095197122db34569f4d0be8d90955e241111ab044972422',
    ),
}


@pytest.mark.parametrize('name', list(_ORDINARY_FENCES))
def test_the_hash_of_a_spec_with_ordinary_fences_is_the_value_it_was(tmp_path, name):
    text, recorded = _ORDINARY_FENCES[name]
    assert spec_hash(_write(tmp_path, text)) == recorded


@pytest.mark.parametrize(
    ('text', 'read'),
    [
        ('- ```markdown\n  a\n  ```\nlive', ['', '', '', 'live']),
        ('- item\n  - ```\n    a\n    ```\nlive', ['- item', '', '', '', 'live']),
        ('- - ```\n    a\n    ```\nlive', ['', '', '', 'live']),
        ('1. ```\n   a\n   ```\nlive', ['', '', '', 'live']),
        ('12)    ```\n       a\n       ```\nlive', ['', '', '', 'live']),
        ('* ~~~\n  a\n  ~~~\n+ ```\n  b\n  ```\nlive', ['', '', '', '', '', '', 'live']),
        ('- ```\n     ```\nlive', ['', '', 'live']),
        ('- ```\n      ```\n  a\nlive', ['', '', '', 'live']),
        ('- ```\n  a\n\n  b\nlive', ['', '', '', '', 'live']),
        ('- ```\n  a\n```\nhidden\n```\nlive', ['', '', '', '', '', 'live']),
        ('-\t```\n\ta\n\t```\nlive', ['', '', '', 'live']),
    ],
    ids=[
        'closed-by-its-line',
        'nested',
        'repeated-marker',
        'ordered-dot',
        'ordered-paren-four-spaces',
        'star-and-plus',
        'closer-three-past-the-column',
        'four-past-the-column-is-content',
        'closed-by-the-end-of-the-item',
        'the-line-that-ends-the-item-opens-a-fence',
        'tab-after-the-marker',
    ],
)
def test_a_fence_may_open_on_a_list_markers_line(text, read):
    assert _mask_fenced(text).split('\n') == read


def test_five_spaces_after_a_list_marker_open_no_fence():
    assert _mask_fenced('-     ```\nlive') == '-     ```\nlive'


@pytest.mark.parametrize(
    ('text', 'read'),
    [
        ('```\na\n\nb', ['', '', '', '']),
        ('- ```\n  a\n\n  b', ['', '', '', '']),
    ],
    ids=['own-line', 'list-item'],
)
def test_what_is_unclosed_hides_the_rest(text, read):
    assert _mask_fenced(text).split('\n') == read


@pytest.mark.parametrize(
    'line',
    ['```x``` is inline code', '``` `x`', '- ```x``` in a list item', '````a ` b'],
)
def test_backticks_with_another_backtick_after_them_open_no_fence(line):
    assert _mask_fenced(f'{line}\nlive') == f'{line}\nlive'


def test_a_tilde_fence_may_name_a_backtick():
    assert _mask_fenced('~~~ `x`\nhidden\n~~~\nlive') == '\n\n\nlive'


@pytest.mark.parametrize(
    'sample',
    [
        '- ```\n  TODO: a sample\n  ```',
        '- item\n  - ```\n    TODO: a sample\n    ```',
        '1. ```\n   TODO: a sample\n   ```',
        '- ```\n  TODO: a sample',
        '```make()``` returns a widget.',
        '-\t```\n\tTODO: a sample\n\t```',
    ],
    ids=[
        'closed-by-its-line',
        'nested',
        'ordered',
        'closed-by-the-end-of-the-item',
        'inline-code',
        'tab-after-the-marker',
    ],
)
def test_the_gate_reads_on_after_a_list_fence_and_after_inline_code(tmp_path, sample):
    heading = '### §2 Wire the widget into the CLI'
    spec = READY_SPEC.replace(heading, f'{sample}\n\n{heading}')
    result = check_spec_ready(_write(tmp_path, spec))
    assert result.passed, [(v.where, v.message) for v in result.violations]


def test_a_sample_in_a_list_fence_is_not_a_record(tmp_path):
    verdict = '- **Verdict:** CERTIFIED'
    sample = '- ```\n  - **Verdict:** NEEDS-REVISION\n  ```'
    result = check_spec_ready(_write(tmp_path, READY_SPEC.replace(verdict, f'{verdict}\n{sample}')))
    assert result.passed, [(v.where, v.message) for v in result.violations]


# One case for each condition of a list fence that the cases above leave free.
_LIST_FENCE_CONDITIONS = {
    'closing-line-inside-the-item': ('1)  ```\n    a\n    ```\n    live', ['', '', '', '    live']),
    'item-ends-one-column-short': ('- ```\n a', ['', ' a']),
    'column-reset-at-the-items-end': (
        '- ```\n  a\nb\n     ```\nlive',
        ['', '', 'b', '     ```', 'live'],
    ),
    'column-reset-at-the-closing-line': (
        '- ```\n  ```\n     ```\nlive',
        ['', '', '     ```', 'live'],
    ),
    'marker-line-inside-a-fence': ('```\n- ```\na\n```\nlive', ['', '', '', '', 'live']),
    'marker-line-inside-a-list-fence': (
        '- ```\n  - ```\n  a\n  ```\nlive',
        ['', '', '', '', 'live'],
    ),
    'tab-in-a-line': ('- ```\n\ta\n\t```\n  live', ['', '', '', '  live']),
    'tab-before-the-marker': ('\t- ```\n     a', ['', '     a']),
    'marker-indented-past-three': ('     - ```\n       a\nlive', ['', '', 'live']),
    'no-space-after-the-marker': ('-```\nlive', ['-```', 'live']),
    'tab-after-the-marker-ends-at-the-fourth-column': ('-\t```\n   a', ['', '   a']),
    'two-tabs-after-the-marker': ('-\t\t```\nlive', ['-\t\t```', 'live']),
    'own-line-after-a-tab': ('\t```\na\n```\nlive', ['', '', '', 'live']),
    'space-and-tab-after-the-marker': ('- \t```\n    a\n    ```\nlive', ['', '', '', 'live']),
    'two-spaces-and-tab-after-the-marker': ('-  \t```\n    a\n    ```\nlive', ['', '', '', 'live']),
    'three-spaces-and-tab-after-the-marker': ('-   \t```\nlive', ['-   \t```', 'live']),
    'ordered-marker-and-tab': ('1.\t```\n    a\n    ```\nlive', ['', '', '', 'live']),
    'repeated-markers-and-tabs': ('-\t-\t```\n        a\n        ```\nlive', ['', '', '', 'live']),
    'tab-then-space-after-the-marker': ('-\t ```\nlive', ['-\t ```', 'live']),
}


@pytest.mark.parametrize('name', list(_LIST_FENCE_CONDITIONS))
def test_a_condition_of_the_list_fence(name):
    text, read = _LIST_FENCE_CONDITIONS[name]
    assert _mask_fenced(text).split('\n') == read


@pytest.mark.parametrize(
    'sample',
    ['- ```markdown\n  a sample\n  ```', '```x``` is inline code'],
    ids=['list-fence', 'inline-code'],
)
def test_the_hash_finds_the_certification_below_a_list_fence_and_inline_code(tmp_path, sample):
    text = READY_SPEC.replace('## Pre-mortem', f'{sample}\n\n## Pre-mortem')
    recorded = spec_hash(_write(tmp_path, text))
    recertified = text.replace('2026-06-05', '2026-06-06')  # not the last line
    assert spec_hash(_write(tmp_path, recertified)) == recorded
    edited = text.replace('prints the widget', 'prints a widget')
    assert spec_hash(_write(tmp_path, edited)) != recorded


def test_a_fenced_edits_sections_line_declares_nothing(tmp_path):
    sample = '```markdown\n- **Edits sections:** §9\n```'
    spec = (
        f'{READY_SPEC}\n### Amendment review\n\n{sample}\n- **Edits sections:** §2\n'
        f'\n## Amendments\n\n{sample}\n- **Edits sections:** §1\n'
    )
    assert declared_amendment_edits(_write(tmp_path, spec)) == ['§1', '§2']


def test_a_second_verdict_below_a_closed_tab_fence_is_read(tmp_path):
    verdict = '- **Verdict:** CERTIFIED'
    below = '-\t```\n\ta sample\n\t```\n- **Verdict:** NEEDS-REVISION'
    result = check_spec_ready(_write(tmp_path, READY_SPEC.replace(verdict, f'{verdict}\n{below}')))
    messages = [v.message for v in result.violations if v.check == 'B1']
    assert any('records 2 Verdict lines' in message for message in messages), messages


# KEEL-B62: fences the mask does not follow. Each hides a second verdict, so the gate passes.
_HIDDEN_RETRACTIONS = {
    'unclosed-fence-inside-a-list-item': '- an item\n\n  ```\n  a',
    'closing-line-four-columns-in': '- an item\n\n  ```\n  a\n    ```',
    'fence-four-columns-in': '- an item\n\n    ```\n    a\n  ```',
    'tab-then-space-after-the-marker': '-\t ```\n\t a\n\t ```',
}


@pytest.mark.xfail(strict=True, reason='KEEL-B62: the mask hides the second verdict')
@pytest.mark.parametrize('name', list(_HIDDEN_RETRACTIONS))
def test_a_second_verdict_below_a_fence_the_mask_does_not_follow(tmp_path, name):
    verdict = '- **Verdict:** CERTIFIED'
    below = f'{_HIDDEN_RETRACTIONS[name]}\n- **Verdict:** NEEDS-REVISION'
    result = check_spec_ready(_write(tmp_path, READY_SPEC.replace(verdict, f'{verdict}\n{below}')))
    assert not result.passed


# --- A15: the design page a spec names ----------------------------------------------------


def _with_design(value: str | None) -> str:
    """READY_SPEC with this `Design:` value in its header, or with no such field for None."""
    kit = f'- **Kit:** {__version__}\n'
    assert READY_SPEC.count(kit) == 1
    return READY_SPEC.replace(kit, kit if value is None else f'{kit}- **Design:** {value}\n')


def _a15(tmp_path, value):
    """(the A15 violations, its candidates) of a spec with this header field."""
    result = check_spec_ready(_write(tmp_path, _with_design(value)), structure_only=True)
    (probe,) = [probe for probe in result.probes if probe.check == 'A15']
    others = [v for v in result.violations if v.check != 'A15']
    assert not others, others
    return [v for v in result.violations if v.check == 'A15'], probe.candidates


def test_a_named_page_that_passes_is_clean_a15(tmp_path):
    Desk(tmp_path / 'design').write(SETTLED).read()
    assert _a15(tmp_path, 'design/page.md') == ([], 1)


def test_a_named_page_that_fails_is_reported_with_its_own_ids_a15(tmp_path):
    page = cell(cell(SETTLED, 'parts', 1, 5, 'maybe'), 'owners', 0, 1, 'The team pays.')
    Desk(tmp_path / 'design').write(page).read()
    violations, candidates = _a15(tmp_path, '`design/page.md`')
    assert [v.message.split(':')[0] for v in violations] == ['P2', 'P4']
    assert {v.where for v in violations} == {'design/page.md'}
    assert candidates == 1


def test_a_named_page_that_is_missing_fails_a15(tmp_path):
    violations, candidates = _a15(tmp_path, 'design/page.md')
    assert [v.where for v in violations] == ['design/page.md']
    assert 'cannot be read' in violations[0].message
    assert candidates == 1


def test_a_named_page_that_waits_for_the_owner_fails_a15(tmp_path):
    Desk(tmp_path / 'design').write(ASKING).read()
    violations, _ = _a15(tmp_path, 'design/page.md')
    assert len(violations) == 1
    assert 'waits for the owner, with 3 answer(s) missing' in violations[0].message


@pytest.mark.parametrize(
    'value', [None, '', 'none', 'none | design/page.md', 'a small one', 'page.md2', 'design/']
)
def test_a_design_field_that_names_no_markdown_page_is_silent_a15(tmp_path, value):
    assert _a15(tmp_path, value) == ([], 0)
