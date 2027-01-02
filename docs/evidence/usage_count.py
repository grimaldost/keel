"""How many work sessions open keel when nobody names it, as `docs/evidence.md` announces.

    python docs/evidence/usage_count.py --since 2026-12-29T11:48:00Z

It reads the transcripts that Claude Code keeps on this machine and prints counts, never a text, a
name or a path of a session. It writes nothing. The rule is the one of the count made before keel
0.30.0, and it was published before the sessions it judges: a change to it makes another count.

- A session counts by the moment it began, in the window from `--since` to `--until`.
- A session of design or delivery writes or edits design documents 5 times or more, or opens 4 pull
  requests or more. Its work begins at the first of these.
- Somebody named keel in it when, before its work begins, a prompt holds one of the words of
  `NAMED`, or the path of a `.md` or `.toml` file that holds one. The first 3,000 characters of each
  prompt are read, and each file as it is on the day of the count.
- The session opened keel when it called the skill `keel:apply-method`, at any moment.
- A copy of a session, which begins with the same record, counts once, by the longer transcript.
"""

import argparse
import json
import math
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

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
SKILL = 'keel:apply-method'
SENTENCES = f'start with the skill {SKILL}'
PROMPT_LENGTH = 3000
FILE_SIZE = 200_000
# A line with none of these is not read: a transcript can hold a gigabyte of other records.
KEYS = ('"tool_use"', '"type":"user"', '"queued_command"', '"SessionStart"')


@dataclass
class Session:
    """What the count needs of one transcript. Every moment is the record's own text, in UTC."""

    first: str = ''  # the id of its first record
    began: str = ''
    prompts: list[tuple[str, str]] = field(default_factory=list)
    documents: list[str] = field(default_factory=list)
    pull_requests: list[str] = field(default_factory=list)
    opened: list[str] = field(default_factory=list)
    started: bool = False  # a session-start hook ran in it
    told: bool = False  # the sentences of keel reached it

    @property
    def is_work(self) -> bool:
        return len(self.documents) >= DOCUMENTS or len(self.pull_requests) >= PULL_REQUESTS

    @property
    def work_began(self) -> str:
        return min(self.documents[:1] + self.pull_requests[:1], default='')

    @property
    def named(self) -> bool:
        before = [text for moment, text in self.prompts if moment <= self.work_began]
        return any(NAMED.search(text) or _names_it_in_a_file(text) for text in before)


def _names_it_in_a_file(prompt: str) -> bool:
    for name in FILE_RE.findall(prompt):
        path = Path(name.replace('\\\\', '\\'))
        try:
            if path.stat().st_size < FILE_SIZE and NAMED.search(
                path.read_text(encoding='utf-8', errors='replace')
            ):
                return True
        except OSError:
            continue
    return False


def _text(content: object) -> str:
    if isinstance(content, str):
        return content
    blocks = [block for block in content or [] if isinstance(block, dict)]
    return '\n'.join(block.get('text', '') for block in blocks if block.get('type') == 'text')


def _records(path: Path) -> Iterator[dict]:
    """The records of a transcript that the count can use, each once, and the first one dated."""
    seen: set[str] = set()
    dated = False
    with path.open(encoding='utf-8', errors='replace') as stream:
        for line in stream:
            if dated and not any(key in line for key in KEYS):
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if not isinstance(record, dict) or record.get('uuid') in seen:
                continue
            if record.get('uuid'):
                seen.add(record['uuid'])
            dated = dated or bool(record.get('timestamp'))
            yield record


def read_session(path: Path, *, subagent: bool = False) -> Session:
    """Read one transcript. A record of a subagent inside a main one is left out."""
    session = Session()
    for record in _records(path):
        if record.get('isSidechain') and not subagent:
            continue
        session.first = session.first or record.get('uuid') or ''
        moment = record.get('timestamp') or ''
        if moment and (not session.began or moment < session.began):
            session.began = moment
        attachment = record.get('attachment') or {}
        if attachment.get('hookEvent') == 'SessionStart':
            session.started = True
            session.told |= SENTENCES in json.dumps(attachment, ensure_ascii=False)
        elif attachment.get('type') == 'queued_command':
            prompt = _text(attachment.get('prompt'))[:PROMPT_LENGTH]
            session.prompts.append((moment, prompt))
        content = (record.get('message') or {}).get('content')
        if record.get('type') == 'user' and not record.get('isMeta'):
            if said := _text(content).strip():
                session.prompts.append((moment, said[:PROMPT_LENGTH]))
        elif record.get('type') == 'assistant' and isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get('type') == 'tool_use':
                    _read_call(session, moment, block.get('name'), block.get('input') or {})
    return session


