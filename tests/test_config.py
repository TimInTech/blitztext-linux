"""Tests für BlitztextConfig — Defaults, Persistenz, Legacy-Migration."""
from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from app.config import BlitztextConfig, ConfigError


@pytest.fixture
def config_dir(tmp_path) -> Path:
    return tmp_path / ".config" / "blitztext-linux"


@pytest.fixture
def config(config_dir) -> BlitztextConfig:
    return BlitztextConfig(config_dir=config_dir)


class TestDefaults:
    def test_default_model_is_base(self, config):
        assert config.model == "base"

    def test_default_language_is_de(self, config):
        assert config.language == "de"

    def test_default_backend_is_openai_whisper(self, config):
        assert config.backend == "openai-whisper"

    def test_default_hotkey_mode(self, config):
        assert config.hotkey_mode in ("toggle", "hold")

    def test_default_api_key_env(self, config):
        assert config.openai_api_key_env == "OPENAI_API_KEY"
        assert config.resolve_openai_api_key() == ""

    def test_default_autopaste(self, config):
        assert config.autopaste is True

    def test_always_on_top_defaults_off_and_roundtrips(self, config):
        assert config.always_on_top is False
        config.always_on_top = True
        assert config.always_on_top is True


class TestTtsConsent:
    @pytest.mark.parametrize("stored_value", ["true", "false", "no", 1, [], {}])
    def test_non_boolean_openai_tts_consent_is_sanitized_to_false(self, config_dir, stored_value):
        config_dir.mkdir(parents=True)
        (config_dir / "config.json").write_text(
            json.dumps({"tts_openai_consent": stored_value}),
            encoding="utf-8",
        )

        loaded = BlitztextConfig(config_dir=config_dir)

        assert loaded.tts_openai_consent is False


class TestPersistence:
    def test_save_load_roundtrip(self, config, config_dir):
        config.model = "small"
        config.language = "en"
        config.openai_api_key_env = "my_openai_key"
        config.save()

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.model == "small"
        assert loaded.language == "en"
        assert loaded.openai_api_key_env == "MY_OPENAI_KEY"

    def test_config_file_permissions(self, config, config_dir):
        config.save()
        mode = (config_dir / "config.json").stat().st_mode & 0o777
        assert mode == 0o600

    def test_partial_config_fills_defaults(self, config_dir):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(json.dumps({"model": "tiny"}), encoding="utf-8")

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.model == "tiny"
        assert loaded.language == "de"
        assert loaded.openai_api_key_env == "OPENAI_API_KEY"

    def test_non_utf8_config_falls_back_to_defaults(self, config_dir):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_bytes(b"\xff\xfe")

        loaded = BlitztextConfig(config_dir=config_dir)

        assert loaded.model == "base"
        assert loaded.language == "de"


class TestWorkflowConfig:
    def test_workflows_dict_created_when_missing(self, config_dir):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(json.dumps({"model": "base"}), encoding="utf-8")

        loaded = BlitztextConfig(config_dir=config_dir)
        assert isinstance(loaded.workflows, dict)
        assert loaded.text_improver_tone == "neutral"
        assert loaded.emoji_density == "mittel"
        assert loaded.custom_terms == []

    def test_replacements_are_sanitized(self, config):
        config.replacements = [
            {"spoken": " n acht n ", "written": "n8n"},
            {"spoken": "", "written": "x"},
            {"spoken": "a"},
            "kaputt",
            {"spoken": "N ACHT N", "written": "dup"},
        ]
        assert config.replacements == [{"spoken": "n acht n", "written": "n8n"}]

    def test_custom_terms_are_sanitized(self, config):
        config.custom_terms = [" Blitztext ", "Blitztext", "", "OpenRouter", 123]
        assert config.custom_terms == ["Blitztext", "OpenRouter"]


class TestWritingPreset:
    def test_default_writing_preset_is_standard(self, config):
        assert config.writing_preset == "standard"

    def test_valid_preset_is_accepted_and_persists(self, config, config_dir):
        config.writing_preset = "shorten"
        assert config.writing_preset == "shorten"
        config.save()

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.writing_preset == "shorten"

    def test_invalid_preset_is_rejected(self, config):
        with pytest.raises(ValueError):
            config.writing_preset = "gibt-es-nicht"

    def test_unknown_preset_in_file_is_coerced_to_standard(self, config_dir):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(
            json.dumps({"workflows": {"writing_preset": "kaputt"}}),
            encoding="utf-8",
        )

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.writing_preset == "standard"

    def test_missing_preset_key_defaults_to_standard(self, config_dir):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(
            json.dumps({"workflows": {"text_improver_tone": "formal"}}),
            encoding="utf-8",
        )

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.writing_preset == "standard"
        assert loaded.text_improver_tone == "formal"

    @pytest.mark.parametrize("bad_value", [[], {}, ["email_formal"], 42, None, True])
    def test_non_string_preset_value_is_coerced_without_crash(self, config_dir, bad_value):
        # Manuell editierte config.json mit unhashbarem/falschem Typ darf den
        # Start nicht mit TypeError abbrechen, sondern auf "standard" zurückfallen.
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(
            json.dumps({"workflows": {"writing_preset": bad_value}}),
            encoding="utf-8",
        )

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.writing_preset == "standard"


