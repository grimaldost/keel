"""Where the page, the spec and their reviews stay when a project's documents name no other tool.

A saved review names keel, word for word, and some repositories forbid that in their documents. One
session stopped there: no text of keel said what to do. The rule has one home, the paragraph
"Place:" of the design page, which the skill already sends to; the other texts point to it.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / 'src' / 'keel' / 'templates'


def _one_line(path: Path) -> str:
    return ' '.join(path.read_text(encoding='utf-8').split())


def _place() -> str:
    page = (TEMPLATES / 'design-page.md').read_text(encoding='utf-8')
    return ' '.join(page.split('\nPlace:')[1].split('\nLanguage:')[0].split())


@pytest.mark.parametrize(
    'step',
    [
        'documents may name no other tool, this comes first',
        'says where working documents stay',
        'ask the owner of the repository',
        'in the file that holds the rule',
        '`docs/design-local/`',
        'root `.gitignore`',
        # The line is only in the tree where it was written: a copy to another tree was committed.
        'in each tree, before a file goes there, `git check-ignore <file>` has to print its path',
        'what `keel init` copies',
        'after each run of it',
        'A file that git already tracks stays where it is until the owner answers',
        # A pull request with a page alone certifies no spec, and the base gate is saved after it.
        'whenever one of its files changes, and always before removing a worktree that has it',
        'A search from the root skips it',
        'says that the spec is not published',
    ],
)
def test_the_place_paragraph_has_each_step(step):
    assert step in _place()


def test_the_local_folder_is_not_the_one_a_project_publishes():
    # A project may have published documents in `docs/design/`, and ignoring it would hide new ones.
    assert re.search(r'`docs/design/`[^.]*\.gitignore', _place()) is None


@pytest.mark.parametrize('name', ['spec-template.md', 'core/spec-template.md'])
def test_the_spec_sends_to_the_same_paragraph(name):
    note = _one_line(TEMPLATES / name).split('## Pre-mortem certification')[1][:1500]
    assert 'may name no other tool' in note
    assert '"Place:"' in note
    assert '`design-page.md`' in note


def test_the_definition_of_done_lets_the_local_folder_cite_itself_and_nothing_else():
    done = _one_line(TEMPLATES / 'definition-of-done.md')
    item = done.split('**tracked in version control**')[1].split('- [ ]')[0]
    assert '"Place:"' in item
    assert 'a tracked document names the folder only in the line that says where they stay' in item


def test_the_bindings_sheet_sends_to_the_rule_too():
    # It is what somebody fills in first, and its row has the folder of every other project.
    sheet = (TEMPLATES / 'method-bindings.md').read_text(encoding='utf-8')
    [row] = [line for line in sheet.splitlines() if line.startswith('| **Design page**')]
    assert 'may name no other tool' in row
    assert '"Place:"' in row


def test_the_skill_still_sends_whoever_writes_a_page_to_that_paragraph():
    assert 'its paragraph "Place:" gives' in _one_line(ROOT / 'skills/apply-method/SKILL.md')
