"""The design page and the agent that reads it: what they hold, and where they are listed.

`keel check-design` reads the page's headings, its tables' headers and its fixed words, so the
template is compared with them cell for cell. The agent's text is the one that was measured: its
digest is fixed here, its directives have one home, and the last line of its report is a contract
that `keel save-reading` reads.
"""

import hashlib
import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from keel.cli import app
from tests.test_plugin_manifest import frontmatter

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / 'src' / 'keel' / 'templates'
PAGE = TEMPLATES / 'design-page.md'
AGENT = ROOT / 'agents' / 'design-reader.md'
PORTABILITY = ROOT / 'docs' / 'harness-portability.md'

runner = CliRunner()

TITLE = '# <name>: design'
PARTS = 'How it works'
CHANGES = 'What changes or goes away'
OWNER = "What else is the owner's"
HEADINGS = (
    'Problem',
    PARTS,
    CHANGES,
    OWNER,
    'Options',
    'How we will know',
    'Reading',
    'Answers',
)
# Section -> its one table, header first, then the rows the empty page already has.
TABLES = {
    PARTS: [
        [
            'Part',
            'What it does',
            'Where it lives',
            'What it reads',
            'Who writes what it reads',
            'Reaches someone who has only what is published?',
        ]
    ],
    CHANGES: [
        ['Today', 'Becomes', 'Does the replacement work today?', 'Question for the owner'],
    ],
    OWNER: [
        ['Kind', 'Question for the owner'],
        ['Money', ''],
        ['Credentials or private data', ''],
        ['Public, or hard to undo', ''],
        ['One part coming to depend on another', ''],
    ],
    'Options': [['Option', 'What it gains', 'What it loses']],
    'Reading': [['Reading', 'Finding', 'What was done']],
    'Answers': [['Question', "Answer, in the owner's words", 'Date']],
}
LISTS = ('Values shipped', 'Earlier decisions on where these parts live')
VERSION_READ = 'Current version read:'

FRONT_MATTER = {
    'name': 'design-reader',
    'tools': 'Read, Grep, Glob',
    'model': 'opus',
    'effort': 'high',
    'omitClaudeMd': 'true',
    'maxTurns': '15',
}
WORD_CAP = 450
# The digest of the whole file, front matter included, with LF line endings.
AGENT_SHA256 = '3413cd9169cea529f5645ae7d467b9b56005bcc6ff18917707452fff6f72b987'
LAST_LINE = 'DESIGN-READING: <n> findings'

# One clause of each directive. Each occurs in the agent and nowhere else.
MARKERS = (
    'from the problem alone, write the parts it needs',
    'a change of mind, and upkeep a month later',
    'build your own list of what it takes away, renames or replaces',
)
SEARCHED = ('src', 'skills', 'commands', 'docs')
# The decision that introduced the reader, and the maintainer's design folder, which is not
# published, may quote a directive.
DECISION = 'docs/adr/0022-the-method-starts-at-the-design.md'
UNPUBLISHED = 'docs/design/'


def read(path: Path) -> str:
    assert path.is_file(), f'{path.relative_to(ROOT).as_posix()} is missing'
    return path.read_text(encoding='utf-8')


def one_line(text: str) -> str:
    """`text` with each run of white space, line breaks included, as one space."""
    return ' '.join(text.split())


def without_comments(text: str) -> str:
    return re.sub(r'<!--.*?-->', '', text, flags=re.DOTALL)


def sections(text: str) -> dict[str, list[str]]:
    """Each level-2 heading of `text` and the lines under it, up to the next one."""
    found: dict[str, list[str]] = {}
    lines: list[str] = []
    for line in text.splitlines():
        if line.startswith('## '):
            name = line.removeprefix('## ').strip()
            assert name not in found, f'the heading {name!r} is there twice'
            lines = found[name] = []
        else:
            lines.append(line)
    return found


