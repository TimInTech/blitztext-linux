"""Build interactive agent commands for copying. No Qt, clipboard or execution."""
from __future__ import annotations

import os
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
    # Flag and value emitted for LaunchProfile.plan_mode.
    plan_args: tuple[str, str] | None = None
    effort_levels: tuple[str, ...] = ()
    extra_dirs: bool = True
    # True if the help declares them writable. False does not promise read-only access.
    extra_dirs_writable: bool = False
    prompt: bool = True

    @property
    def plan_mode(self) -> bool:
        return self.plan_args is not None

    @property
    def plan_kind(self) -> str | None:
        """What plan_mode really selects: "plan", or only "read-only" for Codex."""
        return self.plan_args[1] if self.plan_args else None


_EFFORT = ("low", "medium", "high", "xhigh", "max")
_CAPABILITIES = {
    AgentCli.CLAUDE: CliCapabilities(
        "--dangerously-skip-permissions", plan_args=("--permission-mode", "plan"), effort_levels=_EFFORT
    ),
    # Codex has no effort flag; docs/agent-launch.md explains the --config exception.
    AgentCli.CODEX: CliCapabilities(
        "--dangerously-bypass-approvals-and-sandbox", plan_args=("--sandbox", "read-only"),
        effort_levels=("low", "medium", "high"), extra_dirs_writable=True,
    ),
    AgentCli.ANTIGRAVITY: CliCapabilities(
        "--dangerously-skip-permissions", plan_args=("--mode", "plan"), effort_levels=_EFFORT
    ),
    AgentCli.GEMINI: CliCapabilities("--yolo", plan_args=("--approval-mode", "plan")),
    AgentCli.HERMES: CliCapabilities(
        "--yolo", effort_levels=("none", "minimal", *_EFFORT, "ultra"), extra_dirs=False, prompt=False
    ),
}

# C0 (except line feed), DEL, C1 and the Unicode bidi controls: they can act on the
# terminal or make the pasted line look different from what it runs.
_CONTROLS = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")
# These select or inject the code that runs instead of configuring the agent.
_UNSAFE_ENV = re.compile(r"PATH|ENV|BASH_ENV|NODE_OPTIONS|LD_.*|PYTHON.*")
# Whole name parts, so WEBHOOK_URL stays usable while HERMES_ACCEPT_HOOKS does not.
_APPROVAL_ENV = re.compile(
    r"(?:^|_)(?:YOLO|HOOKS?|ACCEPT|APPROV[A-Z]*|PERMISSIONS?|BYPASS|TRUST(?:ED)?)(?:_|$)", re.IGNORECASE
)


def capabilities(cli: AgentCli) -> CliCapabilities:
    """Options supported by the captured interactive help on both hosts (Hermes: z2)."""
    return _CAPABILITIES[cli]


