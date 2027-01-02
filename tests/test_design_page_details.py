"""Readings of a design page that its rules leave open, and the template it is filled from.

`tests/test_design_page.py` holds what the page check promises. This file holds the choices made
where the promise has two readings (`docs/cli-reference.md`, "The design page"), the packaged
`design-page.md`, and forms of a page that a person or an agent writes and a parser can misread.
"""

import re
from dataclasses import replace

import pytest

from keel import design_page
from tests.test_design_page import (
    ANSWER_ROWS,
    ANSWERED,
    ANSWERS_HEADER,
    ASKING,
    CHANGES_HEADER,
    DECISIONS_ITEM,
    OPTIONS_HEADER,
    OWNERS_HEADER,
    PARTS_HEADER,
    QUESTION_1,
    QUESTION_2,
    READING_HEADER,
    SETTLED,
    TEMPLATES,
    UNREAD,
    VALUES_ITEM,
    Desk,
    assert_a15,
    assert_fires,
    assert_passes,
    assert_refused,
    assert_warns_once,
    cell,
    check_ready,
    choosing,
    edited,
    every_table,
    keel,
    report,
    table,
    table_line,
    with_part,
    with_section,
    without,
)

DATE = '2026-03-02'


@pytest.fixture
def desk(tmp_path) -> Desk:
    folder = tmp_path / 'design'
    folder.mkdir()
    return Desk(folder)


def twice_read(desk: Desk, page=SETTLED) -> Desk:
    """The page, read twice, so that a change the hash covers is a warning and not P6."""
    return desk.write(page).read().read(0, 'second')


# --- the packaged template ----------------------------------------------------

TEMPLATE = (TEMPLATES / 'design-page.md').read_text(encoding='utf-8')
SHIPPED = re.findall(r'<[^<>]+>', re.sub(r'<!--.*?-->', '', TEMPLATE, flags=re.DOTALL))


def test_the_template_as_it_ships_does_not_pass():
    outcome = keel('check-design', TEMPLATES / 'design-page.md')
    assert outcome.code == 1, outcome.output
    assert 'P1' in outcome.ids


def test_the_check_reads_every_part_of_the_template():
    # The headers and labels of the check are the template's: nothing in it is missing to the hash.
    page = design_page.parse_page(TEMPLATE)
    assert set(design_page.HEADINGS) == set(page.sections)
    assert page.lacks == ()
    assert page.reading == () and page.answers == ()
    assert page.current == '<paths>'
    assert [row[0] for row in page.owners or ()] == list(design_page.KINDS)
    assert sorted(page.unfinished) == sorted(SHIPPED)


@pytest.mark.parametrize('placeholder', SHIPPED)
def test_each_placeholder_of_the_template_left_alone_fires_p1(desk, placeholder):
    page = replace(SETTLED, problem=f'{SETTLED.problem}\n\n{placeholder}')
    assert_fires(desk.write(page).read().check(), 'P1')
    # An editor that wraps the line does not hide it.
    wrapped = replace(page, problem=page.problem.replace(' ', '\n'))
    assert_fires(desk.write(wrapped).check(), 'P1')


def test_a_placeholder_inside_code_is_text(desk):
    page = replace(SETTLED, problem=f'{SETTLED.problem} Run `report <name>`.')
    assert_passes(desk.write(page).read().check(), 'no')


def test_the_placeholder_of_the_version_read_names_no_path(desk):
    assert_fires(desk.write(replace(SETTLED, current='<paths>')).read().check(), 'P1', 'P3')


# --- 1: everything that is missing is listed ----------------------------------


def test_open_questions_and_no_option_row_list_the_questions_and_then_option(desk):
    outcome = desk.write(ASKING).read().check()
    assert outcome.lines[-4:] == ['owner: yes', QUESTION_1, QUESTION_2, 'Option']


def test_a_question_asked_in_two_places_is_listed_once(desk):
    page = cell(ASKING, 'owners', 2, 1, QUESTION_1)
    outcome = desk.write(page).read().check()
    assert outcome.lines[-3:] == ['owner: yes', QUESTION_1, 'Option']


# --- 2 and 3: a row of "Reading" ----------------------------------------------


@pytest.mark.parametrize(
    ('value', 'passes'),
    [
        ('folded', True),
        ('`folded`', True),
        ('unfolded', False),
        ('refused', False),
        ('refused:', False),
        ('refused: —', False),
        ('refused: untrue', True),
    ],
)
def test_folded_needs_no_reason_and_refused_does(desk, value, passes):
    page = cell(SETTLED, 'reading', 1, 2, value)
    # Changed after the reading, as a finding that is folded asks for.
    outcome = desk.write(page).read().write(replace(page, steps='1. One command.')).check()
    if passes:
        assert_passes(outcome, 'no')
    else:
        assert_fires(outcome, 'P6')


@pytest.mark.parametrize('value', ['1', 'R1: the missing file', 'the first', 'R1.', 'R10'])
def test_the_finding_cell_holds_the_number_alone(desk, value):
    assert_fires(desk.write(cell(SETTLED, 'reading', 0, 1, value)).read().check(), 'P6')


