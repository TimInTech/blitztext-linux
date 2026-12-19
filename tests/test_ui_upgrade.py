"""Regression checks for the compact panel. No microphone, clipboard or API."""
import os
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from app import theme
from app.audio_recorder import AudioRecorder
from app.config import BlitztextConfig
from app.history_panel import HistoryEntry
from app.i18n import get_language, set_language, t
from app.main_window import MainWindow
from app.workflows import WorkflowType
from tests.test_dictation_rerun import pipeline, record


_TEST_WAV = "recording.wav"


def test_meter_reads_recent_samples_without_moving_the_writer(tmp_path, monkeypatch):
    recorder = AudioRecorder(tmp_path)
    now = [1.0]
    monkeypatch.setattr("app.audio_recorder.time.monotonic", lambda: now[0])
    with recorder._create_file(_TEST_WAV) as writer:
        recorder._meter_fd = os.open(_TEST_WAV, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=recorder._job_fd)
        writer.write(b"RIFF" + b"\x7f" * 40 + bytes(3200))
        writer.flush()
        assert recorder.input_level() == 0
        writer.write(b"\x00\x20" * 1600)
        writer.flush()
        assert .85 < recorder.input_level() < 1
        assert writer.tell() == 6444
        now[0] += 0.3
        assert recorder.input_level() == 0
    recorder.discard()
    assert recorder._meter_fd is None
    assert recorder.input_level() == 0


@pytest.fixture
def panel(tmp_path, request):
    if os.getenv("WHISPER_GUI_TESTS") != "1":
        pytest.skip("offscreen GUI suite")
    app = QApplication.instance() or QApplication([])
    previous = get_language()
    set_language(getattr(request, "param", "de"))
    previous_style = app.styleSheet()
    theme.apply_theme(app)
    controller = Mock(config=BlitztextConfig(tmp_path))
    controller.audio_recorder = SimpleNamespace(input_level=lambda: .85)
    window = MainWindow(controller)
    window.show()
    app.processEvents()
    yield window
    window.close()
    window.deleteLater()
    app.setStyleSheet(previous_style)
    set_language(previous)


def test_select_and_navigate(panel):
    w = panel
    assert not hasattr(w, "_btn_options")
    assert w._btn_toggle.hasFocus()
    for target in [w._seg_local, w._seg_ai]:
        QTest.keyClick(w.focusWidget(), Qt.Key.Key_Tab)
        assert target.hasFocus()
    QTest.keyClick(w._seg_ai, Qt.Key.Key_Return)
    for target in [w._action_combo, w._preset_combo, w._btn_edit_text,
                   w._btn_history, w._btn_tts, w._btn_dictation, w._btn_snippets, w._btn_prompt, w._btn_settings,
                   w._btn_minimize, w._btn_close, w._btn_toggle]:
        QTest.keyClick(w.focusWidget(), Qt.Key.Key_Tab)
        assert target.hasFocus(), target.objectName()
    QTest.keyClick(w._btn_toggle, Qt.Key.Key_Return)
    w._controller.gui_toggle_recording.assert_called_once_with(WorkflowType.TEXT_IMPROVER)


def test_cloud_route_is_explicit(panel):
    panel._controller.config.backend = "openrouter"
    panel.update_state("RECORDING", WorkflowType.TRANSCRIPTION, None)
    assert panel._hotkey_route.isVisible() and "Cloud · OpenRouter" in panel._hotkey_route.text()
    assert "openai/gpt-4o-transcribe" in panel._route.toolTip()
    assert not panel._seg_local.isVisible()
    panel.update_state("TRANSCRIBING", WorkflowType.TRANSCRIPTION, None)
    assert panel._hotkey_route.isVisible()
    assert not panel._seg_local.isChecked()
    assert not panel._seg_ai.isChecked()
    panel.update_state("IDLE", None, None)
    assert panel._seg_local.isChecked()
    panel._seg_ai.click()
    assert "OpenRouter" in panel._route.accessibleName()
    assert "OpenAI" in panel._route.toolTip()


def test_motion_lifecycle(panel, monkeypatch):
    b = panel._btn_toggle
    panel.update_state("RECORDING", WorkflowType.LOCAL, None)
    b._tick()
    assert b._level > .4 and b._anim.isActive()
    panel.hide()
    assert not b._anim.isActive() and not panel._timer.isActive()
    panel.show()
    # Offscreen show() alone does not reactivate an existing window.
    QApplication.setActiveWindow(panel)
    QApplication.processEvents()
    assert b._anim.isActive()
    panel._exposed = False
    panel._sync_visibility()
    assert not b._anim.isActive() and not panel._timer.isActive()
    monkeypatch.setattr(theme, "reduced_motion", lambda: True)
    panel._exposed = True
    panel._sync_visibility()
    assert not b._anim.isActive()
    panel.update_state("TRANSCRIBING", None, None)
    assert not b._anim.isActive() and b.mode == "PROCESSING"


