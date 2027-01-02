"""The keel CLI: deterministic gates + the init scaffolder."""

import codecs
import contextlib
import json
import os
import subprocess
import sys
from collections.abc import Callable, Iterable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NamedTuple

import typer

from keel import __version__
from keel.bindings import check_bindings
from keel.budget_drift import check_budget_drift
from keel.check_ready import _read_spec_text, check_spec_ready, spec_hash
from keel.decompose_check import check_decomposition
from keel.design_page import (
    WORD_LIMIT,
    ReadingRefusedError,
    check_design,
    describe,
    save_reading,
)
from keel.errors import format_error
from keel.gate_ledger import (
    is_suite_row,
    ledger_path,
    newest_gate_version,
    read_lines,
    record_run,
    version_key,
)
from keel.models import DOR_CHECK_IDS, GateResult
from keel.reanchor import CertifiedBodyError, reanchor
from keel.show import available, body
from keel.survey import survey
from keel.templates import copy_templates, stamp_spec
from keel.vocabulary import (
    DIGEST_CHARS,
    INSTRUCTION_FILES,
    Vocabulary,
    VocabularyError,
    declares_generated,
    find_block,
    git_toplevel,
    nearest_block_dir,
    newline_of,
    place_block,
    project_file,
    render_block,
    resolve,
    user_file,
)
from keel.work_register import (
    KINDS,
    EntryFile,
    State,
    fold,
    fold_folder,
    is_prefix,
    load_object,
)
from keel.work_register_store import (
    PAGE_FILE,
    EntryRefusedError,
    ProgramNotOpenError,
    Refresh,
    Rules,
    WorkRegisterError,
    Written,
    read_rules,
    refresh_page,
    resolve_root,
    write_entry,
)
from keel.work_status import StatusPage, legend_of_codes, legend_of_text, overview

app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    help='keel - method gates and scaffolding',
)

# The commands whose logic is deliberately unimplemented (ADR-0003; `budget-drift`'s recorded
# disposition is removal, backlog KEEL-B30). One home: tests/test_claim_currency.py holds the
# docs that enumerate stubs to this set, in both directions, so a stub that becomes real (or a
# command that joins the set) cannot merge while the prose says otherwise.
STUB_COMMANDS = frozenset({'budget-drift'})


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def _root(
    version: bool = typer.Option(
        False,
        '--version',
        help='Show the keel version and exit.',
        is_eager=True,
        callback=_version_callback,
    ),
) -> None:
    """keel - method gates and scaffolding."""


def _summary(result: GateResult) -> str:
    """The one line that says which copy ran, and how much of it had anything to read.

    A verdict that cannot name the copy that produced it is not auditable: two plugin caches were
    live on one machine, a session ran the older one by `uvx` while the newer was installed, and
    the fact had to be reconstructed from paths afterwards. The counts answer the other half — a
    gate with three applicable checks prints the same `OK` as a gate with twenty, and only one of
    those verdicts means much. A gate that reports no probes still names the version.
    """
    applicable = [probe for probe in result.probes if probe.candidates > 0]
    if not applicable:
        return f'keel {__version__}'
    fired = sum(1 for probe in applicable if probe.fired > 0)
    return f'keel {__version__} — {len(applicable)} checks applicable, {fired} fired'


def _emit(
    run: Callable[[], GateResult],
    *,
    hint: Callable[[GateResult], str | None] | None = None,
) -> None:
    """Run a gate; exit 0 pass, 1 violations, 2 not runnable (stub or missing input)."""
    try:
        result = run()
    except (NotImplementedError, FileNotFoundError) as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from exc
    # Warnings print on BOTH exit paths: they carry standing signals (operator-conditional B1,
    # B2 artifact/hash, kit skew) and a failing spec must not hide them (0.12.0 §1).
    for warning in result.warnings:
        typer.echo(warning.message)
    if result.passed:
        typer.echo('OK')
        typer.echo(_summary(result))
        raise typer.Exit(code=0)
    for violation in result.violations:
        typer.echo(f'{violation.where}: {violation.message}')
    # The report unit: dozens of anchor violations behind one edit are one thing to fix, and the
    # standing complaint about these messages is that they under-specify how to conform.
    grouped = [probe for probe in result.probes if probe.fired > probe.causes > 0]
    if grouped:
        detail = ', '.join(f'{p.check} {p.fired} in {p.causes}' for p in grouped)
        # The re-anchor instruction is true of the anchor checks and of nothing else: A13 groups
        # by register, and telling its reader to re-anchor a block would be advice about a
        # mechanism their finding does not have.
        advice = (
            ' — anchors failing against the same target, or sharing one drift delta, are one '
            'cause. Re-anchor the block (`keel re-anchor <spec>`); do not delete the rows.'
            if any(probe.check in _ANCHOR_CHECKS for probe in grouped)
            else ' — findings sharing a cause are one defect, not that many.'
        )
        typer.echo(f'note: {detail}{advice}')
    if hint is not None and (message := hint(result)):
        typer.echo(message)
    typer.echo(_summary(result))
    raise typer.Exit(code=1)


# The checks whose cause keys group by a moved or missing anchor.
_ANCHOR_CHECKS = frozenset({'A6', 'A11', 'A12', 'W3', 'W6'})
# What `check-anchors` reports: the anchor checks plus W12, the warning a `../` anchor raises when
# it resolves beside a linked worktree's main worktree (SW51a). It is not in `_ANCHOR_CHECKS`
# because a W12 is no cause to re-anchor: the citation is right and the checkout it read is another.
_ANCHOR_FINDINGS = _ANCHOR_CHECKS | {'W12'}
_STRUCTURAL_WHERES = frozenset(
    {'Numbered sections', 'PR ↔ section manifest', 'Concept → module map'}
)
# Shape failures (not absence) that still mean "not built from the template": an un-numbered
# heading (A1), a non-bijection manifest (A4), an empty manifest (A4). Matched lowercase against
# the (capital-PR) violation strings; `not covered by any PR` and A5 path failures are absent.
_MALFORMED_MARKERS = ('not numbered', 'bijection', 'has no pr')


def _spec_template_hint(result: GateResult) -> str | None:
    """Point a hand-written spec at the template when a top-level structure is absent or malformed.

    Fires on the structural-`where` set when the structure is absent (message begins `no `) OR
    malformed in shape: an un-numbered heading (A1), a non-bijection manifest (A4), an empty
    manifest (A4). A coverage slip (`not covered by any PR`) and an A5 path-grounding failure are
    content, not shape — they do NOT fire it, keeping the author loop quiet (ADR-0006).
    """
    suspect = any(
        v.where in _STRUCTURAL_WHERES
        and (
            v.message.startswith('no ')
            or any(marker in v.message.lower() for marker in _MALFORMED_MARKERS)
        )
        for v in result.violations
    )
    if not suspect:
        return None
    return (
        'hint: a required top-level section is missing or malformed — '
        'start from spec-template.md (run `keel new-spec <path>`).'
    )


