"""How many work sessions open keel when nobody names it, as `docs/evidence.md` announces.

    python docs/evidence/usage_count.py

It reads the transcripts that Claude Code keeps on this machine and prints counts, never a text, a
name or a path of a session. It writes nothing. The rule was published on 2 January 2027, before
any session counted, and a change to it makes another count:

- A session counts by the moment it began, from `START` to the look it is judged at. What is
  recorded after that look is not read. Sessions that a program started are left out.
- A session of design or delivery calls `Write` or `Edit` 5 times or more on a design document (a
  `.md` path that matches `DOCUMENT_RE`), or makes 4 shell calls or more that hold `gh pr create`.
  Its work begins at the first of these.
- Somebody named keel in it when, before its work begins, a prompt holds one of the words of
  `NAMED`, or the full Windows path of a `.md` or `.toml` file that holds one. A prompt is what a
  person typed, or chose when the session asked, or another session sent; it is not a notice, a
  summary or a report of the session's own subagent. Its first 3,000 characters are read, and each
  file as it is on the day of the count, but for one that the session itself made with `Write`.
- The session opened keel when it called the skill `keel:apply-method` and no prompt before that had
  named keel.
- A copy of a session, as a fork leaves, shares records with it. Of those that share any, the one
  with most prompts and calls at the look counts.
- At the first look every session that counts is judged, when they are 8 or more. With fewer, the
  first 8 to begin are judged at the first later look that has them. After the last one there is no
  verdict.
"""

import argparse
import json
import math
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

START = datetime(2026, 12, 29, 11, 48, tzinfo=UTC)
LOOKS = tuple(START + timedelta(weeks=weeks) for weeks in (2, 4, 6, 8, 10))

DOCUMENTS = 5
PULL_REQUESTS = 4
SESSIONS_NEEDED = 8
BAR = 3 / 4

DOCUMENT_RE = re.compile(
    r'(spec|design|desenho|adr|rfc|proposta|plano|plan)[^/\\]*[/\\]?[^/\\]*\.md$'
    r'|[/\\](specs?|adr|decisions|design|requirements)[/\\][^/\\]+\.md$',
    re.IGNORECASE,
)
NAMED = re.compile(
    r'\bkeel\b|definition of ready|check-ready|apply-method|defini[cç][aã]o de pronto',
    re.IGNORECASE,
)
FILE_RE = re.compile(r'[A-Za-z]:[/\\][^\s`"\'<>|)]+?\.(?:md|toml)')
REMINDER_RE = re.compile(r'<system-reminder[^>]*>.*?</system-reminder[^>]*>', re.DOTALL)
MESSAGE_RE = re.compile(
    r'<cross-session-message[^>]*>(.*?)(?:</cross-session-message|$)', re.DOTALL
)
# How a text begins that the harness put in the place of a prompt.
HARNESS = (
    '<system-reminder',
    '<task-notification',
    '<agent-message',
    '<local-command-',
    '<bash-',
    'This session is being continued',
)
MOMENT_RE = re.compile(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|\+00:00)?')
SKILL = 'keel:apply-method'
SENTENCES = f'start with the skill {SKILL}'
PROMPT_LENGTH = 3000
FILE_SIZE = 200_000
# A line with none of these is not read: a transcript can hold a gigabyte of other records.
KEYS = ('"tool_use"', '"type":"user"', '"queued_command"', '"SessionStart"')