def tables(lines: list[str]) -> list[list[list[str]]]:
    """Every Markdown table in `lines`, as rows of cells, without the row under its header."""
    found: list[list[list[str]]] = []
    inside = False
    for line in lines:
        if line.startswith('|'):
            if not inside:
                found.append([])
            found[-1].append([cell.strip() for cell in line.strip()[1:-1].split('|')])
        inside = line.startswith('|')
    for table in found:
        assert len(table) > 1, f'a table with no separator row: {table}'
        separator = table.pop(1)
        assert all(re.fullmatch(r':?-+:?', cell) for cell in separator), separator
        assert len(separator) == len(table[0]), separator
    return found


def page_sections() -> dict[str, list[str]]:
    return sections(without_comments(read(PAGE)))


def agent_body() -> str:
    """The agent's text after its front matter."""
    opening, _, rest = read(AGENT).partition('\n')
    assert opening == '---'
    _, closing, body = rest.partition('\n---\n')
    assert closing, 'the front matter has no end'
    return body


# The page


def test_the_page_has_its_title_and_eight_headings_in_order():
    lines = without_comments(read(PAGE)).splitlines()
    headings = [line.rstrip() for line in lines if re.match(r'#+ ', line)]
    assert headings == [TITLE, *(f'## {heading}' for heading in HEADINGS)]
    assert next(line.rstrip() for line in lines if line.strip()) == TITLE


@pytest.mark.parametrize('heading', HEADINGS)
def test_each_section_has_its_table_and_no_other(heading):
    expected = [TABLES[heading]] if heading in TABLES else []
    assert tables(page_sections()[heading]) == expected


def test_two_lists_follow_the_parts_table():
    lines = page_sections()[PARTS]
    last_row = max(index for index, line in enumerate(lines) if line.startswith('|'))
    items = [line for line in lines if re.match(r'\s*[-*+] ', line)]
    below = [line for line in lines[last_row + 1 :] if re.match(r'\s*[-*+] ', line)]
    assert items == below, 'a list item stands above the parts table'
    assert len(items) == len(LISTS), items
    for item, label in zip(items, LISTS, strict=True):
        assert item.startswith(f'- **{label}:** '), item


def test_the_version_read_is_named_above_the_table_of_changes():
    lines = page_sections()[CHANGES]
    named = [index for index, line in enumerate(lines) if line.startswith(VERSION_READ)]
    first_row = next(index for index, line in enumerate(lines) if line.startswith('|'))
    assert len(named) == 1
    assert named[0] < first_row


def test_each_place_the_author_fills_with_prose_holds_a_placeholder():
    # The check of a page refuses a placeholder that is left, so an empty page never passes for a
    # filled one. What each placeholder says is free.
    text = {heading: '\n'.join(lines) for heading, lines in page_sections().items()}
    steps, _, below = text[PARTS].partition('\n|')
    values, _, decisions = below.partition(f'- **{LISTS[1]}:**')
    places = {
        'Problem': text['Problem'],
        'the steps of How it works': steps,
        LISTS[0]: values.partition(f'- **{LISTS[0]}:**')[2],
        LISTS[1]: decisions,
        VERSION_READ: text[CHANGES].partition(VERSION_READ)[2].partition('\n|')[0],
        'How we will know': text['How we will know'],
    }
    bare = [place for place, held in places.items() if not re.search(r'<[^<>]+>', held)]
    assert not bare, f'no placeholder in: {bare}'


def guide() -> str:
    """The HTML comments at the top of the page, above its first heading, as one line."""
    text = read(PAGE)
    comments = re.finditer(r'<!--(.*?)-->', text, flags=re.DOTALL)
    return one_line(
        ' '.join(
            comment[1]
            for comment in comments
            if not re.search(r'(?m)^#+ ', without_comments(text[: comment.start()]))
        )
    )


