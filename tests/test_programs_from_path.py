"""A program in the folder keel is called from does not run in the place of the one on PATH.

keel opens `git` by its name, from inside whatever repository it is called in. Windows looks for
such a name in the current folder before PATH, so a `git.exe` that came with the repository ran
instead.
Each command that asks git something runs here in two equal repositories, one of them with a
`git.exe` of its own, and has to say the same in both.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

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
# Called from `docs`, so that the top of the repository is an answer that only git gives.
COMMANDS = [
    ['check-ready', '../spec.md'],
    ['init', 'method'],
    ['re-anchor', '../spec.md', '--check', '--by-content', 'HEAD'],
    ['vocabulary'],
]


def environment() -> dict[str, str]:
    """This one without the variable, which a terminal does not set and an agent's shell may."""
    kept = {name: value for name, value in os.environ.items() if name.upper() != VARIABLE.upper()}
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
    if git is None or not Path(git).is_absolute():
        pytest.skip('there is no git on PATH')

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
    """A `git.exe` that only says how to use it: the system's `hostname`, which takes no option."""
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


def test_without_the_guard_the_planted_program_runs(tmp_path):
    # The control: if Windows stopped looking in the current folder, the tests below would prove
    # nothing.
    plant(tmp_path)
    asked = "import subprocess; subprocess.run(['git', '--version'])"
    done = subprocess.run(
        [sys.executable, '-c', asked],
        cwd=tmp_path,
        env=environment(),
        capture_output=True,
        text=True,
        check=True,
    )
    assert 'git version' not in done.stdout


@pytest.mark.parametrize('args', COMMANDS, ids=lambda args: args[0])
def test_a_command_asks_the_git_on_path(tmp_path, args):
    planted = repository(tmp_path / 'planted')
    plant(planted / 'docs')
    assert says(args, planted) == says(args, repository(tmp_path / 'clean'))
