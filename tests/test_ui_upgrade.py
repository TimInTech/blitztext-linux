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
    assert w._mode_label is w._btn_options
    assert w._btn_toggle.hasFocus()
    for target in [w._seg_local, w._seg_ai]:
        QTest.keyClick(w.focusWidget(), Qt.Key.Key_Tab)
        assert target.hasFocus()
    QTest.keyClick(w._seg_ai, Qt.Key.Key_Return)
    QTest.keyClick(w._seg_ai, Qt.Key.Key_Tab)
    assert w._mode_label.hasFocus()
    QTest.keyClick(w._mode_label, Qt.Key.Key_Return)
    QApplication.processEvents()
    assert w._options_popup.isVisible() and w._providers.button(0).hasFocus()
    QTest.keyClick(w._providers.button(0), Qt.Key.Key_Escape)
    QApplication.processEvents()
    assert not w._options_popup.isVisible() and w._mode_label.hasFocus()
    for target in [w._action_combo, w._preset_combo, w._btn_prompt, w._btn_dictation,
                   w._btn_edit_text, w._btn_history, w._btn_tts, w._btn_settings,
                   w._btn_minimize, w._btn_close, w._btn_toggle]:
        QTest.keyClick(w.focusWidget(), Qt.Key.Key_Tab)
        assert target.hasFocus(), target.objectName()
    QTest.keyClick(w._btn_toggle, Qt.Key.Key_Return)
    w._controller.gui_toggle_recording.assert_called_once_with(WorkflowType.TEXT_IMPROVER)


def test_cloud_route_is_explicit(panel):
    panel._controller.config.backend = "openrouter"
    panel.update_state("RECORDING", WorkflowType.TRANSCRIPTION, None)
    assert "Cloud" in panel._mode_label.text()
    assert not panel._seg_local.isChecked()
    panel.update_state("IDLE", None, None)
    assert panel._seg_local.isChecked()
    panel._seg_ai.click()
    assert "OpenRouter" in panel._mode_label.caption
    assert "OpenAI" in panel._mode_label.text()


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
    assert w._result_card.isVisible() and not w._mode_label.isVisible()
    assert w._preview.text().endswith("…")
    assert 2000 <= w._result_timer.interval() <= 3000
    QTest.mouseClick(w._result_rewrite, Qt.MouseButton.LeftButton)
    w._controller.rewrite_result.assert_called_once_with(entry)
    assert w._mode_label.isVisible() and not w._preview.text()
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
        for bg in (theme.APP_SURFACE_HOVER, theme.APP_SURFACE_RAISED, "#373123", "#30343a"):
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
    w.set_model("large-v3-turbo")
    QApplication.processEvents()
    width = w.width()
    assert width <= 260 and w.height() <= 282
    for button in (w._btn_history, w._btn_edit_text, w._btn_tts):
        assert button.sizeHint().width() <= button.width(), button.text()
    assert w._mode_label.fontMetrics().horizontalAdvance(w._mode_label.text()) <= w._mode_label.width() - 35
    w._seg_ai.click()
    w.set_preset("custom")
    w.set_llm_provider("custom")
    QApplication.processEvents()
    assert w.width() == width
    for combo in (w._action_combo, w._preset_combo):
        assert combo.fontMetrics().horizontalAdvance(combo.currentText()) < combo.width() - 32
