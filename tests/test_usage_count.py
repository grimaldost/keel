"""`docs/evidence/usage_count.py`, the count that `docs/evidence.md` announces before its date.

The transcripts here are made up, in the form Claude Code writes: one JSON record on each line. What
is held is the rule, since the count is only worth its announcement while the rule stays the same.
"""

import importlib.util
import json
import sys
from datetime import datetime, timedelta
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

START, LOOKS = usage_count.START, usage_count.LOOKS
PAGE = 'docs/design/a-page.md'
TOLD = f'{usage_count.SENTENCES}: a one-page design'


class Transcript:
    """The records of one session, each a minute after the one before."""

    def __init__(self, began: datetime = START + timedelta(days=1), name: str = ''):
        self.began, self.name, self.records = began, name or uuid4().hex, []

    def add(self, **record) -> 'Transcript':
        count = len(self.records)
        moment = f'{self.began + timedelta(minutes=count):%Y-%m-%dT%H:%M:%S}.000Z'
        self.records.append({'uuid': f'{self.name}-{count}', 'timestamp': moment, **record})
        return self

    def later(self, **more) -> 'Transcript':
        self.began += timedelta(**more)
        return self

    def prompt(self, text: str, **more) -> 'Transcript':
        return self.add(type='user', message={'role': 'user', 'content': text}, **more)

    def queued(self, text: str, **more) -> 'Transcript':
        return self.add(
            type='attachment', attachment={'type': 'queued_command', 'prompt': text, **more}
        )

    def call(self, name: str, **given) -> 'Transcript':
        block = {'type': 'tool_use', 'name': name, 'input': given}
        return self.add(type='assistant', message={'role': 'assistant', 'content': [block]})

    def opens(self) -> 'Transcript':
        return self.call('Skill', skill=usage_count.SKILL)

    def documents(self, times: int = 5) -> 'Transcript':
        for _ in range(times):
            self.call('Write', file_path=PAGE)
        return self

    def started(self, text: str) -> 'Transcript':
        event = {'type': 'hook_additional_context', 'hookEvent': 'SessionStart', 'content': [text]}
        return self.add(type='attachment', attachment=event)

    def save(self, folder: Path, name: str = '') -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f'{name or self.name}.jsonl'
        # With no space after the marks, as Claude Code writes, which the program looks for.
        lines = [json.dumps(record, separators=(',', ':')) for record in self.records]
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        return path


def read(transcript: Transcript, tmp_path: Path):
    return usage_count.read_session(transcript.save(tmp_path))


def count(projects: Path, now: datetime = LOOKS[0]) -> dict[str, str]:
    return dict(line.split(': ', 1) for line in usage_count.report(projects, now, None))


# --- what a session is ----------------------------------------------------------------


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
    assert read(Transcript().queued('use keel').documents(), tmp_path).named
    assert not read(Transcript().prompt('a keeled boat').documents(), tmp_path).named
    # Said after the first document, it did not lead the session there.
    later = read(Transcript().prompt('go').documents().prompt('use keel'), tmp_path)
    assert [text for _, text in later.prompts] == ['go', 'use keel']
    assert not later.named


def test_keel_opened_because_somebody_asked_is_not_opened_unasked(tmp_path):
    asked = Transcript().prompt('go').documents().prompt('stop, use keel').opens()
    unasked = Transcript().prompt('go').documents().opens().prompt('so you used keel')
    assert not read(asked, tmp_path).opened_unasked
    assert read(unasked, tmp_path).opened_unasked


def test_keel_named_in_a_file_that_a_prompt_points_to(tmp_path):
    brief = tmp_path / 'brief.md'
    brief.write_text('Apply keel to this.', encoding='utf-8')
    session = read(Transcript().prompt('placeholder').documents(), tmp_path)
    session.prompts = [(session.began, f'read {brief} first')]
    on_a_drive = usage_count.FILE_RE.search(str(brief)) is not None
    assert session.named is on_a_drive
    brief.unlink()
    assert not session.named
    assert session.missing_files == int(on_a_drive)


def test_a_file_that_the_session_made_itself_names_nothing(tmp_path, monkeypatch):
    # A page stamped from the template of keel says `keel check-design` in its first lines.
    page = 'C:/w/docs/design/importer.md'
    monkeypatch.setattr(usage_count, '_read', lambda name: 'Run `keel check-design`.')
    made = Transcript().prompt(f'add it, with the design in {page}').opens()
    for _ in range(5):
        made.call('Write', file_path=page.replace('/', '\\'))
    made = read(made, tmp_path)
    assert made.opened_unasked and not made.named
    given = Transcript().prompt(f'read {page}').call('Read', file_path=page).documents()
    given = read(given.call('Write', file_path=page), tmp_path)
    assert given.named