@app.command('check-ready')
def check_ready_cmd(
    spec: Path,
    structure_only: bool = typer.Option(
        False,
        '--structure-only',
        help='Run Part A (well-formedness) only; skip the B1 pre-mortem check.',
    ),
) -> None:
    """Definition-of-Ready gate for a spec."""

    def run() -> GateResult:
        # The gate is the pure core; recording is the shell's job and is fail-open, so a
        # telemetry fault can change what is written and never what the gate returns.
        result = check_spec_ready(spec, structure_only=structure_only)
        record_run(spec, result, structure_only=structure_only)
        return result

    # Not a GateResult warning: it is about the machine, not the spec, so it has no check letter
    # and no ledger field, and it never changes the exit code.
    newest = newest_gate_version(ledger_path())
    if newest is not None and (version_key(newest) or ()) > (version_key(__version__) or ()):
        # `uv tool upgrade` keeps a git install at the tag it was pinned to, the pin
        # docs/installation.md gives for holding gate semantics still, so the hint gives the form
        # that moves the pin too.
        typer.echo(
            f'WARN: keel {newest} has run on this machine; this is keel {__version__} — '
            'upgrade (uv tool upgrade keel; for a git install pinned at a tag, '
            f'uv tool install --force "git+https://github.com/grimaldost/keel@v{newest}") '
            "or run the plugin's copy"
        )

    # Also not a GateResult warning, for the same reason: it judges the instruction files near the
    # spec, never the spec, and it runs outside `run()` so nothing of it reaches the ledger.
    for line in _vocabulary_notice(spec):
        typer.echo(line)

    _emit(run, hint=_spec_template_hint)


_NOTICE_FIX = 'run keel vocabulary --write'


def _vocabulary_notice(spec: Path) -> list[str]:
    """One WARN line per instruction file beside the nearest block that lacks the current one.

    Silent when no project file applies and no user-level file is present (such a machine cannot
    judge a block that depends on a user-level file), when the project binds no vocabulary, and
    when no block sits on the spec's walk. Any fault yields one line naming it and nothing else;
    it never raises.
    """
    try:
        return _judge_vocabulary_blocks(spec)
    except Exception as exc:  # a notice never breaks the gate, whatever the fault
        defect = str(exc).split('\n', 1)[0].strip() or type(exc).__name__
        return [f'WARN: the vocabulary block could not be judged — {defect}']


def _declares_not_bound(directory: Path) -> bool:
    """Whether the project file that applies to `directory` declares the project not bound.

    A malformed file declares nothing: its fault is reported once a block is found, when the
    vocabulary is resolved there, and a project with no block stays silent.
    """
    try:
        return resolve(directory, assume_scope=True).not_bound is not None
    except VocabularyError:
        return False


def _judge_vocabulary_blocks(spec: Path) -> list[str]:
    start = spec.resolve().parent
    # The silences that need no instruction file come first, so a repository that never adopted
    # the vocabulary has none of its instruction files read.
    project = project_file(start)
    if project is None or not project.is_file():
        user = user_file()
        if user is None or not user.exists():
            return []
    elif _declares_not_bound(start):
        return []
    directory = nearest_block_dir(start)
    if directory is None:
        return []
    vocab = resolve(directory, assume_scope=True)
    if vocab.not_bound is not None or vocab.digest is None:
        return []
    resolved = vocab.digest[:DIGEST_CHARS]
    lines: list[str] = []
    for name in INSTRUCTION_FILES:
        path = directory / name
        if not path.is_file():
            continue
        _, text = _read_instruction_file(path)
        try:
            span = find_block(text)
        except ValueError as exc:
            raise VocabularyError(f'{path}: {exc}') from exc
        if span is None:
            lines.append(
                f'WARN: the vocabulary block in {path} is missing (resolved {resolved}) — '
                + _NOTICE_FIX
            )
        elif span.digest != resolved:
            lines.append(
                f'WARN: the vocabulary block in {path} is stale '
                f'(block {span.digest}, resolved {resolved}) — {_NOTICE_FIX}'
            )
    return lines


@app.command('decompose-check')
def decompose_check_cmd(spec: Path) -> None:
    """Decompose exit gate: a review of the generated series is recorded before anything runs it."""
    # Deliberately not ledgered: the ledger's `mode` is a closed enum over the DoR gate's two
    # modes, so a third one is a schema bump and belongs with the next ledger change, not smuggled
    # in here. Until then `gate-health` reads DoR runs only, which is what it says it reads.
    _emit(lambda: check_decomposition(spec))


@app.command('gate-health')
def gate_health_cmd(
    since: str = typer.Option('', '--since', help='Only runs on or after this date (YYYY-MM-DD).'),
    repo: str = typer.Option('', '--repo', help='Only runs recorded in this repo.'),
) -> None:
    """Read back the gate hit-rate ledger: per check, opportunity and fire rate."""
    path = ledger_path()
    rows = read_lines(path) if path is not None else []
    if since:
        rows = [row for row in rows if row.get('ts', '') >= since]
    if repo:
        # A repo named on the command line is read whole, whatever its name looks like.
        rows = [row for row in rows if row.get('repo') == repo]
    else:
        field = [row for row in rows if not is_suite_row(row)]
        if len(field) < len(rows):
            suite = len(rows) - len(field)
            typer.echo(
                f"{suite} {'row' if suite == 1 else 'rows'} written by keel's own test suite left "
                'out (keel 0.21.0 or older, in a repo named like a pytest tmp_path: test…N).'
            )
        rows = field
    if not rows:
        typer.echo(
            'no runs recorded yet — the ledger is written by `keel check-ready` '
            f'({path or "disabled by KEEL_GATE_LEDGER=off"}).'
        )
        raise typer.Exit(code=0)
    author = [row for row in rows if row.get('mode') == 'structure-only']
    submitted = [row for row in rows if row.get('mode') == 'full']
    typer.echo(
        f'{len(rows)} runs: {len(author)} author loop (--structure-only), '
        f'{len(submitted)} full-gate on a spec submitted as ready. '
        f'{sum(1 for row in submitted if not row.get("passed"))} of the latter were rejected.'
    )
    # candidates, revisions and repos are the units docs/evidence.md's pre-registered dispositions
    # are written in. A revision is the spec's content (`rev`, a prefix of its spec hash), so one
    # revision run twice, or from two directories, is one revision and its candidates count once.
    typer.echo(
        'check  applicable  candidates  revisions  repos  revisions-fired-on  causes  fire-rate'
    )
    for check in sorted(DOR_CHECK_IDS, key=_check_order):
        applicable = [row for row in rows if row.get('probes', {}).get(check, [0])[0] > 0]
        per_revision: dict[object, int] = {}
        for row in applicable:
            key = row.get('rev')
            per_revision[key] = max(per_revision.get(key, 0), row['probes'][check][0])
        repos = {row.get('repo') for row in applicable}
        fired_on = {row.get('rev') for row in applicable if row['probes'][check][1] > 0}
        causes = sum(row['probes'][check][2] for row in applicable)
        rate = f'{len(fired_on) / len(per_revision):.2f}' if per_revision else 'n/a'
        typer.echo(
            f'{check:<6} {len(applicable):>10}  {sum(per_revision.values()):>10}  '
            f'{len(per_revision):>9}  {len(repos):>5}  {len(fired_on):>18}  {causes:>6}  {rate:>9}'
        )
    typer.echo(
        'A check with applicable runs and no fires is CLEAN; one with no applicable runs never '
        "had an opportunity, and its silence says nothing either way. A revision is a spec's "
        'content, counted once wherever it ran, and fire-rate is revisions fired on over '
        'revisions with an opportunity; `repos` counts the directory names runs recorded, so two '
        'worktrees of one repository count twice.'
    )


