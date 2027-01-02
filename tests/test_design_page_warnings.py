"""What a bad design page got past `keel check-design`, and the good pages beside each form.

Each bad page here passed in silence, or was refused with the wrong words, and now gives a warning,
a line of information or a better message. No exit code changes for it: a page that passed passes.
"""

import re
from dataclasses import replace

import pytest

from tests.test_design_page import (
    ANSWER_ROWS,
    ANSWERED,
    ANSWERS_HEADER,
    ASKING,
    CHANGES_HEADER,
    NOTHING_CHANGES,
    OPTIONS_HEADER,
    OWNERS_HEADER,
    PARTS_HEADER,
    QUESTION_1,
    QUESTION_2,
    READING_HEADER,
    ROOT,
    SETTLED,
    SPEC,
    UNREAD,
    Desk,
    Gate,
    Outcome,
    Page,
    Row,
    Rows,
    assert_fires,
    assert_passes,
    assert_refused,
    assert_says,
    assert_warns_once,
    cell,
    check_ready,
    edited,
    reference,
    report,
    run_gate,
    table_line,
    with_part,
    with_section,
)

DATE = '2026-03-02'


@pytest.fixture
def desk(tmp_path) -> Desk:
    folder = tmp_path / 'design'
    folder.mkdir()
    return Desk(folder)


def line_of(text: str, start: str) -> int:
    """The number, in the file, of the one line that begins so."""
    (number,) = [n for n, line in enumerate(text.split('\n'), 1) if line.startswith(start)]
    return number


def settled_with(rows: Rows) -> Page:
    """The good page with these rows in "Reading"."""
    return replace(SETTLED, reading=rows)


def assert_clean(outcome: Outcome, owner: str = 'no') -> None:
    """A page that passes with no warning and no line of information."""
    assert_passes(outcome, owner)
    assert not notes(outcome), outcome.output


def notes(outcome: Outcome) -> list[str]:
    return [line for line in outcome.lines if line.startswith('note: ')]


def answers(outcome: Outcome) -> list[str]:
    return [line for line in outcome.lines if line.startswith('answer: ')]


# --- the record says what did not happen: a finding folded on a page that is the same ----------

NOT_FOLDED = (('1', 'R1', 'folded into the parts table'), ('1', 'R2', 'refused: the team has it'))


def test_a_finding_folded_on_the_page_its_reader_read_warns(desk):
    outcome = desk.write(settled_with(NOT_FOLDED)).read().check()
    assert_passes(outcome, 'no', warns=True)
    warning = assert_warns_once(outcome, '"Reading"', 'reading 1', 'R1', '`folded`', '`refused:`')
    assert 'R2' not in warning
    assert_says(warning, '"What was done"', 'file')


@pytest.mark.parametrize(
    'page',
    [
        pytest.param(replace(settled_with(NOT_FOLDED), problem='The team copies it.'), id='text'),
        pytest.param(cell(settled_with(NOT_FOLDED), 'options', 1, 2, 'an hour'), id='option'),
    ],
)
def test_a_finding_folded_in_the_text_gives_the_note_and_no_warning(desk, page):
    outcome = desk.write(settled_with(NOT_FOLDED)).read().write(page).check()
    assert_passes(outcome, 'no')
    assert len(notes(outcome)) == 1


@pytest.mark.parametrize(
    'text',
    [
        pytest.param(f'{settled_with(NOT_FOLDED).text()}\n<!-- a note -->\n', id='a-comment'),
        pytest.param(
            edited(settled_with(NOT_FOLDED).text(), '\n## Options\n', '\n\n\n## Options\n'),
            id='blank-lines',
        ),
        pytest.param(
            edited(settled_with(NOT_FOLDED).text(), 'copied by hand, and', 'copied by\nhand,  and'),
            id='another-break-of-the-line',
        ),
        pytest.param(
            replace(settled_with(NOT_FOLDED), answers=(('Option', 'One command', DATE),)).text(),
            id='an-answer',
        ),
    ],
)
def test_what_is_no_text_of_the_design_does_not_silence_the_warning(desk, text):
    outcome = desk.write(settled_with(NOT_FOLDED)).read().write(text).check()
    assert_warns_once(outcome, '`folded`')
    assert not notes(outcome), outcome.output


def test_a_change_made_in_another_file_is_named_and_gives_no_warning(desk):
    rows = (('1', 'R1', 'folded, in `docs/spec.md`'), ('1', 'R2', 'folded: src/read.py.'))
    assert_clean(desk.write(settled_with(rows)).read().check())