class TestLLMProvider:
    def test_defaults(self, config):
        assert config.llm_provider == "openai"
        assert config.llm_base_url == ""
        assert config.llm_model == "gpt-6-luna"

    def test_valid_provider_is_accepted(self, config):
        config.llm_provider = "openrouter"
        assert config.llm_provider == "openrouter"

    def test_invalid_provider_is_rejected(self, config):
        with pytest.raises(ValueError):
            config.llm_provider = "gibt-es-nicht"

    def test_unknown_provider_in_file_is_coerced_to_openai(self, config_dir):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(
            json.dumps({"llm_provider": "kaputt"}), encoding="utf-8"
        )
        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.llm_provider == "openai"

    def test_base_url_is_stripped(self, config):
        config.llm_base_url = "  https://openrouter.ai/api/v1  "
        assert config.llm_base_url == "https://openrouter.ai/api/v1"

    def test_non_http_base_url_is_rejected_to_empty(self, config_dir):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(
            json.dumps({"llm_base_url": "ftp://evil/x"}), encoding="utf-8"
        )
        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.llm_base_url == ""

    def test_empty_model_in_file_falls_back_to_default(self, config_dir):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(
            json.dumps({"llm_model": "   "}), encoding="utf-8"
        )
        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.llm_model == "gpt-6-luna"

    def test_roundtrip_persists_provider_fields(self, config, config_dir):
        config.llm_provider = "openrouter"
        config.llm_base_url = "https://openrouter.ai/api/v1"
        config.llm_model = "openai/gpt-6.2-sol"
        config.save()

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.llm_provider == "openrouter"
        assert loaded.llm_base_url == "https://openrouter.ai/api/v1"
        assert loaded.llm_model == "openai/gpt-6.2-sol"

    def test_save_never_writes_api_key_with_provider_fields(self, config_dir):
        config = BlitztextConfig(config_dir=config_dir)
        config.llm_provider = "openrouter"
        config.openai_api_key_env = "OPENROUTER_API_KEY"
        config.save()

        saved = json.loads((config_dir / "config.json").read_text(encoding="utf-8"))
        assert "openai_api_key" not in saved
        assert saved["openai_api_key_env"] == "OPENROUTER_API_KEY"
        assert saved["llm_provider"] == "openrouter"

    def test_non_openai_provider_never_uses_default_openai_key_env(self, config, monkeypatch):
        config.llm_provider = "openrouter"
        config.llm_base_url = "https://openrouter.ai/api/v1"
        monkeypatch.setenv("OPENAI_API_KEY", "openai-key-must-not-leave-the-app")

        assert config.resolve_llm_api_key() == ""

    def test_non_openai_provider_never_uses_legacy_openai_key(self, config_dir, monkeypatch):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(
            json.dumps({
                "openai_api_key": "legacy-openai-key-must-not-leave-the-app",
                "llm_provider": "openrouter",
                "llm_base_url": "https://openrouter.ai/api/v1",
                "openai_api_key_env": "OPENROUTER_API_KEY",
            }),
            encoding="utf-8",
        )
        monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
        loaded = BlitztextConfig(config_dir=config_dir)

        assert loaded.resolve_llm_api_key() == ""
        monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-placeholder")
        assert loaded.resolve_llm_api_key() == "openrouter-placeholder"


class TestTranscriptionLanguage:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [("de", "de"), (" DE ", "de"), ("Deutsch", "de"), ("german", "de"), ("auto", "auto"), ("en", "en")],
    )
    def test_language_is_normalized(self, config, value, expected):
        config.language = value
        assert config.language == expected

    @pytest.mark.parametrize("value", ["", "   ", "de-DE", "Deutschland", None])
    def test_invalid_language_is_rejected(self, config, value):
        with pytest.raises(ValueError):
            config.language = value

    @pytest.mark.parametrize("stored", ["", "Deutschland", 42])
    def test_invalid_stored_language_falls_back_to_german(self, config_dir, stored):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(json.dumps({"language": stored}), encoding="utf-8")
        assert BlitztextConfig(config_dir=config_dir).language == "de"


