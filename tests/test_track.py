"""Tests for the `xub.track` module."""

import os
from pathlib import Path

import pytest
from typer.testing import CliRunner

from xub import cli, track
from xub.config import Config
from xub.track import Owner, select, sync

runner = CliRunner()


@pytest.fixture
def owner(tmp_path):
    home = tmp_path / 'home'
    home.mkdir()
    return Owner(os.getuid(), os.getgid(), home)


@pytest.fixture
def tree(owner):
    home = owner.home
    for name in [
        '.config/git/config',
        '.config/foot/foot.ini',
        '.config/foot/cache/blob',
        '.config/other/file',
        '.bashrc',
        'notes.txt',
    ]:
        path = home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)
    (home / '.config/git/link').symlink_to('config')
    return home


def test_select(tree, owner):
    paths = select(
        tree,
        ['~/.config/{git,foot}', '.bash*', '/outside/root', '.config/git'],
        home=owner.home,
    )
    assert [p.as_posix() for p in paths] == [
        '.bashrc',
        '.config/foot',
        '.config/git',
    ]


@pytest.mark.parametrize(
    ('patterns', 'expected'),
    [
        (['**/*.ini'], ['.config/foot/foot.ini']),
        (['missing/*', 'missing'], []),
        (['.config/[!fg]*'], ['.config/other']),
        (
            ['.config/{git/{config,link},other}'],
            [
                '.config/git/config',
                '.config/git/link',
                '.config/other',
            ],
        ),
    ],
)
def test_select_patterns(tree, owner, patterns, expected):
    paths = select(tree, patterns, home=owner.home)
    assert [p.as_posix() for p in paths] == expected


def test_select_does_not_run_commands(tree, owner):
    for name in ['$(touch pwned)', '`touch pwned`', 'a b;touch pwned']:
        (tree / name).write_text('')
    patterns = ['$(touch pwned)', '`touch pwned`', 'a b;touch pwned', '$HOME']
    paths = select(tree, patterns, home=owner.home)
    assert [p.as_posix() for p in paths] == sorted(patterns[:3])
    assert not (tree / 'pwned').exists()
    assert not Path('pwned').exists()


def test_select_rejects_paths_outside_root(tree, tmp_path, owner):
    (tmp_path / 'secret').write_text('')
    assert select(tree, ['../secret'], home=owner.home) == []


def test_select_missing_root(tmp_path, owner):
    with pytest.raises(OSError):
        select(tmp_path / 'missing', ['*'], home=owner.home)


def test_sync_copies_and_skips_unchanged(tree, tmp_path, owner):
    dest = tmp_path / 'tracking' / 'nested' / 'home'
    paths = list(select(tree, ['.config/git', 'notes.txt'], home=owner.home))

    result = sync(tree, dest, paths, owner)
    assert result.copied == [
        '.config/git/config',
        '.config/git/link',
        'notes.txt',
    ]
    assert (dest / '.config/git/config').read_text() == '.config/git/config'
    assert (dest / '.config/git/link').is_symlink()
    assert os.readlink(dest / '.config/git/link') == 'config'
    for path in [dest, *dest.rglob('*')]:
        info = path.lstat()
        assert (info.st_uid, info.st_gid) == (owner.uid, owner.gid)

    result = sync(tree, dest, paths, owner)
    assert result.copied == []
    assert len(result.unchanged) == 3

    (tree / 'notes.txt').write_text('changed')
    result = sync(tree, dest, paths, owner)
    assert result.copied == ['notes.txt']
    assert (dest / 'notes.txt').read_text() == 'changed'


def test_sync_dry_run_writes_nothing(tree, tmp_path, owner):
    dest = tmp_path / 'dest'
    paths = list(select(tree, ['notes.txt'], home=owner.home))
    result = sync(tree, dest, paths, owner, dry_run=True)
    assert result.copied == ['notes.txt']
    assert not dest.exists()


def test_sync_delete(tree, tmp_path, owner):
    dest = tmp_path / 'dest'
    sync(tree, dest, list(select(tree, ['.config'], home=owner.home)), owner)
    (dest / '.git').mkdir()
    (dest / '.git' / 'HEAD').write_text('')

    paths = list(select(tree, ['.config/git'], home=owner.home))
    result = sync(tree, dest, paths, owner, delete=True, dry_run=True)
    assert len(result.removed) == 3
    assert (dest / '.config/other/file').exists()

    result = sync(tree, dest, paths, owner, delete=True)
    assert result.removed == [
        '.config/foot/cache/blob',
        '.config/foot/foot.ini',
        '.config/other/file',
    ]
    assert not (dest / '.config/foot').exists()
    assert (dest / '.git/HEAD').exists()
    assert (dest / '.config/git/config').exists()


