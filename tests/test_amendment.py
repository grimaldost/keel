"""W7: an amendment is recomputed, not declared.

The tempting design was a declared field — `Amends spec-hash: <hex>` compared against the hash the
artifact recorded. Both sides are literals the author types, so it proves nothing and lowers the
forgery cost to one copy-paste; today's W5 at least compares a recorded literal against a
RECOMPUTED digest. So B2 recomputes instead: remove every declared amendment span and hash again.
Agreement means the certified content is provably intact and what changed was added after the
pass. `spec_hash` itself is untouched, so the amendment still moves the canonical hash and the
block stays tamper-evident — and the list of spans the hash removes stays at two, which is the
pressure this exists to relieve.
"""

import os
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from keel.check_ready import (
    _AMENDMENT_HEADING_RE,
    _mask_fenced,
    check_spec_ready,
    spec_hash,
    spec_hash_without_amendments,
)
from keel.cli import app
from keel.templates import templates_root
from tests.test_check_ready import READY_SPEC

NL = chr(10)

BASE = """# Spec — widget

- **Status:** ready (DoR passed)

## Numbered sections

### §1 Add the widget
Introduce the widget. **Acceptance criterion:** the widget exists and a unit test
asserts it returns a Widget instance.

## Pre-mortem certification

- **Reviewer:** review-panel (non-author)
- **Verdict:** {verdict}
{operator}- **Certification artifact:** `spec.premortem.md`
- **Date:** 2026-08-28
- **Failure modes considered & folded in:** none outstanding
"""

AMENDMENT = """
## Amendment

The currency normaliser is deferred to the next wave; nothing certified here changes.
"""

SECOND = """
## Amendment

And the report format waits on it, for the same reason.
"""


def _spec(tmp_path, *, tail='', verdict='CERTIFIED', operator='', body='Introduce the widget.'):
    (tmp_path / '.git').mkdir(exist_ok=True)
    spec = tmp_path / 'spec.md'
    text = BASE.format(verdict=verdict, operator=operator).replace('Introduce the widget.', body)
    spec.write_text(text + tail, encoding='utf-8')
    return spec


def _certify(spec, recorded):
    verdict = (
        'CONDITIONAL-CERTIFY' if 'Operator' in spec.read_text(encoding='utf-8') else 'CERTIFIED'
    )
    (spec.parent / 'spec.premortem.md').write_text(
        f'# saved pass{NL}{NL}PREMORTEM-VERDICT: {verdict}{NL}Spec-hash: {recorded}{NL}',
        encoding='utf-8',
    )


def _warns(spec):
    return {w.check for w in check_spec_ready(spec).warnings}


def test_an_amendment_over_intact_content_warns_w7_not_w5(tmp_path):
    spec = _spec(tmp_path)
    certified_hash = spec_hash(spec)
    spec.write_text(spec.read_text(encoding='utf-8') + AMENDMENT, encoding='utf-8')
    _certify(spec, certified_hash)
    warns = _warns(spec)
    assert 'W7' in warns and 'W5' not in warns


def test_a_second_amendment_keeps_the_guarantee(tmp_path):
    # The release discipline makes an amendment section the sanctioned form for EVERY
    # post-certification change, so a once-only mechanism reverts silently on the second one.
    spec = _spec(tmp_path)
    certified_hash = spec_hash(spec)
    spec.write_text(spec.read_text(encoding='utf-8') + AMENDMENT + SECOND, encoding='utf-8')
    _certify(spec, certified_hash)
    warns = _warns(spec)
    assert 'W7' in warns and 'W5' not in warns


def test_a_body_edit_alongside_an_amendment_still_warns_w5(tmp_path):
    spec = _spec(tmp_path)
    certified_hash = spec_hash(spec)
    edited = spec.read_text(encoding='utf-8').replace(
        'Introduce the widget.', 'Introduce the widget and the gadget.'
    )
    spec.write_text(edited + AMENDMENT, encoding='utf-8')
    _certify(spec, certified_hash)
    warns = _warns(spec)
    assert 'W5' in warns and 'W7' not in warns


def test_the_amendment_still_moves_the_canonical_hash(tmp_path):
    # The block is not a hole in the certification: `spec_hash` is unchanged, so the amendment's
    # own text is hashed and the record is tamper-evident.
    spec = _spec(tmp_path)
    before = spec_hash(spec)
    spec.write_text(spec.read_text(encoding='utf-8') + AMENDMENT, encoding='utf-8')
    assert spec_hash(spec) != before
    assert spec_hash_without_amendments(spec) == before


def test_the_operator_close_keeps_its_own_signal(tmp_path):
    # The DoR sheet calls the stale-certification warning the EXPECTED honest state of an
    # operator close, and the release discipline puts the discharging change in an amendment
    # section. Without this exclusion the new letter would eat a signal the method keeps.
    spec = _spec(
        tmp_path,
        verdict='CONDITIONAL-CERTIFY',
        operator='- **Operator:** A. Owner\n',
    )
    certified_hash = spec_hash(spec)
    spec.write_text(spec.read_text(encoding='utf-8') + AMENDMENT, encoding='utf-8')
    _certify(spec, certified_hash)
    warns = _warns(spec)
    assert 'W5' in warns and 'W7' not in warns
    message = next(w.message for w in check_spec_ready(spec).warnings if w.check == 'W5')
    assert 'operator' in message.lower()


def test_a_spec_with_no_amendment_is_unaffected(tmp_path):
    spec = _spec(tmp_path)
    _certify(spec, spec_hash(spec))
    assert 'W7' not in _warns(spec)
    assert 'W5' not in _warns(spec)


def test_a_mention_of_the_word_is_not_a_section(tmp_path):
    # Matched on the heading, never on a mention — the same discipline the truncation incident
    # taught: a backticked `## Amendment` in prose is content, not structure.
    spec = _spec(tmp_path, body='Introduce the widget, per the `## Amendment` convention.')
    _certify(spec, spec_hash(spec))
    assert spec_hash_without_amendments(spec) == spec_hash(spec)