class TestTtsApiKey:
    def test_tts_key_is_independent_of_llm_provider_key(self, config_dir, monkeypatch):
        config = BlitztextConfig(config_dir=config_dir)
        config.llm_provider = "openrouter"
        config.llm_base_url = "https://openrouter.ai/api/v1"
        config.openai_api_key_env = "OPENROUTER_API_KEY"
        monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-key-must-not-reach-openai")
        monkeypatch.setenv("OPENAI_API_KEY", "openai-placeholder")

        assert config.tts_openai_api_key_env == "OPENAI_API_KEY"
        assert config.resolve_tts_openai_api_key() == "openai-placeholder"

    def test_invalid_tts_env_name_falls_back_to_default(self, config_dir):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(
            json.dumps({"tts_openai_api_key_env": "not valid!"}), encoding="utf-8"
        )
        assert BlitztextConfig(config_dir=config_dir).tts_openai_api_key_env == "OPENAI_API_KEY"


class TestTtsApiKeyMigration:
    """Bestandskonfigurationen ohne tts_openai_api_key_env behalten ihren TTS-Key."""

    @staticmethod
    def _write(config_dir, data):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(json.dumps(data), encoding="utf-8")

    def test_openai_provider_with_custom_env_is_adopted_for_tts(self, config_dir, monkeypatch):
        self._write(config_dir, {"llm_provider": "openai", "openai_api_key_env": "MY_OPENAI_KEY"})
        monkeypatch.setenv("MY_OPENAI_KEY", "openai-placeholder")
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        config = BlitztextConfig(config_dir=config_dir)
        assert config.tts_openai_api_key_env == "MY_OPENAI_KEY"
        assert config.resolve_tts_openai_api_key() == "openai-placeholder"

    def test_openrouter_provider_never_donates_its_key_to_tts(self, config_dir, monkeypatch):
        self._write(config_dir, {
            "llm_provider": "openrouter",
            "llm_base_url": "https://openrouter.ai/api/v1",
            "openai_api_key_env": "OPENROUTER_API_KEY",
        })
        monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-key-must-not-reach-openai")
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        config = BlitztextConfig(config_dir=config_dir)
        assert config.tts_openai_api_key_env == "OPENAI_API_KEY"
        assert config.resolve_tts_openai_api_key() == ""

    def test_custom_provider_env_is_not_adopted_for_tts(self, config_dir):
        self._write(config_dir, {
            "llm_provider": "custom",
            "llm_base_url": "https://llm.example.com/v1",
            "openai_api_key_env": "MY_CUSTOM_KEY",
        })
        assert BlitztextConfig(config_dir=config_dir).tts_openai_api_key_env == "OPENAI_API_KEY"

    def test_stale_openrouter_env_name_with_openai_provider_is_not_adopted(self, config_dir):
        self._write(config_dir, {"llm_provider": "openai", "openai_api_key_env": "OPENROUTER_API_KEY"})
        assert BlitztextConfig(config_dir=config_dir).tts_openai_api_key_env == "OPENAI_API_KEY"

    def test_explicit_tts_env_wins_over_migration(self, config_dir):
        self._write(config_dir, {
            "llm_provider": "openai",
            "openai_api_key_env": "MY_OPENAI_KEY",
            "tts_openai_api_key_env": "TTS_ONLY_KEY",
        })
        assert BlitztextConfig(config_dir=config_dir).tts_openai_api_key_env == "TTS_ONLY_KEY"

    def test_switching_back_to_third_party_provider_cuts_off_adopted_tts_key(self, config_dir, monkeypatch):
        """Migration adopts MY_OR_KEY while provider is openai; going back to openrouter must not leak it."""
        self._write(config_dir, {"llm_provider": "openai", "openai_api_key_env": "MY_OR_KEY"})
        monkeypatch.setenv("MY_OR_KEY", "openrouter-key-must-not-reach-openai")
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        config = BlitztextConfig(config_dir=config_dir)
        assert config.tts_openai_api_key_env == "MY_OR_KEY"

        config.llm_provider = "openrouter"
        config.llm_base_url = "https://openrouter.ai/api/v1"
        assert config.openai_api_key_env == "MY_OR_KEY"
        assert config.resolve_tts_openai_api_key() == ""

    def test_default_tts_env_still_resolves_under_third_party_provider(self, config_dir, monkeypatch):
        config = BlitztextConfig(config_dir=config_dir)
        config.llm_provider = "openrouter"
        config.llm_base_url = "https://openrouter.ai/api/v1"
        config.openai_api_key_env = "OPENROUTER_API_KEY"
        monkeypatch.setenv("OPENAI_API_KEY", "openai-placeholder")
        assert config.resolve_tts_openai_api_key() == "openai-placeholder"

    def test_derived_tts_env_follows_provider_switch_with_different_names(self, config_dir, monkeypatch):
        """Adopted name must not stay frozen: switching to openrouter drops it even if names differ."""
        self._write(config_dir, {"llm_provider": "openai", "openai_api_key_env": "ANTHROPIC_API_KEY"})
        monkeypatch.setenv("ANTHROPIC_API_KEY", "third-party-key-must-not-reach-openai")
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        config = BlitztextConfig(config_dir=config_dir)
        assert config.tts_openai_api_key_env == "ANTHROPIC_API_KEY"

        config.llm_provider = "openrouter"
        config.llm_base_url = "https://openrouter.ai/api/v1"
        # Provider changed, variable name untouched: only the provider condition cuts it off.
        assert config.openai_api_key_env == "ANTHROPIC_API_KEY"
        assert config.tts_openai_api_key_env == "OPENAI_API_KEY"
        assert config.resolve_tts_openai_api_key() == ""
        config.openai_api_key_env = "OPENROUTER_API_KEY"
        assert config.tts_openai_api_key_env == "OPENAI_API_KEY"
        assert config.resolve_tts_openai_api_key() == ""

    def test_derived_tts_env_is_not_written_to_the_config_file(self, config_dir):
        self._write(config_dir, {"llm_provider": "openai", "openai_api_key_env": "MY_OPENAI_KEY"})
        config = BlitztextConfig(config_dir=config_dir)
        config.save()
        saved = json.loads((config_dir / "config.json").read_text(encoding="utf-8"))
        assert "tts_openai_api_key_env" not in saved
        assert BlitztextConfig(config_dir=config_dir).tts_openai_api_key_env == "MY_OPENAI_KEY"

    def test_explicit_tts_env_set_via_setter_is_persisted(self, config_dir):
        config = BlitztextConfig(config_dir=config_dir)
        config.tts_openai_api_key_env = "TTS_ONLY_KEY"
        config.save()
        assert BlitztextConfig(config_dir=config_dir).tts_openai_api_key_env == "TTS_ONLY_KEY"

    def test_missing_config_file_uses_default(self, config_dir):
        assert BlitztextConfig(config_dir=config_dir).tts_openai_api_key_env == "OPENAI_API_KEY"