def test_each_folded_row_is_judged_by_itself(desk):
    rows = (('1', 'R1', 'folded in src/read.py'), ('1', 'R2', 'folded: the number is there'))
    warning = assert_warns_once(desk.write(settled_with(rows)).read().check(), 'R2', '`folded`')
    assert 'R1' not in warning


@pytest.mark.parametrize(
    ('done', 'names'),
    [
        ('folded: the clerk and/or the boss', False),
        ('folded: entrada/saída claras', False),
        ('folded: 24/7', False),
        ('folded, e.g. the steps', False),
        ('folded since 0.30.0', False),
        ('folded, as https://example.org/rules.html says', False),
        ('folded in `docs/rules`', True),
        ('folded in `read.py`', True),
        ('folded in docs/my_rules.md:12-20', True),
        ('folded in rules.md#steps', True),
        (r'folded in src\read.py', True),
    ],
)
def test_a_row_names_a_file_by_its_extension_or_in_code(desk, done, names):
    rows = (('1', 'R1', done), ('1', 'R2', 'refused: the team has it'))
    outcome = desk.write(settled_with(rows)).read().check()
    if names:
        assert_clean(outcome)
    else:
        assert_warns_once(outcome, 'R1', '`folded`')


def test_a_path_in_the_row_of_a_refused_finding_does_not_silence_it(desk):
    rows = (('1', 'R1', 'folded'), ('1', 'R2', 'refused: `docs/spec.md` has it'))
    assert_warns_once(desk.write(settled_with(rows)).read().check(), 'R1', '`folded`')


def test_only_the_latest_reading_is_held_to_what_it_folded(desk):
    desk.write(settled_with(NOT_FOLDED)).read().read(0, 'second')
    assert_clean(desk.check())
    rows = (*NOT_FOLDED, ('3', 'R1', 'folded into the steps'))
    outcome = desk.read(1, 'third').write(settled_with(rows)).check()
    warning = assert_warns_once(outcome, 'reading 3', 'R1')
    assert 'reading 1' not in warning


# --- a change after the reading, outside what the parts hash covers ---------------------------

NOTE = (
    'note: reading {} saw another text of this page, with the same parts, changes, questions and '
    'recommended option; no other reading is needed.'
)


@pytest.mark.parametrize(
    'page',
    [
        pytest.param(replace(ANSWERED, steps='1. The team runs one command.'), id='steps'),
        pytest.param(replace(ANSWERED, known='Ten reports, one wrong.'), id='measure'),
        pytest.param(cell(ANSWERED, 'options', 1, 2, 'nothing'), id='loss-of-an-option'),
    ],
)
def test_a_change_to_the_steps_the_measure_or_an_option_is_noted(desk, page):
    desk.write(ANSWERED).read()
    assert_clean(desk.check(), 'answered')
    outcome = desk.write(page).check()
    assert_passes(outcome, 'answered')
    assert notes(outcome) == [NOTE.format(1)]
    lines = outcome.lines
    assert lines.index(NOTE.format(1)) < lines.index(answers(outcome)[0])
    # The latest reading is the one that is named, and a reading of the page as it is ends the note.
    assert_clean(desk.read(0, 'second').check(), 'answered')
    assert notes(desk.write(ANSWERED).check()) == [NOTE.format(2)]


def test_the_note_is_not_passed_on_to_a_spec(desk):
    desk.write(SETTLED).read().write(replace(SETTLED, known='Ten reports, one wrong.'))
    assert notes(desk.check())
    gate = check_ready(desk.folder, 'page.md')
    assert (gate.outcome.code, gate.fired) == (0, set()), gate.outcome.output
    assert 'note:' not in gate.outcome.output


def test_a_change_that_asks_for_a_reading_is_not_noted_too(desk):
    desk.write(SETTLED).read().read(0, 'second').write(with_part(SETTLED, 'Collector'))
    outcome = desk.check()
    assert_passes(outcome, 'no', warns=True)
    assert not notes(outcome), outcome.output


# --- the third line of a saved reading --------------------------------------------------------


def test_a_reading_is_saved_with_the_hash_of_the_page_on_its_third_line(desk):
    text = report()
    desk.write(SETTLED).read()
    first, second, third, blank, rest = desk.saved().split('\n', 4)
    assert first.startswith('Parts-hash: ') and second.startswith('Answers: ')
    assert re.fullmatch('Page-hash: [0-9a-f]{64}', third)
    assert (blank, rest) == ('', text)


