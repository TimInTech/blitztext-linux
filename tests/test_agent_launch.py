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
    parse_profile,
    parse_workspace,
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
# Where each help text lists the values of the option behind an effort or plan switch.
EFFORT_VALUES = {
    AgentCli.CLAUDE: r"--effort <level>\s[^(]*\(([^)]*)\)",
    AgentCli.ANTIGRAVITY: r"--effort\s[^(]*\(([^)]*)\)",
    AgentCli.HERMES: r"--reasoning LEVEL\s[^:]*:([^.]*)\.",
}
PLAN_VALUES = {
    AgentCli.CLAUDE: r"--permission-mode <mode>\s[^(]*\(choices:([^)]*)\)",
    AgentCli.CODEX: r"--sandbox <SANDBOX_MODE>\s[^\[]*\[possible values:([^\]]*)\]",
    AgentCli.ANTIGRAVITY: r"--mode\s[^(]*\(([^)]*)\)",
    AgentCli.GEMINI: r"--approval-mode\s.*?\[choices:([^\]]*)\]",
}


def help_texts(cli):
    """Every captured help text of a CLI, by host."""
    texts = {path.parent.name: path.read_text(encoding="utf-8") for path in HELP.glob(f"*/{cli.value}.txt")}
    assert "z2" in texts
    assert cli == AgentCli.HERMES or "t14" in texts
    return texts


def listed_values(help_text, pattern):
    match = re.search(rf"^[ \t]+(?:-\w, +)?{pattern}", help_text, re.MULTILINE)
    assert match, pattern
    return set(re.findall(r"[\w-]+", match.group(1))) - {"or"}


def claude_commands():
    names = set()
    for text in help_texts(AgentCli.CLAUDE).values():
        # Command names are indented by exactly two spaces, their descriptions further.
        for entry in re.findall(r"^  (\S+)", text.split("\nCommands:\n")[1], re.MULTILINE):
            names.update(entry.split("|"))
    return names


@pytest.mark.parametrize(("cli", "options", "workspace", "expected"), [
    (AgentCli.CLAUDE, {"model": "sonnet", "effort": "high", "plan_mode": True}, WORKSPACE, [
        "claude", "--model=sonnet", "--effort", "high", "--permission-mode", "plan",
        "--add-dir", "/srv/Wissen", "./-docs", "--", PROMPT,
    ]),
    (AgentCli.CODEX, {"model": "example", "effort": "high"}, WORKSPACE, [
        "codex", "--model=example", "--config", "model_reasoning_effort=high",
        "--add-dir", "/srv/Wissen", "--add-dir", "./-docs", "--", PROMPT,
    ]),
    (AgentCli.CODEX, {"plan_mode": True}, Workspace(ROOT), [
        "codex", "--sandbox", "read-only", "--", PROMPT,
    ]),
    (AgentCli.ANTIGRAVITY, {"model": "example", "effort": "low", "plan_mode": True}, WORKSPACE, [
        "agy", "--model=example", "--effort", "low", "--mode", "plan",
        "--add-dir", "/srv/Wissen", "--add-dir", "./-docs", f"--prompt-interactive={PROMPT}",
    ]),
    (AgentCli.GEMINI, {"model": "example", "plan_mode": True}, WORKSPACE, [
        "gemini", "--model=example", "--approval-mode", "plan",
        "--include-directories", "/srv/Wissen", "--include-directories", "./-docs",
        f"--prompt-interactive={PROMPT}",
    ]),
    (AgentCli.HERMES, {"model": "example", "effort": "minimal"}, Workspace(ROOT), [
        "hermes", "--tui", "--model=example", "--reasoning", "minimal",
    ]),
])
def test_interactive_argv(cli, options, workspace, expected):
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
    prompt = PROMPT if options.prompt else None
    flags = set()
    for autonomous in (False, True):
        profile = LaunchProfile(
            "Example", cli, model="example",
            effort="high" if options.effort_levels else None,
            plan_mode=options.plan_mode and not autonomous, autonomous=autonomous,
        )
        # Codex refuses extra directories in read-only mode, so add them to the other run.
        workspace = WORKSPACE if options.extra_dirs and autonomous else Workspace(ROOT)
        for arg in build_argv(profile, workspace, prompt)[1:]:
            if arg == "--":  # End of options, not a CLI flag.
                break
            if arg.startswith("-"):
                flags.add(arg.partition("=")[0])

    for host, help_text in help_texts(cli).items():
        # Match declarations, not examples, prefixes of other flags or prose.
        for flag in flags:
            pattern = rf"^[ \t]+(?:-\w, +)?{re.escape(flag)}(?=\s|$)"
            assert re.search(pattern, help_text, re.MULTILINE), (host, flag)


