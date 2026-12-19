"""Offscreen GUI and workflow tests for package S2 (named collections UI)."""
from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

_GUI = os.environ.get("WHISPER_GUI_TESTS") == "1"
gui_only = pytest.mark.skipif(not _GUI, reason="requires WHISPER_GUI_TESTS=1")


@pytest.fixture
def qapp():
    from PyQt6.QtWidgets import QApplication
    from app import theme

    app = QApplication.instance() or QApplication([])
    previous = app.styleSheet()
    theme.apply_theme(app)
    yield app
    app.setStyleSheet(previous)


@pytest.fixture
def isolated_config(tmp_path):
    from app.config import BlitztextConfig

    cfg = BlitztextConfig(config_dir=tmp_path / "config")
    local_dir = tmp_path / "collections"
    cfg.set_feature("collections_backend", "local")
    cfg.set_feature("collections_local_dir", str(local_dir))
    cfg.notes_folder = str(tmp_path / "notes")
    cfg.save()
    return cfg


@pytest.fixture
def blitztext_app(qapp, isolated_config, monkeypatch):
    from app.blitztext_linux import BlitztextApp
    from app.i18n import DEFAULT_LANGUAGE, set_language

    set_language(DEFAULT_LANGUAGE)
    monkeypatch.setattr("app.blitztext_linux.Config.load", classmethod(lambda cls: isolated_config))
    monkeypatch.setattr(BlitztextApp, "start_hotkey_worker", lambda self: None)
    monkeypatch.setattr("app.blitztext_linux.QSystemTrayIcon.show", lambda self: None)
    monkeypatch.setattr("app.blitztext_linux.QSystemTrayIcon.showMessage", lambda *a, **k: None)
    monkeypatch.setattr("app.blitztext_linux.notify_service.notify", lambda *a, **k: None)

    app = BlitztextApp(qapp)
    app.paste_service = Mock()
    yield app
    if app._collections_window is not None:
        app._collections_window._loaded_editor_text = app._collections_window._editor.toPlainText()
        app._collections_window.close()
    if app._compose_window is not None:
        app._compose_window.close()
    if app._history_panel is not None:
        app._history_panel.close()
    if app._main_window is not None:
        app._main_window.hide()
    set_language(DEFAULT_LANGUAGE)


# ---------------------------------------------------------------------------
# 1. MainWindow collection selector & active_collection persistence
# ---------------------------------------------------------------------------

@gui_only
def test_default_sammeln_behavior_stays_unchanged(blitztext_app, tmp_path):
    from app.config import BlitztextConfig

    win = blitztext_app._ensure_main_window()
    win.show()

    assert blitztext_app._active_collection_name() == ""
    assert blitztext_app._dictation_mode is False
    assert win._btn_dictation.isVisible()
    assert win._btn_collection.isVisible()

    # Standard toggle ON opens HistoryPanel and keeps active_collection empty.
    blitztext_app.set_dictation_mode(True)
    assert blitztext_app._dictation_mode is True
    assert blitztext_app._history_panel is not None
    assert blitztext_app._history_panel.isVisible()
    assert blitztext_app._active_collection_name() == ""

    # Standard toggle OFF stops collecting.
    blitztext_app.set_dictation_mode(False)
    assert blitztext_app._dictation_mode is False
    reloaded = BlitztextConfig(config_dir=tmp_path / "config")
    assert reloaded.features["active_collection"] == ""