class TestLLMBaseUrlSecurity:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("https://api.example.com/v1", "https://api.example.com/v1"),
            ("https://8.8.8.8/v1", "https://8.8.8.8/v1"),
            ("https://[2001:4860:4860::8888]/v1", "https://[2001:4860:4860::8888]/v1"),
            ("http://localhost:11434/v1", "http://localhost:11434/v1"),
            ("http://127.0.0.1:11434/v1", "http://127.0.0.1:11434/v1"),
            ("http://[::1]:11434/v1", "http://[::1]:11434/v1"),
            ("http://10.0.0.1/v1", "http://10.0.0.1/v1"),
            ("http://172.16.0.1/v1", "http://172.16.0.1/v1"),
            ("http://192.168.1.1/v1", "http://192.168.1.1/v1"),
        ],
    )
    def test_direct_setter_accepts_https_and_explicit_local_http_ranges(self, config, value, expected):
        config.llm_base_url = value
        assert config.llm_base_url == expected

    @pytest.mark.parametrize(
        "value",
        [
            "http://api.example.com/v1",
            "http://8.8.8.8/v1",
            "http://172.32.0.1/v1",
            "http://127.0.0.2/v1",
            "http://169.254.1.1/v1",
            "http://[::ffff:127.0.0.1]/v1",
            "http://2130706433/v1",
            "http://0x7f000001/v1",
            "http://0177.0.0.1/v1",
            "http://%31%32%37.0.0.1/v1",
            "http:///v1",
            "http://local\nhost/v1",
            "https://user:password@example.com/v1",
            "https://example.com:99999/v1",
            "https://0177.0.0.1/v1",
            "https://127.000.000.001/v1",
            "https://999.1.1.1/v1",
            "https://api.example.com/\x7f",
            "https://api.example.com/\u0080",
        ],
    )
    def test_direct_setter_rejects_unsafe_or_malformed_urls(self, config, value):
        with pytest.raises(ValueError, match="LLM base URL"):
            config.llm_base_url = value

    @pytest.mark.parametrize(
        "unsafe_url",
        [
            "https://0177.0.0.1/v1",
            "https://999.1.1.1/v1",
        ],
    )
    def test_stored_noncanonical_numeric_https_url_is_cleared(self, config_dir, unsafe_url):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(
            json.dumps({"llm_base_url": unsafe_url}), encoding="utf-8"
        )

        loaded = BlitztextConfig(config_dir=config_dir)

        assert loaded.llm_base_url == ""
        assert loaded.has_unsafe_llm_base_url is True

    def test_legacy_public_http_url_is_cleared_and_warned_without_echoing_url(self, config_dir, caplog):
        config_dir.mkdir(parents=True, exist_ok=True)
        unsafe_url = "http://api.example.com/v1"
        (config_dir / "config.json").write_text(
            json.dumps({"llm_base_url": unsafe_url}), encoding="utf-8"
        )

        with caplog.at_level(logging.WARNING, logger="blitztext.config"):
            loaded = BlitztextConfig(config_dir=config_dir)

        assert loaded.llm_base_url == ""
        assert loaded.has_unsafe_llm_base_url is True
        records = [record for record in caplog.records if "unsafe LLM base URL" in record.message]
        assert len(records) == 1
        assert unsafe_url not in records[0].message


