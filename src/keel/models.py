"""Result types returned by keel gates."""

from collections.abc import Iterable
from dataclasses import dataclass

# The closed catalogue of check ids a finding may name (T0.1), in three catalogues.
# `DOR_CHECK_IDS` is the Definition-of-Ready gate's (`check-ready`, the 2->3 boundary);
# `DECOMPOSE_CHECK_IDS` is the Decompose exit gate's (`decompose-check`, the 3->4 boundary), which
# reads an artifact that does not exist when the DoR gate runs; `DESIGN_CHECK_IDS` is the design
# page's (`check-design`), which is read before there is a spec. They are kept apart because each
# gate's reference block, positive-control corpus and candidate counts are per gate: folding the
# D-letters into the DoR sheet would put a check in a contract that never runs it.
#
# A0-A9, A11-A13, A15 and R1 are Part A's structural checks, B1/B2 the certification pair, W1-W13
# the warnings:
#   W1 kit skew or an unstamped spec · W2 header Status currency · W3 basename expansion
#   W4 B2's adoption nudge (no artifact named) · W5 B2's spec-hash mismatch
#   W6 a fold-ledger row whose snippet resolves at one other line — repairable drift
#   W7 the hash moved by a DECLARED amendment; the certified content itself is intact
#   W8 a criterion's grep scope covers a path another section declares it creates
#   W9 a CONDITIONAL-CERTIFY's `### Conditions` row whose Status is not met or waived
#   W10 the certification's recorded `Base:` commit is no longer an ancestor of HEAD
#   W11 a CERTIFIED pass's saved `Unverified-offline: N` count is above zero
#   W12 a `../` path that failed from a linked worktree resolved beside its main worktree
#   W13 a `## Close-out acts` row whose owner act sits on a manifest PR's (an agent's) step
# The two W4/W5 letters are new: B2's warnings were unlettered, and an uncountable warning can
# neither be measured nor defended. A13 is the requirements ledger: a spec that declares a
# register accounts for every order in it, and DEVIATED is the one disposition a session cannot
# write for itself. A15 is the design page: a spec that names one is held to the page's P1-P6, each
# named in the finding's text, and waits for the owner's answers. A7 keeps its letter but only
# warns since 0.22.0 (docs/evidence.md's pre-registered demotion). The letters in
# `RETIRED_CHECK_IDS` are never reused. An id added here is paid for: tests/test_check_budget.py.
DOR_CHECK_IDS = frozenset(
    {
        'A0',
        'A1',
        'A2',
        'A3',
        'A4',
        'A5',
        'A6',
        'A7',
        'A8',
        'A9',
        'A11',
        'A12',
        'A13',
        'A15',
        'R1',
        'B1',
        'B2',
        'W1',
        'W2',
        'W3',
        'W4',
        'W5',
        'W6',
        'W7',
        'W8',
        'W9',
        'W10',
        'W11',
        'W12',
        'W13',
    }
)
# Checks retired from the DoR gate (docs/evidence.md, 2026-10-19): A10 and A14 never fired in the
# field. Their letters are not reused, are not live in `DOR_CHECK_IDS` and are not pre-registered in
# docs/evidence.md; tests/test_check_budget.py and tests/test_check_ready.py read this constant.
RETIRED_CHECK_IDS = frozenset({'A10', 'A14'})
# The Decompose exit gate: D1 the recorded SERIES review, D2 its saved artifact, D3 the recorded
# run of the series' checks on the base (SW66a). D1/D2 mirror B1/B2 deliberately — the same
# record-and-verify shape, one boundary later, over the artifact the spec gate structurally cannot
# see; D3 reads the same record and checks only that the run's file exists.
DECOMPOSE_CHECK_IDS = frozenset({'D1', 'D2', 'D3'})
# The design page's checks (`keel check-design`): P1 its headings, P2 its parts, P3 what changes, P4
# what else is the owner's, P5 the options, P6 the saved readings. `check-ready` runs them for a
# spec that names its page and reports each under A15.
DESIGN_CHECK_IDS = frozenset({'P1', 'P2', 'P3', 'P4', 'P5', 'P6'})
CHECK_IDS = DOR_CHECK_IDS | DECOMPOSE_CHECK_IDS | DESIGN_CHECK_IDS


@dataclass(frozen=True, slots=True)
class Violation:
    """A single gate finding.

    `where` is a coordinate and collides across checks by design (`line N` from A3 and A8,
    `path:line` from A6/A11/A12, `Pre-mortem certification` from four B1 conditions), so `check`
    carries the identity a count needs. It defaults to '' so a consumer constructing a Violation
    outside the gate is not forced to invent an id.

    `cause` is the REPORT UNIT: violations sharing a non-empty key are one underlying defect, and
    an empty key means this violation is its own cause. One insertion above a self-anchored fold
    ledger produces one defect and dozens of violations; counting those as dozens of findings
    misreports the check and leaves "how many things are actually wrong?" unanswerable.
    """

    where: str
    message: str
    check: str = ''
    cause: str = ''


@dataclass(frozen=True, slots=True)
class Warning:
    """A single non-blocking gate finding, with the id of the check that raised it.

    The message keeps its `WARN: ` prose prefix and gains no `W1: ` string prefix — identity is a
    field, so nothing downstream re-parses a message to learn which check spoke.

    `cause` is the same report unit `Violation` carries, and for the same reason: one edit above a
    self-anchored fold ledger drifts every row at once, and reporting that as N findings leaves
    "how many things are actually wrong here?" unanswerable. It is on BOTH kinds because whether a
    finding blocks and how many defects it represents are independent questions — a warning that
    groups is still one thing to fix.
    """

    check: str
    message: str
    cause: str = ''


def count_causes(findings: Iterable[Violation | Warning]) -> int:
    """How many distinct underlying defects a set of findings represents (the report unit).

    Findings sharing a non-empty `cause` are one defect; one with no key is its own. Under-grouping
    is the safe direction — it over-reports causes, which is honest, where over-grouping hides
    findings. Violations and warnings are counted the same way: a repairable drift that moved
    twenty rows is one edit whether or not it blocks.
    """
    listed = list(findings)
    return len({f.cause for f in listed if f.cause}) + sum(1 for f in listed if not f.cause)


@dataclass(frozen=True, slots=True)
class Probe:
    """What one check saw on one run: three states, not two (KEEL-B07).

    A zero-fire count is ambiguous between *inert* and *never had an opportunity* — eight checks
    are verify-when-present and three more are conditionally relaxed — so a two-state count
    records the two indistinguishably and can answer neither "is this check sharp?" nor "is it
    decayed ritual?".

        candidates == 0                  n/a     — no construct of this shape was present
        candidates > 0 and fired == 0    clean   — the check looked and found nothing
        fired > 0                        fired

    `causes` is the report unit: distinct clustered causes behind `fired`, and 0 exactly when
    `fired` is 0. Until cause-grouping lands it equals `fired`, which is why the ledger line
    carries a schema version.
    """

    check: str
    candidates: int
    fired: int
    causes: int


@dataclass(frozen=True, slots=True)
class GateResult:
    """The outcome of running a gate."""

    passed: bool
    violations: tuple[Violation, ...] = ()
    warnings: tuple[Warning, ...] = ()
    probes: tuple[Probe, ...] = ()
