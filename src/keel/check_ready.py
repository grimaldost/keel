"""Definition-of-Ready gate.

A spec is Ready only when it is well-formed (Part A) AND a blind pre-mortem
certification is recorded (Part B / B1), so the gate never green-lights a spec on
structure alone. See docs/design/2026-06-05-dor-gate-design.md and ADR-0002.
"""

import fnmatch
import hashlib
import os
import posixpath
import re
import shlex
import subprocess
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import takewhile
from pathlib import Path

from keel.errors import format_error
from keel.models import DOR_CHECK_IDS, GateResult, Probe, Violation, Warning, count_causes

# A3 placeholders: the four legacy tokens, plus the spec-template's angle-bracket idiom
# (`<title>`, `<the observable condition ...>`). The angle-bracket form is matched on the shared
# prose view (`_mask_inline_spans` space-fills inline-code spans, including a span hard-wrapped
# across a line break), so documented CLI syntax like `keel init <target>` in backticks is fine —
# even wrapped mid-span — while a leftover bare `<title>` heading placeholder fails (A3).
# TBD, FIXME and ??? fire wherever they appear. TODO fires unless a word follows it on its line, so
# prose that uses the word (Portuguese "TODO o sistema") passes, while `TODO:`, `TODO(`, a field
# value (`- **Owner:** TODO`), a task item, `TODO.` ending a sentence, a lone line, list item, table
# cell or backticked `TODO` all fire. `# TODO` fires whatever follows it.
_PLACEHOLDER_RE = re.compile(r'\b(?:TBD|FIXME)\b|\?\?\?|\bTODO\b(?![ \t]+\w)|#[ \t]*TODO\b')
_PLACEHOLDER_TOKEN_RE = re.compile(r'TBD|TODO|FIXME|\?\?\?')
_ANGLE_PLACEHOLDER_RE = re.compile(r'<[a-z][^>\n]{2,}>')
_SECTION_ID_RE = re.compile(r'§\d+')
_MIN_CRITERION_WORDS = 5
# Anchor tokens are `path:line` where path carries no colon (so `host:port`, `a:b:c` grep triples,
# and `scheme://...` never parse as anchors). `_anchor_shaped` then rejects IPs/versions; the
# optional snippet must not itself be anchor-shaped (else two adjacent anchors would eat each other)
# and sits on the anchor's line, or opens the next line when the anchor ends its own (a wrapped
# snippet, SW68a). Anything else after the anchor, a full stop included, ends that chance, so a
# code term opening the next sentence is never read as the snippet; nor is one after a blank line,
# nor one under a heading anchor (`_check_anchors` drops it). A range anchor is never a snippet.
_ANCHOR_RE = re.compile(
    r'`([^`\s:]+):(\d+)`(?:(?:[ \t]+|[ \t]*\r?\n[ \t]*)`(?!\S*:\d+(?:-\d+)?`)([^`]+)`)?'
)
_HEADING_LINE_RE = re.compile(r'[ \t]{0,3}#{1,6}[ \t]')
_ANCHOR_RANGE_RE = re.compile(r'`([^`\s:]+):(\d+)-(\d+)`')
_EXT_RE = re.compile(r'\.[A-Za-z][A-Za-z0-9]*$')  # a real file extension, not `.1` of an IP/version
_KNOWN_BARE_ANCHORS = frozenset(
    {
        'Makefile',
        'Dockerfile',
        'LICENSE',
        'Rakefile',
        'Procfile',
        'Gemfile',
        'CODEOWNERS',
        'Vagrantfile',
        'Jenkinsfile',
    }
)
_ADR_REF_RE = re.compile(r'`(docs/adr/(\d+)-[^`]+\.md)`')
_MODEL_ON_RE = re.compile(r'\*\*Model-on:\*\*\s*`([^`]+)`')
_REUSE_RE = re.compile(r'\*\*Reuse:\*\*\s*`([^`]+)`')
_SECTION_REF_RE = re.compile(r'§(\d+)(?![.\d])')  # a bare §N, not a sub-decimal §N.M
# A trailing run of §N refs joined by whitespace/slash/dash/comma, stripped before the A8 cue
# lookback so a joined section range (a slash range, or an en-dash range) keeps its preceding cue.
_TRAILING_SECREFS_RE = re.compile(r'(?:§\d+[ \t/,–—-]*)+$')  # noqa: RUF001 (en/em dash joiners)
_DOC_CUES = frozenset({'doctrine', 'concepts', 'readme', 'adr', 'contributing'})
# A preceding token that names an external document, so its `§N` is a cross-document ref, not an
# intra-spec one: a *.md file, a listed cue word, or a standards identifier (ADR-12, RFC-9110,
# PEP8, ISO8601, or the same with a trailing space before the number, handled by the number-cue).
_DOC_ID_CUE_RE = re.compile(r'^(?:adr|rfc|pep|iso|sec|section)[-\s]?\d*$', re.IGNORECASE)
_CUE_STRIP = '\'"`*()[]{}.,;:'  # surrounding punctuation peeled off a preceding cue word
# Group 1 is the list markers ahead of a fence on their line; its width, with tabs counted at every
# fourth column, is the fence's column.
_FENCE_RE = re.compile(
    r'^(?:(\s*(?:(?:[-*+]|\d{1,9}[.)])(?: {1,4}| {0,2}\t))+)|\s{0,3})(`{3,}|~{3,})(.*)$'
)
_OPEN = frozenset('([{')
_CLOSE = frozenset(')]}')


def _mask_fenced(text: str) -> str:
    """Blank the contents of fenced code blocks, preserving line count so line numbers stay true.

    A spec quotes code, `# TODO` markers, example `### headings`, and even a sample certification
    block inside ``` / ~~~ fences; those are illustrative, not live spec structure. Masking them
    before section-splitting and every line scan stops a fenced example from forging the B1
    certification (a fenced `Verdict: CERTIFIED` shadowing a real REJECTED one) or a quoted marker
    from false-failing an honest spec. Each masked line becomes empty, so `splitlines()` still
    numbers the surviving lines exactly as the raw text did.

    A fence may also open on a list marker's line (`` - ``` `` or `` 1. ``` ``; an ordered marker
    under a paragraph is read as a list whatever its number), after one to four spaces, or up to two
    spaces and one tab. It closes on a closing line indented up to three spaces past the column
    after the marker, or where the list item ends: at the first line that is not blank and is
    indented less than that column, which is then read as any other line. A line that opens with
    backticks and holds another backtick after them is inline code, not a fence.

    An UNCLOSED fence on a line of its own masks to end-of-file, inside a list item too; one opened
    on a marker's line masks to the end of its item. A certification below the first kind is
    blanked, so B1 reports it missing. A second verdict below it that takes the first back is
    blanked too: inside a list item, where Markdown ends the fence with the item, the gate then
    passes. A fence indented four spaces or more on its own line, or after a list marker, a tab and
    a space, is not seen; its closing line then opens one only when it is indented three spaces or
    fewer, or by a tab. A closing line indented by a tab also closes a fence opened at the margin,
    which Markdown does not.
    """
    out: list[str] = []
    fence: str | None = None  # the fence char ("`"/"~") while inside a block
    fence_len = 0
    column = 0  # of a fence on a list marker's line; 0 for one on a line of its own
    for line in text.splitlines():
        inner = line
        if column:
            expanded = line.expandtabs(4)
            if line.strip() and len(expanded) - len(expanded.lstrip(' ')) < column:
                fence, column = None, 0  # the list item ended, and its fence with it
            else:
                inner = expanded[column:]
        match = _FENCE_RE.match(inner)
        if fence is None:
            if match is not None and not (match.group(2)[0] == '`' and '`' in match.group(3)):
                fence, fence_len = match.group(2)[0], len(match.group(2))
                column = len((match.group(1) or '').expandtabs(4))
                out.append('')
            else:
                out.append(line)
            continue
        out.append('')  # inside a fence: blank every line, including the closing fence
        if (
            match is not None
            and match.group(1) is None
            and match.group(2)[0] == fence
            and len(match.group(2)) >= fence_len
            and not match.group(3).strip()
        ):
            fence, column = None, 0
    return '\n'.join(out)


_INLINE_SPAN_RE = re.compile(r'(?<!`)(`+)(?!`)((?:[^`\n]|\n(?![ \t]*\n))+?)\1(?!`)')


def _mask_inline_spans(text: str) -> str:
    """Space-fill inline-code spans — including a span hard-wrapped across a line break.

    The shared *prose* view: callers pass `_mask_fenced` output (fenced blocks already blank), and
    this pass blanks `inline code` the way a renderer treats it — a span may cross line breaks
    within a paragraph but never a blank line, so a stray unpaired backtick cannot eat the rest of
    the document. Spaces, never deletion: every line keeps its exact length, so a later violation's
    line number stays true. Consumed by the prose scanners (A3's angle idiom, A8's `§N` detection);
    the anchor scanners (A6/A9/A11, ADR refs) keep the unmasked view — their tokens are backticked.
    """
    return _INLINE_SPAN_RE.sub(lambda m: re.sub(r'[^\n]', ' ', m.group(0)), text)


def _split_cells(line: str) -> list[str]:
    r"""Split a markdown table row on `|`, keeping a pipe inside a backtick span (or escaped `\|`).

    A table cell cannot be fenced, so the fence doctrine cannot protect a required cell that carries
    a backticked type union (`` `-> pl.DataFrame | None` ``); this splitter is the one place a
    cell's own pipes are masked, feeding every table parser (A4/A5/A12). An unclosed backtick
    leaves its pipes as delimiters (fails toward today's behaviour).
    """
    protected = re.sub(
        r'`[^`]*`', lambda m: m.group(0).replace('|', '\x00'), line.replace('\\|', '\x01')
    )
    return [
        cell.replace('\x00', '|').replace('\x01', '\\|').strip()
        for cell in protected.strip().strip('|').split('|')
    ]


def _anchor_shaped(path: str) -> bool:
    """True if a matched `token:line` token is really a file anchor (not an IP, version, or URL)."""
    if '://' in path:
        return False
    name = path.replace('\\', '/').rsplit('/', 1)[-1]
    return '/' in path or bool(_EXT_RE.search(path)) or name in _KNOWN_BARE_ANCHORS


def _bad_anchor_platform(path: str) -> str | None:
    """A portability reason a resolvable-looking anchor must be rejected, or None if it is clean.

    A backslash separator or a POSIX-absolute path resolves on one OS and dangles on another, so a
    'deterministic' gate would give environment-dependent verdicts. (A drive-letter path like
    `C:/x` carries a colon and never reaches here — it is not recognized as an anchor at all.)
    """
    if '\\' in path:
        return 'use forward slashes'
    if path.startswith('/'):
        return 'anchors are repo-root-relative, not absolute'
    return None


def _read_spec_text(spec_path: Path, *, purpose: str, newline: str | None = None) -> str:
    """Read a spec as UTF-8 text, or raise the not-runnable FileNotFoundError contract.

    The default is the universal-newline read every gate has always used. A caller that writes the
    spec back passes `newline=''` to receive the line endings as they are on disk.
    """
    if not spec_path.is_file():
        raise FileNotFoundError(
            format_error(
                what=f'Spec not found (or not a readable file): {spec_path}.',
                why=f'{purpose} needs an existing spec FILE (a missing path or a '
                'directory is not runnable).',
                fix='Pass the path to a spec file written from spec-template.md.',
            )
        )
    try:
        # open(), not Path.read_text(newline=): that keyword needs Python 3.13, we support 3.11.
        with open(spec_path, encoding='utf-8', newline=newline) as handle:
            return handle.read()
    except (UnicodeDecodeError, OSError) as exc:
        raise FileNotFoundError(
            format_error(
                what=f'Spec is not readable UTF-8 text: {spec_path}.',
                why=f'{purpose} reads the spec as UTF-8 and could not decode it ({exc}).',
                fix='Save the spec as UTF-8 (the § glyph is the usual culprit on a cp1252 editor).',
            )
        ) from exc


_HEADER_STATUS_RE = re.compile(r'^[\-*\s]*status[\s*]*:', re.IGNORECASE)
# A citation that leaves the repository, written in either separator — a Windows-authored
# `..\sibling\mod.py` is the same parent-prefixed citation as `../sibling/mod.py`.
_PARENT_PREFIX_RE = re.compile(r'^\.\.[\\/]')
# A section whose heading IS `Amendment` (or `Amendments`) — the declared form for a
# post-certification addition. Matched on the heading, never on a mention of the word.
_AMENDMENT_HEADING_RE = re.compile(r'^##[ \t]+amendments?[ \t]*$', re.IGNORECASE | re.MULTILINE)


def spec_hash(spec_path: Path) -> str:
    """B2's canonical certification hash: sha256 of the spec minus the parts that are not content.

    Two spans are REMOVED from the ``splitlines()`` sequence before hashing, and the remainder
    re-joined with newlines — not blanked: blanked lines still contribute newline bytes, so a
    growing fold ledger would change the very hash its own recording is part of (ADR-0014).
    Removal plus splitlines normalization also makes the hash indifferent to CRLF/LF. Fenced text
    is masked only to LOCATE the spans (a fenced example heading cannot shift them); the hash is
    computed over the raw lines.

    1. The `## Pre-mortem certification` section (heading included, through the next `## ` heading
       or EOF) — recording a certification must not invalidate it.
    2. The HEADER `Status:` field, i.e. the one above the first `## ` heading. W2 warns that a
       recorded certification sits over a header still reading `draft`; obeying that warning moved
       the hash and invalidated the certification the same run had just verified, so the gate's own
       advice defeated the gate. A `Status:` line inside a numbered section is content and still
       binds.

    The hash's scope is pinned per gate MINOR, exactly as W1's kit-skew semantics are: changing
    what is hashed invalidates every `Spec-hash:` already recorded in a saved pre-mortem artifact,
    which surfaces as a one-time wave of W5 "certified against an earlier revision" warnings.
    """
    return _hash_over(spec_path, drop_amendments=False)


def spec_hash_without_amendments(spec_path: Path) -> str:
    """The same canonical hash, with every declared `## Amendment` span removed as well.

    Never the hash B2 records or `keel spec-hash` prints — `spec_hash` is unchanged, so an
    amendment still moves the canonical hash and the block stays tamper-evident. This is a DERIVED
    comparison, used once, to answer a question the recorded hash alone cannot: did the certified
    content change, or was something merely ADDED after it? Comparing two literals an author typed
    would answer neither, and would lower the forgery cost to one copy-paste.

    Every amendment span, not the first: the release discipline makes an amendment section the
    sanctioned form for EVERY post-certification change, so a once-only rule would revert to the
    stale-certification warning on the second one, silently.

    It shares `_hash_over` with `spec_hash` deliberately. The first cut reimplemented the removal
    and dropped the two spans the canonical hash has always removed, so the two could never agree
    and W7 could never fire.
    """
    return _hash_over(spec_path, drop_amendments=True)


_EDITS_SECTIONS_REF_RE = re.compile(r'§\s*\d+(?:\.\d+)*')


def declared_amendment_edits(spec_path: Path) -> list[str]:
    """The sections an amendment declares it edits, from its `Edits sections:` line.

    The line is `- **Edits sections:** §2, §4`, read from two homes (fenced text masked, as for the
    hash) and from nowhere else: any `## Amendment` span, and the latest `### Amendment review`
    subsection inside `## Pre-mortem certification` (the field the spec template carries; the
    latest one in document order supersedes earlier ones). Only the `§N` references in it count; a
    line naming none, such as the template's unfilled placeholder, declares nothing. This is a
    DECLARATION: it is returned so a message can quote it, and nothing compares it with what
    changed, so it never becomes a recomputed claim like W7's.
    """
    raw = _read_spec_text(spec_path, purpose='amendment declaration')
    refs: list[str] = []
    review_refs: list[str] = []
    in_amendment = in_cert = in_review = False
    for masked in _mask_fenced(raw).splitlines():
        if re.match(r'^##[ \t]+\S', masked):
            in_amendment = _AMENDMENT_HEADING_RE.match(masked) is not None
            low = masked.lower()
            in_cert = 'pre-mortem' in low and 'certification' in low
            in_review = False
        elif in_cert and re.match(r'^###[ \t]+\S', masked):
            in_review = re.match(r'^###[ \t]+amendment[ \t]+review\b', masked, re.I) is not None
            if in_review:
                review_refs = []  # a later subsection supersedes the earlier ones
        elif in_amendment or in_review:
            declared = _field(masked, 'edits sections')
            for ref in _EDITS_SECTIONS_REF_RE.findall(declared):
                ref = re.sub(r'\s+', '', ref)
                target = refs if in_amendment else review_refs
                if ref not in target:
                    target.append(ref)
    return refs + [ref for ref in review_refs if ref not in refs]


def _hash_over(spec_path: Path, *, drop_amendments: bool) -> str:
    """The canonical hash's one implementation — what is removed lives here and nowhere else."""
    raw = _read_spec_text(spec_path, purpose='spec-hash')
    masked_lines = _mask_fenced(raw).splitlines()
    raw_lines = raw.splitlines()
    keep: list[str] = []
    in_cert = False
    in_amendment = False
    in_header = True
    for i, masked in enumerate(masked_lines):
        heading = re.match(r'^##[ \t]+(.+?)[ \t]*$', masked)
        if heading is not None:
            in_header = False
            low = heading.group(1).lower()
            in_cert = 'pre-mortem' in low and 'certification' in low
            in_amendment = drop_amendments and _AMENDMENT_HEADING_RE.match(masked) is not None
        if in_cert or in_amendment:
            continue
        if in_header and _HEADER_STATUS_RE.match(masked):
            continue
        keep.append(raw_lines[i])
    return hashlib.sha256('\n'.join(keep).encode('utf-8')).hexdigest()


