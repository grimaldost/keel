"""No recorded fact is lost or changes place when entry files are copied or damaged.

Each program is written by `write_entry` from a seed: every kind of entry, corrections by a code and
by an id, with and without new fields. Its files are then copied under other names, as a file
manager or a sync tool does, and damaged. The tests hold four properties of what the reader makes of
that, against a small model of what each entry named when it was written.

A file that cannot be opened is not among the operations: `test_work_record_writer.py` has those.

To run one seed: `pytest tests/test_work_register_copies_and_damage.py -k seed07`.
"""

import json
import os
import random
import re
import secrets
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from keel.work_register import (
    KINDS,
    STRAY_FILE,
    Answer,
    Change,
    Correction,
    Decision,
    EntryFile,
    Folder,
    Problem,
    Program,
    Recorded,
    Series,
    State,
    StateEntry,
    Term,
    fold_folder,
    read_entry,
    read_folder,
)
from keel.work_register_store import (
    DEFAULT_LABELS,
    EntryRefusedError,
    PageRules,
    Rules,
    write_entry,
)
from keel.work_status import StatusPage

# The size of the test. A step is one write; a repaired case writes its folder and every repair.
# In the last two a damage puts in force a rewrite that was refused: one that was voided since, and
# one of an answer that was voided before it.
SEEDS = (*range(12), 99, 178)
STEPS = 20
MIXED_CASES = 20
REPAIRED_CASES = 3

BEGIN = datetime(2026, 12, 1, tzinfo=UTC)
REPAIRS = datetime(2100, 1, 1, tzinfo=UTC)
# Every file is older than a minute by then, whatever day the test runs.
LATE = datetime(2101, 1, 1, tzinfo=UTC)

# Who writes the programs, by turns of the seed. `one` has read everything and records no label a
# second time; `again` is one writer who does, once the first is voided; `raced` are several writers
# of one folder, some of whom had not read the last entries; `merged` are two folders that both gave
# codes and were put together by hand.
WRITERS = ('one', 'again', 'raced', 'merged')

PROGRAM = {
    'name': 'Parser rewrite',
    'summary': 'Replaces the hand-written parser by a generated one.',
    'governed_by': 'docs/parser-rewrite.md',
}


# The programs


@dataclass(frozen=True)
class Written:
    """A program as it was recorded: its files in the order of writing, and the codes given."""

    words: str
    writers: str
    files: Mapping[str, bytes]
    codes: tuple[str, ...]

    @property
    def entries(self) -> list[dict[str, Any]]:
        return [json.loads(raw) for raw in self.files.values()]

    @property
    def ids(self) -> list[str]:
        return [name.removesuffix('.json') for name in self.files]


def _dice(*seed: object) -> random.Random:
    return random.Random(' '.join(map(str, seed)))  # noqa: S311


