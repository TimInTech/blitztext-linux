"""Tests for the settings export/import (Qt-free)."""
import json
import stat

import pytest

from app import __version__
from app.config import BlitztextConfig
from app.settings_transfer import (
    SCHEMA_VERSION,
    SettingsImportError,
    apply_import,
    export_settings,
    read_import,
    write_export,
)

# Assembled from parts so that the repository's secret scan stays quiet.
FAKE_KEY = "sk-" + "a1B2c3D4" * 4


def _config(tmp_path, name, data=None):
    folder = tmp_path / name
    folder.mkdir()
    if data is not None:
        (folder / "config.json").write_text(json.dumps(data), encoding="utf-8")
    return BlitztextConfig(config_dir=folder)


def _export(data):
    return {"schema_version": SCHEMA_VERSION, "config": data}


def test_export_contains_metadata(tmp_path):
    data = export_settings(_config(tmp_path, "a"))
    assert data["schema_version"] == SCHEMA_VERSION
    assert data["app_version"] == __version__
    assert data["exported_at"]


def test_export_never_contains_key_values(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", FAKE_KEY)
    source = _config(tmp_path, "a", {
        "openai_api_key": FAKE_KEY,
        "my_token": "plain-value",
        "compose_signature_text": FAKE_KEY,
        "workflows": {"custom_terms": [FAKE_KEY, "n8n"], "api_key": "plain-value"},
        "features": {
            "agent_profiles": [
                {"name": "x", "env": {"SERVICE_TOKEN": "plain-value", "CODEX_HOME": "/srv/codex"}}
            ],
        },
    })
    data = export_settings(source)
    text = json.dumps(data)
    assert FAKE_KEY not in text
    assert "plain-value" not in text
    assert "openai_api_key" not in data["config"]
    assert data["config"]["openai_api_key_env"] == "OPENAI_API_KEY"
    assert data["config"]["workflows"]["custom_terms"] == ["n8n"]
    assert data["config"]["features"]["agent_profiles"][0]["env"] == {"CODEX_HOME": "/srv/codex"}


def test_write_export_is_private(tmp_path):
    path = tmp_path / "export.json"
    path.write_text("old", encoding="utf-8")
    path.chmod(0o644)
    write_export(export_settings(_config(tmp_path, "a")), path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert read_import(path)["schema_version"] == SCHEMA_VERSION
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a", "export.json"]


@pytest.mark.parametrize("source_data", [
    {},
    {
        "model": "small",
        "language": "auto",
        "hotkey_mode": "toggle",
        "llm_provider": "openrouter",
        "llm_base_url": "https://openrouter.ai/api/v1",
        "openai_api_key_env": "OPENROUTER_API_KEY",
        "tts_speed": 1.5,
        "autopaste": False,
        "notes_folder": "/srv/notes",
        "workflows": {
            "custom_terms": ["n8n"],
            "replacements": [{"spoken": "n acht n", "written": "n8n"}],
        },
        "features": {"prompt_modes": ["open"], "active_collection": "Blitztext"},
    },
    {"openai_api_key_env": "MY_OPENAI_VAR"},
    {"tts_openai_api_key_env": "MY_TTS_VAR"},
])
def test_round_trip(tmp_path, source_data):
    source = _config(tmp_path, "a", source_data)
    target = _config(tmp_path, "b", {"model": "tiny", "tts_openai_api_key_env": "OTHER_VAR"})
    path = tmp_path / "export.json"
    write_export(export_settings(source), path)

    skipped = apply_import(target, read_import(path))

    assert skipped == []
    assert target.as_dict() == source.as_dict()
    assert target.tts_openai_api_key_env == source.tts_openai_api_key_env
    target.save()
    reloaded = BlitztextConfig(config_dir=target.config_dir)
    assert reloaded.tts_openai_api_key_env == source.tts_openai_api_key_env


@pytest.mark.parametrize("version", [None, 0, 2, "1", True])
def test_wrong_schema_version_is_rejected(tmp_path, version):
    data = {"schema_version": version, "config": {"model": "small"}}
    path = tmp_path / "x.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(SettingsImportError):
        read_import(path)
    target = _config(tmp_path, "b")
    with pytest.raises(SettingsImportError):
        apply_import(target, data)
    assert target.model == "base"


@pytest.mark.parametrize("content", ["not json", "[]", '{"schema_version": 1}'])
def test_unusable_files_are_rejected(tmp_path, content):
    path = tmp_path / "x.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(SettingsImportError):
        read_import(path)


def test_unknown_secret_and_invalid_values_are_skipped(tmp_path):
    target = _config(tmp_path, "b", {
        "model": "small",
        "audio_device": "mic",
        "hotkey_mode": "hold",
        "llm_base_url": "https://example.com/v1",
        "features": {"prompt_target": "codex", "snippets_source": "vault"},
    })
    skipped = apply_import(target, _export({
        "openai_api_key": FAKE_KEY,
        "bogus": 1,
        "model": "huge",
        "audio_device": 5,
        "hotkey_mode": "sometimes",
        "llm_base_url": "http://example.com",
        "autopaste": False,
        "features": {"snippets_source": "cloud", "nope": 1},
    }))
    assert set(skipped) == {
        "openai_api_key", "bogus", "model", "audio_device", "hotkey_mode",
        "llm_base_url", "features.snippets_source", "features.nope",
    }
    assert target.model == "small"
    assert target.audio_device == "mic"
    assert target.hotkey_mode == "hold"
    assert target.llm_base_url == "https://example.com/v1"
    assert target.autopaste is False
    assert target.features["prompt_target"] == "codex"
    assert target.features["snippets_source"] == "vault"
    target.save()
    assert FAKE_KEY not in target.config_file.read_text(encoding="utf-8")


def test_machine_specific_values_are_marked_for_review(tmp_path):
    target = _config(tmp_path, "b")
    result = apply_import(target, _export({
        "notes_folder": "/srv/notes",
        "audio_device": "mic",
        "model": "small",
        "features": {"collections_vault_dir": "/srv/vault"},
    }))
    assert result == []
    assert result.review == ["notes_folder", "audio_device", "features.collections_vault_dir"]
    assert target.notes_folder == "/srv/notes"


def test_import_does_not_write_the_config_file(tmp_path):
    target = _config(tmp_path, "b")
    apply_import(target, _export({"model": "small"}))
    assert not target.config_file.exists()
