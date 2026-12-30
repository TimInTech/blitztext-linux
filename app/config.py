"""Config for BlitztextLinux.

Pfad: ~/.config/blitztext-linux/config.json
Berechtigungen: 0o600. Der eigentliche OpenAI-Key wird nur noch zur Laufzeit
über eine Umgebungsvariable gelesen.
"""
from __future__ import annotations

import copy
import ipaddress
import json
import logging
import os
import re
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from app.safe_paths import trusted_env_dir
from app.writing_presets import (
    DEFAULT_PRESET_KEY,
    LEGACY_PRESET_MIGRATIONS,
    WRITING_PRESET_KEYS,
    migrate_preset_selection,
)

from app.i18n import LANGUAGES as I18N_LANGUAGES, DEFAULT_LANGUAGE as I18N_DEFAULT_LANGUAGE

logger = logging.getLogger("blitztext.config")

DEFAULTS: dict[str, Any] = {
    "model": "base",
    "language": "de",
    "backend": "openai-whisper",
    "hotkey_mode": "hold",
    "transcription_hotkey": "KEY_LEFTALT",
    "openai_api_key_env": "OPENAI_API_KEY",
    # Variable name of the OpenAI key while another provider uses openai_api_key_env.
    "openai_provider_key_env": "",
    # Same for a personal OpenRouter variable while OpenAI is active.
    "openrouter_provider_key_env": "",
    # Last model used with each provider while another provider is active.
    "openai_provider_model": "",
    "openrouter_provider_model": "",
    "llm_provider": "openai",
    "llm_base_url": "",
    "llm_model": "gpt-6-luna",
    "dictation_cache_enabled": True,
    "pause_media": True,
    "ui_upgrade_hint_seen": False,
    "autopaste": True,
    # Keep the main window above other windows (needs the XWayland/X11 Qt platform).
    "always_on_top": False,
    "paste_key_delay_ms": 80,
    "audio_device": "@DEFAULT_SOURCE@",
    "notes_folder": str(Path.home() / "Blitztext-Notizen"),
    "history_size": 50,
    "tts_provider": "piper",
    "tts_voice": "",
    "tts_openai_model": "gpt-4o-mini-tts",
    "tts_openai_voice": "marin",
    "tts_openai_consent": False,
    # Cloud TTS always talks to OpenAI, independent of the LLM provider's key.
    "tts_openai_api_key_env": "OPENAI_API_KEY",
    "tts_speed": 1.0,
    "workflows": {
        "text_improver_tone": "neutral",
        "emoji_density": "mittel",
        "dampf_system_prompt": "",
        "custom_terms": [],
        "replacements": [],
        "writing_preset": DEFAULT_PRESET_KEY,
    },
    "ui_language": I18N_DEFAULT_LANGUAGE,
    "compose_signature_text": "",
    "compose_signature_auto_append": False,
    "compose_custom_preset_text": "",
    # Settings of the 2026-12 feature wave (prompt generator, collections,
    # agent start, snippets). Read them through app.feature_settings, which
    # validates every value; see docs/architecture/feature-wave-2026-12.md.
    "features": {
        "prompt_target": "generic",
        "prompt_modes": ["improve"],
        "prompt_deepen": False,
        "prompt_bundle_checks": True,
        "collections_backend": "local",
        "collections_local_dir": str(Path.home() / "Blitztext-Notizen" / "Sammlungen"),
        "collections_vault_dir": "",
        "collections_vault_subdir": "60_Notizen/Blitztext",
        "active_collection": "",
        "snippets_source": "local",
        "snippets_vault_file": "60_Notizen/CLI-Tools/Blitztext-Befehle.md",
        "agent_workspaces": [],
        "agent_profiles": [],
    },
}
DEFAULT_LLM_PROVIDER_MODELS = {
    "openai": DEFAULTS["llm_model"],
    "openrouter": "openai/gpt-6-luna",
}

# OpenAI shuts these chat models down on 2027-01-14 (replacement: gpt-6-luna).
# Saved configs are migrated for the OpenAI and OpenRouter providers; a custom
# endpoint may serve its own model of the same name, so it stays untouched.
RETIRED_CHAT_MODELS = {"gpt-4o-mini", "gpt-4o", "gpt-4.1", "gpt-4.1-mini"}


def migrate_retired_chat_model(model: str, provider: str) -> str:
    if provider == "custom" or not isinstance(model, str):
        return model
    bare = model.strip()
    prefix = "openai/" if bare.startswith("openai/") else ""
    if bare[len(prefix):] in RETIRED_CHAT_MODELS:
        return prefix + "gpt-6-luna"
    return model


