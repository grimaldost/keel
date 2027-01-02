"""`docs/evidence/usage_count.py`, the count that `docs/evidence.md` announces before its date.

The transcripts here are made up, in the form Claude Code writes: one JSON record on each line. What
is held is the rule, since the count is only worth its announcement while the rule stays the same.
"""

import importlib.util
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'docs' / 'evidence' / 'usage_count.py'
spec = importlib.util.spec_from_file_location('usage_count', SCRIPT)
assert spec is not None and spec.loader is not None
usage_count = importlib.util.module_from_spec(spec)
sys.modules['usage_count'] = usage_count
spec.loader.exec_module(usage_count)

SINCE = datetime(2026, 3, 1, tzinfo=UTC)
UNTIL = datetime(2026, 3, 15, tzinfo=UTC)
PAGE = 'docs/design/a-page.md'


class Transcript:
    """The records of one session, each a minute after the one before."""

    def __init__(self, day: int = 2, name: str = ''):
        self.day, self.name, self.records = day, name or uuid4().hex, []

    def add(self, **record) -> 'Transcript':
        minute = len(self.records)
        moment = f'2026-03-{self.day:02d}T10:{minute:02d}:00.000Z'
        name = f'{self.day}-{minute}-{self.name}'
        self.records.append({'uuid': name, 'timestamp': moment, **record})
        return self

    def prompt(self, text: str, **more) -> 'Transcript':
        return self.add(type='user', message={'role': 'user', 'content': text}, **more)

    def call(self, name: str, **given) -> 'Transcript':
        block = {'type': 'tool_use', 'name': name, 'input': given}
        return self.add(type='assistant', message={'role': 'assistant', 'content': [block]})

    def documents(self, times: int = 5) -> 'Transcript':
        for _ in range(times):
            self.call('Write', file_path=PAGE)
        return self

    def started(self, text: str) -> 'Transcript':
        return self.add(
            type='attachment',
            attachment={
                'type': 'hook_additional_context',
                'hookEvent': 'SessionStart',
                'content': [text],
            },
        )

    def save(self, folder: Path, name: str) -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f'{name}.jsonl'
        path.write_text('\n'.join(map(json.dumps, self.records)) + '\n', encoding='utf-8')
        return path


def read(transcript: Transcript, tmp_path: Path):
    return usage_count.read_session(transcript.save(tmp_path, 'one'))


def count(projects: Path) -> dict[str, str]:
    lines = usage_count.count(projects, SINCE, UNTIL)
    return dict(line.split(': ', 1) for line in lines)


@pytest.mark.parametrize(
    ('calls', 'is_work'),
    [
        ([('Write', {'file_path': PAGE})] * 5, True),
        ([('Edit', {'file_path': 'C:\\work\\plan.md'})] * 5, True),
        ([('Write', {'file_path': PAGE})] * 4, False),
        ([('Write', {'file_path': 'src/design.py'})] * 9, False),
        ([('Read', {'file_path': PAGE})] * 9, False),
        ([('Bash', {'command': 'gh pr create --draft'})] * 4, True),
        ([('Bash', {'command': 'gh pr create --draft'})] * 3, False),
        ([('Bash', {'command': 'gh pr view 1'})] * 9, False),
    ],
)
def test_what_makes_a_session_of_design_or_delivery(tmp_path, calls, is_work):
    transcript = Transcript().prompt('do it')
    for name, given in calls:
        transcript.call(name, **given)
    assert read(transcript, tmp_path).is_work is is_work


def test_keel_named_before_the_work_leaves_the_session_out(tmp_path):
    assert read(Transcript().prompt('use the keel method').documents(), tmp_path).named
    assert read(Transcript().prompt('run check-ready on it').documents(), tmp_path).named
    assert not read(Transcript().prompt('a keeled boat').documents(), tmp_path).named
    # Said after the first document, it did not lead the session there.
    assert not read(Transcript().prompt('go').documents().prompt('use keel'), tmp_path).named


def test_keel_named_in_a_file_that_a_prompt_points_to(tmp_path):
    brief = tmp_path / 'brief.md'
    brief.write_text('Apply keel to this.', encoding='utf-8')
    session = read(Transcript().prompt('placeholder').documents(), tmp_path)
    session.prompts = [(session.began, f'read {brief} first')]
    assert session.named is (usage_count.FILE_RE.search(str(brief)) is not None)


def test_a_queued_prompt_names_it_and_what_the_harness_adds_does_not(tmp_path):
    queued = Transcript().add(
        type='attachment', attachment={'type': 'queued_command', 'prompt': 'use keel'}
    )
    assert read(queued.documents(), tmp_path).named
    assert not read(Transcript().prompt('use keel', isMeta=True).documents(), tmp_path).named
    assert not read(Transcript().started('use keel').documents(), tmp_path).named