def test_a_row_answers_its_finding_among_rows_that_answer_none(desk):
    # A row left open and written again below answers the finding. No reading has the number 7.
    rows = (('1', 'R1', ''), *SETTLED.reading, ('7', 'R1', ''))
    assert_passes(desk.write(replace(SETTLED, reading=rows)).read().check(), 'no', warns=True)


# --- 4, 5 and 6: the question columns -----------------------------------------


@pytest.mark.parametrize('value', ['none: not needed', 'none: a — b', 'None: no need'])
@pytest.mark.parametrize('row', range(4))
def test_a_reason_has_three_words_in_the_owners_table_too(desk, row, value):
    assert_fires(desk.write(cell(SETTLED, 'owners', row, 1, value)).read().check(), 'P4')


@pytest.mark.parametrize('value', ['', '—', '<!-- later -->'])
@pytest.mark.parametrize('column', range(4))
def test_an_empty_cell_in_any_column_of_what_changes_fires_p3(desk, column, value):
    assert_fires(desk.write(cell(SETTLED, 'changes', 1, column, value)).read().check(), 'P3')


@pytest.mark.parametrize(
    ('field', 'row', 'column', 'rule'), [('changes', 1, 3, 'P3'), ('owners', 0, 1, 'P4')]
)
def test_a_cell_that_begins_with_none_is_not_a_question(desk, field, row, column, rule):
    page = cell(SETTLED, field, row, column, 'none: who would ever ask?')
    assert_passes(desk.write(page).read().check(), 'no', warns=True)
    page = cell(SETTLED, field, row, column, 'none: really?')
    assert_fires(desk.write(page).check(), rule, 'P6')


def test_none_with_a_question_mark_is_still_refused_where_nothing_works_today(desk):
    page = cell(SETTLED, 'changes', 1, 2, 'no')
    page = cell(page, 'changes', 1, 3, 'none: who would ever ask?')
    assert_fires(desk.write(page).read().check(), 'P3')


@pytest.mark.parametrize('value', ['No-one knows', 'yesterday', 'nothing'])
def test_a_fixed_word_ends_where_the_word_ends(desk, value):
    assert_fires(desk.write(cell(SETTLED, 'changes', 1, 2, value)).read().check(), 'P3')


@pytest.mark.parametrize(('field', 'rule'), [('parts', 'P2'), ('changes', 'P3'), ('owners', 'P4')])
def test_a_pipe_that_adds_a_cell_fires_the_rule_of_the_table(desk, field, rule):
    rows = getattr(SETTLED, field)
    page = replace(SETTLED, **{field: ((*rows[0], rows[0][-1]), *rows[1:])})
    assert_fires(desk.write(page).read().check(), rule)


def test_a_row_with_every_cell_empty_is_a_row(desk):
    page = replace(SETTLED, changes=(*SETTLED.changes, ('', '', '', '')))
    assert_fires(desk.write(page).read().check(), 'P3')


@pytest.mark.parametrize('current', ['n/a', 'none, e.g. a new thing', 'https://example.org/a'])
def test_the_version_read_is_not_a_path_for_a_slash_or_a_stop_alone(desk, current):
    assert_fires(desk.write(replace(SETTLED, current=current)).read().check(), 'P3')


@pytest.mark.parametrize('current', ['\n\n- `src/read.py`\n- `src/build.py`', '`.gitignore`'])
def test_the_version_read_may_be_a_list(desk, current):
    assert_passes(desk.write(replace(SETTLED, current=current)).read().check(), 'no')


def test_the_sentence_of_no_change_stands_under_its_table(desk):
    page = replace(SETTLED, changes=(), current=f'{SETTLED.current}\n\nNothing in use changes.')
    assert_fires(desk.write(page).read().check(), 'P3')


def test_the_sentence_of_no_change_is_not_an_item_of_a_list(desk):
    page = replace(SETTLED, changes=(), under_changes='\n- Nothing in use changes.\n')
    assert_fires(desk.write(page).read().check(), 'P3')


# --- 7: an answer with no date, and the name of an option ---------------------


@pytest.mark.parametrize('answer', ['A checklist', 'Do as you think best'])
def test_an_option_answer_with_no_date_is_missing_and_is_not_judged(desk, answer):
    page = cell(choosing(answer), 'answers', 2, 2, '')
    assert_passes(desk.write(page).read().check(), 'yes', ['Option'])


def test_a_dash_is_not_an_answer(desk):
    rows = ((QUESTION_1, '—', '-'), *ANSWER_ROWS[1:])
    outcome = desk.write(replace(ANSWERED, answers=rows)).read().check()
    assert_passes(outcome, 'yes', [QUESTION_1])


def test_an_option_is_named_by_whole_words(desk):
    # With the options A and B, `Both` names neither.
    page = choosing('Both of them', recommended='B', other='A')
    outcome = desk.write(page).read().check()
    assert_fires(outcome, 'P5')
    assert 'name of no option' in outcome.prose