class TestTranscriptionHotkey:
    def test_valid_hotkey_is_accepted(self, config):
        config.transcription_hotkey = "KEY_F13"
        assert config.transcription_hotkey == "KEY_F13"

    def test_invalid_hotkey_is_rejected(self, config):
        with pytest.raises(ValueError):
            config.transcription_hotkey = "KEY_A"


class TestAPIKeyHandling:
    def test_has_api_key_false_when_env_missing(self, config, monkeypatch):
        monkeypatch.delenv(config.openai_api_key_env, raising=False)
        assert config.has_api_key() is False

    def test_has_api_key_true_when_env_set(self, config, monkeypatch):
        monkeypatch.setenv(config.openai_api_key_env, "dummy-openai-key")
        assert config.has_api_key() is True
        assert config.resolve_openai_api_key() == "dummy-openai-key"

    def test_invalid_env_var_name_is_normalized_to_default(self, config):
        config.openai_api_key_env = "  invalid-name  "
        assert config.openai_api_key_env == "OPENAI_API_KEY"

    def test_legacy_api_key_is_removed_on_load_and_save(self, config_dir):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(
            json.dumps({"openai_api_key": "legacy-placeholder", "model": "base"}),
            encoding="utf-8",
        )

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.has_legacy_openai_api_key is True
        assert loaded.resolve_openai_api_key() == "legacy-placeholder"
        assert loaded.has_api_key() is True

        loaded.save()
        saved = json.loads((config_dir / "config.json").read_text(encoding="utf-8"))
        assert "openai_api_key" not in saved
        assert saved["openai_api_key_env"] == "OPENAI_API_KEY"

    def test_save_never_writes_openai_api_key(self, config_dir):
        config = BlitztextConfig(config_dir=config_dir)
        config.openai_api_key_env = "CUSTOM_OPENAI_KEY"
        config.save()

        saved = json.loads((config_dir / "config.json").read_text(encoding="utf-8"))
        assert "openai_api_key" not in saved
        assert saved["openai_api_key_env"] == "CUSTOM_OPENAI_KEY"


    def test_env_value_wins_over_legacy_fallback(self, config_dir, monkeypatch):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(
            json.dumps({"openai_api_key": "legacy-placeholder"}),
            encoding="utf-8",
        )

        monkeypatch.setenv("OPENAI_API_KEY", "env-placeholder")
        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.resolve_openai_api_key() == "env-placeholder"


class TestLoadFailures:
    def test_invalid_json_logs_json_decode_error_with_exc_info(self, config_dir, caplog):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text("{kaputt", encoding="utf-8")

        with caplog.at_level(logging.WARNING, logger="blitztext.config"):
            loaded = BlitztextConfig(config_dir=config_dir)

        assert loaded.model == "base"
        records = [r for r in caplog.records if "valid JSON" in r.message]
        assert len(records) == 1
        assert records[0].exc_info is not None
        assert records[0].exc_info[0] is json.JSONDecodeError

    def test_read_error_logs_os_error_with_exc_info(self, config_dir, caplog, monkeypatch):
        config_dir.mkdir(parents=True, exist_ok=True)
        config_file = config_dir / "config.json"
        config_file.write_text("{}", encoding="utf-8")
        original_read_text = Path.read_text

        def fake_read_text(self, *args, **kwargs):
            if self == config_file:
                raise PermissionError("denied")
            return original_read_text(self, *args, **kwargs)

        monkeypatch.setattr(Path, "read_text", fake_read_text)

        with caplog.at_level(logging.WARNING, logger="blitztext.config"):
            loaded = BlitztextConfig(config_dir=config_dir)

        assert loaded.model == "base"
        records = [r for r in caplog.records if "could not be read" in r.message]
        assert len(records) == 1
        assert records[0].exc_info is not None
        assert records[0].exc_info[0] is PermissionError


