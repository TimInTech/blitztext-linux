import os

import pytest

from app.safe_paths import trusted_env_dir


@pytest.mark.parametrize("value", ["", "relative/dir", "/a/../b", "/a\nb"])
def test_rejects_unsafe_values(monkeypatch, value):
    monkeypatch.setenv("BT_TEST_DIR", value)
    assert trusted_env_dir("BT_TEST_DIR") is None


def test_unset_variable_is_rejected(monkeypatch):
    monkeypatch.delenv("BT_TEST_DIR", raising=False)
    assert trusted_env_dir("BT_TEST_DIR") is None


def test_accepts_own_private_directory_and_missing_path(monkeypatch, tmp_path):
    monkeypatch.setenv("BT_TEST_DIR", str(tmp_path))
    assert trusted_env_dir("BT_TEST_DIR") == tmp_path.resolve()
    monkeypatch.setenv("BT_TEST_DIR", str(tmp_path / "new"))
    assert trusted_env_dir("BT_TEST_DIR") == tmp_path / "new"


def test_rejects_group_or_world_writable_directory(monkeypatch, tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir()
    os.chmod(shared, 0o777)
    monkeypatch.setenv("BT_TEST_DIR", str(shared))
    assert trusted_env_dir("BT_TEST_DIR") is None


def test_rejects_regular_file(monkeypatch, tmp_path):
    target = tmp_path / "file"
    target.write_text("x")
    monkeypatch.setenv("BT_TEST_DIR", str(target))
    assert trusted_env_dir("BT_TEST_DIR") is None
