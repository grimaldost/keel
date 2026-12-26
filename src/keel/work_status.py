"""The status page of a program, as text: a folded state, the rules and a clock in, Markdown out.

No file, no clock of its own and no printing. Every fixed string comes from the labels of the
rules. A line break carries no meaning in what is rendered: each line is a heading, a list item, or
a paragraph between blank lines. `docs/work-register.md` describes the page.
"""

from collections.abc import Iterable, Sequence
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from keel.work_register import (
    CODE_HELD_TWICE,
    NONE,
    OTHER,
    STRAY_FILE,
    TEMPORARY_FILE,
    UNOPENED,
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
)
from keel.work_register_store import Rules

# The states of a series in the order the counts give them.
_COUNTED = ('done', 'active', 'waiting', 'planned', 'dropped')
_RUNNING = ('active', 'waiting')
_CLOSED = ('done', 'dropped')

# The problems the operator repairs on the files; every other repair records an entry.
_REPAIRED_BY_HAND = (UNOPENED, TEMPORARY_FILE, STRAY_FILE)

# What ends a sentence, full-width marks included, and what may still follow it.
_ENDS = ('.', '!', '?', '\u2026', '\u3002', '\uff01', '\uff1f')
_CLOSERS = '"\'`*_)]}\u00bb\u201d\u2019'


def _zone(offset: str) -> timezone:
    """The fixed offset that `page.utc_offset` writes, such as `-03:00`."""
    size = timedelta(hours=int(offset[1:3]), minutes=int(offset[4:]))
    return timezone(-size if offset.startswith('-') else size)


def _items(texts: Iterable[str]) -> str:
    return '\n'.join(f'- {text}' for text in texts)


def _with_nested(text: str, nested: Iterable[str]) -> str:
    return '\n'.join((text, *(f'  - {line}' for line in nested)))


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
        self.waiting = self._waiting()
        self.returned = [item for item in state.decisions if item.standing == 'returned']
        self.running = [item for item in state.series if item.state in _RUNNING]
        self._series: dict[str, Series] = {}
        for item in state.series:
            # Of two entries that hold one code, the first is the one the code stands for.
            self._series.setdefault(item.code, item)

    def _waiting(self) -> list[Decision]:
        """The open decisions by what waiting costs, then by the day each was first asked."""
        found = [item for item in self.state.decisions if item.standing == 'open']
        return sorted(
            found,
            key=lambda item: (0 if item.blocks else 1 if item.risk else 2, item.day(self.zone)),
        )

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
            self._changed(),
            self._next_and_closed(),
            self._problems(),
        )

    def long_form(self) -> str:
        """Every open decision in full, every change, and every series with its state."""
        changes = [self.change(change) for change in reversed(self._listed_changes())]
        return self._document(
            self._title(),
            self._about(),
            self._part(
                'heading_every_series',
                _items(self._series_item(item) for item in self.state.series),
            ),
            self._waiting_for_you(self.waiting, []),
            self._part('heading_every_change', _items(changes)),
            self._problems(),
        )

    def _document(self, *parts: Sequence[str]) -> str:
        return '\n\n'.join(block for part in parts for block in part) + '\n'

    def _part(self, heading: str, *blocks: str, **values: object) -> list[str]:
        """A heading with what goes under it, or nothing when nothing does."""
        found = [block for block in blocks if block]
        return [f'## {self.label(heading, **values)}', *found] if found else []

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
        if blocking := sum(bool(item.blocks) for item in self.waiting):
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
            if decision.standing in ('open', 'returned') and self._is_blocked(series, decision):
                returned = decision.standing == 'returned'
                key = 'waits_on_returned' if returned else 'waits_on'
                lines.append(self.label(key, decision=self._subject(decision)))
        return _with_nested(self._item(self._subject(series), series.summary), lines)

    def _is_blocked(self, series: Series, decision: Decision) -> bool:
        """Whether a decision blocks this series, and not another one that holds its code."""
        return series.code in decision.blocks and self._series[series.code] is series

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
        naming += [item for item in self.state.decisions if self._is_blocked(series, item)]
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
        if not decision.blocks:
            return []
        series = self._joined(self._subject(self._series[code]) for code in decision.blocks)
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
        counted = self._joined(self._counted(key, count) for key, count in counts if count)
        command = self._command('--all')
        return self._part(
            'heading_changed',
            _items(self.change(change) for change in listed),
            self.label('other_changes', counts=counted, command=command) if counted else '',
            date=first,
        )

    def change(self, change: Change) -> str:
        """One entry in one line: the day of writing, what it is about, and what happened."""
        entry = change.entry
        subject = self._changed_subject(change)
        what = self._what_happened(change)
        if entry.happened_on and entry.happened_on != self._written(entry):
            what = _sentences([what, self.label('happened_on', date=entry.happened_on)])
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
            state = self.label(f'state_{entry.state}')
            text = self.label('change_state', state=state, evidence=entry.evidence)
            return f'{text} {entry.note}' if entry.note else text
        if isinstance(entry, Correction):
            return f'{self._corrected(entry)} {entry.reason}'
        if isinstance(entry, Program):
            return self.label('change_program')
        return self.label('change_series' if isinstance(entry, Series) else 'change_decision')

    def _takes_the_place(self, answer: Answer) -> bool:
        """Whether the decision had been answered already when this answer was written."""
        return any(
            earlier.outcome == 'chosen' and earlier.id < answer.id
            for decision in self.state.decisions
            if decision.code == answer.decision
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

    # Next and closed, and the problems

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

    def _problems(self) -> list[str]:
        lines = [self.problem(problem) for problem in self.state.problems]
        return self._part('heading_problems', _items(lines))

    def problem(self, problem: Problem) -> str:
        """A problem in one line: its file or code, what it is, and its repair."""
        # A file that cannot be opened may hold what another problem lacks: an entry recorded to
        # repair that one would void what is sound.
        closed = any(item.kind == UNOPENED for item in self.state.problems)
        waits = closed and problem.kind not in _REPAIRED_BY_HAND
        text = self.label(
            'problem',
            # A file name may hold what no line of the page can.
            where=' '.join(problem.where.splitlines()),
            problem=self.label(f'problem_{problem.key}'),
            repair=self.label('repair_after_opening' if waits else f'repair_{problem.key}'),
        )
        if problem.kind != CODE_HELD_TWICE:
            return text
        coded = (*self.state.series, *self.state.decisions, *self.state.terms)
        held = [item for item in coded if item.code == problem.where]
        ids = self._joined(self.named(f'`{item.id}`', item.name) for item in held)
        return f'{text} {self.label("held_by", ids=ids)}'

    # The list of programs

    @property
    def is_idle(self) -> bool:
        """Whether nothing runs, comes next or waits in the program."""
        planned = self._in_state('planned')
        return not (self.running or planned or self.waiting or self.returned)

    def overview(self) -> str:
        """The program in one line, and under it what waits and what went quiet."""
        states = ('active', 'waiting', 'planned', 'done')
        head = self.label(
            'program_line',
            program=self.program,
            series=self._joined(self._counted(state, self._in_state(state)) for state in states),
            decisions=self._counted('decisions', len(self.waiting)),
        )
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
