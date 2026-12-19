"""Tests for the prompt generator core (Qt-free, no LLM call)."""
from __future__ import annotations

import re
from itertools import combinations

import pytest

from app.prompt_builder import (
    PromptMode,
    PromptOptions,
    build_system_prompt,
    build_user_message,
)
from app.prompt_targets import DEFAULT_TARGET_KEY, TARGETS, get_target

TARGET_KEYS = ("generic", "claude_code", "codex", "antigravity", "gemini", "hermes")

MODE_MARKERS = {
    PromptMode.IMPROVE: "Improve:",
    PromptMode.SHORTEN: "Shorten:",
    PromptMode.OPEN: "Open:",
}

MODE_COMBINATIONS = [
    frozenset(combo)
    for size in range(1, len(PromptMode) + 1)
    for combo in combinations(PromptMode, size)
]


@pytest.mark.parametrize("modes", MODE_COMBINATIONS)
def test_each_mode_combination_is_visible(modes):
    prompt = build_system_prompt(PromptOptions(modes=modes))
    for mode, marker in MODE_MARKERS.items():
        assert (marker in prompt) is (mode in modes)


def test_open_forbids_prescriptions():
    prompt = build_system_prompt(PromptOptions(modes=frozenset({PromptMode.OPEN})))
    assert "Do not prescribe files, libraries, architecture or approach" in prompt


def test_empty_modes_behave_like_improve():
    assert build_system_prompt(PromptOptions(modes=frozenset())) == build_system_prompt(PromptOptions())


@pytest.mark.parametrize("modes", MODE_COMBINATIONS)
def test_deepen_and_bundle_checks_toggle(modes):
    for deepen in (False, True):
        for bundle in (False, True):
            prompt = build_system_prompt(
                PromptOptions(modes=modes, deepen=deepen, bundle_checks=bundle)
            )
            assert ("Deeper, not bigger" in prompt) is deepen
            assert ("run the checks once" in prompt) is bundle
            assert ("Because of Open" in prompt) is (deepen and PromptMode.OPEN in modes)


@pytest.mark.parametrize("language, name", [("de", "German"), ("en", "English"), ("xx", "German")])
def test_language(language, name):
    assert f"Write the prompt in {name}." in build_system_prompt(PromptOptions(language=language))


def test_all_targets_are_defined():
    assert set(TARGETS) == set(TARGET_KEYS)


@pytest.mark.parametrize("key", TARGET_KEYS)
def test_target_profile_and_budget(key):
    target = get_target(key)
    assert target.key == key
    assert 1 <= len(target.guidance.splitlines()) <= 6
    assert target.sources and all(url.startswith("https://") for url in target.sources)
    prompt = build_system_prompt(PromptOptions(target=key))
    assert target.guidance in prompt
    assert f"at most about {target.max_words} words" in prompt


def test_unknown_target_falls_back_to_generic():
    assert get_target("deepseek") is TARGETS[DEFAULT_TARGET_KEY]
    assert build_system_prompt(PromptOptions(target="deepseek")) == build_system_prompt(PromptOptions())


def test_raw_text_is_passed_unchanged():
    raw = "  Baue in Blitztext einen Knopf, der ähm ...\n`run.sh --help` nutzt  "
    assert build_user_message(raw, PromptOptions()) == raw


def test_codex_open_prompt_names_no_files_and_demands_acceptance():
    prompt = build_system_prompt(
        PromptOptions(target="codex", modes=frozenset({PromptMode.OPEN}), deepen=True)
    )
    assert "acceptance criteria" in prompt
    assert not re.search(r"\b[\w/-]+\.(md|py|json|toml|sh)\b", prompt)


def test_deterministic():
    first = PromptOptions(modes=frozenset([PromptMode.OPEN, PromptMode.SHORTEN, PromptMode.IMPROVE]))
    second = PromptOptions(modes=frozenset([PromptMode.IMPROVE, PromptMode.OPEN, PromptMode.SHORTEN]))
    assert build_system_prompt(first) == build_system_prompt(second)
    positions = [build_system_prompt(first).index(marker) for marker in MODE_MARKERS.values()]
    assert positions == sorted(positions)