def test_an_answer_that_names_no_option_is_shown_the_names(desk):
    # The names as the page has them, in its order: without the mark, and a pipe with its `\\|`.
    page = choosing('A', recommended='A. One command: `a \\| b`', other='B. A checklist')
    (fault,) = desk.write(page).read().check().faults('P5')
    assert '"A. One command: a \\| b", "B. A checklist"' in fault
    assert '(recommended)' not in fault
    assert 'first cell' in fault and '"Options"' in fault
    assert 'ask the owner' not in fault
    # The first of them, copied from the message, is an answer.
    page = choosing('A. One command: a \\| b', 'A. One command: `a \\| b`', 'B. A checklist')
    assert_passes(desk.write(page).check(), 'answered')


def test_an_option_answer_on_a_page_with_no_option_says_that_there_is_none(desk):
    page = replace(SETTLED, options=(), answers=(('Option', 'One command', DATE),))
    faults = desk.write(page).read().check().faults('P5')
    assert [fault for fault in faults if 'name of no option' in fault and 'none' in fault], faults


# --- an answer whose question is not the page's -------------------------------

SHORTENED = 'May the old file go?'


def test_an_answer_to_a_question_in_other_words_warns_and_names_the_row(desk):
    outcome = desk.write(cell(ANSWERED, 'answers', 0, 0, SHORTENED)).read().check()
    assert_passes(outcome, 'yes', [QUESTION_1], warns=True)
    warning = assert_warns_once(outcome, '"Answers", row 1', 'no question of the page')
    assert 'word for word' in warning and '`Option`' in warning
    # Followed to the letter, it would turn an old answer into one to a question that changed.
    assert 'changed after the answer has to be asked again' in warning


def test_each_answer_that_answers_no_question_is_a_warning(desk):
    # Row 2 answers a question, and row 4 is the one of `Option`.
    rows = ((SHORTENED, 'Yes.', DATE), ANSWER_ROWS[1], ('', 'I do.', DATE), ANSWER_ROWS[2])
    outcome = desk.write(replace(ANSWERED, answers=rows)).read().check()
    assert_passes(outcome, 'yes', [QUESTION_1], warns=True)
    assert ['row 1' in line for line in outcome.reading_warnings] == [True, False]
    assert ['row 3' in line for line in outcome.reading_warnings] == [False, True]


@pytest.mark.parametrize('page', [ANSWERED, SETTLED], ids=['every-one-answered', 'no-question'])
def test_an_answer_to_an_earlier_question_is_a_record_when_nothing_is_owed(desk, page):
    rows = ((SHORTENED, 'Yes.', DATE), *page.answers)
    outcome = desk.write(replace(page, answers=rows)).read().check()
    assert_passes(outcome, 'answered' if page.answers else 'no')


@pytest.mark.parametrize('name', ['Options', 'Option chosen', 'Option:', 'The option', SHORTENED])
def test_a_row_that_matches_nothing_warns_while_option_is_owed(desk, name):
    outcome = desk.write(cell(ANSWERED, 'answers', 2, 0, name)).read().check()
    assert_passes(outcome, 'yes', ['Option'], warns=True)
    assert_warns_once(outcome, '"Answers", row 3', '`Option`')


@pytest.mark.parametrize('column', [1, 2], ids=['no-answer', 'no-date'])
def test_a_row_that_is_not_answered_is_not_held_to_the_questions(desk, column):
    page = cell(cell(ANSWERED, 'answers', 0, 0, SHORTENED), 'answers', 0, column, '')
    assert_passes(desk.write(page).read().check(), 'yes', [QUESTION_1])


def test_an_option_answer_that_names_none_is_p5s_and_does_not_warn_too(desk):
    page = replace(ASKING, answers=(('Option', 'The best', DATE),))
    outcome = desk.write(page).read().check()
    assert_fires(outcome, 'P5')
    assert not outcome.reading_warnings, outcome.output


def test_the_warning_about_an_answer_to_no_question_is_passed_on(desk):
    desk.write(cell(ANSWERED, 'answers', 0, 0, SHORTENED)).read()
    gate = check_ready(desk.folder, 'page.md')
    assert_a15(gate)
    assert_warns_once(gate.outcome, 'page.md', '"Answers", row 1')


# --- a header with emphasis ---------------------------------------------------


def dressed(header, form: str = '**{}**') -> str:
    return table_line(tuple(form.format(name) for name in header))


@every_table
@pytest.mark.parametrize('form', ['**{}**', '_{}_', '`{}`'])
def test_a_header_with_emphasis_is_the_same_header(desk, owned, form):
    header = table_line(owned.header)
    desk.write(edited(ANSWERED.text(), header, dressed(owned.header, form))).read()
    assert_passes(desk.check(), 'answered')
    # The hash is that of the page with the plain header.
    assert_passes(desk.write(ANSWERED).check(), 'answered')