def _check_order(check: str) -> tuple[str, int]:
    return check[0], int(check[1:])


@app.command('show')
def show_cmd(
    name: str = typer.Argument('', help='The body to print; omit with --list to see the names.'),
    list_names: bool = typer.Option(False, '--list', help='List the bodies this kit serves.'),
) -> None:
    """Print a body from the serving kit — the directive, the check reference, any template."""
    if list_names or not name:
        for key, description in available().items():
            typer.echo(f'{key:<24} {description}')
        raise typer.Exit(code=0)
    try:
        typer.echo(body(name))
    except LookupError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from exc


def _vocabulary_text(path: Path, vocab: Vocabulary) -> list[str]:
    lines = [f'path: {path}', 'layers:']
    for layer in vocab.layers:
        schema = f' ({layer.schema})' if layer.schema else ''
        lines.append(f'  {layer.name}: {layer.source}{schema}')
    lines.append(f'scope: {"in scope" if vocab.in_scope else "not in scope"}')
    if vocab.not_bound is not None:
        lines.append(f'not bound — {vocab.not_bound}')
        return lines
    lines.append('nouns:')
    for noun in vocab.nouns:
        lines.append(f'{noun.name} [{noun.layer}] axis: {noun.axis}')
        for sense in noun.senses:
            lines.append(f'  sense: {sense.text}')
            lines.append(f'    glossary: {sense.glossary}')
        if noun.reading:
            lines.append(f'  reading: {noun.reading}')
        if noun.definition:
            lines.append(f'  definition: {noun.definition}')
    lines.append('allowed:')
    lines.extend(f'  {item.term} [{item.layer}]: {item.note}' for item in vocab.allowed)
    first, *rest = vocab.rule.split('\n')
    lines.append(f'rule: {first}')
    lines.extend(f'  {line}' if line else '' for line in rest)
    lines.append('retired:')
    lines.extend(f'  {item.noun} -> {item.instead}' for item in vocab.retired)
    if vocab.notes:
        lines.append('notes:')
        lines.extend(f'  {note}' for note in vocab.notes)
    lines.append(f'digest: {vocab.digest}')
    return lines


def _block_files(root: Path, named: list[str]) -> list[Path]:
    """The files the block goes in: those named, else the root's AGENTS.md and any CLAUDE.md."""
    if named:
        return list(dict.fromkeys(Path(name).resolve() for name in named))
    first, *others = INSTRUCTION_FILES
    return [root / first, *(root / name for name in others if (root / name).is_file())]


_BLOCK_REPAIR = (
    'leave exactly one begin and one end marker in the file, the begin marker carrying '
    f'{DIGEST_CHARS} lowercase hex digits, or remove both'
)


class _Plan(NamedTuple):
    """What `--write` does to one file, decided before any file is written."""

    path: Path
    raw: bytes | None  # the bytes to write; None leaves the file as it is
    original: bytes | None  # the bytes the file holds now; None when it does not exist
    message: str


def _missing_folder(path: Path) -> VocabularyError:
    return VocabularyError(
        format_error(
            what=f'{path}: its folder does not exist',
            why='keel creates an instruction file, never the folders above it, and a missing '
            'folder is most often a mistyped path',
            fix='create the folder, or name another file with --file',
        )
    )


def _unwritable(path: Path, reason: str) -> VocabularyError:
    return VocabularyError(
        format_error(
            what=f'{path}: cannot be written ({reason})',
            why='the block is placed in every file or in none, so one file keel cannot write '
            'stops them all',
            fix='make it writable, or name other files with --file',
        )
    )


def _read_instruction_file(path: Path) -> tuple[bytes, str]:
    """The file's bytes and their text, or a VocabularyError naming the file."""
    try:
        raw = path.read_bytes()
        return raw, raw.decode('utf-8')
    except (OSError, UnicodeDecodeError) as exc:
        raise VocabularyError(
            format_error(
                what=f'{path}: the instruction file cannot be read as UTF-8 ({exc})',
                why='the block is placed only in a file whose every other byte can be kept',
                fix='save it as UTF-8, or make it readable',
            )
        ) from exc


def _plan_block(vocab: Vocabulary, path: Path) -> _Plan:
    """What `path` should hold, or a VocabularyError naming why it cannot take the block."""
    digest = (vocab.digest or '')[:DIGEST_CHARS]
    if not path.exists():
        if not path.parent.is_dir():
            raise _missing_folder(path)
        if not os.access(path.parent, os.W_OK):
            raise _unwritable(path, 'its folder is not writable')
        raw = render_block(vocab).encode('utf-8')
        return _Plan(path, raw, None, f'created {path} holding the vocabulary block ({digest})')
    original, text = _read_instruction_file(path)
    if declares_generated(text):
        raise VocabularyError(
            format_error(
                what=f'{path}: its first lines declare it generated',
                why='a block written into a generated file is lost when it is next generated',
                fix="put the block in that file's generator, or name other files with --file",
            )
        )
    try:
        had_block = find_block(text) is not None
        placed = place_block(text, render_block(vocab, newline_of(text)))
    except ValueError as exc:
        raise VocabularyError(
            format_error(
                what=f'{path}: {exc}',
                why='keel replaces exactly one block and cannot tell which span is its own',
                fix=_BLOCK_REPAIR,
            )
        ) from exc
    raw = placed.encode('utf-8')
    if raw == original:
        message = f'{path} already carries the current vocabulary block ({digest}); unchanged'
        return _Plan(path, None, original, message)
    if not os.access(path, os.W_OK):
        raise _unwritable(path, 'it is read-only')
    verb = 'replaced the vocabulary block in' if had_block else 'added the vocabulary block to'
    return _Plan(path, raw, original, f'{verb} {path} ({digest})')


