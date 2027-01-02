"""The Decompose exit gate (E3a): a review of the generated series is recorded before it runs.

The method gates the spec and had no gate on its own executable output. One measured run says what
that costs: ten reviewers over a generated series returned 16 BLOCKER, 18 MAJOR and 14 MINOR
findings, three of them structural defects that seven rounds of spec pre-mortem could not reach,
because they were defects in an artifact no phase read. The spec gate cannot close that: the DoR
gate is the exit gate of Specify and the entry gate of Decompose, so at the moment it runs the
series does not exist yet.

So the review is recorded where the design pass is recorded — inside `## Pre-mortem certification`,
which `spec_hash` excludes, so writing the record cannot invalidate the certification it sits next
to — and a second gate at the 3->4 boundary reads it. D1/D2 are B1/B2's shape one boundary later;
D3 asks that the series' checks ran once on the base and that the run is recorded (SW66a).

This module carries the D-family's positive controls, in the adversarial corpus's own form and for
its reason (CONTRIBUTING, gate health 1a): one record that fires nothing, and one MINIMAL edit per
check that must make exactly that check fire — set equality, never membership. The DoR corpus in
`tests/fixtures/adversarial/` cannot host them, because every fixture there is scored by
`check_spec_ready`, which does not run these checks.
"""

import errno
import os
from pathlib import Path

import pytest

from keel import decompose_check
from keel.cli import decompose_check_cmd
from keel.decompose_check import check_decomposition
from keel.models import DECOMPOSE_CHECK_IDS

CLEAN = """# Spec - the sample wave

- **Kind:** series
- **Date:** 2026-09-13

## Numbered sections

### §1 Do the thing

Acceptance criterion: the thing is done, and a committed test proves it.

## PR ↔ section manifest

| PR | Implements section | One concern? |
|---|---|---|
| PR01 | §1 | yes |

## Pre-mortem certification

- **Reviewer:** a non-author
- **Verdict:** CERTIFIED

### Series review

- **Series reviewer:** a second non-author
- **Series verdict:** CERTIFIED
- **Series artifact:** sample.series-premortem.md
- **Base gate run:** sample.base-gate.md
"""

ARTIFACT = 'findings, then the verdict\n\nPREMORTEM-VERDICT: CERTIFIED\n'
BASE_RUN = 'gate on the base: pytest exit 0; the new-behaviour oracle exit 1 (red)\n'

# id -> (one edit as (find, replace), the artifact body, the checks that must fire, why)
MUTANTS = [
    (
        'D1-no-record-at-all',
        ('### Series review\n\n', '### Not the review\n\n'),
        ARTIFACT,
        {'D1'},
        'a decomposition nobody reviewed is the state this gate exists to refuse',
    ),
    (
        'D1-no-series-reviewer',
        ('- **Series reviewer:** a second non-author\n', ''),
        ARTIFACT,
        {'D1'},
        'an unattributed review cannot be shown to be non-author, which is the whole mechanism',
    ),
    (
        'D1-verdict-is-not-terminal',
        ('- **Series verdict:** CERTIFIED', '- **Series verdict:** NEEDS-REVISION'),
        # The artifact moves with it: a record and a saved pass that disagree is D2's defect, and
        # a fixture that plants two is not a control for either.
        'PREMORTEM-VERDICT: NEEDS-REVISION\n',
        {'D1'},
        'NEEDS-REVISION is a review that ran and said no; execution may not start on it',
    ),
    (
        # SW75a: the message said "not the reviewer who certified the spec" and no input could
        # fail it while the field was filled. Case and spacing differ, so the comparison is
        # normalized, not literal.
        'D1-series-reviewer-is-the-certifier',
        ('- **Series reviewer:** a second non-author', '- **Series reviewer:** A  Non-Author'),
        ARTIFACT,
        {'D1'},
        'the two passes read different artifacts; one reviewer reading both is one pass, not two',
    ),
    (
        # SW85a: two reviewer names one word apart over one file passed, so one pass that did both
        # jobs was recorded as two.
        'D1-series-artifact-is-the-certification-artifact',
        (
            '- **Verdict:** CERTIFIED\n',
            '- **Verdict:** CERTIFIED\n- **Certification artifact:** sample.series-premortem.md\n',
        ),
        ARTIFACT,
        {'D1'},
        'one pass counts as the DESIGN pass only; the series review is a dispatch of its own',
    ),
    (
        'D1-no-artifact-named',
        ('- **Series artifact:** sample.series-premortem.md\n', ''),
        ARTIFACT,
        {'D1'},
        'a typed line is a claim; the saved pass is what raises the cost of forging one',
    ),
    (
        'D2-artifact-does-not-exist',
        ('sample.series-premortem.md', 'nowhere/absent.md'),
        ARTIFACT,
        {'D2'},
        'the named artifact is the evidence; a path to nothing is a record of nothing',
    ),
    (
        'D2-artifact-verdict-disagrees',
        None,
        'PREMORTEM-VERDICT: NEEDS-REVISION\n',
        {'D2'},
        'the saved pass is the record: a CERTIFIED line over a NEEDS-REVISION artifact is forgery',
    ),
    (
        'D2-artifact-is-not-a-saved-pass',
        None,
        'some notes with no verdict line at all\n',
        {'D2'},
        'a file that carries no verdict line is not the pass output the record claims',
    ),
    (
        # SW66a: two of five workspaces were red on a clean base, and one red cost $12.85 of
        # spawns, because no gate asked for a run of the series' checks on the base.
        'D3-no-base-gate-run',
        ('- **Base gate run:** sample.base-gate.md\n', ''),
        ARTIFACT,
        {'D3'},
        'a check first run by an implementer is a check nobody saw red or green on the base',
    ),
]