@every_table
def test_a_table_under_the_wrong_heading_is_seen_with_its_header_in_bold(desk, owned):
    lost = table(owned.header, (owned.row,))
    lost = edited(lost, table_line(owned.header), dressed(owned.header))
    assert_one(desk.write(in_problem(lost)).read().check(), owned.rule, 'header of')
    if owned.field != 'options':
        assert_one(desk.write(in_options(lost)).check(), owned.rule, 'header of')


def test_a_header_in_bold_with_other_words_is_not_the_header(desk):
    other = dressed(('Outra', *PARTS_HEADER[1:]))
    text = edited(SETTLED.text(), table_line(PARTS_HEADER), other)
    assert_one(desk.write(SETTLED).read().write(text).check(), 'P2', 'no table has the header')


def test_dashes_in_bold_are_not_the_line_under_a_header(desk):
    plain = table(OPTIONS_HEADER, ())
    text = edited(SETTLED.text(), plain, plain.replace('---', '**---**'))
    assert_one(desk.write(SETTLED).read().write(text).check(), 'P5', 'no table has the header')


def test_the_mark_and_the_name_may_carry_emphasis(desk):
    page = choosing('One command, please', recommended='**One command**')
    assert_passes(desk.write(page).read().check(), 'answered')


def test_a_row_with_no_name_is_not_an_option(desk):
    page = replace(SETTLED, options=(SETTLED.options[0], ('', 'nothing', 'nothing')))
    assert_fires(desk.write(page).read().check(), 'P5')


def test_answers_under_another_header_are_not_read_in_silence(desk):
    page = replace(SETTLED, answers=(('Option', 'A checklist', DATE),))
    other = table_line(('Pergunta', *ANSWERS_HEADER[1:]))
    text = edited(page.text(), table_line(ANSWERS_HEADER), other)
    assert_fires(desk.write(text).read().check(), 'P5')


# --- what is compared, dated and asked ----------------------------------------


@pytest.mark.parametrize('form', ['**{}**', '_{}_', '`{}`'])
def test_the_four_kinds_are_compared_as_the_fixed_words_are(desk, form):
    owners = tuple((form.format(kind), said) for kind, said in SETTLED.owners)
    assert_passes(desk.write(replace(SETTLED, owners=owners)).read().check(), 'no')
    # The last one still owes its question when a part is a `no`.
    page = cell(replace(SETTLED, owners=owners), 'parts', 0, 5, 'no')
    assert_fires(desk.write(page).check(), 'P4', 'P6')


@pytest.mark.parametrize('date', ['<when he says it>', '&nbsp;'])
def test_a_date_with_no_text_is_not_written_and_gives_no_warning(desk, date):
    outcome = desk.write(cell(ANSWERED, 'answers', 0, 2, date)).read().check()
    assert_passes(outcome, 'yes', [QUESTION_1])


def test_a_mark_inside_a_tag_asks_nothing(desk):
    page = cell(SETTLED, 'changes', 1, 3, '<a href="notes?week=1">the old notes</a>')
    assert_fires(desk.write(page).read().check(), 'P3')


@pytest.mark.parametrize(
    ('address', 'asks'),
    [
        ('(see https://old.example/feed?)', True),
        ('"https://old.example/feed?".', True),
        ('(see https://old.example/feed?week=1)', False),
    ],
)
def test_a_mark_that_ends_an_address_may_have_a_bracket_or_a_stop_after_it(desk, address, asks):
    page = cell(SETTLED, 'changes', 1, 1, f'nothing {address}')
    assert_passes(desk.write(page).read().check(), 'no', warns=asks)


def test_a_row_that_asks_in_two_of_its_cells_is_one_warning(desk):
    page = cell(SETTLED, 'changes', 1, 1, 'nothing; is that fine?')
    page = cell(page, 'changes', 1, 3, 'none: who would ever ask?')
    (warning,) = desk.write(page).read().check().reading_warnings
    assert '"What changes or goes away", row 2' in warning


@pytest.mark.parametrize(
    ('after', 'asks'),
    [
        (', or is it another one?', True),
        (' and `report build?`', False),
        (', as in https://old.example/feed?week=1 now', False),
    ],
)
def test_the_version_read_is_text_of_its_section(desk, after, asks):
    page = replace(SETTLED, current=f'{SETTLED.current}{after}')
    outcome = desk.write(page).read().check()
    assert_passes(outcome, 'no', warns=asks)
    assert len(outcome.reading_warnings) == asks


def test_a_line_that_is_refused_as_a_row_does_not_warn_too(desk):
    page = replace(SETTLED, under_changes='\n| the feed | goes | is that fine? |\n')
    outcome = desk.write(page).read().check()
    assert_fires(outcome, 'P3')
    assert not outcome.reading_warnings, outcome.output


# --- 8: a section that holds only a comment -----------------------------------

EMPTY = '<!-- to be written -->\n'


