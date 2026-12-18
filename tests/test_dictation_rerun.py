"""Offline integration of recording, history, rerun and clipboard delivery."""
import io
import os
import wave
from unittest.mock import Mock

import pytest
from PyQt6.QtCore import QEvent, QThreadPool, QTimer
from PyQt6.QtWidgets import QApplication, QComboBox

from app import blitztext_linux as main, dictation_cache, tts_cache
from app.workflows import WorkflowType as Mode

pytestmark = pytest.mark.skipif(os.getenv("WHISPER_GUI_TESTS") != "1", reason="GUI tests")


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    qt = QApplication.instance() or QApplication([])
    cfg = main.Config.load(tmp_path / "config.json")
    cfg.notes_folder = ""
    cfg.autopaste = False
    monkeypatch.setattr(main.Config, "load", lambda: cfg)
    monkeypatch.setattr(main.BlitztextApp, "start_hotkey_worker", lambda self: None)
    monkeypatch.setattr(main.BlitztextApp, "_build_llm_service", lambda self: Mock(is_available=lambda: True))
    monkeypatch.setattr(main, "AudioRecorder", Mock())
    monkeypatch.setattr(main, "transcribe", Mock(return_value="Original"))
    monkeypatch.setattr(dictation_cache, "runtime_dir", lambda: str(tmp_path))
    monkeypatch.setattr(tts_cache, "runtime_dir", lambda: str(tmp_path))
    monkeypatch.setattr(main, "clean_transcript", lambda text, *args: text)
    app = main.BlitztextApp(qt)
    app.paste_service = Mock()
    app.show_tray_error = Mock()
    app.jobs = []
    monkeypatch.setattr(QThreadPool.globalInstance(), "start", app.jobs.append)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", ""))
        stream.writeframes(bytes(32))
    app.audio = buf.getvalue()
    app.cache = dictation_cache.DictationCache(cfg)
    wav = tmp_path / "source.wav"
    wav.write_bytes(app.audio)
    app.audio_recorder.stop.return_value = wav
    yield app
    if app._history_panel:
        app._history_panel.close()
        for timer in app._history_panel.findChildren(QTimer):
            timer.stop()
        app._history_panel.deleteLater()
    app.tray_icon.hide()
    app.deleteLater()


def record(app, mode=Mode.LOCAL):
    app.current_workflow = mode
    app._stop_recording_and_process()
    app.jobs.pop().run()
    app.paste_service.reset_mock()
    main.transcribe.reset_mock()
    return app._history_panel


def test_rewrite_dialog_uses_cached_raw(pipeline):
    app = pipeline
    app.llm_service.rewrite.return_value = "Edited"
    panel = record(app, Mode.TEXT_IMPROVER)
    original = panel._entries[0]
    assert original.text == "Edited"
    assert app.cache.get(original.cache_key)[0]["raw_transcript"] == "Original"
    app.llm_service.rewrite_text.return_value = "Second"
    app.config.autopaste = True
    selected = []

    def accept():
        dialog = QApplication.activeModalWidget()
        mode, preset, provider = dialog.findChildren(QComboBox)
        preset.setCurrentIndex(1)
        selected.append(preset.currentData())
        dialog.accept()

    QTimer.singleShot(0, accept)
    panel._entry_widgets[0].rewrite_button.click()
    assert app.state == "LLM_REWRITING"
    assert not app.start_rerun(original)
    app.jobs.pop().run()
    main.transcribe.assert_not_called()
    app.llm_service.rewrite_text.assert_called_once_with(
        Mode.TEXT_IMPROVER, "Original", writing_preset=selected[0])
    assert [item.text for item in panel._entries] == ["Second", "Edited"]
    assert panel._entries[1] is original
    assert panel._entries[0].cache_key == original.cache_key
    app.paste_service.clipboard_only.assert_called_once_with("Second")
    app.paste_service.paste.assert_not_called()
    assert app.state == "IDLE"


def test_retranscribe_local_and_rewrite_variant(pipeline):
    app = pipeline
    panel = record(app)
    app.config.backend = "openai-cloud"
    app.config.language = "en"
    app.config.model = "small"
    seen = []

    def recognize(**kwargs):
        path = kwargs["wav_file"]
        seen.append((path, path.read_bytes()))
        return "New raw"

    main.transcribe.side_effect = recognize
    panel._entry_widgets[0].transcribe_button.click()
    app.jobs.pop().run()
    assert seen[0][1] == app.audio and not seen[0][0].exists()
    kwargs = main.transcribe.call_args.kwargs
    assert (kwargs["language"], kwargs["model"]) == ("en", "small")
    assert kwargs["backend"] == "faster-whisper" and not kwargs["api_key"]
    app.paste_service.clipboard_only.assert_called_once_with("New raw")
    assert [item.text for item in panel._entries] == ["New raw", "Original"]
    app.llm_service.rewrite_text.return_value = "Variant"
    assert app.start_rerun(panel._entries[0], Mode.EMOJI_TEXT)
    app.jobs.pop().run()
    assert app.llm_service.rewrite_text.call_args.args == (Mode.EMOJI_TEXT, "New raw")
    assert app.cache.get(panel._entries[1].cache_key)[0]["raw_transcript"] == "Original"