# The words the check reads, each with the pattern that finds it in the guide. `no` has to be
# followed by a mark, since an ordinary sentence of the guide may hold that word as well.
FIXED_WORDS = {
    'yes': r'(?<![\w-])yes(?![\w-])',
    'no': r'(?<![\w-])no(?=[^\w\s-])',
    'not published': r'\bnot published\b',
    'none:': r'\bnone:',
    '(recommended)': r'\(recommended\)',
    'folded': r'\bfolded\b',
    'refused:': r'\brefused:',
    'Option': r'\bOption\b',
    'Nothing in use changes.': r'\bNothing in use changes\.',
}


@pytest.mark.parametrize('word', FIXED_WORDS)
def test_the_guide_names_each_fixed_word(word):
    assert re.search(FIXED_WORDS[word], guide()), f'the guide does not name {word!r}'


def test_the_guide_says_what_stays_in_english():
    assert 'English' in guide()


@pytest.mark.parametrize('number', ['first six', '1,500'])
def test_the_guide_gives_the_two_numbers_a_session_needs(number):
    # The first six findings of a reading get the care and the others may take one line each; the
    # check of a page warns above 1,500 words.
    assert number in guide(), f'the guide does not say {number!r}'


def sentences(text: str) -> list[str]:
    """The sentences of `text`. A full stop inside a name, such as `x.md`, ends none."""
    return re.split(r'(?<=[.!?])\s+', one_line(text))


def test_the_guide_gives_the_order_from_the_check_to_the_rows():
    # Check, fresh reader, save before touching the page, then the rows and the check again.
    order = (
        r'`keel check-design`.{0,200}`design-reader`.{0,200}`keel save-reading`.{0,80}\bbefore\b'
        r'.{0,120}"Reading".{0,160}\bagain\b'
    )
    assert re.search(order, guide()), 'the guide does not give the order of the steps'


def test_the_guide_says_that_a_no_asks_for_a_question():
    row = 'One part coming to depend on another'
    said = [sentence for sentence in sentences(guide()) if row in sentence]
    assert said, 'the guide does not name the row that a `no` of the parts table asks for'
    assert any(
        all(word in sentence for word in ('`no`', '`none:`', 'question')) for sentence in said
    ), said


def test_the_guide_says_that_a_changed_page_is_read_once_more_after_the_answers():
    said = [
        sentence
        for sentence in sentences(guide())
        if all(re.search(word, sentence) for word in (r'\bchange', r'\bafter\b', r'\banswer'))
        and re.search(r'\b(?:one more|another|a further|once more|again)\b', sentence)
        and re.search(r'\bread', sentence)
    ]
    assert said, 'the guide does not say that there is one more reading after the answers'


@pytest.mark.parametrize(
    'words',
    [
        # A project that publishes nothing answers it; in one that does, what stays out is a `no`.
        pytest.param(
            (r'`not published`', r'\bpublish\w* nothing\b|\bnothing is published\b', r'`no`'),
            id='not-published',
        ),
        # The check sees that the owner answered, and not what they said.
        pytest.param(
            (r'\banswer', r'\bno\b', r'\bchang\w+ the page\b|\bpage changes\b', r'\bcheck\b'),
            id='an-answer-that-says-no',
        ),
        pytest.param((r'\bpipe\b', r'`\\\|`', r'\bcells?\b', r'\bcode\b'), id='a-pipe-in-a-cell'),
    ],
)
def test_the_guide_says_in_one_sentence(words):
    said = [
        sentence
        for sentence in sentences(guide())
        if all(re.search(word, sentence) for word in words)
    ]
    assert said, 'no sentence of the guide says this'


def test_init_copies_the_page_with_the_kit(tmp_path):
    shipped = PAGE.read_bytes() if PAGE.is_file() else b''
    result = runner.invoke(app, ['init', str(tmp_path / 'kit')])
    assert result.exit_code == 0, result.output
    copied = tmp_path / 'kit' / PAGE.name
    assert copied.is_file(), 'keel init did not copy the page'
    assert copied.read_bytes() == shipped