@pytest.mark.parametrize(
    'heading',
    [
        'Problem',
        'How it works',
        'What changes or goes away',
        "What else is the owner's",
        'Options',
        'How we will know',
    ],
)
def test_a_section_that_holds_only_a_comment_is_empty(desk, heading):
    outcome = desk.write(SETTLED).read().write(with_section(SETTLED, heading, EMPTY)).check()
    assert_fires(outcome, 'P1')


def test_a_section_that_holds_only_code_has_text(desk):
    text = with_section(SETTLED, 'Problem', '```\nreport build\n## Options\n```\n')
    assert_passes(desk.write(text).read().check(), 'no')


def test_a_comment_mark_inside_code_opens_no_comment(desk):
    page = replace(SETTLED, problem='The mark `<!--` is printed.', known='And `-->` is not.')
    assert_passes(desk.write(page).read().check(), 'no')


def test_a_fence_inside_a_comment_opens_no_block(desk):
    page = replace(SETTLED, problem=f'{SETTLED.problem}\n\n<!--\n```\n-->')
    assert_passes(desk.write(page).read().check(), 'no')


# --- a line that a person takes for a row -------------------------------------

LOSS = '| CSV export | nothing | no | Do you accept losing the export? |'
CHANGES_TABLE = f'{table_line(CHANGES_HEADER)}\n{table_line(("---",) * 4)}\n{LOSS}'


def in_options(lines: str) -> str:
    """The good page with these lines at the end of "Options", after a blank line."""
    return edited(SETTLED.text(), '\n## How we will know\n', f'\n{lines}\n\n## How we will know\n')


def in_problem(lines: str) -> str:
    return edited(SETTLED.text(), '\n## How it works\n', f'\n{lines}\n\n## How it works\n')


def assert_one(outcome, rule: str, *words: str) -> None:
    assert_fires(outcome, rule)
    assert len(outcome.faults(rule)) == 1, outcome.output
    assert all(word in outcome.faults(rule)[0] for word in words), outcome.output


def test_lines_with_no_pipe_under_a_table_are_one_run_up_to_the_blank_line(desk):
    last = table_line(SETTLED.options[-1])
    text = edited(SETTLED.text(), last, f'{last}\nOne note.\nAnother.\na | b | c\n\nAnd text.')
    number = text.split('\n').index('One note.') + 1
    assert_one(desk.write(text).read().check(), 'P5', f'line {number}', 'blank line')


def test_the_header_of_another_section_with_no_dashes_is_no_table(desk):
    header = table_line(CHANGES_HEADER)
    assert_passes(desk.write(in_problem(header)).read().check(), 'no')
    assert_one(desk.write(in_options(header)).check(), 'P5')


def test_a_table_of_another_section_is_seen_with_no_pipe_at_its_start(desk):
    shown = '\n'.join(line[2:-2] for line in CHANGES_TABLE.splitlines())
    assert_one(desk.write(in_problem(shown)).read().check(), 'P3')


def test_a_table_of_another_section_glued_to_a_table_of_values_is_seen(desk):
    values = f'below\n\n| Value | Default |\n|---|---|\n| limit | thirty |\n{CHANGES_TABLE}'
    assert_one(desk.write(replace(SETTLED, values=values)).read().check(), 'P3')


@pytest.mark.parametrize(
    'hidden',
    [
        pytest.param(f'<!-->\n\n{LOSS}\n\n-->', id='empty-comment'),
        pytest.param(f'A note <!-- and\n\n{LOSS}\n\n-->', id='inside-a-paragraph'),
        pytest.param(f'- a tick ` here\n- {LOSS[2:-2]} ` there', id='one-tick-in-each-item'),
        pytest.param(f'### A tick `\n{LOSS} `', id='a-tick-in-a-heading'),
    ],
)
def test_what_only_looks_like_a_comment_or_code_hides_no_line(desk, hidden):
    assert_one(desk.write(in_options(hidden)).read().check(), 'P5')


def test_a_comment_opened_in_a_cell_does_not_hide_the_next_row(desk):
    rows = ((*SETTLED.changes[0][:3], 'none: the old name is a link <!--'), ('x', 'y', 'no', '-->'))
    shown = replace(SETTLED, changes=(rows[0], SETTLED.changes[1], rows[1]))
    assert 'P3' in desk.write(shown).check().ids


def test_a_comment_inside_a_paragraph_may_go_on_to_its_next_line(desk):
    assert_passes(
        desk.write(in_options('A note <!-- a | b,\nc | d --> here.')).read().check(), 'no'
    )


@pytest.mark.parametrize(
    'step',
    [
        pytest.param(
            '-      x\n\n         ```\n         a | b\n         ```', id='far-from-its-mark'
        ),
        pytest.param(
            '- x\n\n      code\ny\n\n    ```\n    a | b\n    ```', id='below-indented-code'
        ),
    ],
)
def test_a_fence_deeper_than_its_item_surely_goes_hides_nothing(desk, step):
    page = replace(SETTLED, steps=f'{SETTLED.steps}\n\n{step}')
    assert_fires(desk.write(page).read().check(), 'P2')