NOTICE = {'kind': 'task-notification'}
HUMAN = {'kind': 'human'}
PEER = {'kind': 'peer', 'from': 'local_1'}
MESSAGE = '<cross-session-message from="local_1">use keel</cross-session-message>'


@pytest.mark.parametrize(
    'transcript',
    [
        Transcript().prompt('use keel', isMeta=True),
        Transcript().prompt('use keel', isCompactSummary=True),
        Transcript().prompt('This session is being continued, and it used keel'),
        Transcript().prompt('keel is done', origin=NOTICE),
        Transcript().prompt('<system-reminder>use keel</system-reminder>\ngo on'),
        Transcript().prompt('<task-notification>keel</task-notification>'),
        Transcript().queued('keel is done', commandMode='task-notification'),
        Transcript().queued('keel passes', origin={'kind': 'peer', 'senderTaskId': 'a1'}),
        Transcript().queued('<agent-message from="a1">keel</agent-message>'),
        Transcript().started('use keel'),
        Transcript().prompt('<local-command-stdout>keel:apply-method</local-command-stdout>'),
        Transcript().prompt('<system-reminder>use keel</system-reminder>\ngo on', origin=HUMAN),
        Transcript().prompt(MESSAGE.replace('use keel', 'go on').replace('local_1', 'keel')),
        Transcript().prompt(f'In keel: {MESSAGE}'.replace('use keel', 'go'), isMeta=True),
        Transcript().prompt(f'It was said: {MESSAGE}', isCompactSummary=True),
    ],
    ids=range(15),
)
def test_what_the_harness_writes_names_nothing(tmp_path, transcript):
    assert not read(transcript.documents(), tmp_path).named


def test_what_another_session_sends_does(tmp_path):
    wrapped = f'<system-reminder id="1">It sent a message: {MESSAGE}</system-reminder>'
    # Claude Code marks them `isMeta`, as it does its own notices.
    for more in ({}, {'origin': PEER}, {'origin': PEER, 'isMeta': True}):
        for text in (MESSAGE, wrapped):
            assert read(Transcript().prompt(text, **more).documents(), tmp_path).named, more
            assert read(Transcript().queued(text, **more).documents(), tmp_path).named, more


@pytest.mark.parametrize(
    'text',
    [
        'This session is being continued from another, where you used keel. Use keel.',
        '<task-notification>x</task-notification> use keel for this',
        'what is <system-reminder> for? then use keel',
    ],
)
def test_what_a_person_types_is_read_as_it_is(tmp_path, text):
    assert read(Transcript().prompt(text, origin=HUMAN).documents(), tmp_path).named


def test_an_answer_to_a_question_of_the_session_is_what_a_person_says(tmp_path):
    def answered(question: str, answer: str) -> Transcript:
        block = {'type': 'tool_result', 'content': f'The user answered: "{question}"="{answer}"'}
        result = {'questions': [question], 'answers': {question: answer}}
        made = Transcript().prompt('go')
        made.add(type='user', message={'content': [block]}, toolUseResult=result)
        return made.opens().documents()

    assert not read(answered('How?', 'use keel'), tmp_path).opened_unasked
    assert read(answered('With keel?', 'as you like'), tmp_path).opened_unasked


def test_a_record_of_a_subagent_is_not_the_sessions(tmp_path):
    transcript = Transcript().prompt('go').documents().opens()
    transcript.records[-1]['isSidechain'] = True
    assert not read(transcript, tmp_path).opened


# --- the window -----------------------------------------------------------------------