# --- E7b: a declared body amendment is named in W5 ---------------------------------------------
# The method has no sanctioned form for editing a certified body, so the edit lands as W5 "certified
# against an earlier revision" — the same text an accidental drift gets. An `Edits sections:` line
# in an `## Amendment` records what the author says they edited. It is a declaration: the message
# says so, and nothing recomputes it (W7's "certified content intact" stays the only derived claim).

GADGET = """### §2 Add the gadget
Build the gadget.

"""

EDITING_AMENDMENT = """
## Amendment

Reworded the gadget after the pass.

- **Edits sections:** §2
"""


def _two_sections(tmp_path):
    spec = _spec(tmp_path)
    marker = '## Pre-mortem certification'
    text = spec.read_text(encoding='utf-8').replace(marker, GADGET + marker)
    spec.write_text(text, encoding='utf-8')
    return spec


def _w5_message(spec):
    return next(w.message for w in check_spec_ready(spec).warnings if w.check == 'W5')


def _edit_section_two(spec, tail):
    certified_hash = spec_hash(spec)
    edited = spec.read_text(encoding='utf-8').replace('Build the gadget.', 'Build the new gadget.')
    spec.write_text(edited + tail, encoding='utf-8')
    _certify(spec, certified_hash)


def test_a_declared_body_edit_is_named_in_w5(tmp_path):
    spec = _two_sections(tmp_path)
    _edit_section_two(spec, EDITING_AMENDMENT)
    warns = _warns(spec)
    assert 'W5' in warns and 'W7' not in warns
    message = _w5_message(spec)
    assert 'declared amendment' in message and '§2' in message
    assert 'not verified' in message and 'reviewer has not seen' in message
    assert 'earlier revision' not in message


def test_an_undeclared_body_edit_keeps_the_stale_certification_text(tmp_path):
    spec = _two_sections(tmp_path)
    _edit_section_two(spec, AMENDMENT)
    message = _w5_message(spec)
    assert 'earlier revision' in message and 'declared amendment' not in message


def test_a_declaration_with_no_amendment_edit_still_gives_w7(tmp_path):
    # Nothing certified changed, so W7's derived claim wins over a (here redundant) declaration.
    spec = _two_sections(tmp_path)
    certified_hash = spec_hash(spec)
    spec.write_text(spec.read_text(encoding='utf-8') + EDITING_AMENDMENT, encoding='utf-8')
    _certify(spec, certified_hash)
    warns = _warns(spec)
    assert 'W7' in warns and 'W5' not in warns


def test_the_declaration_is_read_from_any_amendment_span(tmp_path):
    spec = _two_sections(tmp_path)
    _edit_section_two(spec, AMENDMENT + EDITING_AMENDMENT.replace('§2', '§1, §2'))
    message = _w5_message(spec)
    assert '§1, §2' in message


def test_a_declaration_outside_an_amendment_section_is_not_read(tmp_path):
    spec = _two_sections(tmp_path)
    _edit_section_two(spec, '\n## Notes\n\n- **Edits sections:** §2\n')
    assert 'declared amendment' not in _w5_message(spec)


def test_an_operator_close_keeps_its_suffix_when_an_edit_is_declared(tmp_path):
    spec = _two_sections(tmp_path)
    text = spec.read_text(encoding='utf-8').replace(
        '- **Verdict:** CERTIFIED', '- **Verdict:** CONDITIONAL-CERTIFY\n- **Operator:** A. Owner'
    )
    spec.write_text(text, encoding='utf-8')
    _edit_section_two(spec, EDITING_AMENDMENT)
    message = _w5_message(spec)
    assert 'operator' in message.lower() and '§2' in message


# --- Amendment review subsection --------------------------------------------------------
# Inside `## Pre-mortem certification`, a subsection `### Amendment review — <date>, round <N>`
# records a certification pass on an amendment, following the Series review pattern.
# The Amendment review is part of the Pre-mortem certification section, which spec_hash excludes.

AMENDMENT_REVIEW_SECTION = """

### Amendment review — 2026-10-06, round 1

- **Amendment reviewer:** review-panel (non-author)
- **Amendment verdict:** CERTIFIED
- **Amendment artifact:** `spec.amendment-r1.md`
- **Edits sections:** §1

The latest dated amendment subsection supersedes earlier ones.
"""


def test_filled_amendment_review_leaves_spec_hash_unchanged(tmp_path):
    # The Amendment review subsection is part of the Pre-mortem certification section,
    # which spec_hash excludes. Adding it should not move the canonical hash.
    spec = _spec(tmp_path)
    before = spec_hash(spec)
    # Insert the Amendment review subsection before the closing separator of the
    # Pre-mortem certification section
    text = spec.read_text(encoding='utf-8')
    # Find the position of the closing separator after Series review
    series_end = text.find('### Series review')
    closing_sep = text.find('\n---', series_end)
    inserted = text[:closing_sep] + AMENDMENT_REVIEW_SECTION + text[closing_sep:]
    spec.write_text(inserted, encoding='utf-8')
    assert spec_hash(spec) == before
    # And verify it's part of the Pre-mortem certification section
    assert spec_hash_without_amendments(spec) == before


def test_amendment_review_subsection_does_not_affect_certification(tmp_path):
    # The Amendment review subsection is part of the Pre-mortem certification section,
    # which is excluded from the hash. Adding it should:
    # 1. Not change the hash (already tested above)
    # 2. Not prevent certification from working (B2 checks still pass)
    # 3. Not be scanned for Verdict lines (B1 only reads the first one)
    spec = _spec(tmp_path)
    certified_hash = spec_hash(spec)
    # Insert the Amendment review subsection
    text = spec.read_text(encoding='utf-8')
    series_end = text.find('### Series review')
    closing_sep = text.find('\n---', series_end)
    inserted = text[:closing_sep] + AMENDMENT_REVIEW_SECTION + text[closing_sep:]
    spec.write_text(inserted, encoding='utf-8')
    _certify(spec, certified_hash)
    warns = _warns(spec)
    # No W7 because the certified content is intact (the Amendment review is part of the
    # Pre-mortem certification section which is excluded from the hash)
    assert 'W7' not in warns and 'W5' not in warns