def _materialize(tmp_path: Path, edit, artifact: str = ARTIFACT) -> Path:
    text = CLEAN
    if edit is not None:
        find, replace = edit
        assert text.count(find) == 1, (
            f'`find` must match the clean record exactly once (matched {text.count(find)}) — a '
            'fixture that edits two places is not a one-edit delta'
        )
        text = text.replace(find, replace)
    tmp_path.mkdir(parents=True, exist_ok=True)
    spec = tmp_path / 'sample.md'
    spec.write_text(text, encoding='utf-8')
    (tmp_path / 'sample.series-premortem.md').write_text(artifact, encoding='utf-8')
    (tmp_path / 'sample.base-gate.md').write_text(BASE_RUN, encoding='utf-8')
    return spec


def _fired(spec: Path) -> set[str]:
    result = check_decomposition(spec)
    return {v.check for v in result.violations} | {w.check for w in result.warnings}


def test_the_clean_record_is_the_false_positive_floor(tmp_path):
    # Every mutant is diffed against this. A corpus whose base is not silent measures the base.
    result = check_decomposition(_materialize(tmp_path, None))
    assert result.passed, [(v.check, v.where, v.message) for v in result.violations]
    assert result.warnings == (), [(w.check, w.message) for w in result.warnings]


@pytest.mark.parametrize(
    ('mutant_id', 'edit', 'artifact', 'fires', 'why'),
    MUTANTS,
    ids=[m[0] for m in MUTANTS],
)
def test_mutant_fires_exactly_its_target(tmp_path, mutant_id, edit, artifact, fires, why):
    assert _fired(_materialize(tmp_path, edit, artifact)) == fires, why


def test_every_decompose_check_has_a_positive_control():
    # The corpus is only a power probe if it covers the surface, and a gate that ships with an
    # uncontrolled check ships a check whose silence will never be informative.
    covered = {
        check
        for *_, fires, _ in ((m[0], m[1], m[2], m[3], m[4]) for m in MUTANTS)
        for check in fires
    }
    assert covered == DECOMPOSE_CHECK_IDS, f'uncontrolled: {sorted(DECOMPOSE_CHECK_IDS - covered)}'


def _certified_by(tmp_path: Path, lines: str, series: str = 'sample.series-premortem.md') -> Path:
    """The clean record with `lines` after the certification's verdict, and `series` named."""
    verdict = '- **Verdict:** CERTIFIED\n'
    spec = _materialize(tmp_path, (verdict, verdict + lines))
    text = spec.read_text(encoding='utf-8').replace(
        '- **Series artifact:** sample.series-premortem.md',
        f'- **Series artifact:** {series}',
    )
    spec.write_text(text, encoding='utf-8')
    (tmp_path / 'sample.premortem.md').write_text(ARTIFACT, encoding='utf-8')
    return spec


