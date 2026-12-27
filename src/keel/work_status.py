"""The status page of a program, and the legend of its codes: a folded state in, Markdown out.

It takes the rules and a clock as well, and has no file, no clock of its own and no printing. Every
fixed string comes from the labels of the rules. A line break carries no meaning in what is
rendered: each line is a heading, a list item, or a paragraph between blank lines.
`docs/work-register.md` describes the page and the legend.
"""

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import MappingProxyType

from keel.work_register import (
    BAD_FIELD,
    CODE_HELD_TWICE,
    CODE_WITHOUT_ENTRY,
    NAME_HELD_TWICE,
    NAMES_NOTHING,
    NO_PROGRAM,
    NONE,
    NOT_JSON,
    OTHER,
    STRAY_FILE,
    TEMPORARY_FILE,
    UNKNOWN_FORMAT,
    UNOPENED,
    WRONG_PLACE,
    Answer,
    Change,
    Correction,
    Decision,
    Problem,
    Program,
    Recorded,
    Series,
    State,
    StateEntry,
    Term,
    Unreadable,
    Voided,
    names_held,
    parse_code,
    repeated,
)
from keel.work_register_store import PAGE_FILE, Rules

# The states of a series in the order the counts give them.
_COUNTED = ('done', 'active', 'waiting', 'planned', 'dropped')
_RUNNING = ('active', 'waiting')
_CLOSED = ('done', 'dropped')

# The problems the operator repairs on the files; every other repair records an entry.
_REPAIRED_BY_HAND = (UNOPENED, TEMPORARY_FILE, STRAY_FILE)
# What is wrong with one file by itself, whatever the others hold.
_OF_ONE_FILE = (NOT_JSON, UNKNOWN_FORMAT, BAD_FIELD, WRONG_PLACE)

# The name in the marker of each part of the page, by the key of its heading. A tool that copies the
# page finds a part by it, whatever the language of the labels, so none is ever renamed or reused.
_SECTIONS = {
    'heading_about': 'what',
    'heading_now': 'now',
    'heading_waiting': 'waiting',
    'heading_decided': 'decided',
    'heading_changed': 'changed',
    'heading_next': 'next',
    'heading_codes': 'legend',
    'heading_problems': 'problems',
    'heading_every_series': 'every-series',
    'heading_every_change': 'every-change',
}

# What ends a sentence, full-width marks included, and what may still follow it.
_ENDS = ('.', '!', '?', '\u2026', '\u3002', '\uff01', '\uff1f')
_CLOSERS = '"\'`*_)]}\u00bb\u201d\u2019'


@dataclass(frozen=True)
class Given:
    """A code that was given out and has no entry that could be read."""

    code: str


# What a code stands for: something recorded, something voided, or an entry that is not read.
Meaning = Series | Decision | Term | Voided | Unreadable | Given


def _zone(offset: str) -> timezone:
    """The fixed offset that `page.utc_offset` writes, such as `-03:00`."""
    size = timedelta(hours=int(offset[1:3]), minutes=int(offset[4:]))
    return timezone(-size if offset.startswith('-') else size)


def _items(texts: Iterable[str]) -> str:
    return '\n'.join(f'- {text}' for text in texts)


def _with_nested(text: str, nested: Iterable[str]) -> str:
    return '\n'.join((text, *(f'  - {line}' for line in nested)))


def _is_file_of(kind: str, problem: Problem) -> bool:
    """Whether a problem is about the file of an entry of `kind`, as its name says."""
    where = problem.where
    # A temporary file is named after its entry too, and ends in `.tmp`.
    return where.startswith('entries/') and where.endswith('.json') and f'Z-{kind}-' in where


def _sentences(texts: Sequence[str]) -> str:
    """One line of `texts`, each ended before the next begins: a user's text may lack its period."""
    ended = [
        text if text.rstrip().rstrip(_CLOSERS).endswith(_ENDS) else f'{text.rstrip()}.'
        for text in texts[:-1]
    ]
    return ' '.join([*ended, *texts[-1:]])


