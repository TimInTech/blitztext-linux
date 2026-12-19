"""Portable settings, preview and transactional import (Qt-free)."""
from __future__ import annotations

import copy
import json
import math
import os
import re
import tempfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, NamedTuple

from app import __version__
from app.config import DEFAULTS, BlitztextConfig, ConfigError, ENV_VAR_NAME_RE
from app.feature_settings import FeatureSettings
from app.snippets import looks_secret

SCHEMA_VERSION = 1
MAX_BYTES = 1024 * 1024
_TTS_ENV = "tts_openai_api_key_env"
_BLOCKS = ("workflows", "features")
_LOCAL_ONLY = {"tts_openai_consent", "features.active_collection"}
_CONNECTION = {
    key for key in DEFAULTS
    if key.endswith(("_env", "_model", "_provider", "_base_url")) or key in {"backend", "model"}
}
_PATHS = {"notes_folder", "tts_voice", "features.collections_local_dir", "features.collections_vault_dir"}
_REVIEW_KEYS = (
    "notes_folder", "audio_device", "tts_voice", "llm_base_url",
    "features.collections_local_dir", "features.collections_vault_dir",
    "features.agent_workspaces", "features.agent_profiles",
)
_AGENT_FIELDS = {
    "features.agent_workspaces": {"main_dir", "extra_dirs", "name"},
    "features.agent_profiles": {"name", "cli", "model", "effort", "autonomous", "plan_mode", "env"},
}
_SECRET_NAME = re.compile(r"(?i)pass(?:word|wd|phrase)?|pwd|token|secret|key|credential|auth")
_ENV_NAME = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]{0,63}")
MAX_STRING = 10_000
KEEP_BACKUPS = 5

# Mirrors app/agent_launch.py. Switch to agent_launch.parse_profile once the
# feature/agent-launch-core branch is merged, so there is a single rule set.
_PROFILE_CLI = {"claude", "codex", "agy", "gemini", "hermes"}
_PROFILE_EFFORT = {"none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra"}
_PROFILE_MODEL = re.compile(r"[A-Za-z0-9._:/@+-]{1,100}")
_PROFILE_ENV_NAME = re.compile(r"[A-Z_][A-Z0-9_]*")
_PROFILE_ENV_BLOCKED = {"PATH", "ENV", "BASH_ENV", "NODE_OPTIONS"}
_PROFILE_ENV_BLOCKED_PREFIX = ("LD_", "PYTHON")


class SettingsImportError(ValueError):
    """The settings file could not be read or applied safely."""


class Change(NamedTuple):
    key: str
    old: Any
    new: Any
    kind: str


class ImportPreview(list[Change]):
    def __init__(self, changes: list[Change], skipped: list[str]):
        super().__init__(changes)
        self.skipped = list(dict.fromkeys(skipped))


class ImportResult(list[str]):
    """Skipped keys, plus changed machine-specific settings and the recovery file."""

    def __init__(self, skipped: list[str], review: list[str], backup: Path | None):
        super().__init__(skipped)
        self.review = review
        self.backup = backup


def _path(value: str, exporting: bool) -> str:
    home = str(Path.home())
    if exporting:
        if value == home or value.startswith(home + "/"):
            return "~" + value[len(home):]
    elif value == "~" or value.startswith("~/"):
        return home + value[1:]
    return value


def _environment(raw: dict, key: str, omitted: list[str], exporting: bool) -> dict:
    result = {}
    for name, value in raw.items():
        if not _ENV_NAME.fullmatch(name) or looks_secret(name):
            omitted.append(key)
        elif (_SECRET_NAME.search(name) or not isinstance(value, str)
              or not value.startswith(("/", "~/")) or value.startswith("//")
              or looks_secret(value) or looks_secret(f"{name}={value}")):
            omitted.append(f"{key}.{name}")
        else:
            result[name] = _path(value, exporting)
    return result