@pytest.mark.parametrize(
    ('certification', 'series', 'named'),
    [
        (
            'sample.series-premortem.md',
            'sample.series-premortem.md',
            '`sample.series-premortem.md`',
        ),
        (
            './sample.series-premortem.md',
            'sample.series-premortem.md',
            '`sample.series-premortem.md` (the certification spells it '
            '`./sample.series-premortem.md`)',
        ),
        (
            'sample.series-premortem.md',
            './sample.series-premortem.md',
            '`./sample.series-premortem.md` (the certification spells it '
            '`sample.series-premortem.md`)',
        ),
        (
            '`sample.series-premortem.md`, round 2',
            '`sample.series-premortem.md`',
            '`sample.series-premortem.md`',
        ),
    ],
    ids=['same-spelling', 'certification-dot-slash', 'series-dot-slash', 'backticked-with-prose'],
)
def test_one_file_under_two_records_is_one_d1_violation(tmp_path, certification, series, named):
    spec = _certified_by(tmp_path, f'- **Certification artifact:** {certification}\n', series)
    result = check_decomposition(spec)
    [violation] = result.violations
    assert violation.check == 'D1'
    assert f'both name {named}: one pass' in violation.message
    assert '`Certification artifact:`' in violation.message
    assert '`Series artifact:`' in violation.message
    assert 'counts as the DESIGN pass only' in violation.message
    assert 'separate dispatch over the generated series' in violation.message
    assert 'its own file' in violation.message
    [d1] = [probe for probe in result.probes if probe.check == 'D1']
    assert (d1.candidates, d1.fired) == (1, 1)


def test_a_spelling_that_differs_in_case_is_the_same_file_where_the_system_says_so(tmp_path):
    spec = _certified_by(tmp_path, '- **Certification artifact:** SAMPLE.series-premortem.md\n')
    if not (tmp_path / 'SAMPLE.series-premortem.md').exists():
        pytest.skip('this file system tells the two spellings apart')
    assert [v.check for v in check_decomposition(spec).violations] == ['D1']


@pytest.mark.parametrize(
    'lines',
    [
        '- **Certification artifact:** sample.premortem.md\n',
        '- **Certification artifact:**\n',
        '',
        '\n```markdown\n- **Certification artifact:** sample.series-premortem.md\n```\n',
        '- **Certification artifact:** absent.md\n',
    ],
    ids=['two-files-same-content', 'empty-field', 'no-field', 'fenced-only', 'absent-file'],
)
def test_a_certification_that_does_not_name_the_series_artifact_passes(tmp_path, lines):
    result = check_decomposition(_certified_by(tmp_path, lines))
    assert result.passed, [(v.check, v.message) for v in result.violations]


def test_a_fenced_sample_above_the_real_field_is_not_the_one_read(tmp_path):
    fence = '\n```markdown\n- **Certification artifact:** sample.premortem.md\n```\n'
    real = '- **Certification artifact:** sample.series-premortem.md\n'
    spec = _certified_by(tmp_path, fence + real)
    assert [v.check for v in check_decomposition(spec).violations] == ['D1']


def test_both_fields_resolve_from_the_repository_root_and_compare_as_files(tmp_path):
    # The spec sits below the root and names both files from it, one of them through `..`.
    (tmp_path / '.git').mkdir()
    name = 'docs/sample.series-premortem.md'
    spec = _certified_by(
        tmp_path / 'docs',
        '- **Certification artifact:** docs/../docs/sample.series-premortem.md\n',
        name,
    )
    text = spec.read_text(encoding='utf-8')
    spec.write_text(
        text.replace('run:** sample.base-gate.md', 'run:** docs/sample.base-gate.md'),
        encoding='utf-8',
    )
    [violation] = check_decomposition(spec).violations
    assert violation.check == 'D1'
    assert f'`{name}`' in violation.message


def test_a_second_name_for_the_certification_file_is_the_same_file(tmp_path):
    # A hard link: no rewriting of either path text makes the two names equal.
    spec = _certified_by(tmp_path, '- **Certification artifact:** linked.md\n')
    try:
        os.link(tmp_path / 'sample.series-premortem.md', tmp_path / 'linked.md')
    except OSError:
        pytest.skip('this file system makes no hard link')
    assert [v.check for v in check_decomposition(spec).violations] == ['D1']


