"""Named dictation collections: one Markdown file per collection (Qt-free).

Stub from docs/architecture/feature-wave-2026-12.md; the package S1 fills it in.
Signatures are binding.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.feature_settings import FeatureSettings

DEFAULT_COLLECTION = "Diktat"


@dataclass(frozen=True)
class Collection:
    name: str
    path: Path


def sanitize_name(name: str) -> str:
    raise NotImplementedError("note_collections: package S1")


class CollectionStore:
    def __init__(self, root: Path, *, vault: bool = False) -> None:
        self.root = root
        self.vault = vault

    def list(self) -> list[Collection]:
        raise NotImplementedError("note_collections: package S1")

    def get_or_create(self, name: str) -> Collection:
        raise NotImplementedError("note_collections: package S1")

    def rename(self, old: str, new: str) -> Collection:
        raise NotImplementedError("note_collections: package S1")

    def append(self, name: str, text: str, *, when: datetime | None = None) -> Path:
        raise NotImplementedError("note_collections: package S1")

    def read(self, name: str) -> str:
        raise NotImplementedError("note_collections: package S1")

    def write(self, name: str, text: str) -> None:
        raise NotImplementedError("note_collections: package S1")

    def obsidian_uri(self, name: str) -> str | None:
        raise NotImplementedError("note_collections: package S1")


def store_from_settings(settings: "FeatureSettings") -> CollectionStore:
    raise NotImplementedError("note_collections: package S1")