def _profile_valid(entry: dict) -> bool:
    """Allowlist check for an imported agent profile (see the note on _PROFILE_CLI)."""
    if entry.get("cli") not in _PROFILE_CLI:
        return False
    effort = entry.get("effort")
    if effort is not None and effort not in _PROFILE_EFFORT:
        return False
    model = entry.get("model")
    if model is not None and (not _PROFILE_MODEL.fullmatch(model) or model.startswith("-")):
        return False
    name = entry.get("name", "")
    if not isinstance(name, str) or len(name) > 64 or any(ord(c) < 32 or ord(c) == 127 for c in name):
        return False
    for var in entry.get("env", {}):
        if (not _PROFILE_ENV_NAME.fullmatch(var) or var in _PROFILE_ENV_BLOCKED
                or var.startswith(_PROFILE_ENV_BLOCKED_PREFIX)):
            return False
        if ("ACCEPT_HOOKS" in var or "YOLO" in var) and entry.get("autonomous") is not True:
            return False
    return True


def _too_long(value: Any) -> bool:
    if isinstance(value, str):
        return len(value) > MAX_STRING
    if isinstance(value, dict):
        return any(_too_long(k) or _too_long(v) for k, v in value.items())
    if isinstance(value, list):
        return any(_too_long(v) for v in value)
    return False


def _agents(items: list, key: str, omitted: list[str], exporting: bool) -> list:
    result = []
    for index, item in enumerate(items):
        prefix = f"{key}[{index}]"
        if not isinstance(item, dict):
            omitted.append(prefix)
            continue
        entry = {}
        for name, value in item.items():
            if name not in _AGENT_FIELDS[key]:
                omitted.append(prefix)
                continue
            if name == "env":
                if not isinstance(value, dict):
                    break
                value = _environment(value, prefix + ".env", omitted, exporting)
            elif name == "extra_dirs":
                if not isinstance(value, list) or not all(isinstance(p, str) and not looks_secret(p) for p in value):
                    break
                value = [_path(p, exporting) for p in value]
            elif name in {"autonomous", "plan_mode"}:
                if not isinstance(value, bool):
                    break
            elif value is None and name in {"effort", "model"}:
                pass
            elif not isinstance(value, str) or looks_secret(value):
                break
            elif name == "main_dir":
                value = _path(value, exporting)
            entry[name] = value
        else:
            if entry and (exporting or key != "features.agent_profiles" or _profile_valid(entry)):
                result.append(entry)
                continue
        omitted.append(prefix)
    return result


def _clean(key: str, value: Any, omitted: list[str], exporting: bool) -> Any:
    if key in _AGENT_FIELDS:
        return _agents(value, key, omitted, exporting)
    if isinstance(value, list):
        result = []
        for item in value:
            if key == "workflows.replacements":
                if isinstance(item, dict) and all(
                    isinstance(item.get(k), str) and not looks_secret(item[k]) for k in ("spoken", "written")
                ):
                    result.append({k: item[k] for k in ("spoken", "written")})
                    continue
            elif isinstance(item, str) and not looks_secret(item):
                result.append(item)
                continue
            omitted.append(key)
        return result
    if isinstance(value, str) and key in _PATHS:
        return _path(value, exporting)
    return value


def _flatten(data: dict, skipped: list[str]) -> dict:
    result = {}
    for key, value in data.items():
        if key not in DEFAULTS:
            skipped.append(key)
        elif key in _BLOCKS:
            if not isinstance(value, dict):
                skipped.append(key)
                continue
            for name, item in value.items():
                dotted = f"{key}.{name}"
                if name in DEFAULTS[key]:
                    result[dotted] = item
                else:
                    skipped.append(dotted)
        else:
            result[key] = value
    return result


def _get(data: dict, key: str) -> Any:
    block, _, name = key.rpartition(".")
    return data[block][name] if block else data.get(key)