def _with_a_fenced_series_sample(spec: Path, named: str) -> Path:
    """`spec` with a fenced `### Series review` sample naming `named` above the real block."""
    sample = (
        '```markdown\n'
        '### Series review\n\n'
        '- **Series reviewer:** a second non-author\n'
        '- **Series verdict:** CERTIFIED\n'
        f'- **Series artifact:** {named}\n'
        '- **Base gate run:** sample.base-gate.md\n'
        '```\n\n'
    )
    text = spec.read_text(encoding='utf-8')
    spec.write_text(text.replace('### Series review', f'{sample}### Series review'), 'utf-8')
    return spec


def test_a_fenced_series_sample_naming_the_certification_file_is_not_read(tmp_path):
    spec = _certified_by(tmp_path, '- **Certification artifact:** sample.premortem.md\n')
    result = check_decomposition(_with_a_fenced_series_sample(spec, 'sample.premortem.md'))
    assert result.passed, [(v.check, v.message) for v in result.violations]


def test_a_fenced_series_sample_does_not_hide_a_record_of_one_file(tmp_path):
    spec = _certified_by(tmp_path, '- **Certification artifact:** sample.series-premortem.md\n')
    result = check_decomposition(_with_a_fenced_series_sample(spec, 'sample.premortem.md'))
    [violation] = result.violations
    assert violation.check == 'D1'
    assert 'separate dispatch' in violation.message


@pytest.mark.parametrize(
    ('certification', 'unreadable'),
    [
        ('sample.premortem.md', 'sample.premortem.md'),
        ('sample.series-premortem.md', 'sample.series-premortem.md'),
        ('sample.series-premortem.md', None),
    ],
    ids=['certification-file', 'series-file', 'comparison'],
)
def test_a_path_the_system_cannot_read_leaves_the_rule_silent(
    tmp_path, monkeypatch, certification, unreadable
):
    spec = _certified_by(tmp_path, f'- **Certification artifact:** {certification}\n')
    is_file = Path.is_file
    refused = []

    def refuse(*_args):
        refused.append(True)
        raise OSError(errno.ENAMETOOLONG, 'File name too long')

    def refuse_the_first_look(path):
        # The first one only: the rule looks before D2 does, and D2 is not this rule.
        if path.name == unreadable and not refused:
            refuse()
        return is_file(path)

    if unreadable:
        monkeypatch.setattr(Path, 'is_file', refuse_the_first_look)
    else:
        monkeypatch.setattr(os.path, 'samefile', refuse)
    result = check_decomposition(spec)
    assert refused, 'the patched call was never reached'
    assert result.passed, [(v.check, v.message) for v in result.violations]


def test_a_series_artifact_that_is_absent_is_d2_alone(tmp_path):
    spec = _certified_by(tmp_path, '- **Certification artifact:** absent.md\n', 'absent.md')
    assert [v.check for v in check_decomposition(spec).violations] == ['D2']


def test_a_single_change_spec_naming_one_file_twice_passes(tmp_path):
    spec = _certified_by(tmp_path, '- **Certification artifact:** sample.series-premortem.md\n')
    text = spec.read_text(encoding='utf-8')
    spec.write_text(
        text.replace('- **Kind:** series', '- **Kind:** single-change'), encoding='utf-8'
    )
    assert check_decomposition(spec).passed


@pytest.mark.parametrize(
    ('certification', 'messages'),
    [
        ('sample.premortem.md', ['is the reviewer who certified the spec']),
        (
            'sample.series-premortem.md',
            ['is the reviewer who certified the spec', 'separate dispatch'],
        ),
    ],
    ids=['two-files', 'one-file'],
)
def test_the_name_comparison_stands_beside_the_file_comparison(tmp_path, certification, messages):
    spec = _certified_by(tmp_path, f'- **Certification artifact:** {certification}\n')
    text = spec.read_text(encoding='utf-8')
    spec.write_text(text.replace('a second non-author', 'a non-author'), encoding='utf-8')
    violations = check_decomposition(spec).violations
    assert [v.check for v in violations] == ['D1'] * len(messages)
    for violation, expected in zip(violations, messages, strict=True):
        assert expected in violation.message


def _reviewed_by(tmp_path: Path, certifier: str, series: str, lines: str = '') -> Path:
    """The clean record with the two reviewers named, and `lines` after the first verdict."""
    spec = _certified_by(tmp_path, lines)
    text = spec.read_text(encoding='utf-8')
    text = text.replace('- **Reviewer:** a non-author\n', f'- **Reviewer:** {certifier}\n')
    text = text.replace('a second non-author', series)
    spec.write_text(text, encoding='utf-8')
    return spec