def test_a_reading_saved_without_that_line_gives_neither_the_warning_nor_the_note(desk):
    desk.write(settled_with(NOT_FOLDED)).read()
    saved = desk.folder / 'page.reading.md'
    saved.write_text(re.sub('Page-hash: .*\n', '', desk.saved()), encoding='utf-8')
    assert 'Page-hash' not in desk.saved()
    assert_clean(desk.check())
    assert_clean(desk.write(replace(settled_with(NOT_FOLDED), known='One wrong.')).check())
    # And its text is refused as before, whatever changed outside the two hashes it has.
    assert_refused(desk, report())


def test_the_same_words_are_a_reading_of_a_page_whose_steps_changed(desk):
    desk.write(UNREAD).read(0)
    assert_refused(desk, report(0))
    desk.write(replace(UNREAD, steps='1. The team runs one command.')).read(0)
    assert_refused(desk, report(0))
    assert set(desk.files()) == {'page.md', 'page.reading.md', 'page.reading-r2.md'}


@pytest.mark.parametrize('dashes', ['|---|---|---|', '|:---|:---:|---:|', '| ----- | - | --- |'])
def test_the_form_of_a_line_of_dashes_is_no_change_of_the_text(desk, dashes):
    desk.write(UNREAD).read(0)
    words = desk.check().words
    old = f'{table_line(OPTIONS_HEADER)}\n'
    text = edited(UNREAD.text(), f'{old}{table_line(("---",) * 3)}\n', f'{old}{dashes}\n')
    assert_refused(desk.write(text), report(0))
    outcome = desk.check()
    assert_clean(outcome)
    assert outcome.words == words - (0 if dashes.startswith('| ') else 6)


def test_another_count_of_dashes_is_a_change_of_the_text(desk):
    text = f'{UNREAD.problem}\n\n| a |\n|---|\n'
    desk.write(replace(UNREAD, problem=text)).read(0)
    desk.write(replace(UNREAD, problem=text.replace('|---|', '|---|---|')))
    assert len(notes(desk.check())) == 1


@pytest.mark.parametrize(
    'damage', [lambda found: found[:-2], str.upper, lambda found: ''], ids=['cut', 'case', 'empty']
)
def test_a_damaged_third_line_warns_and_the_reading_counts(desk, damage):
    desk.write(settled_with(NOT_FOLDED)).read()
    saved = desk.folder / 'page.reading.md'
    written = re.sub('(?<=Page-hash: ).*', lambda found: damage(found[0]), desk.saved())
    saved.write_text(written, encoding='utf-8')
    outcome = desk.check()
    assert_passes(outcome, 'no', warns=True)
    assert_warns_once(outcome, '`page.reading.md`', '`Page-hash:`', 'restore')
    # The line is no part of the report, so a second copy is still refused.
    assert_refused(desk, report())
    gate = check_ready(desk.folder, 'page.md')
    assert_only_a15_warns(gate, '`Page-hash:`')


def test_a_report_that_speaks_of_the_third_line_is_not_a_damaged_reading(desk):
    desk.write(UNREAD).save(f'Page-hash: none\n{report(0)}')
    saved = desk.folder / 'page.reading.md'
    saved.write_text(re.sub('Page-hash: [0-9a-f]{64}\n', '', desk.saved()), encoding='utf-8')
    assert_clean(desk.check())


# --- the record says what did not happen: the answers ------------------------------------------


def answer_line(row: Row) -> str:
    return f'answer: {row[0]} -> {row[1]} ({row[2]})'


def test_the_answers_are_shown_in_order_before_the_last_lines(desk):
    refused = cell(ANSWERED, 'answers', 0, 1, 'No, wait for the new one.')
    outcome = desk.write(refused).read().check()
    assert_clean(outcome, 'answered')
    shown = [answer_line(row) for row in refused.answers]
    assert outcome.lines[-4:] == [*shown, 'owner: answered']


def test_an_option_named_to_be_refused_is_shown(desk):
    page = cell(ANSWERED, 'answers', 2, 1, 'One command: no, not this one')
    outcome = desk.write(page).read().check()
    assert_clean(outcome, 'answered')
    assert outcome.lines[-2] == f'answer: Option -> One command: no, not this one ({DATE})'