@pytest.mark.parametrize("cli", AgentCli)
def test_effort_levels_match_the_help_of_every_host(cli):
    levels = capabilities(cli).effort_levels
    if cli == AgentCli.CODEX:
        # Documented exception: no flag, and only one help text names the config key.
        assert levels == ("low", "medium", "high")
        assert "model_reasoning_effort" in (HELP / "z2" / "codex-exec.txt").read_text(encoding="utf-8")
    elif cli in EFFORT_VALUES:
        listed = [listed_values(text, EFFORT_VALUES[cli]) for text in help_texts(cli).values()]
        assert set(levels) == set.intersection(*listed)
    else:
        assert levels == ()


@pytest.mark.parametrize("cli", AgentCli)
def test_plan_value_is_listed_in_the_help_of_every_host(cli):
    options = capabilities(cli)
    assert options.plan_mode is (cli in PLAN_VALUES)
    if options.plan_mode:
        for host, text in help_texts(cli).items():
            assert options.plan_args[1] in listed_values(text, PLAN_VALUES[cli]), host


def test_codex_offers_read_only_instead_of_planning():
    assert capabilities(AgentCli.CODEX).plan_kind == "read-only"
    assert capabilities(AgentCli.CLAUDE).plan_kind == "plan"
    assert capabilities(AgentCli.HERMES).plan_kind is None


def test_codex_extra_directories_are_writable_and_exclude_read_only():
    assert capabilities(AgentCli.CODEX).extra_dirs_writable
    for text in help_texts(AgentCli.CODEX).values():
        assert re.search(r"--add-dir <DIR>\s+Additional directories that should be writable", text)
    with pytest.raises(ValueError):
        build_argv(LaunchProfile("Test", AgentCli.CODEX, plan_mode=True), WORKSPACE, PROMPT)


def test_claude_prompt_never_equals_a_subcommand():
    commands = claude_commands()
    assert {"update", "upgrade", "purge", "mcp", "ultrareview"} <= commands
    profile = LaunchProfile("Test", AgentCli.CLAUDE)
    for name in commands:
        prompt = build_argv(profile, Workspace(ROOT), name)[-1]
        assert prompt not in commands
        assert prompt.strip() == name


@pytest.mark.parametrize("cli", [AgentCli.CLAUDE, AgentCli.CODEX, AgentCli.ANTIGRAVITY, AgentCli.GEMINI])
@pytest.mark.parametrize("prompt", [
    "--dangerously-skip-permissions", "--yolo", "-", "exec",
    "- Grüße 'eins' \"zwei\" $(id) `pwd` ; & | $HOME\n\nnoch eine Zeile\n",
])
def test_paste_preserves_data_and_separates_options(cli, prompt):
    cwd = Path("/srv/-Verzeichnis 'Ä' $(id)")
    extra = Path("-Notizen `pwd` \"Ä\"")
    model = "--yolo 'Ö' $(id)"
    env = {"CODEX_HOME": "/srv/Meine 'Daten' $(id) `pwd`", "_EMPTY2": ""}
    profile = LaunchProfile("Example", cli, model=model, env=env)
    argv = build_argv(profile, Workspace(cwd, (extra,)), prompt)
    assert argv[1] == f"--model={model}"
    assert argv[3] == f"./{extra}"
    if cli == AgentCli.CLAUDE and " " not in prompt:
        assert argv[4:] == ["--", f"{prompt} "]
    elif cli in (AgentCli.CLAUDE, AgentCli.CODEX):
        assert argv[4:] == ["--", prompt]
    else:
        assert argv[4:] == [f"--prompt-interactive={prompt}"]
    line = to_shell_line(argv, cwd=cwd, env=profile.env)
    assert shlex.split(line) == [
        "cd", "--", str(cwd), "&&", f"CODEX_HOME={env['CODEX_HOME']}", "_EMPTY2=", *argv,
    ]
    assert line.endswith(shlex.quote(argv[-1]))


