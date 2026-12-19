"""Prompt profiles per target agent (Qt-free data).

Stub from docs/architecture/feature-wave-2026-12.md; the package R1+P1 fills it in.
Signatures are binding.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

DEFAULT_TARGET_KEY = "generic"


@dataclass(frozen=True)
class PromptTarget:
    key: str
    label: str
    guidance: str
    max_words: int
    sources: tuple[str, ...] = ()


# Filled by R1 from the official prompting guides (with sources and date).
TARGETS: Mapping[str, PromptTarget] = {
    DEFAULT_TARGET_KEY: PromptTarget(DEFAULT_TARGET_KEY, "Allgemein / General", "", 400),
}


def get_target(key: str) -> PromptTarget:
    """Return the profile for ``key``; unknown keys fall back to the generic profile."""
    return TARGETS.get(key, TARGETS[DEFAULT_TARGET_KEY])