# --- the template's own Edits sections field is read by W5 -----------------------------------
# `### Amendment review` inside the certification carries an `Edits sections:` field. W5 reads that
# field (the latest subsection) as well as an `## Amendment` span, so an author who fills the
# template's own field gets the declared-amendment message and not the generic one.

_EDITS_FIELD_RE = re.compile(r'(?m)^- \*\*Edits sections:\*\*.*$')


def _template_amendment_review(edits=None):
    """The template's own `### Amendment review` subsection, its Edits field filled when given."""
    template = (templates_root() / 'spec-template.md').read_text(encoding='utf-8')
    start = template.index('### Amendment review')
    block = template[start : template.index(NL + '### Amendments', start)]
    if edits is None:
        return block
    block, count = _EDITS_FIELD_RE.subn(f'- **Edits sections:** {edits}', block)
    assert count == 1
    return block


def _edit_section_two_in_cert(spec, review):
    """Certify, edit section 2 afterwards, then record `review` at the end of the certification."""
    certified_hash = spec_hash(spec)
    edited = spec.read_text(encoding='utf-8').replace('Build the gadget.', 'Build the new gadget.')
    spec.write_text(edited.rstrip(NL) + NL + NL + review, encoding='utf-8')
    _certify(spec, certified_hash)


def test_the_templates_own_edits_field_is_named_in_w5(tmp_path):
    spec = _two_sections(tmp_path)
    _edit_section_two_in_cert(spec, _template_amendment_review('§2'))
    message = _w5_message(spec)
    assert 'declared amendment' in message and '§2' in message
    assert 'earlier revision' not in message


def test_the_templates_unfilled_edits_field_declares_nothing(tmp_path):
    spec = _two_sections(tmp_path)
    _edit_section_two_in_cert(spec, _template_amendment_review())
    message = _w5_message(spec)
    assert 'earlier revision' in message and 'declared amendment' not in message


def test_only_the_latest_amendment_review_declares_edits(tmp_path):
    spec = _two_sections(tmp_path)
    first = _template_amendment_review('§1')
    second = _template_amendment_review('§2').replace('round <N>', 'round 2')
    _edit_section_two_in_cert(spec, first + NL + NL + second)
    message = _w5_message(spec)
    assert '§2' in message and '§1' not in message


# --- what clears W5 and W7 (SW70a) -----------------------------------------------------------
# W7 used to end "The reviewer has not seen it (B2)", which read as if recording a reading of the
# amendment would clear it; the author of keel's own 0.25.0 spec wrote that into the spec. What
# clears either warning is a saved pass recording the current `Spec-hash`: the certification's, or
# the one the latest amendment review names (SW70b, below). A review that only records does not.


def _amended_with_review(tmp_path):
    spec = _spec(tmp_path)
    _certify(spec, spec_hash(spec))
    text = spec.read_text(encoding='utf-8') + AMENDMENT_REVIEW_SECTION + AMENDMENT
    spec.write_text(text, encoding='utf-8')
    return spec


def _w7_message(spec):
    return ' '.join(
        next(w.message for w in check_spec_ready(spec).warnings if w.check == 'W7').split()
    )


def test_w7_names_what_clears_it(tmp_path):
    message = _w7_message(_amended_with_review(tmp_path))
    assert re.search(r'current `?Spec-hash', message), message
    assert 'Amendment review' in message, message


def test_a_pass_recording_the_current_hash_clears_w7(tmp_path):
    spec = _amended_with_review(tmp_path)
    _certify(spec, spec_hash(spec))
    assert not {'W5', 'W7'} & _warns(spec)


def test_after_a_recertifying_pass_a_later_amendment_edit_reads_as_w5(tmp_path):
    spec = _amended_with_review(tmp_path)
    _certify(spec, spec_hash(spec))
    spec.write_text(spec.read_text(encoding='utf-8') + SECOND, encoding='utf-8')
    warns = _warns(spec)
    assert 'W5' in warns and 'W7' not in warns


def _sheet_line(name, check):
    text = (templates_root() / name).read_text(encoding='utf-8')
    return next(line for line in text.splitlines() if line.startswith(f'{check} (warn)'))


def test_the_sheets_w5_and_w7_lines_say_what_clears_them():
    for name in ('definition-of-ready.md', 'core/definition-of-ready.md'):
        w5, w7 = _sheet_line(name, 'W5'), _sheet_line(name, 'W7')
        for line in (w5, w7):
            assert re.search(r'current `?Spec-hash', line), (name, line)
        assert 'Amendment review' in w5 + w7, name
        assert 'recertif' in (w5 + w7).lower(), name


# --- a saved amendment review clears W5 and W7 (SW70b) ----------------------------------------
# The latest `### Amendment review` covers the current spec when its verdict and the saved pass's
# last verdict line are CERTIFIED, its reviewer is named and the pass records the current
# `Spec-hash`. Anything less, or anything that cannot be read, leaves the warning as it is.

REVIEW = """
### Amendment review — 2026-10-06, round 1

- **Amendment reviewer:** {reviewer}
- **Amendment verdict:** {verdict}
- **Amendment artifact:** `spec.amendment-r1.md`
"""

# The change made after the certification, and the warning it raises with no review recorded.
SHAPES = {'pure-addition': 'W7', 'declared-edit': 'W5', 'undeclared-edit': 'W5'}
every_shape = pytest.mark.parametrize('shape', list(SHAPES))