def _text(value: object, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or _CONTROLS.search(value):
        raise ValueError("Invalid command text")
    if not allow_empty and not value.strip():
        raise ValueError("Expected non-empty text")
    return value


def _validate_env(env: Mapping[str, str], *, autonomous: bool) -> None:
    if not isinstance(env, Mapping):
        raise ValueError("Expected an environment mapping")
    for key, value in env.items():
        if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", key):
            raise ValueError("Invalid environment variable name")
        if _UNSAFE_ENV.fullmatch(key):
            raise ValueError("Environment variable could run other code")
        if not autonomous and _APPROVAL_ENV.search(key):
            raise ValueError("Environment variable for approvals or hooks requires autonomous mode")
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
    _validate_env(profile.env, autonomous=profile.autonomous)
    return options


def parse_profile(data: object) -> LaunchProfile:
    """Decode one features.agent_profiles entry; ValueError states why it is unusable."""
    if not isinstance(data, dict):
        raise ValueError("Expected a profile object")
    fields = data.copy()
    for key in ("model", "effort"):  # Cleared form fields mean "use the CLI default".
        if isinstance(fields.get(key), str) and not fields[key].strip():
            fields[key] = None
    if isinstance(fields.get("env"), dict):
        fields["env"] = fields["env"].copy()
    try:
        fields["cli"] = AgentCli(fields.get("cli"))
    except ValueError as exc:
        raise ValueError("Unknown agent CLI") from exc
    try:
        profile = LaunchProfile(**fields)
    except TypeError as exc:
        raise ValueError("Missing or unknown profile field") from exc
    _validate_profile(profile)
    return profile


def profile_from_dict(data: object) -> LaunchProfile | None:
    """Like parse_profile, but skip invalid profiles as a unit."""
    try:
        return parse_profile(data)
    except ValueError:
        return None


def _expand(path: Path) -> Path:
    # Quoting stops the shell from expanding "~", so it has to happen here.
    try:
        return path.expanduser()
    except RuntimeError as exc:
        raise ValueError("Unknown home directory") from exc


def _main_directory(path: Path) -> Path:
    path = _expand(path)
    if not path.is_absolute():
        # A relative target would depend on the terminal's directory and CDPATH.
        raise ValueError("Main directory must be absolute")
    return path


def parse_workspace(data: object) -> Workspace:
    """Decode one features.agent_workspaces entry; ValueError states why it is unusable."""
    if not isinstance(data, dict) or data.keys() - {"main_dir", "extra_dirs"}:
        raise ValueError("Expected a workspace object with known fields")
    extra = data.get("extra_dirs", [])
    if not isinstance(extra, list):
        raise ValueError("Expected a list of extra directories")
    return Workspace(
        _main_directory(Path(_text(data.get("main_dir")))),
        tuple(_expand(Path(_text(path))) for path in extra),
    )


def workspace_from_dict(data: object) -> Workspace | None:
    """Like parse_workspace, but skip invalid workspaces as a unit."""
    try:
        return parse_workspace(data)
    except ValueError:
        return None


def _extra_directory(path: Path) -> str:
    value = _text(str(_expand(path)))
    return f"./{value}" if value.startswith("-") else value


def _prompt_text(prompt: str) -> str:
    # Without bracketed paste a tab triggers completion instead of being inserted.
    if isinstance(prompt, str):
        prompt = prompt.replace("\r\n", "\n").expandtabs(4)
    return _text(prompt, allow_empty=True)


def build_argv(profile: LaunchProfile, workspace: Workspace, prompt: str | None) -> list[str]:
    """Build raw arguments. Pass workspace.main_dir and profile.env to to_shell_line."""
    options = _validate_profile(profile)
    cli = profile.cli
    if workspace.extra_dirs and not options.extra_dirs:
        raise ValueError("Extra directories unavailable for this CLI")
    if workspace.extra_dirs and profile.plan_mode and options.extra_dirs_writable:
        raise ValueError("Read-only mode conflicts with writable extra directories")
    if prompt is not None:
        prompt = _prompt_text(prompt)
        if prompt and not options.prompt:
            raise ValueError("Interactive start prompt unavailable for this CLI")

    argv = [cli.value]
    if cli == AgentCli.HERMES:
        argv.append("--tui")
    if profile.model is not None:
        argv.append(f"--model={profile.model}")
    if profile.effort is not None:
        if cli == AgentCli.CODEX:
            argv.extend(["--config", f"model_reasoning_effort={profile.effort}"])
        else:
            argv.extend(["--reasoning" if cli == AgentCli.HERMES else "--effort", profile.effort])
    if profile.plan_mode and options.plan_args:
        argv.extend(options.plan_args)
    if profile.autonomous:
        argv.append(options.autonomous_flag)

    dirs = [_extra_directory(path) for path in workspace.extra_dirs]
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
        if cli == AgentCli.CLAUDE and not re.search(r"\s", prompt):
            # "--" may not stop a lone word such as "update" from naming a subcommand.
            prompt += " "
        if cli in (AgentCli.CLAUDE, AgentCli.CODEX):
            # Also ends Claude's variadic --add-dir before the positional prompt.
            argv.extend(["--", prompt])
        else:
            argv.append(f"--prompt-interactive={prompt}")
    return argv


def _env_value(value: str) -> str:
    return os.path.expanduser(value) if value == "~" or value.startswith("~/") else value


def to_shell_line(argv: Sequence[str], *, cwd: Path, env: Mapping[str, str]) -> str:
    """Render a single shell command, preserving literal newlines inside quotes."""
    if not argv or isinstance(argv, str):
        raise ValueError("Expected an argument list")
    _text(argv[0])
    # build_argv never emits user data as a bare option, so the flag proves the opt-in.
    options = argv[:argv.index("--")] if "--" in argv else argv
    autonomous = any(known.autonomous_flag in options for known in _CAPABILITIES.values())
    _validate_env(env, autonomous=autonomous)
    directory = _text(str(_main_directory(cwd)))
    words = [f"{key}={shlex.quote(_env_value(value))}" for key, value in env.items()]
    words.extend(shlex.quote(_text(arg, allow_empty=True)) for arg in argv)
    return f"cd -- {shlex.quote(directory)} && {' '.join(words)}"