@gui_only
def test_collection_picker_creates_selects_persists_and_appends(blitztext_app, tmp_path):
    from app.config import BlitztextConfig
    from app.feature_settings import FeatureSettings
    from app.note_collections import store_from_settings

    win = blitztext_app._ensure_main_window()
    win.show()

    # Create a new collection via the menu prompt helper.
    with patch("app.blitztext_linux.QInputDialog.getText", return_value=("Blitztext-Ideen", True)):
        created = blitztext_app.prompt_new_collection(win)

    assert created == "Blitztext-Ideen"
    assert blitztext_app._dictation_mode is True
    assert win._btn_dictation.isChecked() is True
    assert blitztext_app.action_dictation.isChecked() is True
    assert win._btn_collection.property("activeCollection") is True
    assert "Blitztext-Ideen" in win._btn_collection.toolTip()
    # Named collection mode does not pop open the legacy HistoryPanel.
    assert blitztext_app._history_panel is None or not blitztext_app._history_panel.isVisible()

    # Persisted in active_collection.
    reloaded = BlitztextConfig(config_dir=tmp_path / "config")
    assert reloaded.features["active_collection"] == "Blitztext-Ideen"

    # Dictations land at the end of the selected collection file.
    blitztext_app._on_worker_result("Erste Idee")
    blitztext_app._on_worker_result("Zweite Idee")

    store = store_from_settings(FeatureSettings.from_config(blitztext_app.config))
    content = store.read("Blitztext-Ideen")
    assert "Erste Idee" in content
    assert "Zweite Idee" in content
    assert content.index("Erste Idee") < content.index("Zweite Idee")

    # Menu lists standard mode, existing collection checked, new and edit actions.
    menu = win.build_collection_menu()
    labels = [action.text() for action in menu.actions() if not action.isSeparator()]
    assert "Blitztext-Ideen" in labels
    checked = [action.text() for action in menu.actions() if action.isChecked()]
    assert checked == ["Blitztext-Ideen"]

    # Turning Sammeln off stops collecting and clears active_collection.
    blitztext_app.set_dictation_mode(False)
    assert blitztext_app._active_collection_name() == ""
    blitztext_app._on_worker_result("Normales Diktat")
    assert "Normales Diktat" not in store.read("Blitztext-Ideen")


@gui_only
def test_persisted_active_collection_resumes_on_startup(qapp, isolated_config, monkeypatch):
    from app.blitztext_linux import BlitztextApp

    isolated_config.set_feature("active_collection", "Projekt-Alpha")
    isolated_config.save()

    monkeypatch.setattr("app.blitztext_linux.Config.load", classmethod(lambda cls: isolated_config))
    monkeypatch.setattr(BlitztextApp, "start_hotkey_worker", lambda self: None)
    monkeypatch.setattr("app.blitztext_linux.QSystemTrayIcon.show", lambda self: None)
    monkeypatch.setattr("app.blitztext_linux.QSystemTrayIcon.showMessage", lambda *a, **k: None)
    monkeypatch.setattr("app.blitztext_linux.notify_service.notify", lambda *a, **k: None)

    app = BlitztextApp(qapp)
    win = app._ensure_main_window()
    assert app._dictation_mode is True
    assert app.action_dictation.isChecked() is True
    assert win._btn_dictation.isChecked() is True
    assert win._btn_collection.property("activeCollection") is True
    win.hide()


# ---------------------------------------------------------------------------
# 2. Editor window, expected=read text, CollectionConflict handling
# ---------------------------------------------------------------------------

@gui_only
def test_editor_saves_with_exact_read_expected_even_for_crlf(qapp, isolated_config):
    from app.collections_window import CollectionsWindow
    from app.feature_settings import FeatureSettings
    from app.note_collections import store_from_settings

    store = store_from_settings(FeatureSettings.from_config(isolated_config))
    crlf_text = "## 2026-12-19T12:00:00\r\n\r\nZeile eins\r\n"
    store.write("CRLF-Notiz", crlf_text)

    win = CollectionsWindow(isolated_config)
    try:
        assert win.current_collection == "CRLF-Notiz"
        # Loading CRLF into QPlainTextEdit must not mark the document dirty.
        assert win.is_dirty is False
        assert win._loaded_text == crlf_text

        win._editor.setPlainText("Geänderter Text\n")
        assert win.is_dirty is True
        assert win.save_current() is True
        assert win.is_dirty is False
        assert store.read("CRLF-Notiz") == "Geänderter Text\n"
    finally:
        win.close()


@gui_only
def test_editor_conflict_reload_does_not_overwrite_disk(qapp, isolated_config):
    from app.collections_window import CollectionsWindow
    from app.feature_settings import FeatureSettings
    from app.note_collections import store_from_settings

    store = store_from_settings(FeatureSettings.from_config(isolated_config))
    store.write("Ideen", "Start\n")

    win = CollectionsWindow(isolated_config)
    try:
        win._editor.setPlainText("Meine Bearbeitung\n")
        # External append changes file on disk while editor has unsaved text.
        store.append("Ideen", "Neues Diktat")
        on_disk = store.read("Ideen")

        with patch.object(win, "_prompt_conflict", return_value="reload") as prompt:
            saved = win.save_current()

        assert saved is False
        prompt.assert_called_once_with("Ideen", on_disk)
        assert store.read("Ideen") == on_disk
        assert win._editor.toPlainText() == on_disk
        assert win.is_dirty is False
    finally:
        win.close()