def _held_now(path: Path) -> bytes | None:
    """The file's bytes, or None when they cannot be read (which never equals the original)."""
    try:
        return path.read_bytes()
    except OSError:
        return None


def _undo(written: list[_Plan]) -> list[Path]:
    """Put back what each written file held before; return the files that could not be."""
    left: list[Path] = []
    for plan in reversed(written):
        try:
            if plan.original is None:
                plan.path.unlink(missing_ok=True)
            elif _held_now(plan.path) != plan.original:
                plan.path.write_bytes(plan.original)
        except OSError:
            left.append(plan.path)
    return left


def _write_block(vocab: Vocabulary, files: list[Path]) -> None:
    """Place the block in every file, or, on any refusal or failed write, change nothing; exit 2."""
    if vocab.not_bound is not None:
        typer.echo(
            format_error(
                what=f'not bound — {vocab.not_bound} ({vocab.layers[0].source})',
                why='a project that binds no vocabulary has no block to place',
                fix='list the nouns in the project vocabulary file, or leave the files as they are',
            )
        )
        raise typer.Exit(code=2)
    plans: list[_Plan] = []
    refusals: list[str] = []
    for path in files:
        try:
            plans.append(_plan_block(vocab, path))
        except VocabularyError as exc:
            refusals.append(str(exc))
    if refusals:
        typer.echo('\n\n'.join(refusals))
        typer.echo('nothing written.')
        raise typer.Exit(code=2)
    written: list[_Plan] = []
    for plan in plans:
        if plan.raw is None:
            continue
        try:
            plan.path.write_bytes(plan.raw)
        except OSError as exc:
            left = _undo([*written, plan])
            typer.echo(str(_unwritable(plan.path, str(exc))))
            if left:
                typer.echo('could not restore: ' + ', '.join(str(path) for path in left))
            else:
                typer.echo('nothing written.')
            raise typer.Exit(code=2) from exc
        written.append(plan)
    for plan in plans:
        typer.echo(plan.message)
    raise typer.Exit(code=0)


def _check_block(vocab: Vocabulary, files: list[Path]) -> None:
    """Exit 0 when every file's block is current, 1 when one is missing, stale or malformed."""
    if vocab.not_bound is not None:
        typer.echo(f'not bound — {vocab.not_bound}')
        raise typer.Exit(code=0)
    digest = (vocab.digest or '')[:DIGEST_CHARS]
    behind = 0
    malformed = 0
    for path in files:
        if not path.exists():
            if not path.parent.is_dir():
                typer.echo(str(_missing_folder(path)))
                raise typer.Exit(code=2)
            behind += 1
            typer.echo(f'{path}: absent, no vocabulary block (resolved {digest})')
            continue
        try:
            _, text = _read_instruction_file(path)
        except VocabularyError as exc:
            typer.echo(str(exc))
            raise typer.Exit(code=2) from exc
        try:
            span = find_block(text)
        except ValueError as exc:
            malformed += 1
            typer.echo(f'{path}: malformed vocabulary block: {exc} (resolved {digest})')
            continue
        if span is None:
            behind += 1
            typer.echo(f'{path}: no vocabulary block (resolved {digest})')
        elif span.digest != digest:
            behind += 1
            typer.echo(f'{path}: stale block {span.digest}, resolved {digest}')
        else:
            typer.echo(f'{path}: current ({digest})')
    if behind:
        typer.echo('run `keel vocabulary --write` to place the current block.')
    if malformed:
        typer.echo(f'repair each malformed block by hand: {_BLOCK_REPAIR}.')
    if behind or malformed:
        raise typer.Exit(code=1)
    typer.echo(f'every file carries the current vocabulary block ({digest}).')
    raise typer.Exit(code=0)


_FILE_OPTION = typer.Option(
    None,
    '--file',
    metavar='FILE',
    help='With --write or --check: a file to use instead of AGENTS.md and CLAUDE.md; repeatable.',
)


@app.command('vocabulary')
def vocabulary_cmd(
    path: str = typer.Argument(
        '.', help='The directory whose vocabulary to resolve; default: the current one.'
    ),
    as_json: bool = typer.Option(False, '--json', help='Print one JSON object instead of text.'),
    write: bool = typer.Option(
        False, '--write', help="Write the vocabulary block into the root's instruction files."
    ),
    check: bool = typer.Option(
        False, '--check', help='Exit 1 when an instruction file lacks the current block.'
    ),
    files: list[str] | None = _FILE_OPTION,
) -> None:
    """Print the work-unit vocabulary that applies to a directory, with its layers and digest."""
    if write and check:
        typer.echo('--write and --check are exclusive: write the block, or check it.')
        raise typer.Exit(code=2)
    if files and not (write or check):
        typer.echo('--file takes effect with --write or --check.')
        raise typer.Exit(code=2)
    if as_json and (write or check):
        typer.echo('--json prints the vocabulary; it does not combine with --write or --check.')
        raise typer.Exit(code=2)
    if not Path(path).is_dir():
        typer.echo(
            format_error(
                what=f'{path}: not a directory',
                why='`keel vocabulary` resolves the vocabulary for a directory, and git answers '
                'only for one that exists.',
                fix='Point it at an existing directory, or leave PATH out for the current one.',
            )
        )
        raise typer.Exit(code=2)
    resolved = Path(path).resolve()
    try:
        vocab = resolve(resolved, assume_scope=write or check)
    except VocabularyError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from exc
    if write or check:
        targets = _block_files(git_toplevel(resolved) or resolved, files or [])
        (_write_block if write else _check_block)(vocab, targets)
    if as_json:
        payload = {
            'path': str(resolved),
            'in_scope': vocab.in_scope,
            'layers': [asdict(layer) for layer in vocab.layers],
            'nouns': [asdict(noun) for noun in vocab.nouns],
            'allowed': [asdict(item) for item in vocab.allowed],
            'rule': vocab.rule,
            'retired': [asdict(item) for item in vocab.retired],
            'notes': list(vocab.notes),
            'not_bound': vocab.not_bound,
            'digest': vocab.digest,
        }
        typer.echo(json.dumps(payload, ensure_ascii=False))
    else:
        typer.echo('\n'.join(_vocabulary_text(resolved, vocab)))
    raise typer.Exit(code=0)


_SPECS_ARGUMENT = typer.Argument(..., help='The specs to read.')


