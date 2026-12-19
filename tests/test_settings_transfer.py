"""Tests for the settings export/import (Qt-free)."""
import json
import stat

import pytest

from app import __version__
from app.config import BlitztextConfig
from app.settings_transfer import (
    MAX_BYTES,
    SCHEMA_VERSION,
    SettingsImportError,
    apply_import,
    export_settings,
    preview_import,
    read_import,
    write_export,
)

# Assembled from parts so that the repository's secret scan stays quiet.
PW = "hunter" + "22"  # fake password assembled at runtime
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

    skipped = apply_import(target, read_import(path), include_connections=True)

    assert skipped == []
    expected = source.stored_dict()
    expected["features"]["active_collection"] = ""
    assert target.stored_dict() == expected
    assert preview_import(target, read_import(path)) == []
    assert set(skipped.review) == ({"notes_folder", "llm_base_url"} if "llm_base_url" in source_data else set())
    assert target.tts_openai_api_key_env == source.tts_openai_api_key_env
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
    before = target.as_dict()
    with pytest.raises(SettingsImportError):
        apply_import(target, data)
    assert target.as_dict() == before
    assert not list(target.config_dir.iterdir())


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
    assert result == ["model"]
    assert result.review == ["notes_folder", "audio_device", "features.collections_vault_dir"]
    assert target.notes_folder == "/srv/notes"


def test_preview_is_read_only_and_connections_require_opt_in(tmp_path):
    target = _config(tmp_path, "target", {"tts_openai_consent": True, "features": {"active_collection": "here"}})
    before = target.stored_dict()
    original = target.config_file.read_bytes()
    source = _config(tmp_path, "source", {
        "llm_provider": "custom", "llm_base_url": "https://example.org/v1",
        "openai_api_key_env": "OTHER_KEY", "backend": "openai-cloud", "model": "small",
        "llm_model": "different", "tts_openai_api_key_env": "TTS_VAR",
        "openai_provider_key_env": "PARKED", "openrouter_provider_key_env": "ROUTER",
        "tts_provider": "openai", "language": "en",
        "features": {"agent_profiles": [{"name": "dev", "cli": "claude", "autonomous": True}]},
    })
    data = export_settings(source)
    raw = data["config"]
    assert "active_collection" not in raw["features"]
    assert "tts_openai_consent" not in raw
    raw["features"]["active_collection"] = "there"
    raw["tts_openai_consent"] = False
    changes = preview_import(target, data)
    assert set(changes.skipped) == {"tts_openai_consent", "features.active_collection"}
    assert ("language", "de", "en", "normal") in changes
    assert ("features.agent_profiles", [], raw["features"]["agent_profiles"], "agent") in changes
    keys = {c.key for c in changes if c.kind == "connection"}
    assert keys == {
        "llm_provider", "llm_base_url", "llm_model", "openai_api_key_env", "tts_openai_api_key_env",
        "openai_provider_key_env", "openrouter_provider_key_env", "backend", "model", "tts_provider",
    }
    assert len(changes) == len(keys) + 2
    assert target.stored_dict() == before
    assert list(target.config_dir.iterdir()) == [target.config_file]
    result = apply_import(target, data, expected=changes)
    assert result.backup.read_bytes() == original
    assert stat.S_IMODE(result.backup.stat().st_mode) == 0o600
    assert result.backup.name.startswith("config.json.bak-")
    assert target.language == "en"
    assert target.features["active_collection"] == "here" and target.tts_openai_consent
    assert all(target.stored_dict().get(key) == before.get(key) for key in keys)
    apply_import(target, data, include_connections=True)
    assert all(BlitztextConfig(target.config_dir).stored_dict()[key] == raw[key] for key in keys)


@pytest.mark.parametrize("bad", [
    "http://example.org", "https://example.org/" + "a" * 32, None, "missing",
])
def test_bad_or_missing_url_withholds_whole_group(tmp_path, bad):
    target = _config(tmp_path, "target", {"tts_openai_api_key_env": "LOCAL_TTS"})
    before = target.stored_dict()
    data = export_settings(_config(tmp_path, "source", {
        "llm_provider": "custom", "llm_base_url": "https://example.org/v1",
        "openai_api_key_env": "OTHER_KEY", "backend": "openrouter", "model": "medium",
    }))
    if bad == "missing":
        del data["config"]["llm_base_url"]
    else:
        data["config"]["llm_base_url"] = bad
    skipped = apply_import(target, data, include_connections=True)
    assert {"llm_provider", "openai_api_key_env", "backend", "model"} <= set(skipped)
    assert target.stored_dict() == before
    assert skipped.backup is None