def test_a_record_of_a_subagent_is_not_the_sessions(tmp_path):
    transcript = Transcript().prompt('go').documents()
    transcript.call('Skill', skill=usage_count.SKILL)
    transcript.records[-1]['isSidechain'] = True
    assert not read(transcript, tmp_path).opened


def test_the_count_over_a_window(tmp_path):
    """Four sessions count, and three open keel; the rest are left out, each for its reason."""
    project = tmp_path / 'project'
    opens = {'skill': usage_count.SKILL}
    told = f'{usage_count.SENTENCES}: a one-page design'
    Transcript().started(told).call('Skill', **opens).documents().save(project, 'before')
    Transcript().started(told).documents().call('Skill', **opens).save(project, 'after')
    Transcript().documents().call('Skill', **opens).save(project, 'untold')
    Transcript().started(told).documents().call('Skill', skill='other').save(project, 'never')
    Transcript().prompt('use keel').call('Skill', **opens).documents().save(project, 'named')
    Transcript().call('Skill', **opens).documents(2).save(project, 'small')
    Transcript(day=20).call('Skill', **opens).documents().save(project, 'late')
    subagents = project / 'before' / 'subagents'
    Transcript().started('another text').save(subagents, 'agent-1')
    Transcript().prompt('go').save(subagents, 'agent-2')
    said = count(tmp_path)
    assert said['sessions that began in it'] == '6; given the sentences: 3'
    assert said['of design or delivery'] == '5; somebody named keel first in 1'
    assert said['counted'] == '4; given the sentences: 3'
    assert said['opened keel'] == '3 of 4; before the work began: 1'
    assert said['subagents that began in it'] == (
        '2; with a session start of their own: 1; given the sentences: 0'
    )
    assert said['result'] == 'none yet, 4 of the 8 sessions it needs'


def test_a_copy_of_a_session_counts_once_with_the_longer_one(tmp_path):
    # A session that was forked leaves two transcripts that begin with the same records.
    short, long = (Transcript(name='one').prompt('go').documents() for _ in range(2))
    long.call('Skill', skill=usage_count.SKILL)
    short.save(tmp_path / 'project', 'a')
    long.save(tmp_path / 'project', 'b')
    said = count(tmp_path)
    assert said['sessions that began in it'].startswith('1;')
    assert said['opened keel'] == '1 of 1; before the work began: 0'


def test_a_subagent_that_got_the_sentences_is_counted(tmp_path):
    record = Transcript().started(usage_count.SENTENCES)
    record.records[-1]['isSidechain'] = True
    record.save(tmp_path / 'project' / 'main' / 'subagents', 'agent-1')
    assert count(tmp_path)['subagents that began in it'].endswith('given the sentences: 1')


@pytest.mark.parametrize(('opened', 'result'), [(6, 'reached'), (5, 'not reached')])
def test_the_bar_is_three_of_four_over_eight_sessions(tmp_path, opened, result):
    for number in range(8):
        transcript = Transcript().documents()
        if number < opened:
            transcript.call('Skill', skill=usage_count.SKILL)
        transcript.save(tmp_path / 'project', str(number))
    said = count(tmp_path)
    assert said['result'] == f'{result}, the bar is 3 of 4'
    assert said['rate'].startswith(f'{opened / 8:.2f}, 95% Wilson ')


def test_the_interval_is_the_one_the_page_uses():
    # Rows of `docs/evidence.md`: 0 of 5, 5 of 5 and 3 of 3.
    assert [f'{x:.2f}' for x in usage_count.wilson(0, 5)] == ['0.00', '0.43']
    assert [f'{x:.2f}' for x in usage_count.wilson(5, 5)] == ['0.57', '1.00']
    assert [f'{x:.2f}' for x in usage_count.wilson(3, 3)] == ['0.44', '1.00']


def test_the_count_prints_no_text_name_or_path_of_a_session(tmp_path):
    Transcript().prompt('a private sentence').documents().save(tmp_path / 'secret', 'session-name')
    printed = '\n'.join(usage_count.count(tmp_path, SINCE, UNTIL))
    for private in ('private sentence', 'secret', 'session-name', PAGE, str(tmp_path)):
        assert private not in printed


def test_the_page_announces_the_rule_the_script_applies():
    page = ' '.join((ROOT / 'docs' / 'evidence.md').read_text(encoding='utf-8').split())
    section = page.split('## The count in use, announced')[1].split(' ## ')[0]
    assert '`docs/evidence/usage_count.py`' in section
    assert '--since 2026-12-29T11:48:00Z' in section
    assert '12 January 2027' in section
    words = {3 / 4: '3 of 4', 8: 'at least 8', 5: '5 times', 4: '4 pull requests'}
    for value in (
        usage_count.BAR,
        usage_count.SESSIONS_NEEDED,
        usage_count.DOCUMENTS,
        usage_count.PULL_REQUESTS,
    ):
        assert words[value] in section
