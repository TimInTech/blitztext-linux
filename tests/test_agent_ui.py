"""Offscreen coverage for agent settings and copy-only launch."""
from __future__ import annotations

import os
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from PyQt6.QtWidgets import QApplication, QDialog

from app.agent_launch import AgentCli, build_argv, capabilities, parse_profile, parse_workspace, to_shell_line
from app.agent_ui import AgentDialog, EntryEditor
from app.blitztext_linux import BlitztextApp, SettingsDialog
from app.config import BlitztextConfig
from app.i18n import get_language, set_language, t

pytestmark = pytest.mark.skipif(os.environ.get("WHISPER_GUI_TESTS") != "1", reason="GUI tests disabled")


@pytest.fixture(autouse=True)
def qapp():
    app = QApplication.instance() or QApplication([])
    previous = get_language()
    yield app
    set_language(previous)
    app.processEvents()


@pytest.fixture
def config(tmp_path):
    cfg = BlitztextConfig(config_dir=tmp_path)
    cfg.set_feature("agent_workspaces", [{"main_dir": "/project dir", "extra_dirs": ["docs"]}])
    cfg.set_feature("agent_profiles", [
        {"name": "Review", "cli": "codex", "plan_mode": True},
        {"name": "Work", "cli": "claude", "autonomous": True, "env": {"PROJECT": "a=b c"}},
        {"name": "Chat", "cli": "hermes"},
    ])
    return cfg


@pytest.mark.parametrize("language", ["de", "en"])
def test_profile_options_follow_cli_and_never_grant_rights_on_switch(language):
    set_language(language)
    editor = EntryEditor(True, {})
    editor.show()
    assert not editor.full.isChecked()
    for cli in AgentCli:
        editor.cli.setCurrentText(cli.value)
        options = capabilities(cli)
        assert editor.plan.isVisible() == options.plan_mode
        assert editor.effort.isVisible() == bool(options.effort_levels)
        assert tuple(editor.effort.itemText(i) for i in range(1, editor.effort.count())) == options.effort_levels
        if cli == AgentCli.CODEX:
            assert editor.plan.text() == ("Nur lesen" if language == "de" else "Read-only")
            editor.plan.click()
            assert not editor.full.isEnabled()
            editor.plan.click()
        assert not editor.full.isChecked()
        editor.full.click()
        assert not editor.plan.isEnabled()
    editor.close()


def test_editor_rejects_bad_inputs_and_reports_core_reason():
    editor = EntryEditor(False, {})
    editor.main.setText("relative")
    editor.accept()
    assert not editor.result() and editor.errors[editor.main].text() == t("agent.error.absolute")
    editor.main.setText("~/project")
    editor.extra.setPlainText("docs\n../notes")
    editor.accept()
    assert editor.data["extra_dirs"] == ["docs", "../notes"]

    editor = EntryEditor(True, {})
    editor.name.setText("Example")
    for value, key in [("PATH=x", "code"), ("A=x\nA=y", "env"), ("TEST_TOKEN=x", "secret"),
                       ("HERMES_ACCEPT_HOOKS=yes", "approval"), ("bad-name=ok", "variable")]:
        editor.env.setPlainText(value)
        editor.accept()
        assert not editor.result() and editor.errors[editor.env].text() == t("agent.error." + key)
    editor.env.setPlainText("PROJECT=a=b c")
    editor.accept()
    assert editor.data["env"] == {"PROJECT": "a=b c"}


def test_settings_edit_cancel_save_and_delete(config):
    settings = SettingsDialog(config)
    assert settings.tabs.tabText(settings.agent_tab) == t("agent.tab")
    settings.agent_settings.profiles.delete.click()
    settings.reject()
    assert len(config.features["agent_profiles"]) == 3

    def apply(editor):
        if editor.profile:
            editor.name.setText("Changed")
        else:
            editor.main.setText("/new")
        editor.accept()
        return editor.result()

    settings = SettingsDialog(config)
    page = settings.agent_settings
    with patch.object(EntryEditor, "exec", apply):
        page.profiles._open(0)
        page.workspaces._open(-1)
    page.workspaces.items.setCurrentRow(0)
    page.workspaces.delete.click()
    assert config.features["agent_profiles"][0]["name"] == "Review"
    with patch("app.blitztext_linux.QMessageBox"):
        settings.save_settings()
    assert settings.result() == QDialog.DialogCode.Accepted
    saved = BlitztextConfig(config_dir=config.config_dir).features
    assert saved["agent_workspaces"] == [{"main_dir": "/new", "extra_dirs": []}]
    assert saved["agent_profiles"][0]["name"] == "Changed"
    assert saved["agent_profiles"][0]["plan_mode"] is True