def test_expired_after_click_and_missing_key(pipeline, monkeypatch):
    app = pipeline
    panel = record(app)
    panel._entry_widgets[0].transcribe_button.click()
    monkeypatch.setattr(dictation_cache, "MAX_AGE_SECONDS", 0)
    app.jobs.pop().run()
    panel.add_entry("No audio")
    assert panel.entry_count == 2
    for widget in panel._entry_widgets:
        assert not widget.rewrite_button.isEnabled()
        assert not widget.transcribe_button.isEnabled()
        assert "24" in widget.reason.text()
    main.transcribe.assert_not_called()
    app.paste_service.clipboard_only.assert_not_called()
    assert app.state == "IDLE"


@pytest.mark.parametrize("state", ["RECORDING", "LLM_REWRITING", "TRANSCRIBING"])
def test_busy(pipeline, state):
    panel = record(pipeline)
    pipeline.state = state
    panel.refresh_actions()
    assert not panel._entry_widgets[0].rewrite_button.isEnabled()
    assert not pipeline.start_rerun(panel._entries[0])
    assert not pipeline.jobs


def test_failed_original_and_failed_retry(pipeline):
    app = pipeline
    app.llm_service.rewrite.side_effect = RuntimeError("offline")
    panel = record(app, Mode.TEXT_IMPROVER)
    original, = panel._entries
    assert original.text == "Original"
    assert app.cache.get(original.cache_key)[0]["status"] == "rewrite_failed"
    assert panel._entry_widgets[0].rewrite_button.isEnabled()
    app.llm_service.rewrite_text.side_effect = RuntimeError("unavailable")
    assert app.start_rerun(original, Mode.TEXT_IMPROVER)
    app.jobs.pop().run()
    assert panel._entries == [original]
    assert "unavailable" in panel._status.text()
    app.paste_service.clipboard_only.assert_not_called()
    assert not app.rerun_busy()


def test_restore_and_switch_provider(pipeline, monkeypatch):
    app = pipeline
    key = app.cache.put(app.audio, mode="emoji_text", backend="faster-whisper",
                        language="de", status="rewrite_failed", raw_transcript="Recovered")
    panel = app._ensure_history_panel()
    assert panel._entries[0].cache_key == key
    factory = Mock()
    factory.return_value.rewrite_text.return_value = "Retry"
    monkeypatch.setattr(main, "LLMService", factory)
    monkeypatch.setattr(main.Config, "resolve_llm_api_key", lambda self: "")
    assert app.start_rerun(panel._entries[0], Mode.EMOJI_TEXT, provider="openrouter")
    app.jobs.pop().run()
    assert factory.call_args.kwargs["api_key_env"] == "OPENROUTER_API_KEY"
    assert app.config.llm_provider == "openai"
    assert [item.text for item in panel._entries] == ["Retry", "Recovered"]


def test_queued_worker_delivery(pipeline):
    app = pipeline
    pool = QThreadPool()
    app.current_workflow = Mode.LOCAL
    app._stop_recording_and_process()
    pool.start(app.jobs.pop())
    assert pool.waitForDone(3000)
    QApplication.sendPostedEvents(None, QEvent.Type.MetaCall)
    panel = app._history_panel
    entry, = panel._entries
    assert entry.cache_key == app.cache.list()[0]["id"]
    app.llm_service.rewrite_text.return_value = "Queued"
    app.paste_service.reset_mock()
    assert app.start_rerun(entry, Mode.TEXT_IMPROVER)
    pool.start(app.jobs.pop())
    assert pool.waitForDone(3000)
    QApplication.sendPostedEvents(None, QEvent.Type.MetaCall)
    assert [item.text for item in panel._entries] == ["Queued", "Original"]
    app.paste_service.clipboard_only.assert_called_once_with("Queued")
    assert not app.rerun_busy()


def test_entries_without_recording_show_no_rerun_actions():
    QApplication.instance() or QApplication([])
    from app.history_panel import HistoryEntry, HistoryEntryWidget

    plain = HistoryEntryWidget(HistoryEntry(text="nur Text"))
    cached = HistoryEntryWidget(HistoryEntry(text="aus Aufnahme", cache_key="a" * 32))
    assert plain.transcribe_button.isHidden() and plain.rewrite_button.isHidden()
    assert plain.reason.isHidden()
    assert not cached.transcribe_button.isHidden()
