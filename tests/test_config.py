"""Tests for the `xub.config` module."""

import os

import pytest
from hypothesis import given
from hypothesis import strategies as st

from xub import config as config_module
from xub.config import (
    Config,
    ConfigError,
    find_project_root,
    load,
    read_dotenv,
)


def test_attribute_access_is_recursive():
    cfg = Config({'log-level': 'info', 'track': {'max-depth': 2}})
    assert isinstance(cfg, dict)
    assert cfg.log_level == 'info'
    assert isinstance(cfg.track, Config)
    assert cfg.track.max_depth == 2
    assert cfg['track']['max-depth'] == 2


def test_mappings_inside_sequences_are_wrapped():
    cfg = Config(entries=[{'a-b': 1}], pair=({'c': 2}, 3))
    assert cfg.entries[0].a_b == 1
    assert cfg.pair[0].c == 2


def test_assignment_wraps_and_reuses_hyphenated_key():
    cfg = Config({'dry-run': False})
    cfg.dry_run = True
    assert cfg == {'dry-run': True}
    cfg.nested = {'x-y': 1}
    cfg.update(more={'z': 2})
    cfg.setdefault('other', {'w': 3})
    assert cfg.nested.x_y == 1 and cfg.more.z == 2 and cfg.other.w == 3
    del cfg.dry_run
    assert 'dry-run' not in cfg


def test_merge_operators_return_config():
    cfg = Config(a=1) | {'b': {'c': 2}}
    assert isinstance(cfg, Config) and cfg.b.c == 2
    cfg |= {'d': {'e': 3}}
    assert cfg.d.e == 3


def test_missing_attribute_and_dir():
    cfg = Config({'some-key': 1})
    with pytest.raises(AttributeError):
        _ = cfg.missing
    assert 'some_key' in dir(cfg)


@given(
    st.dictionaries(
        st.from_regex(r'[a-z][a-z0-9-]{0,8}', fullmatch=True), st.integers()
    )
)
def test_attributes_match_keys(data):
    cfg = Config(data)
    assert cfg == data
    for key, value in data.items():
        # Hyphenated keys may collide with literal ones; check the lookup is
        # consistent with one of them.
        assert getattr(cfg, key.replace('-', '_')) in data.values()
        assert cfg[key] == value


@pytest.fixture
def config_dir(tmp_path):
    directory = tmp_path / 'xub'
    directory.mkdir()
    (directory / 'config').write_text("name = 'main'\n[log]\nlevel = 'info'\n")
    (directory / 'track').write_text(
        "include = ['~/.config/{git,foot}']\nexclude = ['.*\\.cache']\n"
    )
    (directory / 'my-tool').write_text("enabled = true\n")
    (directory / '.hidden').write_text("not toml at all")
    (directory / 'subdir').mkdir()
    return directory


def test_load_config_dir(config_dir, tmp_path):
    cfg = load(config_dir, tmp_path / 'none', export=False)
    assert cfg.name == 'main'
    assert cfg.log.level == 'info'
    assert cfg.track.include == ['~/.config/{git,foot}']
    assert cfg.track.exclude == ['.*\\.cache']
    assert cfg.my_tool.enabled is True
    assert set(cfg) == {'name', 'log', 'track', 'my-tool'}


def test_load_missing_dir(tmp_path):
    assert load(tmp_path / 'missing', tmp_path, export=False) == {}


def test_load_invalid_toml(config_dir, tmp_path):
    (config_dir / 'broken').write_text("= nope")
    with pytest.raises(ConfigError, match='broken'):
        load(config_dir, tmp_path, export=False)


def test_read_dotenv(tmp_path):
    path = tmp_path / '.env'
    path.write_text(
        "# comment\n"
        "\n"
        "PLAIN=value # trailing comment\n"
        "export EXPORTED=1\n"
        "SINGLE='a # b\\n'\n"
        'DOUBLE="line\\nnext é"\n'
        "EMPTY=\n"
        "  SPACED = x y  \n"
    )
    assert read_dotenv(path) == {
        'PLAIN': 'value',
        'EXPORTED': '1',
        'SINGLE': 'a # b\\n',
        'DOUBLE': 'line\nnext é',
        'EMPTY': '',
        'SPACED': 'x y',
    }


def test_read_dotenv_skips_invalid_lines(tmp_path):
    path = tmp_path / '.env'
    path.write_text("A=1\nnot a variable\nBARE\nREF=${HOME}\n")
    assert read_dotenv(path) == {'A': '1', 'BARE': '', 'REF': '${HOME}'}


def test_dotenv_precedence_and_export(config_dir, tmp_path, monkeypatch):
    root = tmp_path / 'project'
    root.mkdir()
    (root / '.env').write_text("name=from-env\nXUB_A=env\nXUB_B=env\n")
    monkeypatch.delenv('XUB_A', raising=False)
    monkeypatch.delenv('XUB_B', raising=False)
    monkeypatch.setenv('XUB_C', 'process')
    (root / '.env.local').write_text("XUB_B=local\nXUB_C=local\n")

    cfg = load(config_dir, root)
    assert cfg.name == 'from-env'
    assert cfg.XUB_A == 'env' and cfg.XUB_B == 'local' and cfg.XUB_C == 'local'
    assert os.environ['XUB_A'] == 'env'
    assert os.environ['XUB_B'] == 'local'
    assert os.environ['XUB_C'] == 'process'


def test_load_without_export(tmp_path, monkeypatch):
    (tmp_path / '.env').write_text("XUB_NOT_EXPORTED=1\n")
    monkeypatch.delenv('XUB_NOT_EXPORTED', raising=False)
    cfg = load(tmp_path / 'missing', tmp_path, export=False)
    assert cfg.XUB_NOT_EXPORTED == '1'
    assert 'XUB_NOT_EXPORTED' not in os.environ


def test_find_project_root(tmp_path):
    root = tmp_path / 'project'
    nested = root / 'a' / 'b'
    nested.mkdir(parents=True)
    (root / 'pyproject.toml').write_text('')
    assert find_project_root(nested) == root.resolve()


def test_find_project_root_defaults_to_cwd(tmp_path, monkeypatch):
    (tmp_path / '.git').mkdir()
    monkeypatch.chdir(tmp_path)
    assert find_project_root() == tmp_path.resolve()


def test_module_attribute_is_cached(config_dir, tmp_path, monkeypatch):
    monkeypatch.setattr(config_module, 'CONFIG_DIR', config_dir)
    monkeypatch.chdir(tmp_path)
    config_module.get_config.cache_clear()
    try:
        from xub.config import config

        assert config.track.include == ['~/.config/{git,foot}']
        assert config_module.config is config
    finally:
        config_module.get_config.cache_clear()
    with pytest.raises(AttributeError):
        _ = config_module.missing