@contextmanager
def _repeatable(dice: random.Random) -> Iterator[None]:
    """Draw the digits of the ids from `dice`; leave out the flush, which no test here looks at."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(secrets, 'token_hex', lambda size: dice.randbytes(size).hex())
        patch.setattr(os, 'fsync', lambda _descriptor: None)
        yield


@cache
def _read(name: str, raw: bytes) -> EntryFile:
    return read_entry('PARSE', name, raw)


def _state(files: Mapping[str, bytes], codes: Iterable[str]) -> State:
    """The state of a folder that holds these files, without writing them to a disk."""
    read = tuple(_read(name, files[name]) for name in sorted(files))
    return fold_folder(Folder('PARSE', read, dict.fromkeys(codes, 0.0)), LATE)


def _on_disk(root: Path, files: Mapping[str, bytes], codes: Iterable[str]) -> None:
    for name in ('entries', 'codes'):
        (root / 'PARSE' / name).mkdir(parents=True)
    for name, raw in files.items():
        (root / 'PARSE' / 'entries' / name).write_bytes(raw)
    for code in codes:
        (root / 'PARSE' / 'codes' / code).touch()


def _question(step: int, labels: str, blocks: list[str]) -> dict[str, Any]:
    return {
        'name': f'Question {step}',
        'context': f'What step {step} has to decide.',
        'example': f'The case of step {step}.',
        'terms': [],
        'options': [{'label': label, 'text': f'Option {label} of {step}.'} for label in labels],
        'recommendation': {'option': 'none', 'reason': 'Both work.'},
        'if_it_waits': 'The series stops.',
        **({'blocks': blocks} if blocks else {}),
    }


def _label(code: str, step: int) -> dict[str, Any]:
    return {'code': code, 'name': f'Rule {step}', 'where': 'docs/grammar.md'}


def _fields(kind: str, step: int, state: State, dice: random.Random) -> dict[str, Any]:
    """Fields for an entry of `kind`, or for a correction of one."""
    series = list(dict.fromkeys(item.code for item in state.series))
    if kind == 'program':
        return {**PROGRAM, 'name': f'Parser rewrite {step}'}
    if kind == 'series':
        return {'name': f'Series {step}', 'summary': f'What series {step} does.'}
    if kind == 'term':
        return _label(dice.choice(('G-1', 'G-2', 'G-3')), step)
    if kind == 'state':
        return {
            'series': dice.choice(series),
            'state': dice.choice(('planned', 'active', 'waiting', 'done', 'dropped')),
            'evidence': f'example/parser#{step}',
            'note': f'Note {step}.',
        }
    if kind == 'decision':
        blocks = dice.sample(series, dice.randint(0, min(2, len(series))))
        return _question(step, dice.choice(('ab', 'cd')), blocks)
    asked = dice.choice(state.decisions)
    outcome = dice.choice(('chosen', 'chosen', 'returned', 'withdrawn'))
    fields = {'decision': asked.code, 'outcome': outcome}
    if outcome == 'withdrawn':
        return {**fields, 'reason': f'Reason {step}.'}
    fields['words'] = f'Words {step}.'
    if outcome == 'chosen':
        fields['option'] = dice.choice([*(option.label for option in asked.options), 'other'])
        if fields['option'] == 'other':
            fields['text'] = f'Text {step}.'
    return fields


def _correctable(state: State) -> dict[str, list[tuple[str, ...]]]:
    """What a correction can name, by kind: for each entry its id, and its code when it has one."""
    found: dict[str, list[tuple[str, ...]]] = {
        'series': [(item.id, item.code) for item in state.series],
        'decision': [(item.id, item.code) for item in state.decisions],
        'term': [(item.id, item.code) for item in state.terms],
        'state': [(entry.id,) for item in state.series for entry in item.states],
        'answer': [(entry.id,) for item in state.decisions for entry in item.answers],
        'correction': [(name,) for name in sorted(_listed(state)) if '-correction-' in name],
    }
    if state.program:
        found['program'] = [(state.program.id, 'PARSE')]
    return {kind: names for kind, names in found.items() if names}


def _next(step: int, state: State, dice: random.Random) -> tuple[str, dict[str, Any]]:
    kinds = ['series', 'decision', 'decision', 'term', *['correction'] * 4]
    kinds += ['state'] if state.series else []
    kinds += ['answer', 'answer'] if state.decisions else []
    kind = dice.choice(kinds)
    if kind != 'correction':
        return kind, _fields(kind, step, state, dice)
    known = _correctable(state)
    corrected = dice.choice(list(known))
    names = dice.choice(known[corrected])
    correction: dict[str, Any] = {'replaces': dice.choice(names), 'reason': f'Reason {step}.'}
    if corrected == 'program' or (corrected != 'correction' and dice.random() < 0.5):
        correction['entry'] = _fields(corrected, step, state, dice)
        if corrected == 'term':
            correction['entry']['code'] = names[1]
    return kind, correction


# How each program begins, after its `program` entry: a label voided and recorded again; a label
# that two writers recorded at once; a code that two folders gave. The last value says whether the
# writer had not read the entry before.
OPENINGS: dict[str, list[tuple[str, dict[str, Any], bool]]] = {
    'one': [],
    'again': [
        ('term', _label('G-1', 1), False),
        ('correction', {'replaces': 'G-1', 'reason': 'Another name.'}, False),
        ('term', _label('G-1', 3), False),
    ],
    'raced': [('term', _label('G-1', 1), False), ('term', _label('G-1', 2), True)],
    'merged': [
        ('decision', _question(1, 'ab', []), False),
        ('decision', _question(2, 'ab', []), True),
    ],
}


def _record(seed: int, folder: Path) -> Written:
    """Write the program of a seed under `folder`; an entry the command refuses is left out."""
    dice = _dice('program', seed)
    writers = WRITERS[seed % len(WRITERS)]
    opening = [('program', PROGRAM, False), *OPENINGS[writers]]
    root, clock = folder / 'register', BEGIN
    files: dict[str, bytes] = {}
    # Each code given, with the file of the first entry that got it.
    codes: dict[str, str] = {}
    for step in range(STEPS):
        clock += timedelta(seconds=dice.choice((0, 1, 5, 60, -3600)))
        behind, unread = False, 1
        if step < len(opening):
            behind = opening[step][2]
        elif writers in ('raced', 'merged'):
            behind, unread = dice.random() < 0.4, dice.randint(1, 3)
        # What this writer has read. In one folder everyone sees the codes that were given.
        behind = behind and len(files) > unread
        seen = dict(list(files.items())[:-unread]) if behind else files
        given = [code for code, name in codes.items() if name in seen or writers != 'merged']
        source = root
        if behind:
            source = folder / f'behind-{step}'
            _on_disk(source, seen, given)
        if step < len(opening):
            kind, fields, _ = opening[step]
        else:
            kind, fields = _next(step, _state(seen, given), dice)
        if writers == 'one' and kind == 'term':
            fields['code'] = f'G-{step}'
        try:
            written = write_entry(source, 'PARSE', kind, fields, by='a session', clock=clock)
        except EntryRefusedError:
            continue
        raw = files[written.path.name] = written.path.read_bytes()
        if kind in ('series', 'decision') and written.code:
            codes.setdefault(written.code, written.path.name)
        if behind:
            (root / 'PARSE' / 'entries' / written.path.name).write_bytes(raw)
            (root / 'PARSE' / 'codes').mkdir(exist_ok=True)
            for code in codes:
                (root / 'PARSE' / 'codes' / code).touch()
    return Written(f'seed {seed} ({writers})', writers, files, tuple(codes))


@pytest.fixture(scope='module')
def program_of(tmp_path_factory: pytest.TempPathFactory) -> Callable[[int], Written]:
    """The program of a seed, written once for the whole module."""
    made: dict[int, Written] = {}

    def program(seed: int) -> Written:
        if seed not in made:
            with _repeatable(_dice('digits', seed)):
                made[seed] = _record(seed, tmp_path_factory.mktemp(f'seed{seed:02d}'))
        return made[seed]

    return program


each_seed = pytest.mark.parametrize(
    'seed', SEEDS, ids=[f'seed{seed:02d}-{WRITERS[seed % len(WRITERS)]}' for seed in SEEDS]
)


# What the entries say, told without the reader


def _names(kind: str, fields: Mapping[str, Any]) -> tuple[str, list[str]]:
    """The kind of entry these fields name by a code, and the codes."""
    if kind == 'decision':
        return 'series', fields.get('blocks', [])
    if kind == 'answer':
        return 'decision', [fields['decision']]
    return ('series', [fields['series']]) if kind == 'state' else ('', [])


# For each entry, by its id, the entry it meant by each name in it; None for no single one.
Meaning = dict[str, dict[str, str | None]]


def _meaning(program: Written, accepted: set[str]) -> Meaning:
    """What each entry named when it was written.

    A code stands for the entry that held it at that moment: the first of them, or for a correction
    the only one. When all that held it are voided it stands for the last one voided, although
    nothing can be said of that one any more. A code that a correction keeps goes on meaning what it
    meant. `accepted` are the corrections in force in the program as it was recorded.
    """
    entries = sorted(program.entries, key=lambda entry: entry['id'])
    corrections = {entry['id'] for entry in entries if entry['kind'] == 'correction'}
    kept: dict[str, dict[str, Any]] = {}
    voided: list[str] = []
    # The entry that gave each kept one the fields it has.
    giver: dict[str, str] = {}
    found: Meaning = {}

    def holders(code: str) -> list[str]:
        """The entries in force that hold a code, or else the last one voided."""
        its_own = [
            entry_id
            for entry_id, entry in kept.items()
            if entry.get('code') == code or (code == 'PARSE' and entry['kind'] == 'program')
        ]
        in_force = [entry_id for entry_id in its_own if entry_id not in voided]
        return in_force or [entry_id for entry_id in voided if entry_id in its_own][-1:]

    def tied(
        kind: str, fields: Mapping[str, Any], before: Mapping[str, str | None]
    ) -> dict[str, str | None]:
        held_by, codes = _names(kind, fields)
        named: dict[str, str | None] = {}
        for code in codes:
            held = [entry_id for entry_id in holders(code) if kept[entry_id]['kind'] == held_by]
            named[code] = before.get(code) or next(iter(held), None)
        return named

    for entry in entries:
        entry_id = entry['id']
        if entry['kind'] != 'correction':
            found[entry_id] = tied(entry['kind'], entry, {})
            kept[entry_id], giver[entry_id] = entry, entry_id
            continue
        name = entry['replaces']
        held = holders(name)
        target = held[0] if len(held) == 1 else None
        if name in kept or name in corrections:
            target = name
        found[entry_id] = {name: target}
        if target is None or target not in kept:
            continue
        if 'entry' not in entry:
            if target not in voided:
                voided.append(target)
            continue
        # Said of a rewrite of a voided entry too: it is refused, until the void cannot be read.
        found[entry_id] |= tied(kept[target]['kind'], entry['entry'], found[giver[target]])
        if entry_id in accepted:
            giver[target] = entry_id
    return found


def _related(program: Written, damaged: Iterable[str]) -> set[str]:
    """The damaged entries, and those that share a code or an id with one, or with one of these."""
    shared: dict[str, set[str]] = {}
    for entry in program.entries:
        names = {entry['id'], *(entry[key] for key in ('code', 'replaces') if key in entry)}
        if entry['kind'] == 'program':
            names.add('PARSE')
        for fields in (entry, entry.get('entry', {})):
            names |= {fields[key] for key in ('decision', 'series') if key in fields}
            names |= set(fields.get('blocks', []))
        shared[entry['id']] = names
    reached = set(damaged)
    while True:
        names = {name for entry_id in reached for name in shared[entry_id]}
        more = {entry_id for entry_id, its_own in shared.items() if its_own & names} - reached
        if not more:
            return reached
        reached |= more


# What happens to the files


# The names a file manager and a sync tool give to a copy. One sorts before every id.
COPY_NAMES = (
    '{} - Copy.json',
    '{} (1).json',
    'Copy of {}.json',
    '(1) {}.json',
    '{}.sync-conflict-20261226-101500-ABCDEFG.json',
    '{} (conflicted copy 2026-12-26).json',
)
# The names an editor and a backup tool give, which the reader does not open.
STRAY_NAMES = ('{}.json.bak', '{}.json~')


def _cut(raw: bytes, dice: random.Random) -> bytes:
    """The start of the file, which may be nothing; without its last brace it is never whole."""
    return raw[: dice.randrange(len(raw) - 2)]


def _of_a_newer_keel(raw: bytes, _dice: random.Random) -> bytes:
    return raw.replace(b'"work-register/v1"', b'"work-register/v2"', 1)


def _overwritten(raw: bytes, dice: random.Random) -> bytes:
    """Three bytes that no UTF-8 text holds, so that the damage always shows."""
    at = dice.randrange(1, len(raw) - 4)
    return raw[:at] + b'\xff\xff\xff' + raw[at + 3 :]


def _with_another_id(raw: bytes, dice: random.Random) -> bytes:
    """One changed digit, which leaves a whole entry under an id that no entry has."""
    start, _, rest = raw.partition(b'"id": "')
    entry_id, _, end = rest.partition(b'"')
    digit = dice.choice([digit for digit in '0123456789abcdef' if digit.encode() != entry_id[-1:]])
    return start + b'"id": "' + entry_id[:-1] + digit.encode() + b'"' + end


DAMAGES: dict[str, Callable[[bytes, random.Random], bytes]] = {
    'cut': _cut,
    'written by a newer keel': _of_a_newer_keel,
    'overwritten in the middle': _overwritten,
    'given another id': _with_another_id,
}


@dataclass(frozen=True)
class Case:
    """The files of a program after some operations.

    `damaged` holds the ids of the entries whose own file is damaged, and `copies` the names of the
    files that were added.
    """

    words: str
    files: Mapping[str, bytes]
    copies: tuple[str, ...] = ()
    damaged: frozenset[str] = frozenset()

    def copy(self, entry_id: str, dice: random.Random) -> 'Case':
        names = [form.format(entry_id) for form in COPY_NAMES]
        name = dice.choice([name for name in names if name not in self.files])
        return replace(
            self,
            words=f'{self.words}; {entry_id} copied as `{name}`',
            files={**self.files, name: self.files[f'{entry_id}.json']},
            copies=(*self.copies, name),
        )

    def damage(self, name: str, how: str, dice: random.Random) -> 'Case':
        """Damage one file that is still as it was written."""
        damaged = self.damaged
        if name not in self.copies:
            damaged |= {name.removesuffix('.json')}
        return replace(
            self,
            words=f'{self.words}; `{name}` {how}',
            files={**self.files, name: DAMAGES[how](self.files[name], dice)},
            damaged=damaged,
        )


def _single_cases(program: Written, dice: random.Random) -> Iterator[Case]:
    """For each entry: each damage to its file, and a copy with a damage to either of the two."""
    sound = Case(program.words, program.files)
    yield sound
    for entry_id in program.ids:
        for how in DAMAGES:
            yield sound.damage(f'{entry_id}.json', how, dice)
        copied = sound.copy(entry_id, dice)
        yield copied.damage(f'{entry_id}.json', dice.choice([*DAMAGES]), dice)
        yield copied.damage(copied.copies[-1], dice.choice([*DAMAGES]), dice)


def _mixed_cases(program: Written, dice: random.Random, count: int) -> Iterator[Case]:
    """One to three entries, each copied, damaged or both, in either order."""
    for _ in range(count):
        case = Case(program.words, program.files)
        for entry_id in dice.sample(program.ids, dice.randint(1, 3)):
            own, how = f'{entry_id}.json', dice.choice([*DAMAGES])
            operation = dice.choice(
                ('damage', 'copy', 'damage and copy', 'copy and damage', 'copy, damage the copy')
            )
            if operation.startswith('damage'):
                case = case.damage(own, how, dice)
            if operation != 'damage':
                case = case.copy(entry_id, dice)
            if operation == 'copy and damage':
                case = case.damage(own, how, dice)
            if operation == 'copy, damage the copy':
                case = case.damage(case.copies[-1], how, dice)
        yield case


def _cases(program: Written) -> Iterator[Case]:
    dice = _dice('cases', program.words)
    yield from _single_cases(program, dice)
    yield from _mixed_cases(program, dice, MIXED_CASES)


# The limit of the reader, which cannot tell apart what a damaged file no longer says


def _shows_its_code(raw: bytes, entry: Mapping[str, Any]) -> bool:
    if entry['kind'] != 'term':
        return f'"code": "{entry["code"]}"'.encode() in raw
    # A label has no shape of its own, so it takes a file that is still an object.
    try:
        json.loads(raw.decode('utf-8'))
    except ValueError:
        return False
    return True


def _hides_a_holder(program: Written, meaning: Meaning, case: Case) -> bool:
    """Whether what named one entry may be taken as naming another that was recorded with its code.

    That takes two entries recorded with one code, and a damage that hides which of them was meant:
    the code of one, the correction that voided one, or a rewrite of what names one.
    """
    entries = program.entries
    recorded = [entry['code'] for entry in entries if 'code' in entry]
    shared = {entry['id'] for entry in entries if recorded.count(entry.get('code')) > 1}
    for entry in entries:
        if entry['id'] not in case.damaged:
            continue
        if entry['kind'] == 'correction':
            named = dict(meaning[entry['id']])
            corrected = named.pop(entry['replaces'])
            if shared & ({*named.values()} if 'entry' in entry else {corrected}):
                return True
        elif entry['id'] in shared:
            its_files = [raw for name, raw in case.files.items() if entry['id'] in name]
            if not any(_shows_its_code(raw, entry) for raw in its_files):
                return True
    return False


def _refused(program: Written, before: State) -> set[str]:
    """The rewrites that were refused when they were recorded, listed still or voided since."""
    accepted = {correction.id for correction in before.corrections}
    return {
        entry['id'] for entry in program.entries if 'entry' in entry and entry['id'] not in accepted
    }


def _rests_on(
    entry_id: str, entries: Mapping[str, Mapping[str, Any]], meaning: Meaning
) -> set[str]:
    """The earlier entries that decide whether a correction is refused.

    They are what corrected an entry it names, the correction it voids, and for a question it
    rewrites the answers, those that a rewrite gave to it or took from it included, with what
    corrected them. What it names itself is not among them: without that it is refused, unless it
    rewrites a question, which takes its new text all the same.
    """
    target = meaning[entry_id][entries[entry_id]['replaces']]
    if target is None:
        return set()
    corrected = {
        other_id: meaning[other_id][entry['replaces']]
        for other_id, entry in entries.items()
        if entry['kind'] == 'correction' and other_id < entry_id
    }
    answers = set()
    for other_id in entries:
        about = corrected.get(other_id, other_id)
        if (
            other_id < entry_id
            and target in meaning[other_id].values()
            and about in entries
            and about != target
            and entries[about]['kind'] == 'answer'
        ):
            answers |= {other_id, about}
    named = {*meaning[entry_id].values()} - {None}
    corrections = {other_id for other_id, about in corrected.items() if about in named | answers}
    return answers | corrections | (named & {*corrected})


def _by_the_damage(
    program: Written, before: State, after: State, meaning: Meaning, damaged: Iterable[str]
) -> tuple[dict[str, str | None], set[str]]:
    """The refused rewrites a damage may put in force, each with its entry, and what it may undo.

    The cause is followed from the damaged entries, in the order of writing, through the entries
    that are listed now and were not, and through the corrections that changed for such a cause.
    What it may undo are corrections that were in force: one that is refused now is listed, unless
    an earlier void of it, refused while it was in force, takes effect.
    """
    entries = {entry['id']: entry for entry in program.entries}
    in_force = {correction.id for correction in before.corrections}
    now = {correction.id for correction in after.corrections}
    changed = {*damaged, *(_listed(after) - _listed(before))}
    rewrites: dict[str, str | None] = {}
    undone = set()
    for entry_id in sorted((in_force ^ now) & {*entries} - changed):
        rests_on = _rests_on(entry_id, entries, meaning)
        if entry_id in in_force:
            rests_on |= {name for name in meaning[entry_id].values() if name}
        if not rests_on & changed:
            continue
        changed.add(entry_id)
        if entry_id in in_force:
            undone.add(entry_id)
        elif 'entry' in entries[entry_id]:
            rewrites[entry_id] = meaning[entry_id][entries[entry_id]['replaces']]
    return rewrites, undone


def _undone_in_silence(
    program: Written, before: State, after: State, meaning: Meaning
) -> list[str]:
    """The voids that lost their effect and are not listed.

    A rewrite that was refused and then voided takes effect once what refused it is damaged, and a
    correction in force cannot be voided. So the one that voided it has to be listed.
    """
    in_force = _refused(program, before) & {correction.id for correction in after.corrections}
    return [
        entry['id']
        for entry in program.entries
        if entry['kind'] == 'correction'
        and meaning[entry['id']][entry['replaces']] in in_force
        and entry['id'] not in _listed(after)
    ]


# What the reader makes of them


def _file(problem: Problem) -> str:
    """The name of the file a problem is about, without `.json`; its code when it has no file."""
    return problem.where.removeprefix('entries/').removesuffix('.json')


def _listed(state: State) -> set[str]:
    """The files among the problems."""
    return {_file(problem) for problem in state.problems if problem.where.startswith('entries/')}


def _voided(state: State) -> set[str]:
    return {change.entry.id for change in state.changes if change.voided}


def _views(state: State) -> dict[str, tuple[list[Change], list[Problem]]]:
    """Everything the state shows of each entry: its place in the history and its problems."""
    found: dict[str, tuple[list[Change], list[Problem]]] = {}
    for change in state.changes:
        found.setdefault(change.entry.id, ([], []))[0].append(change)
    for problem in state.problems:
        found.setdefault(_file(problem), ([], []))[1].append(problem)
    return found


class Fact(NamedTuple):
    """One thing the state says: the entry that said it, the entry it is about, and what."""

    owner: str
    subject: str
    what: tuple[Any, ...]


# The fields of each item that are its own words; what it names is told apart from them.
_SAID: dict[type[Recorded], tuple[str, ...]] = {
    Program: ('name', 'summary', 'governed_by'),
    Series: ('code', 'name', 'summary', 'spec'),
    StateEntry: ('state', 'evidence', 'note'),
    Decision: ('code', 'name', 'context', 'example', 'options', 'recommendation', 'if_it_waits'),
    Answer: ('outcome', 'option', 'text', 'words', 'option_text', 'reason'),
    Term: ('code', 'name', 'where'),
}


def _held(item: Recorded) -> tuple[Recorded, ...]:
    """The answers of a decision, or the `state` entries of a series."""
    if isinstance(item, Decision):
        return item.answers
    return item.states if isinstance(item, Series) else ()


def _facts(state: State) -> list[Fact]:
    """What the state says, each fact under the entry whose file says it.

    The question an answer belongs to is a fact of the answer, and a new text is one of the
    correction that gave it. So a question whose answer is damaged says all it said.
    """
    found = []
    for change in state.changes:
        item, giver = change.entry, change.entry.ids[-1]
        if isinstance(item, Correction):
            found.append(Fact(item.id, item.id, ('corrects', item.replaces, item.rewrites)))
            continue
        text = tuple(getattr(item, name) for name in _SAID[type(item)])
        found.append(Fact(giver, item.id, ('says', *text)))
        if change.voided:
            continue
        found.append(Fact(item.id, item.id, ('is in force',)))
        if isinstance(item, Decision):
            found += [Fact(giver, item.id, ('blocks', code)) for code in item.blocks]
        for named in _held(item):
            found.append(Fact(named.ids[-1], named.id, ('belongs to', item.id)))
    return found


def _unaccounted(state: State, recorded: Iterable[str], meaning: Meaning) -> list[str]:
    """The entries that are nowhere: not in the history, not listed, and voided by nothing.

    Only a correction that voids an entry accounts for it. One that gave it new fields does not,
    nor does one that names its code and was written when another entry held that code.
    """
    accounted = {change.entry.id for change in state.changes} | _listed(state)
    for correction in state.corrections:
        if not correction.rewrites:
            meant = meaning.get(correction.id, {}).get(correction.replaces)
            accounted |= {correction.replaces, correction.target or '', meant or ''}
    return [entry_id for entry_id in recorded if entry_id not in accounted]


def _lost(
    before: State,
    after: State,
    gone: Iterable[str],
    rewrites: Mapping[str, str | None] | None = None,
) -> list[str]:
    """The facts of `before` that `after` lacks, although the entry that said them is not listed.

    `gone` are the entries that are damaged, or voided since. An entry that one of the `rewrites`
    names may have the text that one gives, and stand where that one puts it. Nothing else of it may
    change: it stays in force, and it stands somewhere or is listed. A question that is answered or
    withdrawn blocks a series no more once that is among the `gone` and voided.
    """
    known, listed, left = set(_facts(after)), _listed(after), set(gone)
    settled = {item.id for item in after.decisions if item.standing in ('answered', 'withdrawn')}
    voided = {change.code for change in after.changes if change.voided and change.entry.id in left}
    rewrites = rewrites or {}
    giver = {fact.subject: fact.owner for fact in known if fact.what[0] == 'says'}
    placed = {fact.subject for fact in known if fact.what[0] == 'belongs to'}

    def rewritten(fact: Fact) -> bool:
        if fact.subject not in rewrites.values():
            return False
        if fact.subject not in giver:
            return fact.subject in listed
        if fact.what[0] == 'belongs to' and fact.subject not in placed:
            return False
        return fact.what[0] in ('says', 'blocks', 'belongs to') and giver[fact.subject] in rewrites

    def released(fact: Fact) -> bool:
        return fact.what[0] == 'blocks' and fact.subject in settled and fact.what[1] in voided

    return [
        f'{fact.owner} no longer says of {fact.subject}: {fact.what}'
        for fact in _facts(before)
        if fact not in known
        and not {fact.owner, fact.subject} & left
        and fact.owner not in listed
        and not rewritten(fact)
        and not released(fact)
    ]


def _moved(state: State, meaning: Meaning, damaged: Iterable[str]) -> list[str]:
    """What stands with another entry than the one it named when it was written."""
    found = []
    series = {item.id for item in state.series}
    changes = {change.entry.id: change for change in state.changes}
    for change in state.changes:
        item, giver = change.entry, change.entry.ids[-1]
        if isinstance(item, Correction) and item.id in meaning:
            meant = meaning[item.id][item.replaces]
            unread = item.target is None and meant in damaged
            if meant is None or (item.target != meant and not unread):
                found.append(f'{item.id} corrects {item.target}, and named {meant}')
            elif not item.rewrites and meant in changes:
                target = changes[meant]
                if not target.voided and not isinstance(target.entry, Correction):
                    found.append(f'{item.id} voids {meant}, which is in force')
        if isinstance(item, Decision) and not change.voided:
            for code in item.blocks:
                meant = meaning[giver].get(code)
                if meant not in series:
                    found.append(f'{giver} blocks another {code} than {meant}')
        if isinstance(item, Decision | Series):
            for named in _held(item):
                meant = meaning[named.ids[-1]].get(item.code)
                if meant != item.id:
                    found.append(f'{named.ids[-1]} belongs to {item.id}, and named {meant}')
    return found


# The properties


def _model(program: Written) -> tuple[State, Meaning]:
    before = _state(program.files, program.codes)
    return before, _meaning(program, {item.id for item in before.corrections})


def test_the_programs_hold_what_the_properties_are_about(
    program_of: Callable[[int], Written],
) -> None:
    kinds: set[str] = set()
    corrected: set[tuple[bool, bool]] = set()
    held_twice, recorded_again, refused_and_voided = [], [], []
    for seed in SEEDS:
        program = program_of(seed)
        for entry in program.entries:
            kinds.add(entry['kind'])
            if entry.get('blocks'):
                kinds.add('blocks')
            if entry['kind'] == 'correction':
                corrected.add((entry['replaces'] in program.ids, 'entry' in entry))
        labels = [entry['code'] for entry in program.entries if entry['kind'] == 'term']
        if len(set(labels)) < len(labels):
            recorded_again.append(seed)
        codes = [entry['code'] for entry in program.entries if entry['kind'] == 'decision']
        if len(set(codes)) < len(codes):
            held_twice.append(seed)
        refused = _refused(program, _model(program)[0])
        voided = {entry.get('replaces') for entry in program.entries if 'entry' not in entry}
        if refused & voided:
            refused_and_voided.append(seed)

    every = {'program', 'series', 'decision', 'answer', 'state', 'term', 'correction', 'blocks'}
    assert kinds == every
    assert corrected == {(by_id, new) for by_id in (True, False) for new in (True, False)}
    assert recorded_again
    assert held_twice
    assert refused_and_voided


@each_seed
def test_the_limit_of_the_reader_leaves_most_cases_to_judge(
    program_of: Callable[[int], Written], seed: int
) -> None:
    program = program_of(seed)
    before, meaning = _model(program)

    # Nothing is listed that a damage could free, when one writer has read everything.
    if program.writers in ('one', 'again'):
        assert before.problems == []
    cases = list(_cases(program))
    left_out = [case for case in cases if _hides_a_holder(program, meaning, case)]

    assert len(program.ids) >= STEPS // 3
    assert len(cases) == 1 + 6 * len(program.ids) + MIXED_CASES
    assert len(left_out) < len(cases) / 2
    if program.writers == 'one':
        assert left_out == []


@each_seed
def test_every_entry_is_accounted_for(program_of: Callable[[int], Written], seed: int) -> None:
    program = program_of(seed)
    _, meaning = _model(program)

    for case in _cases(program):
        state = _state(case.files, program.codes)
        assert _unaccounted(state, program.ids, meaning) == [], case.words


@each_seed
def test_a_copy_changes_nothing_but_the_list_of_problems(
    program_of: Callable[[int], Written], seed: int, tmp_path: Path
) -> None:
    program, dice = program_of(seed), _dice('copies', seed)
    before = _state(program.files, program.codes)
    sound = Case(program.words, program.files)
    cases = [sound.copy(entry_id, dice) for entry_id in program.ids for _ in range(3)]
    whole = several = sound
    for entry_id in program.ids:
        whole = whole.copy(entry_id, dice)
    for entry_id in dice.sample(program.ids, 3):
        several = several.copy(entry_id, dice)

    for case in (*cases, several, whole):
        after = _state(case.files, program.codes)
        rest = [problem for problem in after.problems if problem in before.problems]
        added = [problem.where for problem in after.problems if problem not in before.problems]
        assert sorted(added) == sorted(f'entries/{name}' for name in case.copies), case.words
        assert replace(after, problems=rest) == before, case.words

    # The copies are voided as printed, by the names of their files.
    root = tmp_path / 'register'
    _on_disk(root, several.files, program.codes)
    after, voids = before, []
    with _repeatable(_dice('voids', seed)):
        for step, name in enumerate(several.copies):
            kind, fields = _void(name.removesuffix('.json'))
            clock = REPAIRS + timedelta(seconds=step)
            written = write_entry(root, 'PARSE', kind, fields, by='a session', clock=clock)
            voids.append(written.id)
            after = fold_folder(written.folder, LATE)
    after = replace(
        after,
        corrections=tuple(item for item in after.corrections if item.id not in voids),
        changes=tuple(change for change in after.changes if change.entry.id not in voids),
    )
    assert after == before, f'{several.words}; then the copies voided'


@each_seed
def test_a_copy_the_reader_does_not_open_changes_nothing_but_the_list_of_problems(
    program_of: Callable[[int], Written], seed: int, tmp_path: Path
) -> None:
    program = program_of(seed)
    before = _state(program.files, program.codes)
    strays = {
        form.format(entry_id): program.files[f'{entry_id}.json']
        for entry_id in program.ids
        for form in STRAY_NAMES
    }
    _on_disk(tmp_path, {**program.files, **strays}, program.codes)

    after = fold_folder(read_folder(tmp_path / 'PARSE'), LATE)

    added = [problem for problem in after.problems if problem not in before.problems]
    rest = [problem for problem in after.problems if problem in before.problems]
    assert {problem.kind for problem in added} == {STRAY_FILE}, program.words
    wheres = sorted(problem.where for problem in added)
    assert wheres == sorted(f'entries/{name}' for name in strays), program.words
    assert replace(after, problems=rest) == before, program.words

    # Taken out of the folder, as printed: no correction is recorded for such a file.
    for problem in added:
        (tmp_path / 'PARSE' / problem.where).rename(tmp_path / Path(problem.where).name)
    assert fold_folder(read_folder(tmp_path / 'PARSE'), LATE) == before, program.words


@each_seed
def test_damage_takes_from_the_state_only_what_it_lists(
    program_of: Callable[[int], Written], seed: int
) -> None:
    program = program_of(seed)
    before, meaning = _model(program)
    shown = _views(before)

    for case in _cases(program):
        after = _state(case.files, program.codes)
        shown_after, related = _views(after), _related(program, case.damaged)
        for entry_id in program.ids:
            if entry_id not in related:
                now = shown_after.get(entry_id)
                assert now == shown.get(entry_id), f'{case.words}: {entry_id} shares nothing'
        assert _undone_in_silence(program, before, after, meaning) == [], case.words
        if not _hides_a_holder(program, meaning, case):
            rewrites, undone = _by_the_damage(program, before, after, meaning, case.damaged)
            assert _lost(before, after, case.damaged | undone, rewrites) == [], case.words
            assert _moved(after, meaning, case.damaged) == [], case.words


def _void(name: str) -> tuple[str, dict[str, Any]]:
    return 'correction', {'replaces': name, 'reason': 'As printed.'}


# With these labels, the line of a problem on the page is the key of the repair it prints.
KEYS_OF_REPAIRS = Rules(
    page=PageRules(
        labels={
            **{
                key: key if key.startswith('repair_') else text
                for key, text in DEFAULT_LABELS.items()
            },
            'problem': '{repair}',
            'held_by': '',
        }
    )
)


def _same_question(question: Decision) -> dict[str, Any]:
    """The fields of a question as it stands, with the series it blocks that the state has."""
    advice, cites = question.recommendation, question.cites
    fields = {
        'name': question.name,
        'context': question.context,
        'example': question.example,
        'terms': [{'term': word.term, 'means': word.means} for word in question.terms],
        'options': [{'label': item.label, 'text': item.text} for item in question.options],
        'recommendation': {'option': advice.option, 'reason': advice.reason},
        'if_it_waits': question.if_it_waits,
        'risk': question.risk,
        'cites': {'document': cites.document, 'label': cites.label} if cites else None,
        'blocks': list(question.blocks) or None,
    }
    return {name: value for name, value in fields.items() if value is not None}


# The repairs that start with a backup, by their keys.
OF_A_FILE = {f'repair_{key}' for key in ('not_json', 'unknown_format', 'bad_field', 'wrong_place')}


@dataclass
class Step:
    """One repair that was followed: what it named, and the state after it."""

    name: str
    state: State
    # The entries it voided, and the corrections it recorded that gave an entry new fields, each
    # with the id of that entry.
    gone: set[str]
    rewrites: dict[str, str]
    restored: bool = False


class Operator:
    """Follows the repairs the page prints, one at a time, in the folder of a damaged program.

    `backup` says whether the files are there as they were written. Without one, what a file held is
    recorded again from what the program said before the damage, as a session would from its source.
    `meaning` grows with what each new entry names, and `again` tells which entry took the place of
    one that was recorded again.
    """

    def __init__(
        self, root: Path, program: Written, model: tuple[State, Meaning], case: Case, backup: bool
    ) -> None:
        self.root, self.program, self.backup = root, program, backup
        self.before, meaning = model
        self.meaning = {**meaning}
        self.damaged = set(case.damaged)
        self.again: dict[str, str] = {}
        self.clock = REPAIRS
        # The fields each entry had, those of its last correction, and the entry that gave them.
        entries = {entry['id']: entry for entry in program.entries}
        self.said = {name: (name, entry) for name, entry in entries.items()}
        for correction in self.before.corrections:
            if correction.rewrites and correction.target:
                target = entries[correction.target]
                kept = {key: target[key] for key in ('kind', 'code') if key in target}
                fields = {**kept, **entries[correction.id]['entry']}
                self.said[correction.target] = correction.id, fields

    def read(self) -> State:
        return fold_folder(read_folder(self.root / 'PARSE'), LATE)

    def write(self, kind: str, fields: dict[str, Any]) -> tuple[str, State]:
        self.clock += timedelta(seconds=1)
        written = write_entry(self.root, 'PARSE', kind, fields, by='a session', clock=self.clock)
        return written.id, fold_folder(written.folder, LATE)

    def repair(self, state: State) -> Step | None:
        """Follow the first printed repair that can be followed; None when there is none.

        A file that has a backup needs no command, and a program that is not open takes nothing
        before its own entry. When every repair is refused, the refusals are followed: they name the
        entries that have to be voided first.
        """
        page = StatusPage(state, KEYS_OF_REPAIRS, LATE)
        printed = [(page.problem(problem).strip(), problem) for problem in state.problems]
        printed.sort(key=lambda item: (not self._has_backup(*item), item[0] != 'repair_no_program'))
        first: list[str] = []
        tried: set[str] = set()
        for repair, problem in printed:
            step = self._follow(problem, repair, state, first, tried)
            if step:
                return step
        while first:
            if (name := first.pop(0)) not in tried and (step := self._voided(name, first, tried)):
                return step
        return None

    def _has_backup(self, repair: str, problem: Problem) -> bool:
        return self.backup and repair in OF_A_FILE and _file(problem) in self.damaged

    def _follow(
        self, problem: Problem, repair: str, state: State, first: list[str], tried: set[str]
    ) -> Step | None:
        name = _file(problem)
        if self._has_backup(repair, problem):
            self.damaged.remove(name)
            file = f'{name}.json'
            (self.root / 'PARSE' / 'entries' / file).write_bytes(self.program.files[file])
            return Step(name, self.read(), set(), {}, restored=True)
        if repair == 'repair_no_program':
            written, after = self.write('program', PROGRAM)
            return Step(written, after, set(), {})
        if repair == 'repair_code_held_twice':
            names = sorted(problem.about, reverse=True)
            return next((s for name in names if (s := self._voided(name, first, tried))), None)
        if repair == 'repair_names_nothing_question':
            return self._given_again(name, state)
        if repair == 'repair_names_nothing_settled':
            # What it names is listed as well, and its own repair is followed.
            return None
        step = self._voided(name, first, tried)
        again = ('repair_names_nothing_fact', 'repair_names_nothing_correction')
        if step and (repair in again or name in self.damaged):
            self._recorded_again(name, step)
        return step

    def _voided(self, name: str, first: list[str], tried: set[str]) -> Step | None:
        if name in tried:
            return None
        tried.add(name)
        try:
            _, after = self.write(*_void(name))
        except EntryRefusedError as exc:
            first += re.findall(r'entries/(\S+)\.json would be a problem', str(exc))
            return None
        return Step(name, after, {name}, {})

    def _given_again(self, name: str, state: State) -> Step:
        """The question with its own text and the series that are left; it goes on waiting.

        `name` is the file that gave the question its text. A series that was recorded again is
        blocked under its new code.
        """
        before = next(item for item in state.decisions if item.ids[-1] == name)
        named = {code: self.meaning[name][code] for code in before.blocks}
        moved = [self.again.get(entry_id or '') for entry_id in self.meaning[name].values()]
        named |= {item.code: item.id for item in state.series if item.id in moved}
        entry = {**_same_question(before), **({'blocks': [*named]} if named else {})}
        # By its code, as printed; by its id where another question has the code.
        by = before.id if before.code_held_twice else before.code
        fields = {'replaces': by, 'reason': 'As printed.', 'entry': entry}
        written, state = self.write('correction', fields)
        self.meaning[written] = {by: before.id, **named}
        after = _decision(state, before.id)
        assert after.standing == 'open', f'{before.id} no longer waits'
        said = (*_SAID[Decision], 'terms', 'risk', 'cites', 'answers')
        assert [getattr(after, key) for key in said] == [getattr(before, key) for key in said]
        assert after.blocks == (*named,)
        assert not {*after.ids} & _listed(state), f'{before.id} is still listed'
        return Step(name, state, set(), {written: before.id})

    def _recorded_again(self, name: str, step: Step) -> None:
        """Record the fact of an entry that was voided as a new entry, unless it said nothing.

        That is one that had been voided before the damage, or was listed then. An answer or a
        `state` that a later one had replaced is not recorded again: it would be the latest.
        """
        giver, fields = self.said[name]
        kind = fields['kind']
        if kind == 'program' or name in _voided(self.before) | _listed(self.before):
            return
        if kind == 'correction':
            self._corrected_again(name, fields, step)
        elif kind in ('series', 'decision'):
            _, step.state = self._code_of(name, step.state)
        elif kind == 'term':
            own = {key: fields[key] for key in KINDS[kind] if key in fields}
            if not any(term.code == own['code'] for term in step.state.terms):
                self.again[name], step.state = self.write(kind, own)
        else:
            about = 'decision' if kind == 'answer' else 'series'
            subject = self.meaning[giver][fields[about]]
            assert subject, f'{name} named nothing when it was written'
            if subject in _voided(self.before):
                return
            code, step.state = self._code_of(subject, step.state)
            held = next(item for item in _coded(step.state) if item.code == code)
            origin = {new: old for old, new in self.again.items()}
            if any(origin.get(entry.id, entry.id) > name for entry in _held(held)):
                return
            own = {
                key: fields[key] for key in KINDS[kind] if key in fields and key != 'option_text'
            }
            if isinstance(held, Decision):
                own = _his_choice(fields, own, [option.label for option in held.options])
            written, step.state = self.write(kind, {**own, about: code})
            self.meaning[written], self.again[name] = {code: held.id}, written
            held = next(item for item in _coded(step.state) if item.id == held.id)
            assert written in [entry.id for entry in _held(held)], f'{name} was not recorded again'

    def _corrected_again(self, name: str, fields: Mapping[str, Any], step: Step) -> None:
        """Record a correction again, when what it corrected still stands without it.

        What its fields name is named by the code it has now. One that gave a question a new text is
        refused once the question was answered; the text is lost, and the answer stays.
        """
        target = self.meaning[name][fields['replaces']] or ''
        if target in self.again or target not in {c.entry.id for c in step.state.changes}:
            return
        if 'entry' in fields and self.said[target][0] != name:
            return
        again = {'replaces': target, 'reason': fields['reason']}
        tries, named = [again], {}
        if 'entry' in fields:
            entry = {key: value for key, value in fields['entry'].items() if key != 'option_text'}
            for code in _names(self.said[target][1]['kind'], entry)[1]:
                subject = self.meaning[name][code]
                if subject and subject not in _voided(self.before):
                    now, step.state = self._code_of(subject, step.state)
                    named[now] = self.again.get(subject, subject)
            if 'blocks' in entry:
                entry['blocks'] = [*named]
            for about in {'decision', 'series'} & {*entry}:
                if not named:
                    return
                (entry[about],) = named
            tries = [{**again, 'entry': entry}]
            if entry.get('option') not in (None, 'other'):
                other = _his_choice(fields['entry'], entry, [])
                tries.append({**again, 'entry': other})
        for correction in tries:
            try:
                written, step.state = self.write('correction', correction)
            except EntryRefusedError:
                continue
            self.meaning[written] = {target: target, **named}
            if 'entry' in fields:
                step.rewrites[written] = target
            else:
                step.gone.add(target)
            return

    def _code_of(self, entry_id: str, state: State) -> tuple[str, State]:
        """The code of a series or a question that was lost, recorded again when it has none."""
        entry_id = self.again.get(entry_id, entry_id)
        for item in _coded(state):
            if item.id == entry_id:
                return item.code, state
        giver, entry = self.said[entry_id]
        fields = {key: entry[key] for key in entry if key in KINDS[entry['kind']] and key != 'code'}
        named = {}
        for blocked in fields.pop('blocks', []):
            series = self.meaning[giver][blocked]
            if series is None or series in _voided(self.before):
                continue
            code, state = self._code_of(series, state)
            named[code] = self.again.get(series, series)
        written, state = self.write(
            entry['kind'], {**fields, **({'blocks': [*named]} if named else {})}
        )
        self.meaning[written], self.again[entry_id] = named, written
        return self._code_of(written, state)


def _his_choice(
    answer: Mapping[str, Any], own: dict[str, Any], labels: Iterable[str]
) -> dict[str, Any]:
    """The fields of an answer for a question with these options: its text when it has not his."""
    if own.get('option') in (None, 'other', *labels):
        return own
    return {**own, 'option': 'other', 'text': answer['option_text']}


def _coded(state: State) -> tuple[Series | Decision, ...]:
    return *state.series, *state.decisions


def _decision(state: State, entry_id: str) -> Decision:
    return next(item for item in state.decisions if item.id == entry_id)


def _settled(program: Written, state: State, again: Mapping[str, str]) -> dict[str, list[object]]:
    """How each settled question ended, by its id: its outcome and what was chosen, in words.

    A question that shares its code is left out: one of the two has to be voided.
    """
    codes = [entry.get('code') for entry in program.entries]
    origin = {new: old for old, new in again.items()}
    return {
        origin.get(item.id, item.id): [
            item.standing,
            *(answer.option_text or answer.text for answer in item.answers[-1:]),
        ]
        for item in state.decisions
        if item.standing in ('answered', 'withdrawn') and codes.count(item.code) < 2
    }


def _moved_facts(
    program: Written, state: State, meaning: Meaning, again: Mapping[str, str]
) -> set[tuple[str, str]]:
    """The latest answer or `state` of each entry that a correction took it to, with that entry.

    What shares its code is left out, as in `_settled`.
    """
    codes = [entry.get('code') for entry in program.entries]
    origin = {new: old for old, new in again.items()}
    return {
        (origin.get(named.id, named.id), origin.get(item.id, item.id))
        for item in _coded(state)
        for named in _held(item)[-1:]
        if codes.count(item.code) < 2
        and origin.get(item.id, item.id) not in meaning[origin.get(named.id, named.id)].values()
    }


def _follow_to_the_end(root: Path, program: Written, case: Case, backup: bool) -> State:
    """The state once every printed repair was followed; each step loses nothing."""
    model = _model(program)
    told_apart = not _hides_a_holder(program, model[1], case)
    _on_disk(root, case.files, program.codes)
    state, words = _state(case.files, program.codes), case.words
    operator = Operator(root, program, model, case, backup)
    with _repeatable(_dice('repairs', case.words)):
        for _ in range(2 * len(case.files) + 10):
            if not state.problems:
                break
            step = operator.repair(state)
            assert step, f'{words}: no printed repair is taken, for {state.problems}'
            before, state = state, step.state
            words = f'{words}; repaired {step.name}'
            recorded = [*program.ids, *operator.again.values()]
            assert _unaccounted(state, recorded, operator.meaning) == [], words
            if step.restored:
                continue
            assert _voided(state) - _voided(before) <= step.gone, words
            assert _lost(before, state, step.gone, step.rewrites) == [], words
            if told_apart:
                assert _moved(state, operator.meaning, operator.damaged) == [], words
    assert state.problems == [], words
    if told_apart:
        asked = _settled(program, model[0], {}).items()
        assert asked <= _settled(program, state, operator.again).items(), words
        moved = _moved_facts(program, *model, {})
        assert moved <= _moved_facts(program, state, model[1], operator.again), words
    return state


with_or_without = pytest.mark.parametrize(
    'backup', [True, False], ids=['with a backup', 'without one']
)


@with_or_without
@each_seed
def test_following_the_printed_repairs_ends_and_loses_nothing(
    program_of: Callable[[int], Written], seed: int, backup: bool, tmp_path: Path
) -> None:
    program = program_of(seed)

    for number, case in enumerate(_mixed_cases(program, _dice('repairs', seed), REPAIRED_CASES)):
        _follow_to_the_end(tmp_path / str(number), program, case, backup)


# The answers to a question that blocks a series, each with how the question then stands.
RETURNED = {'decision': 'PARSE-D1', 'outcome': 'returned', 'words': 'Which one?'}
TO_A_QUESTION: dict[str, tuple[list[dict[str, Any]], str]] = {
    'open': ([], 'open'),
    'returned': ([RETURNED], 'returned'),
    'answered': (
        [{'decision': 'PARSE-D1', 'outcome': 'chosen', 'option': 'c', 'words': 'The third.'}],
        'answered',
    ),
    'withdrawn': (
        [{'decision': 'PARSE-D1', 'outcome': 'withdrawn', 'reason': 'It is not needed.'}],
        'withdrawn',
    ),
}


@with_or_without
@pytest.mark.parametrize('how', DAMAGES)
@pytest.mark.parametrize(('answers', 'standing'), TO_A_QUESTION.values(), ids=TO_A_QUESTION)
def test_the_repairs_of_a_damaged_series_keep_the_question_that_blocks_it(
    tmp_path: Path, answers: list[dict[str, Any]], standing: str, how: str, backup: bool
) -> None:
    asked, rewritten = _question(1, 'ab', ['PARSE-S1']), _question(1, 'abc', ['PARSE-S1'])
    entries: list[tuple[str, dict[str, Any]]] = [
        ('program', PROGRAM),
        ('series', {'name': 'Tokenizer', 'summary': 'Reads the text.'}),
        ('decision', asked),
        ('answer', RETURNED),
        ('correction', {'replaces': 'PARSE-D1', 'reason': 'A third way.', 'entry': rewritten}),
        *(('answer', answer) for answer in answers),
    ]
    files, clock = {}, BEGIN
    with _repeatable(_dice('a series is lost')):
        for kind, fields in entries:
            clock += timedelta(seconds=1)
            written = write_entry(
                tmp_path / 'whole', 'PARSE', kind, fields, by='a session', clock=clock
            )
            files[written.path.name] = written.path.read_bytes()
    program = Written('a series is lost', 'one', files, ('PARSE-S1', 'PARSE-D1'))
    (series,) = (name for name in files if '-series-' in name)
    case = Case(program.words, files).damage(series, how, _dice(how))

    state = _follow_to_the_end(tmp_path / 'damaged', program, case, backup)

    (question,) = state.decisions
    # A question that was given again, although it had been returned, waits for an answer.
    waits = standing in ('open', 'returned') and not backup
    assert question.standing == ('open' if waits else standing)
    assert [option.label for option in question.options] == ['a', 'b', 'c']
    assert [answer.option for answer in question.answers][1:] == [
        answer.get('option') for answer in answers
    ]
    # The series that was recorded again has a new code, which only a question that waits takes.
    assert question.blocks == (('PARSE-S1',) if backup else ('PARSE-S2',) if waits else ())


@with_or_without
@pytest.mark.parametrize('how', DAMAGES)
@pytest.mark.parametrize('kind', ['answer', 'state'])
def test_the_repairs_keep_a_fact_that_a_correction_had_moved_to_what_is_lost(
    tmp_path: Path, kind: str, how: str, backup: bool
) -> None:
    fact, subjects = {
        'answer': (
            {'decision': 'PARSE-D1', 'outcome': 'chosen', 'option': 'a', 'words': 'The first.'},
            [('decision', _question(number, 'ab', [])) for number in (1, 2)],
        ),
        'state': (
            {'series': 'PARSE-S1', 'state': 'active', 'evidence': 'example/parser#1'},
            [('series', {'name': f'Series {number}', 'summary': 'One.'}) for number in (1, 2)],
        ),
    }[kind]
    about = next(iter(fact))
    files, codes, clock, last = {}, [], BEGIN, ''
    with _repeatable(_dice('a fact is moved')):
        for kind_, fields in (('program', PROGRAM), *subjects, (kind, fact), ('correction', {})):
            if kind_ == 'correction':
                entry = {**fact, about: codes[1]}
                fields = {'replaces': last, 'reason': 'About the other one.', 'entry': entry}
            clock += timedelta(seconds=1)
            written = write_entry(
                tmp_path / 'whole', 'PARSE', kind_, fields, by='a session', clock=clock
            )
            files[written.path.name] = written.path.read_bytes()
            codes += [written.code] if written.code else []
            last = written.id
    program = Written('a fact is moved', 'one', files, tuple(codes))
    lost = [name for name in files if f'-{subjects[0][0]}-' in name][1]
    case = Case(program.words, files).damage(lost, how, _dice(how))

    state = _follow_to_the_end(tmp_path / 'damaged', program, case, backup)

    empty, second = _coded(state)
    assert _held(empty) == ()
    assert second.code == (codes[1] if backup else f'{codes[1][:-1]}3')
    (held,) = _held(second)
    kept = {key: getattr(held, key) for key in fact if key != about}
    assert kept == {key: value for key, value in fact.items() if key != about}


def test_a_series_put_back_after_it_was_voided_leaves_nothing_on_the_list(tmp_path: Path) -> None:
    clock, files = BEGIN, {}
    root = tmp_path / 'register'
    answer = {'decision': 'PARSE-D1', 'outcome': 'chosen', 'option': 'a', 'words': 'The first.'}

    def record(kind: str, fields: dict[str, Any]) -> State:
        nonlocal clock
        clock += timedelta(seconds=1)
        written = write_entry(root, 'PARSE', kind, fields, by='a session', clock=clock)
        files[kind] = written.path
        return fold_folder(written.folder, LATE)

    record('program', PROGRAM)
    record('series', {'name': 'Tokenizer', 'summary': 'Reads the text.'})
    record('decision', _question(1, 'ab', ['PARSE-S1']))
    before = record('answer', answer).decisions
    whole = files['series'].read_bytes()
    files['series'].write_bytes(whole[:-9])
    assert record(*_void(files['series'].stem)).problems == []

    files['series'].write_bytes(whole)

    state = fold_folder(read_folder(root / 'PARSE'), LATE)
    assert state.problems == []
    assert state.decisions == (replace(before[0], blocks=()),)


# One copy of a question that was voided by its code, and one of a question that was rewritten


def test_copies_of_corrected_questions_bring_neither_back(tmp_path: Path) -> None:
    root, clock, digits = tmp_path / 'register', BEGIN, _dice('two questions')
    rewritten = {**_question(3, 'ab', []), 'context': 'The new text.'}
    entries: list[tuple[str, dict[str, Any]]] = [
        ('program', PROGRAM),
        ('decision', _question(1, 'ab', [])),
        ('correction', {'replaces': 'PARSE-D1', 'reason': 'Asked by mistake.'}),
        ('decision', _question(3, 'ab', [])),
        ('answer', {'decision': 'PARSE-D2', 'outcome': 'returned', 'words': 'Which one?'}),
        ('correction', {'replaces': 'PARSE-D2', 'reason': 'Plain words.', 'entry': rewritten}),
    ]

    def record(kind: str, fields: dict[str, Any]) -> State:
        nonlocal clock
        clock += timedelta(seconds=1)
        with _repeatable(digits):
            written = write_entry(root, 'PARSE', kind, fields, by='a session', clock=clock)
        return fold_folder(written.folder, LATE)

    def shown(state: State) -> list[tuple[str, str, str]]:
        questions = [(item.code, item.standing, item.context) for item in state.decisions]
        return [*questions, *((item.code, 'voided', item.reason) for item in state.voided)]

    before = [record(*entry) for entry in entries][-1]
    expected = [('PARSE-D2', 'open', 'The new text.'), ('PARSE-D1', 'voided', 'Asked by mistake.')]
    assert before.problems == []
    assert shown(before) == expected

    folder = root / 'PARSE' / 'entries'
    copies = []
    for path in sorted(folder.glob('*-decision-*.json')):
        copy = path.with_name(f'{path.stem} - Copy.json')
        copy.write_bytes(path.read_bytes())
        copies.append(copy)
    files = {path.name: path.read_bytes() for path in folder.iterdir()}
    after = _state(files, ['PARSE-D1', 'PARSE-D2'])
    assert shown(after) == expected
    assert [problem.where for problem in after.problems] == [f'entries/{c.name}' for c in copies]

    for copy in copies:
        after = record(*_void(copy.stem))
    assert after.problems == []
    assert shown(after) == expected