@app.command('check-anchors')
def check_anchors_cmd(specs: list[Path] = _SPECS_ARGUMENT) -> None:
    """Report each spec's stale anchors, read-only, so a project's CI can bind it (SW67a).

    The A6, A11, A12, W3, W6 and W12 findings of `check-ready --structure-only`, taken from that
    gate's own run rather than re-derived, so the two cannot disagree on what is masked (fenced
    examples, the fold ledger, waived anchors) or resolved. No B1, so an uncertified spec reads like
    a certified one, and no ledger line, since a CI job's runs are not the author's. Exit 0 when
    every spec was read, findings or not; 2 when one cannot be: drift reports, it does not block.
    """
    findings = 0
    unreadable = 0
    for spec in specs:
        try:
            # A read of its own first, so the not-runnable message names this command: the gate's
            # own read says `check-ready` in its Why line.
            _read_spec_text(spec, purpose='check-anchors')
            result = check_spec_ready(spec, structure_only=True)
        except FileNotFoundError as exc:
            typer.echo(str(exc))
            unreadable += 1
            continue
        lines = [
            f'{spec}: {v.check} {v.where}: {v.message}'
            for v in result.violations
            if v.check in _ANCHOR_FINDINGS
        ] + [
            f'{spec}: {w.check}: {w.message.removeprefix("WARN: ")}'
            for w in result.warnings
            if w.check in _ANCHOR_FINDINGS
        ]
        findings += len(lines)
        for line in lines or [f'{spec}: no anchor findings']:
            typer.echo(line)
    read = len(specs) - unreadable
    typer.echo(
        f'keel {__version__} — {read} of {len(specs)} specs read, {findings} anchor findings'
        + (f', {unreadable} unreadable' if unreadable else '')
    )
    raise typer.Exit(code=2 if unreadable else 0)


@app.command('re-anchor')
def reanchor_cmd(
    spec: Path,
    check: bool = typer.Option(False, '--check', help='Report what would change; write nothing.'),
    body: bool = typer.Option(
        False, '--body', help='Also repoint prose anchors — this MOVES the spec hash.'
    ),
    by_content: str = typer.Option(
        '',
        '--by-content',
        metavar='GIT-REF',
        help='Repoint by content: find where each line cited at this git ref sits now.',
    ),
) -> None:
    """Repoint a spec's drifted anchors — from their snippets, or by content against a git ref."""
    try:
        report = reanchor(spec, body=body, write=not check, by_content=by_content)
    except (FileNotFoundError, CertifiedBodyError) as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from exc
    for repair in report.applied:
        verb = 'would repoint' if check else 'repointed'
        typer.echo(f'line {repair.line_no}: {verb} {repair.anchor} -> {repair.corrected}')
    for repair in report.refused:
        typer.echo(f'line {repair.line_no}: left {repair.anchor} alone — {repair.refused}')
    if not report.applied and not report.refused:
        typer.echo('nothing to repoint: every anchor with a snippet is on the line it cites.')
    if report.applied and body and not check:
        typer.echo(
            'NOTE: --body rewrote anchors outside the certification span, so `keel spec-hash` has '
            'moved and the recorded certification now reads as stale (B2/W5). A new pass on the '
            'current spec clears it.'
        )
    raise typer.Exit(code=0)


@app.command('spec-hash')
def spec_hash_cmd(spec: Path) -> None:
    """Print the canonical certification hash of a spec (its certification section excluded)."""
    try:
        digest = spec_hash(spec)
    except FileNotFoundError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from exc
    typer.echo(digest)


class _SaveRefusedError(Exception):
    """A save-premortem refusal: the inputs were read, and the save would break the record."""


def _read_pass_source(source: str) -> str:
    """The pass as text: SOURCE's bytes decoded as UTF-8, CRLF turned to LF.

    Bytes, never a text-mode read: on Windows a text-mode read decodes as cp1252 and turns `§ — →`
    into mojibake. A `.jsonl` SOURCE is a subagent transcript, and the pass is the `message` of the
    input of its LAST `SubagentHandback` tool_use block. Raises OSError or UnicodeDecodeError when
    SOURCE cannot be read, `_SaveRefusedError` when a transcript holds no hand-back.
    """
    if source == '-':
        raw = typer.get_binary_stream('stdin').read()
    else:
        raw = Path(source).read_bytes()
    text = raw.decode('utf-8')
    if source != '-' and Path(source).suffix.lower() == '.jsonl':
        found = _last_handback(text)
        if found is None:
            raise _SaveRefusedError(
                format_error(
                    what=f'No SubagentHandback in the transcript: {source}.',
                    why='From a transcript the pass is the `message` of the last SubagentHandback '
                    'tool_use input, and this file holds none.',
                    fix='Pass the transcript of the subagent that did the pass, or save its '
                    'returned message to a file and pass that.',
                )
            )
        text = found
    return text.replace('\r\n', '\n')


def _pass_or_exit(source: str, command: str) -> str:
    """The pass `_read_pass_source` gives, or the exit of a command that cannot go on without it."""
    try:
        return _read_pass_source(source)
    except _SaveRefusedError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=1) from exc
    except UnicodeDecodeError as exc:
        typer.echo(
            format_error(
                what=f'The pass is not UTF-8: {source}.',
                why=f'{command} reads the pass as UTF-8 bytes and cannot decode it ({exc}).',
                fix='Save the pass as UTF-8, or pass the subagent transcript; a Windows '
                'PowerShell pipe re-encodes stdin unless $OutputEncoding is UTF-8.',
            )
        )
        raise typer.Exit(code=2) from exc
    except OSError as exc:
        typer.echo(
            format_error(
                what=f'The pass cannot be read: {source}.',
                why=f'{command} needs a readable file, `-` or a transcript ({exc}).',
                fix='Pass the file the pass was returned in, or the subagent transcript.',
            )
        )
        raise typer.Exit(code=2) from exc


