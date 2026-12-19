"""Builds the command line to start a coding-agent CLI; copy only, never executes (Qt-free).

Stub from docs/architecture/feature-wave-2026-12.md; the package A1 fills it in.
Signatures are binding.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Mapping, Sequence


class AgentCli(str, Enum):
    CLAUDE = "claude"
    CODEX = "codex"
    ANTIGRAVITY = "agy"
    GEMINI = "gemini"
    HERMES = "hermes"


@dataclass(frozen=True)
class Workspace:
    main_dir: Path
    extra_dirs: tuple[Path, ...] = ()


@dataclass(frozen=True)
class LaunchProfile:
    name: str
    cli: AgentCli
    model: str | None = None
    effort: str | None = None
    autonomous: bool = False
    plan_mode: bool = False
    env: Mapping[str, str] = field(default_factory=dict)


def build_argv(profile: LaunchProfile, workspace: Workspace, prompt: str | None) -> list[str]:
    raise NotImplementedError("agent_launch: package A1")


def to_shell_line(argv: Sequence[str], *, cwd: Path, env: Mapping[str, str]) -> str:
    raise NotImplementedError("agent_launch: package A1")
