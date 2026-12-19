"""Validated, Qt-free view of the feature-wave settings (``config.features``).

See docs/architecture/feature-wave-2026-12.md. Every value is checked on read so
that a hand-edited or older config never breaks the new features.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROMPT_MODES = ("improve", "shorten", "open")
COLLECTION_BACKENDS = ("local", "vault")
SNIPPET_SOURCES = ("local", "vault")


def _str(value: Any, default: str) -> str:
    return value if isinstance(value, str) else default


def _bool(value: Any, default: bool) -> bool:
    return value if isinstance(value, bool) else default


def _choice(value: Any, choices: tuple[str, ...], default: str) -> str:
    return value if value in choices else default


def _relative_subpath(value: Any, default: str) -> str:
    """Accept only a relative path without '..' parts (stays inside the vault)."""
    if not isinstance(value, str) or not value.strip():
        return default
    path = Path(value.strip())
    if path.is_absolute() or ".." in path.parts:
        return default
    return path.as_posix()


def _dict_list(value: Any) -> tuple[dict[str, Any], ...]:
    if not isinstance(value, list):
        return ()
    return tuple(dict(item) for item in value if isinstance(item, dict))


@dataclass(frozen=True)
class FeatureSettings:
    prompt_target: str = "generic"
    prompt_modes: tuple[str, ...] = ("improve",)
    prompt_deepen: bool = False
    prompt_bundle_checks: bool = True
    collections_backend: str = "local"
    collections_local_dir: str = str(Path.home() / "Blitztext-Notizen" / "Sammlungen")
    collections_vault_dir: str = ""
    collections_vault_subdir: str = "60_Notizen/Blitztext"
    active_collection: str = ""
    snippets_source: str = "local"
    snippets_vault_file: str = "60_Notizen/CLI-Tools/Blitztext-Befehle.md"
    agent_workspaces: tuple[dict[str, Any], ...] = ()
    agent_profiles: tuple[dict[str, Any], ...] = ()

    @classmethod
    def from_mapping(cls, data: Any) -> "FeatureSettings":
        defaults = cls()
        if not isinstance(data, dict):
            return defaults
        modes_raw = data.get("prompt_modes")
        modes = tuple(m for m in modes_raw if m in PROMPT_MODES) if isinstance(modes_raw, list) else ()
        backend = _choice(data.get("collections_backend"), COLLECTION_BACKENDS, defaults.collections_backend)
        vault_dir = _str(data.get("collections_vault_dir"), "")
        if backend == "vault" and not vault_dir.strip():
            # Vault mode without a vault path cannot work; fall back to local files.
            backend = "local"
        return cls(
            prompt_target=_str(data.get("prompt_target"), defaults.prompt_target) or defaults.prompt_target,
            prompt_modes=modes or defaults.prompt_modes,
            prompt_deepen=_bool(data.get("prompt_deepen"), defaults.prompt_deepen),
            prompt_bundle_checks=_bool(data.get("prompt_bundle_checks"), defaults.prompt_bundle_checks),
            collections_backend=backend,
            collections_local_dir=_str(data.get("collections_local_dir"), defaults.collections_local_dir)
            or defaults.collections_local_dir,
            collections_vault_dir=vault_dir,
            collections_vault_subdir=_relative_subpath(
                data.get("collections_vault_subdir"), defaults.collections_vault_subdir
            ),
            active_collection=_str(data.get("active_collection"), ""),
            snippets_source=_choice(data.get("snippets_source"), SNIPPET_SOURCES, defaults.snippets_source),
            snippets_vault_file=_relative_subpath(data.get("snippets_vault_file"), defaults.snippets_vault_file),
            agent_workspaces=_dict_list(data.get("agent_workspaces")),
            agent_profiles=_dict_list(data.get("agent_profiles")),
        )

    @classmethod
    def from_config(cls, config: Any) -> "FeatureSettings":
        return cls.from_mapping(getattr(config, "features", None))

    @property
    def collecting(self) -> bool:
        return bool(self.active_collection.strip())