def _last_handback(transcript: str) -> str | None:
    """The `message` string of the last SubagentHandback tool_use input in a JSONL transcript."""
    found: str | None = None
    # JSONL records end at LF only; `splitlines()` would also cut at U+2028 or U+0085, which JSON
    # writers leave unescaped inside strings. A trailing CR is JSON whitespace.
    for line in transcript.split('\n'):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        message = record.get('message') if isinstance(record, dict) else None
        content = message.get('content') if isinstance(message, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if (
                isinstance(block, dict)
                and block.get('type') == 'tool_use'
                and block.get('name') == 'SubagentHandback'
                and isinstance(block.get('input'), dict)
                and isinstance(block['input'].get('message'), str)
            ):
                found = block['input']['message']
    return found


_SAVE_AS_OPTION = typer.Option(
    ...,
    '--as',
    metavar='PATH',
    help='The file to write; it must not exist. A bare file name is written beside the spec.',
)


@app.command('save-premortem')
def save_premortem_cmd(
    spec: Path,
    source: str = typer.Argument(
        ..., help='The pass: a file, `-` for stdin, or a subagent transcript (.jsonl).'
    ),
    target: str = _SAVE_AS_OPTION,
) -> None:
    """Save a pre-mortem pass verbatim under its `Spec-hash:` header (B2's artifact)."""
    try:
        digest = spec_hash(spec)
    except FileNotFoundError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from exc
    text = _pass_or_exit(source, 'save-premortem')
    # SW86c: a bare name is written beside the spec. The test reads the text as typed, since
    # `Path` drops the `./` that asks for the current folder.
    path = Path(target) if os.path.dirname(target) else spec.parent / target
    shown = os.path.abspath(path)
    name = Path(target).name
    first_line = text.split('\n', 1)[0]
    if name not in first_line:
        typer.echo(
            format_error(
                what=f'The pass does not name {name} on its first line; nothing written to '
                f'{shown}.',
                why='A pass names its save path on its first line (SW12), so a pass meant for '
                f'another round or file cannot land here. Its first line reads: {first_line!r}.',
                fix='Save it under the path its first line names, or name this path in the '
                'dispatch and re-run the pass.',
            )
        )
        raise typer.Exit(code=1)
    try:
        with open(path, 'xb') as handle:
            handle.write(f'Spec-hash: {digest}\n\n{text}'.encode())
    except FileExistsError as exc:
        typer.echo(
            format_error(
                what=f'{shown} already exists; nothing written.',
                why='A saved pass is the record (B2), and save-premortem never overwrites one.',
                fix='A later round saves to `<spec-stem>.premortem-r<N>.md`.',
            )
        )
        raise typer.Exit(code=1) from exc
    except OSError as exc:
        typer.echo(
            format_error(
                what=f'{shown} cannot be written.',
                why=f'The save failed ({exc}).',
                fix='Pass a path in an existing, writable folder.',
            )
        )
        raise typer.Exit(code=2) from exc
    typer.echo(f'saved {shown} (Spec-hash: {digest})')


@app.command('save-reading')
def save_reading_cmd(
    page: Path,
    source: str = typer.Argument(
        ..., help="The reader's report: a file, `-` for stdin, or a subagent transcript (.jsonl)."
    ),
) -> None:
    """Save a design reader's report verbatim beside its page, under the page's hashes."""
    report = _pass_or_exit(source, 'save-reading')
    try:
        saved = save_reading(page, report)
    except ReadingRefusedError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=1) from exc
    except OSError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from exc
    typer.echo(
        f'saved {os.path.abspath(page.with_name(saved.name))} '
        f'(reading {saved.number}, findings: {len(saved.findings)})'
    )


@app.command('check-design')
def check_design_cmd(page: Path) -> None:
    """Check the form of a design page (P1-P6) and say whether it waits for the owner."""
    try:
        found = check_design(page)
    except OSError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from exc
    for violation in found.violations:
        typer.echo(describe(violation))
    typer.echo(f'words: {found.words}')
    if found.words > WORD_LIMIT:
        typer.echo(
            f'WARN: the page has more than {WORD_LIMIT:,} words, not counting comments, "Reading" '
            'and "Answers": make it shorter.'
        )
    for warning in found.warnings:
        typer.echo(warning.message)
    if not found.passed:
        raise typer.Exit(code=1)
    if found.note:
        typer.echo(found.note)
    for question, answer, date in found.answers:
        typer.echo(f'answer: {question} -> {answer} ({date})')
    # The last lines of a page that passes, whoever decides: a caller reads them from the end.
    typer.echo(f'owner: {found.owner}')
    for owed in found.unanswered:
        typer.echo(owed)


def _read_input(source: str) -> bytes:
    """The bytes of a file, or of standard input for `-`; WorkRegisterError when they are not read.

    Bytes, never a text-mode read, which on Windows decodes as cp1252.
    """
    try:
        if source == '-':
            return typer.get_binary_stream('stdin').read()
        return Path(source).read_bytes()
    except OSError as exc:
        raise WorkRegisterError(
            format_error(
                what=f'the input cannot be read: {source}',
                why=f'the command takes a file, or `-` for standard input ({exc})',
                fix='give the path of an existing file, or `-`',
            )
        ) from exc


def _read_fields(source: str) -> dict[str, Any]:
    """The JSON object the input holds, a byte-order mark allowed."""
    try:
        return load_object(_read_input(source).removeprefix(codecs.BOM_UTF8))
    except ValueError as exc:
        raise WorkRegisterError(
            format_error(
                what=f'the input is not a JSON object in UTF-8: {source}',
                why=f'an entry is made from one ({exc})',
                fix='write the fields of the entry as one JSON object in a UTF-8 file',
            )
        ) from exc


def _show_written(written: Written) -> None:
    """What `keel record` says and does once the entry is in place.

    The output ends with what a session puts in its message: a decision as the page prints it in
    full, and the reference line. The page is rendered before the first line is printed: its
    reader may close the output at any of them.
    """
    clock = datetime.now(UTC)
    folder = written.root / written.folder.program
    try:
        done = _refresh(folder, written.rules, clock, written.folder.files)
        state, failure = done.state, done.failure
    except OSError as exc:
        # The folder cannot be listed now; what this run read still has the text to print.
        state, failure = fold_folder(written.folder, clock), str(exc)
    finally:
        # Also when the page could not be rendered: the session needs the id and the code.
        typer.echo(f'recorded: {written.id}')
        if written.code:
            typer.echo(f'code: {written.code}')
        typer.echo(f'path: {written.path}')
        if written.option_text:
            typer.echo(f'option: {written.option_text}')
    page = StatusPage(state, written.rules, clock)
    # A correction may have given a decision its new text: that is printed as well.
    for decision in state.decisions:
        if written.id in decision.ids:
            typer.echo(f'\n{page.decision_in_full(decision)}\n')
    typer.echo(page.reference(folder / PAGE_FILE))
    if failure is not None:
        typer.echo(_not_refreshed(folder, failure, written.id), err=True)
    _say_problems([state])


def _refresh(
    folder: Path, rules: Rules, clock: datetime, known: Iterable[EntryFile] = ()
) -> Refresh:
    """Render the status page of a program into its folder."""
    return refresh_page(folder, lambda state: StatusPage(state, rules, clock).page(), clock, known)


def _not_refreshed(folder: Path, failure: str, entry: str | None = None) -> str:
    """The one warning of a page that may be behind the register."""
    after = f' after the entry {entry} was written' if entry else ''
    return (
        f'WARN: {folder / PAGE_FILE} was not refreshed{after} ({failure}). What was recorded is '
        f'safe; `keel status {folder.name}` renders the page again.'
    )


