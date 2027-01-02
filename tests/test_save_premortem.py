"""`keel save-premortem`: a pre-mortem pass saved verbatim under its `Spec-hash:` (SW52a).

Every pre-mortem round used to end in a transcription: the reviewer agent is read-only, so the
caller copied its returned message into a file by hand and stamped `keel spec-hash` on top, or
wrote a one-off script that was lost with its scratch folder. The command does the save in one
step and holds the contract a hand copy kept breaking:

- the file is `Spec-hash: <hash>`, one blank line, then the pass byte for byte with CRLF turned to
  LF and nothing else changed (B2 compares the recorded hash, and the pass is the record);
- the source is read as bytes and decoded as UTF-8, and the file is written as UTF-8. A text-mode
  read on Windows decodes as cp1252 and turns `§ — →` into mojibake; `← Á` carry the bytes 0x90
  and 0x81, which cp1252 leaves undefined, so even a symmetric cp1252 read and write fails them;
- an existing file is never overwritten, and a pass whose first line does not name the target is
  refused (the first-line rule of SW12), so a round-2 pass cannot land in the round-1 file.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from keel.check_ready import spec_hash
from keel.cli import app

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / 'src' / 'keel' / 'templates'

SPEC = '# Spec — sample\n\n## Numbered sections\n\n### §1 A thing\n\nAcceptance criterion: done.\n'


def _pass(first_line: str) -> str:
    return (
        f'{first_line}\r\n'
        'After the last fold this pass read, save this message.\r\n'
        '\r\n'
        '§1 — ok → kept as UTF-8\r\n'
        '← Á: bytes cp1252 leaves undefined\r\n'
        '- id: FM-1\r\n'
        '  severity: MINOR\r\n'
        'Unverified-offline: 0\r\n'
        'PREMORTEM-VERDICT: CERTIFIED pre-mortem-review@0.26.0\r\n'
    )


def _setup(tmp_path: Path) -> tuple[Path, Path]:
    spec = tmp_path / 'spec.md'
    spec.write_bytes(SPEC.encode('utf-8'))
    return spec, tmp_path / 'spec.premortem.md'


def _expected(spec: Path, body: str) -> bytes:
    return f'Spec-hash: {spec_hash(spec)}\n\n{body.replace(chr(13) + chr(10), chr(10))}'.encode()


def _handback(text: str) -> str:
    return json.dumps(
        {
            'type': 'assistant',
            'message': {
                'role': 'assistant',
                'content': [
                    {'type': 'text', 'text': 'handing back'},
                    {
                        'type': 'tool_use',
                        'id': 'toolu_1',
                        'name': 'SubagentHandback',
                        'input': {'message': text},
                    },
                ],
            },
        },
        ensure_ascii=False,
    )


def test_a_file_source_is_saved_verbatim_under_the_hash_header(tmp_path):
    spec, out = _setup(tmp_path)
    source = tmp_path / 'pass.txt'
    source.write_bytes(_pass('spec.premortem.md').encode('utf-8'))
    result = runner.invoke(app, ['save-premortem', str(spec), str(source), '--as', str(out)])
    assert result.exit_code == 0, result.output
    assert out.read_bytes() == _expected(spec, _pass('spec.premortem.md'))
    assert b'\r' not in out.read_bytes()


def test_stdin_is_read_as_utf8_bytes(tmp_path):
    # A real process, not CliRunner: the in-process runner hands the command a UTF-8 text stream,
    # so a text-mode read would pass here and still decode as cp1252 on a Windows console.
    spec, out = _setup(tmp_path)
    proc = subprocess.run(
        [sys.executable, '-m', 'keel', 'save-premortem', str(spec), '-', '--as', str(out)],
        input=_pass('spec.premortem.md').encode('utf-8'),
        capture_output=True,
    )
    assert proc.returncode == 0, proc.stderr.decode(errors='replace')
    assert out.read_bytes() == _expected(spec, _pass('spec.premortem.md'))


def test_a_transcript_gives_the_message_of_its_last_subagent_handback(tmp_path):
    spec, out = _setup(tmp_path)
    transcript = tmp_path / 'agent-abc.jsonl'
    lines = [
        json.dumps({'type': 'user', 'message': {'role': 'user', 'content': 'go'}}),
        _handback('spec.premortem.md\nan earlier, superseded hand-back\n'),
        json.dumps({'type': 'assistant', 'message': {'role': 'assistant', 'content': 'thinking'}}),
        _handback(_pass('spec.premortem.md')),
        json.dumps({'type': 'user', 'message': {'role': 'user', 'content': [{'type': 'text'}]}}),
    ]
    transcript.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    result = runner.invoke(app, ['save-premortem', str(spec), str(transcript), '--as', str(out)])
    assert result.exit_code == 0, result.output
    assert out.read_bytes() == _expected(spec, _pass('spec.premortem.md'))


def test_a_handback_holding_a_unicode_line_separator_is_still_the_last(tmp_path):
    # JSONL records end at LF only. JSON writers leave U+2028 and U+0085 unescaped inside strings,
    # so splitting on every Unicode line boundary cut the last record and saved the earlier one.
    spec, out = _setup(tmp_path)
    transcript = tmp_path / 'agent-abc.jsonl'
    body = _pass('spec.premortem.md').replace('kept as UTF-8', 'kept\u2028as\x85UTF-8')
    lines = [
        _handback('spec.premortem.md\nan earlier, superseded hand-back\n'),
        _handback(body),
    ]
    transcript.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    result = runner.invoke(app, ['save-premortem', str(spec), str(transcript), '--as', str(out)])
    assert result.exit_code == 0, result.output
    assert out.read_bytes() == _expected(spec, body)


def test_a_transcript_without_a_handback_is_refused(tmp_path):
    spec, out = _setup(tmp_path)
    transcript = tmp_path / 'agent-abc.jsonl'
    transcript.write_text(
        json.dumps({'type': 'user', 'message': {'role': 'user', 'content': 'go'}}) + '\n',
        encoding='utf-8',
    )
    result = runner.invoke(app, ['save-premortem', str(spec), str(transcript), '--as', str(out)])
    assert result.exit_code == 1, result.output
    assert 'SubagentHandback' in result.output
    assert not out.exists()


def test_an_existing_target_is_refused_and_left_unchanged(tmp_path):
    spec, out = _setup(tmp_path)
    out.write_bytes(b'already here\n')
    source = tmp_path / 'pass.txt'
    source.write_bytes(_pass('spec.premortem.md').encode('utf-8'))
    result = runner.invoke(app, ['save-premortem', str(spec), str(source), '--as', str(out)])
    assert result.exit_code == 1, result.output
    assert out.read_bytes() == b'already here\n'


def test_a_first_line_naming_another_file_is_refused(tmp_path):
    spec, out = _setup(tmp_path)
    source = tmp_path / 'pass.txt'
    source.write_bytes(_pass('spec.premortem-r2.md').encode('utf-8'))
    result = runner.invoke(app, ['save-premortem', str(spec), str(source), '--as', str(out)])
    assert result.exit_code == 1, result.output
    assert 'spec.premortem.md' in result.output
    assert not out.exists()


def test_a_first_line_naming_a_series_save_path_is_accepted(tmp_path):
    # The SERIES pass is saved by the same command: the dispatch names the save path and the
    # pass's first line carries it.
    spec, _ = _setup(tmp_path)
    out = tmp_path / 'spec.series-premortem.md'
    source = tmp_path / 'pass.txt'
    source.write_bytes(_pass(str(out)).encode('utf-8'))
    result = runner.invoke(app, ['save-premortem', str(spec), str(source), '--as', str(out)])
    assert result.exit_code == 0, result.output
    assert out.read_bytes() == _expected(spec, _pass(str(out)))


def test_a_source_that_is_not_utf8_is_not_runnable(tmp_path):
    spec, out = _setup(tmp_path)
    source = tmp_path / 'pass.txt'
    source.write_bytes('spec.premortem.md\r\n§1 — ok\r\n'.encode('cp1252'))
    result = runner.invoke(app, ['save-premortem', str(spec), str(source), '--as', str(out)])
    assert result.exit_code == 2, result.output
    assert not out.exists()


def test_an_unreadable_spec_or_source_is_not_runnable(tmp_path):
    spec, out = _setup(tmp_path)
    source = tmp_path / 'pass.txt'
    source.write_bytes(_pass('spec.premortem.md').encode('utf-8'))
    missing = tmp_path / 'missing.md'
    for args in (
        [str(missing), str(source)],
        [str(spec), str(missing)],
        [str(spec), str(tmp_path)],
    ):
        result = runner.invoke(app, ['save-premortem', *args, '--as', str(out)])
        assert result.exit_code == 2, (args, result.output)
        assert not out.exists()


def test_the_save_sites_name_the_command_instead_of_a_hand_stamp():
    # The DoR Part B save item (full and core, kept a line subset of each other), both spec
    # templates' certification note, the apply-method skill and the walkthrough name the command.
    sites = (
        TEMPLATES / 'definition-of-ready.md',
        TEMPLATES / 'core' / 'definition-of-ready.md',
        TEMPLATES / 'spec-template.md',
        TEMPLATES / 'core' / 'spec-template.md',
        ROOT / 'skills' / 'apply-method' / 'SKILL.md',
        ROOT / 'docs' / 'getting-started.md',
    )
    for path in sites:
        text = ' '.join(path.read_text(encoding='utf-8').split())
        assert 'keel save-premortem' in text, f'{path.relative_to(ROOT)} does not name the command'
        assert 'from `keel spec-hash`' not in text, f'{path.relative_to(ROOT)} still hand-stamps'


def test_the_series_save_names_the_command_and_its_save_path():
    for path in (
        ROOT / 'skills' / 'apply-method' / 'SKILL.md',
        ROOT / 'docs' / 'plugin-reference.md',
    ):
        text = ' '.join(path.read_text(encoding='utf-8').split())
        assert 'keel save-premortem <spec> <source> --as <spec-stem>.series-premortem.md' in text, (
            path.relative_to(ROOT)
        )
    walkthrough = ' '.join((ROOT / 'docs' / 'getting-started.md').read_text('utf-8').split())
    assert '--as docs/design/my-feature-spec.series-premortem.md' in walkthrough


def test_the_caller_docs_prefer_a_file_or_transcript_source_over_stdin():
    # A Windows PowerShell pipe re-encodes what it pipes to a native command unless
    # `$OutputEncoding` is UTF-8, so the docs steer the caller to a file or the transcript.
    for path in (ROOT / 'skills' / 'apply-method' / 'SKILL.md', ROOT / 'docs' / 'cli-reference.md'):
        text = ' '.join(path.read_text(encoding='utf-8').split())
        assert '$OutputEncoding' in text, path.relative_to(ROOT)


def _bare_name_setup(tmp_path: Path, monkeypatch, first_line: str) -> tuple[Path, Path, Path]:
    """A spec in `design/`, a pass outside it, and the run made from an empty third folder."""
    design = tmp_path / 'design'
    design.mkdir()
    spec, _ = _setup(design)
    source = tmp_path / 'pass.txt'
    source.write_bytes(_pass(first_line).encode('utf-8'))
    elsewhere = tmp_path / 'elsewhere'
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    return spec, source, elsewhere


def _save(spec: Path, source: Path, name: str):
    return runner.invoke(app, ['save-premortem', str(spec), str(source), '--as', name])


def test_a_bare_name_is_written_beside_the_spec(tmp_path, monkeypatch):
    spec, source, elsewhere = _bare_name_setup(tmp_path, monkeypatch, 'spec.premortem.md')
    result = _save(spec, source, 'spec.premortem.md')
    assert result.exit_code == 0, result.output
    out = spec.parent / 'spec.premortem.md'
    assert out.read_bytes() == _expected(spec, _pass('spec.premortem.md'))
    assert list(elsewhere.iterdir()) == []
    assert f'saved {os.path.abspath(out)} (Spec-hash: ' in result.output


@pytest.mark.parametrize('name', ['./spec.premortem.md', 'sub/spec.premortem.md'])
def test_a_name_with_a_folder_part_resolves_from_the_current_folder(tmp_path, monkeypatch, name):
    spec, source, elsewhere = _bare_name_setup(tmp_path, monkeypatch, 'spec.premortem.md')
    (elsewhere / 'sub').mkdir()
    result = _save(spec, source, name)
    assert result.exit_code == 0, result.output
    assert (elsewhere / name).is_file()
    assert not (spec.parent / 'spec.premortem.md').exists()
    assert f'saved {os.path.abspath(name)} (Spec-hash: ' in result.output


def test_a_bare_name_that_exists_beside_the_spec_is_refused(tmp_path, monkeypatch):
    spec, source, elsewhere = _bare_name_setup(tmp_path, monkeypatch, 'spec.premortem.md')
    out = spec.parent / 'spec.premortem.md'
    out.write_bytes(b'already here\n')
    result = _save(spec, source, 'spec.premortem.md')
    assert result.exit_code == 1, result.output
    assert f'{os.path.abspath(out)} already exists' in result.output
    assert out.read_bytes() == b'already here\n'
    assert list(elsewhere.iterdir()) == []


def test_the_first_line_refusal_names_the_file_and_gives_its_absolute_path(tmp_path, monkeypatch):
    spec, source, _ = _bare_name_setup(tmp_path, monkeypatch, 'spec.premortem-r2.md')
    result = _save(spec, source, 'spec.premortem.md')
    out = spec.parent / 'spec.premortem.md'
    assert result.exit_code == 1, result.output
    assert 'does not name spec.premortem.md on its first line' in result.output
    assert os.path.abspath(out) in result.output
    assert not out.exists()


def test_an_unwritable_target_is_named_by_its_absolute_path(tmp_path, monkeypatch):
    spec, source, _ = _bare_name_setup(tmp_path, monkeypatch, 'spec.premortem.md')
    result = _save(spec, source, 'absent/spec.premortem.md')
    assert result.exit_code == 2, result.output
    assert f'{os.path.abspath("absent/spec.premortem.md")} cannot be written' in result.output


def test_the_docs_say_where_a_bare_name_lands():
    reference = (ROOT / 'docs' / 'cli-reference.md').read_text(encoding='utf-8')
    row = next(ln for ln in reference.splitlines() if ln.startswith('| `keel save-premortem'))
    assert 'beside the spec' in row and 'absolute path' in row
    skill = (ROOT / 'skills' / 'apply-method' / 'SKILL.md').read_text(encoding='utf-8')
    assert 'beside the spec' in ' '.join(skill.split()).split('- **Decompose')[0]
    help_text = runner.invoke(app, ['save-premortem', '--help'], env={'COLUMNS': '200'}).output
    assert 'beside the spec' in ' '.join(help_text.replace('│', ' ').split())


def _prompt_block() -> str:
    text = (TEMPLATES / 'pre-mortem-prompt.md').read_text(encoding='utf-8')
    return ' '.join(text.split('## Prompt')[1].split('```')[1].split())


def test_the_prompt_asks_for_the_first_line_that_the_save_needs():
    # A fresh context gets the prompt and not the bundled agent's own text. A pass that obeyed it
    # opened with its list, and `save-premortem` refused it.
    block = _prompt_block()
    assert 'The first line of your output is' in block
    for name in (
        '`<spec-stem>.premortem.md`',
        '`<spec-stem>.premortem-r<N>.md`',
        '`<spec-stem>.series-premortem.md`',
    ):
        assert name in block
    assert block.index('The first line of your output is') < block.index('Emit findings as a YAML')


def test_getting_started_names_the_save_path_in_the_dispatch():
    text = (ROOT / 'docs' / 'getting-started.md').read_text(encoding='utf-8')
    step = ' '.join(text.split('## 5. The blind pre-mortem')[1].split('## 6.')[0].split())
    example = next(part for part in step.split('`') if part.startswith('@agent-keel:'))
    assert 'docs/design/my-feature-spec.premortem.md' in example
    assert 'first line' in step


def test_the_agent_and_the_prompt_give_the_same_names():
    agent = (ROOT / 'agents' / 'pre-mortem-review.md').read_text(encoding='utf-8')
    for name in ('.premortem.md`', '.premortem-r<N>.md`', '.series-premortem.md`'):
        assert f'`<spec-stem>{name}' in agent
        assert f'`<spec-stem>{name}' in _prompt_block()