VALID_MODELS = {"tiny", "base", "small", "medium", "large", "large-v2", "large-v3", "large-v3-turbo"}
VALID_BACKENDS = {"openai-whisper", "faster-whisper", "openrouter", "openai-cloud"}
VALID_HOTKEY_MODES = {"toggle", "hold"}
VALID_TONES = {"formal", "neutral", "locker"}
VALID_EMOJI_DENSITIES = {"wenig", "mittel", "viel"}
VALID_WRITING_PRESETS = set(WRITING_PRESET_KEYS)
VALID_LLM_PROVIDERS = {"openai", "openrouter", "custom"}
# OpenAI cloud read-aloud was removed (gpt-4o-mini-tts retires 2027-01-06); old
# configs that still say "openai" fall back to Piper.
VALID_TTS_PROVIDERS = {"piper"}
VALID_OPENAI_TTS_VOICES = {"alloy", "ash", "ballad", "coral", "echo", "fable", "nova", "onyx", "sage", "shimmer", "verse", "marin", "cedar"}
VALID_UI_LANGUAGES = set(I18N_LANGUAGES)
PRIVATE_IPV4_NETWORKS = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
)
NUMERIC_HOST_PART_RE = re.compile(r"(?:0x[0-9a-f]+|0[0-7]*|[0-9]+)", re.IGNORECASE)
VALID_HOTKEY_KEYS = {
    "KEY_LEFTALT", "KEY_RIGHTALT", "KEY_RIGHTCTRL", "KEY_LEFTCTRL",
    "KEY_F13", "KEY_F14", "KEY_F15", "KEY_F16",
    "KEY_SCROLLLOCK", "KEY_PAUSE", "KEY_INSERT", "KEY_CAPSLOCK",
}
ENV_VAR_NAME_RE = re.compile(r"^[A-Z_][A-Z0-9_]*$")
# Whisper expects ISO codes ("de"); empty or unknown values silently switched
# transcription to auto-detection or failed in the backend.
TRANSCRIPTION_LANGUAGE_RE = re.compile(r"^[a-z]{2,3}$")
_TRANSCRIPTION_LANGUAGE_ALIASES = {
    "deutsch": "de",
    "german": "de",
    "englisch": "en",
    "english": "en",
}


class ConfigError(Exception):
    """Raised for config file errors."""


def default_config_dir() -> Path:
    """Config directory: $XDG_CONFIG_HOME/blitztext-linux (absolute only), else ~/.config."""
    base = trusted_env_dir("XDG_CONFIG_HOME") or Path.home() / ".config"
    return base / "blitztext-linux"