def test_shell_assignments_and_literal_arguments():
    assert to_shell_line(["codex", "--", "$(id)"], cwd=ROOT, env={"CODEX_HOME": "a b"}) == (
        "cd -- /srv/repo && CODEX_HOME='a b' codex -- '$(id)'"
    )


@pytest.mark.parametrize("env", [
    {"": "x"}, {"0NAME": "x"}, {"A-B": "x"}, {"A=B": "x"}, {"A\n": "x"},
    {"NÄME": "x"}, {"X;id": "x"}, {"$(id)": ""}, {"VAR": 1}, {"X": "a\0b"}, {"X": "a\tb"}, [],
])
def test_invalid_environment_is_rejected_at_both_boundaries(env):
    assert profile_from_dict({"name": "Bad", "cli": "codex", "env": env}) is None
    with pytest.raises(ValueError):
        to_shell_line(["codex"], cwd=ROOT, env=env)


@pytest.mark.parametrize("name", [
    "PATH", "LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT", "NODE_OPTIONS", "BASH_ENV", "ENV",
    "PYTHONPATH", "PYTHONSTARTUP",
])
def test_code_loading_environment_is_rejected_even_when_autonomous(name):
    env = {name: "/srv/x"}
    for autonomous in (False, True):
        entry = {"name": "Bad", "cli": "gemini", "env": env, "autonomous": autonomous}
        assert profile_from_dict(entry) is None
    with pytest.raises(ValueError):
        to_shell_line(["gemini", "--yolo"], cwd=ROOT, env=env)


@pytest.mark.parametrize("name", [
    "HERMES_ACCEPT_HOOKS", "HERMES_YOLO", "EXAMPLE_YOLO_MODE", "example_auto_approve",
    "EXAMPLE_SKIP_PERMISSIONS", "EXAMPLE_TRUST_WORKSPACE",
])
def test_approval_environment_requires_the_autonomous_switch(name):
    env = {name: "1"}
    entry = {"name": "Test", "cli": "hermes", "env": env}
    assert profile_from_dict(entry) is None
    with pytest.raises(ValueError):
        to_shell_line(["hermes", "--tui"], cwd=ROOT, env=env)

    profile = parse_profile({**entry, "autonomous": True})
    argv = build_argv(profile, Workspace(ROOT), None)
    assert to_shell_line(argv, cwd=ROOT, env=profile.env) == (
        f"cd -- /srv/repo && {name}=1 hermes --tui --yolo"
    )


def test_prompt_text_cannot_unlock_approval_environment():
    argv = build_argv(LaunchProfile("Test", AgentCli.CODEX), Workspace(ROOT), AUTONOMOUS[AgentCli.CODEX])
    with pytest.raises(ValueError):
        to_shell_line(argv, cwd=ROOT, env={"EXAMPLE_YOLO": "1"})


@pytest.mark.parametrize("name", ["CODEX_HOME", "WEBHOOK_URL", "MY_PATH", "ENVIRONMENT", "BUILD_LD"])
def test_other_environment_names_stay_available(name):
    assert profile_from_dict({"name": "Test", "cli": "codex", "env": {name: "x"}}) is not None


def test_home_is_expanded_before_quoting(monkeypatch):
    monkeypatch.setenv("HOME", "/home/example user")
    workspace = workspace_from_dict({"main_dir": "~/repo", "extra_dirs": ["~/Wissen", "docs"]})
    assert workspace == Workspace(
        Path("/home/example user/repo"), (Path("/home/example user/Wissen"), Path("docs"))
    )
    # Values built without the decoder must not reach the shell as a quoted "~" either.
    direct = Workspace(Path("~/repo"), (Path("~/Wissen"), Path("docs")))
    profile = LaunchProfile("Test", AgentCli.CODEX, env={"CODEX_HOME": "~/.codex-b", "OTHER": "a~/b"})
    for item in (workspace, direct):
        argv = build_argv(profile, item, None)
        assert to_shell_line(argv, cwd=item.main_dir, env=profile.env) == (
            "cd -- '/home/example user/repo' && CODEX_HOME='/home/example user/.codex-b' OTHER='a~/b' "
            "codex --add-dir '/home/example user/Wissen' --add-dir docs"
        )


@pytest.mark.parametrize("path", ["repo", ".", "-", "../repo", "~no-such-user-for-blitztext/repo"])
def test_main_directory_must_be_absolute(path):
    assert workspace_from_dict({"main_dir": path}) is None
    with pytest.raises(ValueError):
        to_shell_line(["codex"], cwd=Path(path), env={})