def _say_problems(states: Iterable[State]) -> None:
    """Say of each program with problems, in one line, how many and what lists them."""
    for state in states:
        if count := len(state.problems):
            noun = 'problem' if count == 1 else 'problems'
            typer.echo(
                f'WARN: {count} {noun} in the work register of {state.prefix}; '
                f'`keel status {state.prefix}` lists each with its repair.',
                err=True,
            )


@app.command('record')
def record_cmd(
    program: str = typer.Argument(..., help='The prefix of the program, such as PARSE.'),
    kind: str = typer.Argument(..., help=f'The kind of entry: {", ".join(KINDS)}.'),
    source: str = typer.Option(
        ...,
        '--from',
        metavar='FILE',
        help='A JSON object with the fields of the kind, in UTF-8; `-` for standard input.',
    ),
    by: str | None = typer.Option(
        None, '--by', metavar='TEXT', help='Who writes the entry; wins over `by` in the input.'
    ),
) -> None:
    """Write one entry of a program's work register, and print its id, its code and its path.

    The program's status page is rendered again, and a decision is printed as the page has it.
    """
    try:
        root = resolve_root()
        fields = _read_fields(source)
        written = write_entry(root, program, kind, fields, by=by, clock=datetime.now(UTC))
    except (EntryRefusedError, ProgramNotOpenError) as exc:
        typer.echo(str(exc))
        # What the entry names, or the `program` entry, may be in a file the reader left out.
        if is_prefix(program) and (root / program).is_dir():
            with contextlib.suppress(OSError):
                _say_problems([fold(root / program, datetime.now(UTC))])
        raise typer.Exit(code=1 if isinstance(exc, EntryRefusedError) else 2) from exc
    except WorkRegisterError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from exc
    # The entry is in place: a failure from here on is a warning and never the exit code, or the
    # session would record the fact a second time.
    try:
        _show_written(written)
    except Exception as exc:
        _warn_after_entry(written, exc)


def _warn_after_entry(written: Written, exc: Exception) -> None:
    try:
        sys.stdout.flush()
    except OSError:
        # Its reader closed it, and the flush the interpreter does at exit would set the exit code.
        sys.stdout = open(os.devnull, 'w', encoding='utf-8')
    code = f' ({written.code})' if written.code else ''
    with contextlib.suppress(OSError):
        typer.echo(
            f'WARN: the entry {written.id}{code} was written; a later step failed, so the page '
            f'of its program may not be refreshed: {exc}',
            err=True,
        )


@app.command('survey')
def survey_cmd(directory: Path) -> None:
    """Sweep a design directory: which spec-shaped documents carry no certification?"""
    try:
        results = survey(directory)
    except NotADirectoryError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from exc
    uncertified = [row for row in results if row.spec_shaped and not row.certified]
    for row in results:
        if not row.spec_shaped:
            typer.echo(f'{row.path.name}: not a spec (no numbered sections, no PR manifest)')
        elif row.certified:
            typer.echo(f'{row.path.name}: {row.verdict}')
        else:
            typer.echo(f'{row.path.name}: SPEC, no certification recorded')
    specs = [row for row in results if row.spec_shaped]
    typer.echo(
        f'{len(specs)} spec-shaped document(s), {len(uncertified)} without a recorded '
        f'certification; {len(results) - len(specs)} other document(s) not counted.'
    )
    raise typer.Exit(code=1 if uncertified else 0)


@app.command('bind-check')
def bind_check_cmd(bindings: Path) -> None:
    """Assert every method-binding slot is filled."""
    _emit(lambda: check_bindings(bindings))


@app.command('budget-drift')
def budget_drift_cmd(series: Path, actuals: Path) -> None:
    """Flag wave cost drift past the threshold."""
    _emit(lambda: check_budget_drift(series, actuals))


def _open_register() -> tuple[Path, Rules]:
    """The root of the work register and its rules; exit 2 when a command cannot read them."""
    try:
        root = resolve_root()
        rules = read_rules(root)
    except WorkRegisterError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from exc
    if not root.is_dir():
        typer.echo(
            format_error(
                what=f'{root}: there is no work register here',
                why='the folder is created by the first program recorded in it, and none was',
                fix='record a program, or point KEEL_WORK_REGISTER at the register you mean',
            )
        )
        raise typer.Exit(code=2)
    return root, rules


def _read_programs(root: Path, clock: datetime) -> list[State]:
    """The state of every program of the register, in the order of the prefixes."""
    folders = sorted(path for path in root.iterdir() if is_prefix(path.name))
    return [fold(path, clock) for path in folders if path.is_dir()]


def _unreadable_register(root: Path, exc: OSError) -> typer.Exit:
    """Say that a folder of the register cannot be listed; the exit to raise."""
    typer.echo(
        format_error(
            what=f'the work register at {root} cannot be read ({exc})',
            why='what is made from a part of the entries would hide the rest',
            fix='give this account the right to read the folder and what is in it',
        )
    )
    return typer.Exit(code=2)


def _program_folder(root: Path, program: str) -> Path:
    """The folder of a program of the register; exit 2 when the register has none of that name."""
    # The shape first: a file system that ignores case would find `PARSE` under `parse`.
    if not is_prefix(program) or not (root / program).is_dir():
        typer.echo(
            format_error(
                what=f'{program}: not a program of the work register at {root}',
                why='a program is named by its prefix, which is also the name of its folder there',
                fix='run `keel status` to see the programs, or record this one first',
            )
        )
        raise typer.Exit(code=2)
    return root / program


@app.command('status')
def status_cmd(
    program: str | None = typer.Argument(
        None, help='The prefix of a program, such as PARSE; default: every program, in short.'
    ),
    everything: bool = typer.Option(
        False,
        '--all',
        help='Print every open decision in full, every answered one, every change, every series, '
        'and every code and term; write nothing.',
    ),
) -> None:
    """Show from the work register what runs, what waits, what was decided and what changed.

    With a program, its status page is rendered, written as STATUS.md in its folder and printed.
    """
    if everything and program is None:
        typer.echo(
            format_error(
                what='--all needs a program',
                why='it prints the long form of the page of one program',
                fix='name the program, as in `keel status PARSE --all`',
            )
        )
        raise typer.Exit(code=2)
    root, rules = _open_register()
    clock = datetime.now(UTC)
    try:
        if program is None:
            states = _read_programs(root, clock)
            typer.echo(overview(states, rules, clock), nl=False)
            _say_problems(states)
            return
        folder = _program_folder(root, program)
        if everything:
            page = StatusPage(fold(folder, clock), rules, clock)
            text, failure = page.long_form(), None
        else:
            done = _refresh(folder, rules, clock)
            page = StatusPage(done.state, rules, clock)
            text, failure = done.text, done.failure
    except OSError as exc:
        raise _unreadable_register(root, exc) from exc
    typer.echo(text)
    typer.echo(page.reference(folder / PAGE_FILE))
    if failure is not None:
        typer.echo(_not_refreshed(folder, failure), err=True)
    _say_problems([page.state])