@gui_only
def test_editor_conflict_keep_mine_uses_exc_current_and_rechecks(qapp, isolated_config):
    from app.collections_window import CollectionsWindow
    from app.feature_settings import FeatureSettings
    from app.note_collections import CollectionConflict, CollectionStore, store_from_settings

    store = store_from_settings(FeatureSettings.from_config(isolated_config))
    store.write("Ideen", "Version 1\n")

    win = CollectionsWindow(isolated_config)
    try:
        win._editor.setPlainText("Meine Fassung\n")
        store.write("Ideen", "Version 2\n")

        seen_expected: list[str | None] = []
        real_write = CollectionStore.write

        def spy_write(self, name, text, *, expected=None):
            seen_expected.append(expected)
            return real_write(self, name, text, expected=expected)

        with patch.object(CollectionStore, "write", spy_write), \
                patch.object(win, "_prompt_conflict", return_value="keep") as prompt:
            saved = win.save_current()

        assert saved is True
        prompt.assert_called_once_with("Ideen", "Version 2\n")
        assert seen_expected == ["Version 1\n", "Version 2\n"]
        assert store.read("Ideen") == "Meine Fassung\n"
        assert win.is_dirty is False
        assert win._loaded_text == "Meine Fassung\n"

        # Cancel keeps disk and unsaved editor text intact.
        win._editor.setPlainText("Noch ungespeichert\n")
        store.write("Ideen", "Version 3\n")
        with patch.object(win, "_prompt_conflict", return_value="cancel"):
            assert win.save_current() is False
        assert store.read("Ideen") == "Version 3\n"
        assert win._editor.toPlainText() == "Noch ungespeichert\n"
        assert win.is_dirty is True
    finally:
        win._loaded_editor_text = win._editor.toPlainText()
        win.close()


@gui_only
def test_editor_live_append_refreshes_when_clean_and_protects_when_dirty(qapp, isolated_config):
    from app.collections_window import CollectionsWindow
    from app.feature_settings import FeatureSettings
    from app.note_collections import store_from_settings

    store = store_from_settings(FeatureSettings.from_config(isolated_config))
    store.write("Ideen", "Alt\n")

    win = CollectionsWindow(isolated_config)
    try:
        # Clean editor refreshes live.
        store.append("Ideen", "Block 1")
        win.on_collection_appended("Ideen")
        assert "Block 1" in win._editor.toPlainText()
        assert win.is_dirty is False

        # Dirty editor preserves user edits and keeps old expected for conflict check.
        win._editor.setPlainText("Eigener Entwurf\n")
        store.append("Ideen", "Block 2")
        win.on_collection_appended("Ideen")
        assert win._editor.toPlainText() == "Eigener Entwurf\n"
        assert win.is_dirty is True
        assert "Block 2" not in (win._loaded_text or "")
    finally:
        win._loaded_editor_text = win._editor.toPlainText()
        win.close()


@gui_only
def test_editor_rename_updates_active_collection_and_rejects_duplicate(blitztext_app):
    from app.feature_settings import FeatureSettings
    from app.note_collections import store_from_settings

    blitztext_app.create_and_select_collection("Alt")
    store = store_from_settings(FeatureSettings.from_config(blitztext_app.config))
    store.get_or_create("Vorhanden")

    win = blitztext_app.show_collections_window("Alt")
    assert win.rename_current("Neu") == "Neu"
    assert blitztext_app._active_collection_name() == "Neu"

    with patch("app.collections_window.QMessageBox.warning") as warn:
        assert win.rename_current("Vorhanden") is None
    warn.assert_called_once()
    assert win.current_collection == "Neu"


# ---------------------------------------------------------------------------
# 3. Obsidian open (vault mode) & missing vault folder handling
# ---------------------------------------------------------------------------