class TestUILanguage:
    """Tests für ui_language Config-Property."""

    def test_ui_language_default_is_de(self, config):
        """Default ui_language ist 'de'."""
        assert config.ui_language == "de"

    def test_ui_language_setter_accepts_en(self, config):
        """Setter akzeptiert 'en'."""
        config.ui_language = "en"
        assert config.ui_language == "en"

    def test_ui_language_setter_accepts_de(self, config):
        """Setter akzeptiert 'de'."""
        config.ui_language = "de"
        assert config.ui_language == "de"

    def test_ui_language_setter_rejects_invalid(self, config):
        """Setter wirft ValueError für ungültige Sprachen."""
        with pytest.raises(ValueError) as exc_info:
            config.ui_language = "fr"
        assert "fr" in str(exc_info.value).lower() or "language" in str(exc_info.value).lower()

    def test_ui_language_in_as_dict(self, config):
        """as_dict() enthält ui_language."""
        config.ui_language = "en"
        data = config.as_dict()
        assert "ui_language" in data
        assert data["ui_language"] == "en"

    def test_ui_language_persists_on_save_load(self, config, config_dir):
        """ui_language wird in JSON gespeichert und geladen."""
        config.ui_language = "en"
        config.save()

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.ui_language == "en"

    def test_ui_language_corrupted_sanitized_to_de(self, config_dir):
        """Ungültiges ui_language wird auf 'de' saniert."""
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(
            json.dumps({"model": "base", "ui_language": "fr"}),
            encoding="utf-8"
        )

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.ui_language == "de"

    def test_ui_language_missing_defaults_to_de(self, config_dir):
        """Fehlender ui_language wird auf 'de' gesetzt."""
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(
            json.dumps({"model": "base"}),
            encoding="utf-8"
        )

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.ui_language == "de"


class TestComposeSignature:
    """Tests für compose_signature_text und compose_signature_auto_append Config-Properties."""

    def test_signature_defaults(self, config):
        """Defaults sind leerer Text und False."""
        assert config.compose_signature_text == ""
        assert config.compose_signature_auto_append is False

    def test_signature_persists_on_save_load(self, config, config_dir):
        """Gesetzter Signaturtext und Auto-Append werden gespeichert und geladen."""
        config.compose_signature_text = "Best,\nTim"
        config.compose_signature_auto_append = True
        config.save()

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.compose_signature_text == "Best,\nTim"
        assert loaded.compose_signature_auto_append is True

    def test_signature_sanitized_fallback(self, config_dir):
        """Ungültige Typen fallen auf sichere Defaults zurück."""
        config_dir.mkdir(parents=True, exist_ok=True)
        import json
        (config_dir / "config.json").write_text(
            json.dumps({
                "model": "base",
                "compose_signature_text": ["Not", "a", "string"],
                "compose_signature_auto_append": None
            }),
            encoding="utf-8"
        )

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.compose_signature_text == ""
        assert loaded.compose_signature_auto_append is False


class TestComposeCustomPreset:
    """Tests für das Config-Feld compose_custom_preset_text (Paket J)."""

    def test_custom_preset_default_is_empty(self, config):
        assert config.compose_custom_preset_text == ""

    def test_custom_preset_persists_on_save_load(self, config, config_dir):
        config.compose_custom_preset_text = "Schreibe als sachliche Pressemitteilung."
        config.save()

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.compose_custom_preset_text == "Schreibe als sachliche Pressemitteilung."

    def test_custom_preset_sanitized_fallback(self, config_dir):
        """Ungültige Typen fallen auf den sicheren Default zurück."""
        config_dir.mkdir(parents=True, exist_ok=True)
        import json
        (config_dir / "config.json").write_text(
            json.dumps({
                "model": "base",
                "compose_custom_preset_text": {"not": "a string"},
            }),
            encoding="utf-8",
        )

        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.compose_custom_preset_text == ""

    def test_custom_preset_setter_rejects_non_string(self, config):
        config.compose_custom_preset_text = 123  # type: ignore[arg-type]
        assert config.compose_custom_preset_text == ""

# --- Goal 04: sichere und idempotente Preset-Migration ---------------------

GOAL_LEGACY_CONFIG_MIGRATIONS = (
    ("standard", "standard", "neutral"),
    ("email_formal", "change_tone", "formal"),
    ("email_locker", "change_tone", "locker"),
    ("stichpunkte", "shorten", "neutral"),
    ("zusammenfassung", "shorten", "neutral"),
    ("du_form", "change_tone", "locker"),
    ("sie_form", "change_tone", "formal"),
    ("kurz_praezise", "shorten", "neutral"),
)