class BlitztextConfig:
    """Laedt, validiert und speichert die BlitztextLinux-Konfiguration."""

    def __init__(self, config_dir: Path | None = None) -> None:
        if config_dir is None:
            self.config_dir = default_config_dir()
        else:
            self.config_dir = Path(config_dir)
        self.config_file = self.config_dir / "config.json"
        self._legacy_openai_api_key_present = False
        self._legacy_openai_api_key_value = ""
        self._has_unsafe_llm_base_url = False
        # True once tts_openai_api_key_env was stored in the file or set explicitly.
        self._tts_env_explicit = False

        self._loaded_valid_config = False
        self._data = self._load()
        self._validate_and_sanitize()

    @classmethod
    def load(cls, path: Path | None = None) -> "BlitztextConfig":
        if path is not None:
            config_dir = Path(path).parent
        else:
            config_dir = None
        return cls(config_dir=config_dir)

    def _load(self) -> dict[str, Any]:
        if not self.config_file.is_file():
            return _deep_merge(DEFAULTS, {})

        try:
            raw = self.config_file.read_text(encoding="utf-8")
            data = json.loads(raw)
            if not isinstance(data, dict):
                return _deep_merge(DEFAULTS, {})

            legacy_api_key = data.get("openai_api_key")
            self._legacy_openai_api_key_present = "openai_api_key" in data
            self._legacy_openai_api_key_value = legacy_api_key.strip() if isinstance(legacy_api_key, str) else ""
            sanitized = dict(data)
            sanitized.pop("openai_api_key", None)
            self._tts_env_explicit = "tts_openai_api_key_env" in data
            self._loaded_valid_config = True
            return _deep_merge(DEFAULTS, sanitized)
        except (json.JSONDecodeError, UnicodeDecodeError):
            logger.warning("Config file is not valid JSON, using defaults", exc_info=True)
            return _deep_merge(DEFAULTS, {})
        except OSError:
            logger.warning("Config file could not be read, using defaults", exc_info=True)
            return _deep_merge(DEFAULTS, {})

    def save_settings_from(self, draft: "BlitztextConfig") -> None:
        """Commit a validated settings draft without losing live state on failure."""
        previous = self._data
        self._data = draft._data
        try:
            self.save()
        except Exception:
            self._data = previous
            raise

    def save(self) -> None:
        """Speichert Config als JSON mit Berechtigungen 0o600 ab erstem Schreibvorgang."""
        try:
            self.config_dir.mkdir(parents=True, exist_ok=True)
            # Build the payload first: nothing is opened or left behind if it cannot be built.
            payload = self.stored_dict()
            tmp = self.config_file.with_suffix(".json.tmp")
            flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
            fd = os.open(str(tmp), flags, 0o600)
            try:
                # Fix the mode before the file can replace the config: a failure after the
                # replace would report an error although the new content is already live.
                try:
                    os.fchmod(fd, 0o600)
                except BaseException:
                    os.close(fd)
                    raise
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(payload, f, indent=2, ensure_ascii=False)
                    f.write("\n")
                tmp.replace(self.config_file)
            except BaseException:
                # Any failure before the replace (I/O or serialization) must leave no
                # half-written temp file behind and the existing config untouched.
                tmp.unlink(missing_ok=True)
                raise
            self._data = payload
            self._legacy_openai_api_key_present = False
            self._legacy_openai_api_key_value = ""
            if self.llm_base_url:
                self._has_unsafe_llm_base_url = False
        except (OSError, TypeError, ValueError) as exc:
            raise ConfigError(f"Config konnte nicht gespeichert werden: {exc}") from exc

    @property
    def ui_upgrade_hint_seen(self) -> bool:
        return self._data.get("ui_upgrade_hint_seen") is True

    def mark_ui_upgrade_hint_seen(self) -> None:
        """Avoid rewriting unreadable or migration-sensitive settings at startup."""
        self._data["ui_upgrade_hint_seen"] = True
        if self.has_legacy_openai_api_key or self.has_unsafe_llm_base_url:
            return
        if self.config_file.exists() and not self._loaded_valid_config:
            return
        try:
            self.save()
        except ConfigError:
            logger.warning("Could not save the UI hint preference")

    def has_api_key(self) -> bool:
        return bool(self.resolve_openai_api_key())

    @property
    def openai_api_key_env(self) -> str:
        value = self._data.get("openai_api_key_env", DEFAULTS["openai_api_key_env"])
        return _normalize_env_var_name(value)

    @openai_api_key_env.setter
    def openai_api_key_env(self, value: str) -> None:
        self._data["openai_api_key_env"] = _normalize_env_var_name(value)

    @property
    def openai_provider_key_env(self) -> str:
        """Name (never the value) of the OpenAI key variable parked while another provider is active."""
        value = self._data.get("openai_provider_key_env", "")
        return _normalize_env_var_name(value, "") if isinstance(value, str) else ""

    @openai_provider_key_env.setter
    def openai_provider_key_env(self, value: str) -> None:
        self._data["openai_provider_key_env"] = _normalize_env_var_name(value, "")

    @property
    def openrouter_provider_key_env(self) -> str:
        """Name (never the value) of the OpenRouter key variable parked while OpenAI is active."""
        value = self._data.get("openrouter_provider_key_env", "")
        return _normalize_env_var_name(value, "") if isinstance(value, str) else ""

    @openrouter_provider_key_env.setter
    def openrouter_provider_key_env(self, value: str) -> None:
        self._data["openrouter_provider_key_env"] = _normalize_env_var_name(value, "")

    @property
    def openai_provider_model(self) -> str:
        value = self._data.get("openai_provider_model", "")
        return value.strip() if isinstance(value, str) else ""

    @openai_provider_model.setter
    def openai_provider_model(self, value: str) -> None:
        self._data["openai_provider_model"] = value.strip() if isinstance(value, str) else ""

    @property
    def openrouter_provider_model(self) -> str:
        value = self._data.get("openrouter_provider_model", "")
        return value.strip() if isinstance(value, str) else ""

    @openrouter_provider_model.setter
    def openrouter_provider_model(self, value: str) -> None:
        self._data["openrouter_provider_model"] = value.strip() if isinstance(value, str) else ""

    def resolve_openai_api_key(self) -> str:
        env_name = self.openai_api_key_env
        env_value = os.environ.get(env_name, "").strip()
        if env_value:
            return env_value
        return self._legacy_openai_api_key_value

    @property
    def tts_openai_api_key_env(self) -> str:
        default = DEFAULTS["tts_openai_api_key_env"]
        if self._tts_env_explicit:
            return _normalize_env_var_name(self._data.get("tts_openai_api_key_env", default), default)
        # Configs saved before this setting existed used openai_api_key_env for Cloud TTS.
        # Derive it from the current provider on every read instead of adopting it once:
        # only an OpenAI provider shares that key with api.openai.com, so a later switch to
        # openrouter/custom (whatever the variable is called) falls back to the default.
        if self.llm_provider == "openai" and self.openai_api_key_env != "OPENROUTER_API_KEY":
            return self.openai_api_key_env
        return default

    @tts_openai_api_key_env.setter
    def tts_openai_api_key_env(self, value: str) -> None:
        self._data["tts_openai_api_key_env"] = _normalize_env_var_name(
            value, DEFAULTS["tts_openai_api_key_env"]
        )
        self._tts_env_explicit = True

    def resolve_tts_openai_api_key(self) -> str:
        """Key for OpenAI Cloud-TTS; never the key of another LLM provider."""
        env_name = self.tts_openai_api_key_env
        if (
            self.llm_provider != "openai"
            and env_name == self.openai_api_key_env
            and env_name != DEFAULTS["tts_openai_api_key_env"]
        ):
            # The variable currently belongs to a third-party LLM provider (e.g. after
            # a provider switch); only the legacy OpenAI key may stand in for it.
            return self._legacy_openai_api_key_value
        env_value = os.environ.get(env_name, "").strip()
        if env_value:
            return env_value
        return self._legacy_openai_api_key_value

    def resolve_llm_api_key(self) -> str:
        """Return a key only when it is safe for the selected LLM provider."""
        if self.llm_provider != "openai":
            if self.openai_api_key_env == DEFAULTS["openai_api_key_env"]:
                return ""
            # The legacy config value is an OpenAI key; never send it to a third party.
            return os.environ.get(self.openai_api_key_env, "").strip()
        return self.resolve_openai_api_key()

    def resolve_transcription_api_key(self) -> str:
        """Return the API key for cloud transcription backends without cross-provider leaks."""
        if self.backend == "openrouter":
            env_name = (
                self.openai_api_key_env
                if self.llm_provider == "openrouter" and self.openai_api_key_env != DEFAULTS["openai_api_key_env"]
                else self.openrouter_provider_key_env or "OPENROUTER_API_KEY"
            )
            return os.environ.get(env_name, "").strip()
        if self.backend == "openai-cloud":
            if self.llm_provider == "openai":
                return self.resolve_openai_api_key()
            env_name = self.openai_provider_key_env or DEFAULTS["openai_api_key_env"]
            return os.environ.get(env_name, "").strip() or self._legacy_openai_api_key_value
        return ""

    @property
    def has_legacy_openai_api_key(self) -> bool:
        return self._legacy_openai_api_key_present

    @property
    def has_unsafe_llm_base_url(self) -> bool:
        return self._has_unsafe_llm_base_url

    @property
    def llm_provider(self) -> str:
        value = self._data.get("llm_provider", DEFAULTS["llm_provider"])
        return value if value in VALID_LLM_PROVIDERS else DEFAULTS["llm_provider"]

    @llm_provider.setter
    def llm_provider(self, value: str) -> None:
        if value not in VALID_LLM_PROVIDERS:
            raise ValueError(f"Ungueltiger LLM-Anbieter: {value!r}. Gueltig: {sorted(VALID_LLM_PROVIDERS)}")
        self._data["llm_provider"] = value

    @property
    def llm_base_url(self) -> str:
        return self._data.get("llm_base_url", "")

    @llm_base_url.setter
    def llm_base_url(self, value: str) -> None:
        self._data["llm_base_url"] = _normalize_base_url(value)

    @property
    def llm_model(self) -> str:
        return _normalize_model(self._data.get("llm_model", DEFAULTS["llm_model"]))

    @llm_model.setter
    def llm_model(self, value: str) -> None:
        self._data["llm_model"] = _normalize_model(value)

    @property
    def model(self) -> str:
        return self._data["model"]

    @model.setter
    def model(self, value: str) -> None:
        if value not in VALID_MODELS:
            raise ValueError(f"Ungueltiges Modell: {value!r}. Gueltig: {sorted(VALID_MODELS)}")
        self._data["model"] = value

    @property
    def language(self) -> str:
        return self._data["language"]

    @language.setter
    def language(self, value: str) -> None:
        self._data["language"] = normalize_transcription_language(value)

    @property
    def ui_language(self) -> str:
        """Gebe die UI-Sprache zurück, validiert."""
        value = self._data.get("ui_language", DEFAULTS["ui_language"])
        return value if value in VALID_UI_LANGUAGES else DEFAULTS["ui_language"]

    @ui_language.setter
    def ui_language(self, value: str) -> None:
        if value not in VALID_UI_LANGUAGES:
            raise ValueError(f"Ungueltige UI-Sprache: {value!r}. Gueltig: {sorted(VALID_UI_LANGUAGES)}")
        self._data["ui_language"] = value

    @property
    def backend(self) -> str:
        return self._data["backend"]

    @backend.setter
    def backend(self, value: str) -> None:
        if value not in VALID_BACKENDS:
            raise ValueError(f"Ungueltiger Backend: {value!r}. Gueltig: {sorted(VALID_BACKENDS)}")
        self._data["backend"] = value

    @property
    def hotkey_mode(self) -> str:
        return self._data["hotkey_mode"]

    @hotkey_mode.setter
    def hotkey_mode(self, value: str) -> None:
        if value not in VALID_HOTKEY_MODES:
            raise ValueError(f"Ungueltiger Hotkey-Modus: {value!r}")
        self._data["hotkey_mode"] = value

    @property
    def transcription_hotkey(self) -> str:
        return self._data.get("transcription_hotkey", "KEY_LEFTALT")

    @transcription_hotkey.setter
    def transcription_hotkey(self, value: str) -> None:
        if value not in VALID_HOTKEY_KEYS:
            raise ValueError(f"Ungueltige Hotkey-Taste: {value!r}. Gueltig: {sorted(VALID_HOTKEY_KEYS)}")
        self._data["transcription_hotkey"] = value

    @property
    def pause_media(self) -> bool:
        return self._data["pause_media"] is True

    @pause_media.setter
    def pause_media(self, value: bool) -> None:
        self._data["pause_media"] = bool(value)

    @property
    def dictation_cache_enabled(self) -> bool:
        return self._data["dictation_cache_enabled"] is True

    @dictation_cache_enabled.setter
    def dictation_cache_enabled(self, value: bool) -> None:
        self._data["dictation_cache_enabled"] = bool(value)

    @property
    def autopaste(self) -> bool:
        return bool(self._data["autopaste"])

    @autopaste.setter
    def autopaste(self, value: bool) -> None:
        self._data["autopaste"] = bool(value)

    @property
    def always_on_top(self) -> bool:
        return self._data.get("always_on_top") is True

    @always_on_top.setter
    def always_on_top(self, value: bool) -> None:
        self._data["always_on_top"] = bool(value)

    @property
    def paste_key_delay_ms(self) -> int:
        raw = self._data.get("paste_key_delay_ms", DEFAULTS["paste_key_delay_ms"])
        try:
            value = int(raw)
        except (TypeError, ValueError):
            return DEFAULTS["paste_key_delay_ms"]
        return max(0, min(1000, value))

    @paste_key_delay_ms.setter
    def paste_key_delay_ms(self, value: int) -> None:
        self._data["paste_key_delay_ms"] = max(0, min(1000, int(value)))

    @property
    def audio_device(self) -> str:
        return self._data.get("audio_device", "@DEFAULT_SOURCE@")

    @audio_device.setter
    def audio_device(self, value: str) -> None:
        self._data["audio_device"] = value

    @property
    def notes_folder(self) -> str:
        return self._data.get("notes_folder", "")

    @notes_folder.setter
    def notes_folder(self, value: str) -> None:
        self._data["notes_folder"] = value

    @property
    def history_size(self) -> int:
        return int(self._data.get("history_size", 50))

    @history_size.setter
    def history_size(self, value: int) -> None:
        self._data["history_size"] = max(10, min(100, int(value)))

    @property
    def tts_provider(self) -> str:
        value = self._data.get("tts_provider", DEFAULTS["tts_provider"])
        return value if value in VALID_TTS_PROVIDERS else DEFAULTS["tts_provider"]

    @tts_provider.setter
    def tts_provider(self, value: str) -> None:
        if value not in VALID_TTS_PROVIDERS:
            raise ValueError(f"Ungueltiger TTS-Anbieter: {value!r}. Gueltig: {sorted(VALID_TTS_PROVIDERS)}")
        self._data["tts_provider"] = value

    @property
    def tts_voice(self) -> str:
        return self._data.get("tts_voice", "")

    @tts_voice.setter
    def tts_voice(self, value: str) -> None:
        self._data["tts_voice"] = value

    @property
    def tts_openai_model(self) -> str:
        value = self._data.get("tts_openai_model", DEFAULTS["tts_openai_model"])
        return value if isinstance(value, str) and value.strip() else DEFAULTS["tts_openai_model"]

    @tts_openai_model.setter
    def tts_openai_model(self, value: str) -> None:
        self._data["tts_openai_model"] = value.strip() if isinstance(value, str) and value.strip() else DEFAULTS["tts_openai_model"]

    @property
    def tts_openai_voice(self) -> str:
        value = self._data.get("tts_openai_voice", DEFAULTS["tts_openai_voice"])
        return value if value in VALID_OPENAI_TTS_VOICES else DEFAULTS["tts_openai_voice"]

    @tts_openai_voice.setter
    def tts_openai_voice(self, value: str) -> None:
        if value not in VALID_OPENAI_TTS_VOICES:
            raise ValueError(f"Ungueltige OpenAI-TTS-Stimme: {value!r}. Gueltig: {sorted(VALID_OPENAI_TTS_VOICES)}")
        self._data["tts_openai_voice"] = value

    @property
    def tts_openai_consent(self) -> bool:
        """Einmalige Nutzer-Bestaetigung, dass lokale Texte an OpenAI gesendet werden duerfen."""
        return self._data.get("tts_openai_consent") is True

    @tts_openai_consent.setter
    def tts_openai_consent(self, value: bool) -> None:
        self._data["tts_openai_consent"] = value is True

    @property
    def tts_speed(self) -> float:
        return float(self._data.get("tts_speed", 1.0))

    @tts_speed.setter
    def tts_speed(self, value: float) -> None:
        self._data["tts_speed"] = max(0.5, min(2.0, float(value)))

    @property
    def workflows(self) -> dict[str, Any]:
        return self._data["workflows"]

    @property
    def text_improver_tone(self) -> str:
        return self._data["workflows"]["text_improver_tone"]

    @text_improver_tone.setter
    def text_improver_tone(self, value: str) -> None:
        if value not in VALID_TONES:
            raise ValueError(f"Ungueltiger Ton: {value!r}. Gueltig: {sorted(VALID_TONES)}")
        self._data["workflows"]["text_improver_tone"] = value

    @property
    def emoji_density(self) -> str:
        return self._data["workflows"]["emoji_density"]

    @emoji_density.setter
    def emoji_density(self, value: str) -> None:
        if value not in VALID_EMOJI_DENSITIES:
            raise ValueError(f"Ungueltige Emoji-Dichte: {value!r}")
        self._data["workflows"]["emoji_density"] = value

    @property
    def dampf_system_prompt(self) -> str:
        return self._data["workflows"]["dampf_system_prompt"]

    @dampf_system_prompt.setter
    def dampf_system_prompt(self, value: str) -> None:
        self._data["workflows"]["dampf_system_prompt"] = value

    @property
    def writing_preset(self) -> str:
        return self._data["workflows"].get("writing_preset", DEFAULT_PRESET_KEY)

    @writing_preset.setter
    def writing_preset(self, value: str) -> None:
        if not isinstance(value, str) or (
            value not in VALID_WRITING_PRESETS and value not in LEGACY_PRESET_MIGRATIONS
        ):
            raise ValueError(
                f"Ungueltiges Schreib-Preset: {value!r}. "
                f"Gueltig: {sorted(VALID_WRITING_PRESETS)}"
            )
        canonical, migrated_tone = migrate_preset_selection(value)
        self._data["workflows"]["writing_preset"] = canonical
        if migrated_tone is not None:
            self._data["workflows"]["text_improver_tone"] = migrated_tone

    @property
    def replacements(self) -> list[dict[str, str]]:
        return [dict(rule) for rule in self._data["workflows"].get("replacements", [])]

    @replacements.setter
    def replacements(self, value: list[dict[str, str]]) -> None:
        self._data["workflows"]["replacements"] = _sanitize_replacements(value)

    @property
    def custom_terms(self) -> list[str]:
        return list(self._data["workflows"].get("custom_terms", []))

    @custom_terms.setter
    def custom_terms(self, value: list[str]) -> None:
        self._data["workflows"]["custom_terms"] = _sanitize_terms(value)

    @property
    def compose_signature_text(self) -> str:
        return self._data.get("compose_signature_text", "")

    @compose_signature_text.setter
    def compose_signature_text(self, value: str) -> None:
        self._data["compose_signature_text"] = value

    @property
    def compose_signature_auto_append(self) -> bool:
        return bool(self._data.get("compose_signature_auto_append", False))

    @compose_signature_auto_append.setter
    def compose_signature_auto_append(self, value: bool) -> None:
        self._data["compose_signature_auto_append"] = bool(value)

    @property
    def compose_custom_preset_text(self) -> str:
        value = self._data.get("compose_custom_preset_text", "")
        return value if isinstance(value, str) else ""

    @compose_custom_preset_text.setter
    def compose_custom_preset_text(self, value: str) -> None:
        self._data["compose_custom_preset_text"] = value if isinstance(value, str) else ""

    @property
    def features(self) -> dict[str, Any]:
        """Raw copy of the feature-wave block; validate via app.feature_settings."""
        value = self._data.get("features")
        return copy.deepcopy(value) if isinstance(value, dict) else copy.deepcopy(DEFAULTS["features"])

    def set_feature(self, key: str, value: Any) -> None:
        """Store one feature-wave value; unknown keys are rejected."""
        if key not in DEFAULTS["features"]:
            raise KeyError(f"unknown feature setting: {key}")
        block = self._data.get("features")
        if not isinstance(block, dict):
            block = copy.deepcopy(DEFAULTS["features"])
            self._data["features"] = block
        block[key] = copy.deepcopy(value)

    def stored_dict(self) -> dict[str, Any]:
        """Copy of what save() writes: no legacy key, no derived Cloud TTS variable."""
        payload = _deep_copy_without_legacy_key(self._data)
        if not self._tts_env_explicit:
            payload.pop("tts_openai_api_key_env", None)
        return payload

    def replace_settings(self, data: dict[str, Any], *, persist: bool = False) -> None:
        """Validate in memory and optionally save before changing the live object."""
        draft = copy.copy(self)
        draft._tts_env_explicit = "tts_openai_api_key_env" in data
        draft._has_unsafe_llm_base_url = False
        draft._data = _deep_merge(DEFAULTS, data)
        draft._validate_and_sanitize()
        # The notice about a removed URL stays until there is a new one.
        if self._has_unsafe_llm_base_url and not draft._data["llm_base_url"]:
            draft._has_unsafe_llm_base_url = True
        if persist:
            # Unlike save_settings_from, an import can change TTS derivation.
            # Save on the draft so both the data and its flags commit together.
            draft.save()
            draft._loaded_valid_config = True
        # Takes over every field, including ones added later.
        self.__dict__.update(draft.__dict__)

    def as_dict(self) -> dict[str, Any]:
        return copy.deepcopy(self._data)

    def _validate_and_sanitize(self) -> None:
        if self._data.get("model") not in VALID_MODELS:
            self._data["model"] = "base"
        if self._data.get("backend") not in VALID_BACKENDS:
            self._data["backend"] = "openai-whisper"
        if self._data.get("ui_language") not in VALID_UI_LANGUAGES:
            self._data["ui_language"] = DEFAULTS["ui_language"]
        try:
            self._data["language"] = normalize_transcription_language(self._data.get("language"))
        except ValueError:
            logger.warning("Invalid transcription language in config, using %r", DEFAULTS["language"])
            self._data["language"] = DEFAULTS["language"]
        if self._data.get("hotkey_mode") not in VALID_HOTKEY_MODES:
            self._data["hotkey_mode"] = "toggle"
        if self._data.get("transcription_hotkey") not in VALID_HOTKEY_KEYS:
            self._data["transcription_hotkey"] = "KEY_LEFTALT"

        try:
            self._data["history_size"] = max(10, min(100, int(self._data.get("history_size", 50))))
        except (TypeError, ValueError):
            self._data["history_size"] = 50
        try:
            self._data["tts_speed"] = max(0.5, min(2.0, float(self._data.get("tts_speed", 1.0))))
        except (TypeError, ValueError):
            self._data["tts_speed"] = 1.0
        if not isinstance(self._data.get("notes_folder", ""), str):
            self._data["notes_folder"] = ""
        if self._data.get("tts_provider") not in VALID_TTS_PROVIDERS:
            self._data["tts_provider"] = DEFAULTS["tts_provider"]
        if not isinstance(self._data.get("tts_voice", ""), str):
            self._data["tts_voice"] = ""
        if not isinstance(self._data.get("tts_openai_model", ""), str):
            self._data["tts_openai_model"] = DEFAULTS["tts_openai_model"]
        if self._data.get("tts_openai_voice") not in VALID_OPENAI_TTS_VOICES:
            self._data["tts_openai_voice"] = DEFAULTS["tts_openai_voice"]
        self._data["tts_openai_consent"] = self._data.get("tts_openai_consent") is True

        if not isinstance(self._data.get("compose_signature_text", ""), str):
            self._data["compose_signature_text"] = ""
        self._data["compose_signature_auto_append"] = bool(self._data.get("compose_signature_auto_append", False))
        if not isinstance(self._data.get("compose_custom_preset_text", ""), str):
            self._data["compose_custom_preset_text"] = ""

        self._data["openai_api_key_env"] = _normalize_env_var_name(
            self._data.get("openai_api_key_env", DEFAULTS["openai_api_key_env"])
        )
        self._data["tts_openai_api_key_env"] = _normalize_env_var_name(
            self._data.get("tts_openai_api_key_env"), DEFAULTS["tts_openai_api_key_env"]
        )
        self._data["openai_provider_key_env"] = self.openai_provider_key_env
        self._data["openrouter_provider_key_env"] = self.openrouter_provider_key_env
        self._data["openai_provider_model"] = self.openai_provider_model
        self._data["openrouter_provider_model"] = self.openrouter_provider_model
        self._data.pop("openai_api_key", None)

        if self._data.get("llm_provider") not in VALID_LLM_PROVIDERS:
            self._data["llm_provider"] = DEFAULTS["llm_provider"]
        try:
            self._data["llm_base_url"] = _normalize_base_url(self._data.get("llm_base_url", ""))
        except ValueError:
            self._data["llm_base_url"] = ""
            self._has_unsafe_llm_base_url = True
            logger.warning("Removed unsafe LLM base URL from configuration")
        self._data["llm_model"] = _normalize_model(self._data.get("llm_model", DEFAULTS["llm_model"]))
        provider = self._data["llm_provider"]
        self._data["llm_model"] = migrate_retired_chat_model(self._data["llm_model"], provider)
        for key, owner in (("openai_provider_model", "openai"), ("openrouter_provider_model", "openrouter")):
            value = self._data.get(key)
            if isinstance(value, str):
                self._data[key] = migrate_retired_chat_model(value, owner)

        if "workflows" not in self._data or not isinstance(self._data["workflows"], dict):
            self._data["workflows"] = {}

        wf = self._data["workflows"]
        for k, v in DEFAULTS["workflows"].items():
            if k not in wf:
                if isinstance(v, dict):
                    wf[k] = _deep_merge(v, {})
                elif isinstance(v, list):
                    wf[k] = list(v)
                else:
                    wf[k] = v

        if wf.get("text_improver_tone") not in VALID_TONES:
            wf["text_improver_tone"] = "neutral"
        if wf.get("emoji_density") not in VALID_EMOJI_DENSITIES:
            wf["emoji_density"] = "mittel"
        preset_value = wf.get("writing_preset")
        canonical_preset, migrated_tone = migrate_preset_selection(preset_value)
        wf["writing_preset"] = canonical_preset
        if migrated_tone is not None:
            wf["text_improver_tone"] = migrated_tone
        wf["custom_terms"] = _sanitize_terms(wf.get("custom_terms"))
        wf["replacements"] = _sanitize_replacements(wf.get("replacements"))


