"""Command snippets read from a Markdown file (Qt-free).

Stub from docs/architecture/feature-wave-2026-12.md; the package SN+CF fills it in.
Signatures are binding.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Snippet:
    title: str
    command: str
    group: str = ""


def parse_snippets(markdown: str) -> list[Snippet]:
    raise NotImplementedError("snippets: package SN+CF")


def load_snippets(path: Path) -> list[Snippet]:
    raise NotImplementedError("snippets: package SN+CF")


def default_local_path() -> Path:
    return Path.home() / ".config" / "blitztext-linux" / "snippets.md"


def ensure_local_default(path: Path) -> Path:
    raise NotImplementedError("snippets: package SN+CF")


def looks_secret(command: str) -> bool:
    raise NotImplementedError("snippets: package SN+CF")