def _review(reviewer='review-panel (non-author)', verdict='CERTIFIED'):
    return REVIEW.format(reviewer=reviewer, verdict=verdict)


def _ready(tmp_path):
    """READY_SPEC naming its certification artifact, so only the hash warnings are in play."""
    (tmp_path / '.git').mkdir()
    reviewer = '- **Reviewer:** review-panel (non-author)'
    named = f'{reviewer}{NL}- **Certification artifact:** `spec.premortem.md`'
    spec = tmp_path / 'spec.md'
    spec.write_text(READY_SPEC.replace(reviewer, named), encoding='utf-8')
    return spec


def _changed_after_certification(tmp_path, shape, review, *, operator=False):
    """Certify, make the change `shape` names, and record `review` at the end of the section."""
    spec = _ready(tmp_path)
    if operator:
        text = spec.read_text(encoding='utf-8').replace(
            '- **Verdict:** CERTIFIED',
            '- **Verdict:** CONDITIONAL-CERTIFY\n- **Operator:** A. Owner',
        )
        spec.write_text(text, encoding='utf-8')
    certified_hash = spec_hash(spec)
    text = spec.read_text(encoding='utf-8')
    if shape != 'pure-addition':
        assert 'Expose the widget.' in text
        text = text.replace('Expose the widget.', 'Expose the new widget.')
    tail = {'pure-addition': AMENDMENT, 'declared-edit': EDITING_AMENDMENT}.get(shape, '')
    spec.write_text(text + review + tail, encoding='utf-8')
    _certify(spec, certified_hash)
    return spec


def _save_amendment_pass(spec, verdicts=('CERTIFIED',), *, recorded=None):
    """The amendment review's saved pass; an empty `recorded` leaves the `Spec-hash:` line out."""
    recorded = spec_hash(spec) if recorded is None else recorded
    lines = [f'Spec-hash: {recorded}'] if recorded else []
    lines += ['', '# saved amendment pass', *(f'PREMORTEM-VERDICT: {v}' for v in verdicts)]
    (spec.parent / 'spec.amendment-r1.md').write_text(NL.join(lines) + NL, encoding='utf-8')


def _assert_stays(spec, shape):
    assert _warns(spec) & {'W5', 'W7'} == {SHAPES[shape]}
    assert check_spec_ready(spec).passed


@every_shape
def test_a_spec_changed_again_after_the_review_warns(tmp_path, shape):
    spec = _changed_after_certification(tmp_path, shape, _review())
    _save_amendment_pass(spec)
    spec.write_text(spec.read_text(encoding='utf-8') + SECOND, encoding='utf-8')
    _assert_stays(spec, shape)


@every_shape
@pytest.mark.parametrize('recorded', ['0' * 64, ''], ids=['another-hash', 'no-hash'])
def test_a_pass_not_recording_the_current_hash_clears_nothing(tmp_path, shape, recorded):
    spec = _changed_after_certification(tmp_path, shape, _review())
    _save_amendment_pass(spec, recorded=recorded)
    _assert_stays(spec, shape)


@every_shape
def test_a_review_naming_an_absent_file_clears_nothing(tmp_path, shape):
    _assert_stays(_changed_after_certification(tmp_path, shape, _review()), shape)


@every_shape
@pytest.mark.parametrize(
    'verdicts',
    [('NEEDS-REVISION',), ('CONDITIONAL-CERTIFY',), ('CERTIFIED', 'NEEDS-REVISION'), ()],
    ids=['needs-revision', 'conditional', 'last-line-wins', 'no-verdict-line'],
)
def test_a_pass_whose_last_verdict_is_not_certified_clears_nothing(tmp_path, shape, verdicts):
    spec = _changed_after_certification(tmp_path, shape, _review())
    _save_amendment_pass(spec, verdicts)
    _assert_stays(spec, shape)


@every_shape
@pytest.mark.parametrize('verdict', ['not yet reviewed', 'CONDITIONAL-CERTIFY', ''])
def test_a_recorded_verdict_other_than_certified_clears_nothing(tmp_path, shape, verdict):
    spec = _changed_after_certification(tmp_path, shape, _review(verdict=verdict))
    _save_amendment_pass(spec)
    _assert_stays(spec, shape)


@every_shape
def test_a_review_with_no_reviewer_clears_nothing(tmp_path, shape):
    spec = _changed_after_certification(tmp_path, shape, _review(reviewer=''))
    _save_amendment_pass(spec)
    _assert_stays(spec, shape)


@every_shape
def test_a_later_unfilled_review_is_the_one_read(tmp_path, shape):
    unfilled = _review(reviewer='', verdict='not yet reviewed').replace('round 1', 'round 2')
    unfilled = unfilled.replace('`spec.amendment-r1.md`', '')
    spec = _changed_after_certification(tmp_path, shape, _review() + unfilled)
    _save_amendment_pass(spec)
    _assert_stays(spec, shape)


@every_shape
def test_a_review_inside_a_fence_clears_nothing(tmp_path, shape):
    review = NL + '```markdown' + _review() + '```' + NL
    spec = _changed_after_certification(tmp_path, shape, review)
    _save_amendment_pass(spec)
    _assert_stays(spec, shape)


def test_a_review_outside_the_certification_section_clears_nothing(tmp_path):
    spec = _changed_after_certification(tmp_path, 'pure-addition', '')
    spec.write_text(spec.read_text(encoding='utf-8') + _review(), encoding='utf-8')
    _save_amendment_pass(spec)
    _assert_stays(spec, 'pure-addition')


@every_shape
def test_a_pass_that_cannot_be_read_clears_nothing(tmp_path, shape, monkeypatch):
    spec = _changed_after_certification(tmp_path, shape, _review())
    _save_amendment_pass(spec)
    read_text = Path.read_text

    def refuse(path, *args, **kwargs):
        if path.name == 'spec.amendment-r1.md':
            raise PermissionError(path.name)
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'read_text', refuse)
    _assert_stays(spec, shape)