def test_show_prints_the_page_and_lists_it():
    listed = runner.invoke(app, ['show', '--list'])
    assert listed.exit_code == 0
    assert PAGE.stem in [line.split()[0] for line in listed.output.splitlines() if line.strip()]
    shown = runner.invoke(app, ['show', PAGE.stem])
    assert shown.exit_code == 0, shown.output
    assert shown.output.rstrip('\n') == read(PAGE).rstrip('\n')


# The page's folder, a row of the bindings


def design_page_row(sheet: Path) -> dict[str, str]:
    """The row **Design page** of the sheet's upgrade table: column header -> cell."""
    (table,) = tables(sections(read(sheet))['Upgrade bindings'])
    rows = [row for row in table[1:] if row[0] == '**Design page**']
    assert len(rows) == 1, f'{sheet.name}: the upgrade table has {len(rows)} rows for the page'
    return dict(zip(table[0], rows[0], strict=True))


def test_the_bindings_template_leaves_the_design_page_to_the_project():
    row = design_page_row(TEMPLATES / 'method-bindings.md')
    assert row.pop('This project') == ''
    assert all(row.values()), f'a cell that the kit fills is empty: {row}'


def test_the_binding_of_this_repository_is_its_design_folder():
    row = design_page_row(ROOT / 'docs' / 'method-bindings.md')
    assert UNPUBLISHED in list(row.values())[-1]


# The reader


@pytest.mark.parametrize('key', FRONT_MATTER)
def test_the_front_matter_fixes_each_key(key):
    read(AGENT)
    assert frontmatter(AGENT).get(key) == FRONT_MATTER[key]


def test_the_front_matter_has_a_description_and_no_other_key():
    block = read(AGENT).split('---\n')[1]
    keys = [line.partition(':')[0] for line in block.splitlines()]
    assert sorted(keys) == sorted([*FRONT_MATTER, 'description'])
    assert frontmatter(AGENT)['description']


def test_the_body_is_within_its_word_cap():
    words = len(agent_body().split())
    assert 0 < words <= WORD_CAP, f'{words} words'


def test_the_body_carries_no_version():
    assert re.findall(r'\bv?\d+\.\d+', agent_body()) == []


def test_the_body_states_the_contract_of_the_report():
    body = agent_body()
    assert body.count('DESIGN-READING:') == 1
    paragraph = next(part for part in body.split('\n\n') if 'DESIGN-READING:' in part)
    assert f'`{LAST_LINE}`' in one_line(paragraph)
    assert 'last line' in one_line(paragraph).lower()
    # A finding is counted by the line that begins with its number, a full stop and a space.
    for number in ('`R1. `', '`R2. `'):
        assert number in body