def test_the_number_of_a_line_counts_the_lines_of_code(desk):
    text = in_options(f'```\na | b\n```\n\n{LOSS}')
    number = text.split('\n').index(LOSS) + 1
    assert_one(desk.write(text).read().check(), 'P5', f'line {number}')


# --- 9: what is missing is one violation --------------------------------------


@pytest.mark.parametrize(
    'heading',
    [
        'Problem',
        'How it works',
        'What changes or goes away',
        "What else is the owner's",
        'Options',
        'How we will know',
        'Reading',
        'Answers',
    ],
)
def test_a_missing_heading_fires_p1_alone(desk, heading):
    outcome = desk.write(SETTLED).read().write(with_section(SETTLED, heading, None)).check()
    assert_fires(outcome, 'P1')
    assert len([line for line in outcome.lines if line.startswith('P')]) == 1, outcome.output


@pytest.mark.parametrize(
    ('header', 'rule'),
    [
        (PARTS_HEADER, 'P2'),
        (CHANGES_HEADER, 'P3'),
        (OWNERS_HEADER, 'P4'),
        (OPTIONS_HEADER, 'P5'),
        (READING_HEADER, 'P6'),
    ],
)
def test_a_table_with_another_header_fires_its_own_rule_alone(desk, header, rule):
    other = table_line(('Outra', *header[1:]))
    text = edited(SETTLED.text(), table_line(header), other)
    outcome = desk.write(SETTLED).read().write(text).check()
    assert_fires(outcome, rule)
    assert len([line for line in outcome.lines if line.startswith('P')]) == 1, outcome.output


@pytest.mark.parametrize('readings', [1, 2])
@pytest.mark.parametrize(
    ('gone', 'name'),
    [
        (VALUES_ITEM, 'Values shipped'),
        (DECISIONS_ITEM, 'Earlier decisions on where these parts live'),
    ],
)
def test_a_missing_list_fires_p6_and_is_named(desk, gone, name, readings):
    desk.write(SETTLED).read()
    if readings == 2:
        desk.read(0, 'second')
    assert_passes(desk.check(), 'no')
    outcome = desk.write(edited(SETTLED.text(), gone, '')).check()
    assert_fires(outcome, 'P6')
    assert [line for line in outcome.lines if name in line], outcome.output
    assert len([line for line in outcome.lines if line.startswith('P')]) == 1, outcome.output


LISTS = pytest.mark.parametrize(
    ('item', 'name', 'other'),
    [
        (VALUES_ITEM, 'Values shipped', 'Earlier decisions'),
        (DECISIONS_ITEM, 'Earlier decisions on where these parts live', 'Values shipped'),
    ],
    ids=['values', 'decisions'],
)


@LISTS
@pytest.mark.parametrize('form', ['nothing', 'heading', 'label-alone'])
def test_the_messages_on_a_missing_list_give_the_form_of_its_label(desk, item, name, other, form):
    label = f'- **{name}:**'
    assert TEMPLATE.count(f'\n{label} <') == 1
    _, _, text = item.partition(':** ')
    written = {
        'nothing': '',
        'heading': f'\n### {name}\n\n{text}\n',
        'label-alone': f'{label}\n',
    }[form]
    page = edited(SETTLED.text(), item, written)
    outcome = desk.write(SETTLED).read().write(page).check()
    assert_one(outcome, 'P6', f'`{label} ...`')
    assert other not in outcome.faults('P6')[0]
    assert_refused(desk, report(0, 'second'))
    refused = desk.save(report(0, 'second')).prose
    assert f'`{label} ...`' in refused and other not in refused


# --- 10: a page that a spec names and that cannot be read ---------------------


@pytest.mark.parametrize('kind', ['missing', 'folder', 'not-utf-8'])
def test_a_named_page_that_cannot_be_read_is_an_a15_that_says_so(desk, kind):
    if kind == 'folder':
        desk.page.mkdir()
    elif kind == 'not-utf-8':
        desk.write(SETTLED.text().replace('Weekly', 'Relatório').encode('latin-1'))
    gate = check_ready(desk.folder, 'page.md')
    assert_a15(gate)
    assert 'page.md' in gate.outcome.prose
    assert 'cannot be read' in gate.outcome.prose


@pytest.mark.parametrize('value', ['page.md, approved', 'page.md.', 'page.md; final', '`page.md`:'])
def test_the_path_may_be_followed_by_a_mark(desk, value):
    desk.write(SETTLED)
    assert_a15(check_ready(desk.folder, value), 'P6')


def test_a_path_that_the_system_refuses_is_a_page_that_cannot_be_read(desk):
    gate = check_ready(desk.folder, 'pa\0ge.md')
    assert_a15(gate)
    assert 'cannot be read' in gate.outcome.prose


def test_a_page_that_cannot_be_read_says_how_to_turn_the_check_off(desk):
    outcome = check_ready(desk.folder, 'page.md').outcome
    assert 'Design:' in outcome.prose and '`none`' in outcome.prose