def test_sync_filters(tree, tmp_path, owner):
    dest = tmp_path / 'dest'
    paths = select(tree, ['.config'], home=owner.home)
    result = sync(tree, dest, paths, owner, filters=['- cache/', '- /*/other'])
    assert result.copied == [
        '.config/foot/foot.ini',
        '.config/git/config',
        '.config/git/link',
    ]

    result = sync(tree, dest, paths, owner, filters=['- git/'], delete=True)
    assert result.removed == ['.config/git/config', '.config/git/link']
    assert sorted(result.copied) == [
        '.config/foot/cache/blob',
        '.config/other/file',
    ]


def test_sync_invalid_filter(tree, tmp_path, owner):
    paths = select(tree, ['notes.txt'], home=owner.home)
    result = sync(tree, tmp_path / 'dest', paths, owner, filters=['x bad'])
    assert result.copied == []
    assert any('Unknown filter rule' in error for error in result.errors)


def test_sync_names_with_wildcards(tmp_path, owner):
    root = tmp_path / 'root'
    (root / 'a[1]').mkdir(parents=True)
    for name in ['a[1]/x*y', 'a[1]/xzy', '- z', 'w\\z']:
        (root / name).write_text(name)
    paths = [Path('a[1]/x*y'), Path('- z'), Path('w\\z')]
    result = sync(root, tmp_path / 'dest', paths, owner)
    assert result.copied == ['- z', 'a[1]/x*y', 'w\\z']
    assert not (tmp_path / 'dest/a[1]/xzy').exists()


def test_sync_reports_unreadable_files(tree, tmp_path, owner):
    if os.geteuid() == 0:
        pytest.skip("root can read every file")
    (tree / 'notes.txt').chmod(0)
    try:
        result = sync(tree, tmp_path / 'dest', [Path('notes.txt')], owner)
    finally:
        (tree / 'notes.txt').chmod(0o644)
    assert result.copied == []
    assert result.errors and result.errors[0].startswith('notes.txt:')


def test_get_tracking_dir(owner, monkeypatch):
    monkeypatch.setattr(track, 'get_config', Config)
    monkeypatch.setattr(track.socket, 'gethostname', lambda: 'box.local')
    monkeypatch.delenv('TRACKING_DIR', raising=False)
    assert track.get_tracking_dir(owner) == owner.home / 'tracking/box-setup'
    monkeypatch.setenv('TRACKING_DIR', '~/records')
    assert track.get_tracking_dir(owner) == owner.home / 'records'
    monkeypatch.setenv('TRACKING_DIR', '/srv/records')
    assert track.get_tracking_dir(owner) == Path('/srv/records')


def test_get_owner_under_sudo(monkeypatch):
    monkeypatch.setenv('SUDO_UID', str(os.getuid()))
    monkeypatch.setenv('SUDO_GID', '12345')
    owner = track.get_owner()
    assert (owner.uid, owner.gid) == (os.getuid(), 12345)


@pytest.fixture
def cli_env(tree, tmp_path, owner, monkeypatch):
    etc = tmp_path / 'etc'
    (etc / 'NetworkManager').mkdir(parents=True)
    (etc / 'NetworkManager/NetworkManager.conf').write_text('[main]\n')
    (etc / 'fstab').write_text('')
    sources = (
        track.Source('etc', "Track files from /etc.", etc),
        track.Source('home', "Track files from the home directory."),
    )
    config = Config(
        track={
            'etc': {'include': ['NetworkManager']},
            'home': {'include': ['~/.config/git'], 'filter': ['- link']},
        }
    )
    monkeypatch.setattr(track, 'SOURCES', sources)
    monkeypatch.setattr(track, 'get_owner', lambda: owner)
    monkeypatch.setattr(track, '_load_config', lambda owner: config)
    return tmp_path / 'tracking', config


def test_cli_track_all(cli_env):
    dest, _ = cli_env
    result = runner.invoke(cli.app, ['track', '-d', str(dest)])
    assert result.exit_code == 0, result.output
    assert 'copied etc/NetworkManager/NetworkManager.conf' in result.output
    assert 'copied home/.config/git/config' in result.output
    assert (dest / 'etc/NetworkManager/NetworkManager.conf').exists()
    assert not (dest / 'etc/fstab').exists()
    assert not (dest / 'home/.config/git/link').exists()


def test_cli_track_one_source_dry_run(cli_env):
    dest, _ = cli_env
    result = runner.invoke(cli.app, ['track', '-d', str(dest), '-n', 'home'])
    assert result.exit_code == 0, result.output
    assert 'home: would copy 1' in result.output
    assert 'etc' not in result.output
    assert not dest.exists()


def test_cli_track_without_include(cli_env):
    dest, config = cli_env
    config.track.etc.include = []
    result = runner.invoke(cli.app, ['track', '-d', str(dest), 'etc'])
    assert result.exit_code == 0
    assert 'nothing to track' in result.output


def test_cli_track_invalid_filter(cli_env):
    dest, config = cli_env
    config.track.home.filter = ['x bad']
    result = runner.invoke(cli.app, ['track', '-d', str(dest), 'home'])
    assert result.exit_code == 1
    assert 'Unknown filter rule' in result.output
