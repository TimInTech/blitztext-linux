"""Qt-free tests for storing a pasted API key in secrets.env."""
from __future__ import annotations

import os
import stat

import pytest

from app import secret_store

KEY = "sk-" + "test-" + "0123456789abcdef"


def test_write_creates_private_file_and_sets_environment(tmp_path, monkeypatch):
    monkeypatch.delenv("TEST_KEY_ENV", raising=False)
    path = secret_store.write_secret("test_key_env", KEY, tmp_path / "cfg")
    assert path.read_text(encoding="utf-8") == f"TEST_KEY_ENV='{KEY}'\n"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert os.environ["TEST_KEY_ENV"] == KEY
    monkeypatch.delenv("TEST_KEY_ENV")


def test_write_replaces_only_its_own_line(tmp_path, monkeypatch):
    monkeypatch.setenv("TEST_KEY_ENV", "")
    path = tmp_path / "secrets.env"
    path.write_text("OTHER='keep-me'\nexport TEST_KEY_ENV='old'\n", encoding="utf-8")
    path.chmod(0o600)
    secret_store.write_secret("TEST_KEY_ENV", KEY, tmp_path)
    assert path.read_text(encoding="utf-8").splitlines() == ["OTHER='keep-me'", f"TEST_KEY_ENV='{KEY}'"]
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.parametrize("value", ["short", "has space 12345678", "quote'12345678", "new\nline12345678", "dollar$12345678"])
def test_unsafe_values_are_rejected_without_echoing_them(tmp_path, value):
    with pytest.raises(secret_store.SecretError) as info:
        secret_store.write_secret("TEST_KEY_ENV", value, tmp_path)
    assert value.strip() not in str(info.value) or len(value.strip()) < 8
    assert not (tmp_path / "secrets.env").exists()


def test_invalid_name_and_symlink_are_rejected(tmp_path):
    with pytest.raises(secret_store.SecretError):
        secret_store.write_secret("bad-name", KEY, tmp_path)
    target = tmp_path / "elsewhere"
    target.write_text("x", encoding="utf-8")
    (tmp_path / "secrets.env").symlink_to(target)
    with pytest.raises(secret_store.SecretError):
        secret_store.write_secret("TEST_KEY_ENV", KEY, tmp_path)
    assert target.read_text(encoding="utf-8") == "x"


def test_pasted_key_is_distinguished_from_a_variable_name():
    assert secret_store.looks_like_key(KEY)
    assert not secret_store.looks_like_key("OPENROUTER_API_KEY")
    assert not secret_store.looks_like_key("openai_api_key")