@dataclass
class Session:
    """What the count needs of one transcript. Every moment is the record's own text, in UTC."""

    began: str = ''
    entrypoint: str = ''  # of the first record that has one
    ids: set[str] = field(default_factory=set)  # of its first record, its prompts and its calls
    prompts: list[tuple[str, str]] = field(default_factory=list)
    documents: list[str] = field(default_factory=list)
    pull_requests: list[str] = field(default_factory=list)
    opened: list[str] = field(default_factory=list)
    started: list[str] = field(default_factory=list)  # the session-start hooks that ran in it
    told: list[str] = field(default_factory=list)  # those that gave it the sentences of keel
    files: dict[str, tuple[str, str]] = field(default_factory=dict)  # the first call on each file
    odd_records: int = 0

    def until(self, look: datetime) -> 'Session':
        """The session as it stood at a look."""
        end = look.strftime('%Y-%m-%dT%H:%M:%S')

        def before(moments: list[str]) -> list[str]:
            return [moment for moment in moments if moment < end]

        return Session(
            began=self.began,
            entrypoint=self.entrypoint,
            ids=self.ids,
            prompts=[(moment, text) for moment, text in self.prompts if moment < end],
            documents=before(self.documents),
            pull_requests=before(self.pull_requests),
            opened=before(self.opened),
            started=before(self.started),
            told=before(self.told),
            files={name: first for name, first in self.files.items() if first[0] < end},
        )

    @property
    def by_program(self) -> bool:
        return self.entrypoint.startswith('sdk')

    @property
    def weight(self) -> int:
        """How many prompts and calls of it count."""
        calls = (self.documents, self.pull_requests, self.opened)
        return len(self.prompts) + sum(map(len, calls))

    @property
    def is_work(self) -> bool:
        return len(self.documents) >= DOCUMENTS or len(self.pull_requests) >= PULL_REQUESTS

    @property
    def was_work_without_keel(self) -> bool:
        """Whether it is work still, leaving out what came after keel was opened."""
        end = min(self.opened, default='9')
        written = [moment for moment in self.documents if moment < end]
        asked = [moment for moment in self.pull_requests if moment < end]
        return len(written) >= DOCUMENTS or len(asked) >= PULL_REQUESTS

    @property
    def work_began(self) -> str:
        return min(self.documents + self.pull_requests, default='')

    def named_by(self, moment: str) -> bool:
        said = [text for when, text in self.prompts if when <= moment]
        return any(NAMED.search(text) or self._named_in_a_file(text) for text in said)

    def _named_in_a_file(self, prompt: str) -> bool:
        names = [name for name in FILE_RE.findall(prompt) if not self._made(name)]
        return any(NAMED.search(_read(name) or '') for name in names)

    def _made(self, name: str) -> bool:
        """Whether the session made the file: it wrote it whole before it read or changed it."""
        return self.files.get(_same(name), ('', ''))[1] == 'Write'

    @property
    def named(self) -> bool:
        return self.named_by(self.work_began)

    @property
    def opened_unasked(self) -> bool:
        return bool(self.opened) and not self.named_by(min(self.opened))

    @property
    def missing_files(self) -> int:
        """The files that its prompts point to and that are not there any more."""
        named = {name for _, text in self.prompts for name in FILE_RE.findall(text)}
        return sum(1 for name in named if _read(name) is None)


def _read(name: str) -> str | None:
    """The text of a file that a prompt points to, '' when it is too long, None when it is gone."""
    try:
        path = Path(name.replace('\\\\', '\\'))
        if path.stat().st_size >= FILE_SIZE:
            return ''
        return path.read_text(encoding='utf-8', errors='replace')
    except (OSError, ValueError):
        return None


def _same(name: str) -> str:
    return re.sub(r'[/\\]+', '/', name).lower()


def _text(content: object) -> str:
    if isinstance(content, str):
        return content
    blocks = content if isinstance(content, list) else []
    texts = [block.get('text') for block in blocks if isinstance(block, dict)]
    return '\n'.join(text for text in texts if isinstance(text, str))


def _said(record: dict) -> str:
    """What a person typed or chose, or another session sent, or '' for what the harness wrote."""
    queued = record.get('attachment') or {}
    if queued.get('type') == 'queued_command':
        source, content = queued, queued.get('prompt')
    elif record.get('type') == 'user':
        source, content = record, (record.get('message') or {}).get('content')
    else:
        return ''
    origin = source.get('origin') if isinstance(source.get('origin'), dict) else {}
    notice = 'task-notification' in (origin.get('kind'), source.get('commandMode'))
    if record.get('isCompactSummary') or notice or origin.get('senderTaskId'):
        return ''
    text = _text(content)
    if origin.get('kind') == 'human':
        return REMINDER_RE.sub('', text).strip()[:PROMPT_LENGTH]
    # What another session sent comes among words of the harness, and marked `isMeta` as they are.
    if messages := MESSAGE_RE.findall(text):
        return '\n'.join(messages)[:PROMPT_LENGTH]
    if answers := _answers(record):
        return answers[:PROMPT_LENGTH]
    text = REMINDER_RE.sub('', text).strip()
    return '' if record.get('isMeta') or text.startswith(HARNESS) else text[:PROMPT_LENGTH]


def _answers(record: dict) -> str:
    """What a person answered when the session asked, without the questions, which are its own."""
    result = record.get('toolUseResult')
    answers = result.get('answers') if isinstance(result, dict) else None
    return '\n'.join(map(str, answers.values())) if isinstance(answers, dict) else ''