_KIT_STAMP_RE = re.compile(r'<!--\s*keel kit (\d+)\.(\d+)\.(\d+)\s*-->')
_KIT_VERSION_RE = re.compile(r'^(\d+)\.(\d+)\.(\d+)$')


def _kit_stamp(text: str, header: str) -> str | None:
    """The kit version a spec declares, from the header `Kit:` field or the legacy HTML comment.

    T0.3 moves the stamp into the visible header, because the HTML comment lived below the closing
    rule and every authored spec in the census had lost it at hand-copy. The comment form is still
    read — retiring it from the template does not retire it from the specs already carrying it.
    """
    declared = _field(header, 'kit')
    if declared and _KIT_VERSION_RE.match(token := _first_path_token(declared)):
        return token
    comment = _KIT_STAMP_RE.search(text)
    return '.'.join(comment.groups()) if comment is not None else None


def _kit_skew_warning(text: str, header: str) -> list[Warning]:
    """W1: a spec stamped from a different kit MAJOR.MINOR — or carrying no stamp — self-announces.

    WARN-only. A patch difference stays silent (gate semantics are pinned per minor). T0.3 widens
    the check to the UNSTAMPED case, which is the only one the census ever observed: no authored
    spec carried a stamp at all, so a verify-when-present skew check had zero material forever and
    could neither fire nor be defended. Runs in the Part A path so the author loop
    (--structure-only) sees it — that is where a stale kit bites first.
    """
    from keel import __version__

    stamp = _kit_stamp(text, header)
    if stamp is None:
        return [
            Warning(
                'W1',
                f'WARN: this spec is unstamped — it declares no kit version, so kit↔gate skew is '
                f'undetectable on it. Add `- **Kit:** {__version__}` to the header beside Date '
                'and Status: the value is a bare x.y.z, and a `v` prefix or a version with '
                'trailing prose reads as no stamp at all.',
            )
        ]
    if stamp.split('.')[:2] == __version__.split('.')[:2]:
        return []
    return [
        Warning(
            'W1',
            f'WARN: spec stamped from kit {stamp}, gate is {__version__} — the kit and the gate '
            'moved apart; regenerate the spec scaffold or diff the kit before trusting old '
            'guidance.',
        )
    ]


def _candidate_counts(
    *,
    text: str,
    prose: str,
    header: str,
    sections: list[tuple[str, str]],
    subsections: list[tuple[str, str]],
    manifest_body: str | None,
    concept_body: str | None,
    cert: str | None,
    structure_only: bool,
    requirement_ids: int,
    design_candidates: int,
    base_candidates: int,
    offline_candidates: int,
    sibling_candidates: int,
) -> dict[str, int]:
    """How many constructs of each check's own shape this spec presented (KEEL-B07).

    "Candidates" is the denominator a fire rate needs and the thing that tells `n/a` apart from
    `clean`. Each count uses the SAME parser its check uses — the regexes and row-extractors are
    shared, not re-derived — and the suite pins the invariant that a check never fires without a
    counted candidate, which is what catches drift if a check's shape changes and this does not.
    """
    # A waiver row is A6's construct and its cells are masked from the scans, so it counts once,
    # as a row, never again as the anchor it lists. With no block the view is `text` unchanged.
    anchor_view = _mask_anchor_waivers(text)
    anchors = sum(1 for m in _ANCHOR_RE.finditer(anchor_view) if _anchor_shaped(m.group(1)))
    ranges = sum(1 for m in _ANCHOR_RANGE_RE.finditer(anchor_view) if _anchor_shaped(m.group(1)))
    ledger_rows = len(_ledger_rows(cert))
    # W6's opportunity is a ledger row carrying a snippet: a row without one has nothing to
    # resolve from, so its silence says nothing. Shares `_ledger_anchor` with the check.
    snippet_rows = sum(
        1
        for cells in _ledger_rows(cert)
        if (anchor := _ledger_anchor(cells)) is not None and anchor.group(4)
    )
    structural = len(subsections) or 1  # an absent required section is itself one construct
    certified = 0 if structure_only else int(cert is not None)
    return {
        'A0': int(bool(_field(header, 'kind'))),
        'A1': structural,
        'A2': structural,
        # A3 scans lines: the construct is a line of prose that could carry a placeholder token.
        'A3': sum(1 for line in prose.splitlines() if line.strip()),
        'A4': max(len(_table_rows(manifest_body or '')) - 1, 0) or int(manifest_body is None),
        'A5': max(len([c for c in _table_rows(concept_body or '') if len(c) >= 2]) - 1, 0)
        or int(concept_body is None),
        'A6': anchors + len(_waiver_rows(text)),
        'A7': len(_ADR_REF_RE.findall(text)),
        'A8': len(_SECTION_REF_RE.findall(prose)),
        'A9': len(_MODEL_ON_RE.findall(text)) + len(_REUSE_RE.findall(text)),
        'A11': ranges,
        'A12': ledger_rows,
        'A13': requirement_ids,
        'A15': design_candidates,
        'R1': int(cert is not None),
        'B1': 0 if structure_only else 1,
        'B2': certified,
        'W1': 1,  # every spec either declares a kit version or does not
        'W2': certified,
        'W3': anchors + ranges + ledger_rows,
        'W4': certified,
        'W5': certified,
        'W6': snippet_rows,
        # W7 has an opportunity only where there is both a certification to compare against
        # and an amendment section to attribute the difference to.
        'W7': certified and int(bool(_AMENDMENT_HEADING_RE.search(text))),
        # W8's opportunity is a criterion's grep command that names a path: one with no path, or
        # a criterion with no command, has no scope to compare. Shares `_grep_criteria` with W8.
        'W8': len(_grep_criteria(subsections)),
        # W9's opportunity is a `### Conditions` row under a CONDITIONAL-CERTIFY: on any other
        # verdict the table is not read. Shares `_conditional_rows` with W9.
        'W9': 0 if structure_only else len(_conditional_rows(cert)),
        # W10's opportunity is a recorded Base commit in a spec a repository holds: outside one, or
        # with a placeholder, there is nothing to ask git. Computed once by the caller from
        # `_recorded_base` and `_git_root`, the two reads W10 itself makes. A git that then cannot
        # answer still counts: telling it apart would take a subprocess, and counting runs none.
        'W10': base_candidates,
        # W11's opportunity is a count line in the saved pass under a CERTIFIED verdict, read once
        # by the caller with `_unverified_offline_count`, the read W11 itself makes.
        'W11': offline_candidates,
        # W12's opportunity is a `../` path that failed from a linked worktree's toplevel, counted
        # by the caller's `_Siblings` as A5 and the A6/A11/A12 anchor resolution retry it.
        'W12': sibling_candidates,
        # W13's opportunity is a row of a `## Close-out acts` table, in either mode: the table is
        # structure, not certification. Shares `_close_out_rows` with W13.
        'W13': len(_close_out_rows(sections)),
    }


def check_spec_ready(spec_path: Path, *, structure_only: bool = False) -> GateResult:
    """Assert a spec is Ready: well-formed (Part A) and pre-mortem-certified (Part B).

    A pass means the spec is structurally well-formed AND carries a recorded blind
    pre-mortem certification (ADR-0002); it never passes on structure alone. With
    ``structure_only`` set, only Part A runs - the author-loop mode that
    suppresses the expected B1 PENDING before a pre-mortem is recorded.
    """
    raw = _read_spec_text(spec_path, purpose='check-ready')
    # Fenced code blocks are illustrative, not live structure: mask them before any parse or scan.
    text = _mask_fenced(raw)
    # The prose view additionally space-fills inline-code spans (wrapped ones included), for the
    # scanners that must not read code (A3 angle idiom, A8 `§N` detection); offsets stay true.
    prose = _mask_inline_spans(text)
    sections = _split_top_sections(text)
    numbered_body = _find_section(sections, 'numbered', 'sections')
    subsections = _subsections(numbered_body or '')
    section_ids = [m.group(1) for title, _ in subsections if (m := re.match(r'(§\d+)\b', title))]

    first_heading = re.search(r'^##[ \t]+', text, re.MULTILINE)
    header = text[: first_heading.start()] if first_heading else text

    violations: list[Violation] = []
    warnings: list[Warning] = []
    warnings += _kit_skew_warning(text, header)
    # §11 (0.12.0) + KEEL-B01: two header declarations widen the *absence* tolerance of the
    # Part-A structural trio, and nothing else. `Phases: … (Decompose: skipped)` relaxes the
    # manifest (ADR-0014); `Kind: single-change` relaxes all three, because a spec that decomposes
    # into nothing has no manifest, no concept→module map and no numbered sections to write. A
    # section that IS present is still checked in full, and the declaration is content the
    # pre-mortem can challenge — not an escape hatch. An unreadable Kind relaxes nothing.
    kind, kind_violation = _declared_kind(header)
    if kind_violation is not None:
        violations.append(kind_violation)
    single_change = kind == 'single-change'
    phases = _field(header, 'phases').lower()
    decompose_skipped = 'decompose' in phases and 'skipped' in phases
    if numbered_body is not None or not single_change:
        violations += _check_numbered(subsections)
        violations += _check_acceptance(subsections)
    else:
        # With no numbered sections there is nothing for A2 to read, so the criterion floor moves
        # to the document: a relaxed spec still promises something observable.
        violations += _check_document_acceptance(text)
    violations += _check_placeholders(text, prose)
    manifest_body = _find_section(sections, 'section', 'manifest')
    if manifest_body is not None or not (decompose_skipped or single_change):
        violations += _check_manifest(manifest_body, section_ids)
    # W13 (SW57a) is a Part A warning: it reads the close-out table against the manifest's PRs.
    warnings += _check_close_out_acts(sections, manifest_body)
    concept_body = _find_section(sections, 'concept', 'module')
    # W12 (SW51a): the one place A5 and the A6/A11/A12 anchor resolution retry a `../` miss from
    # a linked worktree's main worktree, counting its candidates and collecting its warnings.
    siblings = _Siblings.of(spec_path)
    if concept_body is not None or not single_change:
        violations += _check_paths(concept_body, subsections, spec_path, siblings=siblings)
    warnings += _check_grep_scopes(concept_body, subsections)
    # A13 is silent on a spec that declares no register, so its candidate count is the number of
    # orders the register holds — the denominator that tells `n/a` (no register anywhere in this
    # project) apart from `clean` (a register, and every order accounted for).
    requirement_ids = _declared_requirement_ids(header, spec_path)
    violations += _check_requirements_ledger(header, sections, section_ids, spec_path)
    design, unread_design = _named_design(header)
    design_warnings = _check_design_field(header, design, spec_path)
    if design:
        design_violations, page_warnings = _check_design_page(design, spec_path)
        violations += design_violations
        design_warnings += page_warnings
    elif unread_design:
        design_warnings.append(Warning('A15', _UNREAD_DESIGN))
    warnings += design_warnings
    cert = _find_section(sections, 'pre-mortem', 'certification')
    # W10 (Part B) asks git only where a commit is recorded and a repository holds the spec.
    base_commit = '' if structure_only else _recorded_base(cert)
    base_repository = _git_root(spec_path) if base_commit else None
    # W11 (Part B) reads the saved pass's count only under a CERTIFIED verdict.
    offline_count = (
        None if structure_only or cert is None else _unverified_offline_count(cert, spec_path)
    )
    # A12 owns the fold ledger's anchors; A6/A11 must not re-report them under prose semantics.
    # An `Anchor waivers` block is a record about anchors, not prose, and is masked the same way.
    outside_records = _mask_anchor_waivers(_mask_fold_ledger(text))
    waived, waiver_violations = _anchor_waivers(text)
    violations += waiver_violations
    anchor_violations, anchor_warnings = _check_anchors(
        outside_records, spec_path, siblings=siblings
    )
    violations += [v for v in anchor_violations if not (v.check == 'A6' and v.where in waived)]
    warnings += anchor_warnings
    range_violations, range_warnings = _check_anchor_ranges(
        outside_records, spec_path, siblings=siblings
    )
    violations += range_violations
    warnings += range_warnings
    warnings += _check_adr_numbers(text, spec_path)
    violations += _check_references(text, spec_path)
    violations += _check_section_refs(text, prose, section_ids)
    ledger_violations, ledger_warnings = _check_fold_ledger(
        cert, spec_path, text, siblings=siblings
    )
    violations += ledger_violations
    warnings += ledger_warnings
    warnings += siblings.warnings
    if not structure_only:
        premortem_violations, premortem_warnings = _check_premortem(cert)
        violations += premortem_violations
        warnings += premortem_warnings
        warnings += _check_conditions(cert)
        if cert is not None:
            artifact_violations, artifact_warnings = _check_certification_artifact(cert, spec_path)
            violations += artifact_violations
            warnings += artifact_warnings
        warnings += _status_currency_warning(header, cert)
        warnings += _check_base(base_commit, base_repository)
        warnings += _check_unverified_offline(offline_count)

    candidates = _candidate_counts(
        requirement_ids=requirement_ids,
        design_candidates=int(bool(design or design_warnings)),
        base_candidates=int(base_repository is not None),
        offline_candidates=int(offline_count is not None),
        sibling_candidates=siblings.candidates,
        text=text,
        prose=prose,
        header=header,
        sections=sections,
        subsections=subsections,
        manifest_body=manifest_body,
        concept_body=concept_body,
        cert=cert,
        structure_only=structure_only,
    )
    fired: dict[str, int] = dict.fromkeys(DOR_CHECK_IDS, 0)
    for finding in (*violations, *warnings):
        if finding.check:
            fired[finding.check] += 1
    probes = tuple(
        Probe(
            check=check,
            candidates=candidates[check],
            fired=fired[check],
            causes=count_causes(f for f in (*violations, *warnings) if f.check == check)
            or fired[check],
        )
        for check in sorted(DOR_CHECK_IDS)
    )
    return GateResult(
        passed=not violations,
        violations=tuple(violations),
        warnings=tuple(warnings),
        probes=probes,
    )


# --- parsing -----------------------------------------------------------------


def _split_top_sections(text: str) -> list[tuple[str, str]]:
    """Split a doc into (title, body) pairs at each top-level '## ' heading."""
    matches = list(re.finditer(r'^##[ \t]+(.+?)[ \t]*$', text, re.MULTILINE))
    out: list[tuple[str, str]] = []
    for i, match in enumerate(matches):
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        out.append((match.group(1).strip(), text[start:end]))
    return out


def _find_section(sections: list[tuple[str, str]], *keywords: str) -> str | None:
    """Return the body of the first section whose title contains all keywords."""
    for title, body in sections:
        low = title.lower()
        if all(keyword in low for keyword in keywords):
            return body
    return None


def _subsections(body: str) -> list[tuple[str, str]]:
    """Split a section body into (heading, sub-body) pairs at each '### ' heading."""
    matches = list(re.finditer(r'^###[ \t]+(.+?)[ \t]*$', body, re.MULTILINE))
    out: list[tuple[str, str]] = []
    for i, match in enumerate(matches):
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        out.append((match.group(1).strip(), body[start:end]))
    return out


def _table_rows(body: str) -> list[list[str]]:
    """Return the data rows of a markdown table (header + separator dropped)."""
    rows: list[list[str]] = []
    for raw in body.splitlines():
        line = raw.strip()
        if not line.startswith('|'):
            continue
        cells = _split_cells(line)
        if all(set(cell) <= set('-: ') for cell in cells):
            continue
        rows.append(cells)
    return rows


def _first_table_lines(body: str) -> list[str]:
    """Lines of only the FIRST contiguous markdown table in body, stripped (separator dropped).

    Unlike `_table_rows`, this stops at the first blank/non-table line after the table starts, so a
    sibling table sharing the same `### Fold ledger` subsection span is not merged in. By template
    convention the ledger is the first table under that heading; a table placed before it is
    out-of-contract. The lines are kept as written so a check can quote a row verbatim (W9).
    """
    lines: list[str] = []
    started = False
    for raw in body.splitlines():
        line = raw.strip()
        if line.startswith('|'):
            started = True
            if all(set(cell) <= set('-: ') for cell in _split_cells(line)):
                continue
            lines.append(line)
        elif started:
            break
    return lines


def _first_table_rows(body: str) -> list[list[str]]:
    """Rows of only the FIRST contiguous markdown table in body (header kept, separator dropped)."""
    return [_split_cells(line) for line in _first_table_lines(body)]


def _words(text: str) -> list[str]:
    """Word tokens, with markdown punctuation stripped, for triviality checks."""
    return [word for word in re.sub(r'[`*:#|]', ' ', text).split() if word]


def _first_path_token(value: str) -> str:
    """The path token a path-valued field or cell names, with trailing prose ignored ('' if none).

    KEEL-B03, the one home for "which token here is the path": the first backticked token when the
    value carries one, else its first whitespace-delimited token. Field extraction used to consume
    more text than the field it names — `Certification artifact: `x.md` (round 2, round 1 at …)`
    resolved the whole remainder as a path and reddened the gate on a well-formed record. Any
    path-valued field added later reads through here rather than re-deciding it locally.
    """
    backticked = re.search(r'`([^`]+)`', value)
    if backticked:
        return backticked.group(1).strip()
    tokens = value.split()
    return tokens[0].strip('`*,;()') if tokens else ''