@pytest.mark.parametrize(
    ('certifier', 'series'),
    [
        # B1's message asked for `<name> (non-author)` until 0.28.0, and records still have it.
        ('Ada (non-author)', 'Ada'),
        ('Ada', 'Ada (non-author)'),
        ('**Ada** (Non-Author)', 'ada'),
        ('Ada (a non-author)', 'Ada (non-author)'),
        ('Ada, non-author', 'Ada'),
        ('Ada - non-author', 'Ada'),
        ('Ada (non author)', 'Ada'),
        ('Ada ( non-author ).', 'Ada'),
        ('Ada _(non-author, blind)_', 'Ada'),
    ],
)
def test_the_words_non_author_after_a_name_do_not_hide_one_reviewer(tmp_path, certifier, series):
    [violation] = check_decomposition(_reviewed_by(tmp_path, certifier, series)).violations
    assert violation.check == 'D1'
    assert 'is the reviewer who certified the spec' in violation.message


@pytest.mark.parametrize(
    ('certifier', 'series'),
    [
        ('Ada (non-author)', 'Grace (non-author)'),
        ('a non-author', 'another non-author'),
        # Any other text in parentheses tells two reviewers apart.
        ('a fresh agent (the first)', 'a fresh agent (the second)'),
    ],
    ids=['two-people', 'no-name', 'another-parenthesis'],
)
def test_two_reviewers_are_still_two(tmp_path, certifier, series):
    result = check_decomposition(_reviewed_by(tmp_path, certifier, series))
    assert result.passed, [(v.check, v.message) for v in result.violations]


OWN_FILE = '- **Certification artifact:** sample.premortem.md\n'
# The agent in the forms that people and agents write, two by two.
AGENT_PAIRS = [
    ('pre-mortem-review@0.30.0', 'pre-mortem-review@0.30.0'),
    ('`keel:pre-mortem-review`', 'pre-mortem-review@0.30.0'),
    ('pre-mortem-review@0.29.0', 'pre-mortem-review@0.30.0'),
    ('pre-mortem-review (non-author)', 'pre-mortem-review agent'),
    ('the bundled `pre-mortem-review` agent', 'the bundled `pre-mortem-review` agent'),
    ('@agent-keel:pre-mortem-review', 'keel `pre-mortem-review` subagent'),
    (
        'the bundled `keel:pre-mortem-review` agent (pre-mortem-review@0.24.2), blind',
        'one `keel:pre-mortem-review` agent (high effort) that read none of the earlier passes',
    ),
]


@pytest.mark.parametrize(('certifier', 'series'), AGENT_PAIRS)
def test_the_bundled_agent_may_read_both_each_pass_with_its_file(tmp_path, certifier, series):
    # The skill sends the same agent twice, and every dispatch of it is a fresh reader.
    result = check_decomposition(_reviewed_by(tmp_path, certifier, series, OWN_FILE))
    assert result.passed, [(v.check, v.message) for v in result.violations]


@pytest.mark.parametrize(('certifier', 'series'), AGENT_PAIRS)
def test_the_bundled_agent_twice_with_no_file_for_the_first_pass_is_d1(tmp_path, certifier, series):
    # One dispatch written down twice looks like this, so the record has to show the other one.
    [violation] = check_decomposition(_reviewed_by(tmp_path, certifier, series)).violations
    assert violation.check == 'D1'
    assert '`Certification artifact:`' in violation.message
    assert 'dispatch' in violation.message


@pytest.mark.parametrize(
    'value',
    [
        'none',
        'n/a',
        "<the saved pass output's path>",
        'gone.md',
        'sample.md',
        'sample.base-gate.md',
    ],
)
def test_the_bundled_agents_first_file_has_to_be_a_saved_pass(tmp_path, value):
    name = 'pre-mortem-review@0.30.0'
    lines = f'- **Certification artifact:** {value}\n'
    [violation] = check_decomposition(_reviewed_by(tmp_path, name, name, lines)).violations
    assert violation.check == 'D1'
    assert 'PREMORTEM-VERDICT:' in violation.message


def test_the_bundled_agent_twice_over_one_file_is_one_pass(tmp_path):
    name = 'pre-mortem-review@0.30.0'
    one_file = '- **Certification artifact:** sample.series-premortem.md\n'
    [violation] = check_decomposition(_reviewed_by(tmp_path, name, name, one_file)).violations
    assert violation.check == 'D1'
    assert 'one pass counts as the DESIGN pass only' in violation.message