def _records(path: Path) -> Iterator[object]:
    """The records of a transcript that the count can use, and the first one with a moment."""
    dated = False
    with path.open(encoding='utf-8', errors='replace') as stream:
        for line in stream:
            if dated and not any(key in line for key in KEYS):
                continue
            try:
                record = json.loads(line)
            except (ValueError, RecursionError):
                continue
            dated = dated or (isinstance(record, dict) and bool(_moment_of(record)))
            yield record


def _moment_of(record: dict) -> str:
    moment = record.get('timestamp')
    if not isinstance(moment, str) or not MOMENT_RE.fullmatch(moment):
        return ''
    try:
        _moment(moment)
    except ValueError:
        return ''
    return moment


def read_session(path: Path, *, subagent: bool = False) -> Session:
    """Read one transcript. A record of a subagent inside a main one is left out."""
    session = Session()
    for record in _records(path):
        try:
            _take(session, record, subagent=subagent)
        except (AttributeError, TypeError, ValueError):
            session.odd_records += 1
    return session


def _take(session: Session, record: object, *, subagent: bool) -> None:
    if not isinstance(record, dict) or (record.get('isSidechain') and not subagent):
        return
    moment, name = _moment_of(record), str(record.get('uuid') or '')
    if not moment or (name and name in session.ids):
        return
    if not session.began or moment < session.began:
        session.began = moment
        session.ids.add(name)
    session.entrypoint = session.entrypoint or str(record.get('entrypoint') or '')
    if (record.get('attachment') or {}).get('hookEvent') == 'SessionStart':
        session.started.append(moment)
        if SENTENCES in json.dumps(record['attachment'], ensure_ascii=False):
            session.told.append(moment)
    elif said := _said(record):
        session.prompts.append((moment, said))
        session.ids.add(name)
    elif record.get('type') == 'assistant':
        for block in (record.get('message') or {}).get('content') or []:
            if block.get('type') == 'tool_use' and _take_call(session, moment, block):
                session.ids.add(name)


def _take_call(session: Session, moment: str, block: dict) -> bool:
    name, given = block.get('name'), block.get('input') or {}
    if name in ('Read', 'Write', 'Edit'):
        session.files.setdefault(_same(str(given.get('file_path') or '')), (moment, name))
    if name == 'Skill' and given.get('skill') == SKILL:
        session.opened.append(moment)
    elif name in ('Write', 'Edit') and DOCUMENT_RE.search(str(given.get('file_path') or '')):
        session.documents.append(moment)
    elif name in ('Bash', 'PowerShell') and 'gh pr create' in str(given.get('command') or ''):
        session.pull_requests.append(moment)
    else:
        return False
    return True


def read_all(
    files: Iterable[Path], since: datetime, *, subagents: bool
) -> tuple[list[Session], int]:
    """The transcripts written to since then, and how many could not be read."""
    sessions: list[Session] = []
    unread = 0
    for path in files:
        try:
            if path.stat().st_mtime >= since.timestamp():
                sessions.append(read_session(path, subagent=subagents))
        except (OSError, ValueError):
            unread += 1
    return sessions, unread


def _without_copies(sessions: list[Session]) -> list[Session]:
    kept: list[Session] = []
    seen: set[str] = set()
    for session in sorted(sessions, key=lambda session: (-session.weight, session.began)):
        if seen.isdisjoint(session.ids - {''}):
            kept.append(session)
        seen |= session.ids - {''}
    return sorted(kept, key=lambda session: session.began)


def wilson(hits: int, total: int) -> tuple[float, float]:
    """The 95% Wilson interval of a rate."""
    z = 1.959964
    rate, spread = hits / total, z * z / total
    middle = (rate + spread / 2) / (1 + spread)
    half = z * math.sqrt(rate * (1 - rate) / total + spread / (4 * total)) / (1 + spread)
    return max(0.0, middle - half), min(1.0, middle + half)


def _rate(hits: int, total: int) -> str:
    if not total:
        return '0 of 0'
    low, high = wilson(hits, total)
    return f'{hits} of {total} ({hits / total:.2f}, 95% Wilson {low:.2f} to {high:.2f})'


@dataclass
class Count:
    """The sessions of a window, as they stood at its end."""

    began: list[Session]
    by_program: int
    work: list[Session]
    counted: list[Session]

    @classmethod
    def of(cls, sessions: list[Session], since: datetime, until: datetime) -> 'Count':
        def within(session: Session) -> bool:
            return bool(session.began) and since <= _moment(session.began) < until

        # Cut first: what came after the look does not say which copy counts.
        every = _without_copies([session.until(until) for session in sessions if within(session)])
        began = [session for session in every if not session.by_program]
        work = [session for session in began if session.is_work]
        counted = [session for session in work if not session.named]
        return cls(began, len(every) - len(began), work, counted)