class StatusPage:
    """What is printed of one program: its page, the long form, and the parts of both."""

    def __init__(self, state: State, rules: Rules, clock: datetime) -> None:
        self.state = state
        self.rules = rules.page
        self.zone = _zone(rules.page.utc_offset)
        self.now = clock.astimezone(self.zone)
        self.today = self.now.date()
        # By their ids: two entries may hold one code.
        self._series = {item.id: item for item in state.series}
        self.waiting = self._waiting()
        self.returned = [item for item in state.decisions if item.standing == 'returned']
        self.running = [item for item in state.series if item.state in _RUNNING]

    def _waiting(self) -> list[Decision]:
        """The open decisions by what waiting costs, then by the day each was first asked."""
        found = [item for item in self.state.decisions if item.standing == 'open']
        return sorted(
            found,
            key=lambda item: (
                0 if self._blocks_work(item) else 1 if item.risk else 2,
                item.day(self.zone),
            ),
        )

    def _blocks_work(self, decision: Decision) -> bool:
        """Whether a series the decision blocks is neither done nor dropped."""
        return any(self._series[item].state not in _CLOSED for item in decision.blocked)

    # Words

    def label(self, key: str, **values: object) -> str:
        return self.rules.labels[key].format(**values)

    def _counted(self, key: str, count: int) -> str:
        return self.label(f'{key}_{"one" if count == 1 else "many"}', count=count)

    def _joined(self, texts: Iterable[str]) -> str:
        return self.label('separator').join(texts)

    def _command(self, *options: str) -> str:
        return ' '.join(('keel status', self.state.prefix, *options))

    def _date(self, entry: Recorded) -> str:
        return entry.day(self.zone).isoformat()

    def _written(self, entry: Recorded) -> date:
        return entry.written_day(self.zone)

    def named(self, code: str, name: str | None, entry: Recorded | None = None) -> str:
        """A code with its name after it, marked when `entry` is one of two that hold the code."""
        if name is None:
            return code
        if isinstance(entry, Series | Decision | Term) and entry.code_held_twice:
            return self.label('named_twice', code=code, name=name, id=entry.id)
        return self.label('named', code=code, name=name)

    def _subject(self, item: Series | Decision) -> str:
        return self.named(item.code, item.name, item)

    @property
    def program(self) -> str:
        """The program's prefix and name; the prefix alone when no entry gives the name."""
        program = self.state.program
        return self.named(self.state.prefix, program.name if program else None)

    def _item(self, subject: str, text: str) -> str:
        return self.label('item', subject=subject, text=text)

    def _noted(self, text: str, note: str | None) -> str:
        if note is None:
            return self.label('without_note', text=text)
        return self.label('with_note', text=text, note=note)

    def reference(self, page: Path) -> str:
        """The line a session puts in its reply; it is never part of the page."""
        return self.label('reference', program=self.program, path=page)

    # The page

    def page(self) -> str:
        """The status page, as `STATUS.md` holds it."""
        full = self.rules.full_decisions
        return self._document(
            self._title(),
            self._about(),
            self._part('heading_now', _items(self._series_item(item) for item in self.running)),
            self._waiting_for_you(self.waiting[:full], self.waiting[full:]),
            self._decided(self.rules.decided_max_lines),
            self._changed(),
            self._next_and_closed(),
            self._codes(self.rules.codes_max_lines),
            self._problems(),
        )

    def long_form(self) -> str:
        """Every open decision in full, every answered one, every change, series, code and term."""
        changes = [self.change(change) for change in reversed(self._listed_changes())]
        return self._document(
            self._title(),
            self._about(),
            self._part(
                'heading_every_series',
                _items(self._series_item(item) for item in self.state.series),
            ),
            self._waiting_for_you(self.waiting, []),
            self._decided(len(self.state.decisions)),
            self._part('heading_every_change', _items(changes)),
            self._codes(len(self._every_code())),
            self._problems(),
        )

    def _document(self, *parts: Sequence[str]) -> str:
        return '\n\n'.join(block for part in parts for block in part) + '\n'

    def _part(self, heading: str, *blocks: str, **values: object) -> list[str]:
        """A marked heading with what goes under it, or nothing when nothing does."""
        found = [block for block in blocks if block]
        if not found:
            return []
        marker = f'<!-- keel:section {_SECTIONS[heading]} -->'
        return [f'{marker}\n## {self.label(heading, **values)}', *found]

    def _title(self) -> list[str]:
        prefix, program = self.state.prefix, self.state.program
        title = self.label('title', name=program.name, program=prefix) if program else prefix
        lines = [self._series_counts(), self._decision_counts()]
        if self.state.problems:
            lines.append(self._counted('problems', len(self.state.problems)))
        if self.state.changes:
            lines.append(self.label('newest', date=self._date(self.state.changes[-1].entry)))
        else:
            lines.append(self.label('no_entry_used' if self._holds_entries() else 'no_entry'))
        time = f'{self.now:%H:%M}'
        offset = self.rules.utc_offset
        lines.append(self.label('generated', date=self.today, time=time, offset=offset))
        return [f'# {title}', _items(lines)]

    def _holds_entries(self) -> bool:
        """Whether a problem is about an entry's file, which is then no empty register."""
        return any(
            problem.where.startswith('entries/')
            and problem.kind not in (TEMPORARY_FILE, STRAY_FILE)
            for problem in self.state.problems
        )

    def _in_state(self, state: str) -> int:
        return sum(item.state == state for item in self.state.series)

    def _series_counts(self) -> str:
        if not self.state.series:
            return self.label('no_series')
        counts = [(state, self._in_state(state)) for state in _COUNTED]
        states = self._joined(self._counted(state, count) for state, count in counts if count)
        count = len(self.state.series)
        return self.label('series_one' if count == 1 else 'series_many', count=count, states=states)

    def _decision_counts(self) -> str:
        text = self._counted('decisions', len(self.waiting))
        if blocking := sum(self._blocks_work(item) for item in self.waiting):
            text += self._counted('blocking', blocking)
        if self.returned:
            text += self._counted('returned', len(self.returned))
        return text

    def _about(self) -> list[str]:
        program = self.state.program
        if program is None:
            return []
        governed = self.label('governed_by', document=program.governed_by)
        return self._part('heading_about', program.summary, governed)

    # A series

    def _series_item(self, series: Series) -> str:
        """A series with its state, its latest entry, the quiet mark and what it waits on."""
        lines = [self.series_standing(series)]
        latest = series.states[-1] if series.states else None
        if latest and latest is not series.began:
            lines.append(self._state_line('last_entry', latest))
        if quiet := self._quiet(series):
            lines.append(quiet)
        for decision in self.state.decisions if series.state not in _CLOSED else ():
            if decision.standing in ('open', 'returned') and series.id in decision.blocked:
                returned = decision.standing == 'returned'
                key = 'waits_on_returned' if returned else 'waits_on'
                lines.append(self.label(key, decision=self._subject(decision)))
        return _with_nested(self._item(self._subject(series), series.summary), lines)

    def series_standing(self, series: Series) -> str:
        """The state of a series, since when, and the evidence and note of the entry it began with.

        A series with no `state` entry is planned since its own entry.
        """
        if series.began is None:
            return self._noted(self.label('since_opened', date=self._date(series)), None)
        return self._state_line(f'since_{series.state}', series.began)

    def _state_line(self, key: str, entry: StateEntry) -> str:
        text = self.label(key, date=self._date(entry), evidence=entry.evidence)
        return self._noted(text, entry.note)

    def _quiet(self, series: Series) -> str | None:
        """The mark of an active series no recent entry names, or None."""
        if series.state != 'active':
            return None
        naming: list[Recorded] = [series, *series.states]
        naming += [item for item in self.state.decisions if series.id in item.blocked]
        latest = max(entry.day(self.zone) for entry in naming)
        if (self.today - latest).days <= self.rules.quiet_days:
            return None
        return self.label('quiet', date=latest)

    # A decision

    def _waiting_for_you(self, in_full: Sequence[Decision], short: Sequence[Decision]) -> list[str]:
        blocks = [self.decision_in_full(item) for item in in_full]
        for key, lines in (
            ('heading_also_open', [self._short(item) for item in short]),
            ('heading_returned', [self._returned_item(item) for item in self.returned]),
        ):
            if lines:
                blocks += [f'### {self.label(key)}', _items(lines)]
        if blocks:
            blocks.append(self.label('how_to_answer'))
        return self._part('heading_waiting', *blocks)

    def decision_in_full(self, decision: Decision) -> str:
        """The text of a decision under a heading of its own, as the page prints it."""
        asked = [self.label('first_asked', date=self._date(decision)), *self._stale(decision)]
        asked += self._blocks(decision)
        if cites := decision.cites:
            asked.append(self.label('cited_as', label=cites.label, document=cites.document))
        lines = [
            _sentences(asked),
            decision.context,
            self.label('example', text=decision.example),
        ]
        if decision.terms:
            words = [
                self.label('word', term=word.term, means=word.means) for word in decision.terms
            ]
            lines.append(self.label('words_used', words=self.label('word_separator').join(words)))
        lines += [
            self.label('option', label=option.label, text=option.text)
            for option in decision.options
        ]
        advice = decision.recommendation
        key = 'recommended_none' if advice.option == NONE else 'recommended'
        lines.append(f'{self.label(key, label=advice.option)} {advice.reason}')
        lines += self._risk(decision)
        lines.append(self.label('if_it_waits', text=decision.if_it_waits))
        return f'### {self._subject(decision)}\n\n{_items(lines)}'

    def _short(self, decision: Decision) -> str:
        """An open decision in one line."""
        day, cites = self._date(decision), decision.cites
        if cites:
            asked = self.label('asked_as', date=day, label=cites.label, document=cites.document)
        else:
            asked = self.label('asked', date=day)
        advised = decision.recommendation.option
        recommended = next(
            (
                self.label('recommended_text', label=option.label, text=option.text)
                for option in decision.options
                if option.label == advised
            ),
            self.label('recommended_none'),
        )
        parts = [asked, *self._stale(decision), recommended]
        parts += [*self._blocks(decision), *self._risk(decision)]
        return self._item(self._subject(decision), _sentences(parts))

    def _returned_item(self, decision: Decision) -> str:
        returned = self.label('returned_on', date=self._date(decision.answers[-1]))
        parts = [returned, *self._blocks(decision), *self._stale(decision)]
        return self._item(self._subject(decision), _sentences(parts))

    def _blocks(self, decision: Decision) -> list[str]:
        if not decision.blocked:
            return []
        series = self._joined(self._subject(self._series[item]) for item in decision.blocked)
        return [self.label('blocks', series=series)]

    def _risk(self, decision: Decision) -> list[str]:
        return [self.label('risk', text=decision.risk)] if decision.risk else []

    def _stale(self, decision: Decision) -> list[str]:
        if decision.standing not in ('open', 'returned'):
            return []
        limit = self.rules.stale_days
        # The days are compared as a number: a limit of any size makes no date out of range.
        if (self.today - decision.day(self.zone)).days <= limit:
            return []
        return [self._counted('stale', limit)]

    def answer_in_words(self, answer: Answer, *, changed: bool = False) -> str:
        """What an answer made of its question; `changed` when it took the place of another one."""
        if answer.outcome == 'returned':
            return self.label('change_returned')
        if answer.outcome == 'withdrawn':
            return f'{self.label("change_withdrawn")} {answer.reason}'
        key = 'change_answer_changed' if changed else 'change_answered'
        if answer.option == OTHER:
            return self.label(f'{key}_other', text=answer.text)
        return self.label(key, option=answer.option, text=answer.option_text)

    # What was decided

    def _decided(self, limit: int) -> list[str]:
        """The answers in force, the newest first and `limit` of them at most.

        A withdrawn decision is not one of them: a session closed it, and not the owner.
        """
        answered = [item for item in self.state.decisions if item.standing == 'answered']
        answered.sort(
            key=lambda item: (item.answers[-1].day(self.zone), item.answers[-1].id), reverse=True
        )
        more = len(answered[limit:])
        return self._part(
            'heading_decided',
            _items(self._decided_item(item) for item in answered[:limit]),
            self._left_out([self._counted('more_decided', more)] if more else []),
        )

    def _decided_item(self, decision: Decision) -> str:
        answer = decision.answers[-1]
        line = self.label(
            'change',
            date=self._date(answer),
            subject=self._subject(decision),
            what=self.answer_in_words(answer),
        )
        return _with_nested(line, self._short_words(decision.code, answer))

    def _short_words(self, code: str, answer: Answer) -> list[str]:
        """The owner's words when they are short, else where they are; nothing at a limit of 0."""
        limit = self.rules.words_max_chars
        if not limit:
            return []
        if words := (answer.words or '').strip():
            if len(words) <= limit and len(words.splitlines()) == 1:
                return [self.label('your_words', words=words)]
            return [self.label('your_words_long', code=code)]
        return [self.label('your_words_at', place=answer.words_at)] if answer.words_at else []

    def _left_out(self, counts: Sequence[str]) -> str:
        """The paragraph that counts what a limit left out, or nothing."""
        if not counts:
            return ''
        command = self._command('--all')
        return self.label('other_changes', counts=self._joined(counts), command=command)

    # The changes

    def _listed_changes(self) -> list[Change]:
        """Every change but those of the terms, oldest first."""
        return [change for change in self.state.changes if not isinstance(change.entry, Term)]

    def _changed(self) -> list[str]:
        days = self.rules.changed_window_days
        try:
            # A window of no day lists nothing, and its heading still names a day: today.
            first = self.today - timedelta(days=max(days, 1) - 1)
        except OverflowError:
            first = date.min
        changes = self._listed_changes()
        inside = [item for item in changes if days and self._written(item.entry) >= first]
        listed = list(reversed(inside))[: self.rules.changed_max_lines]
        counts = [('unlisted', len(inside) - len(listed)), ('earlier', len(changes) - len(inside))]
        return self._part(
            'heading_changed',
            _items(self.change(change) for change in listed),
            self._left_out([self._counted(key, count) for key, count in counts if count]),
            date=first,
        )

    def change(self, change: Change) -> str:
        """One entry in one line: the day of writing, what it is about, and what happened."""
        entry = change.entry
        subject = self._changed_subject(change)
        parts = [self._what_happened(change)]
        if entry.happened_on and entry.happened_on != self._written(entry):
            parts.append(self.label('happened_on', date=entry.happened_on))
        if change.voided and isinstance(entry, StateEntry | Answer):
            parts.append(self.label('change_voided_later'))
        what = _sentences(parts)
        return self.label('change', date=self._written(entry), subject=subject, what=what)

    def _changed_subject(self, change: Change) -> str:
        if change.code is not None:
            return self.named(change.code, change.name, change.entry)
        # A correction of a file that was left out and shows no code names the file.
        return change.entry.replaces if isinstance(change.entry, Correction) else self.program

    def _what_happened(self, change: Change) -> str:
        entry = change.entry
        if isinstance(entry, Answer):
            return self.answer_in_words(entry, changed=self._takes_the_place(entry))
        if isinstance(entry, StateEntry):
            return self._state_text(entry)
        if isinstance(entry, Correction):
            return f'{self._corrected(entry)} {entry.reason}'
        if isinstance(entry, Program):
            return self.label('change_program')
        return self.label('change_series' if isinstance(entry, Series) else 'change_decision')

    def _state_text(self, entry: StateEntry) -> str:
        state = self.label(f'state_{entry.state}')
        text = self.label('change_state', state=state, evidence=entry.evidence)
        return f'{text} {entry.note}' if entry.note else text

    def _takes_the_place(self, answer: Answer) -> bool:
        """Whether the decision had been answered already when this answer was written."""
        return any(
            earlier.outcome == 'chosen' and earlier.id < answer.id
            for decision in self.state.decisions
            if decision.id == answer.question
            for earlier in decision.answers
        )

    def _corrected(self, correction: Correction) -> str:
        key = 'change_corrected' if correction.rewrites else 'change_voided'
        named = (item.entry for item in self.state.changes if item.entry.id == correction.target)
        target = next(named, None)
        # A state and an answer go by the code of their series or decision, which stays in force.
        if isinstance(target, StateEntry | Answer):
            return self.label(f'{key}_entry', date=self._written(target))
        return self.label(key)

    # Next and closed, the codes and terms, and the problems

    def _next_and_closed(self) -> list[str]:
        if not self.state.series:
            return []
        planned = [item for item in self.state.series if item.state == 'planned']
        return self._part(
            'heading_next',
            _items(self._item(self._subject(item), item.summary) for item in planned),
            self.label(
                'closed',
                done=self._in_state('done'),
                dropped=self._in_state('dropped'),
                command=self._command('--all'),
            ),
        )

    def _every_code(self) -> list[Series | Decision | Term | Unreadable]:
        """What has a code, in the order the page lists it."""
        state = self.state
        terms = sorted(state.terms, key=lambda item: (item.code, item.id))
        return [*state.series, *state.decisions, *terms, *state.unreadable]

    def _codes(self, limit: int) -> list[str]:
        """Each code and term with its name and how it stands, `limit` of them at most."""
        every = self._every_code()
        last_to_go = sorted(every, key=self._weight, reverse=True)
        kept = {id(item) for item in last_to_go[:limit]}
        more = len(every) - len(kept)
        return self._part(
            'heading_codes',
            _items(self._code_item(item) for item in every if id(item) in kept),
            self._left_out([self._counted('more_codes', more)] if more else []),
        )

    def _weight(self, item: Series | Decision | Term | Unreadable) -> tuple[int, str]:
        """What a limit leaves out first has the lowest; inside a group, what was recorded first."""
        if isinstance(item, Unreadable):
            return 6, item.file
        if isinstance(item, Term):
            return 1, item.id
        if isinstance(item, Series):
            return 0 if item.state in _CLOSED else 2 if item.state == 'planned' else 3, item.id
        return {'returned': 4, 'open': 5}.get(item.standing, 0), item.id

    def _code_item(self, item: Series | Decision | Term | Unreadable) -> str:
        if isinstance(item, Term | Unreadable):
            return self.in_a_line(item)
        if isinstance(item, Decision) and item.standing == 'withdrawn':
            return self._item(self._subject(item), self.answer_in_words(item.answers[-1]))
        if isinstance(item, Series):
            text = self.label(f'state_{item.state}')
        elif item.standing != 'answered':
            text = self.label(f'code_{item.standing}')
        elif (option := item.answers[-1].option) == OTHER:
            text = self.label('code_answered_other')
        else:
            text = self.label('code_answered', option=option)
        return self._item(self._subject(item), self._noted(text, None))

    def _problems(self) -> list[str]:
        lines = [self.problem(problem) for problem in self.state.problems]
        return self._part('heading_problems', _items(lines))

    def problem(self, problem: Problem) -> str:
        """A problem in one line: its file, code or name, what it is, and its repair."""
        # A file that cannot be opened may hold what another problem lacks: an entry recorded to
        # repair that one would void what is sound.
        listed = {item.kind for item in self.state.problems}
        closed = UNOPENED in listed and problem.kind not in _REPAIRED_BY_HAND
        # So may a file of a newer keel, and an answer voided for it is not in force again later.
        newer = UNKNOWN_FORMAT in listed and problem.kind not in (
            *_REPAIRED_BY_HAND,
            *_OF_ONE_FILE,
        )
        repair = self._repair(problem)
        if closed or newer:
            repair = 'repair_after_opening' if closed else 'repair_after_newer_keel'
            if problem.kind == NO_PROGRAM and not closed:
                repair = 'repair_no_program_newer_keel'
        text = self.label(
            'problem',
            # A file name may hold what no line of the page can.
            where=' '.join(problem.where.splitlines()),
            problem=self.label(f'problem_{problem.key}'),
            repair=self.label(repair),
        )
        if problem.kind == NAME_HELD_TWICE:
            return _sentences([text, *self._holders_of_name(problem.where, closed or newer)])
        if problem.kind != CODE_HELD_TWICE:
            return text
        coded = (*self.state.series, *self.state.decisions, *self.state.terms)
        held = [item for item in coded if item.code == problem.where]
        ids = self._joined(self.named(f'`{item.id}`', item.name) for item in held)
        return f'{text} {self.label("held_by", ids=ids)}'

    def _holders_of_name(self, name: str, waits: bool) -> list[str]:
        """The codes that hold a name, which of them to take back when they record one thing, and
        those of the questions whose new name needs a new text.

        `waits` says that nothing is recorded yet, so only the codes are given.
        """
        held = self._held(name)
        codes = {
            item.id: self.label('with_ids', text=item.code, ids=f'`{item.id}`')
            if item.code_held_twice
            else item.code
            for item in held
        }
        returned = [codes[item.id] for item in self.returned if item.id in codes]
        lines = [self.label('held_by', ids=self._joined(codes.values()))]
        if waits:
            return lines
        if again := [codes[item.id] for item in repeated(held)]:
            lines.append(self.label('name_repeated', codes=self._joined(again)))
        if returned:
            lines.append(self.label('name_of_returned', codes=self._joined(returned)))
        return lines

    def _held(self, name: str) -> list[Series | Decision]:
        return names_held(self.state.series, self.state.decisions).get(name, [])

    def _repair(self, problem: Problem) -> str:
        """The key of the repair of a problem.

        For an entry that names what the state lacks, it depends on the entry: to void a question
        would lose it, or the answer it has, and a correction may hold the newest fields of a fact.
        """
        key = f'repair_{problem.key}'
        if problem.kind == NAME_HELD_TWICE and not repeated(self._held(problem.where)):
            return f'{key}_apart'
        if problem.kind != NAMES_NOTHING:
            return key
        if _is_file_of('answer', problem) or _is_file_of('state', problem):
            return f'{key}_fact'
        if problem.corrects:
            return f'{key}_correction'
        for decision in self.state.decisions:
            # The file that gave the question the text it has now.
            if problem.where == f'entries/{decision.ids[-1]}.json':
                settled = decision.standing in ('answered', 'withdrawn')
                return f'{key}_settled' if settled else f'{key}_question'
        return key

    # The legend

    def meanings(self, code: str) -> list[Meaning]:
        """What the program holds under a code, the ones it gave and the ones of its terms."""
        state = self.state
        coded = (*state.series, *state.decisions, *state.terms, *state.voided, *state.unreadable)
        found: list[Meaning] = [item for item in coded if item.code == code]
        if code in state.given:
            found.append(Given(code))
        return found

    def program_meanings(self) -> Sequence[Program | Voided | Unreadable | Problem]:
        """What the program's prefix stands for."""
        state = self.state
        if state.program:
            return [state.program]
        left_out = [
            Unreadable(state.prefix, item.where)
            for item in state.problems
            if _is_file_of('program', item)
        ]
        opened = {
            change.entry.id: change.entry
            for change in state.changes
            if isinstance(change.entry, Program)
        }
        voided = [
            Voided(state.prefix, correction, program.name, program.id)
            for correction in state.corrections
            if not correction.rewrites and (program := opened.get(correction.target or ''))
        ]
        found = [*left_out, *voided[-1:]]
        return found or [item for item in state.problems if item.kind == NO_PROGRAM]

    def in_full(self, item: Program | Meaning | Problem, *, shared: bool = False) -> str:
        """All there is about a code, with the id of each entry shown: a correction names it.

        `shared` says that another program holds the code too, so that this one has to be named.
        """
        if isinstance(item, Unreadable | Given | Problem):
            return self.in_a_line(item, shared=shared)
        if isinstance(item, Voided):
            ids = [*([item.entry] if item.entry else []), item.correction.id]
            line = self._entry_line(item.correction, self._voided_text(item), ids)
            return self._headed(self._coded(item, shared), [line])
        if isinstance(item, Program):
            governed = self.label('governed_by', document=item.governed_by)
            opened = self._entry_line(item, self.label('change_program'))
            about = self._headed(self.program, [item.summary, governed])
            return f'{about}\n{self._in_order(item, opened)}'
        if isinstance(item, Term):
            defined = self._with_ids(self.label('defined_in', document=item.where), [item.id])
            return f'### {self._coded(item, shared)}\n\n{self._in_order(item, defined)}'
        if isinstance(item, Series):
            spec = [self.label('spec', document=item.spec)] if item.spec else []
            about = self._headed(self._subject(item), [item.summary, *spec])
            opened = self._entry_line(item, self.label('change_series'))
            later = {
                entry.id: _with_nested(
                    self._entry_line(entry, self._state_text(entry)), self._corrections(entry)
                )
                for entry in item.states
            }
        else:
            about = self.decision_in_full(item)
            opened = self._entry_line(item, self.label('change_decision'))
            later = {answer.id: self._answer_line(answer) for answer in item.answers}
        stands = self.label('stands', text=self._standing(item))
        return '\n\n'.join((about, stands, self._in_order(item, opened, later)))

    def in_a_line(self, item: Meaning | Problem, *, shared: bool = False) -> str:
        """A code with its name and how it stands, in one line; `shared` as in `in_full`."""
        if isinstance(item, Problem):
            return self.problem(item)
        subject = self._coded(item, shared)
        if isinstance(item, Unreadable):
            # A file name may hold what no line can.
            file = ' '.join(item.file.splitlines())
            return self.label('unreadable', code=subject, file=file)
        if isinstance(item, Given):
            return self._given(item)
        if isinstance(item, Voided):
            return self._item(subject, self._voided_text(item))
        if isinstance(item, Term):
            return self._item(subject, self.label('defined_in', document=item.where))
        return self._item(subject, self._standing(item))

    def _coded(self, item: Meaning, shared: bool) -> str:
        """The code of an item with its name, and with the program when others hold the code."""
        if isinstance(item, Unreadable | Given):
            text = item.code
        else:
            text = self.named(item.code, item.name, None if isinstance(item, Voided) else item)
        # The code of a series or a decision starts with the prefix of its program.
        if not shared or isinstance(item, Series | Decision | Given):
            return text
        return self.label('of_program', subject=text, program=self.state.prefix)

    def _voided_text(self, item: Voided) -> str:
        return f'{self.label("change_voided")} {item.reason}'

    def _given(self, item: Given) -> str:
        """That a code was given out, and where its entry may be."""
        parsed = parse_code(item.code)
        closed = [
            f'`{problem.where}`'
            for problem in self.state.problems
            if problem.kind == UNOPENED and parsed and _is_file_of(parsed[1], problem)
        ]
        listed = [
            self.problem(problem)
            for problem in self.state.problems
            if problem.kind == CODE_WITHOUT_ENTRY and problem.where == item.code
        ]
        if closed:
            reason = [self.label('given_in_files', files=self._joined(closed))]
        else:
            reason = listed or [self.label('given_in_progress')]
        return _sentences([self.label('given', code=item.code), *reason])

    def _headed(self, subject: str, lines: Iterable[str]) -> str:
        return f'### {subject}\n\n{_items(lines)}'

    def _with_ids(self, text: str, ids: Iterable[str]) -> str:
        return self.label('with_ids', text=text, ids=self._joined(f'`{item}`' for item in ids))

    def _entry_line(self, entry: Recorded, text: str, ids: Iterable[str] | None = None) -> str:
        """What one entry recorded, after its date and before its id."""
        dated = self._item(self._date(entry), text)
        return self._with_ids(dated, [entry.id] if ids is None else ids)

    def _in_order(
        self, item: Recorded, opened: str, later: Mapping[str, str] = MappingProxyType({})
    ) -> str:
        """The entries behind an item in the order of writing, the corrections of it included.

        `opened` is the line of its own entry, and `later` those of the entries about it, by id.
        """
        lines = {item.id: opened, **later, **dict(self._corrected_lines(item))}
        return _items(lines[entry_id] for entry_id in sorted(lines))

    def _corrected_lines(self, entry: Recorded) -> Iterator[tuple[str, str]]:
        """The id and the line of each correction that gave the entry new fields."""
        for correction in self.state.corrections:
            if correction.id in entry.corrected_by:
                text = f'{self.label("change_corrected")} {correction.reason}'
                yield correction.id, self._entry_line(correction, text)

    def _corrections(self, entry: Recorded) -> list[str]:
        return [line for _, line in self._corrected_lines(entry)]

    def _answer_line(self, answer: Answer) -> str:
        """An answer, with the owner's words and its corrections under it."""
        text = self.answer_in_words(answer, changed=self._takes_the_place(answer))
        nested = [*self._said(answer), *self._corrections(answer)]
        return _with_nested(self._entry_line(answer, text), nested)

    def _standing(self, item: Series | Decision) -> str:
        return (
            self.series_standing(item)
            if isinstance(item, Series)
            else self._decision_standing(item)
        )

    def _decision_standing(self, decision: Decision) -> str:
        if decision.standing == 'open':
            return self.label('stands_open', date=self._date(decision))
        return self.answer_in_words(decision.answers[-1])

    def _said(self, answer: Answer) -> list[str]:
        """The owner's words as he wrote them, his line breaks included, and where they are."""
        found = []
        if answer.words:
            # Indented to stay inside the nested item they start.
            lines = [f'    {line}' if line.strip() else '' for line in answer.words.splitlines()]
            found.append(self.label('your_words', words='\n'.join(lines).strip()))
        if answer.words_at:
            found.append(self.label('your_words_at', place=answer.words_at))
        return found

    # The list of programs

    @property
    def is_idle(self) -> bool:
        """Whether nothing runs, comes next or waits in the program, as far as could be read."""
        planned = self._in_state('planned')
        waits = self.waiting or self.returned
        return not (self.running or planned or waits or self.state.problems)

    def overview(self) -> str:
        """The program in one line, and under it what waits and what went quiet."""
        states = ('active', 'waiting', 'planned', 'done')
        head = self.label(
            'program_line',
            program=self.program,
            series=self._joined(self._counted(state, self._in_state(state)) for state in states),
            decisions=self._counted('decisions', len(self.waiting)),
        )
        if self.state.problems:
            head += self._counted('problems_here', len(self.state.problems))
        lines = [self._short(item) for item in self.waiting]
        lines += [self._returned_item(item) for item in self.returned]
        for series in self.running:
            if quiet := self._quiet(series):
                lines.append(self._item(self._subject(series), quiet))
        return f'{head}\n\n{_items(lines)}' if lines else head


