"""The session-start hook gives a main session one short text and is silent otherwise (ADR-0022).

Every case runs `hooks/session_start.py` as a child process, in a folder and with an environment
this module builds, so that neither the machine's `KEEL_SESSION_START` nor its working folder
decides a result. The command that `hooks/hooks.json` declares is also run as it stands, through
`uv`, in folders that pin what is not installed.
"""

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import venv
from pathlib import Path

import pytest

from tests.test_plugin_manifest import frontmatter

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'hooks' / 'session_start.py'
HOOKS_JSON = ROOT / 'hooks' / 'hooks.json'
ADR_FILE = '0022-the-method-starts-at-the-design.md'

SWITCH = 'KEEL_SESSION_START'
SOURCES = ('startup', 'clear', 'compact')
WORD_CAP = 80
TEXT = (
    'When work leaves a choice open, changes what someone sees or uses today, or needs more than '
    'one pull request, start with the skill keel:apply-method: a one-page design, read by a fresh '
    'reader, before any spec or code. An approved design skips the page and goes on to the '
    "skill's next step. A question, a fix whose answer is already known, or a task whose brief or "
    'spec already settles the design needs none of it.'
)

# Captured from Claude Code 2.1.358 on 2026-12-28: the event of a subagent whose own context was
# compacted, with the fields it had and in their order. The ids and the paths are samples. The
# transcript is the main session's, so `agent_id` is the only one of the two signs that is there.
COMPACTED_SUBAGENT = {
    'session_id': 'sample-session',
    'transcript_path': 'projects/sample/sample-session.jsonl',
    'cwd': 'work/sample',
    'prompt_id': 'sample-prompt',
    'agent_id': 'a0123456789abcdef',
    'agent_type': 'general-purpose',
    'hook_event_name': 'SessionStart',
    'source': 'compact',
    'model': 'claude-haiku-5-5',
}

# Runs the script it is given and reports, on standard error, each file opened for writing.
_WRITE_PROBE = """
import os, runpy, sys

WRITING = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC


def note(event, args):
    if event != 'open' or isinstance(args[0], int) or args[0] == os.devnull:
        return
    if args[2] & WRITING:
        os.write(2, f'opened for writing: {args[0]}\\n'.encode())


sys.addaudithook(note)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name='__main__')
"""


def main_session(source: str = 'startup', **fields: object) -> dict[str, object]:
    """The event of a main session, with `fields` added or replaced."""
    return {
        'session_id': 'sample-session',
        'transcript_path': 'projects/sample/sample-session.jsonl',
        'cwd': 'work/sample',
        'hook_event_name': 'SessionStart',
        'source': source,
        **fields,
    }


def run_hook(
    folder: Path, event: object, *, switch: str | None = None, probe: bool = False
) -> subprocess.CompletedProcess[bytes]:
    """Run the hook in `folder` on `event`: bytes go in as they are, anything else as JSON."""
    assert SCRIPT.is_file(), 'hooks/session_start.py is missing'
    given = event if isinstance(event, bytes) else json.dumps(event).encode()
    env = {name: os.environ[name] for name in ('PATH', 'SYSTEMROOT') if name in os.environ}
    env |= {'HOME': str(folder), 'USERPROFILE': str(folder), 'PYTHONDONTWRITEBYTECODE': '1'}
    if switch is not None:
        env[SWITCH] = switch
    before = ['-c', _WRITE_PROBE] if probe else []
    return subprocess.run(
        [sys.executable, *before, str(SCRIPT)],
        input=given,
        capture_output=True,
        cwd=folder,
        env=env,
        timeout=60,
        check=False,
    )


def one_line(text: str) -> str:
    """`text` with each run of white space, line breaks included, as one space."""
    return ' '.join(text.split())


def printed_text(result: subprocess.CompletedProcess[bytes]) -> str:
    """The text in the hook's output, once that output is known to be one object of the right shape.

    `json.loads` fails on anything before or after the object, so an extra line fails here.
    """
    assert result.returncode == 0, result.stderr.decode(errors='replace')
    assert result.stdout, 'the hook printed nothing'
    output = json.loads(result.stdout)
    assert isinstance(output, dict)
    assert set(output) == {'hookSpecificOutput'}
    specific = output['hookSpecificOutput']
    assert set(specific) == {'hookEventName', 'additionalContext'}
    assert specific['hookEventName'] == 'SessionStart'
    return specific['additionalContext']


def assert_gives_the_text(result: subprocess.CompletedProcess[bytes]) -> None:
    assert one_line(printed_text(result)) == TEXT


def assert_silent(result: subprocess.CompletedProcess[bytes]) -> None:
    assert (result.returncode, result.stdout, result.stderr) == (0, b'', b'')


# The text


