"""Export and import of settings without secret values (Qt-free).

Only settings listed in ``app.config.DEFAULTS`` travel. Imported values pass the
same validation as a config file that is loaded from disk.

See docs/snippets-and-settings-transfer.md.
"""
from __future__ import annotations

import copy
import json
import os
import re
import tempfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app import __version__
from app.config import DEFAULTS, BlitztextConfig
from app.feature_settings import FeatureSettings
from app.snippets import contains_known_key, looks_secret

SCHEMA_VERSION = 1

_SECRET_NAME_RE = re.compile(r"(?i)(?:^|_)(?:api_?key|key|token|secret|password)$|apikey$")
_TTS_ENV = "tts_openai_api_key_env"
_BLOCKS = ("workflows", "features")

# Adopted on import, but they depend on the machine: the user should check them.
_REVIEW_KEYS = (
    "notes_folder",
    "audio_device",
    "tts_voice",
    "llm_base_url",
    "features.collections_local_dir",
    "features.collections_vault_dir",
    "features.agent_workspaces",
    "features.agent_profiles",
)


class SettingsImportError(ValueError):
    """The file is not a settings export this version can read."""


class ImportResult(list):
    """List of skipped keys; ``review`` names adopted keys to check by hand."""

    def __init__(self, skipped: list[str], review: list[str]) -> None:
        super().__init__(skipped)
        self.review = review


def _is_secret_name(name: str) -> bool:
    return not name.lower().endswith("_env") and _SECRET_NAME_RE.search(name) is not None


def _scrub(value: Any, path: str, removed: list[str], *, strict: bool = False) -> Any:
    """Return ``value`` without secret-named entries and secret-looking strings.

    ``strict`` additionally applies the snippet heuristics; it is used for
    environment blocks and URLs, where free text is not expected.
    """
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            child = f"{path}.{key}" if path else str(key)
            child_strict = strict or str(key) in ("env", "llm_base_url")
            if _is_secret_name(str(key)) or (
                isinstance(item, str) and (looks_secret if child_strict else contains_known_key)(item)
            ):
                removed.append(child)
                continue
            result[key] = _scrub(item, child, removed, strict=child_strict)
        return result
    if isinstance(value, list):
        items = []
        for item in value:
            if isinstance(item, str) and (looks_secret if strict else contains_known_key)(item):
                removed.append(path)
                continue
            items.append(_scrub(item, path, removed, strict=strict))
        return items
    return copy.deepcopy(value)


def export_settings(config: "BlitztextConfig") -> dict[str, Any]:
    source = config.as_dict()
    # Mirror save(): a derived Cloud-TTS variable must stay derived on the other machine.
    if not config._tts_env_explicit:
        source.pop(_TTS_ENV, None)

    settings: dict[str, Any] = {}
    for key, default in DEFAULTS.items():
        if key not in source:
            continue
        if key in _BLOCKS:
            block = source[key] if isinstance(source[key], dict) else {}
            settings[key] = {k: block[k] for k in default if k in block}
        else:
            settings[key] = source[key]

    return {
        "schema_version": SCHEMA_VERSION,
        "app_version": __version__,
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "config": _scrub(settings, "", []),
    }


def write_export(data: dict[str, Any], path: Path) -> None:
    """Write JSON atomically; the file is 0600 from its first byte."""
    path = Path(path)
    payload = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".blitztext-export-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write(payload)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _check_schema(data: Any) -> None:
    if not isinstance(data, dict):
        raise SettingsImportError("not a Blitztext settings export")
    version = data.get("schema_version")
    if type(version) is not int or version != SCHEMA_VERSION:
        raise SettingsImportError(
            f"unsupported schema_version {version!r}, expected {SCHEMA_VERSION}"
        )
    if not isinstance(data.get("config"), dict):
        raise SettingsImportError("export contains no settings")


def read_import(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise SettingsImportError(f"settings file could not be read: {exc}") from exc
    _check_schema(data)
    return data


def _same_type(value: Any, default: Any) -> bool:
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, (int, float)):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, type(default))


def _validated(data: dict[str, Any]) -> BlitztextConfig:
    """Run ``data`` through the regular config loader, without touching real files."""
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "config.json").write_text(json.dumps(data), encoding="utf-8")
        return BlitztextConfig(config_dir=Path(folder))


def _get(data: dict[str, Any], dotted: str) -> Any:
    block, _, key = dotted.rpartition(".")
    return data[block][key] if block else data[key]


def _put(data: dict[str, Any], dotted: str, value: Any) -> None:
    block, _, key = dotted.rpartition(".")
    target = data.setdefault(block, {}) if block else data
    target[key] = copy.deepcopy(value)


def _feature_value(settings: FeatureSettings, key: str) -> Any:
    value = asdict(settings)[key]
    return list(value) if isinstance(value, tuple) else value


def apply_import(config: "BlitztextConfig", data: dict[str, Any]) -> list[str]:
    """Merge an export into ``config`` in memory; the caller saves it.

    Returns an :class:`ImportResult`: the skipped keys (unknown, secret or
    invalid; the current value stays) plus ``review`` for machine-specific ones.
    """
    _check_schema(data)
    skipped: list[str] = []
    incoming = _scrub(data["config"], "", skipped)

    # Known keys with a plausible type, addressed as "key" or "block.key".
    values: dict[str, Any] = {}
    for key, value in incoming.items():
        if key not in DEFAULTS:
            skipped.append(key)
        elif key in _BLOCKS:
            if not isinstance(value, dict):
                skipped.append(key)
                continue
            for name, item in value.items():
                dotted = f"{key}.{name}"
                if name in DEFAULTS[key] and _same_type(item, DEFAULTS[key][name]):
                    values[dotted] = item
                else:
                    skipped.append(dotted)
        elif _same_type(value, DEFAULTS[key]):
            values[key] = value
        else:
            skipped.append(key)

    current = config.as_dict()
    # Present only if explicit at the source (see export_settings).
    current.pop(_TTS_ENV, None)
    if config._tts_env_explicit and _TTS_ENV in skipped:
        current[_TTS_ENV] = config.tts_openai_api_key_env

    candidate = copy.deepcopy(current)
    fallback_input = copy.deepcopy(current)
    for dotted, value in values.items():
        _put(candidate, dotted, value)
        _put(fallback_input, dotted, None)
    checked = _validated(candidate).as_dict()
    fallback = _validated(fallback_input).as_dict()
    features = FeatureSettings.from_mapping(candidate.get("features"))

    merged = copy.deepcopy(current)
    for dotted, value in values.items():
        if dotted.startswith("features."):
            name = dotted.split(".", 1)[1]
            result = _feature_value(features, name)
            rejected = result != value and result == _feature_value(FeatureSettings(), name)
        else:
            result = _get(checked, dotted)
            # Changed to what an unusable value yields: the validation rejected it.
            rejected = result != value and result == _get(fallback, dotted)
        if rejected:
            skipped.append(dotted)
            if dotted == _TTS_ENV and config._tts_env_explicit:
                merged[_TTS_ENV] = config.tts_openai_api_key_env
        else:
            _put(merged, dotted, result)

    final = _validated(merged)
    config._data = final._data
    config._tts_env_explicit = final._tts_env_explicit
    config._has_unsafe_llm_base_url = final._has_unsafe_llm_base_url

    skipped = list(dict.fromkeys(skipped))
    review = [k for k in _REVIEW_KEYS if k in values and k not in skipped and values[k]]
    return ImportResult(skipped, review)
