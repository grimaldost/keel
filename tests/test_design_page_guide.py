"""What the design page's guide tells an author, beyond what `test_design_reader` holds."""

import re

import pytest

from tests.test_design_reader import guide


@pytest.mark.parametrize(
    'label',
    [
        'Current version read:',
        '**Values shipped:**',
        '**Earlier decisions on where these parts live:**',
    ],
)
def test_the_guide_keeps_the_label_in_english(label):
    stays = guide().partition('stay in English')[2]
    assert f'`{label}`' in stays, f'the guide does not keep {label!r} in English'


def test_the_guide_says_the_finding_cell_holds_the_number_alone():
    assert '"Finding" holds the finding\'s number alone (`R1`)' in guide()


def test_the_guide_says_how_long_the_reason_after_none_is():
    assert 'a reason of three words or more' in guide()


@pytest.mark.parametrize(
    'clause',
    [
        'the folder that the row **Design page** of the method bindings names',
        'With no such row, or no bindings, where the project keeps its specs, else `docs/design/`',
        "Outside a repository, the session's working folder",
        'In a public repository, tell the owner before committing a page',
    ],
)
def test_the_guide_says_where_a_page_goes(clause):
    assert clause in guide().partition('Place: ')[2]


def test_the_guide_says_where_the_question_of_a_no_goes_in_the_changes_table():
    assert 'in the changes table in its own row' in guide()


def paragraph(label: str) -> str:
    """The guide from the paragraph that begins with `label` to the next paragraph's label."""
    text = guide().partition(f'{label}: ')[2]
    return re.split(r' (?:Cells|Options|Reading|Answers): ', text)[0]


@pytest.mark.parametrize(
    ('label', 'clause'),
    [
        ('Cells', 'a pipe inside a cell is written `\\|`, in code too'),
        ('Cells', '`not published` is the answer in a project that publishes nothing'),
        ('Cells', 'a part that stays out of what is published is a `no`'),
        ('Answers', 'When an answer is a no, change the page to match it'),
    ],
)
def test_the_guide_says_it_where_the_cell_is_filled(label, clause):
    assert clause in paragraph(label)