def _normalize_env_var_name(value: Any, default: str = DEFAULTS["openai_api_key_env"]) -> str:
    if not isinstance(value, str):
        return default
    candidate = value.strip().upper()
    if not candidate or not ENV_VAR_NAME_RE.fullmatch(candidate):
        return default
    return candidate


def _normalize_base_url(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("LLM base URL must be a string")
    candidate = value.strip()
    if not candidate:
        return ""
    if any(char.isspace() or unicodedata.category(char) in {"Cc", "Cf"} for char in candidate):
        raise ValueError("LLM base URL must not contain whitespace or control characters")

    try:
        parsed = urlsplit(candidate)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise ValueError("LLM base URL must contain a valid host and port") from exc

    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("LLM base URL must use http or https")
    if not hostname or parsed.username is not None or parsed.password is not None:
        raise ValueError("LLM base URL must not contain credentials and requires a host")
    if "%" in hostname:
        raise ValueError("LLM base URL must not use an encoded host")
    if port is not None and not 0 <= port <= 65535:
        raise ValueError("LLM base URL must contain a valid port")

    if _looks_like_alternate_numeric_ipv4(hostname):
        raise ValueError("LLM base URL must use a canonical IP address")
    if parsed.scheme.lower() == "https":
        return candidate

    if hostname.lower() == "localhost":
        return candidate

    try:
        address = ipaddress.ip_address(hostname)
    except ValueError as exc:
        raise ValueError("LLM base URL requires HTTPS for non-local endpoints") from exc

    if str(address) != hostname:
        raise ValueError("LLM base URL must use a canonical IP address")
    if address.version == 6 and str(address) == "::1":
        return candidate
    if address.version == 4 and (
        str(address) == "127.0.0.1" or any(address in network for network in PRIVATE_IPV4_NETWORKS)
    ):
        return candidate
    raise ValueError("LLM base URL requires HTTPS for non-local endpoints")


def normalize_transcription_language(value: Any) -> str:
    """Return a Whisper language code such as 'de', or 'auto' for detection."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Sprache darf nicht leer sein (z. B. 'de', oder 'auto' für automatische Erkennung)")
    candidate = value.strip().lower()
    candidate = _TRANSCRIPTION_LANGUAGE_ALIASES.get(candidate, candidate)
    if candidate == "auto" or TRANSCRIPTION_LANGUAGE_RE.fullmatch(candidate):
        return candidate
    raise ValueError(f"Ungueltige Sprache: {value!r}. Erwartet z. B. 'de', 'en' oder 'auto'")


def normalize_llm_api_key_env(value: Any) -> str:
    """Return the canonical environment-variable name used for an LLM key."""
    return _normalize_env_var_name(value)


def validate_llm_provider_settings(provider: Any, base_url: Any) -> tuple[str, str]:
    """Validate a provider candidate without mutating a live configuration."""
    if provider not in VALID_LLM_PROVIDERS:
        raise ValueError(f"Ungueltiger LLM-Anbieter: {provider!r}")
    if provider == "openai":
        return provider, ""
    normalized_base_url = _normalize_base_url(base_url)
    if not normalized_base_url:
        raise ValueError("LLM base URL is required for non-OpenAI providers")
    return provider, normalized_base_url


def _looks_like_alternate_numeric_ipv4(hostname: str) -> bool:
    parts = hostname.split(".")
    if not parts or not all(NUMERIC_HOST_PART_RE.fullmatch(part) for part in parts):
        return False
    try:
        address = ipaddress.IPv4Address(hostname)
    except ValueError:
        return True
    return str(address) != hostname


def _normalize_model(value: Any) -> str:
    if not isinstance(value, str):
        return DEFAULTS["llm_model"]
    candidate = value.strip()
    return candidate or DEFAULTS["llm_model"]


def _sanitize_terms(values: Any) -> list[str]:
    if not isinstance(values, list):
        return []
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if not isinstance(value, str):
            continue
        term = value.strip()
        if not term or term in seen:
            continue
        seen.add(term)
        result.append(term)
    return result


def _sanitize_replacements(values: Any) -> list[dict[str, str]]:
    """Fixed spoken -> written rules ("n acht n" -> "n8n"); invalid entries are dropped."""
    if not isinstance(values, list):
        return []
    result: list[dict[str, str]] = []
    seen: set[str] = set()
    for value in values:
        if not isinstance(value, dict):
            continue
        spoken, written = value.get("spoken"), value.get("written")
        if not isinstance(spoken, str) or not isinstance(written, str):
            continue
        spoken = spoken.strip()
        if not spoken or spoken.lower() in seen:
            continue
        seen.add(spoken.lower())
        result.append({"spoken": spoken, "written": written})
    return result


def _deep_copy_without_legacy_key(data: dict[str, Any]) -> dict[str, Any]:
    payload = copy.deepcopy(data)
    payload.pop("openai_api_key", None)
    return payload


def _deep_merge(base: dict, override: dict) -> dict:
    result = copy.deepcopy(base)
    for key, val in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(val, dict):
            result[key] = _deep_merge(result[key], val)
        else:
            result[key] = copy.deepcopy(val)
    return result


Config = BlitztextConfig
