"""Offscreen coverage for settings transfer and the two command menus."""
import os
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from app.config import BlitztextConfig
from app.i18n import get_language, set_language, t
from app.settings_transfer import export_settings, read_import, write_export

pytestmark = pytest.mark.skipif(os.environ.get("WHISPER_GUI_TESTS") != "1", reason="Qt offscreen")


@pytest.fixture
def controller(tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QApplication
    from app.blitztext_linux import BlitztextApp

    monkeypatch.setenv("HOME", str(tmp_path))
    config = BlitztextConfig(tmp_path / "conf")
    previous = get_language()
    app = QApplication.instance() or QApplication([])
    with patch.object(BlitztextConfig, "load", return_value=config), \
            patch.object(BlitztextApp, "start_hotkey_worker"), patch("app.blitztext_linux.AudioRecorder"):
        controller = BlitztextApp(app)
        yield controller
        controller.tray_icon.hide()
        if controller._main_window:
            controller._main_window.close()
        set_language(previous)


def _file(tmp_path):
    source = BlitztextConfig(tmp_path / "source")
    source.language = "fr"
    source.ui_language = "en"
    source.hotkey_mode = "toggle"
    source.model = "small"
    source.llm_provider = "custom"
    source.llm_base_url = "https://example.org/v1"
    source.openai_api_key_env = "TEST_VARIABLE"
    source.llm_model = "new-model"
    source.set_feature("agent_profiles", [
        {"name": "<b>dev</b>", "cli": "codex", "autonomous": True, "env": {"CODEX_HOME": "/srv/codex"}}
    ])
    path = tmp_path / "transfer.json"
    write_export(export_settings(source), path)
    return str(path), "JSON"


@pytest.mark.parametrize("confirm", [None, False, True])
def test_preview_cancel_or_apply(controller, tmp_path, confirm):
    from PyQt6.QtWidgets import QDialog
    from app.blitztext_linux import SettingsDialog
    from app.transfer_dialog import TransferPreviewDialog

    config = controller.config
    config.save()
    old = config.stored_dict()
    original = config.config_file.read_bytes()
    panel = controller._ensure_main_window()
    controller.hotkey_worker = SimpleNamespace(_mode="hold", _transcription_key="KEY_LEFTALT")
    controller.start_hotkey_worker = Mock()
    dialog = SettingsDialog(config)
    dialog.edit_api_key_value.setText("unsaved")
    inspected = []

    def preview(self):
        inspected.append(self.details.toPlainText())
        assert not self.connections.isChecked()
        if confirm is None:
            return QDialog.DialogCode.Rejected
        assert not self.agents.isChecked()
        self.connections.setChecked(confirm)
        self.agents.setChecked(confirm)
        return QDialog.DialogCode.Accepted

    with patch("app.transfer_dialog.QFileDialog.getOpenFileName", return_value=_file(tmp_path)), \
            patch.object(TransferPreviewDialog, "exec", preview), \
            patch("app.transfer_dialog.QMessageBox.warning") as warning, \
            patch("app.blitztext_linux.secret_store.write_secret") as secret:
        dialog.btn_import.click()
        warning.assert_not_called()
        secret.assert_not_called()
    assert len(inspected) == 1
    assert all(value in inspected[0] for value in (
        "https://example.org/v1", "TEST_VARIABLE", "Alle Rechte", "env", "<b>dev</b>", '"de" → "fr"',
    ))
    with patch("app.blitztext_linux.SettingsDialog", return_value=dialog), \
            patch.object(dialog, "exec", return_value=dialog.result()):
        controller.show_settings_dialog()
    if confirm is None:
        assert config.stored_dict() == old
        assert config.config_file.read_bytes() == original
        assert not list(config.config_dir.glob("*.bak-*"))
        controller.start_hotkey_worker.assert_not_called()
        return
    assert config.language == "fr"
    assert get_language() == "en"
    assert panel.menu_snippets.title() == controller.menu_snippets.title() == "Commands"
    controller.start_hotkey_worker.assert_called_once()
    assert config.model == ("small" if confirm else "base")
    assert config.llm_base_url == ("https://example.org/v1" if confirm else "")
    assert controller.llm_service.model == ("new-model" if confirm else old["llm_model"])
    assert BlitztextConfig(config.config_dir).stored_dict() == config.stored_dict()


def test_export_suggestion_and_unsaved_secret(controller, tmp_path):
    from app.blitztext_linux import SettingsDialog
    from app.transfer_dialog import transfer_folder

    assert transfer_folder(controller.config) == tmp_path / "Blitztext-Notizen"
    controller.config.set_feature("collections_vault_dir", str(tmp_path / "vault"))
    dialog = SettingsDialog(controller.config)
    dialog.edit_api_key_value.setText("unsaved")
    path = tmp_path / "chosen.json"
    with patch("app.transfer_dialog.QFileDialog.getSaveFileName", return_value=(str(path), "")) as chooser, \
            patch("app.transfer_dialog.QMessageBox.information"):
        dialog.btn_export.click()
    assert chooser.call_args.args[2] == str(tmp_path / "vault/60_Notizen/Blitztext/Blitztext.json")
    assert "unsaved" not in path.read_text()
    assert read_import(path)["config"]["language"] == "de"


def test_main_and_tray_menus_reload_group_and_copy_only(controller, tmp_path):
    from PyQt6.QtWidgets import QApplication

    panel = controller._ensure_main_window()
    vault = tmp_path / "vault"
    controller.config.set_feature("collections_vault_dir", str(vault))
    controller.config.set_feature("snippets_source", "vault")
    path = vault / "60_Notizen/CLI-Tools/Blitztext-Befehle.md"
    path.parent.mkdir(parents=True)
    path.write_text(
        "## A&B\n### Show\n```\necho first\necho second\n```\n"
        "### Hidden\n```\nDB_PASS=" + "hunter" + "22" + "\n```\n### Broken\n```\nls"
    )
    for menu in (panel.menu_snippets, controller.menu_snippets):
        menu.aboutToShow.emit()
        group, _, secret, invalid = menu.actions()
        assert group.text() == "A&&B"
        assert secret.text() == t("snippet.secret").format(count=1) and not secret.isEnabled()
        assert invalid.text() == t("snippet.invalid").format(count=1)
        action, = group.menu().actions()
        assert action.toolTip() == "echo first\necho second"
        action.trigger()
        assert QApplication.clipboard().text() == "echo first\necho second"
    path.write_text("### New\n```\nid\n```")
    panel.menu_snippets.aboutToShow.emit()
    assert [a.text() for a in panel.menu_snippets.actions()] == ["New"]
    controller.config.set_feature("collections_vault_dir", "")
    controller.menu_snippets.aboutToShow.emit()
    assert (tmp_path / ".config/blitztext-linux/snippets.md").is_file()
    assert controller.menu_snippets.actions()[0].text() == "Blitztext"


def test_transfer_folder_uses_subdir_and_export_creates_nothing_on_cancel(controller, tmp_path):
    from app.blitztext_linux import SettingsDialog
    from app.transfer_dialog import transfer_folder

    vault = tmp_path / "vault"
    controller.config.set_feature("collections_vault_dir", str(vault))
    controller.config.set_feature("collections_vault_subdir", "Notes/Blitz")
    assert transfer_folder(controller.config) == vault / "Notes/Blitz"
    dialog = SettingsDialog(controller.config)
    with patch("app.transfer_dialog.QFileDialog.getSaveFileName", return_value=("", "")):
        dialog.btn_export.click()
    assert not vault.exists()


def test_export_into_config_folder_is_refused(controller, tmp_path):
    from app.blitztext_linux import SettingsDialog

    secrets = controller.config.config_dir / "secrets.env"
    controller.config.config_dir.mkdir(parents=True, exist_ok=True)
    secrets.write_text("keep")
    dialog = SettingsDialog(controller.config)
    with patch("app.transfer_dialog.QFileDialog.getSaveFileName", return_value=(str(secrets), "")), \
            patch("app.transfer_dialog.QMessageBox.warning") as warning:
        dialog.btn_export.click()
    warning.assert_called_once()
    assert secrets.read_text() == "keep"


def test_agent_checkbox_gates_apply_and_import_is_off_while_busy(controller):
    from app.settings_transfer import Change, ImportPreview
    from app.transfer_dialog import TransferPreviewDialog

    dialog = TransferPreviewDialog(
        ImportPreview([Change("features.agent_profiles", [], [{"name": "x", "cli": "codex"}], "agent")], []),
        [], None,
    )
    assert not dialog.apply_button.isEnabled()
    dialog.agents.setChecked(True)
    assert dialog.apply_button.isEnabled()
    controller.state = "RECORDING"
    shown = []
    with patch("app.blitztext_linux.SettingsDialog") as cls:
        cls.return_value.exec.return_value = 0
        controller.show_settings_dialog()
        shown.append(cls.return_value.btn_import.setEnabled.call_args.args)
    assert shown == [(False,)]