@gui_only
def test_obsidian_button_only_in_vault_mode_and_opens_uri(qapp, isolated_config, tmp_path):
    from app.collections_window import CollectionsWindow
    from app.feature_settings import FeatureSettings
    from app.note_collections import store_from_settings

    # Local mode hides the Obsidian button.
    local_win = CollectionsWindow(isolated_config)
    try:
        assert local_win._btn_obsidian.isHidden() is True
    finally:
        local_win.close()

    # Vault mode shows it and passes obsidian://open?path=... to QDesktopServices.
    vault_dir = tmp_path / "MyVault"
    vault_dir.mkdir()
    isolated_config.set_feature("collections_backend", "vault")
    isolated_config.set_feature("collections_vault_dir", str(vault_dir))
    isolated_config.set_feature("collections_vault_subdir", "60_Notizen/Blitztext")
    isolated_config.save()

    store = store_from_settings(FeatureSettings.from_config(isolated_config))
    store.get_or_create("Vault-Ideen")
    expected_uri = store.obsidian_uri("Vault-Ideen")
    assert expected_uri is not None and expected_uri.startswith("obsidian://open?path=")

    vault_win = CollectionsWindow(isolated_config)
    try:
        assert vault_win._btn_obsidian.isHidden() is False
        assert vault_win._btn_obsidian.isEnabled() is True
        with patch("app.collections_window.QDesktopServices.openUrl", return_value=True) as open_url:
            assert vault_win.open_in_obsidian() is True
        open_url.assert_called_once()
        (url_arg,) = open_url.call_args.args
        assert url_arg.toString() == expected_uri
    finally:
        vault_win.close()


@gui_only
def test_missing_vault_folder_keeps_dictation_and_reports_clearly(blitztext_app, tmp_path):
    missing_vault = tmp_path / "does-not-exist-vault"
    blitztext_app.config.set_feature("collections_backend", "vault")
    blitztext_app.config.set_feature("collections_vault_dir", str(missing_vault))
    blitztext_app.config.set_feature("collections_vault_subdir", "60_Notizen/Blitztext")
    blitztext_app.config.set_feature("active_collection", "Ideen")
    blitztext_app.config.save()
    blitztext_app._dictation_mode = True

    warnings: list[tuple[str, str]] = []
    blitztext_app.show_tray_warning = lambda title, msg: warnings.append((title, msg))

    blitztext_app._on_worker_result("Wichtiger Gedanke darf nicht verloren gehen")

    # Dictation is preserved in history AND on clipboard.
    assert blitztext_app._history_panel is not None
    assert any(
        "Wichtiger Gedanke darf nicht verloren gehen" in e.text
        for e in blitztext_app._history_panel._entries
    )
    blitztext_app.paste_service.clipboard_only.assert_called_once_with(
        "Wichtiger Gedanke darf nicht verloren gehen"
    )
    assert len(warnings) == 1
    assert str(missing_vault) in warnings[0][1]
    assert not missing_vault.exists()

    # Collection menu handles missing vault cleanly without crashing.
    win = blitztext_app._ensure_main_window()
    menu = win.build_collection_menu()
    texts = [a.text() for a in menu.actions() if not a.isSeparator()]
    assert any("Vault" in text for text in texts)

    # Editor window catches FileNotFoundError cleanly when saving or reloading.
    editor = blitztext_app.show_collections_window()
    assert str(missing_vault) in editor._status_label.text()


# ---------------------------------------------------------------------------
# 4. Settings: local vs vault storage
# ---------------------------------------------------------------------------

@gui_only
def test_settings_dialog_saves_local_and_vault_collection_storage(qapp, isolated_config, tmp_path):
    from app.blitztext_linux import SettingsDialog
    from app.config import BlitztextConfig

    vault_dir = tmp_path / "VaultDir"
    vault_dir.mkdir()
    isolated_config.set_feature("active_collection", "Bleibt-Erhalten")
    isolated_config.save()

    dialog = SettingsDialog(isolated_config)
    cs = dialog.collections_settings
    assert cs.combo_backend.currentData() == "local"
    assert cs.edit_vault_subdir.text() == "60_Notizen/Blitztext"

    # Switch to vault mode without path -> rejected with warning.
    cs.combo_backend.setCurrentIndex(cs.combo_backend.findData("vault"))
    cs.edit_vault_dir.setText("")
    with patch("app.blitztext_linux.QMessageBox.warning") as warn:
        dialog.save_settings()
    warn.assert_called_once()
    assert dialog.result() == 0

    # Invalid subdir with '..' -> rejected with warning.
    cs.edit_vault_dir.setText(str(vault_dir))
    cs.edit_vault_subdir.setText("../outside")
    with patch("app.blitztext_linux.QMessageBox.warning") as warn:
        dialog.save_settings()
    warn.assert_called_once()
    assert dialog.result() == 0

    # Non-existent vault path shows inline warning while editing.
    cs.edit_vault_dir.setText(str(tmp_path / "not-there"))
    assert cs.lbl_vault_warning.isHidden() is False
    cs.edit_vault_dir.setText(str(vault_dir))
    assert cs.lbl_vault_warning.isHidden() is True

    # Valid vault settings persist via set_feature + save_settings_from.
    cs.edit_vault_subdir.setText("60_Notizen/Blitztext")
    dialog.save_settings()
    assert dialog.result() == dialog.DialogCode.Accepted

    reloaded = BlitztextConfig(config_dir=tmp_path / "config")
    assert reloaded.features["collections_backend"] == "vault"
    assert reloaded.features["collections_vault_dir"] == str(vault_dir)
    assert reloaded.features["collections_vault_subdir"] == "60_Notizen/Blitztext"
    # Active collection is preserved across storage settings save.
    assert reloaded.features["active_collection"] == "Bleibt-Erhalten"