@pytest.mark.parametrize(
    'name',
    ['Ada, who ran pre-mortem-review', 'pre-mortem-reviewer Ada', 'my-pre-mortem-review'],
)
def test_a_name_that_only_holds_the_agents_is_a_reviewer_like_any_other(tmp_path, name):
    [violation] = check_decomposition(_reviewed_by(tmp_path, name, name, OWN_FILE)).violations
    assert violation.check == 'D1'
    assert 'is the reviewer who certified the spec' in violation.message


def test_the_cli_reference_and_the_module_say_one_file_fails_d1():
    reference = Path(__file__).resolve().parents[1] / 'docs' / 'cli-reference.md'
    rows = reference.read_text(encoding='utf-8').splitlines()
    row = next(ln for ln in rows if ln.startswith('| `keel decompose-check'))
    for text in (row, ' '.join(str(decompose_check.__doc__).split())):
        assert 'separate dispatch' in text
        assert 'same file' in text


def test_the_quoted_grammar_does_not_read_as_an_authorship_check(tmp_path):
    spec = _materialize(tmp_path, ('### Series review\n\n', '### Not the review\n\n'))
    [violation] = check_decomposition(spec).violations
    assert '`- **Series reviewer:** <name>`' in violation.message
    assert '<non-author>' not in violation.message


def test_an_absent_series_review_is_not_reported_as_an_unread_series(tmp_path):
    spec = _materialize(tmp_path, ('### Series review\n\n', '### Not the review\n\n'))
    [violation] = check_decomposition(spec).violations
    assert 'no series review is recorded' in violation.message
    assert 'the rule is that a fresh reviewer reads the decomposition' in violation.message
    assert 'structurally cannot reach' in violation.message
    assert 'has not been read' not in violation.message


def test_the_help_the_module_and_the_readme_say_a_review_is_recorded():
    readme = (Path(__file__).resolve().parents[1] / 'README.md').read_text(encoding='utf-8')
    row = next(ln for ln in readme.splitlines() if ln.startswith('- `keel decompose-check'))
    module = str(decompose_check.__doc__).splitlines()[0]
    for text in (str(decompose_check_cmd.__doc__), module, row):
        assert 'a review of the generated series is recorded before anything runs it' in text


def test_the_cli_reference_says_the_series_review_is_recorded():
    reference = Path(__file__).resolve().parents[1] / 'docs' / 'cli-reference.md'
    rows = reference.read_text(encoding='utf-8').splitlines()
    row = next(ln for ln in rows if ln.startswith('| `keel decompose-check'))
    assert 'is recorded before anything runs it' in row
    assert 'non-author' not in row


def test_a_base_gate_run_naming_no_file_fires_d3(tmp_path):
    # The record is a file the reviewer reads; a path to nothing is a run nobody can read back.
    spec = _materialize(tmp_path, None)
    (tmp_path / 'sample.base-gate.md').unlink()
    result = check_decomposition(spec)
    assert {v.check for v in result.violations} == {'D3'}, result.violations
    assert 'sample.base-gate.md' in result.violations[0].message


def test_a_conditional_certify_review_passes_the_gate(tmp_path):
    # The verdict vocabulary is the pre-mortem's, not a new one: CONDITIONAL-CERTIFY is a terminal
    # verdict the directive emits, and a gate that refused it would push a bounded, named fix into
    # a re-run the round economy already prices as over-process.
    spec = _materialize(
        tmp_path,
        ('- **Series verdict:** CERTIFIED', '- **Series verdict:** CONDITIONAL-CERTIFY'),
        'PREMORTEM-VERDICT: CONDITIONAL-CERTIFY\n',
    )
    assert check_decomposition(spec).passed