@pytest.mark.parametrize("panel", ["en", "de"], indirect=True)
def test_card_actions_and_dismissal(panel):
    w = panel
    entry = HistoryEntry("Example " * 60, cache_key="test")
    old_size = w.size()
    w.show_result(entry, True)
    QApplication.processEvents()
    assert w.size() == old_size and w._btn_toggle.isVisible()
    assert w._result_card.isVisible() and not w._route.isVisible()
    assert w._preview.text().endswith("…")
    assert 2000 <= w._result_timer.interval() <= 3000
    QTest.mouseClick(w._result_rewrite, Qt.MouseButton.LeftButton)
    w._controller.rewrite_result.assert_called_once_with(entry)
    assert w._route.isVisible() and not w._preview.text()
    w.show_result(entry, False, in_editor=True)
    assert w._copy_result.text() == t("result.editor")
    assert not w._result_rewrite.isEnabled()
    QTest.keyClick(w, Qt.Key.Key_Escape)
    assert not w._result_timer.isActive()
    w.show_result(entry, True)
    w._result_history.click()
    w._controller.show_history_panel.assert_called_once()
    w.show_result(entry, True)
    w.update_state("RECORDING", WorkflowType.LOCAL, None)
    assert not w._result_card.isVisible() and w._btn_discard.isVisible()


def test_card_expiry_and_no_replay_after_hide(panel):
    entry = HistoryEntry("Example")
    panel.show_result(entry, False)
    panel._result_timer.start(10)
    QTest.qWait(50)
    assert not panel._result_card.isVisible() and panel._result_entry is None
    panel.hide()
    panel.show_result(entry, False)
    panel.show()
    assert not panel._result_card.isVisible()


def test_hint_once(panel):
    cfg = panel._controller.config
    panel.show_upgrade_hint(cfg)
    assert panel._hint.isVisible()
    panel._understood.click()
    panel.show_upgrade_hint(BlitztextConfig(cfg.config_dir))
    assert not panel._hint.isVisible()
    assert cfg.config_file.stat().st_mode & 0o777 == 0o600