def overview(states: Iterable[State], rules: Rules, clock: datetime) -> str:
    """What runs and what waits in every program, in the order given; the idle ones last."""
    pages = [StatusPage(state, rules, clock) for state in states]
    labels = rules.page.labels
    if not pages:
        return labels['no_program'].format() + '\n'
    blocks = [page.overview() for page in pages if not page.is_idle]
    if idle := [page.program for page in pages if page.is_idle]:
        programs = labels['separator'].format().join(idle)
        blocks.append(labels['nothing_running'].format(programs=programs))
    return '\n\n'.join(blocks) + '\n'


# What the codes of a register stand for


@dataclass(frozen=True)
class Legend:
    """What codes stand for. `complete` is False when one is missing or its entry is unread."""

    text: str
    complete: bool


def legend_of_codes(
    states: Iterable[State], rules: Rules, clock: datetime, codes: Iterable[str], root: Path
) -> Legend:
    """Each code in full, in the order given, then the reference line of each program shown.

    A code is a program's prefix, a code of the register or the code of a term; every program is
    asked. `root` is the register's, which the reference line names.
    """
    pages = [StatusPage(state, rules, clock) for state in states]
    blocks: list[str] = []
    shown: dict[str, str] = {}
    complete = True
    for code in dict.fromkeys(codes):
        held: list[tuple[StatusPage, Program | Meaning | Problem]] = []
        for page in pages:
            if code == page.state.prefix:
                held += [(page, item) for item in page.program_meanings()]
            held += [(page, item) for item in page.meanings(code)]
        shared = _in_several(held)
        blocks += [page.in_full(item, shared=shared) for page, item in held]
        for page, _ in held:
            prefix = page.state.prefix
            shown[prefix] = page.reference(root / prefix / PAGE_FILE)
        if not held:
            blocks.append(_not_held(rules, code))
        complete = complete and _all_read(held)
    return Legend('\n\n'.join((*blocks, *shown.values())) + '\n', complete)