_STALE = (
    'WARN: the artifact was certified against an earlier revision of this spec '
    '(Spec-hash mismatch) — re-run the pass on the current spec, or accept knowingly (B2).'
)
_DECLARED = (
    'WARN: the spec hash changed by a declared amendment editing §2 — the reviewer has not seen '
    'those sections as edited. The declaration is recorded, not verified: re-run the pass on the '
    'current spec, or accept knowingly (B2).'
)
_OPERATOR_SUFFIX = (
    ' On an operator-accepted CONDITIONAL-CERTIFY this mismatch is the expected state — a '
    'condition discharged after the pass (the operator close, definition-of-ready.md Part B).'
)


@every_shape
def test_an_operator_close_keeps_w5_with_a_covering_review(tmp_path, shape):
    spec = _changed_after_certification(tmp_path, shape, _review(), operator=True)
    _save_amendment_pass(spec)
    assert _warns(spec) & {'W5', 'W7'} == {'W5'}
    text = _DECLARED if shape == 'declared-edit' else _STALE
    assert _w5_message(spec) == text + _OPERATOR_SUFFIX


def test_w11_reads_the_certification_pass_with_a_covering_review(tmp_path):
    spec = _changed_after_certification(tmp_path, 'pure-addition', _review())
    _save_amendment_pass(spec)
    for name, count in (('spec.premortem.md', 2), ('spec.amendment-r1.md', 7)):
        saved = spec.parent / name
        saved.write_text(
            saved.read_text(encoding='utf-8') + f'Unverified-offline: {count}{NL}', encoding='utf-8'
        )
    (message,) = [w.message for w in check_spec_ready(spec).warnings if w.check == 'W11']
    assert 'Unverified-offline: 2 ' in message


# A later review the gate does not read as a subsection of its own, or a second line of one of the
# three fields it reads: either way the latest review says two things.
_SECOND_LINES = {
    'verdict-in-the-list': '- **Amendment verdict:** NEEDS-REVISION\n',
    'verdict-as-a-plain-line': '\nAmendment verdict: NEEDS-REVISION\n',
    'artifact': '- **Amendment artifact:** `spec.amendment-r2.md`\n',
    'reviewer': '- **Amendment reviewer:** another reviewer (non-author)\n',
    **{
        name: f'\n{marker}Amendment review — round 2\n\n- **Amendment verdict:** NEEDS-REVISION\n'
        for name, marker in (
            ('deeper-heading', '#### '),
            ('indented-heading', ' ### '),
            ('unspaced-heading', '###'),
        )
    },
    # A label that qualifies the field's name, here with a parenthesis, is one more line of it.
    'qualified-verdict': '- **Amendment verdict (round 2):** NEEDS-REVISION\n',
    'qualified-artifact': '- **Amendment artifact (round 2):** `spec.amendment-r2.md`\n',
    'qualified-reviewer': '- **Amendment reviewer** (round 2): another reviewer\n',
}


@every_shape
@pytest.mark.parametrize('second', list(_SECOND_LINES))
def test_a_field_written_twice_clears_nothing(tmp_path, shape, second):
    review = _review() + _SECOND_LINES[second]
    spec = _changed_after_certification(tmp_path, shape, review)
    _save_amendment_pass(spec)
    (spec.parent / 'spec.amendment-r2.md').write_text(
        f'Spec-hash: {spec_hash(spec)}{NL}{NL}PREMORTEM-VERDICT: NEEDS-REVISION{NL}',
        encoding='utf-8',
    )
    _assert_stays(spec, shape)


@every_shape
@pytest.mark.parametrize(
    'heading',
    ['### Amendment re-review', '### **Amendment review** r2', '### Second amendment review'],
)
def test_a_later_review_titled_another_way_clears_nothing(tmp_path, shape, heading):
    later = _review().replace('### Amendment review', heading)
    assert heading in later
    spec = _changed_after_certification(tmp_path, shape, _review() + later)
    _save_amendment_pass(spec)
    _assert_stays(spec, shape)


# A later subsection that writes an `Amendment verdict:` line is a review, whatever its title.
@every_shape
@pytest.mark.parametrize(
    'heading', ['### Amendment pass — round 2', '### Second pass'], ids=['amendment', 'neither']
)
@pytest.mark.parametrize(
    'label', ['Amendment verdict', 'Amendment verdict (round 2)'], ids=['plain', 'qualified']
)
def test_a_later_subsection_writing_a_verdict_clears_nothing(tmp_path, shape, heading, label):
    later = f'{NL}{heading}{NL}{NL}- **{label}:** NEEDS-REVISION{NL}'
    spec = _changed_after_certification(tmp_path, shape, _review() + later)
    _save_amendment_pass(spec)
    _assert_stays(spec, shape)


def _assert_clears(spec):
    result = CliRunner().invoke(app, ['check-ready', str(spec)])
    assert result.exit_code == 0, (result.output, result.exception)
    assert not {'W5', 'W7'} & _warns(spec)


@every_shape
def test_a_saved_certified_pass_on_the_current_spec_clears(tmp_path, shape):
    spec = _changed_after_certification(tmp_path, shape, _review())
    _save_amendment_pass(spec)
    _assert_clears(spec)
    # Only the fire goes: the certification is still the candidate the ledger counts.
    probes = {probe.check: probe for probe in check_spec_ready(spec).probes}
    check = SHAPES[shape]
    assert (probes[check].candidates, probes[check].fired) == (1, 0)


@every_shape
def test_trailing_prose_and_the_last_verdict_line_are_read(tmp_path, shape):
    review = _review(verdict='CERTIFIED (round 2; one advisory left)')
    review = review.replace('### Amendment review', '### AMENDMENT REVIEW')
    review = review.replace('`spec.amendment-r1.md`', '`spec.amendment-r1.md`, after round 0')
    spec = _changed_after_certification(tmp_path, shape, review)
    _save_amendment_pass(spec, ('NEEDS-REVISION', 'CERTIFIED, with one advisory'))
    _assert_clears(spec)