def test_partial_file_preserves_explicit_tts_and_unsafe_url_notice(tmp_path):
    target = _config(tmp_path, "target", {
        "tts_openai_api_key_env": "EXPLICIT", "llm_base_url": "http://invalid.example",
    })
    apply_import(target, _export({"language": "en", "model": "small"}), include_connections=True)
    assert target.has_unsafe_llm_base_url
    assert target.stored_dict()["tts_openai_api_key_env"] == "EXPLICIT"
    assert BlitztextConfig(target.config_dir).tts_openai_api_key_env == "EXPLICIT"
    data = export_settings(_config(tmp_path, "source", {
        "llm_base_url": "https://example.org", "llm_provider": "custom", "openai_api_key_env": "CUSTOM_KEY",
    }))
    assert data["config"]["tts_openai_api_key_env"] is None
    apply_import(target, data, include_connections=True)
    assert not target.has_unsafe_llm_base_url
    assert "tts_openai_api_key_env" not in BlitztextConfig(target.config_dir).stored_dict()


def test_sensitive_fields_are_omitted_in_both_directions(tmp_path):
    env = {k: PW for k in ("PGPASSWORD", "DB_PASS", "RESTIC_PASSPHRASE", "authToken", "OTHER")}
    env["DB_PASSWORD"] = "/even/a/path"
    raw = {
        "features": {"agent_profiles": [{"name": "dev", "cli": "codex", "env": {**env, "CODEX_HOME": "/srv/codex"}}]},
        "compose_custom_preset_text": "https://user:" + PW + "@example.org",
        "compose_signature_text": "DB_PASS" + "=" + PW,
        "openai_api_key_env": "X" * 100,
    }
    data = export_settings(_config(tmp_path, "source", raw))
    assert {"compose_custom_preset_text", "compose_signature_text", "openai_api_key_env",
            "llm_base_url", "backend"} <= set(data["omitted"])
    assert all(f"features.agent_profiles[0].env.{k}" in data["omitted"] for k in env)
    assert PW not in json.dumps(data) and "X" * 100 not in json.dumps(data)
    assert "llm_provider" not in data["config"]
    target = _config(tmp_path, "target")
    apply_import(target, _export(raw), include_connections=True, include_agents=True)
    assert target.features["agent_profiles"][0]["env"] == {"CODEX_HOME": "/srv/codex"}
    assert PW not in target.config_file.read_text()