def _merged(base: dict, values: dict) -> dict:
    data = copy.deepcopy(base)
    for key, value in values.items():
        block, _, name = key.rpartition(".")
        if key == _TTS_ENV and value is None:
            data.pop(key, None)  # explicit marker for provider-derived TTS
        elif block:
            data.setdefault(block, {})[name] = value
        else:
            data[key] = value
    return data


def _usable(key: str, value: Any) -> bool:
    if key == _TTS_ENV and value is None:
        return True
    default = _get(DEFAULTS, key)
    if isinstance(default, float):
        return type(value) in (float, int) and math.isfinite(value)
    if key == "paste_key_delay_ms" and type(value) is int:
        return 0 <= value <= 1000
    if type(value) is not type(default):
        return False
    if isinstance(value, str):
        if key == "notes_folder" and value and not (value == "~" or value.startswith(("/", "~/"))):
            return False  # a relative folder would depend on the working directory
        if key == "llm_base_url" and ("?" in value or "#" in value):
            return False  # query strings and fragments can carry arbitrary credentials
        if key.endswith("_env") and value:
            if len(value) > 48 or not ENV_VAR_NAME_RE.fullmatch(value):
                return False
        if looks_secret(value):
            return False
    return True


def _filtered(raw: dict, skipped: list[str], *, exporting: bool) -> dict:
    values = {}
    for key, value in raw.items():
        if key in _LOCAL_ONLY:
            if not exporting:
                skipped.append(key)
        elif not _usable(key, value) or (not exporting and _too_long(value)):
            skipped.append(key)
        else:
            cleaned = _clean(key, value, skipped, exporting)
            if value and not cleaned and isinstance(value, list):
                skipped.append(key)
            else:
                values[key] = cleaned
    return values


def _require_group(raw: dict, values: dict, skipped: list[str]) -> None:
    if not _CONNECTION.issubset(values) or (
        values["llm_provider"] != "openai" and not values["llm_base_url"]
    ):
        for key in raw.keys() & _CONNECTION:
            values.pop(key, None)
        skipped.extend(key for key in raw if key in _CONNECTION)


def export_settings(config: BlitztextConfig) -> dict[str, Any]:
    source = config.stored_dict()
    source.setdefault(_TTS_ENV, None)
    # Unknown fields can themselves be secrets. Never echo their names to disk.
    raw = _flatten(source, [])
    omitted = []
    values = _filtered(raw, omitted, exporting=True)
    _require_group(raw, values, omitted)
    result = _merged({}, values)
    if _TTS_ENV in values:
        result[_TTS_ENV] = values[_TTS_ENV]
    return {
        "schema_version": SCHEMA_VERSION,
        "app_version": __version__,
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "config": result,
        "omitted": list(dict.fromkeys(omitted)),
    }