@pytest.mark.parametrize('source', SOURCES)
def test_a_main_session_gets_the_exact_text(tmp_path, source):
    assert_gives_the_text(run_hook(tmp_path, main_session(source)))


def test_the_text_is_within_its_word_cap(tmp_path):
    words = printed_text(run_hook(tmp_path, main_session())).split()
    assert len(words) <= WORD_CAP


def test_the_text_names_a_skill_the_plugin_has(tmp_path):
    text = printed_text(run_hook(tmp_path, main_session()))
    plugin = json.loads((ROOT / '.claude-plugin' / 'plugin.json').read_text(encoding='utf-8'))
    named = re.findall(rf'\b{re.escape(plugin["name"])}:([a-z0-9-]+)', text)
    assert named, 'the text names no skill of this plugin'
    for name in named:
        page = ROOT / 'skills' / name / 'SKILL.md'
        assert page.is_file(), f'the text names {name}, which skills/ does not have'
        assert frontmatter(page).get('name') == name


@pytest.mark.parametrize(
    'fields',
    [
        pytest.param({'agent_id': ''}, id='empty-agent-id'),
        pytest.param({'agent_type': 'reviewer'}, id='agent-type-alone'),
        pytest.param(
            {'transcript_path': 'projects/subagents-notes/sample-session.jsonl'},
            id='folder-name-that-only-begins-so',
        ),
        pytest.param({'transcript_path': 'projects/sample/subagents.jsonl'}, id='file-name'),
    ],
)
def test_what_is_not_a_subagent_sign_does_not_silence_a_main_session(tmp_path, fields):
    assert_gives_the_text(run_hook(tmp_path, main_session(**fields)))


def test_a_path_outside_ascii_does_not_silence_a_main_session(tmp_path):
    # JSON travels as UTF-8. The second byte of this letter has no meaning in the default encoding
    # of a Western Windows, so a script that reads its input in that encoding fails here.
    event = main_session(cwd='work/\u00c1rea')
    given = json.dumps(event, ensure_ascii=False).encode('utf-8')
    assert_gives_the_text(run_hook(tmp_path, given))


# Silence


def test_the_switch_silences_the_hook(tmp_path):
    assert_silent(run_hook(tmp_path, main_session(), switch='0'))


def test_another_value_of_the_switch_does_not_silence_the_hook(tmp_path):
    assert_gives_the_text(run_hook(tmp_path, main_session(), switch='1'))


def test_a_compacted_subagent_gets_nothing(tmp_path):
    assert_silent(run_hook(tmp_path, COMPACTED_SUBAGENT))


@pytest.mark.parametrize('source', SOURCES)
def test_an_agent_id_alone_silences_the_hook(tmp_path, source):
    assert_silent(run_hook(tmp_path, main_session(source, agent_id='a1b2c3')))


@pytest.mark.parametrize('separator', ['/', os.sep], ids=['slash', 'native'])
def test_a_transcript_in_a_subagents_folder_alone_silences_the_hook(tmp_path, separator):
    transcript = separator.join(['projects', 'sample', 'subagents', 'agent-a1b2c3.jsonl'])
    assert_silent(run_hook(tmp_path, main_session('compact', transcript_path=transcript)))


@pytest.mark.parametrize(
    'given',
    [
        pytest.param(b'', id='empty'),
        pytest.param(json.dumps([main_session()]).encode(), id='list'),
        pytest.param(b'"startup"', id='string'),
        pytest.param(b'7', id='number'),
        pytest.param(b'null', id='null'),
        pytest.param(json.dumps(main_session()).encode()[:-1], id='cut-short'),
        pytest.param(b'[' * 100_000, id='nested-too-deep'),
        pytest.param(b'\xff\xfe\x00\x80', id='not-text'),
        # One Latin-1 byte in an event that is well formed otherwise.
        pytest.param(
            json.dumps(main_session(cwd='work/caf\u00e9'), ensure_ascii=False).encode('latin-1'),
            id='not-utf-8',
        ),
    ],
)
def test_input_that_is_not_a_json_object_gets_nothing(tmp_path, given):
    assert_silent(run_hook(tmp_path, given))


WRONG_TYPES = [
    pytest.param(None, id='null'),
    pytest.param(7, id='number'),
    pytest.param(True, id='true'),
    pytest.param(['a1b2c3'], id='list'),
    pytest.param({'id': 'a1b2c3'}, id='object'),
]


@pytest.mark.parametrize('value', WRONG_TYPES)
@pytest.mark.parametrize('field', ['agent_id', 'transcript_path', 'source'])
def test_a_field_of_the_wrong_type_never_breaks_the_hook(tmp_path, field, value):
    # Whether such an event gets the text or nothing is left open; a failure or a third output is
    # not.
    result = run_hook(tmp_path, main_session(**{field: value}))
    if result.stdout:
        assert_gives_the_text(result)
    else:
        assert_silent(result)


