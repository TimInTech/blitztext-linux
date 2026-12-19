"""Interactive command generation only. Never invoke a shell or agent."""
import re
import shlex
from pathlib import Path

import pytest

from app.agent_launch import (
    AgentCli,
    LaunchProfile,
    Workspace,
    build_argv,
    capabilities,
    profile_from_dict,
    to_shell_line,
    workspace_from_dict,
)
from app.feature_settings import FeatureSettings

HELP = Path(__file__).parent / "fixtures" / "cli-help"
ROOT = Path("/srv/repo")
WORKSPACE = Workspace(ROOT, (Path("/srv/Wissen"), Path("-docs")))
PROMPT = "Prüfe das Projekt"
AUTONOMOUS = {
    AgentCli.CLAUDE: "--dangerously-skip-permissions",
    AgentCli.CODEX: "--dangerously-bypass-approvals-and-sandbox",
    AgentCli.ANTIGRAVITY: "--dangerously-skip-permissions",
    AgentCli.GEMINI: "--yolo",
    AgentCli.HERMES: "--yolo",
}


@pytest.mark.parametrize(("cli", "options", "expected"), [
    (AgentCli.CLAUDE, {"model": "sonnet", "effort": "high", "plan_mode": True}, [
        "claude", "--model=sonnet", "--effort", "high", "--permission-mode", "plan",
        "--add-dir", "/srv/Wissen", "./-docs", "--", PROMPT,
    ]),
    (AgentCli.CODEX, {"model": "example"}, [
        "codex", "--model=example", "--add-dir", "/srv/Wissen", "--add-dir", "./-docs",
        "--", PROMPT,
    ]),
    (AgentCli.ANTIGRAVITY, {"model": "example", "effort": "low", "plan_mode": True}, [
        "agy", "--model=example", "--effort", "low", "--mode", "plan",
        "--add-dir", "/srv/Wissen", "--add-dir", "./-docs", f"--prompt-interactive={PROMPT}",
    ]),
    (AgentCli.GEMINI, {"model": "example", "plan_mode": True}, [
        "gemini", "--model=example", "--approval-mode", "plan",
        "--include-directories", "/srv/Wissen", "--include-directories", "./-docs",
        f"--prompt-interactive={PROMPT}",
    ]),
    (AgentCli.HERMES, {"model": "example", "effort": "minimal"}, [
        "hermes", "--tui", "--model=example", "--reasoning", "minimal",
    ]),
])
def test_interactive_argv(cli, options, expected):
    workspace = Workspace(ROOT) if cli == AgentCli.HERMES else WORKSPACE
    prompt = None if cli == AgentCli.HERMES else PROMPT
    assert build_argv(LaunchProfile("Example", cli, **options), workspace, prompt) == expected


@pytest.mark.parametrize("cli", AgentCli)
def test_autonomous_requires_explicit_true(cli):
    base = [cli.value, "--tui"] if cli == AgentCli.HERMES else [cli.value]
    profile = LaunchProfile("Default", cli)
    assert profile.autonomous is False
    assert build_argv(profile, Workspace(ROOT), None) == base
    assert build_argv(profile, Workspace(ROOT), "") == base
    enabled = LaunchProfile("Autonomous", cli, autonomous=True)
    assert build_argv(enabled, Workspace(ROOT), None) == [*base, AUTONOMOUS[cli]]
    for value in (1, "true", "false", None):
        with pytest.raises(ValueError):
            build_argv(LaunchProfile("Bad", cli, autonomous=value), Workspace(ROOT), None)


@pytest.mark.parametrize("cli", AgentCli)
def test_emitted_flags_are_declared_in_interactive_help(cli):
    options = capabilities(cli)
    workspace = WORKSPACE if options.extra_dirs else Workspace(ROOT)
    prompt = PROMPT if options.prompt else None
    flags = set()
    for autonomous in (False, True):
        profile = LaunchProfile(
            "Example", cli, model="example",
            effort="high" if options.effort_levels else None,
            plan_mode=options.plan_mode and not autonomous, autonomous=autonomous,
        )
        for arg in build_argv(profile, workspace, prompt)[1:]:
            if arg == "--":  # End of options, not a CLI flag.
                break
            if arg.startswith("-"):
                flags.add(arg.partition("=")[0])

    for host in (("z2",) if cli == AgentCli.HERMES else ("z2", "t14")):
        path = HELP / host / f"{cli.value}.txt"
        help_text = path.read_text(encoding="utf-8")
        # Match declarations, not examples, prefixes of other flags or prose.
        for flag in flags:
            pattern = rf"^[ \t]+(?:-\w, +)?{re.escape(flag)}(?=\s|$)"
            assert re.search(pattern, help_text, re.MULTILINE), (path, flag)


@pytest.mark.parametrize("cli", [AgentCli.CLAUDE, AgentCli.CODEX, AgentCli.ANTIGRAVITY, AgentCli.GEMINI])
@pytest.mark.parametrize("prompt", [
    "--dangerously-skip-permissions", "--yolo", "-", "exec",
    "- Grüße 'eins' \"zwei\" $(id) `pwd` ; & | $HOME\n\nnoch eine Zeile\n",
])
def test_paste_preserves_data_and_separates_options(cli, prompt):
    cwd = Path("-Verzeichnis 'Ä' $(id)")
    extra = Path("-Notizen `pwd` \"Ä\"")
    model = "--yolo 'Ö' $(id)"
    env = {"CODEX_HOME": "/srv/Meine 'Daten' $(id) `pwd`", "_EMPTY2": ""}
    profile = LaunchProfile("Example", cli, model=model, env=env)
    argv = build_argv(profile, Workspace(cwd, (extra,)), prompt)
    assert argv[1] == f"--model={model}"
    assert argv[3] == f"./{extra}"
    if cli in (AgentCli.CLAUDE, AgentCli.CODEX):
        assert argv[4:] == ["--", prompt]
    else:
        assert argv[4:] == [f"--prompt-interactive={prompt}"]
    line = to_shell_line(argv, cwd=cwd, env=profile.env)
    assert shlex.split(line) == [
        "cd", "--", f"./{cwd}", "&&", f"CODEX_HOME={env['CODEX_HOME']}", "_EMPTY2=", *argv,
    ]
    assert line.endswith(shlex.quote(argv[-1]))