def _read_call(session: Session, moment: str, name: str | None, given: dict) -> None:
    if name == 'Skill' and given.get('skill') == SKILL:
        session.opened.append(moment)
    elif name in ('Write', 'Edit') and DOCUMENT_RE.search(str(given.get('file_path') or '')):
        session.documents.append(moment)
    elif name in ('Bash', 'PowerShell') and 'gh pr create' in str(given.get('command') or ''):
        session.pull_requests.append(moment)


def wilson(hits: int, total: int) -> tuple[float, float]:
    """The 95% Wilson interval of a rate."""
    z = 1.959964
    rate, spread = hits / total, z * z / total
    middle = (rate + spread / 2) / (1 + spread)
    half = z * math.sqrt(rate * (1 - rate) / total + spread / (4 * total)) / (1 + spread)
    return max(0.0, middle - half), min(1.0, middle + half)


def _moment(text: str) -> datetime:
    moment = datetime.fromisoformat(text.replace('Z', '+00:00'))
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _sessions(files: Iterator[Path], since: datetime, *, subagents: bool) -> Iterator[Session]:
    """The session of each transcript written to since then, the copies left out."""
    touched = [path for path in files if path.stat().st_mtime >= since.timestamp()]
    seen: set[str] = set()
    for path in sorted(touched, key=lambda path: path.stat().st_size, reverse=True):
        session = read_session(path, subagent=subagents)
        if session.first and session.first in seen:
            continue
        seen.add(session.first)
        yield session


def count(projects: Path, since: datetime, until: datetime) -> list[str]:
    """The lines of the count."""

    def within(session: Session) -> bool:
        return bool(session.began) and since <= _moment(session.began) < until

    main = _sessions(projects.glob('*/*.jsonl'), since, subagents=False)
    began = [session for session in main if within(session)]
    work = [session for session in began if session.is_work]
    judged = [session for session in work if not session.named]
    opened = [session for session in judged if session.opened]
    first = [session for session in opened if min(session.opened) <= session.work_began]
    agents = _sessions(projects.glob('*/*/subagents/**/*.jsonl'), since, subagents=True)
    subagents = [session for session in agents if within(session)]
    lines = [
        f'window: {since:%Y-%m-%d %H:%M} to {until:%Y-%m-%d %H:%M} UTC',
        f'sessions that began in it: {len(began)}; given the sentences: '
        f'{sum(session.told for session in began)}',
        f'of design or delivery: {len(work)}; somebody named keel first in '
        f'{len(work) - len(judged)}',
        f'counted: {len(judged)}; given the sentences: {sum(session.told for session in judged)}',
        f'opened keel: {len(opened)} of {len(judged)}; before the work began: {len(first)}',
        f'subagents that began in it: {len(subagents)}; with a session start of their own: '
        f'{sum(session.started for session in subagents)}; given the sentences: '
        f'{sum(session.told for session in subagents)}',
    ]
    if judged:
        low, high = wilson(len(opened), len(judged))
        lines.append(f'rate: {len(opened) / len(judged):.2f}, 95% Wilson {low:.2f} to {high:.2f}')
    if len(judged) < SESSIONS_NEEDED:
        lines.append(f'result: none yet, {len(judged)} of the {SESSIONS_NEEDED} sessions it needs')
    else:
        reached = len(opened) >= BAR * len(judged)
        lines.append(f'result: {"reached" if reached else "not reached"}, the bar is 3 of 4')
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description='Count the sessions that opened keel unasked.')
    parser.add_argument('--since', required=True, type=_moment, help='an ISO date, UTC')
    parser.add_argument('--until', type=_moment, default=datetime.now(UTC), help='default: now')
    parser.add_argument('--projects', type=Path, default=Path.home() / '.claude' / 'projects')
    given = parser.parse_args()
    print('\n'.join(count(given.projects, given.since, given.until)))


if __name__ == '__main__':
    main()