def test_two_questions_in_one_cell_are_shown_with_their_one_answer(desk):
    both = f'{QUESTION_1} {QUESTION_2}'
    page = cell(cell(ANSWERED, 'changes', 0, 3, both), 'answers', 0, 0, both)
    outcome = desk.write(page).read().check()
    assert_clean(outcome, 'answered')
    assert f'answer: {both} -> {ANSWER_ROWS[0][1]} ({DATE})' in outcome.lines


def test_the_answers_are_shown_whoever_decides(desk):
    veto = replace(SETTLED, answers=(('Option', 'One command', DATE),))
    outcome = desk.write(veto).read().check()
    assert_clean(outcome)
    assert outcome.lines[-2:] == [answer_line(veto.answers[0]), 'owner: no']
    part = replace(ASKING, answers=(ANSWER_ROWS[0], (QUESTION_2, '', '')))
    outcome = desk.write(part).read(0, 'second').check()
    assert outcome.lines[-4:] == [answer_line(ANSWER_ROWS[0]), 'owner: yes', QUESTION_2, 'Option']


def test_a_page_that_fails_shows_no_answer(desk):
    outcome = desk.write(cell(ANSWERED, 'parts', 0, 5, 'maybe')).read().check()
    assert_fires(outcome, 'P2')
    assert not answers(outcome)


@pytest.mark.parametrize(
    ('row', 'words'),
    [
        pytest.param((QUESTION_1, 'No, wait.', '2026-03-04'), ('rows 1 and 4',), id='question'),
        pytest.param(
            ('**Option**', 'One command', '2026-03-04'), ('rows 3 and 4', '`Option`'), id='option'
        ),
    ],
)
def test_two_answers_to_one_question_warn(desk, row, words):
    page = replace(ANSWERED, answers=(*ANSWER_ROWS, row))
    outcome = desk.write(page).read().check()
    assert_passes(outcome, 'answered', warns=True)
    assert_warns_once(outcome, '"Answers"', *words)


def test_the_message_on_two_answers_says_what_taking_one_out_does(desk):
    second = (QUESTION_1, 'No, wait.', '2026-03-04')
    desk.write(replace(ANSWERED, answers=(*ANSWER_ROWS, second))).read().read(0, 'second')
    changed = with_part(ANSWERED, 'Collector')
    outcome = desk.write(replace(changed, answers=(*ANSWER_ROWS, second))).check()
    assert outcome.code == 0, outcome.output
    (warning,) = [line for line in outcome.reading_warnings if '"Answers"' in line]
    assert_says(
        warning, 'changed after its latest reading', 'counts as an answer', 'one more reading'
    )
    # It is so.
    assert_fires(desk.write(changed).check(), 'P6')


def test_a_row_still_to_be_filled_is_not_a_second_answer(desk):
    page = replace(ANSWERED, answers=((QUESTION_1, '', ''), *ANSWER_ROWS))
    assert_clean(desk.write(page).read().check(), 'answered')


# --- the page contradicts itself ------------------------------------------------------------------


@pytest.mark.parametrize('sentence', [NOTHING_CHANGES, f'**{NOTHING_CHANGES}**'])
def test_nothing_changes_under_a_row_that_says_something_goes_warns(desk, sentence):
    outcome = desk.write(replace(SETTLED, under_changes=f'\n{sentence}\n')).read().check()
    assert_passes(outcome, 'no', warns=True)
    assert_warns_once(outcome, '"What changes or goes away"', NOTHING_CHANGES)


def test_nothing_changes_under_a_table_with_no_row_gives_no_warning(desk):
    page = replace(SETTLED, changes=(), under_changes=f'\n{NOTHING_CHANGES}\n')
    assert_clean(desk.write(page).read().check())


PLACES = pytest.mark.parametrize(
    ('field', 'column', 'heading'),
    [('parts', 5, '"How it works"'), ('changes', 2, '"What changes or goes away"')],
)


@PLACES
@pytest.mark.parametrize(
    'value',
    [
        'yes and no',
        'Yes or No.',
        'yes/no',
        'yes / no: it depends',
        '**yes** and `no`, by the team',
        'yes and no (see the steps)',
        'yes and no - half of it',
    ],
)
def test_a_cell_that_says_yes_and_no_warns(desk, field, column, heading, value):
    outcome = desk.write(cell(SETTLED, field, 1, column, value)).read().check()
    assert_passes(outcome, 'no', warns=True)
    assert_warns_once(outcome, f'{heading}, row 2', '`yes`', '`no`')