def test_a_page_that_only_waits_for_the_owner_does_not_offer_none(desk):
    gate = check_ready(desk.write(ASKING).read().folder, 'page.md')
    assert_a15(gate)
    assert 'waits for the owner' in gate.outcome.prose
    assert 'none' not in gate.outcome.prose


def test_the_menu_of_the_spec_template_is_a3s_alone(desk):
    (field,) = re.findall(
        r'\*\*Design:\*\* (.*)', (TEMPLATES / 'spec-template.md').read_text('utf-8')
    )
    assert '.md' in field
    assert 'A15' not in check_ready(desk.folder, field).fired


def test_an_address_after_the_first_word_is_a_warning(desk):
    gate = check_ready(desk.folder, 'see https://example.org/x.md')
    assert (gate.outcome.code, gate.fired, gate.candidates) == (0, {'A15'}, 1), gate.outcome.output


# --- the saved readings -------------------------------------------------------


@pytest.mark.parametrize('damage', ['folder', 'no-header', 'not-utf-8'])
def test_a_saved_reading_that_is_damaged_fires_p6(desk, damage):
    saved = twice_read(desk).folder / 'page.reading-r2.md'
    if damage == 'folder':
        saved.unlink()
        saved.mkdir()
    elif damage == 'no-header':
        saved.write_text(report(0, 'second'), encoding='utf-8')
    else:
        saved.write_bytes(saved.read_bytes() + b'\xe7')
    outcome = desk.check()
    assert_fires(outcome, 'P6')
    assert 'page.reading-r2.md' in outcome.output


def test_a_file_with_a_date_for_its_number_is_no_reading(desk):
    desk.write(UNREAD).read(0)
    (desk.folder / 'page.reading-r20261228.md').write_text('notes', encoding='utf-8')
    assert_passes(desk.check(), 'no')
    assert desk.read(0, 'second').saved('page.reading-r2.md')


def test_the_readings_that_are_gone_between_two_are_one_warning(desk):
    desk.write(replace(SETTLED, reading=(('5', 'R1', 'folded'),))).read(0)
    saved = desk.read(0, 'second').folder / 'page.reading-r2.md'
    saved.rename(desk.folder / 'page.reading-r999.md')
    (warning,) = desk.check().reading_warnings
    assert 'readings 2 to 998 have no file' in warning


def test_a_checkout_with_crlf_keeps_the_reading(desk):
    saved = desk.write(SETTLED).read().folder / 'page.reading.md'
    saved.write_bytes(saved.read_bytes().replace(b'\n', b'\r\n'))
    assert_passes(desk.check(), 'no')
    assert_refused(desk, report())


def test_the_same_clean_report_is_a_reading_of_a_page_that_changed(desk):
    desk.write(replace(UNREAD, changes=ASKING.changes)).read(0)
    assert_refused(desk, report(0))
    # A part changed, and then only an answer: each time one of the two hashes is another.
    changed = with_part(replace(UNREAD, changes=ASKING.changes), 'Collector')
    desk.write(changed).read(0)
    assert_refused(desk, report(0))
    desk.write(replace(changed, answers=ANSWER_ROWS[:1])).read(0)
    assert_refused(desk, report(0))
    assert desk.header('Parts-hash', 'page.reading-r2.md') == desk.header(
        'Parts-hash', 'page.reading-r3.md'
    )
    # Back to what the first one read, which is not what the latest did.
    desk.write(replace(UNREAD, changes=ASKING.changes)).read(0)
    assert desk.saved('page.reading-r4.md') == desk.saved()
    assert_refused(desk, report(0))


def test_the_words_of_any_clean_reading_are_refused_while_the_page_is_as_it_was(desk):
    desk.write(UNREAD).read(0).read(0, 'second')
    assert_refused(desk, report(0))


def test_a_report_with_findings_is_never_a_second_reading(desk):
    desk.write(SETTLED).read().read(0, 'second')
    assert_refused(desk.write(with_part(SETTLED, 'Collector')), report())
    desk.read(0, 'third')
    assert_refused(desk.write(SETTLED), report())


def test_a_clean_reading_with_the_words_of_an_earlier_one_warns_and_names_both(desk):
    desk.write(UNREAD).read(0).read(0, 'second')
    assert_passes(desk.check(), 'no')
    desk.write(with_part(UNREAD, 'Collector')).read(0)
    outcome = desk.check()
    assert_passes(outcome, 'no', warns=True)
    assert_warns_once(outcome, 'reading 3 has the words of reading 1', 'another reader')
    gate = check_ready(desk.folder, 'page.md')
    assert (gate.outcome.code, gate.fired) == (0, {'A15'}), gate.outcome.output
    assert_warns_once(gate.outcome, 'page.md', 'reading 3 has the words of reading 1')


def test_two_saved_readings_that_cannot_be_read_have_no_words_in_common(desk):
    desk.write(UNREAD).read(0).read(0, 'second')
    for name in ('page.reading.md', 'page.reading-r2.md'):
        (desk.folder / name).write_bytes(b'\xe7')
    outcome = desk.check()
    assert_fires(outcome, 'P6')
    assert not outcome.reading_warnings, outcome.output


