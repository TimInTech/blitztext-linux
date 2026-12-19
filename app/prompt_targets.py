"""Prompt profiles per target agent (Qt-free data).

Sources, retrieval date and the line between documented advice and our own
assumptions are recorded in docs/prompt-targets.md. ``max_words`` is our own
budget: none of the guides states a prompt length.

The guidance must stay compatible with the OPEN mode, so it never asks for file
names, libraries or commands the user did not say.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

DEFAULT_TARGET_KEY = "generic"


@dataclass(frozen=True)
class PromptTarget:
    key: str
    label: str
    guidance: str
    max_words: int
    sources: tuple[str, ...] = ()


_CLAUDE_CODE_URL = "https://code.claude.com/docs/en/best-practices"
_CODEX_URLS = (
    "https://learn.chatgpt.com/guides/best-practices",
    "https://learn.chatgpt.com/docs/prompting",
)
_ANTIGRAVITY_URLS = (
    "https://antigravity.google/docs/learn/prompting",
    "https://antigravity.google/docs/cli/best-practices/",
)
_GEMINI_URL = "https://aistudio.google.com/docs/prompting-strategies"
_HERMES_URL = "https://hermesagent.com/docs/guides/tips"

_TARGETS = (
    PromptTarget(
        DEFAULT_TARGET_KEY,
        "Allgemein / General",
        "State the goal and what done looks like, in plain direct sentences.\n"
        "Give the reasons and preferences the agent cannot discover by itself.\n"
        "Leave out standing project rules and generic advice such as 'be thorough'.",
        300,
        (_CLAUDE_CODE_URL, _CODEX_URLS[0], _ANTIGRAVITY_URLS[0]),
    ),
    PromptTarget(
        "claude_code",
        "Claude Code",
        "Describe the symptom or wish and the done state, with a pass/fail check.\n"
        "Ask for evidence of success: what was run or observed, not a bare claim.\n"
        "Include preferences and reasons the code cannot reveal; omit what it can.\n"
        "No 'think step by step', 'be thorough' or capitalised emphasis.",
        350,
        (_CLAUDE_CODE_URL,),
    ),
    PromptTarget(
        "codex",
        "OpenAI Codex",
        "Use short parts: Goal, Context, Constraints, Done when; drop empty ones.\n"
        "Keep it brief: only details that change the result.\n"
        "Do not describe a process or add standing project rules.",
        250,
        _CODEX_URLS,
    ),
    PromptTarget(
        "antigravity",
        "Google Antigravity",
        "State the goal, constraints and definition of done up front.\n"
        "Say explicitly what must stay untouched, if the user said so.\n"
        "End with how to prove the work is done.\n"
        "Leave out standing project conventions.",
        300,
        _ANTIGRAVITY_URLS,
    ),
    PromptTarget(
        "gemini",
        "Gemini / AI Studio",
        "Be precise and direct; no persuasive or padded wording.\n"
        "Use one delimiter style (Markdown headings); define ambiguous terms.\n"
        "Put context first and the task with its critical constraints last.\n"
        "State the expected output format; do not ask to see the reasoning.",
        300,
        (_GEMINI_URL,),
    ),
    PromptTarget(
        "hermes",
        "Hermes Agent",
        "Put all context, error messages and expected behaviour in this one message.\n"
        "Describe the goal, not a step-by-step list.\n"
        "Be specific; leave out recurring project rules.",
        250,
        (_HERMES_URL,),
    ),
)

TARGETS: Mapping[str, PromptTarget] = MappingProxyType({t.key: t for t in _TARGETS})


def get_target(key: str) -> PromptTarget:
    """Return the profile for ``key``; unknown keys fall back to the generic profile."""
    return TARGETS.get(key, TARGETS[DEFAULT_TARGET_KEY])