def test_shell_assignments_and_literal_dash_directory():
    assert to_shell_line(["codex", "--", "$(id)"], cwd=Path("-"), env={"CODEX_HOME": "a b"}) == (
        "cd -- ./- && CODEX_HOME='a b' codex -- '$(id)'"
    )


@pytest.mark.parametrize("env", [
    {"": "x"}, {"0NAME": "x"}, {"A-B": "x"}, {"A=B": "x"}, {"A\n": "x"},
    {"NÄME": "x"}, {"X;id": "x"}, {"$(id)": ""}, {"VAR": 1}, {"X": "a\0b"}, [],
])
def test_invalid_environment_is_rejected_at_both_boundaries(env):
    assert profile_from_dict({"name": "Bad", "cli": "codex", "env": env}) is None
    with pytest.raises(ValueError):
        to_shell_line(["codex"], cwd=ROOT, env=env)


def test_settings_entries():
    settings = FeatureSettings.from_mapping({
        "agent_profiles": [
            {"name": "Review", "cli": "claude", "model": "sonnet", "effort": "high",
             "plan_mode": True, "env": {"EXAMPLE": "two words"}},
            {"name": "Default", "cli": "codex"},
        ],
        "agent_workspaces": [
            {"main_dir": "/srv/repo", "extra_dirs": ["/srv/Wissen", "-docs"]},
            {"main_dir": "/srv/repo"},
        ],
    })
    assert list(map(profile_from_dict, settings.agent_profiles)) == [
        LaunchProfile("Review", AgentCli.CLAUDE, "sonnet", "high", plan_mode=True,
                      env={"EXAMPLE": "two words"}),
        LaunchProfile("Default", AgentCli.CODEX),
    ]
    assert list(map(workspace_from_dict, settings.agent_workspaces)) == [WORKSPACE, Workspace(ROOT)]


@pytest.mark.parametrize("data", [
    None, [], {}, {"name": "Test"}, {"cli": "agy"}, {"cli": "unknown", "name": "Test"},
    {"cli": "claude", "name": " "}, {"cli": "agy", "name": 1},
    {"cli": "codex", "name": "Test", "model": []},
    {"cli": "claude", "name": "Test", "autonomous": "false"},
    {"cli": "gemini", "name": "Test", "plan_mode": 1},
    {"cli": "claude", "name": "Test", "plan_mod": True},
])
def test_invalid_profile_is_skipped(data):
    assert profile_from_dict(data) is None


@pytest.mark.parametrize("data", [
    None, [], {}, {"main_dir": " "}, {"main_dir": 1}, {"main_dir": "a\0b"},
    {"main_dir": "repo", "extra_dirs": "docs"}, {"main_dir": "repo", "extra_dirs": None},
    {"main_dir": "repo", "extra_dirs": ["docs", ""]}, {"main_dir": "repo", "extra_dirs": [1]},
])
def test_invalid_workspace_is_skipped_as_a_unit(data):
    assert workspace_from_dict(data) is None


@pytest.mark.parametrize(("cli", "options"), [
    (AgentCli.CODEX, {"plan_mode": True}), (AgentCli.HERMES, {"plan_mode": True}),
    (AgentCli.GEMINI, {"effort": "high"}), (AgentCli.CODEX, {"effort": "low"}),
    (AgentCli.ANTIGRAVITY, {"effort": "none"}), (AgentCli.CLAUDE, {"effort": "ultra"}),
    (AgentCli.GEMINI, {"plan_mode": True, "autonomous": True}),
])
def test_unavailable_options_are_never_silently_dropped(cli, options):
    assert profile_from_dict({"name": "Test", "cli": cli.value, **options}) is None
    with pytest.raises(ValueError):
        build_argv(LaunchProfile("Test", cli, **options), Workspace(ROOT), None)


def test_hermes_has_no_interactive_prompt_or_extra_directory_in_help():
    options = capabilities(AgentCli.HERMES)
    assert not options.prompt and not options.extra_dirs
    profile = LaunchProfile("Test", AgentCli.HERMES)
    with pytest.raises(ValueError):
        build_argv(profile, Workspace(ROOT), PROMPT)
    with pytest.raises(ValueError):
        build_argv(profile, WORKSPACE, None)


def test_gemini_must_not_split_one_path_into_two():
    workspace = Workspace(ROOT, (Path("/srv/docs,other"),))
    with pytest.raises(ValueError):
        build_argv(LaunchProfile("Test", AgentCli.GEMINI), workspace, PROMPT)


@pytest.mark.parametrize("prompt", ["a\0b", "a\x1b[201~b"])
def test_reject_terminal_controls(prompt):
    with pytest.raises(ValueError):
        build_argv(LaunchProfile("Test", AgentCli.CODEX), WORKSPACE, prompt)