def test_a_spec_that_declares_no_decomposition_has_nothing_to_gate(tmp_path):
    # `Kind: single-change` and `Phases: … (Decompose: skipped)` are the method's own declarations
    # that this boundary is not crossed. The gate does not invent a requirement they relax: it
    # passes with NO applicable probe, which is a different fact from a clean run and reads as
    # `n/a` wherever the counts are read back.
    for declaration in (
        ('- **Kind:** series', '- **Kind:** single-change'),
        ('- **Kind:** series', '- **Phases:** Decide+Specify (Decompose: skipped)'),
    ):
        spec = _materialize(tmp_path, (declaration[0] + '\n', ''))
        spec.write_text(
            spec.read_text(encoding='utf-8').replace(
                '# Spec - the sample wave\n', f'# Spec - the sample wave\n\n{declaration[1]}\n'
            ),
            encoding='utf-8',
        )
        result = check_decomposition(spec)
        assert result.passed, declaration
        assert all(probe.candidates == 0 for probe in result.probes), (
            f'{declaration[1]}: the gate counted an opportunity it was told does not exist'
        )


def test_a_missing_spec_is_not_runnable(tmp_path):
    # The 0/1/2 contract: exit 2 is "not runnable", and the CLI maps FileNotFoundError onto it.
    with pytest.raises(FileNotFoundError):
        check_decomposition(tmp_path / 'absent.md')


def test_every_finding_names_a_catalogued_check(tmp_path):
    # The ledger counts by id; an anonymous finding is one nothing can count, and a check whose
    # fires cannot be counted cannot be kept or cut on evidence.
    for mutant_id, edit, artifact, _, _why in MUTANTS:
        result = check_decomposition(_materialize(tmp_path / mutant_id, edit, artifact))
        for finding in (*result.violations, *result.warnings):
            assert finding.check in DECOMPOSE_CHECK_IDS, (mutant_id, finding)


def test_a_check_never_fires_without_a_counted_candidate(tmp_path):
    # The invariant the DoR gate's probes hold, held here too: a fire with no candidate makes the
    # fire rate's denominator a lie.
    for mutant_id, edit, artifact, _, _why in MUTANTS:
        result = check_decomposition(_materialize(tmp_path / mutant_id, edit, artifact))
        for probe in result.probes:
            assert probe.fired == 0 or probe.candidates > 0, (mutant_id, probe)


def _flat(path: str) -> str:
    """A repository file as one line, so a sentence is matched however it wraps."""
    root = Path(__file__).resolve().parents[1]
    return ' '.join((root / path).read_text(encoding='utf-8').split())


def test_the_doctrine_says_the_two_passes_are_separate_dispatches():
    assert (
        'The two are separate dispatches: one pass that does both counts as the DESIGN pass only, '
        'and D1 fails when both records name the same file. '
        "The SERIES pass's input is the GENERATED series"
    ) in _flat('docs/doctrine.md')


def test_the_spec_template_opens_the_series_review_with_the_rule():
    assert (
        '### Series review The series is read in a dispatch of its own. One pass that does both '
        'the DESIGN and the SERIES pass counts as the DESIGN pass only, and `keel decompose-check` '
        'D1 fails when `Series artifact:` and `Certification artifact:` name the same file.'
    ) in _flat('src/keel/templates/spec-template.md')


@pytest.mark.parametrize(
    ('path', 'phrase'),
    [
        (
            'skills/apply-method/SKILL.md',
            'the same `pre-mortem-review` agent, in a separate dispatch,',
        ),
        ('docs/getting-started.md', 'the same subagent, in a separate dispatch,'),
        ('docs/plugin-reference.md', 'The same agent runs the SERIES pass in a separate dispatch'),
        ('CONTRIBUTING.md', "The generated series' review is recorded before execution"),
        # What the pass is given: its checklist asks about the checks too.
        ('docs/doctrine.md', 'the GENERATED series — the PR prompts, their DAG and their checks —'),
        (
            'skills/apply-method/SKILL.md',
            'the GENERATED series (the PR prompts, their DAG and their checks)',
        ),
        ('docs/getting-started.md', 'the generated PR prompts, their DAG and their checks,'),
        (
            'docs/plugin-reference.md',
            'the generated series (the PR prompts, their DAG and their checks)',
        ),
    ],
)
def test_the_pages_that_describe_the_series_pass_say_it_is_its_own(path, phrase):
    assert phrase in _flat(path)


@pytest.mark.parametrize('fence', ['```', '~~~'], ids=['backticks', 'tildes'])
def test_a_series_review_only_inside_a_fence_is_no_record(tmp_path, fence):
    block = CLEAN[CLEAN.index('### Series review') :]
    spec = _materialize(tmp_path, (block, f'{fence}markdown\n{block}{fence}\n'))
    result = check_decomposition(spec)
    [violation] = result.violations
    assert violation.check == 'D1'
    assert 'no series review is recorded' in violation.message
    assert 'fenced text is not read' in violation.message
    assert {p.check: p.candidates for p in result.probes} == {'D1': 1, 'D2': 0, 'D3': 0}