def test_the_message_on_yes_and_no_says_that_the_change_has_to_be_read(desk):
    desk.write(cell(SETTLED, 'parts', 1, 5, 'yes and no')).read()
    assert_warns_once(desk.check(), 'page with one reading', 'needs another')
    assert_fires(desk.write(SETTLED).check(), 'P6')


def test_a_cell_that_says_no_and_yes_warns(desk):
    page = cell(ASKING, 'changes', 0, 2, 'no and yes')
    outcome = desk.write(page).read().check()
    assert outcome.code == 0, outcome.output
    assert_warns_once(outcome, 'row 1')


@PLACES
@pytest.mark.parametrize(
    'value',
    [
        'yes: entra no mesmo PR',
        'yes, no change needed',
        'yes and no one loses it',
        'yes and no-one loses it',
        'yes and now it is faster',
        'yes: no',
        'yes and yes',
    ],
)
def test_a_cell_that_says_one_of_the_two_gives_no_warning(desk, field, column, heading, value):
    assert_clean(desk.write(cell(SETTLED, field, 1, column, value)).read().check())


# --- the person and the check read different things: tables ------------------------------------

TABLES = [
    pytest.param(PARTS_HEADER, 'How it works', id='parts'),
    pytest.param(CHANGES_HEADER, 'What changes or goes away', id='changes'),
    pytest.param(OWNERS_HEADER, "What else is the owner's", id='owners'),
    pytest.param(OPTIONS_HEADER, 'Options', id='options'),
    pytest.param(READING_HEADER, 'Reading', id='reading'),
    pytest.param(ANSWERS_HEADER, 'Answers', id='answers'),
]


@pytest.mark.parametrize(('header', 'heading'), TABLES)
@pytest.mark.parametrize('more', [-1, 1])
def test_a_table_whose_dashes_are_not_one_for_each_header_warns(desk, header, heading, more):
    top = table_line(header)
    dashes = table_line(('---',) * len(header))
    other = table_line(('---',) * (len(header) + more))
    text = edited(ANSWERED.text(), f'{top}\n{dashes}\n', f'{top}\n{other}\n')
    outcome = desk.write(text).read().check()
    assert_passes(outcome, 'answered', warns=True)
    where = f'"{heading}", line {line_of(text, top) + 1}'
    assert_warns_once(
        outcome, where, f'is {len(header) + more} ', f'header {len(header)},', 'GitHub'
    )


@pytest.mark.parametrize('dashes', ['|---|', '|---|---|'])
def test_a_table_of_values_is_held_to_its_dashes_too(desk, dashes):
    values = f'below\n\n| Value | Default |\n{dashes}\n| limit | thirty |\n'
    outcome = desk.write(replace(SETTLED, values=values)).read().check()
    if dashes == '|---|':
        assert_passes(outcome, 'no', warns=True)
        assert_warns_once(outcome, '"How it works"', 'GitHub')
    else:
        assert_clean(outcome)


def test_a_pipe_in_a_comment_inside_a_cell_warns(desk):
    page = cell(SETTLED, 'options', 1, 1, 'nothing <!-- a | b --> to install')
    text = page.text()
    outcome = desk.write(text).read().check()
    assert_passes(outcome, 'no', warns=True)
    assert_warns_once(
        outcome, f'"Options", line {line_of(text, "| A checklist")}', 'comment', 'GitHub'
    )


def test_a_pipe_after_the_last_border_of_a_row_ends_no_cell(desk):
    row = table_line(SETTLED.options[1])
    text = edited(SETTLED.text(), row, f'{row} <!-- a | b -->')
    assert_clean(desk.write(text).read().check())


def test_a_pipe_in_a_comment_of_a_row_with_no_last_border_warns(desk):
    row = table_line(SETTLED.options[1])
    text = edited(SETTLED.text(), row, f'{row[:-2]} <!-- a | b -->')
    assert_warns_once(desk.write(text).read().check(), '"Options"', 'comment')