def _moment(text: str) -> datetime:
    moment = datetime.fromisoformat(text.replace('Z', '+00:00'))
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _verdict(judged: list[Session]) -> str:
    opened = sum(session.opened_unasked for session in judged)
    reached = 'reached' if opened >= BAR * len(judged) else 'not reached'
    return f'{reached}: {opened} of {len(judged)}, and the bar is 3 of 4'


def judge(sessions: list[Session], now: datetime) -> tuple[Count, datetime, str]:
    """The count at the look that decides, or at the latest one, its moment, and the result."""
    passed = [look for look in LOOKS if look <= now]
    for look in passed:
        count = Count.of(sessions, START, look)
        if len(count.counted) >= SESSIONS_NEEDED:
            judged = count.counted if look == LOOKS[0] else count.counted[:SESSIONS_NEEDED]
            return count, look, _verdict(judged)
    end = passed[-1] if passed else now
    count = Count.of(sessions, START, end)
    have = f'{len(count.counted)} of the {SESSIONS_NEEDED} sessions it needs'
    if not passed:
        return count, end, f'a rehearsal, before the first look on {LOOKS[0]:%Y-%m-%d}: {have}'
    if end == LOOKS[-1]:
        return count, end, f'no verdict: {have}, and this was the last look'
    return count, end, f'none yet: {have}; the next look is on {LOOKS[len(passed)]:%Y-%m-%d}'


def report(projects: Path, now: datetime, window: tuple[datetime, datetime] | None) -> list[str]:
    """The lines of the count, or of another window, which has no verdict."""
    since = window[0] if window else START
    sessions, unread = read_all(projects.glob('*/*.jsonl'), since, subagents=False)
    agents, lost = read_all(projects.glob('*/*/subagents/**/*.jsonl'), since, subagents=True)
    if window:
        count, until, result = (
            Count.of(sessions, *window),
            window[1],
            'none: not the announced window',
        )
    else:
        count, until, result = judge(sessions, now)
    counted, opened = count.counted, [s for s in count.counted if s.opened_unasked]
    first = [session for session in opened if min(session.opened) <= session.work_began]
    asked = [session for session in counted if session.opened and not session.opened_unasked]
    strict = [session for session in counted if session.was_work_without_keel]
    subagents = Count.of(agents, since, until).began
    return [
        f'window: {since:%Y-%m-%d %H:%M} to {until:%Y-%m-%d %H:%M} UTC',
        f'sessions that began in it: {len(count.began)}; given the sentences: '
        f'{_told(count.began)}; started by a program, left out: {count.by_program}',
        f'of design or delivery: {len(count.work)}; somebody named keel first in '
        f'{len(count.work) - len(counted)}',
        f'counted: {len(counted)}; given the sentences: {_told(counted)}',
        f'opened keel unasked: {_rate(len(opened), len(counted))}',
        f'of these, before the work began: {len(first)}; besides them, opened after somebody named '
        f'it: {len(asked)}',
        'leaving out what was written after keel was opened: '
        f'{_rate(sum(session.opened_unasked for session in strict), len(strict))}',
        f'subagents that began in it: {len(subagents)}; with a session start of their own: '
        f'{sum(bool(session.started) for session in subagents)}; given the sentences: '
        f'{_told(subagents)}',
        f'files that prompts point to and are gone: {sum(s.missing_files for s in count.work)}; '
        f'transcripts not read: {unread + lost}; records not read: '
        f'{sum(session.odd_records for session in (*sessions, *agents))}',
        f'result: {result}',
    ]


def _told(sessions: list[Session]) -> int:
    return sum(bool(session.told) for session in sessions)


def main() -> None:
    parser = argparse.ArgumentParser(description='Count the sessions that opened keel unasked.')
    parser.add_argument('--projects', type=Path, default=Path.home() / '.claude' / 'projects')
    parser.add_argument(
        '--window',
        nargs=2,
        type=_moment,
        metavar=('SINCE', 'UNTIL'),
        help='another window, as two ISO dates in UTC; it gets no verdict',
    )
    given = parser.parse_args()
    window = (given.window[0], given.window[1]) if given.window else None
    print('\n'.join(report(given.projects, datetime.now(UTC), window)))


if __name__ == '__main__':
    main()