def legend_of_text(states: Iterable[State], rules: Rules, clock: datetime, text: str) -> Legend:
    """One line for each code `text` cites, the missing ones apart, then what was looked for."""
    pages = [StatusPage(state, rules, clock) for state in states]
    known: list[str] = []
    missing: list[str] = []
    complete = True
    for code in cited_codes(text, [page.state for page in pages]):
        held = [(page, item) for page in pages for item in page.meanings(code)]
        shared = _in_several(held)
        known += [page.in_a_line(item, shared=shared) for page, item in held]
        if not held:
            missing.append(_not_held(rules, code))
        complete = complete and _all_read(held)
    blocks = [_items(known)] if known else []
    blocks += [*missing, _looked_for([page.state for page in pages], rules)]
    return Legend('\n\n'.join(blocks) + '\n', complete)


# What the programs hold under one code: each item with the page of its program.
Held = Sequence[tuple[StatusPage, Program | Meaning | Problem]]


def _in_several(held: Held) -> bool:
    return len({page.state.prefix for page, _ in held}) > 1


def _all_read(held: Held) -> bool:
    """Whether something holds the code, and nothing that does is an entry left unread."""
    unread = Unreadable | Given | Problem
    return bool(held) and not any(isinstance(item, unread) for _, item in held)


def _not_held(rules: Rules, code: str) -> str:
    # A code comes from the command line here, and may hold what no line can.
    return rules.page.labels['not_held'].format(code=' '.join(code.splitlines()))