@every_shape
def test_the_latest_review_clears_after_an_unfilled_one(tmp_path, shape):
    unfilled = _review(reviewer='', verdict='not yet reviewed').replace('round 1', 'round 0')
    spec = _changed_after_certification(tmp_path, shape, unfilled + _review())
    _save_amendment_pass(spec)
    _assert_clears(spec)


@every_shape
def test_the_templates_own_review_fields_clear_when_filled(tmp_path, shape):
    block = _template_amendment_review('none')
    for field, value in (
        ('Amendment reviewer', 'review-panel (non-author)'),
        ('Amendment verdict', 'CERTIFIED'),
        ('Amendment artifact', '`spec.amendment-r1.md`'),
    ):
        block, count = re.subn(rf'(?m)^- \*\*{field}:\*\*.*$', f'- **{field}:** {value}', block)
        assert count == 1, field
    block = block.replace('<date>', '2026-10-06').replace('<N>', '1')
    block = re.sub(r'(?m)^- \*\*State reviewed:\*\*.*\n', '', block)
    spec = _changed_after_certification(tmp_path, shape, NL + block)
    _save_amendment_pass(spec)
    _assert_clears(spec)


@every_shape
def test_the_pass_is_named_from_the_repository_root(tmp_path, shape):
    review = _review().replace('`spec.', '`docs/design/spec.')
    spec = _changed_after_certification(tmp_path, shape, review)
    folder = tmp_path / 'docs' / 'design'
    folder.mkdir(parents=True)
    (tmp_path / 'spec.premortem.md').rename(folder / 'spec.premortem.md')
    spec = spec.rename(folder / 'spec.md')
    text = spec.read_text(encoding='utf-8')
    assert text.count('`spec.premortem.md`') == 1
    text = text.replace('`spec.premortem.md`', '`docs/design/spec.premortem.md`')
    spec.write_text(text, encoding='utf-8')
    _save_amendment_pass(spec)
    _assert_clears(spec)


@every_shape
@pytest.mark.parametrize('written', [str.upper, '`{}`'.format], ids=['upper-case', 'backticked'])
def test_the_recorded_hash_is_read_in_either_form(tmp_path, shape, written):
    spec = _changed_after_certification(tmp_path, shape, _review())
    recorded = written(spec_hash(spec))
    assert recorded != spec_hash(spec)
    _save_amendment_pass(spec, recorded=recorded)
    _assert_clears(spec)


@every_shape
def test_an_operator_line_under_a_certified_verdict_still_clears(tmp_path, shape):
    spec = _changed_after_certification(tmp_path, shape, _review())
    text = spec.read_text(encoding='utf-8')
    verdict = '- **Verdict:** CERTIFIED'
    assert text.count(verdict) == 1
    text = text.replace(verdict, f'{verdict}{NL}- **Operator:** A. Owner')
    spec.write_text(text, encoding='utf-8')
    _save_amendment_pass(spec)
    _assert_clears(spec)


def _series(*named):
    lines = [f'- **Series artifact:** {name}{NL}' for name in named]
    return f'{NL}### Series review{NL}{NL}' + ''.join(lines)


@every_shape
def test_a_later_subsection_with_no_verdict_line_changes_nothing(tmp_path, shape):
    later = f'{NL}### Amendment pass — round 2{NL}{NL}A note on the amendment verdict.{NL}'
    spec = _changed_after_certification(tmp_path, shape, _review() + later)
    _save_amendment_pass(spec)
    _assert_clears(spec)


@every_shape
@pytest.mark.parametrize(
    'named',
    [
        ['spec.amendment-r1.md'],
        ['`./spec.amendment-r1.md`, one pass'],
        ['spec.series-premortem.md', 'spec.amendment-r1.md'],
    ],
    ids=['same-spelling', 'dot-slash', 'second-line'],
)
def test_the_series_reviews_file_is_not_an_amendment_pass(tmp_path, shape, named):
    spec = _changed_after_certification(tmp_path, shape, _series(*named) + _review())
    _save_amendment_pass(spec)
    _assert_stays(spec, shape)


@every_shape
@pytest.mark.parametrize(
    'series',
    ['', _series(''), _series('spec.series-premortem.md'), _series('absent.md')],
    ids=['no-series-review', 'empty-field', 'another-file', 'absent-file'],
)
def test_a_series_review_of_another_file_or_none_still_clears(tmp_path, shape, series):
    spec = _changed_after_certification(tmp_path, shape, series + _review())
    _save_amendment_pass(spec)
    (spec.parent / 'spec.series-premortem.md').write_text(
        (spec.parent / 'spec.amendment-r1.md').read_text(encoding='utf-8'), encoding='utf-8'
    )
    _assert_clears(spec)


def test_a_comparison_the_system_cannot_make_leaves_the_warning(tmp_path, monkeypatch):
    series = _series('spec.series-premortem.md')
    spec = _changed_after_certification(tmp_path, 'pure-addition', series + _review())
    _save_amendment_pass(spec)
    (spec.parent / 'spec.series-premortem.md').write_text('another pass', encoding='utf-8')

    def refuse(*_args):
        raise OSError('refused')

    monkeypatch.setattr(os.path, 'samefile', refuse)
    _assert_stays(spec, 'pure-addition')


@every_shape
@pytest.mark.parametrize(
    'label',
    [
        'Amendment verdict source',
        'Amendment reviewer model',
        'Amendment verdicts',
        "Amendment reviewer's note",
        'Amendment reviewer\u2019s note',
        'Amendment artifact hash',
    ],
)
@pytest.mark.parametrize(
    'where', ['', '### Amendment pass — round 2'], ids=['in-the-review', 'later-subsection']
)
def test_another_label_that_begins_with_a_field_name_counts_for_nothing(
    tmp_path, shape, label, where
):
    line = f'{NL}{where}{NL}{NL}- **{label}:** NEEDS-REVISION{NL}'
    spec = _changed_after_certification(tmp_path, shape, _review() + line)
    _save_amendment_pass(spec)
    _assert_clears(spec)


