"""Build interactive agent commands for copying. No Qt, clipboard or execution."""
from __future__ import annotations

import re
import shlex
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


@dataclass(frozen=True)
class CliCapabilities:
    """Model and autonomous mode are available on every supported CLI."""

    autonomous_flag: str
    plan_flag: str | None = None
    effort_levels: tuple[str, ...] = ()
    extra_dirs: bool = True
    prompt: bool = True

    @property
    def plan_mode(self) -> bool:
        return self.plan_flag is not None


_EFFORT = ("low", "medium", "high", "xhigh", "max")
_CAPABILITIES = {
    AgentCli.CLAUDE: CliCapabilities("--dangerously-skip-permissions", "--permission-mode", _EFFORT),
    AgentCli.CODEX: CliCapabilities("--dangerously-bypass-approvals-and-sandbox"),
    AgentCli.ANTIGRAVITY: CliCapabilities("--dangerously-skip-permissions", "--mode", _EFFORT),
    AgentCli.GEMINI: CliCapabilities("--yolo", "--approval-mode"),
    AgentCli.HERMES: CliCapabilities(
        "--yolo", effort_levels=("none", "minimal", *_EFFORT, "ultra"), extra_dirs=False, prompt=False
    ),
}


def capabilities(cli: AgentCli) -> CliCapabilities:
    """Options supported by the captured interactive help on both hosts (Hermes: z2)."""
    return _CAPABILITIES[cli]


def _text(value: object, *, allow_empty: bool = False) -> str:
    # Keep tabs and line feeds, but never paste terminal controls or NUL.
    if not isinstance(value, str) or re.search(r"[\x00-\x08\x0b-\x1f\x7f]", value):
        raise ValueError("Invalid command text")
    if not allow_empty and not value.strip():
        raise ValueError("Expected non-empty text")
    return value


def _validate_env(env: Mapping[str, str]) -> None:
    if not isinstance(env, Mapping):
        raise ValueError("Expected an environment mapping")
    for key, value in env.items():
        if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", key):
            raise ValueError("Invalid environment variable name")
        _text(value, allow_empty=True)


def _validate_profile(profile: LaunchProfile) -> CliCapabilities:
    _text(profile.name)
    if not isinstance(profile.cli, AgentCli):
        raise ValueError("Unknown agent CLI")
    if not isinstance(profile.autonomous, bool) or not isinstance(profile.plan_mode, bool):
        raise ValueError("Launch switches must be booleans")
    if profile.autonomous and profile.plan_mode:
        raise ValueError("Plan mode and autonomous mode are mutually exclusive")
    options = capabilities(profile.cli)
    if profile.plan_mode and not options.plan_mode:
        raise ValueError("Plan mode unavailable for this CLI")
    if profile.effort is not None and profile.effort not in options.effort_levels:
        raise ValueError("Unsupported effort level")
    if profile.model is not None:
        _text(profile.model)
    _validate_env(profile.env)
    return options


def profile_from_dict(data: object) -> LaunchProfile | None:
    """Decode one features.agent_profiles entry, skipping invalid profiles as a unit."""
    if not isinstance(data, dict):
        return None
    try:
        fields = data.copy()
        fields["cli"] = AgentCli(fields["cli"])
        if isinstance(fields.get("env"), dict):
            fields["env"] = fields["env"].copy()
        profile = LaunchProfile(**fields)
        _validate_profile(profile)
    except (KeyError, TypeError, ValueError):
        return None
    return profile


def workspace_from_dict(data: object) -> Workspace | None:
    """Decode one features.agent_workspaces entry without guessing missing paths."""
    if not isinstance(data, dict) or data.keys() - {"main_dir", "extra_dirs"}:
        return None
    extra = data.get("extra_dirs", [])
    if not isinstance(extra, list):
        return None
    try:
        return Workspace(Path(_text(data.get("main_dir"))), tuple(Path(_text(p)) for p in extra))
    except ValueError:
        return None


def _directory(path: Path) -> str:
    # Even "cd -- -" would select the previous directory.
    value = _text(str(path))
    return f"./{value}" if value.startswith("-") else value


def build_argv(profile: LaunchProfile, workspace: Workspace, prompt: str | None) -> list[str]:
    """Build raw arguments. Pass workspace.main_dir and profile.env to to_shell_line."""
    options = _validate_profile(profile)
    cli = profile.cli
    if workspace.extra_dirs and not options.extra_dirs:
        raise ValueError("Extra directories unavailable for this CLI")
    if prompt is not None:
        _text(prompt, allow_empty=True)
        if prompt and not options.prompt:
            raise ValueError("Interactive start prompt unavailable for this CLI")

    argv = [cli.value]
    if cli == AgentCli.HERMES:
        argv.append("--tui")
    if profile.model is not None:
        argv.append(f"--model={profile.model}")
    if profile.effort is not None:
        argv.extend(["--reasoning" if cli == AgentCli.HERMES else "--effort", profile.effort])
    if profile.plan_mode and options.plan_flag:
        argv.extend([options.plan_flag, "plan"])
    if profile.autonomous:
        argv.append(options.autonomous_flag)

    dirs = [_directory(path) for path in workspace.extra_dirs]
    if dirs and cli == AgentCli.CLAUDE:
        argv.extend(["--add-dir", *dirs])
    elif cli == AgentCli.GEMINI:
        for path in dirs:
            if "," in path:
                raise ValueError("Gemini splits directory names at commas")
            argv.extend(["--include-directories", path])
    else:
        for path in dirs:
            argv.extend(["--add-dir", path])

    if prompt:
        if cli in (AgentCli.CLAUDE, AgentCli.CODEX):
            # Also ends Claude's variadic --add-dir before the positional prompt.
            argv.extend(["--", prompt])
        else:
            argv.append(f"--prompt-interactive={prompt}")
    return argv


def to_shell_line(argv: Sequence[str], *, cwd: Path, env: Mapping[str, str]) -> str:
    """Render a single shell command, preserving literal newlines inside quotes."""
    if not argv or isinstance(argv, str):
        raise ValueError("Expected an argument list")
    _text(argv[0])
    _validate_env(env)
    words = [f"{key}={shlex.quote(value)}" for key, value in env.items()]
    words.extend(shlex.quote(_text(arg, allow_empty=True)) for arg in argv)
    return f"cd -- {shlex.quote(_directory(cwd))} && {' '.join(words)}"