def test_the_count_over_the_window(tmp_path):
    """Four sessions count, and three open keel; the rest are left out, each for its reason."""
    project = tmp_path / 'project'
    Transcript().started(TOLD).opens().documents().save(project, 'before')
    Transcript().started(TOLD).documents().opens().save(project)
    Transcript().documents().opens().save(project)
    Transcript().started(TOLD).documents().call('Skill', skill='other').save(project)
    Transcript().prompt('use keel').opens().documents().save(project)
    Transcript().opens().documents(2).save(project)
    Transcript(LOOKS[0] + timedelta(days=1)).opens().documents().save(project)
    Transcript(START - timedelta(days=1)).opens().documents().save(project)
    program = Transcript().opens().documents()
    program.records[0]['entrypoint'] = 'sdk-cli'
    program.save(project)
    subagents = project / 'before' / 'subagents'
    Transcript().started('another text').save(subagents)
    Transcript().prompt('go').save(subagents)
    said = count(tmp_path)
    assert said['sessions that began in it'] == (
        '6; given the sentences: 3; started by a program, left out: 1'
    )
    assert said['of design or delivery'] == '5; somebody named keel first in 1'
    assert said['counted'] == '4; given the sentences: 3'
    assert said['opened keel unasked'].startswith('3 of 4 (0.75, 95% Wilson ')
    assert said['of these, before the work began'].startswith('1; ')
    # The session that opened keel first wrote its five documents under it.
    assert said['leaving out what was written after keel was opened'].startswith('2 of 3 (')
    assert said['subagents that began in it'] == (
        '2; with a session start of their own: 1; given the sentences: 0'
    )
    assert said['result'] == (
        'none yet: 4 of the 8 sessions it needs; the next look is on 2027-01-26'
    )


def test_what_comes_after_the_look_changes_nothing(tmp_path):
    project = tmp_path / 'project'
    Transcript().documents().later(weeks=9).opens().save(project)
    Transcript().documents(3).later(weeks=9).documents(2).save(project)
    said = count(tmp_path, LOOKS[0] + timedelta(days=3))
    assert said['window'].endswith(' to 2027-01-12 11:48 UTC')
    assert said['of design or delivery'].startswith('1;')
    assert said['opened keel unasked'].startswith('0 of 1')


def _fill(project: Path, began: datetime, opened: int, total: int) -> None:
    for number in range(total):
        transcript = Transcript(began + timedelta(hours=number)).documents()
        (transcript.opens() if number < opened else transcript).save(project)


@pytest.mark.parametrize(('opened', 'result'), [(6, 'reached'), (5, 'not reached')])
def test_the_bar_is_three_of_four_over_eight_sessions(tmp_path, opened, result):
    _fill(tmp_path / 'project', START, opened, 8)
    assert count(tmp_path)['result'] == f'{result}: {opened} of 8, and the bar is 3 of 4'


def test_a_verdict_does_not_change_at_a_later_day(tmp_path):
    project = tmp_path / 'project'
    _fill(project, START, 5, 9)
    _fill(project, LOOKS[0] + timedelta(days=1), 9, 9)
    for now in (LOOKS[0], LOOKS[0] + timedelta(days=9), LOOKS[-1]):
        assert count(tmp_path, now)['result'] == 'not reached: 5 of 9, and the bar is 3 of 4'


def test_a_fork_or_a_program_after_the_look_does_not_change_the_verdict(tmp_path):
    project = tmp_path / 'project'
    _fill(project, START, 5, 7)
    eighth = Transcript(START + timedelta(hours=9), name='eighth').prompt('go').documents().opens()
    eighth.records[0]['entrypoint'] = 'claude-desktop'
    eighth.save(project)
    said = 'reached: 6 of 8, and the bar is 3 of 4'
    assert count(tmp_path)['result'] == said
    fork = Transcript(START + timedelta(hours=9), name='eighth').prompt('go').later(days=20)
    for _ in range(12):
        fork.prompt('another thing')
    fork.save(project, 'fork')
    assert count(tmp_path)['result'] == said
    eighth.later(days=20).prompt('go on', entrypoint='sdk-cli').save(project)
    assert count(tmp_path, LOOKS[1])['result'] == said


def test_after_the_first_look_the_first_eight_are_judged(tmp_path):
    project = tmp_path / 'project'
    _fill(project, START, 5, 7)
    _fill(project, LOOKS[0] + timedelta(days=1), 5, 5)
    assert count(tmp_path)['result'].startswith('none yet: 7 of the 8 sessions')
    for now in (LOOKS[1], LOOKS[-1]):
        assert count(tmp_path, now)['result'] == 'reached: 6 of 8, and the bar is 3 of 4'


def test_before_the_first_look_it_is_a_rehearsal_and_after_the_last_there_is_no_verdict(tmp_path):
    _fill(tmp_path / 'project', START, 2, 2)
    early = count(tmp_path, START + timedelta(days=4))['result']
    assert early == 'a rehearsal, before the first look on 2027-01-12: 2 of the 8 sessions it needs'
    late = count(tmp_path, LOOKS[-1] + timedelta(days=90))['result']
    assert late == 'no verdict: 2 of the 8 sessions it needs, and this was the last look'


def test_another_window_gets_no_verdict(tmp_path):
    _fill(tmp_path / 'project', START, 8, 8)
    lines = usage_count.report(tmp_path, LOOKS[0], (START, LOOKS[0]))
    assert lines[-1] == 'result: none: not the announced window'