def test_the_agent_is_the_text_that_was_measured():
    read(AGENT)
    digest = hashlib.sha256(AGENT.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
    assert digest == AGENT_SHA256, 'a change to the reader needs a new measurement of it'


def copies(root: Path, clause: str) -> list[str]:
    """The files of the searched folders of `root` that hold `clause`, wrapped or not."""
    found = []
    for path in sorted(path for folder in SEARCHED for path in (root / folder).rglob('*')):
        name = path.relative_to(root).as_posix()
        if not path.is_file() or name == DECISION or name.startswith(UNPUBLISHED):
            continue
        if clause in one_line(path.read_text(encoding='utf-8', errors='replace')).lower():
            found.append(name)
    return found


@pytest.mark.parametrize('clause', MARKERS)
def test_a_directive_has_one_home(clause):
    assert clause in one_line(agent_body()).lower(), 'the agent lost the clause'
    assert copies(ROOT, clause) == []


def test_the_search_for_copies_leaves_out_two_places_and_no_other(tmp_path):
    clause = MARKERS[1]
    allowed = [DECISION, f'{UNPUBLISHED}sample-spec.md', 'agents/design-reader.md']
    second_homes = [
        'commands/sample.md',
        'docs/adr/0021-sample.md',
        'docs/sample.md',
        'skills/sample/SKILL.md',
        'src/keel/sample.py',
    ]
    for name in allowed + second_homes:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(clause.capitalize().replace('and upkeep', 'and\n  upkeep'), 'utf-8')
    assert copies(tmp_path, clause) == second_homes


# Where the page and the agent are listed


def test_the_new_key_has_its_row_in_the_portability_page():
    (table,) = tables(sections(read(PORTABILITY))['Agent front matter'])
    rows = [dict(zip(table[0], row, strict=True)) for row in table[1:] if row[0] == '`maxTurns`']
    assert len(rows) == 1, f'{len(rows)} rows for maxTurns'
    assert rows[0]['Status'] == 'not measured'


def test_the_portability_page_names_both_agents():
    held = sections(read(PORTABILITY))
    agent = '\n'.join(held.get('The agent') or held.get('The agents') or [])
    caption = '\n'.join(held['Agent front matter']).partition('\n|')[0]
    for name in ('pre-mortem-review', AGENT.stem):
        assert name in agent, f'the section on the agent does not name {name}'
        assert name in caption, f'the caption of the front matter table does not name {name}'


def listing(name: str) -> str:
    """What the file at `name` says that the plugin ships: a manifest's description, or the page."""
    text = read(ROOT / name)
    if name.endswith('plugin.json'):
        return json.loads(text)['description']
    if name.endswith('marketplace.json'):
        (entry,) = [plugin for plugin in json.loads(text)['plugins'] if plugin['name'] == 'keel']
        return entry['description']
    return text


@pytest.mark.parametrize(
    'name',
    [
        'src/keel/templates/README.md',
        'docs/templates-reference.md',
        'docs/plugin-reference.md',
        'docs/installation.md',
        'README.md',
        '.claude-plugin/plugin.json',
        '.claude-plugin/marketplace.json',
    ],
)
def test_each_list_of_what_the_plugin_ships_names_the_page_and_the_agent(name):
    text = one_line(listing(name))
    assert re.search(r'\bdesign[- ]page\b', text, re.IGNORECASE), f'{name} does not name the page'
    assert re.search(rf'\b{AGENT.stem}\b', text), f'{name} does not name the agent'


@pytest.mark.parametrize(
    ('name', 'entry'),
    [
        ('docs/templates-reference.md', f'`{PAGE.name}`'),
        ('docs/plugin-reference.md', f'`{AGENT.stem}`'),
    ],
)
def test_the_reference_tables_have_a_row_for_the_new_file(name, entry):
    table = tables(read(ROOT / name).splitlines())[0]
    assert [row[0] for row in table[1:]].count(entry) == 1


# What the documents say of the reader


def test_the_installation_page_says_where_the_readers_text_is_without_the_plugin():
    page = sections(read(ROOT / 'docs' / 'installation.md'))
    outside = one_line('\n'.join(page['Outside Claude Code']))
    assert 'agents/design-reader.md' in outside
    assert re.search(r'\bfresh context\b', outside)


def evidence() -> str:
    """What `docs/evidence.md` says of the reader's measurement, as one line."""
    found = [
        lines
        for heading, lines in sections(read(ROOT / 'docs/evidence.md')).items()
        if heading.startswith('What the design reader finds')
    ]
    assert len(found) == 1
    return one_line('\n'.join(line.removeprefix('> ') for line in found[0]))


def test_the_evidence_gives_the_ordinary_request_in_its_own_words():
    # The two sentences each ordinary reading was given; only the cap differs from arm to arm.
    for words in (
        'Review this design before it is specified and built.',
        'Say what is wrong with it, worst first, at most ',
    ):
        assert words in evidence(), f'the evidence does not quote: {words}'


def test_the_evidence_says_who_judged_the_reports():
    who = r'\b(?:agents?|sessions?|models?|maintainer|author|persons?|people)\b'
    said = [
        sentence
        for sentence in sentences(evidence())
        if re.search(r'\bjudg', sentence)
        and re.search(who, sentence)
        and re.search(r'\breports?\b', sentence)
    ]
    assert said, 'the evidence speaks of judges and does not say who they were'