_CODES_ARGUMENT = typer.Argument(
    None,
    metavar='CODE',
    help='Codes such as PARSE-D3, the prefix of a program, or a label that has a `term` entry.',
)


@app.command('legend')
def legend_cmd(
    codes: list[str] = _CODES_ARGUMENT,
    source: str | None = typer.Option(
        None,
        '--for',
        metavar='FILE',
        help='Print one line for each code this text cites; UTF-8, `-` for standard input.',
    ),
) -> None:
    """Say what codes of the work register stand for: each in full, or those a text cites in short.

    Exit 1 when the register does not hold one of them, or its entry cannot be read.
    """
    if bool(codes) == (source is not None):
        typer.echo(
            format_error(
                what='name the codes, or a text with `--for`' + (', not both' if codes else ''),
                why='codes are printed in full, and the codes of a text in one line each',
                fix='run `keel legend PARSE-D3`, or `keel legend --for report.md`',
            )
        )
        raise typer.Exit(code=2)
    root, rules = _open_register()
    text = None if source is None else _read_text(source)
    clock = datetime.now(UTC)
    try:
        states = _read_programs(root, clock)
    except OSError as exc:
        raise _unreadable_register(root, exc) from exc
    if text is None:
        found = legend_of_codes(states, rules, clock, codes, root)
    else:
        found = legend_of_text(states, rules, clock, text)
    typer.echo(found.text, nl=False)
    _say_problems(states)
    raise typer.Exit(code=0 if found.complete else 1)


def _read_text(source: str) -> str:
    """The text of the input, a byte-order mark allowed; exit 2 when it is not UTF-8."""
    try:
        return _read_input(source).decode('utf-8-sig')
    except WorkRegisterError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from exc
    except UnicodeDecodeError as exc:
        typer.echo(
            format_error(
                what=f'the input is not UTF-8: {source}',
                why=f'a code in it could be missed or misread ({exc})',
                fix='save the text as UTF-8',
            )
        )
        raise typer.Exit(code=2) from exc


@app.command('init')
def init_cmd(
    target: Path,
    force: bool = typer.Option(False, '--force', help='Overwrite existing files.'),
) -> None:
    """Copy the template kit into a target directory and point AGENTS.md at it."""
    try:
        copied = copy_templates(target, force=force)
    except FileExistsError as exc:
        typer.echo(str(exc))
        typer.echo(_point_agents_md(target))
        raise typer.Exit(code=2) from exc
    typer.echo(f'Copied {len(copied)} templates to {target}')
    typer.echo(_point_agents_md(target))


def _agents_pointer_line(bindings: str) -> str:
    """The one line `keel init` adds to a project's AGENTS.md. It names keel only (ADR-0003)."""
    return f'This project applies the keel method; its bindings are in `{bindings}`.'


def _project_root(target: Path) -> Path:
    """The git top level of `target`, else the current directory."""
    try:
        proc = subprocess.run(
            ['git', '-C', str(target), 'rev-parse', '--show-toplevel'],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            check=False,
        )
    except OSError:
        proc = None
    if proc is not None and proc.returncode == 0 and proc.stdout.strip():
        return Path(proc.stdout.strip()).resolve()
    return Path.cwd().resolve()


def _point_agents_md(target: Path) -> str:
    """Append the method line to the root AGENTS.md when it lacks it; say what was done.

    The kit usually lands in a subdirectory (`keel init docs/method`), so AGENTS.md is looked up
    at the project root, and the bindings path is written relative to that root. A missing
    AGENTS.md is reported, never created. Outside git, the current directory is the root only for
    a kit inside it, so `keel init <scratch dir>` run from a repository leaves its AGENTS.md alone.
    """
    root = _project_root(target)
    agents = root / 'AGENTS.md'
    try:
        bindings = (target / 'method-bindings.md').resolve().relative_to(root).as_posix()
    except ValueError:
        return f'{target} is in no git repository and outside {root}; no AGENTS.md to point at it.'
    if not agents.is_file():
        return f'No AGENTS.md at {root}; nothing written there.'
    raw = agents.read_bytes()
    text = raw.decode('utf-8', errors='replace')
    if any('keel method' in line and bindings in line for line in text.splitlines()):
        return f'{agents} already names the keel method and {bindings}; unchanged.'
    if not (target / 'method-bindings.md').is_file():
        # A refused copy can leave no bindings file, and the line would point at nothing (SW86b).
        return f'No pointer was written: method-bindings.md is not in {target}.'
    newline = b'\r\n' if b'\r\n' in raw else b'\n'
    addition = _agents_pointer_line(bindings).encode('utf-8') + newline
    if raw and not raw.endswith(b'\n'):
        addition = newline + addition
    with agents.open('ab') as handle:
        handle.write(addition)
    return f'Added the keel method line to {agents} (bindings: {bindings}).'


@app.command('new-spec')
def new_spec_cmd(
    target: Path,
    force: bool = typer.Option(False, '--force', help='Overwrite an existing file.'),
) -> None:
    """Stamp spec-template.md to a new spec path (the keel spec on-ramp)."""
    try:
        stamped = stamp_spec(target, force=force)
    except FileExistsError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from exc
    typer.echo(f'Wrote {stamped}')


def _force_utf8(stream: object) -> None:
    """Emit UTF-8 so spec content (§, →, ↔) never crashes a legacy (cp1252) console."""
    reconfigure = getattr(stream, 'reconfigure', None)
    if reconfigure is not None:
        reconfigure(encoding='utf-8', errors='replace')


def _open_programs_from_path_only() -> None:
    """Keep a program in the current folder from running in the place of the one on PATH.

    keel opens `git` by its name, from inside whatever repository it is called in, and Windows looks
    for such a name in the current folder before PATH unless this variable is set. An entry of PATH
    that is empty or relative leads back to that folder, so it goes. What keel opens inherits both.
    Other systems look only on PATH.
    """
    if sys.platform == 'win32':
        os.environ['NoDefaultCurrentDirectoryInExePath'] = '1'
        folders = os.environ.get('PATH', '').split(os.pathsep)
        os.environ['PATH'] = os.pathsep.join(f for f in folders if _has_a_root(f.strip('"')))


def _has_a_root(folder: str) -> bool:
    """Whether a folder is the same one wherever keel is called in, as `\\tools` is on a drive."""
    return os.path.isabs(folder) or folder.startswith(('\\', '/'))


def main() -> None:
    """Console-script entry point."""
    _open_programs_from_path_only()
    _force_utf8(sys.stdout)
    _force_utf8(sys.stderr)
    app()
