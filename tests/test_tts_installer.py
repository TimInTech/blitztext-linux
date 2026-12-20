"""Piper one-click setup: downloads, cancel, partial files, no network."""
from __future__ import annotations

import io
from pathlib import Path

import pytest

from app import tts_installer as ti


class _Resp(io.BytesIO):
    def __init__(self, data: bytes, length=None):
        super().__init__(data)
        n = len(data) if length is None else length
        self.headers = {"Content-Length": str(n)}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _opener(data: bytes = b"x" * 1000, length=None):
    def opener(url, timeout=0):
        return _Resp(data, length)
    return opener


def test_download_writes_both_files_atomically(tmp_path):
    path = ti.download_voice(ti.DEFAULT_VOICE, tmp_path, lambda: False, opener=_opener())
    assert path == tmp_path / "de_DE-thorsten-medium.onnx"
    assert ti.voice_installed(tmp_path)
    assert not list(tmp_path.glob("*.part"))


def test_download_is_skipped_when_voice_exists(tmp_path):
    ti.download_voice(ti.DEFAULT_VOICE, tmp_path, lambda: False, opener=_opener())

    def boom(*a, **k):
        raise AssertionError("must not download again")

    ti.download_voice(ti.DEFAULT_VOICE, tmp_path, lambda: False, opener=boom)


def test_cancel_removes_partial_file(tmp_path):
    with pytest.raises(ti.InstallCancelled):
        ti.download_voice(ti.DEFAULT_VOICE, tmp_path, lambda: True, opener=_opener())
    assert list(tmp_path.iterdir()) == []


def test_incomplete_download_is_rejected(tmp_path):
    with pytest.raises(ti.InstallError):
        ti.download_voice(ti.DEFAULT_VOICE, tmp_path, lambda: False, opener=_opener(b"abc", length=10))
    assert list(tmp_path.iterdir()) == []


def test_network_error_becomes_install_error(tmp_path):
    def opener(url, timeout=0):
        raise OSError("offline")

    with pytest.raises(ti.InstallError):
        ti.download_voice(ti.DEFAULT_VOICE, tmp_path, lambda: False, opener=opener)
    assert list(tmp_path.iterdir()) == []


def test_progress_is_reported(tmp_path):
    seen = []
    ti.download_voice(ti.DEFAULT_VOICE, tmp_path, lambda: False,
                      lambda step, done, total: seen.append((step, done, total)), opener=_opener())
    assert seen and seen[-1][1] == seen[-1][2] == 1000


def test_install_all_skips_what_exists(tmp_path, monkeypatch):
    venv = tmp_path / ".venv" / "bin"
    venv.mkdir(parents=True)
    (venv / "python").write_text("")
    (venv / "piper").write_text("")
    ti.download_voice(ti.DEFAULT_VOICE, tmp_path / "v", lambda: False, opener=_opener())
    monkeypatch.setattr(ti, "install_piper_package", lambda *a, **k: pytest.fail("pip must not run"))
    ti.install_all(str(venv / "python"), tmp_path / "v", lambda: False, opener=_opener())


def test_pip_without_venv_is_a_clear_error(tmp_path):
    with pytest.raises(ti.InstallError):
        ti.install_piper_package(str(tmp_path / "missing" / "python"), lambda: False)