@pytest.mark.parametrize('more', [' <!-- a note -->', ' <!-- a | b -->'])
@pytest.mark.parametrize('where', ['header', 'dashes', 'both'])
def test_a_comment_after_the_last_border_of_the_header_or_the_dashes_warns(desk, where, more):
    top, dashes = table_line(OPTIONS_HEADER), table_line(('---',) * 3)
    lines = [
        top + (more if where != 'dashes' else ''),
        dashes + (more if where != 'header' else ''),
    ]
    text = edited(SETTLED.text(), f'{top}\n{dashes}\n', '\n'.join([*lines, '']))
    outcome = desk.write(text).read().check()
    assert_passes(outcome, 'no', warns=True)
    assert_warns_once(outcome, f'"Options", line {line_of(text, top) + 1}', 'GitHub', 'last border')


def test_a_pipe_in_a_comment_inside_a_cell_of_the_header_warns_once(desk):
    top = table_line(OPTIONS_HEADER)
    text = edited(SETTLED.text(), top, top.replace('| What', '<!-- a | b --> | What', 1))
    assert_warns_once(desk.write(text).read().check(), '"Options"', 'header 4', 'GitHub')


@pytest.mark.parametrize('comment', ['<!-- a note -->', r'<!-- a \| b -->', '`<!-- a \\| b -->`'])
def test_a_comment_with_no_pipe_of_its_own_gives_no_warning(desk, comment):
    page = cell(SETTLED, 'options', 1, 1, f'nothing {comment} to install')
    assert_clean(desk.write(page).read().check())


# --- a block of code that nothing closes ----------------------------------------------------------


def test_an_open_block_is_named_in_place_of_the_headings_it_hides(desk):
    page = replace(SETTLED, problem=f'{SETTLED.problem}\n\n```\nreport build')
    text = page.text()
    outcome = desk.write(SETTLED).read().write(text).check()
    assert_fires(outcome, 'P1')
    (fault,) = outcome.faults('P1')
    assert f'line {line_of(text, "```")}:' in fault
    assert_says(fault, 'never closed', '"How it works"', '"Answers"')
    assert 'missing' not in outcome.prose


def test_a_heading_that_is_not_there_is_still_missing_beside_an_open_block(desk):
    text = with_section(replace(SETTLED, known='```\nten reports'), 'Problem', None)
    outcome = desk.write(SETTLED).read().write(text).check()
    faults = outcome.faults('P1')
    assert [fault for fault in faults if 'never closed' in fault and '"Reading"' in fault]
    assert [fault for fault in faults if '`## Problem` is missing' in fault]
    assert len(faults) == 2, outcome.output


@pytest.mark.parametrize(
    'block',
    [
        pytest.param('```\nreport build', id='no-heading'),
        pytest.param('~~~\n## Options\n', id='a-heading-that-the-page-has'),
        pytest.param('- it ran:\n\n  ```\n  report build', id='in-an-item'),
    ],
)
def test_an_open_block_that_hides_no_heading_warns(desk, block):
    text = f'{SETTLED.text()}\n{block}\n'
    number = next(n for n, line in enumerate(text.split('\n'), 1) if line.strip() in ('```', '~~~'))
    outcome = desk.write(SETTLED).read().write(text).check()
    assert_passes(outcome, 'no', warns=True)
    assert_warns_once(outcome, f'"Answers", line {number}', 'never closed')


@pytest.mark.parametrize('hides', [True, False])
def test_the_message_on_an_open_block_speaks_of_the_block_above(desk, hides):
    blocks = '```sh\na\n\n```\nb\n```'
    page = replace(SETTLED, problem=blocks) if hides else f'{SETTLED.text()}\n{blocks}\n'
    outcome = desk.write(SETTLED).read().write(page).check()
    (said,) = outcome.faults('P1') if hides else outcome.reading_warnings
    assert_says(said, 'when that line was meant to close a block, close the one above it')


@pytest.mark.parametrize(
    'problem',
    [
        pytest.param('```\nreport build\n```', id='closed'),
        pytest.param('- it ran:\n\n  ```\n  report build\n\nAnd more.', id='ended-by-the-item'),
    ],
)
def test_a_block_that_ends_gives_no_warning(desk, problem):
    assert_clean(desk.write(replace(SETTLED, problem=problem)).read().check())


# --- the person and the check read different things: the field of a spec ------------------------


def assert_only_a15_warns(gate: Gate, *words: str) -> str:
    """Exit 0, one warning of A15, and a candidate for it."""
    assert (gate.outcome.code, gate.fired) == (0, {'A15'}), gate.outcome.output
    assert gate.candidates == 1
    return assert_warns_once(gate.outcome, *words)


