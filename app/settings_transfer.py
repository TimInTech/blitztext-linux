"""Export and import of settings without secret values (Qt-free).

Stub from docs/architecture/feature-wave-2026-12.md; the package SN+CF fills it in.
Signatures are binding.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.config import BlitztextConfig

SCHEMA_VERSION = 1


def export_settings(config: "BlitztextConfig") -> dict[str, Any]:
    raise NotImplementedError("settings_transfer: package SN+CF")


def write_export(data: dict[str, Any], path: Path) -> None:
    raise NotImplementedError("settings_transfer: package SN+CF")


def read_import(path: Path) -> dict[str, Any]:
    raise NotImplementedError("settings_transfer: package SN+CF")


def apply_import(config: "BlitztextConfig", data: dict[str, Any]) -> list[str]:
    raise NotImplementedError("settings_transfer: package SN+CF")