def test_a_live_review_after_a_fenced_sample_is_the_one_read(tmp_path):
    result = check_decomposition(
        _with_a_fenced_series_sample(_materialize(tmp_path, None), 'absent.md')
    )
    assert result.passed, [(v.check, v.message) for v in result.violations]


def test_a_fenced_reviewer_line_is_not_the_certifier(tmp_path):
    reviewer = '- **Reviewer:** a non-author\n'
    sample = '```markdown\n- **Reviewer:** a second non-author\n```\n'
    result = check_decomposition(_materialize(tmp_path, (reviewer, sample + reviewer)))
    assert result.passed, [(v.check, v.message) for v in result.violations]


def test_a_base_gate_run_written_only_in_a_fence_is_not_read(tmp_path):
    line = '- **Base gate run:** sample.base-gate.md\n'
    spec = _materialize(tmp_path, (line, f'```markdown\n{line}```\n'))
    assert [v.check for v in check_decomposition(spec).violations] == ['D3']


@pytest.mark.parametrize('closer', ['```\n', ''], ids=['closed-inside', 'never-closed'])
def test_a_fence_opened_above_the_section_hides_the_record(tmp_path, closer):
    heading = '## Pre-mortem certification\n'
    spec = _materialize(tmp_path, (heading, f'```markdown\n{heading}'))
    spec.write_text(spec.read_text(encoding='utf-8') + closer, encoding='utf-8')
    [violation] = check_decomposition(spec).violations
    assert violation.check == 'D1'
    assert 'no series review is recorded' in violation.message


def test_a_fenced_sample_certification_section_is_not_the_one_read(tmp_path):
    heading = '## Pre-mortem certification\n'
    sample = f'```markdown\n{heading}\n- **Reviewer:** a sample\n```\n\n'
    result = check_decomposition(_materialize(tmp_path, (heading, sample + heading)))
    assert result.passed, [(v.check, v.message) for v in result.violations]


@pytest.mark.parametrize(
    'sample',
    ['- ```\n  a sample\n  ```', '```x``` opens this line.'],
    ids=['list-fence', 'inline-code'],
)
def test_a_record_below_a_list_fence_or_inline_code_is_read(tmp_path, sample):
    heading = '### Series review'
    result = check_decomposition(_materialize(tmp_path, (heading, f'{sample}\n\n{heading}')))
    assert result.passed, [(v.check, v.message) for v in result.violations]


def test_a_reviewer_line_in_a_list_fence_is_not_the_certifier(tmp_path):
    reviewer = '- **Reviewer:** a non-author\n'
    sample = '- ```\n  - **Reviewer:** a second non-author\n'
    result = check_decomposition(_materialize(tmp_path, (reviewer, sample + reviewer)))
    assert result.passed, [(v.check, v.message) for v in result.violations]


_DECLARATIONS = ['- **Kind:** single-change', '- **Phases:** Decide+Specify (Decompose: skipped)']


def _headed(tmp_path: Path, above_kind: str) -> Path:
    """The clean record with no series review, `above_kind` above its header's `Kind:` line."""
    spec = _materialize(tmp_path, ('### Series review\n\n', '### Not the review\n\n'))
    text = spec.read_text(encoding='utf-8')
    spec.write_text(text.replace('- **Kind:** series', f'{above_kind}- **Kind:** series'), 'utf-8')
    return spec


@pytest.mark.parametrize('declaration', _DECLARATIONS, ids=['kind', 'phases'])
def test_a_declaration_inside_a_fence_declares_nothing(tmp_path, declaration):
    spec = _headed(tmp_path, f'```markdown\n{declaration}\n```\n')
    assert [v.check for v in check_decomposition(spec).violations] == ['D1']


@pytest.mark.parametrize('declaration', _DECLARATIONS, ids=['kind', 'phases'])
def test_a_fenced_heading_does_not_end_the_header(tmp_path, declaration):
    spec = _headed(tmp_path, f'```markdown\n## An example\n```\n\n{declaration}\n')
    result = check_decomposition(spec)
    assert result.passed, [(v.check, v.message) for v in result.violations]
    assert all(probe.candidates == 0 for probe in result.probes)