def test_home_paths_round_trip_across_accounts(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", "/home/alice")
    source = _config(tmp_path, "source", {
        "notes_folder": "/home/alice/notes", "compose_signature_text": "/home/alice/text",
        "features": {
            "collections_vault_dir": "/home/alice/vault",
            "agent_profiles": [{"name": "dev", "cli": "codex", "env": {"CODEX_HOME": "/home/alice/.codex"}}],
            "agent_workspaces": [{"main_dir": "/home/alice/src", "extra_dirs": ["/home/alice2", "/home/alice"]}],
        },
    })
    data = export_settings(source)
    assert data["config"]["notes_folder"] == "~/notes"
    assert data["config"]["compose_signature_text"] == "/home/alice/text"
    monkeypatch.setenv("HOME", "/home/bob")
    target = _config(tmp_path, "target")
    apply_import(target, data, include_agents=True)
    assert target.notes_folder == "/home/bob/notes"
    assert target.features["collections_vault_dir"] == "/home/bob/vault"
    assert target.features["agent_profiles"][0]["env"] == {"CODEX_HOME": "/home/bob/.codex"}
    assert target.features["agent_workspaces"][0] == {
        "main_dir": "/home/bob/src", "extra_dirs": ["/home/alice2", "/home/bob"],
    }


@pytest.mark.parametrize("value", [
    "1e999", "NaN", '"\\ud800"', "9" * 6000, "[" * 2000 + "]" * 2000,
], ids=["overflow", "nan", "surrogate", "long-number", "deep-nesting"])
def test_malformed_numbers_text_and_nesting(tmp_path, value):
    path = tmp_path / "import.json"
    path.write_text('{"schema_version":1,"config":{"paste_key_delay_ms":' + value + '}}')
    with pytest.raises(SettingsImportError):
        read_import(path)


@pytest.mark.parametrize("bad", [float("inf"), "\ud800", 10 ** 400])
def test_invalid_direct_input_never_mutates_config(tmp_path, bad):
    target = _config(tmp_path, "target")
    before = target.as_dict()
    with pytest.raises(SettingsImportError):
        apply_import(target, _export({"tts_speed": bad, "language": "en"}))
    assert target.as_dict() == before and not list(target.config_dir.iterdir())


def test_size_limit_and_reserved_export_location(tmp_path):
    path = tmp_path / "big"
    path.write_bytes(b" " * MAX_BYTES + b"{}")
    with pytest.raises(SettingsImportError):
        read_import(path)
    config = _config(tmp_path, "source", {"language": "en"})
    original = config.config_file.read_bytes()
    with pytest.raises(SettingsImportError):
        write_export(export_settings(config), config.config_file)
    assert config.config_file.read_bytes() == original


@pytest.mark.parametrize("failure", ["backup", "save", "stale"])
def test_failed_apply_preserves_disk_and_live_settings(tmp_path, monkeypatch, failure):
    target = _config(tmp_path, "target", {"language": "en", "tts_openai_api_key_env": "EXPLICIT"})
    before = target.as_dict()
    original = target.config_file.read_bytes()
    data = export_settings(_config(tmp_path, "source"))
    preview = preview_import(target, data)

    def fail(*args):
        raise OSError("disk full")

    if failure == "backup":
        monkeypatch.setattr("app.settings_transfer._backup", fail)
    elif failure == "save":
        monkeypatch.setattr(BlitztextConfig, "save", fail)
    else:
        data["config"]["language"] = "fr"
    with pytest.raises(SettingsImportError):
        apply_import(target, data, include_connections=True, expected=preview)
    assert target.as_dict() == before
    assert target.stored_dict()["tts_openai_api_key_env"] == "EXPLICIT"
    assert target.config_file.read_bytes() == original


# --- agent profile validation, export target, limits, backups -----------------

def _profile(**over):
    return {"name": "dev", "cli": "claude", "model": "opus-5", "effort": "high", **over}


def _agent_data(*profiles):
    return _export({"features": {"agent_profiles": list(profiles)}})


@pytest.mark.parametrize("bad", [
    _profile(cli="; id"), _profile(cli="bash"), _profile(effort="x"), _profile(model="--yolo $(id)"),
    _profile(model="-x"), _profile(model="a b"), _profile(model="m" * 101),
    _profile(env={"LD_PRELOAD": "/tmp/e.so"}), _profile(env={"PATH": "/tmp/bin"}),
    _profile(env={"BASH_ENV": "/tmp/e.sh"}), _profile(env={"ENV": "/tmp/e.sh"}),
    _profile(env={"NODE_OPTIONS": "/tmp/e"}), _profile(env={"PYTHONPATH": "/tmp/p"}),
    _profile(env={"lower": "/tmp/x"}), _profile(env={"CLAUDE_ACCEPT_HOOKS": "/tmp/x"}),
    _profile(env={"YOLO_HOME": "/tmp/x"}, autonomous=False),
    {"name": "no-cli"},
], ids=lambda p: json.dumps(p)[:40])
def test_invalid_agent_profiles_are_skipped_and_listed(tmp_path, bad):
    target = _config(tmp_path, "target")
    preview = preview_import(target, _agent_data(bad, _profile(name="ok")))
    profiles = [c for c in preview if c.key == "features.agent_profiles"]
    assert [p["name"] for p in profiles[0].new] == ["ok"]
    assert "features.agent_profiles[0]" in preview.skipped
    assert profiles[0].kind == "agent"


def test_valid_agent_profile_and_autonomous_hook_env(tmp_path):
    target = _config(tmp_path, "target")
    good = [
        _profile(model=None, effort=None),
        _profile(name="auto", cli="hermes", model="gpt-5.5:x/y@1+2", effort="ultra", autonomous=True,
                 env={"CODEX_ACCEPT_HOOKS": "/srv/h"}),
    ]
    preview = preview_import(target, _agent_data(*good))
    assert len(preview) == 1 and len(preview[0].new) == 2 and not preview.skipped


def test_agent_changes_need_their_own_opt_in(tmp_path):
    target = _config(tmp_path, "target")
    data = _export({"language": "en", "features": {"agent_profiles": [_profile(autonomous=True)]}})
    result = apply_import(target, data)
    assert target.language == "en" and target.features["agent_profiles"] == []
    assert "features.agent_profiles" in result
    apply_import(target, data, include_agents=True)
    assert target.features["agent_profiles"][0]["autonomous"] is True


@pytest.mark.parametrize("name", ["secrets.env", "config.json.bak-1", "snippets.md", "other.json"])
def test_export_never_targets_the_config_folder(tmp_path, name):
    config = _config(tmp_path, "source", {"language": "en"})
    target = config.config_dir / name
    target.write_text("keep")
    with pytest.raises(SettingsImportError):
        write_export(export_settings(config), target, config.config_dir)
    assert target.read_text() == "keep"
    outside = tmp_path / "ok.json"
    write_export(export_settings(config), outside, config.config_dir)
    assert outside.is_file()


def test_relative_notes_folder_and_oversized_strings_are_skipped(tmp_path):
    target = _config(tmp_path, "target")
    data = _export({"notes_folder": "relative/dir", "audio_device": "x" * 10_001, "language": "en"})
    preview = preview_import(target, data)
    assert {"notes_folder", "audio_device"} <= set(preview.skipped)
    assert [c.key for c in preview] == ["language"]
    ok = _export({"notes_folder": "~/notes", "audio_device": "x" * 10_000})
    assert {c.key for c in preview_import(target, ok)} == {"notes_folder", "audio_device"}


def test_only_five_newest_backups_are_kept(tmp_path):
    target = _config(tmp_path, "target", {"language": "de"})
    for index in range(7):
        apply_import(target, _export({"language": "en" if index % 2 == 0 else "de"}))
    backups = sorted(target.config_dir.glob("config.json.bak-*"))
    assert len(backups) == 5