def _same_file(first: Path, second: Path) -> bool:
    """Whether two paths are one existing file; `OSError` when the system cannot read one."""
    return first.is_file() and second.is_file() and os.path.samefile(first, second)


def _extract_path(cell: str) -> str | None:
    """The path a concept→module cell points at (first backtick token, else text)."""
    if '`' in cell:
        return _first_path_token(cell) or None
    cleaned = re.sub(r'\(to be created\)', '', cell, flags=re.IGNORECASE).strip()
    return cleaned or None


def _id_or_title(title: str) -> str:
    """The §N id of a section heading, or the raw title if it is not numbered."""
    match = re.match(r'(§\d+)', title)
    return match.group(1) if match else title


_HEADING_RE = re.compile(r'^#{1,6}[ \t]+')
_NUMBERED_HEADING_RE = re.compile(r'^(#{1,6})[ \t]+(§\d+)\b')


def _section_line_spans(text: str) -> dict[str, list[tuple[int, int]]]:
    """Per `§N` id, the 1-based line spans of its section BODY, its own heading excluded.

    A12's membership arm needs a section as a COORDINATE, which `_subsections` — a text split —
    does not carry. A span ends at the next heading of the same level or shallower, so a `####`
    sub-heading stays inside the section it belongs to. An id declared twice keeps both spans and
    membership is satisfied by either: the failure mode of this check is a false accusation, and
    that is the direction to be wrong in.
    """
    lines = text.splitlines()
    levels = [
        (number, len(line) - len(line.lstrip('#')))
        for number, line in enumerate(lines, 1)
        if _HEADING_RE.match(line)
    ]
    spans: dict[str, list[tuple[int, int]]] = {}
    for number, line in enumerate(lines, 1):
        match = _NUMBERED_HEADING_RE.match(line)
        if match is None:
            continue
        level = len(match.group(1))
        end = next(
            (start - 1 for start, depth in levels if start > number and depth <= level), len(lines)
        )
        if end > number:
            spans.setdefault(match.group(2), []).append((number + 1, end))
    return spans


def _git_root(spec_path: Path) -> Path | None:
    """The nearest directory at or above the spec that holds a `.git`, or None outside any."""
    start = spec_path.resolve().parent
    return next((c for c in (start, *start.parents) if (c / '.git').exists()), None)


def _resolve_base(spec_path: Path) -> Path:
    """The directory paths are resolved against: the spec's git root, else its parent."""
    return _git_root(spec_path) or spec_path.resolve().parent


def _main_worktree(toplevel: Path | None) -> Path | None:
    """The main worktree when `toplevel` is a linked worktree, else None (W12, SW51a).

    Read from files, never from git (Part A runs no subprocess): a linked worktree's `.git` is a
    file whose `gitdir:` names a directory holding a `commondir` file, and the main worktree is the
    parent of the common directory that file names. Either value may be relative (git writes
    `commondir` as `../..`), and each resolves against the directory of the file that holds it. A
    submodule's `.git` is a file too, but its gitdir has no `commondir`; that, or anything
    unreadable, is None, and resolution stays as it was.
    """
    if toplevel is None:
        return None
    dot_git = toplevel / '.git'
    try:
        if not dot_git.is_file():
            return None
        first = next(iter(dot_git.read_text(encoding='utf-8').splitlines()), '')
        if not first.startswith('gitdir:'):
            return None
        gitdir = toplevel / first.removeprefix('gitdir:').strip()
        commondir_file = gitdir / 'commondir'
        if not commondir_file.is_file():
            return None
        common = commondir_file.read_text(encoding='utf-8').strip()
        main = (gitdir / common).resolve().parent if common else None
    except (OSError, UnicodeDecodeError):
        return None
    return main if main is not None and main != toplevel.resolve() else None


@dataclass(slots=True)
class _Siblings:
    """Where a `../` path that failed from a linked worktree's toplevel is retried (W12, SW51a).

    One per run, shared by the four resolutions W12 reaches: A5's concept rows and the anchor
    resolution of A6, A11 and A12. B2, D2, A9, A13, A15 and W11 keep the toplevel. `candidates`
    counts the `../` paths that failed from a linked worktree's toplevel, the shape W12 reads; each
    one the main worktree resolves adds a warning naming the path and that base.
    """

    toplevel: Path
    main: Path | None
    candidates: int = 0
    warnings: list[Warning] = field(default_factory=list)

    @classmethod
    def of(cls, spec_path: Path) -> '_Siblings':
        toplevel = _git_root(spec_path)
        return cls(toplevel or spec_path.resolve().parent, _main_worktree(toplevel))

    def resolve(self, path: str, where: str, *, file: bool) -> Path | None:
        """The main worktree's `path` when it exists there (a file, if `file`), with a W12.

        `where` is the finding's coordinate (`path:line`, a ledger row, the concept map); the
        message names the path itself either way.
        """
        if self.main is None or not _PARENT_PREFIX_RE.match(path):
            return None
        self.candidates += 1
        target = self.main / path
        if not (target.is_file() if file else target.exists()):
            return None
        cited = f'`{where}`' if path in where else f'`{path}` ({where})'
        self.warnings.append(
            Warning(
                'W12',
                f'WARN: {cited} does not resolve from this linked worktree ({self.toplevel}) '
                f'and was resolved against the main worktree {self.main} instead, where the '
                'sibling is checked out: the citation reads that checkout, which may be on '
                'another revision than this branch expects.',
                f'W12:{path}',
            )
        )
        return target