def assert_silent_a15(gate: Gate) -> None:
    assert (gate.outcome.code, gate.fired) == (0, set()), gate.outcome.output
    assert gate.candidates == 1
    assert not gate.outcome.warnings, gate.outcome.output


def in_comment(desk: Desk, value: str, below: str = '') -> Gate:
    """Judge a spec whose first `Design:` field, with this value, stands in a comment."""
    path = desk.folder / 'spec.md'
    field = f'<!--\n- **Design:** {value}\n-->\n{below}'
    path.write_text(edited(SPEC, 'DESIGN\n', f'{field}\n'), encoding='utf-8')
    return run_gate(path)


def test_a_field_in_a_comment_is_read_and_warns(desk):
    desk.write(SETTLED).read()
    gate = in_comment(desk, 'page.md')
    where = f'line {line_of((desk.folder / "spec.md").read_text(encoding="utf-8"), "- **Design")}'
    assert_only_a15_warns(gate, '`Design:`', 'comment', where)
    # It is still the page that is judged, and the field below it is not read.
    desk.write(with_part(SETTLED, 'Collector'))
    gate = in_comment(desk, 'page.md', '- **Design:** none\n')
    assert (gate.outcome.code, gate.fired) == (1, {'A15'}), gate.outcome.output
    assert_warns_once(gate.outcome, 'comment')


def test_none_in_a_comment_still_turns_the_check_off_and_warns(desk):
    # The page below does not pass, and nobody had said that the comment hid it.
    desk.write(SETTLED)
    gate = in_comment(desk, 'none', '- **Design:** page.md\n')
    assert_only_a15_warns(gate, '`Design:`', 'comment')


@pytest.mark.parametrize('value', ['none', 'page.md'])
def test_with_another_field_in_sight_the_commented_one_is_only_to_be_deleted(desk, value):
    desk.write(SETTLED).read()
    gate = in_comment(desk, value, '- **Design:** gone.md\n')
    warning = assert_only_a15_warns(gate, '`Design:`', 'comment', 'delete')
    assert 'take it out' not in warning
    # With none in sight, the field may be the one that was meant.
    alone = in_comment(desk, value, '<!--\n- **Design:** gone.md\n-->\n')
    assert_only_a15_warns(alone, 'take it out of the comment, or delete it')


@pytest.mark.parametrize('value', ['<!-- page.md -->', '<!--\n  page.md -->'])
def test_no_page_is_read_from_a_value_that_is_a_comment(desk, value):
    desk.write(SETTLED)
    assert_only_a15_warns(check_ready(desk.folder, value), 'no page was read')


def test_a_field_in_a_comment_below_the_one_read_gives_no_warning(desk):
    desk.write(SETTLED).read()
    below = 'page.md\n<!--\n- **Design:** old.md\n-->'
    assert_silent_a15(check_ready(desk.folder, below))


@pytest.mark.parametrize(
    'value',
    [
        pytest.param('page.md, docs/other.md', id='comma'),
        pytest.param('page.md and `docs/other.md`', id='and'),
        pytest.param('page.md | docs/other.md#parts', id='pipe'),
        pytest.param('`page.md`; docs/other.md.', id='code-spans'),
        pytest.param('page.md\n  docs/other.md', id='on-the-next-line'),
        pytest.param('page.md (as agreed), docs/other.md:12', id='after-the-parentheses'),
        pytest.param('page.md and [the other](docs/other.md)', id='a-link'),
        pytest.param('page.md and [the other](docs/other.md#parts "gone")', id='a-link-with-more'),
    ],
)
def test_a_second_page_in_the_field_warns_and_names_both(desk, value):
    desk.write(SETTLED).read()
    gate = check_ready(desk.folder, value)
    warning = assert_only_a15_warns(gate, '`Design:`', '`page.md`', '`docs/other.md`')
    assert_says(warning, 'parentheses')
    assert 'no page was read' not in warning


def test_a_second_page_with_a_space_in_its_path_is_named_whole(desk):
    desk.write(SETTLED).read()
    gate = check_ready(desk.folder, '`page.md`, `my design/old page.md`')
    assert_only_a15_warns(gate, '`my design/old page.md`')