def test_settings_entries():
    settings = FeatureSettings.from_mapping({
        "agent_profiles": [
            {"name": "Review", "cli": "claude", "model": "sonnet", "effort": "high",
             "plan_mode": True, "env": {"EXAMPLE": "two words"}},
            {"name": "Default", "cli": "codex"},
            {"name": "Cleared", "cli": "claude", "model": "", "effort": " "},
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
        LaunchProfile("Cleared", AgentCli.CLAUDE),
    ]
    assert list(map(workspace_from_dict, settings.agent_workspaces)) == [WORKSPACE, Workspace(ROOT)]


@pytest.mark.parametrize("data", [
    None, [], {}, {"name": "Test"}, {"cli": "agy"}, {"cli": "unknown", "name": "Test"},
    {"cli": [], "name": "Test"}, {"cli": "claude", "name": " "}, {"cli": "agy", "name": 1},
    {"cli": "codex", "name": "Test", "model": []},
    {"cli": "claude", "name": "Test", "autonomous": "false"},
    {"cli": "gemini", "name": "Test", "plan_mode": 1},
    {"cli": "claude", "name": "Test", "plan_mod": True},
])
def test_invalid_profile_is_skipped_with_a_reason(data):
    assert profile_from_dict(data) is None
    with pytest.raises(ValueError, match=r"\w"):
        parse_profile(data)


@pytest.mark.parametrize("data", [
    None, [], {}, {"main_dir": " "}, {"main_dir": 1}, {"main_dir": "/a\0b"},
    {"main_dir": "/srv/repo", "extra_dirs": "docs"}, {"main_dir": "/srv/repo", "extra_dirs": None},
    {"main_dir": "/srv/repo", "extra_dirs": ["docs", ""]}, {"main_dir": "/srv/repo", "extra_dirs": [1]},
    {"main_dir": "/srv/repo", "extra_dir": []},
])
def test_invalid_workspace_is_skipped_as_a_unit_with_a_reason(data):
    assert workspace_from_dict(data) is None
    with pytest.raises(ValueError, match=r"\w"):
        parse_workspace(data)


@pytest.mark.parametrize(("cli", "options"), [
    (AgentCli.HERMES, {"plan_mode": True}), (AgentCli.GEMINI, {"effort": "high"}),
    (AgentCli.CODEX, {"effort": "minimal"}), (AgentCli.CODEX, {"effort": "xhigh"}),
    (AgentCli.ANTIGRAVITY, {"effort": "none"}), (AgentCli.CLAUDE, {"effort": "ultra"}),
    (AgentCli.GEMINI, {"plan_mode": True, "autonomous": True}),
    (AgentCli.CODEX, {"plan_mode": True, "autonomous": True}),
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


@pytest.mark.parametrize("text", [
    "a\0b", "a\x1b[201~b", "a\rb", "a\x7fb", "a\x85b", "a\x9b201~b",
    "a\u061cb", "a\u200eb", "a\u202eb", "a\u2066b",
])
def test_reject_terminal_and_direction_controls(text):
    with pytest.raises(ValueError):
        build_argv(LaunchProfile("Test", AgentCli.CODEX), WORKSPACE, text)
    with pytest.raises(ValueError):
        build_argv(LaunchProfile("Test", AgentCli.CODEX, model=text), WORKSPACE, PROMPT)
    with pytest.raises(ValueError):
        to_shell_line(["codex"], cwd=Path("/srv") / text, env={})


def test_prompt_line_endings_and_tabs_are_safe_to_paste():
    profile = LaunchProfile("Test", AgentCli.CODEX)
    argv = build_argv(profile, Workspace(ROOT), "Liste:\r\n\teins\r\nEmoji 👩\u200d💻")
    assert argv[-1] == "Liste:\n    eins\nEmoji 👩\u200d💻"


def test_tabs_outside_the_prompt_are_rejected_instead_of_changed():
    profile = LaunchProfile("Test", AgentCli.CODEX)
    with pytest.raises(ValueError):
        build_argv(profile, Workspace(ROOT, (Path("/srv/a\tb"),)), None)
    with pytest.raises(ValueError):
        to_shell_line(["codex"], cwd=Path("/srv/a\tb"), env={})