def _field(body: str, name: str) -> str:
    """The value of a '- **Name:** value' line in a block, or '' if absent."""
    for line in body.splitlines():
        match = re.match(rf'^[\-*\s]*{name}[\s*]*:[\s*]*(.*?)[\s*]*$', line, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return ''


def _field_lines(body: str, name: str, *, qualified: bool = False) -> list[str]:
    """Every line of a block that writes the `name` field: two leave its value ambiguous.

    `qualified` counts a label that goes on past the name too, spaces and asterisks aside: with
    punctuation other than a possessive `'s`, a digit, or a word that begins with `round`, as in
    `Amendment verdict (round 2):`.
    """
    qualifier = r'(?:(?![\s*]|[\'\u2019]s\b)(?:[\W\d_]|round).*)?' if qualified else ''
    return [
        line
        for line in body.splitlines()
        if re.match(rf'^[\-*\s]*{name}[\s*]*{qualifier}:', line, re.IGNORECASE)
    ]


_SPEC_KINDS = ('series', 'single-change')
_DECLARE_SMALLER = (
    'add it, or — when this spec really is one change with nothing to decompose — declare '
    '`- **Kind:** single-change` in the header (KEEL-B01: the declaration relaxes the absent '
    'trio; a section that IS present is still checked in full)'
)


def _declared_kind(header: str) -> tuple[str, Violation | None]:
    """The header's declared spec kind, or ('' , Violation) when it names an unknown one.

    A kind keel cannot read relaxes nothing — the alternative (silently ignoring it) hands back a
    trio failure with no hint that the declaration was the problem. The violation names the
    offending token, not the row.
    """
    raw = _field(header, 'kind')
    if not raw:
        return '', None
    token = raw.split()[0].strip('`*.,;:').lower()
    if token in _SPEC_KINDS:
        return token, None
    return '', Violation(
        'Kind',
        f'declared spec kind {token!r} is not one of '
        f'{" | ".join(_SPEC_KINDS)} — it relaxes nothing as written.',
        'A0',
    )


# Trees that hold a COPY of source that lives somewhere else. A basename match inside one is never
# the file an anchor means: `dbt_packages/` and `vendor/` joined because an estate that vendors its
# dependencies has the twin sitting next to the source, and a unique match on the twin is unique
# and wrong (0.12.0 §4 covered the in-tree virtualenv; the same defeat through a different door).
# The BUILD outputs are the same class one step further — a compiled `target/run/…` twin of a dbt
# seed resolved uniquely and passed as a WARN — and they are the half of that defeat 0.17.0 left:
# a file nobody edits, copied from one that someone does.
_COPY_TREES = frozenset(
    {
        '.git',
        '.venv',
        'node_modules',
        '__pycache__',
        'site-packages',
        'dbt_packages',
        'vendor',
        'target',
        'build',
        'dist',
        '_build',
    }
)


def _basename_matches(base: Path, path: str) -> tuple[list[Path], list[Path]]:
    """(matches outside copy trees, matches inside them) for the path's basename.

    An in-tree virtualenv must not defeat exactly-one (0.12.0 §4); neither may a vendored
    dependency or a build output. Called only when the anchor failed to resolve as written, so the
    rglob cost is paid only on that path. The copied half is returned rather than dropped so the
    failure can name WHY it refused: a WARN reading "the expansion is unique today" over a copy
    reads as "resolved, carry on", which is worse than failing — the anchor then cites a file that
    exists and is the wrong one.
    """
    name = path.replace('\\', '/').rsplit('/', 1)[-1]
    if not name:
        return [], []
    clean: list[Path] = []
    copied: list[Path] = []
    for candidate in base.rglob(name):
        if not candidate.is_file():
            continue
        parents = set(candidate.relative_to(base).parts[:-1])
        (copied if _COPY_TREES & parents else clean).append(candidate)
    return clean, copied


# A snippet shorter than this (non-space characters, after normalization) is too weak to
# REPAIR from: the uniqueness test is a whitespace-normalized substring match, so a short generic
# token — `return None`, `import re` — can match exactly one line that is a comment or an
# unrelated call site. Such a row is still reported; it is simply never rewritten.
_STRONG_SNIPPET_CHARS = 12


def _snippet_line(lines: list[str], snippet: str, *, exclude: int | None = None) -> int | None:
    """The one line carrying this snippet, or None when it is on none or on several.

    `exclude` is a 1-based line that does not count: a ledger row that quotes its own target is
    itself a line carrying the snippet, and it is the citation, not the thing cited.
    """
    wanted = ' '.join(snippet.split())
    found = [
        n for n, line in enumerate(lines, 1) if n != exclude and wanted in ' '.join(line.split())
    ]
    return found[0] if len(found) == 1 else None


def _strong_snippet(snippet: str) -> bool:
    """Long enough that a unique match is evidence rather than coincidence."""
    return len(''.join(snippet.split())) >= _STRONG_SNIPPET_CHARS


def _snippet_delta(lines: list[str], snippet: str, claimed: int) -> str:
    """The uniform shift a drifted snippet implies, as a cause key suffix, or '' when unknowable.

    Two anchors whose content moved by the same number of lines are one edit, not two defects. A
    snippet found nowhere (or on several lines) gives no delta, and then the violation is its own
    cause — under-grouping is the safe direction: it over-reports causes rather than hiding one.
    """
    found = _snippet_line(lines, snippet)
    return f'drift{found - claimed:+d}' if found is not None else ''


@dataclass(frozen=True, slots=True)
class _Resolved:
    """What an anchor resolved TO: the file it landed in, and that file's lines.

    The file travelled with the lines from 0.19.0 on, because A12's section-membership arm has to
    know whether the anchor landed in the spec that carries the ledger — and a basename expansion
    means the caller cannot re-derive that from the citation it passed in.
    """

    target: Path
    lines: list[str]


def _resolve_anchor(
    base: Path, path: str, line_no: int, where: str, check: str, *, siblings: _Siblings
) -> tuple[_Resolved | None, Violation | None, list[Warning]]:
    """Resolve a `path:line` anchor: (resolution, None, warnings), else (None, Violation, []).

    KEEL-B04: a path that does not resolve as written but whose basename matches exactly one repo
    file resolves to that file, with a WARN naming the expansion — the gate already computed that
    resolution and offered it only as a hint, so a fold of keel's own reviewer's shorthand anchors
    manufactured gate failures. The expansion is a resolution, not a pass: the line range and any
    snippet are still verified against the file it found. Ambiguity (or no match) still fails, and
    the ambiguous message names the candidates.

    A match that exists only inside a copy tree — a vendored dependency or a build output — is
    refused, not expanded, and the message names the twin: KEEL-B04 made expansion possible, and
    expansion into a copy is unique AND wrong; the WARN then reads "resolved, carry on" over a
    file nobody edits.

    SW51a: a `../` citation that fails from a linked worktree's toplevel is retried from the main
    worktree (`siblings`, which records the W12 naming that base); line and snippet are still
    verified against the file it found there.
    """
    target = base / path
    warnings: list[Warning] = []
    if not target.is_file() and _PARENT_PREFIX_RE.match(path):
        # A citation that leaves the repository is never a typo the basename search can repair:
        # expanding it would retarget a sibling's line to an unrelated in-repo file of the same
        # name, with a WARN that reads "resolved, carry on" — the vendored-twin trap through a
        # different door. When the sibling IS on disk the anchor resolved above and never reaches
        # here. From a linked worktree it is retried beside the main worktree (W12); when that
        # misses too, the honest answer is that the citation left the tree.
        sibling = siblings.resolve(path, where, file=True)
        if sibling is None:
            return (
                None,
                Violation(
                    where,
                    f'anchor {path!r} leaves this repository and no sibling resolves at that '
                    'path. The basename search is deliberately NOT applied to a `../` citation: '
                    'expanding it would repoint the anchor at an unrelated file of the same name '
                    'inside this repo. Cite something in-tree, or check out the sibling beside it.',
                    check,
                    f'{check}:{path}:absent-sibling',
                ),
                [],
            )
        target = sibling
    if not target.is_file():
        matches, copied = _basename_matches(base, path)
        if len(matches) != 1:
            candidates = ''
            if matches:
                shown = ', '.join(
                    sorted(match.relative_to(base).as_posix() for match in matches)[:5]
                )
                candidates = (
                    f' {len(matches)} files share that basename ({shown}) — name the one you mean.'
                )
            elif copied:
                # The only match is a COPY — vendored, or built. Refusing names the trap;
                # expanding to it would resolve, warn "unique today", and cite the wrong file.
                twin = sorted(match.relative_to(base).as_posix() for match in copied)[0]
                candidates = (
                    f' The only file of that basename is a generated or vendored copy ({twin}), '
                    'under a dependency or build-output tree this gate never expands to — cite '
                    'the source it was copied from, or the sibling repo, by a path that resolves '
                    'here.'
                )
            return (
                None,
                Violation(
                    where,
                    f'anchor path {path!r} does not exist as a file '
                    f'(anchors are repo-root-relative, e.g. src/pkg/mod.py:42).{candidates}',
                    check,
                    # Every anchor into one missing (or moved) file is the same defect.
                    f'{check}:{path}:missing',
                ),
                [],
            )
        target = matches[0]
        expanded = target.relative_to(base).as_posix()
        warnings.append(
            Warning(
                'W3',
                f'WARN: anchor {path}:{line_no} resolved by unique basename match to '
                f'{expanded}:{line_no} — write anchors repo-root-relative (A6); the expansion is '
                'unique today and a second file of that name would turn this WARN into a failure.',
            )
        )
    lines = target.read_text(encoding='utf-8', errors='replace').splitlines()
    if line_no < 1 or line_no > len(lines):
        return (
            None,
            Violation(
                where,
                f'anchor line {line_no} is out of range ({len(lines)} lines).',
                check,
                # No delta is measurable past end-of-file, so the target is the whole key: one
                # insertion above a self-anchored block overflows every row of it at once.
                f'{check}:{path}:out-of-range',
            ),
            [],
        )
    return _Resolved(target, lines), None, warnings


def _bracket_balance(lines: list[str]) -> tuple[int, bool]:
    """(net unclosed depth, ever-negative?) over Python lines, string/comment-aware.

    Single- and triple-quoted strings are skipped (a triple-quoted string spans lines), so a
    bracket inside a string or a comment does not count. This is a Python-literal notion; callers
    restrict it to `.py`/`.pyi` anchors. A net > 0 is a head-truncated citation (opens a bracket it
    never closes); an ever-negative depth is a tail-truncated one (closes a bracket opened before
    the window) — both mean the observation window stopped mid-literal.
    """
    depth = 0
    ever_negative = False
    quote: str | None = None  # "'" / '"' (single) or a 3-char triple-quote opener
    for line in lines:
        i, n = 0, len(line)
        while i < n:
            if quote is not None:
                if len(quote) == 3:
                    if line[i : i + 3] == quote:
                        quote, i = None, i + 3
                        continue
                    i += 1
                    continue
                ch = line[i]
                if ch == '\\':
                    i += 2  # skip the escaped char
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
            triple = line[i : i + 3]
            if triple in ('"""', "'''"):
                quote, i = triple, i + 3
                continue
            ch = line[i]
            if ch == '#':
                break
            if ch in ('"', "'"):
                quote = ch
            elif ch in _OPEN:
                depth += 1
            elif ch in _CLOSE:
                depth -= 1
                if depth < 0:
                    ever_negative = True
            i += 1
        if quote is not None and len(quote) == 1:
            quote = None  # a single-quoted string does not span lines; a triple-quoted one does
    return depth, ever_negative


# --- checks ------------------------------------------------------------------


def _check_numbered(subsections: list[tuple[str, str]]) -> list[Violation]:
    """A1: there are numbered sections and every section heading is numbered."""
    if not subsections:
        return [
            Violation(
                'Numbered sections',
                'no numbered sections found: expected a "## Numbered sections" section with '
                f'"### §N <title>" subsections — {_DECLARE_SMALLER}.',
                'A1',
            )
        ]
    violations: list[Violation] = []
    for title, _ in subsections:
        if not re.match(r'§\d+\b', title):
            violations.append(
                Violation('Numbered sections', f'section heading is not numbered: {title!r}.', 'A1')
            )
    return violations


def _criterion_paragraph(sub_body: str) -> str | None:
    """The paragraph after a section's `acceptance criterion` marker; None when there is no marker.

    Only the criterion's own paragraph, up to the first blank line, so an EMPTY criterion followed
    by unrelated prose cannot launder A2's >=5-word floor. W8 reads its commands from the same span.
    """
    marker = re.search(r'acceptance\s+criterion', sub_body, re.IGNORECASE)
    if marker is None:
        return None
    return re.split(r'\n[ \t]*\n', sub_body[marker.end() :], maxsplit=1)[0]


def _check_acceptance(subsections: list[tuple[str, str]]) -> list[Violation]:
    """A2: every numbered section has a present, non-trivial acceptance criterion."""
    violations: list[Violation] = []
    for title, sub_body in subsections:
        where = _id_or_title(title)
        para = _criterion_paragraph(sub_body)
        if para is None:
            violations.append(
                Violation(
                    where,
                    'missing an acceptance criterion — the gate searches the literal words '
                    '`acceptance criterion` (any case) and reads the paragraph that follows, '
                    'so a section naming the same idea in other words reads as absent.',
                    'A2',
                )
            )
            continue
        words = _words(para)
        if len(words) < _MIN_CRITERION_WORDS:
            violations.append(
                Violation(
                    where,
                    f'acceptance criterion is trivial ({len(words)} words) — the gate counts the '
                    f'paragraph immediately after the marker and needs >= '
                    f'{_MIN_CRITERION_WORDS}; a criterion split from the marker by a blank line '
                    'is not counted.',
                    'A2',
                )
            )
    return violations


def _check_document_acceptance(text: str) -> list[Violation]:
    """A2 at document scope: a `Kind: single-change` spec with no §N still names its criterion.

    Runs only where the numbered-sections requirement was relaxed away (KEEL-B01). Same floor as
    A2 — a present, non-trivial criterion paragraph — read over the whole spec rather than per
    section, so the relaxation buys a smaller shape and not a weaker promise.
    """
    for marker in re.finditer(r'acceptance\s+criterion', text, re.IGNORECASE):
        para = re.split(r'\n[ \t]*\n', text[marker.end() :], maxsplit=1)[0]
        if len(_words(para)) >= _MIN_CRITERION_WORDS:
            return []
    return [
        Violation(
            'Acceptance criterion',
            'a spec declared `Kind: single-change` carries no non-trivial acceptance criterion '
            f'(a present criterion of >= {_MIN_CRITERION_WORDS} words) — the declaration relaxes '
            'the structural trio, not the observable condition that means the change is done.',
            'A2',
        )
    ]


def _placeholder_token(match: re.Match[str]) -> str:
    """The bare token a `_PLACEHOLDER_RE` match stands for, without its marker punctuation."""
    token = _PLACEHOLDER_TOKEN_RE.search(match.group(0))
    return token.group(0) if token else match.group(0)


def _check_placeholders(text: str, prose: str) -> list[Violation]:
    """A3: no TBD/TODO/FIXME/??? token, and no leftover `<...>` template placeholder, in the spec.

    The angle-bracket idiom is matched on the shared prose view (`_mask_inline_spans`, wrapped spans
    included), so a documented `keel init <target>` stays legal — even wrapped mid-span — while a
    stamped `### §1 <title>` heading or an unfilled `<the observable condition ...>` acceptance
    criterion is caught. The legacy tokens keep scanning the fence-masked line: a backticked `TODO`
    still fires, matching the spec-template's fence-only quoting doctrine.
    TODO with a word after it on the same line is prose, not a placeholder; every other TODO,
    and `# TODO` whatever follows it, fires (`_PLACEHOLDER_RE`).
    """
    violations: list[Violation] = []
    for lineno, (line, masked) in enumerate(
        zip(text.splitlines(), prose.splitlines(), strict=True), 1
    ):
        for match in _PLACEHOLDER_RE.finditer(line):
            violations.append(
                Violation(
                    f'line {lineno}',
                    f'placeholder token {_placeholder_token(match)!r} not allowed.',
                    'A3',
                )
            )
        for match in _ANGLE_PLACEHOLDER_RE.finditer(masked):
            if '://' in match.group(0):  # an autolink <https://...>, not a placeholder
                continue
            violations.append(
                Violation(
                    f'line {lineno}',
                    f'unfilled template placeholder {match.group(0)!r} — replace it with real '
                    'content (angle-bracket placeholders outside `code` are not allowed).',
                    'A3',
                )
            )
    return violations


def _plain_cell(cell: str) -> str:
    """A table cell without its markdown emphasis and backticks: `**Repo**` reads as `Repo`."""
    return re.sub(r'[`*]', '', cell).strip()


def _check_manifest(manifest_body: str | None, section_ids: list[str]) -> list[Violation]:
    """A4: the PR↔section manifest is a true bijection — one section per PR, one PR per section.

    Both sides are checked. The section id is read ONLY from the "Implements section" column (the
    header naming it, else the second column), so a §N mentioned in a "One concern?" / "Depends on"
    comment cell neither breaks the count nor lets a PR smuggle a second section past the gate; and
    a single PR row citing two sections now fails (the scope-bundling A4 exists to forbid).

    An optional `Repo` (or `Repository`) column re-keys the PR side on (section, repo cell): a
    section that spans repositories takes one row per repository, the same pair twice still fails,
    and every section still needs a row. The header and the repo cells are read without markdown
    emphasis or backticks. A blank repo cell is its own key, distinct from every named repository,
    so a manifest without the column, or with it left empty, checks exactly as before (E3c).
    """
    if manifest_body is None:
        return [
            Violation(
                'PR ↔ section manifest',
                f'no "## PR ↔ section manifest" section found — {_DECLARE_SMALLER}, or declare '
                '`- **Phases:** … (Decompose: skipped)` for a round that stops before Decompose.',
                'A4',
            )
        ]
    rows = _table_rows(manifest_body)
    header = rows[0] if rows else []
    section_col = next(
        (i for i, h in enumerate(header) if 'section' in h.lower() or 'implements' in h.lower()),
        1 if len(header) > 1 else 0,
    )
    repo_col = next(
        (
            i
            for i, h in enumerate(header)
            if i != section_col and _plain_cell(h).lower() in ('repo', 'repository')
        ),
        None,
    )
    violations: list[Violation] = []
    cited: list[str] = []
    keys: list[tuple[str, str]] = []
    for row in rows[1:]:
        cell = row[section_col] if section_col < len(row) else ''
        ids = _SECTION_ID_RE.findall(cell)
        cited.extend(ids)
        repo = _plain_cell(row[repo_col]) if repo_col is not None and repo_col < len(row) else ''
        keys.extend((sid, repo) for sid in ids)
        if len(ids) != 1:
            pr = row[0].strip() if row else '(row)'
            violations.append(
                Violation(
                    'PR ↔ section manifest',
                    f'PR row {pr!r} cites {len(ids)} sections in its section column; each PR must '
                    'implement exactly one section.',
                    'A4',
                )
            )
    if not cited:
        violations.append(
            Violation('PR ↔ section manifest', 'manifest has no PR → section rows.', 'A4')
        )
    per_key = Counter(keys)
    for sid in section_ids:
        if sid not in cited:
            violations.append(
                Violation('PR ↔ section manifest', f'section {sid} is not covered by any PR.', 'A4')
            )
        for (key_sid, repo), count in per_key.items():
            if key_sid != sid or count < 2:
                continue
            if repo_col is None:
                in_repo = ''
            else:
                in_repo = f' in repo {repo!r}' if repo else ' with no repo named'
            violations.append(
                Violation(
                    'PR ↔ section manifest',
                    f'section {sid} is covered by {count} PRs{in_repo} (not a bijection).',
                    'A4',
                )
            )
    for sid in dict.fromkeys(cited):
        if sid not in section_ids:
            violations.append(
                Violation(
                    'PR ↔ section manifest',
                    f'manifest cites {sid}, which is not a numbered section.',
                    'A4',
                )
            )
    return violations


def _leading_token(cell: str) -> str:
    """A cell's first word without emphasis, backticks or surrounding punctuation."""
    words = _plain_cell(cell).split()
    return words[0].strip(_CUE_STRIP) if words else ''


def _close_out_rows(sections: list[tuple[str, str]]) -> list[tuple[str, str, str]]:
    """(Act, Execution, Step) per row of the `## Close-out acts` table — W13's candidates (SW57a).

    The table is `| Act | Execution | Step | Precondition |`, the first table of the section; each
    column is found by its header name, as W9's Status is, and a row that stops before a column, or
    a table without it, reads that cell as empty. Execution and Step are read as their leading word,
    so `**owner**` and `` `PR02` `` read as `owner` and `PR02`. With no such section there is
    nothing to read: the table is new, so a spec without it owes nothing.
    """
    lines = _first_table_lines(_find_section(sections, 'close-out', 'acts') or '')
    if not lines:
        return []
    header = [_plain_cell(cell).lower() for cell in _split_cells(lines[0])]
    columns = [
        header.index(name) if name in header else None for name in ('act', 'execution', 'step')
    ]
    rows: list[tuple[str, str, str]] = []
    for line in lines[1:]:
        cells = _split_cells(line)
        act, execution, step = (
            cells[column] if column is not None and column < len(cells) else ''
            for column in columns
        )
        rows.append((_plain_cell(act), _leading_token(execution), _leading_token(step)))
    return rows


def _check_close_out_acts(
    sections: list[tuple[str, str]], manifest_body: str | None
) -> list[Warning]:
    """W13 (SW57a): an owner act placed on a step an agent's session runs, quoting act and PR.

    Series certified acts their executing session could not run — a release whose acceptance
    needed the owner's own checkouts surfaced only at release time. A close-out act whose Execution
    is `owner` belongs to `operator`, the final operator step; on a manifest PR's step, the session
    that builds that PR is asked to run it. A warning: the table records intent, and whether the
    environment would have refused the act is not something the text can tell.
    """
    rows = _table_rows(manifest_body or '')
    prs = {_leading_token(row[0]).lower() for row in rows[1:] if row}
    prs.discard('')
    warnings: list[Warning] = []
    for act, execution, step in _close_out_rows(sections):
        if execution.lower() != 'owner' or step.lower() not in prs:
            continue
        warnings.append(
            Warning(
                'W13',
                f'WARN: close-out act {act!r} is an owner act on step {step!r}, a PR of the '
                'manifest, so the agent session that runs that PR is asked to run it — move it '
                'to the `operator` step, or make it an act an agent can run.',
            )
        )
    return warnings


def _basename(path: str) -> str:
    return path.replace('\\', '/').rsplit('/', 1)[-1]


def _to_be_created(concept_body: str) -> list[str]:
    """The concept→module map's "to be created" paths, in row order (A5 and W8)."""
    return [
        path
        for cells in _table_rows(concept_body)
        if len(cells) >= 2
        and 'to be created' in cells[1].lower()
        and (path := _extract_path(cells[1]))
    ]


def _claims(body: str, path: str, tbc_basenames: list[str]) -> bool:
    """Whether `body` claims the "to be created" `path`: names it, or its basename when unique.

    A5's claim rule, and W8's: A5 asks it of every section at once, W8 of each section alone.
    """
    name = _basename(path)
    return path in body or (
        tbc_basenames.count(name) == 1
        and re.search(rf'(?<![\w./-]){re.escape(name)}', body) is not None
    )


def _check_paths(
    concept_body: str | None,
    subsections: list[tuple[str, str]],
    spec_path: Path,
    *,
    siblings: _Siblings,
) -> list[Violation]:
    """A5: every concept→module path exists, or is 'to be created' and claimed by a section.

    A "to be created" path is claimed by its full repo-root-relative form, or — when a section
    body names the file by its bare basename and that basename is unique among the map's
    "to be created" rows — by the basename (0.12.0 §4: the body/map ergonomics the field hit on
    three consumers). An ambiguous basename keeps the full-path requirement. A `../` path that does
    not exist from a linked worktree's toplevel is retried beside the main worktree (W12, SW51a).
    """
    if concept_body is None:
        return [
            Violation(
                'Concept → module map',
                f'no "## Concept → module map" section found — {_DECLARE_SMALLER}.',
                'A5',
            )
        ]
    base = _resolve_base(spec_path)
    section_text = '\n'.join(sub_body for _, sub_body in subsections)
    rows = [cells for cells in _table_rows(concept_body) if len(cells) >= 2]
    tbc_basenames = [_basename(path) for path in _to_be_created(concept_body)]
    violations: list[Violation] = []
    for index, cells in enumerate(rows):
        module_cell = cells[1]
        if 'module' in module_cell.lower() and 'file' in module_cell.lower():
            continue
        # The header is skipped by what it SAYS, so a header that names only one of the two words
        # is read as a data row and fails as one — "the word 'Module' is not a path" is true and
        # tells the author nothing. The form goes in the message, on the row that can be a header.
        header_hint = (
            ' If this row is the table header, the gate skips a header whose module column names '
            'both words: `| Concept | Module / file |`.'
            if index == 0
            else ''
        )
        path = _extract_path(module_cell)
        if not path:
            continue
        if 'to be created' in module_cell.lower():
            if not _claims(section_text, path, tbc_basenames):
                violations.append(
                    Violation(
                        'Concept → module map',
                        f'"to be created" path {path!r} is not claimed by any section '
                        '(name the path — or its basename, when unique — in the body of the '
                        'section that creates it).',
                        'A5',
                    )
                )
        elif (
            not (base / path).exists()
            and siblings.resolve(path, 'Concept → module map', file=False) is None
        ):
            violations.append(
                Violation(
                    'Concept → module map',
                    f'referenced path {path!r} does not exist (nor marked "to be created").'
                    f'{header_hint}',
                    'A5',
                )
            )
    return violations


# A grep command opens the span (`! grep …` included) or a `$(` substitution inside it — the
# "prints nothing" idiom `test -z "$(grep …)"`.
_GREP_COMMAND_RE = re.compile(r'(?:^!?|\$\()[ \t]*(git[ \t]+grep|grep|rg)(?=\s|$)')
# Per tool, the short options whose value is the next token. A cluster ends at the first such
# letter (`-rne PAT`), and `e`/`f` supply the pattern, so every positional is then a path.
_GREP_VALUE_SHORT = {'grep': 'efmABCdD', 'git grep': 'efmABC', 'rg': 'efgtTmABCMrEj'}
_GREP_VALUE_LONG = frozenset(
    {
        '--regexp',
        '--file',
        '--max-count',
        '--after-context',
        '--before-context',
        '--context',
        '--include',
        '--exclude',
        '--exclude-dir',
        '--glob',
        '--iglob',
        '--type',
        '--type-not',
        '--replace',
        '--max-depth',
        '--threads',
    }
)
_SHELL_OPERATOR_CHARS = frozenset('|&;<>()')


def _substitution_body(rest: str) -> str:
    """`rest` up to the `)` that closes the `$(` it follows; a quoted `)` does not close it."""
    depth, quote = 0, ''
    for index, char in enumerate(rest):
        if quote:
            quote = '' if char == quote else quote
        elif char in '\'"':
            quote = char
        elif char == '(':
            depth += 1
        elif char == ')':
            if depth == 0:
                return rest[:index]
            depth -= 1
    return rest


def _grep_scopes(command: str) -> list[str]:
    """The path arguments of each `grep`, `rg` or `git grep` command in a code span, or [] (W8).

    A command opens the span or a `$(` substitution inside it, read up to its closing `)`.
    """
    scopes: list[str] = []
    for match in _GREP_COMMAND_RE.finditer(command):
        rest = command[match.end() :]
        if match.group(0).startswith('$('):
            rest = _substitution_body(rest)
        scopes += _grep_arguments(' '.join(match.group(1).split()), rest)
    return scopes


def _grep_arguments(tool: str, rest: str) -> list[str]:
    """The path arguments that follow one `tool` command word.

    The first positional is the pattern unless `-e`/`-f` supplied it, and every later positional
    is a path. A pipe, redirect or list operator ends the command. A command naming no path
    searches wherever it runs, so it is not path-scoped and yields nothing.
    """
    try:
        lexer = shlex.shlex(rest, posix=False, punctuation_chars=True)
        lexer.whitespace_split = True
        words = list(lexer)
    except ValueError:  # an unbalanced quote: read the words rather than nothing
        words = rest.split()
    positional: list[str] = []
    pattern_in_option = False
    options_done = False
    stream = iter(words)
    for word in stream:
        if set(word) <= _SHELL_OPERATOR_CHARS:
            if word[0] in '<>' and positional and positional[-1].isdigit():
                positional.pop()  # `2>/dev/null` lexes as `2`, `>`: a descriptor, not a path
            break
        if options_done or word == '-' or not word.startswith('-'):
            quoted = len(word) >= 2 and word[0] == word[-1] and word[0] in '\'"'
            positional.append(word[1:-1] if quoted else word)
        elif word == '--':
            options_done = True
        elif word.startswith('--'):
            name, has_value, _ = word.partition('=')
            if not has_value and name in _GREP_VALUE_LONG:
                next(stream, None)
            pattern_in_option |= name in ('--regexp', '--file')
        else:
            for index, letter in enumerate(word[1:], 2):
                if letter in _GREP_VALUE_SHORT[tool]:
                    if index == len(word):
                        next(stream, None)
                    pattern_in_option |= letter in 'ef'
                    break
    return positional if pattern_in_option else positional[1:]


def _grep_criteria(subsections: list[tuple[str, str]]) -> list[tuple[str, list[str]]]:
    """(section id, path scopes) per path-scoped grep command in a §N criterion paragraph (W8)."""
    found: list[tuple[str, list[str]]] = []
    for title, sub_body in subsections:
        para = _criterion_paragraph(sub_body) or ''
        for span in _INLINE_SPAN_RE.finditer(para):
            if scopes := _grep_scopes(' '.join(span.group(2).split())):
                found.append((_id_or_title(title), scopes))
    return found


def _repo_relative(path: str) -> str:
    """A path argument as the concept map writes one: `/`-separated, no `./`, no trailing `/`."""
    path = path.replace('\\', '/')
    while path.startswith('./'):
        path = path[2:]
    path = path.rstrip('/')
    return '' if path == '.' else path


def _scope_covers(scope: str, path: str) -> bool:
    """Whether a grep path argument reaches `path` (W8).

    It does when it is the path itself, a directory above it, or a glob the shell would expand to
    it once the file exists; `.` is the whole tree.
    """
    scope, path = _repo_relative(scope), _repo_relative(path)
    if not scope:
        return True
    if any(char in scope for char in '*?['):
        return fnmatch.fnmatchcase(path, scope) or fnmatch.fnmatchcase(path, f'{scope}/*')
    return path == scope or path.startswith(f'{scope}/')


def _check_grep_scopes(
    concept_body: str | None, subsections: list[tuple[str, str]]
) -> list[Warning]:
    """W8: a criterion's grep scope covers a path that a DIFFERENT section declares it creates.

    Both halves are already in the spec — the concept map's "to be created" row, claimed by a
    section under A5's rule, and a §N criterion that greps a directory — and nothing joined them.
    When the creating section lands, the scope grows: the criterion now reads a file it was not
    written against, and satisfying it can mean editing or deleting that file's working content.
    A warning, not a violation: a scope over existing structure is often deliberate.
    """
    rows = _to_be_created(concept_body or '')
    basenames = [_basename(path) for path in rows]  # A5's count, duplicate rows included
    created = list(dict.fromkeys(rows))
    claimers = {
        path: list(
            dict.fromkeys(
                _id_or_title(title)
                for title, sub_body in subsections
                if _claims(sub_body, path, basenames)
            )
        )
        for path in created
    }
    warnings: list[Warning] = []
    for section, scopes in _grep_criteria(subsections):
        for scope in scopes:
            for path in created:
                others = [claimer for claimer in claimers[path] if claimer != section]
                if not others or not _scope_covers(scope, path):
                    continue
                warnings.append(
                    Warning(
                        'W8',
                        f"WARN: {section}'s acceptance criterion greps `{scope}`, which covers "
                        f'`{path}` — a path {", ".join(others)} creates (concept map, "to be '
                        'created"). The scope grows when that section lands, so the criterion '
                        'reads a file it was not written against; narrow the scope, or say in the '
                        'criterion whether that file is meant to match.',
                        cause=f'{section} {scope}',
                    )
                )
    return warnings


_BLOCK_HEADING_RE = re.compile(r'^#{2,6}[ \t]+')
# E5b: the anchor-waiver block's heading, at level 2 (a section of its own) or level 3 (inside an
# `## Amendment`, where a certified spec adds it without touching the certified body).
_WAIVER_HEADING_RE = re.compile(r'^#{2,3}[ \t]+anchor waivers\s*$', re.IGNORECASE)


def _heading_blocks(lines: list[str], opens: Callable[[str], object]) -> list[range]:
    """Line ranges of each block whose heading `opens` accepts, up to the next level-2-6 heading."""
    spans: list[range] = []
    start: int | None = None
    for index, line in enumerate(lines):
        if _BLOCK_HEADING_RE.match(line):
            if start is not None:
                spans.append(range(start, index))
            start = index + 1 if opens(line) else None
    if start is not None:
        spans.append(range(start, len(lines)))
    return spans


def _mask_blocks(text: str, opens: Callable[[str], object]) -> str:
    """Space-fill each block whose heading `opens` accepts, offsets preserved."""
    lines = text.splitlines(keepends=True)
    for span in _heading_blocks(lines, opens):
        for index in span:
            lines[index] = re.sub(r'[^\n]', ' ', lines[index])
    return ''.join(lines)


def _mask_fold_ledger(text: str) -> str:
    """Space-fill the `### Fold ledger` sub-table, offsets preserved.

    A ledger row's anchor is A12's construct, and A12 reads it with the ledger's own semantics —
    including W6's repairable drift. A6 and A11 scan the whole document, so without this they
    re-check the same rows under prose semantics and report the SAME defect twice, under a check
    that cannot repair it and with a second fire in the hit-rate ledger. One row, one owner.
    """
    return _mask_blocks(text, lambda heading: 'fold ledger' in heading.lower())


def _mask_anchor_waivers(text: str) -> str:
    """Space-fill every `Anchor waivers` block, offsets preserved, as the ledger is masked.

    A waiver row is a record about an anchor, not prose: its cells (a reason may cite where the
    referent went) are not anchors for A6 or A11 to scan.
    """
    return _mask_blocks(text, _WAIVER_HEADING_RE.match)


def _waiver_rows(text: str) -> list[list[str]]:
    """The data rows of every `Anchor waivers` table (`| Anchor | Reason |`), headers dropped."""
    lines = text.splitlines(keepends=True)
    rows: list[list[str]] = []
    for span in _heading_blocks(lines, _WAIVER_HEADING_RE.match):
        rows += _table_rows(''.join(lines[index] for index in span))[1:]
    return rows


def _anchor_waivers(text: str) -> tuple[frozenset[str], list[Violation]]:
    """E5b (verify-when-present): the anchors the waiver tables exempt from A6, and the bad rows.

    An anchor cannot always resolve by design: its file is in a repository this gate cannot read,
    or a section of the spec itself moves it. A row lists the anchor by its exact `path:line` text
    (the first backticked token of its first cell, else the bare cell) and says why in its second.
    A row with no reason is not a waiver: it fails as A6 and exempts nothing. A spec with no block
    has nothing waived and is checked exactly as before.
    """
    waived: set[str] = set()
    violations: list[Violation] = []
    for cells in _waiver_rows(text):
        span = re.search(r'`([^`]*)`', cells[0])
        anchor = (span.group(1) if span else cells[0]).strip()
        reason = cells[1] if len(cells) > 1 else ''
        if re.search(r'\w', reason):
            waived.add(anchor)
            continue
        violations.append(
            Violation(
                'Anchor waivers',
                f'waiver names no reason for {anchor!r} — a listed anchor is exempt from A6 only '
                'with the reason it cannot resolve here; fill its Reason cell or drop the row.',
                'A6',
            )
        )
    return frozenset(waived), violations


def _wrapped_under_heading(text: str, match: re.Match[str]) -> bool:
    """Whether an anchor's snippet came from the line under a heading. A heading is a block of one
    line, so what opens the next line starts another block and is not the anchor's snippet."""
    if '\n' not in text[match.end(2) : match.start(3)]:
        return False
    line_start = text.rfind('\n', 0, match.start()) + 1
    return _HEADING_LINE_RE.match(text, line_start) is not None


def _check_anchors(
    text: str, spec_path: Path, *, siblings: _Siblings
) -> tuple[list[Violation], list[Warning]]:
    """Code-grounding: every `path:line` anchor resolves, and any quoted snippet matches."""
    base = _resolve_base(spec_path)
    violations: list[Violation] = []
    warnings: list[Warning] = []
    for match in _ANCHOR_RE.finditer(text):
        path, line_text, snippet = match.group(1), match.group(2), match.group(3)
        if not _anchor_shaped(path):
            continue  # a `host:port`, IP, or version literal — not a file anchor
        if snippet is not None and _wrapped_under_heading(text, match):
            snippet = None
        where = f'{path}:{line_text}'
        reason = _bad_anchor_platform(path)
        if reason is not None:
            violations.append(
                Violation(where, f'anchor path {path!r} is not portable ({reason}).', 'A6')
            )
            continue
        line_no = int(line_text)
        resolved, violation, resolve_warnings = _resolve_anchor(
            base, path, line_no, where, 'A6', siblings=siblings
        )
        warnings += resolve_warnings
        if violation is not None:
            violations.append(violation)
            continue
        if snippet is not None and resolved is not None:
            lines = resolved.lines
            actual = ' '.join(lines[line_no - 1].split())
            if ' '.join(snippet.split()) not in actual:
                violations.append(
                    Violation(
                        where,
                        f'interpreted {snippet!r} (the backticked token after the anchor) as a '
                        f'snippet to match against line {line_no}; remove it or make it an exact '
                        'substring of that line.',
                        'A6',
                        f'A6:{path}:{delta}'
                        if (delta := _snippet_delta(lines, snippet, line_no))
                        else '',
                    )
                )
    return violations, warnings


def _check_anchor_ranges(
    text: str, spec_path: Path, *, siblings: _Siblings
) -> tuple[list[Violation], list[Warning]]:
    """A11: a `path:lo-hi` range anchor must close every bracket it opens (string/comment-aware).

    A range whose `hi` line leaves a bracket opened inside the range unclosed is a truncated
    citation (the observation window stops mid-literal). Verify-when-present: fires only on
    `path:lo-hi` range anchors; single-line `path:line` anchors (A6) are untouched. The
    bracket-balance is a Python-literal notion, so it runs only for `.py`/`.pyi` anchors — a range
    into a non-code file still has its file/line resolved, but is not balance-checked.
    """
    base = _resolve_base(spec_path)
    violations: list[Violation] = []
    warnings: list[Warning] = []
    for match in _ANCHOR_RANGE_RE.finditer(text):
        path, lo, hi = match.group(1), int(match.group(2)), int(match.group(3))
        if not _anchor_shaped(path):
            continue
        where = f'{path}:{lo}-{hi}'
        reason = _bad_anchor_platform(path)
        if reason is not None:
            violations.append(
                Violation(where, f'anchor path {path!r} is not portable ({reason}).', 'A11')
            )
            continue
        resolved, violation, resolve_warnings = _resolve_anchor(
            base, path, hi, where, 'A11', siblings=siblings
        )
        warnings += resolve_warnings
        if violation is not None:
            violations.append(violation)
            continue
        if lo < 1 or lo > hi or resolved is None:
            violations.append(Violation(where, f'anchor range {lo}-{hi} is malformed.', 'A11'))
            continue
        if path.endswith(('.py', '.pyi')):
            net, ever_negative = _bracket_balance(resolved.lines[lo - 1 : hi])
            if net > 0 or ever_negative:
                violations.append(
                    Violation(
                        where,
                        f'anchor range :{lo}-{hi} does not close every bracket it opens (or closes '
                        'one opened before it) — quote the literal complete or not at all.',
                        'A11',
                    )
                )
    return violations, warnings


_FOLD_NONE = frozenset({'', 'none', 'noneoutstanding', 'na', 'nil'})

# Anchor, optionally a `lo-hi` RANGE, optionally followed by a backticked snippet (0.12.0 §8):
# `path:line` `snippet`. The snippet makes in-range drift detectable — a bare line number survives
# an edit that moves content within range; the snippet does not. The range form is the standing
# field ask (T1.4): a reviewer confirming a fold against several lines had to either drop the
# range or record a line the fix does not live on.
_LEDGER_ANCHOR_RE = re.compile(r'`?([^`\s]*[./][^`\s]*):(\d+)(?:-(\d+))?`?(?:[ \t]+`([^`]+)`)?$')


def _ledger_anchor(cells: list[str]) -> re.Match[str] | None:
    """The first fold-ledger cell that IS an `artifact:line` confirmation, in any column.

    A12 read `cells[2]` positionally (KEEL-B03), so a ledger carrying a round, a severity or a
    disposition column failed on rows whose anchor was perfectly good and simply not third. A
    finding id (`FM-1`) or a target section (`§1`) cannot match — the token needs a `.`/`/` and a
    `:line` — so scanning left to right cannot pick up the wrong cell.
    """
    for cell in cells:
        match = _LEDGER_ANCHOR_RE.match(re.sub(r'\*', '', cell).strip())
        if match is not None:
            return match
    return None


# E6a: a fold that introduces a new test instrument marks its row, at the head of the Confirmed
# cell, and owes the command that read the finding's `consumed_input` chain plus what it printed.
_NEW_INSTRUMENT_FORM = 'new-instrument: `<command>` <its output>'
_NEW_INSTRUMENT_RE = re.compile(r'^\**new-instrument\**\s*:(.*)$', re.IGNORECASE | re.DOTALL)
_CODE_SPAN_RE = re.compile(r'`([^`]+)`')


def _new_instrument_claim(cells: list[str]) -> str | None:
    """The rest of the cell a row marks `new-instrument:`, or None for an unmarked row.

    Read from whichever cell BEGINS with the marker — the read-what-it-is rule `_ledger_anchor`
    applies — so a ledger with extra columns is read correctly; a finding id, a `§N` or an anchor
    cannot begin with it.
    """
    for cell in cells:
        match = _NEW_INSTRUMENT_RE.match(cell.strip())
        if match is not None:
            return match.group(1).strip()
    return None


def _records_command_and_output(claim: str) -> bool:
    """True if the claim carries a backticked command (two or more tokens) with output after it."""
    for span in _CODE_SPAN_RE.finditer(claim):
        if len(span.group(1).split()) >= 2:
            return re.search(r'\w', claim[span.end() :]) is not None
    return False


# SW13: a ledger whose header names a `Sibling sweep` column owes, per row, the command run over
# the changed fact's other statements and the lines it changed, or `none`. A dash is how a markdown
# table writes an empty cell, so it is read as one; `none` is the declaration.
_SIBLING_SWEEP_RE = re.compile(r'sibling[\s-]+sweep\b', re.IGNORECASE)
_EMPTY_CELL_RE = re.compile(r'[-\u2013\u2014]?')  # nothing, or a hyphen, en dash or em dash


def _sibling_sweep_column(header: list[str]) -> int | None:
    """The index of the header cell named `Sibling sweep`, or None when the ledger has none.

    Read by HEADER NAME, as `_ledger_target_section` reads the target, so the column may sit
    anywhere; a ledger without it is the legacy shape and owes nothing (verify-when-present).
    """
    return next(
        (index for index, cell in enumerate(header) if _SIBLING_SWEEP_RE.match(_plain_cell(cell))),
        None,
    )


def _fold_claimed(cert_body: str) -> bool:
    """R1 trigger: True if the certification's 'folded in' field names a non-trivial fold.

    Only the FIRST word is tested against the clean set, so an elaborated clean certify ("none found
    — the review surfaced nothing to fold") still dozes instead of demanding a ledger for a fold
    that never happened.
    """
    for line in cert_body.splitlines():
        if 'folded in' in line.lower():
            _, _, value = line.partition(':')
            # skip leading markdown junk (e.g. the bold-close `**`) to the first word with content
            normalized = (re.sub(r'[^a-z0-9]', '', w.lower()) for w in value.split())
            first = next((w for w in normalized if w), '')
            return first not in _FOLD_NONE
    return False


def _ledger_rows(cert_body: str | None) -> list[list[str]]:
    """The fold ledger's data rows (header dropped) — A12's constructs, and its candidate count."""
    if cert_body is None:
        return []
    ledger = next(
        (sub for title, sub in _subsections(cert_body) if 'fold ledger' in title.lower()), None
    )
    return (_first_table_rows(ledger) if ledger else [])[1:]


# A13's register grammar. An order's id is a line-initial `RR-<n>` token, after at most the
# markdown punctuation a heading, a list item or a table cell puts in front of it — so the ids a
# register DECLARES are exactly the ones a reader sees as entries, and a mention of `RR-03` inside
# a paragraph is a reference, not a second declaration.
_REGISTER_ID_RE = re.compile(r'^[#\-*|>\s]*\*{0,2}(RR-\d+)\*{0,2}\b', re.MULTILINE)
# The four dispositions a ledger row may carry. `§N` is checked against the spec's own sections;
# the other three carry their own obligation, and DEVIATED's is the one a session cannot satisfy
# alone.
_DEFERRED_RE = re.compile(r'^DEFERRED\b[\s—:-]*(.*)$', re.IGNORECASE | re.DOTALL)
_DEVIATED_RE = re.compile(r'^DEVIATED\b[\s—:-]*(.*)$', re.IGNORECASE | re.DOTALL)
_RATIFIED_RE = re.compile(r'ratified\s+by\s+(\S.*)$', re.IGNORECASE | re.DOTALL)
_OUT_OF_SCOPE_RE = re.compile(r'^OUT[\s-]*OF[\s-]*SCOPE\b', re.IGNORECASE)


def register_ids(register_text: str) -> list[str]:
    """The order ids a requirements register declares, in file order, deduplicated."""
    seen: dict[str, None] = {}
    for match in _REGISTER_ID_RE.finditer(register_text):
        seen.setdefault(match.group(1).upper(), None)
    return list(seen)


def _register_path(header: str) -> str:
    """The register the header declares, or '' — `none` is a declaration that there is none.

    Read from the leading token, exactly as `Certification artifact:` reads its path (KEEL-B03):
    a field that carries a path plus a trailing parenthetical still resolves, and a leading `none`
    declares no register whatever follows it — the template's own line is the menu
    `none | <path …>`, which a fresh `keel new-spec` stamp carries unedited.
    """
    declared = re.sub(r'[`*]', '', _field(header, 'requirements')).strip()
    token = declared.split()[0] if declared else ''
    if token.rstrip('.,;:').lower() in {'', 'none', 'n/a', '-', '—'}:
        return ''
    return token


def _ledger_dispositions(ledger_body: str | None) -> list[tuple[str, str]]:
    """(order id, disposition) per data row of the `## Requirements ledger` table."""
    rows: list[tuple[str, str]] = []
    for cells in _table_rows(ledger_body or ''):
        if len(cells) < 2:
            continue
        ident = re.sub(r'[`*]', '', cells[0]).strip()
        if not re.fullmatch(r'RR-\d+', ident, re.IGNORECASE):
            continue  # the header row, and any prose row that is not an order
        rows.append((ident.upper(), re.sub(r'[`*]', '', cells[-1]).strip()))
    return rows


def _declared_requirement_ids(header: str, spec_path: Path) -> int:
    """How many orders A13 had the opportunity to check — 0 when no register is declared.

    Shares `_register_path` and `register_ids` with the check itself, so the denominator cannot
    drift from the numerator when the register's grammar changes.
    """
    declared = _register_path(header)
    if not declared:
        return 0
    register = _resolve_base(spec_path) / declared
    if not register.is_file():
        return 1  # the declaration itself is the one construct the check reads
    return len(register_ids(register.read_text(encoding='utf-8', errors='replace'))) or 1


def _check_requirements_ledger(
    header: str, sections: list[tuple[str, str]], section_ids: list[str], spec_path: Path
) -> list[Violation]:
    """A13: a spec that declares a requirements register accounts for every order in it.

    The owner's order was the one load-bearing input to this method with no durable artifact: it
    lived in a chat message, was paraphrased into a compaction summary, and a substituted
    mechanism then read as a design choice that four blind pre-mortems had nothing to check it
    against. This check does not judge whether a disposition is RIGHT — that stays Part B — only
    that every declared order has one, and that the one disposition a session must not write for
    itself is not written by one.

    Silent unless the header declares a register: a project that keeps none presents no
    candidates, and saying nothing about it is a different fact from passing it.
    """
    declared = _register_path(header)
    if not declared:
        return []
    where = 'Requirements ledger'
    register = _resolve_base(spec_path) / declared
    if not register.is_file():
        return [
            Violation(
                where,
                f'the header declares a requirements register at {declared!r} and no file '
                'resolves there (the path is repo-root-relative, like an anchor). A declared '
                'register that cannot be read gates nothing.',
                'A13',
                f'A13:{declared}:missing',
            )
        ]
    ids = register_ids(register.read_text(encoding='utf-8', errors='replace'))
    if not ids:
        return [
            Violation(
                where,
                f'{declared} declares no orders — an id is a line-initial `RR-<n>` token (in a '
                'heading, a list item or a table cell). A register with no ids is a declaration '
                'that checks nothing.',
                'A13',
                f'A13:{declared}:empty',
            )
        ]
    ledger_body = _find_section(sections, 'requirements', 'ledger')
    if ledger_body is None:
        return [
            Violation(
                where,
                f'{declared} declares {len(ids)} order(s) and this spec carries no '
                '`## Requirements ledger` section. Each declared order needs a row naming the '
                '§N that satisfies it, DEFERRED with its trigger, OUT-OF-SCOPE, or DEVIATED.',
                'A13',
                f'A13:{declared}:no-ledger',
            )
        ]
    rows = _ledger_dispositions(ledger_body)
    mapped = {ident for ident, _ in rows}
    known = set(ids)
    violations = [
        Violation(
            where,
            f'{ident} is declared in {declared} and has no ledger row. An order this spec '
            'neither satisfies, defers, nor declares out of scope is exactly the silent '
            'omission the ledger exists to make impossible.',
            'A13',
            f'A13:{declared}:unaccounted',
        )
        for ident in ids
        if ident not in mapped
    ]
    for ident, disposition in rows:
        if ident not in known:
            violations.append(
                Violation(
                    where,
                    f'ledger row {ident} names no order in {declared} — the id drifted, or the '
                    'register moved under the spec.',
                    'A13',
                    f'A13:{declared}:unknown-id',
                )
            )
            continue
        violations += _check_disposition(ident, disposition, section_ids, where)
    return violations


def _check_disposition(
    ident: str, disposition: str, section_ids: list[str], where: str
) -> list[Violation]:
    """One ledger row's disposition, against the four legal forms."""
    if not disposition:
        return [
            Violation(
                where,
                f'{ident} has an empty disposition — write the §N that satisfies it, '
                '`DEFERRED — <trigger>`, `OUT-OF-SCOPE`, or '
                '`DEVIATED — ratified by <operator>: <what they said>`.',
                'A13',
            )
        ]
    if _OUT_OF_SCOPE_RE.match(disposition):
        return []
    if (deviated := _DEVIATED_RE.match(disposition)) is not None:
        ratified = _RATIFIED_RE.search(deviated.group(1))
        if ratified is None or not ratified.group(1).strip(' .:—-'):
            return [
                Violation(
                    where,
                    f'{ident} is DEVIATED and names no ratification. A deviation from the '
                    "owner's own order is the one disposition the session writing the spec "
                    'cannot grant itself: record `DEVIATED — ratified by <operator>: <what they '
                    'said>`, or change the order in the register.',
                    'A13',
                    f'A13:{ident}:self-ratified',
                )
            ]
        return []
    if (deferred := _DEFERRED_RE.match(disposition)) is not None:
        if not deferred.group(1).strip(' .:—-'):
            return [
                Violation(
                    where,
                    f'{ident} is DEFERRED with no trigger — name the condition that reopens it, '
                    'or the deferral is an omission with a label on it.',
                    'A13',
                )
            ]
        return []
    refs = re.findall(r'§\d+', disposition)
    if not refs:
        return [
            Violation(
                where,
                f'{ident} carries {disposition!r}, which is none of the four dispositions: a '
                '`§N` that satisfies it, `DEFERRED — <trigger>`, `OUT-OF-SCOPE`, or '
                '`DEVIATED — ratified by <operator>: <what they said>`.',
                'A13',
            )
        ]
    numbered = set(section_ids)
    return [
        Violation(
            where,
            f'{ident} is satisfied by {ref}, which is not a numbered section of this spec.',
            'A13',
        )
        for ref in refs
        if ref not in numbered
    ]


# A path that ends in `.md`, and what may point inside the page: `#heading`, `:12` or `:12-20`.
_PAGE_PATH_RE = re.compile(r'(.*\.md)(?:#.*|:\d+(?:-\d+)?)?', re.IGNORECASE)
_UNREAD_DESIGN = (
    'WARN: the `Design:` field holds a `.md` path and no page was read from it: write the path '
    'first, bare, or in backticks when it has a space, as in `docs/design/orders.md`, or write '
    '`none`.'
)


# A `.md` path in the text after the page that is read: in a code span, or a word.
_OTHER_PAGE_RE = re.compile(
    r'`([^`]*[^\s`]\.md)(?!\.?[^\W_])[^`]*`|([^\s,;|`*"\'<>()\[\]]+\.md)(?!\.?[^\W_])',
    re.IGNORECASE,
)
_LINK_TARGET_RE = re.compile(r'\]\(\s*<?([^()\s>]+)[^()]*\)')


def _design_line(lines: list[str]) -> int:
    """The index of the line with the `Design:` field that is read, or the count of the lines."""
    return next((i for i, line in enumerate(lines) if _field_lines(line, 'design')), len(lines))


def _design_field(header: str) -> str:
    """The value of the `Design:` field, with the indented lines right below that open no item."""
    lines = header.splitlines()
    at = _design_line(lines)
    below = takewhile(re.compile(r'\s+(?!(?:[-*+]|\d+[.)])\s)\S').match, lines[at + 1 :])
    return ' '.join([_field(header, 'design'), *map(str.strip, below)]).strip()


def _named_design(header: str) -> tuple[str, bool]:
    """The design page the header names, or '', and whether its field holds a path not read.

    The path is the first word of the value, or the whole code span that the value begins with. A
    value that begins with `none` or a web address names no page, whatever follows; any other value
    with `.md` in it may be a path in a form that this does not read, and gets a warning. So does
    the menu of the template, `none | <path>`, with a path written in it and `none` still there.
    """
    value = _design_field(header)
    has_path = re.search(r'\.md(?![^\W_])', value, re.IGNORECASE) is not None
    first, *rest = re.split(r'(?=[\s|])', re.sub(r'[`*]', '', value).strip(), maxsplit=1)
    if first.rstrip('.,;:').lower() == 'none':
        return '', has_path and re.match(r'\s*\|(?!\s*<)', ''.join(rest)) is not None
    if '://' in first:
        return '', False
    span = _INLINE_SPAN_RE.match(value)
    path = span.group(2).strip() if span is not None else first
    if (match := _PAGE_PATH_RE.fullmatch(path.rstrip('.,;:'))) is not None:
        return match.group(1), False
    return '', has_path


def _check_design_field(header: str, page: str, spec_path: Path) -> list[Warning]:
    """A15: a warning where a person does not see what is read from the `Design:` field.

    The field is read in a comment too, and only the first path of its value is. `page` is that
    path, or '' when the field names none.
    """
    from keel.design_page import _mask_comments  # which reads with this module's parsers

    found: list[Warning] = []
    lines = header.splitlines()
    at = _design_line(lines)
    shown = _mask_comments('\n'.join(lines)).split('\n')
    if at < len(lines) and not _field_lines(shown[at], 'design'):
        # Out of its comment, it would still be read before the one that a person sees.
        seen = _design_line(shown)
        what = (
            f'and it is the one that is read, not the one on line {seen + 1}: delete it.'
            if seen < len(shown)
            else 'and it is the one that is read: take it out of the comment, or delete it.'
        )
        found.append(
            Warning(
                'A15', f'WARN: the `Design:` field on line {at + 1} stands in a comment, {what}'
            )
        )
    value = _mask_comments(_design_field(header))
    others = _other_pages(value, page, spec_path) if page else []
    if others:
        found.append(
            Warning(
                'A15',
                f'WARN: the `Design:` field names {", ".join(f"`{path}`" for path in others)} too, '
                f'and only `{page}` was read, since a spec has one design page: put the other in '
                'parentheses, or take it out of the field.',
            )
        )
    return found


def _other_pages(value: str, page: str, spec_path: Path) -> list[str]:
    """The `.md` paths of a value after the page that is read, outside parentheses, each once.

    The target of a link is one. The page itself is none, nor is a saved reading of it, written from
    the root of the repository, from the spec's folder or as a name alone.
    """
    span = _INLINE_SPAN_RE.match(value)
    rest = value[span.end() :] if span is not None else value.partition(page)[2]
    rest = _LINK_TARGET_RE.sub(r'] \1 ', rest)
    while (without := re.sub(r'\([^()]*(?:\)|$)', ' ', rest)) != rest:
        rest = without
    paths = [match.group(1) or match.group(2) for match in _OTHER_PAGE_RE.finditer(rest)]
    root, folder = _resolve_base(spec_path).as_posix(), spec_path.resolve().parent.as_posix()

    def places(path: str) -> set[str]:
        path = re.sub(r'\.reading(?:-r[1-9]\d{0,2})?(?=\.md$)', '', path.replace('\\', '/'))
        beside = [posixpath.dirname(read)] if '/' not in path else []
        return {posixpath.normpath(posixpath.join(at, path)) for at in (root, folder, *beside)}

    read = posixpath.normpath(posixpath.join(root, page.replace('\\', '/')))
    return [path for path in dict.fromkeys(paths) if '://' not in path and read not in places(path)]


def _check_design_page(declared: str, spec_path: Path) -> tuple[list[Violation], list[Warning]]:
    """A15: the design page a spec names passes its own checks and does not wait for the owner.

    The path is read from the root of the repository, as a register's is. Each violation of the
    page is one of A15 with the page's own id in the text; the page's length is not reported here.
    """
    from keel.design_page import check_design, describe  # which reads with this module's parsers

    path = _resolve_base(spec_path) / declared
    how = 'The spec names this file in its `Design:` field, and `none` there turns the check off.'
    try:
        page = check_design(path)
    except OSError as exc:
        cause = exc.__cause__ or exc
        reason = getattr(cause, 'strerror', None) or cause
        return [
            Violation(
                declared,
                f'this design page cannot be read at {path} ({reason}): give the path of a file of '
                f'UTF-8 text, from the root of the repository. {how}',
                'A15',
            )
        ], []
    found = [describe(violation) for violation in page.violations]
    if found:
        found[-1] = f'{found[-1]} {how}'
    elif page.unanswered:
        found = [
            f'the design waits for the owner, with {len(page.unanswered)} answer(s) missing: '
            f'`keel check-design {shlex.quote(declared)}` lists them. Write each one under '
            '"Answers", with its date.'
        ]
    warnings = [
        Warning('A15', f'WARN: {declared}: {warning.message.removeprefix("WARN: ")}')
        for warning in page.warnings
    ]
    return [Violation(declared, message, 'A15') for message in found], warnings


_SOLO_SECTION_RE = re.compile(r'^\*{0,2}(§\d+)\*{0,2}$')


def _ledger_target_section(cells: list[str], header: list[str]) -> str:
    """The one `§N` a fold-ledger row names as its target, or '' when it names none unambiguously.

    Read by HEADER NAME, falling back to the cell that IS a bare `§N` — the read-what-it-is rule
    `_ledger_anchor` already applies to the confirmation cell (KEEL-B03), so a ledger carrying a
    round or severity column is read correctly. A row naming two sections presents no candidate
    rather than a guess, and a row naming none is silent: membership is verify-when-present.
    """
    column = next(
        (
            index
            for index, cell in enumerate(header)
            if 'target' in cell.lower() or 'section' in cell.lower()
        ),
        None,
    )
    if column is not None and column < len(cells):
        ids = _SECTION_ID_RE.findall(cells[column])
        return ids[0] if len(ids) == 1 else ''
    solo = [match.group(1) for cell in cells if (match := _SOLO_SECTION_RE.match(cell.strip()))]
    return solo[0] if len(solo) == 1 else ''


def _ledger_landing(
    resolved: _Resolved,
    lo: int,
    hi: int | None,
    where: str,
    path: str,
    *,
    spec_spans: dict[str, list[tuple[int, int]]] | None,
    target_section: str,
) -> Violation | None:
    """E1a: the row's confirmation must land on content, and inside the section the row names.

    A12 resolved the coordinate and stopped there, so a row could name `§1` and be confirmed
    against a blank line, a heading, or a line three sections away — all three resolve, and the
    row's own target cell was never read. Two programmes measured it (8 of 35 rows wrong, then 90
    of 125) while the gate printed `OK`, and both repaired it with a throwaway script because
    nothing told them the rows had gone wrong.

    The scope is stated rather than implied. The blank refusal holds for ANY target file: a fold
    confirmed against an empty line confirms nothing wherever that line is. The heading refusal and
    membership holds only where the named span exists, which is the spec that carries the ledger —
    `spec_spans` is None for every other target. A row naming no `§N` makes no claim to check
    (verify-when-present), and a `§N` this spec does not declare is A8's dangling reference.

    A section's OWN heading line counts as inside it. That is not a softening: it is the boundary
    this repository's own ledgers already drew. Three of its specs anchor every row at the heading
    of the section that row names, deliberately and consistently, and refusing them would make a
    correct record read as the failure this check exists to name. A heading belonging to some
    OTHER section is that failure, and still fails — named as the section it landed in.

    The cause keys group by failure kind per file, because that is what the incident is: one edit
    above a self-anchored ledger moves every row at once, and 90 rows is one thing to fix.
    """
    lines, span = resolved.lines, (f'{lo}-{hi}' if hi else str(lo))
    numbers = range(lo, (hi or lo) + 1)
    if all(not lines[number - 1].strip() for number in numbers):
        return Violation(
            where,
            f'the confirmation anchors {path}:{span}, which is blank — a coordinate that resolves '
            'is not a record of anything. Cite the line the fold actually changed.',
            'A12',
            f'A12:{path}:blank-anchor',
        )
    if spec_spans is None:
        return None
    spans = spec_spans.get(target_section) if target_section else None
    if not spans:
        return None
    # `start - 1` is the section's own heading line: the cite-the-section convention, allowed.
    if any(start - 1 <= number <= end for start, end in spans for number in numbers):
        return None
    landed = next(
        (
            f'the heading of {section}' if start - 1 == lo else f'inside {section}'
            for section, other in spec_spans.items()
            for start, end in other
            if start - 1 <= lo <= end
        ),
        'outside every numbered section',
    )
    return Violation(
        where,
        f'the row names {target_section} but the confirmation {path}:{span} is {landed} — a fold '
        'recorded against another section is a stale coordinate, not a record. Re-anchor the '
        'ledger (`keel re-anchor <spec> --by-content <ref>`), or correct the target section.',
        'A12',
        f'A12:{path}:section-drift',
    )


def _check_fold_ledger(
    cert_body: str | None, spec_path: Path, text: str, *, siblings: _Siblings
) -> tuple[list[Violation], list[Warning]]:
    """A12 + R1: a claimed fold carries a ledger, and every row lands where the row says it did.

    R1 (a deliberate DoR tightening, NOT verify-when-present): a certification whose 'folded in'
    field names a non-trivial fold MUST carry a `### Fold ledger` with >=1 data row — so the DC3
    transformation-verification cannot be skipped by omission. A clean certify (folded in: none)
    dozes, so it does not retro-break. A12: when ledger rows are present, each row's `artifact:line`
    confirmation must resolve, land on content, and — when it points into this spec and the row
    names a `§N` — land inside that section (`_ledger_landing`); it does not judge the fold's
    correctness, which stays Part B (ADR-0002). The blank/prose-cell case is exactly what A6 does
    not catch. A row marked `new-instrument:` also owes a backticked command and its output in that
    cell (E6a); the marker is new, so the arm is verify-when-present and no older ledger fails it.
    A ledger whose header names a `Sibling sweep` column owes a filled cell there on every row, and
    `none` fills it (SW13); the column is new, so a ledger without it is checked as before.
    """
    if cert_body is None:
        return [], []
    ledger = next(
        (sub for title, sub in _subsections(cert_body) if 'fold ledger' in title.lower()), None
    )
    table = _first_table_rows(ledger) if ledger else []
    header, rows = (table[0] if table else []), _ledger_rows(cert_body)
    if not rows:
        if _fold_claimed(cert_body):
            return [
                Violation(
                    'Fold ledger',
                    'the certification claims a fold but carries no `### Fold ledger` rows; '
                    'record one row (finding, target, artifact:line, confirmed) per finding (R1).',
                    'R1',
                )
            ], []
        return [], []
    base = _resolve_base(spec_path)
    spec_spans = _section_line_spans(text)
    spec_target = spec_path.resolve()
    sweep_column = _sibling_sweep_column(header)
    violations: list[Violation] = []
    warnings: list[Warning] = []
    for cells in rows:
        where = f'Fold ledger {cells[0].strip() if cells else "(row)"}'
        if len(cells) < 3:
            violations.append(
                Violation(
                    where,
                    'fold-ledger row is malformed — it needs finding, target, `artifact:line`, '
                    'and confirmed cells; a short row carries no resolving anchor (R1/A12).',
                    'A12',
                )
            )
            continue
        # A row wider than its header is a column break, checked before the anchor search: with
        # the anchor read from any column (KEEL-B03) a split row can still carry a resolving
        # anchor, and the row would otherwise pass while its cells mean something else entirely.
        if header and len(cells) > len(header):
            violations.append(
                Violation(
                    where,
                    f'fold-ledger row split into {len(cells)} cells where the header has '
                    f'{len(header)} — a bare `|` inside a cell is a column break; backtick the '
                    'cell content or escape it as `\\|`.',
                    'A12',
                )
            )
            continue
        # E6a, verify-when-present: only a row marked `new-instrument:` owes its grounding command,
        # and the anchor below is still checked — a row can be wrong in both ways at once.
        claim = _new_instrument_claim(cells)
        if claim is not None and not _records_command_and_output(claim):
            violations.append(
                Violation(
                    where,
                    f'the row is marked `new-instrument:` but its confirmation reads {claim!r} — a '
                    'fold that introduces a new test instrument records the command that read the '
                    "finding's consumed_input chain and what it printed, not a word. The form is "
                    f'{_NEW_INSTRUMENT_FORM}, the command a backticked span of two or more tokens, '
                    'e.g. new-instrument: `git grep -n load_run_id src/` -> 1 hit, src/run.py:41.',
                    'A12',
                )
            )
        # SW13, verify-when-present: only a ledger whose header names the column owes the cell. A
        # row that stops short of the column renders that cell empty, and is read the same way.
        if sweep_column is not None:
            sweep = cells[sweep_column] if sweep_column < len(cells) else ''
            if _EMPTY_CELL_RE.fullmatch(re.sub(r'[`*\s]', '', sweep)):
                violations.append(
                    Violation(
                        where,
                        'the ledger carries a `Sibling sweep` column and this row leaves it empty '
                        "— a fold that changes one statement of a fact leaves the fact's other "
                        'statements as they were. Record the command run over them and the lines '
                        'it changed, e.g. `git grep -n retry_limit docs/ src/` -> changed '
                        'docs/ops.md:12, or `none`.',
                        'A12',
                    )
                )
        match = _ledger_anchor(cells)
        if match is None:
            read = re.sub(r'\*', '', cells[2]).strip()
            violations.append(
                Violation(
                    where,
                    f'no cell in this fold-ledger row is an `artifact:line` confirmation — the '
                    f'confirmation column reads {read!r}. The row shape this gate reads is '
                    '`| Finding | Target section | artifact:line | Confirmed |`: anchor the row '
                    'to `path:line` or `path:lo-hi`, e.g. `docs/design/your-spec.md:142`, in '
                    'whichever cell holds it; an optional backticked snippet after it is '
                    'verified against those lines.',
                    'A12',
                )
            )
            continue
        path, lo = match.group(1), int(match.group(2))
        hi = int(match.group(3)) if match.group(3) else None
        # A range resolves on its LAST line, exactly as A11 does; a single anchor is lo == hi.
        resolved, violation, resolve_warnings = _resolve_anchor(
            base, path, hi or lo, where, 'A12', siblings=siblings
        )
        warnings += resolve_warnings
        if violation is not None:
            violations.append(violation)
            continue
        if resolved is None:
            continue
        lines = resolved.lines
        if hi is not None:
            if lo < 1 or lo > hi:
                violations.append(Violation(where, f'anchor range {lo}-{hi} is malformed.', 'A12'))
                continue
            # A range cell earns A11's guarantee too: a confirmation that stops mid-literal is a
            # truncated citation whether it sits in prose or in a ledger row.
            if path.endswith(('.py', '.pyi')):
                net, ever_negative = _bracket_balance(lines[lo - 1 : hi])
                if net > 0 or ever_negative:
                    violations.append(
                        Violation(
                            where,
                            f'fold-ledger range :{lo}-{hi} does not close every bracket it opens '
                            '(or closes one opened before it) — quote the literal complete or not '
                            'at all.',
                            'A12',
                        )
                    )
                    continue
        snippet = match.group(4)
        if snippet is not None:
            window = ' '.join(' '.join(lines[lo - 1 : hi or lo]).split())
            if ' '.join(snippet.split()) not in window:
                span = f'{lo}-{hi}' if hi else str(lo)
                delta = _snippet_delta(lines, snippet, hi or lo)
                found = _snippet_line(lines, snippet)
                # W6: the fold IS recorded against real, locatable content and only the coordinate
                # is stale, so this is a repair, not a defect. Scoped three ways, because each
                # exclusion is a case where the repair would be a guess: a weak snippet can match a
                # coincidental line; a RANGE cannot be repaired at all (the snippet's original
                # offset inside the window is unrecoverable, so the shift is underdetermined); and
                # a snippet on no line or on several has nothing to resolve to. A6 prose anchors
                # keep failing outright — they are the author's citations, not a machine-repairable
                # ledger, and `_snippet_delta` would lose its last producer if they moved too.
                if found is not None and hi is None and _strong_snippet(snippet):
                    warnings.append(
                        Warning(
                            'W6',
                            f'WARN: {where} — snippet {snippet!r} is not on line {span} but is on '
                            f'line {found} ({path}:{found}); the fold is recorded against real '
                            'content and the line number is stale. `keel re-anchor <spec>` '
                            'rewrites it.',
                            # The same grouping the violation path had: one insertion above a
                            # self-anchored ledger drifts every row by one delta, and that is one
                            # edit to make, not N findings to read.
                            f'W6:{path}:{delta}' if delta else '',
                        )
                    )
                else:
                    violations.append(
                        Violation(
                            where,
                            f'fold-ledger snippet {snippet!r} does not match line {span} '
                            '(in-range drift: the anchored content moved — re-anchor the row).',
                            'A12',
                            f'A12:{path}:{delta}' if delta else '',
                        )
                    )
                # Either way the coordinate is already reported as stale, and where a stale
                # coordinate landed is not a second finding.
                continue
        landing = _ledger_landing(
            resolved,
            lo,
            hi,
            where,
            path,
            spec_spans=spec_spans if resolved.target.resolve() == spec_target else None,
            target_section=_ledger_target_section(cells, header),
        )
        if landing is not None:
            violations.append(landing)
    return violations, warnings


def _check_adr_numbers(text: str, spec_path: Path) -> list[Warning]:
    """A7 (warn): a cited ADR number should match an existing ADR of that name, or be free.

    A WARN since 0.22.0, by the disposition docs/evidence.md pre-registered: zero fires on 79
    field candidates across 42 revisions, with the positive control firing.
    """
    adr_dir = _resolve_base(spec_path) / 'docs' / 'adr'
    warnings: list[Warning] = []
    for match in _ADR_REF_RE.finditer(text):
        rel, number = match.group(1), match.group(2)
        declared = Path(rel).name
        existing = [p.name for p in adr_dir.glob(f'{number}-*.md')] if adr_dir.exists() else []
        if existing and declared not in existing:
            warnings.append(
                Warning('A7', f'WARN: {rel} — ADR number {number} is already used: {existing}.')
            )
    return warnings


def _symbol_defined(target: Path, symbol: str) -> bool:
    """A9: a name is 'defined' as a top-level def/class/assignment or an __all__ entry."""
    name = symbol.split('.', 1)[0]  # a further .member is out of A9's scope
    src = target.read_text(encoding='utf-8', errors='replace')
    # Column 0 only: the DoR contract is a *top-level* (importable) def/class/assignment, so a
    # function-local of the same name does not satisfy a `Reuse:` target.
    defs = (
        rf'^(?:async\s+)?def\s+{re.escape(name)}\b',
        rf'^class\s+{re.escape(name)}\b',
        rf'^{re.escape(name)}\s*[:=]',
    )
    if any(re.search(pattern, src, re.MULTILINE) for pattern in defs):
        return True
    return re.search(rf'__all__[^\n]*[\'"]{re.escape(name)}[\'"]', src, re.DOTALL) is not None


def _check_references(text: str, spec_path: Path) -> list[Violation]:
    """A9: every Model-on/Reuse reference present resolves (path exists; symbol defined)."""
    base = _resolve_base(spec_path)
    violations: list[Violation] = []
    for match in _MODEL_ON_RE.finditer(text):
        rel = match.group(1).strip()
        if not (base / rel).exists():
            violations.append(
                Violation('Model-on', f'reference path {rel!r} does not exist.', 'A9')
            )
    for match in _REUSE_RE.finditer(text):
        ref = match.group(1).strip()
        rel, _, symbol = ref.partition('::')
        target = base / rel
        if not target.exists():
            violations.append(
                Violation(f'Reuse {ref}', f'reference path {rel!r} does not exist.', 'A9')
            )
        elif symbol and not _symbol_defined(target, symbol):
            violations.append(
                Violation(f'Reuse {ref}', f'symbol {symbol!r} is not defined in {rel}.', 'A9')
            )
    return violations


def _check_section_refs(text: str, prose: str, section_ids: list[str]) -> list[Violation]:
    """A8: every bare intra-spec §N reference resolves to a numbered section.

    The `§` glyph is reserved for the spec's own sections; a `§N` that is part of a sub-decimal
    (`§4.5`), on a `###` heading line (a definition, not a reference), backticked (a `§9`-glyph
    mention, masked on the prose view), or preceded by a document/file cue (`doctrine §6`, or the
    trailing ref of a joined range like `ADR-0103 §3/§4`) is left alone. Detection runs on the prose
    view, so a backticked mention no longer fires; the cross-document cue lookback reads the raw
    line at the same offset (offsets are preserved), so a backticked `` `docs/doctrine.md` §6 `` cue
    still suppresses, and a trailing §-ref run is stripped first so a joined range keeps its cue.
    """
    known = set(section_ids)
    violations: list[Violation] = []
    in_references = False
    for lineno, (line, masked) in enumerate(
        zip(text.splitlines(), prose.splitlines(), strict=True), 1
    ):
        heading = re.match(r'^#{2,6}[ \t]+(.+?)[ \t]*$', line)
        if heading is not None:
            # A References section cites OTHER documents by their own section numbers; the glyph
            # there is never a claim about this spec's sections (KEEL-B03).
            in_references = 'reference' in heading.group(1).lower()
        if in_references:
            continue
        if line.lstrip().startswith('#'):  # a heading defines a section, it is not a ref
            continue
        for match in _SECTION_REF_RE.finditer(masked):
            before = _TRAILING_SECREFS_RE.sub('', line[: match.start()])
            # Punctuation-only tokens (an opening paren, a dash) are not cues and must not hide
            # the one behind them: `docs/doctrine.md` (§6) lost its document cue to the '('.
            toks = [
                stripped
                for token in re.findall(r'\S+', before)
                if (stripped := token.lower().strip(_CUE_STRIP))
            ]
            last = toks[-1] if toks else ''
            prev = toks[-2] if len(toks) >= 2 else ''
            # cross-document: a *.md file, a listed cue word, a standards id (ADR-0002, PEP8), or a
            # standards id split from its number ("RFC 9110 §15" → last='9110', prev='rfc').
            if (
                last.endswith('.md')
                or last in _DOC_CUES
                or _DOC_ID_CUE_RE.match(last) is not None
                or (
                    last.isdigit() and (prev in _DOC_CUES or _DOC_ID_CUE_RE.match(prev) is not None)
                )
            ):
                continue
            sid = f'§{match.group(1)}'
            if sid not in known:
                violations.append(
                    Violation(
                        f'line {lineno}',
                        f'reference {sid} resolves to no numbered section — `§` is '
                        "reserved for this spec's own sections. To cite another document's "
                        'section, put a cue before the glyph (`docs/doctrine.md '
                        f'§6`, `ADR-0002 §3`) or backtick the mention; a verbatim quote that '
                        "carries another document's §N goes in a fenced block, which is masked "
                        'before every check.',
                        'A8',
                    )
                )
    return violations


def _status_currency_warning(header: str, cert_body: str | None) -> list[Warning]:
    """§10 (0.12.0): a recorded certification while the header still says draft is a currency slip.

    WARN, not violation — the class recurred on release specs but it is a stale coordinate, not a
    forgery. Silent when the header carries no Status field at all (pre-template specs), when the
    Status has moved past draft, or when nothing is certified yet.
    """
    if cert_body is None:
        return []
    status = _field(header, 'status')
    if not status or status.split()[0].lower() != 'draft':
        return []
    if _verdict_head(_field(cert_body, 'verdict')) not in ('CERTIFIED', 'CONDITIONAL-CERTIFY'):
        return []
    return [
        Warning(
            'W2',
            "WARN: the header Status still says 'draft' though a certification is recorded — keep "
            'the coordinate system current (update the Status field).',
        )
    ]


_VERDICT_TOKEN_RE = re.compile(r'\s*([A-Za-z][A-Za-z-]*)')


def _verdict_head(raw: str) -> str:
    """The leading verdict token of a Verdict value or verdict line, uppercased ('' if none).

    Leading-token semantics: hyphens are kept whole (`CONDITIONAL-CERTIFY` is one token) and
    trailing text — prose, §2's `pre-mortem-review@<version>` identity suffix — is inert.
    """
    match = _VERDICT_TOKEN_RE.match(raw)
    return match.group(1).upper() if match else ''


def _saved_verdict_head(artifact_text: str) -> str | None:
    """The token of a saved pass's LAST line-anchored `PREMORTEM-VERDICT:` line; None with none."""
    anchored = [
        line
        for line in artifact_text.splitlines()
        if line.lstrip().startswith('PREMORTEM-VERDICT:')
    ]
    return _verdict_head(anchored[-1].split(':', 1)[1]) if anchored else None


def _saved_spec_hash(artifact_text: str) -> str | None:
    """The hash a saved pass records as `Spec-hash:`, lowercased; None when it records none."""
    recorded = _field(artifact_text, 'spec-hash')
    return recorded.split()[0].strip('`').lower() if recorded else None


# The last sentence of W7 and of W5, save on an operator close.
_CLEARS_HASH_MISMATCH = (
    'A certification artifact that records the current `Spec-hash` clears this, and so does a '
    "CERTIFIED pass that is not the series review's and records it, named as the "
    '`Amendment artifact:` of the latest '
    "`### Amendment review`, with that review's `Amendment verdict:` CERTIFIED and its "
    '`Amendment reviewer:` filled.'
)


def _amendment_review_covers(cert_body: str, spec_path: Path, current_hash: str) -> bool:
    """SW70b: whether the latest `### Amendment review` records a saved CERTIFIED pass on this spec.

    `cert_body` has its fenced text masked. Only the latest subsection that names an amendment
    review, or writes an `Amendment verdict:` line, is read, and its saved pass is not a file that a
    `Series artifact:` names. A condition that fails, or cannot be read, returns False, which leaves
    W5 or W7 in place.
    """
    reviews = [
        (title, body)
        for title, body in _subsections(cert_body)
        if ('amendment' in title.lower() and 'review' in title.lower())
        or _field_lines(body, 'amendment verdict', qualified=True)
    ]
    if not reviews:
        return False
    title, review = reviews[-1]
    # Titled another way, the latest one counts and is not read, so no retraction is skipped.
    if not re.match(r'amendment[ \t]+review\b', title, re.IGNORECASE):
        return False
    read = ('amendment verdict', 'amendment artifact', 'amendment reviewer')
    if any(len(_field_lines(review, name, qualified=True)) != 1 for name in read):
        return False
    ref = _first_path_token(_field(review, 'amendment artifact'))
    if (
        not ref
        or _verdict_head(_field(review, 'amendment verdict')) != 'CERTIFIED'
        or not _field(review, 'amendment reviewer')
    ):
        return False
    base = _resolve_base(spec_path)
    target = base / ref
    try:
        # One pass counts once, and the SERIES pass read the PR briefs, not this amendment.
        if not target.is_file() or any(
            _same_file(base / _first_path_token(_field(line, 'series artifact')), target)
            for line in _field_lines(cert_body, 'series artifact')
        ):
            return False
        saved = target.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return False
    return _saved_verdict_head(saved) == 'CERTIFIED' and _saved_spec_hash(saved) == current_hash


def _check_certification_artifact(
    cert_body: str, spec_path: Path
) -> tuple[list[Violation], list[Warning]]:
    """B2 (0.12.0, verify-when-present): the certification's named artifact exists and agrees.

    No artifact named (field absent, or present with an empty value — the template ships it
    empty, so a scaffolded field is absent, not broken): an adoption WARN, nothing more. An
    artifact named: it must exist and carry a line-anchored `PREMORTEM-VERDICT:` line whose LAST
    occurrence's leading token equals the recorded Verdict's (a column-0 schema quote above the
    real verdict is inert); its `Spec-hash:` — when recorded — is compared against the current
    canonical hash, and a mismatch WARNs ("certified against an earlier revision") rather than
    fails, because a post-certification edit is exactly what a mismatch looks like. An amendment
    review that covers the current spec clears that warning (`_amendment_review_covers`). B2 raises
    the forgery cost from one typed line to a consistent saved artifact; it does NOT prove a blind
    pass ran — that residual trust stays named (ADR-0002, ADR-0014).
    """
    ref = _first_path_token(_field(cert_body, 'certification artifact'))
    if not ref:
        return [], [
            Warning(
                'W4',
                'WARN: the certification names no artifact — B2 verifies one when present; save '
                "the pass's returned output per definition-of-ready.md Part B and reference it "
                '(`Certification artifact:`).',
            )
        ]
    where = 'Certification artifact'
    target = _resolve_base(spec_path) / ref
    if not target.is_file():
        return [
            Violation(
                where,
                f'referenced artifact {ref!r} does not exist as a file — that is the leading path '
                'token of the field; the path is repo-root-relative, like an anchor, and any '
                'trailing prose (a round note, a prior-round path) is ignored.',
                'B2',
            )
        ], []
    artifact_text = target.read_text(encoding='utf-8', errors='replace')
    artifact_head = _saved_verdict_head(artifact_text)
    if artifact_head is None:
        return [
            Violation(
                where,
                f'artifact {ref!r} carries no line-anchored `PREMORTEM-VERDICT:` line — it does '
                "not look like a saved pre-mortem pass's output. The line this gate reads starts "
                'the line (indentation aside) and leads with the bare token: '
                '`PREMORTEM-VERDICT: CERTIFIED`, trailing prose allowed; where several appear, '
                'the LAST one is the verdict.',
                'B2',
            )
        ], []
    cert_head = _verdict_head(_field(cert_body, 'verdict'))
    violations: list[Violation] = []
    warnings: list[Warning] = []
    if artifact_head != cert_head:
        violations.append(
            Violation(
                where,
                f'artifact verdict token {artifact_head!r} disagrees with the recorded Verdict '
                f'{cert_head!r} — the saved pass is the record; re-run or re-record.',
                'B2',
            )
        )
    recorded_hash = _saved_spec_hash(artifact_text)
    if recorded_hash is not None:
        current_hash = spec_hash(spec_path)
        operator_close = cert_head == 'CONDITIONAL-CERTIFY' and bool(_field(cert_body, 'operator'))
        # An operator close keeps its W5, whatever an amendment review records.
        if recorded_hash != current_hash and (
            operator_close or not _amendment_review_covers(cert_body, spec_path, current_hash)
        ):
            # W7: the hash moved, and removing every declared amendment span brings it back — so
            # the CERTIFIED content is provably intact and what changed is an addition the
            # reviewer never saw. A different fact from "certified against an earlier revision",
            # and derived rather than declared: the comparison recomputes, so the only way to
            # claim it falsely is to leave the certified body genuinely unchanged.
            #
            # One state is excluded, and it is the one the DoR sheet already legislates: on an
            # operator-accepted CONDITIONAL-CERTIFY, a discharged condition moves the hash BY
            # DESIGN and the sheet calls the resulting mismatch the expected honest state of that
            # close. Since the release discipline puts a discharging change in an amendment
            # section, W7 would otherwise eat a signal the method deliberately keeps.
            if not operator_close and recorded_hash == spec_hash_without_amendments(spec_path):
                return violations, [
                    *warnings,
                    Warning(
                        'W7',
                        'WARN: the spec hash moved by a DECLARED amendment — removing the '
                        '`## Amendment` section(s) reproduces the hash the artifact recorded, so '
                        'the certified content is intact and what changed was added after the '
                        'pass. The reviewer has not seen it (B2). '
                        f'{_CLEARS_HASH_MISMATCH}',
                    ),
                ]
            declared_edits = declared_amendment_edits(spec_path)
            if declared_edits:
                # E7b: the author declared that an amendment edits certified sections. Name it —
                # but as a declaration. W7's "certified content intact" is the only claim this
                # gate recomputes; nothing here checks that the declared sections are the ones
                # that changed. The letter stays W5 so ledger counts keep their meaning.
                warning = (
                    'WARN: the spec hash changed by a declared amendment editing '
                    f'{", ".join(declared_edits)} — the reviewer has not seen those sections as '
                    'edited. The declaration is recorded, not verified: re-run the pass on the '
                    'current spec, or accept knowingly (B2).'
                )
            else:
                warning = (
                    'WARN: the artifact was certified against an earlier revision of this spec '
                    '(Spec-hash mismatch) — re-run the pass on the current spec, or accept '
                    'knowingly (B2).'
                )
            # On an operator close (an operator-accepted CONDITIONAL-CERTIFY), a condition
            # discharged after the pass moves the hash by design, so this mismatch is expected —
            # name it, but only there (a blanket clause would bless arbitrary post-cert edits).
            if operator_close:
                warning += (
                    ' On an operator-accepted CONDITIONAL-CERTIFY this mismatch is the expected '
                    'state — a condition discharged after the pass (the operator close, '
                    'definition-of-ready.md Part B).'
                )
            else:
                warning += f' {_CLEARS_HASH_MISMATCH}'
            warnings.append(Warning('W5', warning))
    return violations, warnings


# W11 reads the count the directive asks for on the line before the verdict, in the forms saved
# passes write it: bare, bolded whole (`**Unverified-offline: 5**`), or as a bolded field label
# (`- **Unverified-offline:** 6`), with trailing prose. A schema quote (`<N>`) carries no digits.
_UNVERIFIED_OFFLINE_RE = re.compile(
    r'^[\s>*_-]*unverified-offline[*_]*[ \t]*:[ \t]*[*_]*[ \t]*(\d+)', re.IGNORECASE
)


def _unverified_offline_count(cert_body: str, spec_path: Path) -> int | None:
    """The saved pass's `Unverified-offline: N` under a CERTIFIED verdict, else None (W11).

    None, and no candidate, when the recorded verdict is anything but CERTIFIED, when no artifact
    is named or the named file is missing (B2 owns both), or when the artifact carries no count
    line. Where several count lines appear, the LAST one is the count, as for the verdict line.
    """
    if _verdict_head(_field(cert_body, 'verdict')) != 'CERTIFIED':
        return None
    ref = _first_path_token(_field(cert_body, 'certification artifact'))
    if not ref:
        return None
    target = _resolve_base(spec_path) / ref
    if not target.is_file():
        return None
    counts = [
        match.group(1)
        for line in target.read_text(encoding='utf-8', errors='replace').splitlines()
        if (match := _UNVERIFIED_OFFLINE_RE.match(line))
    ]
    return int(counts[-1]) if counts else None


def _check_unverified_offline(count: int | None) -> list[Warning]:
    """W11 (KEEL-B14): a CERTIFIED pass that left claims needing execution unverified.

    A warning, not a violation: the count cannot tell a claim that needs a live environment, which
    may ride open, from one a read-only agent could still trace statically, which should have been
    traced before certifying. The Definition-of-Ready sheet states that distinction for the
    reviewer; the gate only makes the count visible.
    """
    if not count:
        return []
    return [
        Warning(
            'W11',
            f'WARN: the certified pass reports Unverified-offline: {count} — claims that needed '
            'execution its runner could not do. Only a claim that needs a live environment may '
            'ride open; one a read-only agent can trace statically is traced before certifying '
            '(definition-of-ready.md Part B).',
        )
    ]


def _check_premortem(cert_body: str | None) -> tuple[list[Violation], list[Warning]]:
    """B1: a blind pre-mortem certification (a verdict + a reviewer) is recorded.

    The verdict's leading token must be CERTIFIED, or CONDITIONAL-CERTIFY paired with a named
    Operator — the operator-accepted "ready modulo a named fix" state the prompt already emits. The
    conditional verdict passes with a non-blocking WARN rather than EXIT 1, so a consciously
    accepted spec is not blocked forever; it stays a *form* check (a verdict and an owner were
    RECORDED, not that the spec is correct — ADR-0002). Returns (violations, warnings).
    """
    if cert_body is None:
        return [
            Violation(
                'Pre-mortem certification',
                'no "## Pre-mortem certification" block is recorded; the rule is that a reviewer '
                'other than the author certifies the spec (ADR-0002). This gate reads the record '
                'and cannot check authorship.',
                'B1',
            )
        ], []
    violations: list[Violation] = []
    warnings: list[Warning] = []
    verdict_lines = _field_lines(cert_body, 'verdict')
    if len(verdict_lines) > 1:
        violations.append(
            Violation(
                'Pre-mortem certification',
                f'certification records {len(verdict_lines)} Verdict lines; an appended or '
                'retracted verdict is ambiguous — keep exactly one (edit in place, do not append).',
                'B1',
            )
        )
    raw = _field(cert_body, 'verdict')
    head = _verdict_head(raw)  # the bare verdict token, hyphens kept whole
    # E7a/SW23: how the verdict was reached is RECORDED, never judged — an unknown value is echoed,
    # not rejected, and no value changes pass or fail. It is only named in the messages below.
    source = _field(cert_body, 'verdict source')
    source_note = f' (verdict source: {source})' if source else ''
    if head == 'CERTIFIED':
        pass
    elif head == 'CONDITIONAL-CERTIFY':
        operator = _field(cert_body, 'operator')
        if operator:
            warnings.append(
                Warning(
                    'B1',
                    f'WARN: pre-mortem verdict is CONDITIONAL-CERTIFY, operator-accepted by '
                    f'{operator!r} (ready modulo a named fix) — not a clean CERTIFIED.'
                    f'{source_note}',
                )
            )
        else:
            violations.append(
                Violation(
                    'Pre-mortem certification',
                    'pre-mortem verdict is CONDITIONAL-CERTIFY but names no Operator; an '
                    'operator-accepted conditional certify records the named owner who accepts '
                    '"ready modulo a named fix". The line this gate parses is '
                    '`- **Operator:** <name>` on a line of its own — the label carries no '
                    'parenthesis, so `- **Operator (the owner):** <name>` is read as prose.',
                    'B1',
                )
            )
    else:
        verdict = raw or '(none)'
        violations.append(
            Violation(
                'Pre-mortem certification',
                f'pre-mortem verdict is {verdict!r}, not "CERTIFIED" — the line this gate parses '
                'is `- **Verdict:** CERTIFIED` (trailing prose after the token is allowed), or '
                f'`- **Verdict:** CONDITIONAL-CERTIFY` with a named Operator.{source_note}',
                'B1',
            )
        )
    if not _field(cert_body, 'reviewer'):
        violations.append(
            Violation(
                'Pre-mortem certification',
                'pre-mortem certification: the `Reviewer:` field is missing or empty — the line '
                'this gate parses is `- **Reviewer:** <name>`, the label without a parenthesis of '
                'its own. '
                'The rule that a reviewer other than the author certifies the spec (ADR-0002) is '
                "the author's to keep: this gate cannot check authorship.",
                'B1',
            )
        )
    return violations, warnings


_CONDITIONS_HEADING_RE = re.compile(r'conditions\b', re.IGNORECASE)
_DISCHARGED = frozenset({'met', 'waived'})


def _conditional_rows(cert_body: str | None) -> list[tuple[str, str]]:
    """(row as written, its Status cell) per `### Conditions` row, under a CONDITIONAL-CERTIFY only.

    The table is `| Gates | Condition | Status | Evidence |`, the first table of the subsection; the
    Status column is found by its header name, as the ledger's Sibling sweep is, and a row that
    stops before it, or a table without it, has an empty Status. On any other verdict, or with no
    such subsection, there is nothing to read: the table is new, so a spec without it owes nothing.
    """
    if cert_body is None or _verdict_head(_field(cert_body, 'verdict')) != 'CONDITIONAL-CERTIFY':
        return []
    block = next(
        (sub for title, sub in _subsections(cert_body) if _CONDITIONS_HEADING_RE.match(title)), None
    )
    lines = _first_table_lines(block or '')
    if not lines:
        return []
    header = [_plain_cell(cell).lower() for cell in _split_cells(lines[0])]
    column = header.index('status') if 'status' in header else None
    rows: list[tuple[str, str]] = []
    for line in lines[1:]:
        cells = _split_cells(line)
        status = cells[column] if column is not None and column < len(cells) else ''
        rows.append((line, status))
    return rows


def _check_conditions(cert_body: str | None) -> list[Warning]:
    """W9 (Q5a, KEEL-B15): each CONDITIONAL-CERTIFY condition not met or waived, quoted verbatim.

    B1 accepts an operator-accepted CONDITIONAL-CERTIFY with one generic WARN, which says nothing
    about which condition is still open or what work it holds back. In the field an open condition
    gating a later section went unnoticed when that section's work began. A warning, not a
    violation: the verdict is already operator-accepted, and the table is verify-when-present.
    Status is read by its leading word, so `**met**`, `Met — <date>` and `waived: <reason>` are
    discharged and anything else, an empty cell included, is not.
    """
    warnings: list[Warning] = []
    for row, status in _conditional_rows(cert_body):
        normalized = re.sub(r'[`*]', '', status).strip().lower()
        if re.split(r'[^a-z]', normalized, maxsplit=1)[0] in _DISCHARGED:
            continue
        shown = f'Status {status!r}' if status else 'no Status'
        warnings.append(
            Warning(
                'W9',
                f'WARN: a condition of this CONDITIONAL-CERTIFY is not met or waived ({shown}), '
                'so the work it gates is not cleared — discharge it and record `met` with its '
                f'evidence, or `waived`: {row}',
            )
        )
    return warnings


# W10 reads a hex object name only, from git's default abbreviation (7) up to a full SHA-256. A ref
# name moves on its own, so it would test nothing; and a value that cannot begin with `-` cannot
# reach git as an option.
_COMMIT_SHA_RE = re.compile(r'[0-9a-f]{7,64}', re.IGNORECASE)
_GIT_TIMEOUT_SECONDS = 5


def _recorded_base(cert_body: str | None) -> str:
    """The commit the certification's `- **Base:**` field records, or '' (W10).

    Read as a path-valued field is (`_first_path_token`: the first backticked token, else the first
    word), and kept only when it is a hex object name, so the template's `<...>` placeholder, prose
    and ref names are no candidate.
    """
    token = _first_path_token(_field(cert_body or '', 'base'))
    return token if _COMMIT_SHA_RE.fullmatch(token) else ''


def _base_outside_head(repository: Path, commit: str) -> str:
    """'absent' or 'diverged' when `commit` is not in HEAD's history, else '' (W10).

    The gate's only subprocess calls are in this helper. check-ready is otherwise a pure function
    of the files it reads (cli.py keeps ledger recording in the shell for that reason), and commit
    ancestry cannot be read from files without reimplementing git, so this one question goes to
    git. It fails open: git missing, an OSError, a timeout, or any exit other than the two read
    below (128 from a repository git refuses to read, for one) is silence, never a finding. It
    makes two calls so that a commit that is not there is told apart from a repository git cannot
    read: `rev-parse --verify --quiet` exits 1 only for the first, where `merge-base` exits 128 for
    both.
    """

    def git(*args: str) -> int | None:
        try:
            return subprocess.run(
                ['git', '-C', str(repository), *args],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=_GIT_TIMEOUT_SECONDS,
                check=False,
            ).returncode
        except (OSError, subprocess.SubprocessError):
            return None

    resolved = git('rev-parse', '--verify', '--quiet', f'{commit}^{{commit}}')
    if resolved == 1:
        return 'absent'
    if resolved == 0 and git('merge-base', '--is-ancestor', commit, 'HEAD') == 1:
        return 'diverged'
    return ''


def _check_base(commit: str, repository: Path | None) -> list[Warning]:
    """W10 (Q5b, KEEL-B15): the commit the certification records as `Base:` left HEAD's history.

    A rebase, a reset or a force-push can move a branch away from the state a pass reviewed while
    the spec still reads certified, and B2's spec hash cannot see it: the spec did not change, the
    code under it did. A warning, not a violation: rewriting history is sometimes the plan, and
    the field is new, so a spec without it, or with the template's placeholder, owes nothing.
    Silent outside a repository and whenever git cannot answer (`_base_outside_head`).
    """
    if not commit or repository is None:
        return []
    finding = _base_outside_head(repository, commit)
    if finding == 'absent':
        return [
            Warning(
                'W10',
                f"WARN: the certification's Base commit {commit} does not resolve to a commit in "
                'this repository — history was rewritten and the commit is gone, or it was never '
                'fetched (a shallow clone). Fetch it and diff it against HEAD, or re-run the pass '
                'and record the new Base.',
            )
        ]
    if finding == 'diverged':
        return [
            Warning(
                'W10',
                f"WARN: the certification's Base commit {commit} is not an ancestor of HEAD — the "
                'history the pass reviewed was rewritten (a rebase, a reset, a force-push) or this '
                'branch never contained it, so the certified state may not be the one under gate. '
                'Diff it against HEAD, or re-run the pass and record the new Base.',
            )
        ]
    return []
