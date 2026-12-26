"""Labels merged over the defaults, and the paths and offsets the store refuses."""

import json
from pathlib import Path

import pytest

from keel import work_register_store as store


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / 'home'
    folder.mkdir()
    monkeypatch.setenv('HOME', str(folder))
    monkeypatch.setenv('USERPROFILE', str(folder))
    for name in ('KEEL_WORK_REGISTER', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME'):
        monkeypatch.delenv(name, raising=False)
    return folder


def _rules_file(root: Path, body: str) -> Path:
    path = root / 'register.toml'
    path.write_text(f'schema = "work-register-rules/v1"\n{body}', encoding='utf-8')
    return path


@pytest.fixture
def labels(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        store, 'DEFAULT_LABELS', {'now': 'Now', 'earlier': '{count} earlier: `{command}`.'}
    )


@pytest.mark.usefixtures('labels')
def test_a_label_the_file_sets_replaces_its_default_and_the_others_stay(tmp_path: Path) -> None:
    _rules_file(tmp_path, '[page.labels]\nearlier = "`{command}`: mais {count}."\n')
    assert store.read_rules(tmp_path).page.labels == {
        'now': 'Now',
        'earlier': '`{command}`: mais {count}.',
    }


@pytest.mark.usefixtures('labels')
def test_a_label_may_leave_a_placeholder_out(tmp_path: Path) -> None:
    _rules_file(tmp_path, '[page.labels]\nearlier = "mais {count}, {{sic}}"\n')
    assert store.read_rules(tmp_path).page.labels['earlier'] == 'mais {count}, {{sic}}'


@pytest.mark.usefixtures('labels')
@pytest.mark.parametrize(
    'text', ['{total}', '{}', '{count', '{count.real}', '{count:d}', '{count!r}', '{count:{x}}']
)
def test_a_label_its_default_could_not_fill_is_refused(tmp_path: Path, text: str) -> None:
    path = _rules_file(tmp_path, f'[page.labels]\nearlier = {json.dumps(text)}\n')
    with pytest.raises(store.WorkRegisterError) as caught:
        store.read_rules(tmp_path)
    assert str(path) in str(caught.value)
    assert 'page.labels.earlier' in str(caught.value)


@pytest.mark.usefixtures('labels')
def test_a_label_that_is_not_a_string_is_refused(tmp_path: Path) -> None:
    _rules_file(tmp_path, '[page.labels]\nnow = 3\n')
    with pytest.raises(store.WorkRegisterError, match=r'page\.labels\.now'):
        store.read_rules(tmp_path)


@pytest.mark.parametrize('offset', ['+99:00', '+24:00', '-03:60', '+00:00\\n'])
def test_an_offset_out_of_range_is_refused(tmp_path: Path, offset: str) -> None:
    _rules_file(tmp_path, f'[page]\nutc_offset = "{offset}"\n')
    with pytest.raises(store.WorkRegisterError, match='utc_offset'):
        store.read_rules(tmp_path)


def test_a_rules_file_may_start_with_a_byte_order_mark(tmp_path: Path) -> None:
    path = _rules_file(tmp_path, '[page]\nquiet_days = 2\n')
    path.write_bytes(b'\xef\xbb\xbf' + path.read_bytes())
    assert store.read_rules(tmp_path).page.quiet_days == 2


def test_a_rules_file_that_cannot_be_opened_is_not_an_absent_one(tmp_path: Path) -> None:
    (tmp_path / 'register.toml').mkdir()
    with pytest.raises(store.WorkRegisterError, match=r'register\.toml'):
        store.read_rules(tmp_path)


@pytest.mark.parametrize('name', ['XDG_CONFIG_HOME', 'XDG_DATA_HOME'])
def test_a_relative_folder_in_an_xdg_variable_is_refused(
    home: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setenv(name, 'config')
    with pytest.raises(store.WorkRegisterError, match=name):
        store.resolve_root()


def test_the_home_folder_of_another_account_is_refused(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv('KEEL_WORK_REGISTER', '~another/register')
    with pytest.raises(store.WorkRegisterError, match='KEEL_WORK_REGISTER'):
        store.resolve_root()


def test_an_account_with_no_home_folder_is_told_so(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_home() -> Path:
        raise RuntimeError('Could not determine home directory.')

    monkeypatch.setattr(Path, 'home', no_home)
    with pytest.raises(store.WorkRegisterError, match='home folder'):
        store.resolve_root()


def test_off_is_told_apart_from_a_defect(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('KEEL_WORK_REGISTER', 'off')
    with pytest.raises(store.WorkRegisterOffError):
        store.resolve_root()
    monkeypatch.setenv('KEEL_WORK_REGISTER', 'register')
    with pytest.raises(store.WorkRegisterError) as caught:
        store.resolve_root()
    assert not isinstance(caught.value, store.WorkRegisterOffError)