def test_preview_is_exact_copy_and_hermes_prompt_is_separate(config, qapp):
    prompt = "- don't $(run)\nsecond line"
    dialog = AgentDialog(config, prompt)
    dialog.show()
    assert not dialog.extra.isEnabled() and dialog.explanation.text() == t("agent.locked")
    assert "--sandbox read-only" in dialog.line and "--add-dir" not in dialog.line
    assert not dialog.copy_prompt.isVisible()
    dialog.profile.setCurrentIndex(1)
    assert dialog.warning.isVisible() and t("agent.full") in dialog.warning.text()
    assert "PROJECT=a=b c" in dialog.env.toPlainText()
    profile = parse_profile(config.features["agent_profiles"][1])
    workspace = parse_workspace(config.features["agent_workspaces"][0])
    expected = to_shell_line(build_argv(profile, workspace, prompt), cwd=workspace.main_dir, env=profile.env)
    assert dialog.preview.toPlainText() == expected
    dialog.copy.click()
    assert qapp.clipboard().text() == expected
    dialog.profile.setCurrentIndex(2)
    assert not dialog.warning.isVisible() and not dialog.env.isVisible()
    assert dialog.copy_prompt.isVisible() and not dialog.extra.isEnabled()
    dialog.copy.click()
    assert qapp.clipboard().text() == "cd -- '/project dir' && hermes --tui"
    dialog.copy_prompt.click()
    assert qapp.clipboard().text() == prompt
    dialog.close()


def test_invalid_selection_or_input_clears_previous_command(config):
    dialog = AgentDialog(config)
    assert dialog.copy.isEnabled()
    dialog.prompt.setPlainText("input\u202e")
    assert not dialog.copy.isEnabled() and not dialog.preview.toPlainText()
    assert dialog.error.text() == t("agent.error.text")
    dialog.prompt.clear()
    config.set_feature("agent_profiles", [{"cli": "unknown"}, {"name": "G", "cli": "gemini"}])
    config.set_feature("agent_workspaces", [{"main_dir": "/repo", "extra_dirs": ["a,b"]}])
    dialog.reload(config)
    assert not dialog.copy.isEnabled() and t("agent.error.cli") in dialog.profile_error.text()
    dialog.profile.setCurrentIndex(1)
    assert not dialog.copy.isEnabled() and dialog.extra_error.text() == t("agent.error.comma")
    dialog.extra.click()
    assert dialog.copy.isEnabled() and "a,b" not in dialog.line
    config.set_feature("agent_workspaces", [])
    dialog.reload(config)
    assert not dialog.copy.isEnabled() and dialog.workspace_error.text() == t("agent.missing")
    dialog.close()


def test_tray_and_main_menu_use_prompt_window_without_changing_preset(qapp, config):
    with patch("app.blitztext_linux.Config.load", return_value=config), \
            patch.object(BlitztextApp, "start_hotkey_worker"), \
            patch("app.blitztext_linux.AudioRecorder"), patch("app.blitztext_linux.PasteService"):
        controller = BlitztextApp(qapp)
    controller._prompt_window = SimpleNamespace(prompt_text="Edited prompt")
    assert controller.action_agent in controller.menu.actions()
    controller.action_agent.trigger()
    assert controller._agent_dialog.prompt.toPlainText() == "Edited prompt"
    controller._agent_dialog.close()
    controller._prompt_window = None
    window = controller._ensure_main_window()
    menu = window._preset_combo
    previous = menu.currentIndex()
    menu.setCurrentIndex(menu.findText(t("agent.launch")))
    assert menu.currentIndex() == previous
    assert controller._agent_dialog.isVisible() and not controller._agent_dialog.prompt.toPlainText()
    controller._agent_dialog.close()
    controller.tray_icon.hide()
    window.hide()