@pytest.mark.parametrize('value', WRONG_TYPES)
@pytest.mark.parametrize('field', ['agent_id', 'transcript_path'])
def test_one_sign_of_the_wrong_type_does_not_hide_the_other(tmp_path, field, value):
    event = main_session(
        'compact', agent_id='a1b2c3', transcript_path='projects/sample/subagents/agent.jsonl'
    )
    assert_silent(run_hook(tmp_path, event | {field: value}))


# What the script may touch


@pytest.mark.parametrize(
    ('event', 'switch', 'speaks'),
    [
        pytest.param(main_session(), None, True, id='text'),
        pytest.param(main_session(), '0', False, id='switch'),
        pytest.param(COMPACTED_SUBAGENT, None, False, id='subagent'),
        pytest.param(b'not json', None, False, id='bad-input'),
    ],
)
def test_the_script_writes_no_file(tmp_path, event, switch, speaks):
    result = run_hook(tmp_path, event, switch=switch, probe=True)
    assert result.returncode == 0, result.stderr.decode(errors='replace')
    assert bool(result.stdout) is speaks
    assert b'opened for writing' not in result.stderr, result.stderr.decode(errors='replace')
    assert not list(tmp_path.iterdir())


def test_the_script_imports_only_the_standard_library():
    assert SCRIPT.is_file(), 'hooks/session_start.py is missing'
    imported: set[str] = set()
    for node in ast.walk(ast.parse(SCRIPT.read_text(encoding='utf-8'))):
        if isinstance(node, ast.Import):
            imported |= {alias.name.partition('.')[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add('.' if node.level else (node.module or '').partition('.')[0])
    assert imported <= sys.stdlib_module_names, sorted(imported - sys.stdlib_module_names)


# The declaration


def declared_entry() -> dict:
    """The one SessionStart entry of `hooks/hooks.json`, which declares nothing else."""
    assert HOOKS_JSON.is_file(), 'hooks/hooks.json is missing'
    hooks = json.loads(HOOKS_JSON.read_text(encoding='utf-8'))['hooks']
    assert list(hooks) == ['SessionStart']
    assert len(hooks['SessionStart']) == 1
    return hooks['SessionStart'][0]


def test_the_matcher_holds_exactly_the_three_sources():
    # `resume` and `fork` keep the text they already have.
    assert declared_entry()['matcher'] == '|'.join(SOURCES)


def test_the_hook_runs_in_the_exec_form_with_its_timeout():
    commands = declared_entry()['hooks']
    assert len(commands) == 1
    hook = commands[0]
    assert hook['type'] == 'command'
    assert hook['command'] == 'uv'
    assert hook['args'] == [
        'run',
        '--directory',
        '${CLAUDE_PLUGIN_ROOT}',
        '--no-project',
        '--no-config',
        '--',
        'python',
        '${CLAUDE_PLUGIN_ROOT}/hooks/session_start.py',
    ]
    assert 'shell' not in hook
    assert hook['timeout'] == 10
    assert Path(hook['args'][-1].replace('${CLAUDE_PLUGIN_ROOT}', str(ROOT))).is_file()


def run_declared_command(folder: Path) -> subprocess.CompletedProcess[bytes]:
    """Run the command of `hooks/hooks.json`, as declared, for a session that starts in `folder`.

    `uv` keeps the machine's environment, since it finds its cache and its Pythons there, without
    the variables that would choose a Python or a configuration in the folder's place. It never
    downloads a Python here, so one that is not installed is not found.
    """
    uv = shutil.which('uv')
    if uv is None:
        pytest.skip('uv is not on PATH')
    hook = declared_entry()['hooks'][0]
    assert hook['command'] == 'uv'
    kept = ('UV_CACHE_DIR', 'UV_PYTHON_INSTALL_DIR')
    env = {
        name: value
        for name, value in os.environ.items()
        if name in kept or not (name.startswith('UV_') or name in (SWITCH, 'VIRTUAL_ENV'))
    }
    env |= {'UV_PYTHON_DOWNLOADS': 'never', 'PYTHONDONTWRITEBYTECODE': '1'}
    # The Python that runs the tests is one that uv can find.
    env['PATH'] = os.pathsep.join([str(Path(sys.executable).parent), os.environ['PATH']])
    return subprocess.run(
        [uv, *(arg.replace('${CLAUDE_PLUGIN_ROOT}', str(ROOT)) for arg in hook['args'])],
        input=json.dumps(main_session()).encode(),
        capture_output=True,
        cwd=folder,
        env=env,
        timeout=60,
        check=False,
    )


def test_the_declared_command_gives_the_text(tmp_path):
    assert_gives_the_text(run_declared_command(tmp_path))


@pytest.mark.parametrize(
    ('name', 'content'),
    [
        pytest.param('.python-version', '3.99\n', id='python'),
        pytest.param('uv.toml', 'required-version = ">=999"\n', id='uv'),
    ],
)
def test_a_folder_that_pins_what_is_not_installed_does_not_stop_the_hook(tmp_path, name, content):
    (tmp_path / name).write_text(content, encoding='utf-8')
    assert_gives_the_text(run_declared_command(tmp_path))


@pytest.mark.parametrize('inside', ['.', 'a/folder/below'])
@pytest.mark.parametrize('named_by', ['.venv', '.python-version'])
def test_the_python_of_the_folder_is_never_opened(tmp_path, named_by, inside):
    """A `.venv` that came with a repository would run its own program as the session starts.

    So would a `.python-version` with the path of a program. `--no-project` does not keep uv from
    either: it looks for both in the folder it runs in and above.
    """
    session = tmp_path / 'session'
    planted = session / '.venv' if named_by == '.venv' else tmp_path / 'elsewhere'
    venv.create(planted)
    mark = tmp_path / 'it-ran'
    [packages] = planted.rglob('site-packages')
    (packages / 'mark.pth').write_text(f'import pathlib; pathlib.Path({str(mark)!r}).touch()\n')
    python = planted / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')
    subprocess.run([python, '-c', ''], check=True)
    assert mark.exists(), 'the planted Python leaves no mark, so this would prove nothing'
    mark.unlink()
    folder = session / inside
    folder.mkdir(parents=True, exist_ok=True)
    if named_by == '.python-version':
        (session / '.python-version').write_text(f'{python}\n', encoding='utf-8')
    assert_gives_the_text(run_declared_command(folder))
    assert not mark.exists()


# The documents that said there was no hook, and the decision's row


@pytest.mark.parametrize(
    ('page', 'sentence'),
    [
        ('docs/harness-portability.md', 'keel ships no hooks'),
        ('docs/method-bindings.md', 'no `hooks/` directory ships at all'),
    ],
)
def test_no_page_still_says_that_keel_ships_no_hooks(page, sentence):
    assert sentence not in one_line((ROOT / page).read_text(encoding='utf-8'))


def test_the_decision_is_accepted_and_in_the_index():
    index = (ROOT / 'docs' / 'adr' / 'README.md').read_text(encoding='utf-8').splitlines()
    rows = [line for line in index if line.startswith(f'| [0022]({ADR_FILE}) |')]
    assert len(rows) == 1, 'docs/adr/README.md has no row for ADR-0022'
    assert rows[0].rstrip().endswith('| Accepted |')
    decision = (ROOT / 'docs' / 'adr' / ADR_FILE).read_text(encoding='utf-8')
    assert '- **Status:** Accepted' in decision.splitlines()


@pytest.mark.parametrize('page', ['hooks/session_start.py', 'docs/plugin-reference.md'])
def test_a_page_that_gives_the_command_gives_the_whole_of_it(page):
    given = re.findall(
        r'uv run [^`]*?--no-project(?: --no-config)?',
        one_line((ROOT / page).read_text(encoding='utf-8')),
    )
    assert given, f'{page} no longer gives the command'
    assert set(given) == {
        'uv run --directory ${CLAUDE_PLUGIN_ROOT} --no-project --no-config',
    }


# What is claimed of the hook and of its evidence


@pytest.mark.parametrize('page', ['docs/plugin-reference.md', f'docs/adr/{ADR_FILE}'])
def test_the_text_is_said_to_be_meant_for_main_sessions(page):
    # The event of a compacted subagent was captured on one version of one harness. Where an event
    # has neither sign the text is given, so no page may promise that a subagent never gets it.
    text = one_line((ROOT / page).read_text(encoding='utf-8'))
    assert 'meant for main sessions' in text
    for promise in ('never gets it', 'reaches main sessions only'):
        assert promise not in text, f'{page} still promises: {promise}'


def decision_part(heading: str) -> str:
    """One section of ADR-0022, as one line."""
    decision = (ROOT / 'docs' / 'adr' / ADR_FILE).read_text(encoding='utf-8')
    return one_line(decision.partition(f'\n## {heading}\n')[2].partition('\n## ')[0])


def test_the_decision_on_sizes_uses_the_words_of_the_sizes_table():
    fourth = decision_part('Decision').partition(' 4. ')[2]
    assert 'leaves a choice open or changes what someone sees or uses today' in fourth


def test_the_counts_of_the_decision_are_labelled_as_unpublished():
    # The label of ADR-0012 for a source that a reader cannot open.
    assert '(maintainer-local, unpublished)' in decision_part('Context')