def test_a_hard_link_to_the_series_file_is_the_same_file(tmp_path):
    series = _series('spec.series-premortem.md')
    spec = _changed_after_certification(tmp_path, 'pure-addition', series + _review())
    _save_amendment_pass(spec)
    amendment = spec.parent / 'spec.amendment-r1.md'
    try:
        os.link(amendment, spec.parent / 'spec.series-premortem.md')
    except OSError:
        pytest.skip('this file system makes no hard link')
    _assert_stays(spec, 'pure-addition')


def test_a_qualified_verdict_label_is_not_a_second_b1_verdict(tmp_path):
    spec = _ready(tmp_path)
    verdict = '- **Verdict:** CERTIFIED'
    earlier = f'{verdict}{NL}- **Verdict (round 1):** NEEDS-REVISION'
    text = spec.read_text(encoding='utf-8').replace(verdict, earlier)
    spec.write_text(text, encoding='utf-8')
    assert 'B1' not in {v.check for v in check_spec_ready(spec).violations}


_WHAT_CLEARS = (
    'A certification artifact that records the current `Spec-hash` clears this, and so does a '
    "CERTIFIED pass that is not the series review's and records it, named as the "
    '`Amendment artifact:` of the latest '
    "`### Amendment review`, with that review's `Amendment verdict:` CERTIFIED and its "
    '`Amendment reviewer:` filled.'
)


@every_shape
def test_w5_and_w7_end_with_what_clears_them(tmp_path, shape):
    spec = _changed_after_certification(tmp_path, shape, '')
    (message,) = [w.message for w in check_spec_ready(spec).warnings if w.check == SHAPES[shape]]
    if shape == 'pure-addition':
        assert message.endswith(f'The reviewer has not seen it (B2). {_WHAT_CLEARS}'), message
    else:
        text = _DECLARED if shape == 'declared-edit' else _STALE
        assert message == f'{text} {_WHAT_CLEARS}'


def test_the_sheets_w5_line_names_the_two_records():
    for name in ('definition-of-ready.md', 'core/definition-of-ready.md'):
        assert (
            "Cleared by an artifact recording the current `Spec-hash`: the certification's or, "
            'that close aside, a CERTIFIED `Amendment artifact:` of the latest '
            '`### Amendment review`; after a recertifying pass'
        ) in _sheet_line(name, 'W5'), name
    for check in ('W5', 'W7'):
        assert _sheet_line('definition-of-ready.md', check) == _sheet_line(
            'core/definition-of-ready.md', check
        )


# --- the walk in `declared_amendment_edits` over a file whose last line masks to nothing --------
# Fence masking drops a last line that is empty once masked, so the masked view has one line less
# than the file when it ends in a blank line or in the closing line of a fence.

NOTES = '\n## Notes\n\nA note.\n'


@pytest.mark.parametrize(
    'ending',
    ['', '\n', '\n\n', '\n## Notes\n\n```text\nexample\n```\n'],
    ids=['one-newline', 'two-newlines', 'three-newlines', 'closing-fence'],
)
def test_an_edited_body_reads_w5_however_the_file_ends(tmp_path, ending):
    (tmp_path / '.git').mkdir()
    reviewer = '- **Reviewer:** review-panel (non-author)'
    spec = tmp_path / 'spec.md'
    spec.write_text(
        READY_SPEC.replace(
            reviewer, f'{reviewer}\n- **Certification artifact:** `spec.premortem.md`'
        )
        + ending,
        encoding='utf-8',
    )
    _edit_body(spec)
    result = CliRunner().invoke(app, ['check-ready', str(spec)])
    assert result.exit_code == 0, (result.output, result.exception)
    assert 'W5' in _warns(spec)


def _edit_body(spec):
    certified_hash = spec_hash(spec)
    text = spec.read_text(encoding='utf-8')
    assert 'Introduce' in text
    spec.write_text(text.replace('Introduce', 'Rework'), encoding='utf-8')
    _certify(spec, certified_hash)


def test_the_hash_of_a_spec_ending_in_a_blank_line_is_the_one_0_27_1_printed(tmp_path):
    # The last section is hashed, so a mask that kept the final blank line would move this hash
    # and void every `Spec-hash:` recorded for such a spec.
    spec = _spec(tmp_path, tail=NOTES + '\n')
    assert spec_hash(spec) == 'bcb9f9de1c5fed79a56834de1e3dcd29013793315301bbbe9ff8e088c96f9ecc'


# --- the amendment scaffold the template ships (SW69b) ---------------------------------------
# The scaffold is a fenced block at the end of the certification section, copied out when the first
# amendment is written. Both the section and the block are read from the shipped template, so the
# documented form cannot drift from the one the gate reads.

_SCAFFOLD_RE = re.compile(r'(?ms)^```markdown\n(## Amendments\n.*?)^```$')


def test_the_template_ships_no_live_amendments_heading():
    template = (templates_root() / 'spec-template.md').read_text(encoding='utf-8')
    assert _SCAFFOLD_RE.search(template), 'spec-template.md ships no fenced amendment block'
    assert _AMENDMENT_HEADING_RE.search(_mask_fenced(template)) is None