def test_hint_never_replaces_invalid_settings(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{")
    BlitztextConfig(tmp_path).mark_ui_upgrade_hint_seen()
    assert path.read_text() == "{"


def test_contrast_floor():
    def luminance(rgb):
        values = (v / 255 for v in bytes.fromhex(rgb[1:]))
        return sum(weight * (v / 12.92 if v < .04045 else ((v + .055) / 1.055) ** 2.4)
                   for weight, v in zip((.2126, .7152, .0722), values))

    for fg in (theme.APP_TEXT, theme.APP_TEXT_DIM, theme.APP_TEXT_FAINT, theme.STATE_ERROR,
               theme.BLITZ_300, theme.STATE_IDLE):
        for bg in (theme.APP_SURFACE_HOVER, theme.APP_SURFACE_RAISED, "#373123", "#383b40"):
            assert (luminance(fg) + .05) / (luminance(bg) + .05) >= 4.5, (fg, bg)


@pytest.mark.skipif(os.getenv("WHISPER_GUI_TESTS") != "1", reason="offscreen GUI suite")
def test_card_rewrites_the_recorded_entry_without_opening_history(pipeline):
    app = pipeline
    window = app._ensure_main_window()
    window.show()
    QApplication.processEvents()
    try:
        history = record(app)
        QApplication.processEvents()
        assert window._result_card.isVisible()
        assert window._result_rewrite.isEnabled()
        assert not history.isVisible()
        app.llm_service.rewrite_text.return_value = "Revision"
        QTimer.singleShot(0, lambda: QApplication.activeModalWidget().accept())
        window._result_rewrite.click()
        assert app.state == "LLM_REWRITING"
        app.jobs.pop().run()
        assert window._result_entry is history._entries[0]
        assert window._preview.text() == "Revision"
        assert not history.isVisible()
        app.paste_service.clipboard_only.assert_called_once_with("Revision")
    finally:
        window.close()


@pytest.mark.parametrize("panel", ["de", "en"], indirect=True)
def test_long_values_fit(panel):
    w = panel
    w.set_history_count(999)
    w._controller.config.model = "large-v3-turbo"
    w.refresh_audio_route()
    QApplication.processEvents()
    width = w.width()
    assert width <= 232 and w.height() <= 245
    for button in (w._btn_history, w._btn_edit_text, w._btn_tts):
        assert min(button.width(), button.height()) >= 36
        assert button.toolTip() and button.accessibleName()
        assert not button.text() and not button.icon().isNull()
    assert "Whisper large-v3-turbo" in w._route.accessibleName()
    w._seg_ai.click()
    w.set_preset("custom")
    w._controller.config.llm_provider = "custom"
    w.refresh_audio_route()
    QApplication.processEvents()
    assert w.width() == width and w.height() <= 275
    assert t("mainwindow.provider.custom") in w._route.toolTip()
    action, style = w._action_combo, w._preset_combo
    assert action.y() == style.y() and abs(action.width() - style.width()) <= 1
    assert action.geometry().right() < style.x()
    for combo in (action, style):
        # Match Qt's style-specific text area, excluding the arrow and padding.
        from PyQt6.QtWidgets import QStyle, QStyleOptionComboBox
        option = QStyleOptionComboBox()
        combo.initStyleOption(option)
        field = combo.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxEditField, combo
        )
        for row in range(combo.count()):
            if combo.itemData(row) is not None:
                assert combo.fontMetrics().horizontalAdvance(combo.itemText(row)) <= field.width() + 1
        # Check each actual menu item against Qt's measured, styled viewport.
        combo.showPopup()
        QApplication.processEvents()
        view = combo.view()
        for row in range(combo.count()):
            index = combo.model().index(row, 0)
            assert view.viewport().rect().contains(view.visualRect(index))
            assert view.sizeHintForIndex(index).width() <= view.viewport().width()
        combo.hidePopup()


@pytest.mark.parametrize("panel", ["de", "en"], indirect=True)
def test_last_style_item_edits_without_changing_preset(panel):
    panel._seg_ai.click()
    panel.set_preset("shorten")
    QApplication.processEvents()
    menu = panel._preset_combo
    last = menu.count() - 1
    assert menu.itemText(last) == t("compose.custom.edit")
    assert menu.itemData(last) is None
    menu.setFocus()
    QTest.keyClick(menu, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
    QApplication.processEvents()
    view = menu.view()
    assert view.isVisible()
    QTest.keyClick(view, Qt.Key.Key_End)
    QTest.keyClick(view, Qt.Key.Key_Return)
    QApplication.processEvents()
    panel._controller.show_custom_prompt.assert_called_once_with()
    panel._controller.main_window_preset_changed.assert_not_called()
    assert menu.currentData() == "shorten"
    menu.setCurrentIndex(menu.findData("custom"))
    panel._controller.main_window_preset_changed.assert_called_once_with("custom")


def test_panel_keeps_three_control_rows_or_fewer(panel):
    for workflow in (WorkflowType.LOCAL, WorkflowType.TEXT_IMPROVER, WorkflowType.EMOJI_TEXT):
        for state in ("IDLE", "RECORDING", "TRANSCRIBING", "LLM_REWRITING"):
            panel.update_state(state, workflow, None)
            QApplication.processEvents()
            assert panel.width() <= 232 and panel.height() <= (245 if workflow == WorkflowType.LOCAL else 275)
            rows = {button.y() for button in (panel._seg_local, panel._seg_ai, panel._route,
                                              panel._action_combo, panel._preset_combo,
                                              panel._btn_edit_text, panel._btn_history, panel._btn_tts)
                    if button.isVisible()}
            assert len(rows) == (2 if workflow == WorkflowType.LOCAL else 3)
            assert panel._status_label.geometry().bottom() < panel._btn_toggle.y()
            tools = (panel._btn_edit_text, panel._btn_history, panel._btn_tts)
            assert len({button.y() for button in tools}) == 1
            right = panel._btn_discard if state == "RECORDING" else panel._btn_dictation
            assert right.isVisible()
            assert right.mapTo(panel._main_panel, right.rect().center()).y() == tools[0].geometry().center().y()
            for left, other in zip(tools, tools[1:]):
                assert left.geometry().right() < other.x()

@pytest.mark.parametrize("panel", ["de", "en"], indirect=True)
@pytest.mark.parametrize("backend,cached,key,issue,tab", [
    ("openai-whisper", False, False, "model", 0),
    ("faster-whisper", True, False, "key", 1),
    ("openai-cloud", True, False, "cloud", 0),
    ("openai-whisper", True, True, None, None),
])
def test_hint_routes_missing_setup(panel, monkeypatch, backend, cached, key, issue, tab):
    cfg = panel._controller.config
    cfg.backend = backend
    monkeypatch.setattr("app.main_window.local_model_cached", lambda *_: cached)
    monkeypatch.setattr(cfg, "resolve_llm_api_key", lambda: "dummy" if key else "")
    monkeypatch.setattr(cfg, "resolve_transcription_api_key", lambda: "")
    panel.show_upgrade_hint(cfg)
    QApplication.processEvents()
    assert t("mainwindow.hint") in panel._hint_text.text()
    assert panel._hint_settings.isVisible() == bool(issue)
    assert panel.width() <= 232 and panel.height() <= 245
    if issue:
        assert t(f"mainwindow.hint.{issue}").format(model=cfg.model) in panel._hint_text.text()
        panel._hint_settings.click()
        panel._controller.show_settings_dialog.assert_called_once_with(tab)
    else:
        QTest.keyClick(panel, Qt.Key.Key_Escape)
    assert panel._seg_local.isVisible() and not panel._hint.isVisible()
    assert cfg.ui_upgrade_hint_seen


def test_model_hint_uses_cache_files_without_loading_an_engine(tmp_path, monkeypatch):
    from app.transcribe import local_model_cached

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path))
    assert not local_model_cached("openai-whisper", "base")
    (tmp_path / "whisper").mkdir()
    (tmp_path / "whisper/base.pt").touch()
    assert local_model_cached("openai-whisper", "base")
    assert not local_model_cached("faster-whisper", "base")
    snapshot = tmp_path / "models--Systran--faster-whisper-base/snapshots/fixture"
    snapshot.mkdir(parents=True)
    (snapshot / "model.bin").touch()
    assert local_model_cached("faster-whisper", "base")