@pytest.mark.parametrize(
    'value',
    [
        pytest.param('page.md (replaces docs/old.md)', id='an-old-page'),
        pytest.param('`page.md` (replaces `docs/old.md` (and docs/older.md))', id='nested'),
        pytest.param('page.md (replaces [the old](docs/old.md))', id='a-link-in-parentheses'),
        pytest.param('page.md, answers in page.md#answers', id='the-same-page'),
        pytest.param('page.md; its reading is page.reading.md', id='its-reading'),
        pytest.param('page.md, `page.reading-r2.md`', id='its-second-reading'),
        pytest.param('page.md, rendered at [page.md](https://h.io/a/page.md)', id='rendered'),
        pytest.param('page.md, [here](./page.md)', id='a-link-to-it'),
        pytest.param('page.md, x.mdx and y.md.bak', id='other-suffixes'),
        pytest.param('page.md, `y.md.bak`', id='another-suffix-in-code'),
        pytest.param('page.md, from https://example.org/old.md', id='an-address'),
        pytest.param('page.md <!-- was docs/old.md -->', id='a-comment'),
        pytest.param('page.md, a .md file', id='the-suffix-alone'),
    ],
)
def test_text_that_names_no_second_page_gives_no_warning(desk, value):
    desk.write(SETTLED).read()
    assert_silent_a15(check_ready(desk.folder, value))


@pytest.mark.parametrize(
    ('also', 'same'),
    [
        ('./docs/design/page.md', True),
        ('docs\\design\\page.md', True),
        ('page.md', True),
        ('[the page](../design/page.md)', True),
        ('docs/design/page.reading-r2.md', True),
        ('../design/page.reading.md', True),
        ('docs/old/page.md', False),
        ('docs/old/page.reading.md', False),
        ('docs/design/other.reading.md', False),
    ],
)
def test_the_page_in_another_spelling_is_no_second_page(tmp_path, also, same):
    (tmp_path / '.git').mkdir()
    Desk(tmp_path / 'docs' / 'design').write(SETTLED).read()
    gate = check_ready(tmp_path / 'docs' / 'specs', f'docs/design/page.md, {also}')
    if same:
        assert_silent_a15(gate)
    else:
        assert_only_a15_warns(gate, f'`{also}`')


# --- what reaches a spec, and the good page ------------------------------------------------------


# The good page up to the last line, which is the one of dashes of "Answers".
NO_DASHES = SETTLED.text().removesuffix(f'{table_line(("---",) * 3)}\n')


@pytest.mark.parametrize(
    ('page', 'words'),
    [
        pytest.param(cell(SETTLED, 'parts', 1, 5, 'yes and no'), '`yes`', id='yes-and-no'),
        pytest.param(
            replace(SETTLED, under_changes=f'\n{NOTHING_CHANGES}\n'), NOTHING_CHANGES, id='nothing'
        ),
        pytest.param(
            f'{NO_DASHES}|---|\n',
            'GitHub',
            id='dashes',
        ),
        pytest.param(f'{SETTLED.text()}\n```\n', 'never closed', id='open-block'),
        pytest.param(settled_with(NOT_FOLDED), '`folded`', id='folded'),
    ],
)
def test_each_warning_of_the_page_reaches_the_spec(desk, page, words):
    gate = check_ready(desk.write(page).read().folder, 'page.md')
    assert_only_a15_warns(gate, 'page.md', words)


def test_a_good_page_with_a_finding_folded_in_the_text_has_no_warning(desk):
    page = cell(settled_with(NOT_FOLDED), 'changes', 0, 2, 'yes: entra no mesmo PR')
    page = cell(page, 'changes', 1, 2, 'yes, no change needed')
    desk.write(page).read().write(replace(page, steps='1. The team runs one command.'))
    assert_passes(desk.check(), 'no')
    gate = check_ready(desk.folder, 'page.md (replaces docs/old.md)')
    assert_silent_a15(gate)


# --- what the documents say -----------------------------------------------------------------------


def test_the_reference_says_what_a_change_to_the_steps_gives():
    sentences = re.split(r'(?<=[.!?])\s+', reference())
    words = ('steps', 'number', 'gains', 'loses', '`Parts-hash:`', 'note: ')
    assert [said for said in sentences if all(word in said for word in words)]


def test_the_disposition_of_a15_counts_the_new_warnings():
    page = (ROOT / 'docs' / 'evidence.md').read_text(encoding='utf-8')
    section = page.partition('\n### A15, pre-registered\n')[2].partition('\n### ')[0]
    assert_says(section, '2027-01-02', 'comment', 'parentheses', '`folded`', 'line of dashes')