@pytest.mark.parametrize("legacy, expected, expected_tone", GOAL_LEGACY_CONFIG_MIGRATIONS)
def test_goal_legacy_config_ids_migrate_without_touching_user_prompt(
    config_dir, legacy, expected, expected_tone
):
    config_dir.mkdir(parents=True, exist_ok=True)
    config_file = config_dir / "config.json"
    custom_prompt = "  Mein eigener Prompt bleibt exakt.  \n"
    original = json.dumps(
        {
            "workflows": {"writing_preset": legacy, "text_improver_tone": "neutral"},
            "compose_custom_preset_text": custom_prompt,
        },
        ensure_ascii=False,
    )
    config_file.write_text(original, encoding="utf-8")

    loaded = BlitztextConfig(config_dir=config_dir)

    assert loaded.writing_preset == expected
    assert loaded.text_improver_tone == expected_tone
    assert loaded.compose_custom_preset_text == custom_prompt
    assert config_file.read_text(encoding="utf-8") == original
    assert loaded.writing_preset == BlitztextConfig(config_dir=config_dir).writing_preset


@pytest.mark.parametrize("legacy, expected, expected_tone", GOAL_LEGACY_CONFIG_MIGRATIONS)
def test_goal_migrated_selection_persists_after_controlled_save_and_reload(
    config_dir, legacy, expected, expected_tone
):
    config_dir.mkdir(parents=True, exist_ok=True)
    custom_prompt = "Eigener Nutzer-Prompt – unverändert."
    (config_dir / "config.json").write_text(
        json.dumps(
            {
                "workflows": {"writing_preset": legacy},
                "compose_custom_preset_text": custom_prompt,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    loaded = BlitztextConfig(config_dir=config_dir)
    loaded.save()
    reloaded = BlitztextConfig(config_dir=config_dir)

    assert reloaded.writing_preset == expected
    assert reloaded.text_improver_tone == expected_tone
    assert reloaded.compose_custom_preset_text == custom_prompt


def test_goal_custom_action_and_prompt_persist_together(config, config_dir):
    custom_prompt = "  Verwende exakt diese eigene Anweisung.  \n"
    config.writing_preset = "custom"
    config.compose_custom_preset_text = custom_prompt
    config.save()

    reloaded = BlitztextConfig(config_dir=config_dir)

    assert reloaded.writing_preset == "custom"
    assert reloaded.compose_custom_preset_text == custom_prompt


def test_goal_unknown_saved_id_falls_back_without_deleting_custom_prompt(config_dir):
    config_dir.mkdir(parents=True, exist_ok=True)
    custom_prompt = "Nicht überschreiben."
    (config_dir / "config.json").write_text(
        json.dumps(
            {
                "workflows": {"writing_preset": "veraltet-unbekannt"},
                "compose_custom_preset_text": custom_prompt,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    loaded = BlitztextConfig(config_dir=config_dir)

    assert loaded.writing_preset == "standard"
    assert loaded.compose_custom_preset_text == custom_prompt


def test_failed_mode_change_never_replaces_the_existing_config(tmp_path, monkeypatch):
    """A save error must leave the file on disk exactly as it was."""
    import os

    cfg = BlitztextConfig(config_dir=tmp_path)
    cfg.model = "base"
    cfg.save()
    before = cfg.config_file.read_text(encoding="utf-8")

    def broken_fchmod(fd, mode):
        raise OSError("chmod refused")

    monkeypatch.setattr(os, "fchmod", broken_fchmod)
    cfg.model = "tiny"
    with pytest.raises(ConfigError):
        cfg.save()

    assert cfg.config_file.read_text(encoding="utf-8") == before
    assert not cfg.config_file.with_suffix(".json.tmp").exists()


@pytest.mark.parametrize("failing", ["write", "replace"])
def test_failed_write_or_replace_leaves_no_temp_file(tmp_path, monkeypatch, failing):
    """ENOSPC while writing or a failing replace must not strand config.json.tmp."""
    cfg = BlitztextConfig(config_dir=tmp_path)
    cfg.model = "base"
    cfg.save()
    before = cfg.config_file.read_text(encoding="utf-8")
    cfg.model = "tiny"

    if failing == "write":
        def broken_dump(*args, **kwargs):
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(json, "dump", broken_dump)
    else:
        def broken_replace(self, target):
            raise OSError("replace refused")

        monkeypatch.setattr(Path, "replace", broken_replace)

    with pytest.raises(ConfigError):
        cfg.save()

    assert cfg.config_file.read_text(encoding="utf-8") == before
    assert not cfg.config_file.with_suffix(".json.tmp").exists()


def test_openai_provider_key_env_is_a_persisted_name_and_old_configs_still_load(tmp_path):
    (tmp_path / "config.json").write_text(
        json.dumps({"openai_api_key_env": "MY_KEY", "llm_provider": "openai"}), encoding="utf-8"
    )
    cfg = BlitztextConfig(config_dir=tmp_path)
    assert cfg.openai_api_key_env == "MY_KEY"
    assert cfg.openai_provider_key_env == ""

    cfg.openai_provider_key_env = "work_key"
    cfg.save()

    assert BlitztextConfig(config_dir=tmp_path).openai_provider_key_env == "WORK_KEY"


def test_invalid_openai_provider_key_env_is_dropped(tmp_path):
    (tmp_path / "config.json").write_text(
        json.dumps({"openai_provider_key_env": "not a valid name!"}), encoding="utf-8"
    )
    assert BlitztextConfig(config_dir=tmp_path).openai_provider_key_env == ""


def test_unexpected_serialization_error_keeps_config_and_leaves_no_temp_file(tmp_path):
    cfg = BlitztextConfig(config_dir=tmp_path)
    cfg.model = "base"
    cfg.save()
    before = cfg.config_file.read_text(encoding="utf-8")
    cfg._data["workflows"]["custom_terms"] = {object()}  # not JSON serializable

    with pytest.raises(ConfigError):
        cfg.save()

    assert cfg.config_file.read_text(encoding="utf-8") == before
    assert not cfg.config_file.with_suffix(".json.tmp").exists()
    assert BlitztextConfig(config_dir=tmp_path).model == "base"


def test_serialization_error_on_first_save_creates_no_files(tmp_path):
    cfg = BlitztextConfig(config_dir=tmp_path / "new")
    cfg._data["workflows"]["custom_terms"] = {object()}

    with pytest.raises(ConfigError):
        cfg.save()

    assert not cfg.config_file.exists()
    assert not cfg.config_file.with_suffix(".json.tmp").exists()


def test_save_does_not_leak_a_file_descriptor_on_failure(tmp_path, monkeypatch):
    import os

    cfg = BlitztextConfig(config_dir=tmp_path)
    cfg.save()
    cfg._data["workflows"]["custom_terms"] = {object()}
    before = len(os.listdir("/proc/self/fd"))
    for _ in range(5):
        with pytest.raises(ConfigError):
            cfg.save()
    assert len(os.listdir("/proc/self/fd")) == before


def test_openrouter_provider_key_env_is_a_persisted_name(tmp_path):
    cfg = BlitztextConfig(config_dir=tmp_path)
    assert cfg.openrouter_provider_key_env == ""
    cfg.openrouter_provider_key_env = "my_router_key"
    cfg.save()
    assert BlitztextConfig(config_dir=tmp_path).openrouter_provider_key_env == "MY_ROUTER_KEY"
    (tmp_path / "config.json").write_text(json.dumps({"openrouter_provider_key_env": 5}), encoding="utf-8")
    assert BlitztextConfig(config_dir=tmp_path).openrouter_provider_key_env == ""


class TestTranscriptionApiKey:
    def test_local_backend_returns_no_key(self, config, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        assert config.resolve_transcription_api_key() == ""

    def test_openrouter_backend_uses_openrouter_env(self, config, monkeypatch):
        monkeypatch.setenv("OPENROUTER_API_KEY", "test-or")
        monkeypatch.setenv("OPENAI_API_KEY", "test-oa")
        config.backend = "openrouter"
        assert config.resolve_transcription_api_key() == "test-or"

    def test_openai_cloud_uses_openai_env_when_llm_is_openrouter(self, config, monkeypatch):
        monkeypatch.setenv("OPENROUTER_API_KEY", "test-or")
        monkeypatch.setenv("OPENAI_API_KEY", "test-oa")
        config.backend = "openai-cloud"
        config.llm_provider = "openrouter"
        assert config.resolve_transcription_api_key() == "test-oa"

    def test_openai_cloud_without_env_returns_empty(self, config, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        config.backend = "openai-cloud"
        assert config.resolve_transcription_api_key() == ""


def test_default_config_dir_respects_absolute_xdg_config_home(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert BlitztextConfig().config_dir == tmp_path / "xdg" / "blitztext-linux"


@pytest.mark.parametrize("value", [None, "", "relative/dir"])
def test_default_config_dir_falls_back_to_home_config(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    else:
        monkeypatch.setenv("XDG_CONFIG_HOME", value)
    assert BlitztextConfig().config_dir == Path.home() / ".config" / "blitztext-linux"


class TestRetiredModelMigration:
    def test_retired_chat_models_are_migrated(self, config_dir):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(json.dumps({
            "llm_model": "gpt-4o-mini",
            "openrouter_provider_model": "openai/gpt-4o-mini",
        }), encoding="utf-8")
        loaded = BlitztextConfig(config_dir=config_dir)
        assert loaded.llm_model == "gpt-6-luna"
        assert loaded.openrouter_provider_model == "openai/gpt-6-luna"

    def test_custom_endpoint_model_is_kept(self, config_dir):
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(json.dumps({
            "llm_provider": "custom", "llm_model": "gpt-4o-mini",
        }), encoding="utf-8")
        assert BlitztextConfig(config_dir=config_dir).llm_model == "gpt-4o-mini"