def test_a_change_that_the_hashes_do_not_cover_leaves_the_same_report_refused(desk):
    desk.write(UNREAD).read(0)
    noted = replace(UNREAD, known=f'{UNREAD.known}\n\n<!-- a note -->')
    assert_refused(desk.write(noted), report(0))


def test_a_saved_reading_without_its_hashes_still_refuses_its_text(desk):
    desk.write(UNREAD).read(0)
    (desk.folder / 'page.reading.md').write_text(report(0), encoding='utf-8')
    assert_refused(desk, report(0))
    assert_refused(desk.write(with_part(UNREAD, 'Collector')), report(0))


@pytest.mark.parametrize('stem', ['page [draft]', 'page.v2', 'Relatório'])
def test_the_readings_are_found_whatever_the_name_of_the_page(tmp_path, stem):
    (tmp_path / 'design').mkdir()
    assert_passes(Desk(tmp_path / 'design', stem).write(SETTLED).read().check(), 'no')


def test_two_findings_with_one_number_are_refused(desk):
    # One row of "Reading" would answer both.
    assert_refused(desk.write(SETTLED), report().replace('\nR2. ', '\nR1. '))


def test_a_transcript_without_a_report_is_refused(desk):
    desk.write(UNREAD)
    transcript = desk.folder.parent / 'agent.jsonl'
    transcript.write_text('{"type": "user"}\n', encoding='utf-8')
    outcome = keel('save-reading', desk.page, transcript)
    assert outcome.code == 1, outcome.output
    assert 'pre-mortem' not in outcome.output
    assert set(desk.files()) == {'page.md'}


def test_a_report_that_is_not_utf_8_cannot_be_read(desk):
    desk.write(UNREAD)
    source = desk.folder.parent / 'report.txt'
    source.write_bytes(report(1, 'ação').encode('latin-1'))
    outcome = keel('save-reading', desk.page, source)
    assert outcome.code == 2, outcome.output
    assert set(desk.files()) == {'page.md'}


# --- what the hash covers -----------------------------------------------------


def test_a_value_listed_in_an_item_of_its_own_is_covered(desk):
    # The label alone on its line, and the values as items beside it.
    listed = replace(SETTLED, values='\n- the folder `pages/`\n- the file name')
    twice_read(desk, listed)
    assert_passes(desk.check(), 'no')
    changed = replace(listed, values='\n- the folder `pages/`\n- another file name')
    assert_passes(desk.write(changed).check(), 'no', warns=True)


def test_a_paragraph_under_the_lists_is_covered(desk):
    listed = replace(SETTLED, decisions=f'{SETTLED.decisions}\n\nA note.')
    twice_read(desk, listed)
    changed = replace(SETTLED, decisions=f'{SETTLED.decisions}\n\nAnother note.')
    assert_passes(desk.write(changed).check(), 'no', warns=True)


def test_a_second_table_of_parts_is_read_and_covered(desk):
    more = table_line(PARTS_HEADER) + '\n' + table_line(('---',) * 6) + '\n'
    row = ('Sender', 'mails it', '`src/send.py`', 'the report', 'the builder', 'yes')
    page = replace(SETTLED, decisions=f'{SETTLED.decisions}\n\n{more}{table_line(row)}')
    twice_read(desk, page)
    maybe = page.text().replace(table_line(row), table_line((*row[:5], 'maybe')))
    assert_fires(desk.write(maybe).check(), 'P2')


def test_a_second_table_of_parts_ends_the_list(desk):
    parts = '\n'.join(map(table_line, (PARTS_HEADER, ('---',) * 6, SETTLED.parts[0])))
    page = replace(SETTLED, decisions=f'{SETTLED.decisions}\n\n{parts}\n\nA note.')
    twice_read(desk, page)
    changed = replace(page, decisions=page.decisions.replace('A note.', 'Another note.'))
    assert_passes(desk.write(changed).check(), 'no')


def test_the_order_of_the_answers_does_not_close_the_way_out(desk):
    twice_read(desk, ANSWERED)
    page = replace(with_part(ANSWERED, 'Collector'), answers=tuple(reversed(ANSWER_ROWS)))
    assert_passes(desk.write(page).check(), 'answered', warns=True)


def test_an_option_added_for_the_owners_choice_closes_the_way_out(desk):
    # The answer named no option when the page was last read, so it did not count yet.
    twice_read(desk, choosing('A small script'))
    assert_fires(desk.check(), 'P5')
    page = choosing('A small script', recommended='A small script')
    assert_fires(desk.write(page).check(), 'P6')


def test_a_row_answered_twice_is_answered(desk):
    rows = ((QUESTION_1, '', ''), *ANSWER_ROWS)
    assert_passes(desk.write(replace(ANSWERED, answers=rows)).read().check(), 'answered')
    kept = without(ANSWER_ROWS, 0)
    assert_passes(desk.write(replace(ANSWERED, answers=kept)).check(), 'yes', [QUESTION_1])