def _looked_for(states: Sequence[State], rules: Rules) -> str:
    labels = rules.page.labels
    if not states:
        return labels['looked_for_nothing'].format()
    count = len(_term_codes(states))
    programs = labels['separator'].format().join(state.prefix for state in states)
    key = 'looked_for_one' if count == 1 else 'looked_for_many'
    return labels[key].format(programs=programs, count=count)


def _term_codes(states: Iterable[State]) -> dict[str, str]:
    """The code of each term by the same code with single spaces.

    The voided ones count, and so do those whose entry cannot be read.
    """
    codes = [item.code for state in states for item in state.terms]
    # Such a code was a term's when it is not of the register's own shape.
    codes += [
        item.code
        for state in states
        for item in (*state.voided, *state.unreadable)
        if parse_code(item.code) is None
    ]
    return {' '.join(code.split()): code for code in codes}


# A letter or a digit. An underscore is neither: `_PARSE-D2_` is a code in Markdown's emphasis.
_ALNUM = r'[^\W_]'
# A code is not found inside a longer word: joined to a letter or a digit, also by a `-` or a `_`
# before it or a `_` after it. What follows a `-` after a code (`PARSE-S2-related`) is prose.
_OWN_CODE = rf'(?<!{_ALNUM})(?<!{_ALNUM}[-_])(?:{{}})-[SD][0-9]+(?!_*{_ALNUM})'
# A term's code has any shape, so what a `-` or a `.` joins to it is another label: `G-14.2`.
_TERM_CODE = rf'(?<!{_ALNUM})(?<!{_ALNUM}[-_.])(?:{{}})(?!_*{_ALNUM}|[-.]{_ALNUM})'


def cited_codes(text: str, states: Iterable[State]) -> list[str]:
    """The codes `text` cites, each once, in the order it first cites them.

    They are the codes of the shape the register gives, for the programs of `states` and whether
    or not one holds them, and the codes of the terms, found as whole words.
    """
    states = list(states)
    terms = _term_codes(states)
    patterns = []
    if terms:
        # The longer label first, for one label may start with another. A line may break in one.
        longest = sorted(terms, key=len, reverse=True)
        words = (r'\s+'.join(map(re.escape, code.split())) for code in longest)
        patterns.append(_TERM_CODE.format('|'.join(words)))
    if states:
        patterns.append(_OWN_CODE.format('|'.join(state.prefix for state in states)))
    if not patterns:
        return []
    found = (' '.join(match[0].split()) for match in re.finditer('|'.join(patterns), text))
    return list(dict.fromkeys(terms.get(code, code) for code in found))