def write_export(data: dict[str, Any], path: Path, config_dir: Path | None = None) -> None:
    """Write JSON atomically, private from its first byte.

    Nothing inside the configuration folder may be a target: it holds
    config.json, secrets.env and the backups.
    """
    path = Path(path)
    if path.name == "config.json" or path.resolve().name == "config.json":
        raise SettingsImportError("config.json is reserved")
    if config_dir is not None and path.resolve().is_relative_to(Path(config_dir).resolve()):
        raise SettingsImportError("the configuration folder is reserved")
    payload = (json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    if len(payload) > MAX_BYTES:
        raise SettingsImportError("export too large")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".blitztext-export-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write(payload)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _check_structure(value: Any, depth: int = 0) -> None:
    # Decoder recursion limits vary with the Python version. The deepest
    # supported path is config.features.agent_profiles[index].env.NAME.
    if depth > 16:
        raise SettingsImportError("settings nested too deeply")
    if isinstance(value, dict):
        for name, child in value.items():
            if not isinstance(name, str) or "\0" in name:
                raise SettingsImportError("invalid setting name")
            _check_structure(child, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _check_structure(item, depth + 1)
    elif isinstance(value, str) and "\0" in value:
        raise SettingsImportError("invalid setting value")


def _check_schema(data: Any) -> None:
    if (not isinstance(data, dict) or type(data.get("schema_version")) is not int
            or data["schema_version"] != SCHEMA_VERSION or not isinstance(data.get("config"), dict)):
        raise SettingsImportError("invalid or unsupported settings export")
    _check_structure(data)
    # Also validate direct API calls and escaped lone surrogates in JSON.
    encoded = json.dumps(data, allow_nan=False, ensure_ascii=False, separators=(",", ":")).encode()
    if len(encoded) > MAX_BYTES:
        raise SettingsImportError("invalid settings payload")


def read_import(path: Path) -> dict[str, Any]:
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise SettingsImportError("settings file too large")
        data = json.loads(raw.decode("utf-8-sig"))
        _check_schema(data)
        return data
    except (OSError, ValueError, RecursionError, OverflowError) as exc:
        raise SettingsImportError("settings file could not be read") from exc


def _preview(config: BlitztextConfig, data: dict) -> ImportPreview:
    _check_schema(data)
    skipped = []
    raw = _flatten(data["config"], skipped)
    values = _filtered(raw, skipped, exporting=False)
    current = config.stored_dict()
    draft = copy.copy(config)
    draft.replace_settings(_merged(current, values))
    checked = draft.stored_dict()
    features = asdict(FeatureSettings.from_config(draft))
    for key, value in list(values.items()):
        if key.startswith("features."):
            actual = features[key.split(".")[1]]
            if isinstance(actual, tuple):
                actual = list(actual)
        else:
            actual = _get(checked, key)
        # Reject invalid values instead of overwriting local settings with defaults.
        if actual != value:
            skipped.append(key)
            del values[key]
    _require_group(raw, values, skipped)
    changes = []
    for key, new in values.items():
        old = _get(current, key)
        if old != new:
            kind = "connection" if key in _CONNECTION else "agent" if key in _AGENT_FIELDS else "normal"
            changes.append(Change(key, old, new, kind))
    return ImportPreview(changes, skipped)


def preview_import(config: BlitztextConfig, data: dict[str, Any]) -> ImportPreview:
    """List actual differences only. Neither disk nor live state changes."""
    try:
        return _preview(config, data)
    except (ValueError, TypeError, RecursionError, OverflowError) as exc:
        raise SettingsImportError("invalid settings") from exc


def _backup(config: BlitztextConfig) -> Path:
    config.config_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        payload = config.config_file.read_bytes()
    except FileNotFoundError:
        payload = json.dumps(config.stored_dict(), ensure_ascii=False, indent=2).encode()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = config.config_dir / f"config.json.bak-{stamp}"
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(fd, 0o600)
            stream.write(payload)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    for old in sorted(config.config_dir.glob("config.json.bak-*"))[:-KEEP_BACKUPS]:
        old.unlink(missing_ok=True)
    return path


def apply_import(config: BlitztextConfig, data: dict[str, Any], *, include_connections: bool = False,
                 include_agents: bool = False, expected: ImportPreview | None = None) -> ImportResult:
    """Commit a reviewed import. Connections and agent settings each require explicit opt-in."""
    preview = preview_import(config, data)
    if expected is not None and preview != expected:
        raise SettingsImportError("settings changed since preview")
    allowed = {"normal": True, "connection": include_connections, "agent": include_agents}
    values = {c.key: c.new for c in preview if allowed[c.kind]}
    skipped = preview.skipped + [c.key for c in preview if c.key not in values]
    backup = None
    if values:
        try:
            candidate = _merged(config.stored_dict(), values)
            backup = _backup(config)
            config.replace_settings(candidate, persist=True)
        except (ConfigError, OSError, TypeError, ValueError, OverflowError, RecursionError) as exc:
            raise SettingsImportError("settings could not be saved") from exc
    return ImportResult(skipped, [key for key in _REVIEW_KEYS if key in values], backup)
