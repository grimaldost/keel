"""A program in the folder keel is called from does not run in the place of the one on PATH.

keel opens `git` by its name, from inside whatever repository it is called in. Windows looks for
such a name in the current folder before PATH, so a `git.exe` that came with the repository ran
instead. Each command that asks git something runs here in two equal repositories, one of them with
a `git.exe` of its own, and has to give the same answer in both.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from keel.cli import _open_programs_from_path_only

pytestmark = pytest.mark.skipif(
    sys.platform != 'win32', reason='only Windows looks for a program in the current folder'
)

FIXTURES = Path(__file__).parent / 'fixtures' / 'adversarial'
VARIABLE = 'NoDefaultCurrentDirectoryInExePath'
VOCABULARY = """schema = "work-vocabulary/v1"
rule = "Ask when no noun fits."

[[nouns]]
name = "voyage"
axis = "scope"
definition = "every leg between two ports"
"""
# Called from `docs`, so that the top of the repository is an answer that only git gives. With each,
# a part of its right answer: two runs that both fail say the same too.
COMMANDS = [
    (['check-ready', '../spec.md'], '2 fired'),
    (['init', 'method'], 'docs/method/method-bindings.md'),
    (['re-anchor', '../spec.md', '--check', '--by-content', 'HEAD'], 'nothing to repoint'),
    (['vocabulary'], 'voyage'),
]


def environment(*, on_path: bool = True) -> dict[str, str]:
    """This one without the variable, which a terminal does not set and an agent's shell may."""
    kept = {name: value for name, value in os.environ.items() if name.upper() != VARIABLE.upper()}
    if on_path:
        # An empty entry, which a `;;` leaves, and a dot are the current folder as well.
        kept['PATH'] = os.pathsep.join(['', '.', kept['PATH']])
    moment = '2026-01-02T03:04:05+00:00'
    return {
        **kept,
        'GIT_AUTHOR_DATE': moment,
        'GIT_COMMITTER_DATE': moment,
        'KEEL_GATE_LEDGER': 'off',
        'KEEL_VOCABULARY': 'off',
    }


def repository(folder: Path) -> Path:
    """A repository where each of the commands gets an answer from git."""
    git = shutil.which('git')
    if git is None or not Path(git).is_absolute() or Path(git).suffix.lower() != '.exe':
        pytest.skip('there is no git.exe on PATH')

    def run(*args: str) -> str:
        settings = ('user.name=x', 'user.email=x@example.com', 'commit.gpgsign=false')
        who = [part for setting in settings for part in ('-c', setting)]
        return subprocess.run(
            [git, *who, *args],
            cwd=folder,
            env=environment(),
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    shutil.copytree(FIXTURES / 'tree', folder)
    (folder / 'docs').mkdir(exist_ok=True)
    (folder / 'AGENTS.md').write_text('# AGENTS.md\n', encoding='utf-8')
    (folder / '.keel').mkdir()
    (folder / '.keel' / 'vocabulary.toml').write_text(VOCABULARY, encoding='utf-8')
    run('init', '-q', '-b', 'main')
    run('add', '-A')
    run('commit', '-q', '-m', 'first')
    spec = (FIXTURES / 'clean-series.md').read_text(encoding='utf-8')
    artifact = '- **Certification artifact:**'
    assert spec.count(artifact) == 1
    spec = spec.replace(artifact, f'- **Base:** `{run("rev-parse", "HEAD")}`\n{artifact}')
    (folder / 'spec.md').write_text(spec, encoding='utf-8')
    return folder


def plant(folder: Path) -> None:
    """A `git.exe` that does nothing and exits with 1: the system's `hostname`, given an option."""
    system = Path(os.environ['SystemRoot']) / 'System32'
    shutil.copyfile(system / 'hostname.exe', folder / 'git.exe')


def says(args: list[str], folder: Path) -> tuple[int, str]:
    done = subprocess.run(
        [sys.executable, '-m', 'keel', *args],
        cwd=folder / 'docs',
        env=environment(),
        capture_output=True,
        text=True,
        encoding='utf-8',
        check=False,
    )
    return done.returncode, (done.stdout + done.stderr).replace(str(folder), '<repository>')


@pytest.mark.parametrize(
    'given',
    [
        pytest.param(environment(on_path=False), id='the-current-folder'),
        pytest.param({**environment(), VARIABLE: '1'}, id='an-entry-of-path'),
    ],
)
def test_without_the_guard_the_planted_program_runs(tmp_path, given):
    # The control, for each of the two ways: if Windows stopped looking there, the tests below would
    # prove nothing.
    plant(tmp_path)
    asked = "import subprocess, sys; sys.exit(subprocess.run(['git', '--version']).returncode)"
    done = subprocess.run(
        [sys.executable, '-c', asked],
        cwd=tmp_path,
        env=given,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 1
    assert 'git version' not in done.stdout


def test_a_folder_with_a_root_and_no_drive_stays(monkeypatch):
    # `os.path.isabs` says no for it since Python 3.13, and git may be in one.
    monkeypatch.setenv(VARIABLE, '')
    gone = ['', '.', 'tools', 'C:']
    stay = ['\\Git\\cmd', '/Git/cmd', 'C:\\Git', '"C:\\Program Files\\Git"', '\\\\host\\share']
    monkeypatch.setenv('PATH', ';'.join(gone + stay))
    _open_programs_from_path_only()
    assert os.environ['PATH'].split(';') == stay


@pytest.mark.parametrize(('args', 'answer'), COMMANDS, ids=[args[0] for args, _ in COMMANDS])
def test_a_command_asks_the_git_on_path(tmp_path, args, answer):
    planted = repository(tmp_path / 'planted')
    plant(planted / 'docs')
    said = says(args, planted)
    assert answer in said[1]
    assert said == says(args, repository(tmp_path / 'clean'))
