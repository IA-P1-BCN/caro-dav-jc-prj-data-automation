"""T02 setup safety checks; do not install packages or modify real environments.

David Lafuente (@davidlafuentem), assisted by OpenCode.
"""

import sys

import pytest

from tools import bootstrap


def prepare(monkeypatch, tmp_path):
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    monkeypatch.setattr(sys, 'argv', ['bootstrap.py', '--group', 'dev'])


def test_wrong_python_does_not_create_environment(monkeypatch, tmp_path):
    prepare(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, 'version_info', (3, 13))
    with pytest.raises(SystemExit, match='Python 3.12'):
        bootstrap.main()
    assert not (tmp_path / '.venv').exists()


def test_existing_non_environment_is_preserved(monkeypatch, tmp_path):
    prepare(monkeypatch, tmp_path)
    folder = tmp_path / '.venv'
    folder.mkdir()
    sentinel = folder / 'user-file.txt'
    sentinel.write_text('keep me', encoding='utf-8')
    with pytest.raises(SystemExit, match='not a valid environment'):
        bootstrap.main()
    assert sentinel.read_text(encoding='utf-8') == 'keep me'


def test_existing_incompatible_environment_is_not_recreated(monkeypatch, tmp_path):
    prepare(monkeypatch, tmp_path)
    folder = tmp_path / '.venv'
    (folder / 'pyvenv.cfg').parent.mkdir()
    (folder / 'pyvenv.cfg').write_text('synthetic', encoding='utf-8')
    python = folder / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')
    python.parent.mkdir()
    python.write_text('synthetic interpreter placeholder', encoding='utf-8')
    monkeypatch.setattr(bootstrap.subprocess, 'check_output', lambda *args, **kwargs: '3.13\n')
    with pytest.raises(SystemExit, match='another Python version'):
        bootstrap.main()
    assert python.read_text(encoding='utf-8') == 'synthetic interpreter placeholder'
