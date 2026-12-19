"""Builds the two strings for one prompt-generator LLM call (Qt-free).

Stub from docs/architecture/feature-wave-2026-12.md; the package R1+P1 fills it in.
Signatures are binding.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class PromptMode(str, Enum):
    IMPROVE = "improve"
    SHORTEN = "shorten"
    OPEN = "open"


@dataclass(frozen=True)
class PromptOptions:
    target: str = "generic"
    modes: frozenset[PromptMode] = field(default_factory=lambda: frozenset({PromptMode.IMPROVE}))
    deepen: bool = False
    bundle_checks: bool = True
    language: str = "de"


def build_system_prompt(options: PromptOptions) -> str:
    raise NotImplementedError("prompt_builder: package R1+P1")


def build_user_message(raw_text: str, options: PromptOptions) -> str:
    raise NotImplementedError("prompt_builder: package R1+P1")