# --- copies, odd records and what is printed ------------------------------------------


def test_a_copy_counts_once_by_the_one_with_most_prompts_and_calls(tmp_path):
    project = tmp_path / 'project'
    short = Transcript(name='one').prompt('go').documents()
    long = Transcript(name='one').prompt('go').documents().opens()
    short.records[2]['message']['content'].append({'type': 'text', 'text': 'x' * 9000})
    # A copy may begin with a record of its own, before those it shares.
    own = {**short.records[0], 'uuid': 'its-own', 'timestamp': f'{START:%Y-%m-%dT%H:%M:%S}Z'}
    short.records.insert(0, {**own, 'type': 'system'})
    short.save(project, 'a')
    long.save(project, 'b')
    said = count(tmp_path)
    assert said['sessions that began in it'].startswith('1;')
    assert said['opened keel unasked'].startswith('1 of 1 ')


def test_a_subagent_that_got_the_sentences_is_counted(tmp_path):
    record = Transcript().started(TOLD)
    record.records[-1]['isSidechain'] = True
    record.save(tmp_path / 'project' / 'main' / 'subagents')
    assert count(tmp_path)['subagents that began in it'].endswith('given the sentences: 1')


ODD = [
    {'timestamp': 5},
    {'timestamp': '0'},
    {'timestamp': '2026-12-30T10:00:00 x'},
    {'timestamp': '0000-00-00T00:00:00Z'},
    {'attachment': 'text'},
    {'message': 'text', 'type': 'user'},
    {'type': 'assistant', 'message': {'content': ['text']}},
    {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'input': 'text'}]}},
    {'type': 'user', 'message': {'content': [{'type': 'text', 'text': None}]}},
    {'type': 'user', 'message': {'content': 'see C:/a\0b.md'}},
    {'uuid': ['a']},
]


def test_an_odd_record_or_file_neither_stops_the_count_nor_shows_a_path(tmp_path, capsys):
    project = tmp_path / 'somebody-private-client'
    transcript = Transcript()
    for odd in ODD:
        transcript.add()
        transcript.records[-1].update({'type': 'user', **odd})
    path = transcript.documents().opens().save(project)
    with path.open('a', encoding='utf-8') as stream:
        stream.write('[1, 2]\n{"half": \n\n"tool_use"' + '[' * 200_000 + '\n')
    (project / 'a-folder.jsonl').mkdir()
    said = count(tmp_path)
    assert said['opened keel unasked'].startswith('1 of 1 ')
    assert 'transcripts not read: 1' in said['files that prompts point to and are gone']
    printed = '\n'.join(said.values()) + capsys.readouterr().err
    assert 'private' not in printed


def test_the_count_prints_no_text_name_or_path_of_a_session(tmp_path):
    Transcript().prompt('a private sentence').documents().save(tmp_path / 'secret', 'its-name')
    printed = '\n'.join(usage_count.report(tmp_path, LOOKS[0], None))
    for private in ('private sentence', 'secret', 'its-name', PAGE, str(tmp_path)):
        assert private not in printed


def test_the_interval_is_the_one_the_page_uses():
    # Rows of `docs/evidence.md`: 0 of 5, 5 of 5 and 3 of 3.
    assert [f'{x:.2f}' for x in usage_count.wilson(0, 5)] == ['0.00', '0.43']
    assert [f'{x:.2f}' for x in usage_count.wilson(5, 5)] == ['0.57', '1.00']
    assert [f'{x:.2f}' for x in usage_count.wilson(3, 3)] == ['0.44', '1.00']


def test_the_page_announces_the_rule_the_program_applies():
    page = ' '.join((ROOT / 'docs' / 'evidence.md').read_text(encoding='utf-8').split())
    section = page.split('## The count in use, announced')[1].split(' ## ')[0]
    assert 'python docs/evidence/usage_count.py' in section
    months = {1: 'January', 2: 'February', 3: 'March'}
    for look in LOOKS:
        assert f'{look.day} {months[look.month]}' in section
    assert f'{START.day} December 2026, at {START:%H:%M} UTC' in section
    words = {3 / 4: '3 of 4', 8: '8 or more', 5: '5 times or more', 4: '4 shell calls or more'}
    for value in (
        usage_count.BAR,
        usage_count.SESSIONS_NEEDED,
        usage_count.DOCUMENTS,
        usage_count.PULL_REQUESTS,
    ):
        assert words[value] in section
