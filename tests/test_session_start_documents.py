"""The pages and checks that say what the plugin ships take in the session-start hook (ADR-0022).

`tests/test_session_start_hook.py` judges the hook itself; nothing there reads these.
"""

import tomllib
from pathlib import Path

import pytest

from tests.test_surface_portability import SURFACE_DIRS

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    ('page', 'wanted'),
    [
        ('README.md', 'KEEL_SESSION_START'),
        ('docs/plugin-reference.md', 'KEEL_SESSION_START'),
        ('docs/installation.md', 'KEEL_SESSION_START'),
        ('docs/extension-points.md', '`hooks/`'),
        # In backticks: the page also holds `.githooks/`.
        ('CONTRIBUTING.md', '`hooks/**`'),
    ],
)
def test_a_page_names_the_hook(page, wanted):
    assert wanted in (ROOT / page).read_text(encoding='utf-8')


def test_the_portability_page_has_a_section_for_the_hook():
    page = (ROOT / 'docs' / 'harness-portability.md').read_text(encoding='utf-8')
    assert '## The session-start hook' in page.splitlines()


def test_a_change_to_the_hook_is_charged_to_the_changelog():
    frame = tomllib.loads((ROOT / 'railform.toml').read_text(encoding='utf-8'))
    assert {'prefix': 'hooks/', 'file': 'CHANGELOG.md'} in frame['changelog']['records']


def test_the_portability_check_reads_the_hooks_folder():
    assert ROOT / 'hooks' in SURFACE_DIRS