# ---------------------------------------------------------------------------
# 5. "Als Prompt verwenden" handoff & i18n
# ---------------------------------------------------------------------------

@gui_only
def test_use_as_prompt_hands_text_to_prompt_window_when_available(blitztext_app):
    from app.feature_settings import FeatureSettings
    from app.note_collections import store_from_settings

    store = store_from_settings(FeatureSettings.from_config(blitztext_app.config))
    store.write("Ideen", "Bitte strukturiere diese Punkte.\n")

    editor = blitztext_app.show_collections_window("Ideen")
    received: list[str] = []
    editor.use_as_prompt_requested.connect(received.append)

    # Without show_prompt_window (before P2 lands): emits signal, shows warning, no crash.
    assert editor.use_as_prompt() is True
    assert received == ["Bitte strukturiere diese Punkte.\n"]
    assert editor._status_label.text()

    # With show_prompt_window present (after P2 lands): forwards exact text.
    prompt_mock = Mock()
    blitztext_app.show_prompt_window = prompt_mock
    assert editor.use_as_prompt() is True
    prompt_mock.assert_called_once_with("Bitte strukturiere diese Punkte.\n")

    # Empty text does not emit.
    editor._editor.setPlainText("   \n")
    assert editor.use_as_prompt() is False
    assert prompt_mock.call_count == 1


@gui_only
def test_use_in_compose_and_dirty_protection(blitztext_app, tmp_path):
    from app.feature_settings import FeatureSettings
    from app.note_collections import store_from_settings

    store = store_from_settings(FeatureSettings.from_config(blitztext_app.config))
    store.write("Ideen & Pläne", "Ausgangstext\n")
    store.write("Zweite", "Anderer Text\n")

    # Ampersands in collection names are escaped for Qt menu items.
    win = blitztext_app._ensure_main_window()
    menu = win.build_collection_menu()
    labels = [action.text() for action in menu.actions() if not action.isSeparator()]
    assert "Ideen && Pläne" in labels

    # Use in compose forwards text into ComposeWindow.
    editor = blitztext_app.show_collections_window("Ideen & Pläne")
    assert editor.use_in_compose() is True
    assert blitztext_app._compose_window is not None
    assert blitztext_app._compose_window.txtInput.toPlainText() == "Ausgangstext\n"

    # Unsaved edits survive a reload even when the configured folder changes.
    editor._editor.setPlainText("Ungespeicherte Änderung\n")
    assert editor.is_dirty is True
    other_dir = tmp_path / "other-collections"
    blitztext_app.config.set_feature("collections_local_dir", str(other_dir))
    other_store = store_from_settings(FeatureSettings.from_config(blitztext_app.config))
    other_store.write("NeuOrdner", "Fremdtext\n")

    editor.reload_collections()
    assert editor._editor.toPlainText() == "Ungespeicherte Änderung\n"
    assert editor.is_dirty is True

    # Cancelling the new-collection name prompt does not ask to discard unsaved edits.
    with patch("app.collections_window.QInputDialog.getText", return_value=("", False)), \
            patch.object(editor, "_confirm_discard_or_save") as confirm:
        assert editor.create_collection() is None
    confirm.assert_not_called()
    assert editor.is_dirty is True


@gui_only
def test_collections_window_retranslates_between_de_and_en(qapp, isolated_config):
    from app.collections_window import CollectionsWindow
    from app.i18n import DEFAULT_LANGUAGE, set_language, t

    set_language("de")
    win = CollectionsWindow(isolated_config)
    try:
        assert win.windowTitle() == t("collection.window.title")
        assert win._btn_use_as_prompt.text() == "Als Prompt verwenden"
        set_language("en")
        win.retranslate_ui()
        assert win.windowTitle() == "Collections"
        assert win._btn_use_as_prompt.text() == "Use as prompt"
    finally:
        set_language(DEFAULT_LANGUAGE)
        win.close()