def _certified_with_the_scaffold(tmp_path):
    """A certified spec whose certification section is the stamped template's, block included.

    The body is READY_SPEC's: the template's own body is all placeholders. The fields above the
    block are filled as an author would fill them.
    """
    (tmp_path / '.git').mkdir()
    spec = tmp_path / 'spec.md'
    result = CliRunner().invoke(app, ['new-spec', str(spec)])
    assert result.exit_code == 0, result.output
    stamped = spec.read_text(encoding='utf-8')
    certification = stamped[stamped.index(NL + '## Pre-mortem certification') :]
    found = _SCAFFOLD_RE.search(certification)
    assert found, 'spec-template.md ships no fenced amendment block'
    fields, fence, rest = certification.partition(found.group(0))
    fields = re.sub(r'(?m)^- \*\*(Operator|Base):\*\*.*\n', '', fields)
    fields = re.sub(r'(?m)^(- \*\*[^*\n]+:\*\*) <.*>$', r'\1 none', fields)
    for old, new in (
        ('- **Reviewer:**', '- **Reviewer:** review-panel (non-author)'),
        ('- **Verdict:** not yet certified', '- **Verdict:** CERTIFIED'),
        ('- **Certification artifact:** none', '- **Certification artifact:** `spec.premortem.md`'),
        ('— <date>, round <N>', '— 2026-01-01, round 1'),
    ):
        assert fields.count(old) == 1, old
        fields = fields.replace(old, new)
    body = READY_SPEC[: READY_SPEC.index('## Pre-mortem certification')]
    spec.write_text(body + fields.lstrip(NL) + fence + rest, encoding='utf-8')
    _certify(spec, spec_hash(spec))
    assert not {'W5', 'W7'} & _warns(spec)
    return spec, found.group(1)


def _filled_fields(block, edits):
    """Every placeholder of the block filled but its last, the amendment's own text."""
    for placeholder, value in (
        ('<n>', '1'),
        ('<date>', '2026-01-02'),
        ('<each edited section as §N, or none>', edits),
        ('<the run, report or line that motivates it>', 'a failing run'),
        ('<before or after that evidence>', 'after'),
    ):
        assert block.count(placeholder) == 1, placeholder
        block = block.replace(placeholder, value)
    return block


def _filled(block, edits):
    placeholder = '<what changes, with its acceptance criterion.>'
    block = _filled_fields(block, edits)
    assert block.count(placeholder) == 1, placeholder
    return block.replace(
        placeholder,
        'The widget gains a name. **Acceptance criterion:** `make()` returns a named widget.',
    )


def _check_amended(spec, block):
    spec.write_text(spec.read_text(encoding='utf-8') + NL + block, encoding='utf-8')
    result = CliRunner().invoke(app, ['check-ready', str(spec)])
    assert result.exit_code == 0, (result.output, result.exception)


def test_the_copied_amendment_block_reads_as_w7(tmp_path):
    spec, block = _certified_with_the_scaffold(tmp_path)
    _check_amended(spec, _filled(block, 'none'))
    warns = _warns(spec)
    assert 'W7' in warns and 'W5' not in warns


def test_the_copied_block_names_a_declared_body_edit_in_w5(tmp_path):
    spec, block = _certified_with_the_scaffold(tmp_path)
    text = spec.read_text(encoding='utf-8')
    assert 'Introduce' in text
    spec.write_text(text.replace('Introduce', 'Rework'), encoding='utf-8')
    _check_amended(spec, _filled(block, '§1'))
    assert 'declared amendment editing §1 ' in _w5_message(spec)


def test_the_blocks_last_placeholder_left_as_shipped_fails_a3(tmp_path):
    spec, block = _certified_with_the_scaffold(tmp_path)
    amended = spec.read_text(encoding='utf-8') + NL + _filled_fields(block, 'none')
    spec.write_text(amended, encoding='utf-8')
    result = CliRunner().invoke(app, ['check-ready', str(spec)])
    assert result.exit_code == 1, result.output
    violations = check_spec_ready(spec).violations
    assert [v.check for v in violations] == ['A3'], violations
    assert 'with its acceptance criterion' in violations[0].message


@every_shape
def test_a_retraction_after_a_closed_list_fence_is_read(tmp_path, shape):
    sample = f'{NL}- ```{NL}  a sample{NL}  ```{NL}'
    later = f'{NL}### Second pass{NL}{NL}- **Amendment verdict:** NEEDS-REVISION{NL}'
    spec = _changed_after_certification(tmp_path, shape, _review() + sample + later)
    _save_amendment_pass(spec)
    _assert_stays(spec, shape)


# What follows the field's name, spaces and asterisks aside: punctuation, a digit, or a word that
# begins with `round`.
_ROUND_LABELS = [
    ' — round 2',
    ' [round 2]',
    ', round 2',
    ' round 2',
    '** - Round 2',
    ' 2',
    ' rounds 1-2',
    ' round2',
    " 'round 2'",
    ' _(round 2)_',
]


@pytest.mark.parametrize('qualifier', _ROUND_LABELS)
@pytest.mark.parametrize('name', ['verdict', 'artifact', 'reviewer'])
def test_a_label_that_goes_on_past_the_name_is_one_more_line_of_its_field(
    tmp_path, name, qualifier
):
    line = f'- **Amendment {name}{qualifier}:** NEEDS-REVISION{NL}'
    spec = _changed_after_certification(tmp_path, 'pure-addition', _review() + line)
    _save_amendment_pass(spec)
    _assert_stays(spec, 'pure-addition')


@pytest.mark.parametrize('qualifier', _ROUND_LABELS)
def test_a_later_subsection_writing_a_qualified_verdict_is_a_review(tmp_path, qualifier):
    line = f'- **Amendment verdict{qualifier}:** NEEDS-REVISION{NL}'
    later = f'{NL}### Second pass{NL}{NL}{line}'
    spec = _changed_after_certification(tmp_path, 'pure-addition', _review() + later)
    _save_amendment_pass(spec)
    _assert_stays(spec, 'pure-addition')


def test_a_word_after_a_bold_name_counts_for_nothing(tmp_path):
    line = f'- **Amendment verdict** source: NEEDS-REVISION{NL}'
    spec = _changed_after_certification(tmp_path, 'pure-addition', _review() + line)
    _save_amendment_pass(spec)
    _assert_clears(spec)
