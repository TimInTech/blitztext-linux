"""Offline GUI coverage for prompt generation and private recording delivery."""
from __future__ import annotations

import os
from threading import Event, get_ident
from unittest.mock import Mock

import pytest
from PyQt6.QtCore import QThreadPool, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from app import blitztext_linux as main
from app.config import ConfigError
from app.i18n import get_language, set_language, t
from app.llm_service import LLMService
from app.prompt_builder import (
    RESULT_SEPARATOR, PromptMode, PromptOptions, build_system_prompt, build_user_message,
)
from app.prompt_targets import TARGETS
from app.workflows import WorkflowType

pytestmark = pytest.mark.skipif(os.getenv("WHISPER_GUI_TESTS") != "1", reason="GUI tests")


@pytest.fixture
def controller(tmp_path, monkeypatch):
    qt = QApplication.instance() or QApplication([])
    previous = get_language()
    cfg = main.Config(config_dir=tmp_path)
    cfg.dictation_cache_enabled = False
    cfg.pause_media = False
    cfg.notes_folder = ""
    cfg.custom_terms = ["Blitztext"]
    cfg.llm_provider = "openrouter"
    cfg.llm_model = "test/model"
    service = LLMService(api_key="".join(("fake", "value")), client=Mock(), model=cfg.llm_model)
    monkeypatch.setattr(main.Config, "load", lambda: cfg)
    monkeypatch.setattr(main.BlitztextApp, "start_hotkey_worker", lambda self: None)
    monkeypatch.setattr(main.BlitztextApp, "_build_llm_service", lambda self: service)
    monkeypatch.setattr(main, "AudioRecorder", Mock())
    monkeypatch.setattr(main.focus_service, "active_window_id", lambda: None)
    monkeypatch.setattr(main, "transcribe", Mock(return_value="Original"))
    monkeypatch.setattr(main, "clean_transcript", lambda text, *args: text)
    app = main.BlitztextApp(qt)
    app.audio_recorder.stop.return_value = tmp_path / "mock.wav"
    app.paste_service = Mock()
    app.show_tray_warning = Mock()
    app.jobs = []
    monkeypatch.setattr(QThreadPool.globalInstance(), "start", app.jobs.append)
    yield app
    for widget in (app._prompt_window, app._main_window, app._history_panel):
        if widget:
            widget.close()
            widget.deleteLater()
    app.tray_icon.hide()
    app.deleteLater()
    set_language(previous)


def _join(window):
    for thread in list(window._threads):
        thread.join(3)
        assert not thread.is_alive()


def _finish(window):
    _join(window)
    QApplication.processEvents()
    assert window.generate.isVisible()
    assert not window.progress.isVisible()


def test_both_entries_work_without_ai_and_keep_preset(controller, monkeypatch):
    app = controller
    app.llm_service.api_key = ""
    app.update_menu_availability()
    assert app.action_prompt.isEnabled() and app.action_prompt in app.menu.actions()
    assert app.action_prompt.text() == t("prompt.title")
    app.action_prompt.trigger()
    window = app._prompt_window
    window.input.setPlainText("New task")
    assert window.isVisible() and window.provider.text() == t("prompt.setup")
    assert not window.generate.isEnabled() and window.record.isEnabled()
    app.show_settings_dialog = Mock()
    window.settings.click()
    app.show_settings_dialog.assert_called_once_with(1)
    window.close()
    main_window = app._ensure_main_window()
    main_window._seg_local.click()
    assert main_window._btn_prompt.isVisibleTo(main_window)
    main_window._seg_ai.click()
    assert main_window._btn_prompt.isVisibleTo(main_window)
    preset = main_window._preset_combo.currentData()
    assert main_window._btn_prompt.toolTip() == t("prompt.entry.tip")
    main_window._btn_prompt.click()
    assert main_window._preset_combo.currentData() == preset == app.config.writing_preset
    assert window.isVisible() and window.input.toPlainText() == "New task"
    service = Mock(model="new-model", is_available=lambda: True)
    monkeypatch.setattr(app, "_build_llm_service", lambda: service)
    app._rebuild_llm_service()
    assert window.generate.isEnabled() and "new-model" in window.provider.text()
    service.model = ""
    window.refresh_service()
    assert not window.generate.isEnabled() and window.settings.isEnabled()


def test_preferences_round_trip_without_persisting_text_or_analysis(controller):
    app = controller
    app.config.set_feature("prompt_target", "invalid")
    app.config.set_feature("active_collection", "Other")
    app.show_prompt_window("private draft")
    w = app._prompt_window
    assert set(w.targets) == set(TARGETS) and len(w.targets) == 6
    assert w.targets["generic"].isChecked() and w.bundle.isChecked()
    assert not w.explain.isEnabled() and not app.config.config_file.exists()
    w.targets["hermes"].click()
    w.modes[PromptMode.IMPROVE].click()
    assert w.modes[PromptMode.IMPROVE].isChecked()
    w.modes[PromptMode.OPEN].click()
    w.modes[PromptMode.SHORTEN].click()
    w.modes[PromptMode.IMPROVE].click()
    w.bundle.click()
    w.deepen.click()
    w.explain.click()
    assert w.explain.isChecked()
    saved = main.Config(config_dir=app.config.config_dir).features
    assert saved["prompt_target"] == "hermes"
    assert saved["prompt_modes"] == ["shorten", "open"]
    assert saved["prompt_deepen"] is True and saved["prompt_bundle_checks"] is False
    assert saved["active_collection"] == "Other"
    assert "prompt_explain" not in saved
    assert "private draft" not in app.config.config_file.read_text()
    w.deepen.click()
    assert not w.explain.isChecked() and not w.explain.isEnabled()


@pytest.mark.parametrize("language", ["de", "en"])
def test_one_model_call_and_only_explicit_edited_copy(controller, language):
    app = controller
    set_language(language)
    app.show_prompt_window()
    w = app._prompt_window
    clipboard = QApplication.clipboard()
    clipboard.setText("Task </dictation>")
    w.input.paste()
    w.targets["codex"].click()
    w.modes[PromptMode.OPEN].click()
    w.deepen.click()
    w.explain.click()
    options = PromptOptions(
        target="codex", language=language, custom_terms=("Blitztext",),
        modes=frozenset({PromptMode.IMPROVE, PromptMode.OPEN}), deepen=True, explain=True,
    )
    calls = []

    def respond(**kwargs):
        calls.append((get_ident(), kwargs))
        message = Mock(content=f"Four answers\n{RESULT_SEPARATOR}\nTask for agent")
        return Mock(choices=[Mock(message=message)])

    app.llm_service.client.chat.completions.create.side_effect = respond
    w.generate.click()
    assert w.progress.isVisible() and w.cancel.isEnabled()
    assert app.state == "IDLE" and w.input.isReadOnly()
    _finish(w)
    assert len(calls) == 1
    thread, request = calls[0]
    assert thread != get_ident()
    assert request["model"] == "test/model"
    assert request["messages"] == [
        {"role": "system", "content": build_system_prompt(options)},
        {"role": "user", "content": build_user_message("Task </dictation>", options)},
    ]
    assert w.analysis.isVisible() and w.analysis.isReadOnly()
    assert w.analysis.toPlainText() == "Four answers"
    assert w.prompt_text == "Task for agent" and not w.output.isReadOnly()
    assert clipboard.text() == "Task </dictation>"
    w.output.setPlainText("Edited\nPrompt")
    QTest.keyClick(w.copy, Qt.Key.Key_Space)
    assert clipboard.text() == "Edited\nPrompt"
    assert not app.paste_service.mock_calls


@pytest.mark.parametrize("answer", [None, "", "Answers only", f"Answers\n{RESULT_SEPARATOR}\n"])
def test_errors_never_copy_analysis_or_lose_the_draft(controller, answer):
    app = controller
    app.show_prompt_window("Draft")
    w = app._prompt_window
    w.deepen.click()
    w.explain.click()
    QApplication.clipboard().setText("untouched")
    app.llm_service.rewrite_raw = Mock(return_value=answer)
    if answer is None:
        app.llm_service.rewrite_raw.side_effect = ConnectionError("private provider details")
    w.generate.click()
    _finish(w)
    expected = "prompt.request_error" if answer is None else "prompt.incomplete"
    assert w.message.text() == t(expected)
    assert not w.copy.isEnabled() and not w.prompt_text
    assert w.input.toPlainText() == "Draft" and w.generate.isEnabled()
    assert QApplication.clipboard().text() == "untouched"


@pytest.mark.parametrize("close", [False, True])
def test_cancel_rejects_already_queued_result_even_after_retry(controller, close):
    app = controller
    app.show_prompt_window("Draft")
    w = app._prompt_window
    app.llm_service.rewrite_raw = Mock(side_effect=["Late", "Latest"])
    w.generate.click()
    # Finish the worker but deliberately leave the GUI delivery queued.
    _join(w)
    if close:
        w.close()
        app.show_prompt_window()
    else:
        w.cancel.click()
    assert w.message.text() == t("prompt.cancelled")
    assert w.input.toPlainText() == "Draft" and w.generate.isEnabled()
    w.generate.click()
    _finish(w)
    assert w.prompt_text == "Latest" and not w.analysis.isVisible()


def test_cancel_twice_then_third_generation_arrives_without_hanging(controller):
    app = controller
    app.show_prompt_window("Draft")
    w = app._prompt_window
    release = Event()
    calls = []

    def fake_call(system, user):
        calls.append(len(calls))
        if len(calls) <= 2:
            release.wait(10)  # abandoned requests that outlive the cancel
            return "Abandoned"
        return "Third"

    app.llm_service.rewrite_raw = fake_call
    for _ in range(2):
        w.generate.click()
        w.cancel.click()
    w.generate.click()
    w._threads[-1].join(3)
    QApplication.processEvents()
    assert w.prompt_text == "Third" and w.generate.isVisible()
    # The abandoned workers must not stop the app from exiting.
    assert all(thread.daemon for thread in w._threads)
    release.set()
    _join(w)
    QApplication.processEvents()
    assert w.prompt_text == "Third"


def test_regenerate_asks_before_discarding_edited_prompt(controller, monkeypatch):
    app = controller
    app.show_prompt_window("Draft")
    w = app._prompt_window
    app.llm_service.rewrite_raw = Mock(side_effect=["First", "Second", "Third"])
    w.generate.click()
    _finish(w)
    assert w.prompt_text == "First"
    ask = Mock(return_value=True)
    monkeypatch.setattr(w, "_confirm_replace", ask)
    w.generate.click()  # untouched prompt: no question
    _finish(w)
    ask.assert_not_called()
    assert w.prompt_text == "Second"
    w.output.setPlainText("My edit")
    ask.return_value = False
    w.generate.click()
    ask.assert_called_once()
    assert w.prompt_text == "My edit" and w.generate.isVisible()
    assert app.llm_service.rewrite_raw.call_count == 2
    ask.return_value = True
    w.generate.click()
    _finish(w)
    assert w.prompt_text == "Third"
    w.output.undo()
    assert w.prompt_text == "My edit"


def test_prompt_shortcut_is_application_wide(controller):
    from PyQt6.QtGui import QShortcut
    window = controller._ensure_main_window()
    shortcuts = [s for s in window.findChildren(QShortcut) if s.key().toString() == "Ctrl+P"]
    assert shortcuts and shortcuts[0].context() == Qt.ShortcutContext.ApplicationShortcut


def test_prompt_recording_stays_local_and_private_even_when_closed(controller, monkeypatch):
    app = controller
    app.config.backend = "openai-cloud"
    app.config.autopaste = True
    monkeypatch.setattr(app, "_compose_voice_routing_enabled", lambda: True)
    app.show_prompt_window("Existing draft")
    w = app._prompt_window
    w.record.click()
    assert app.state == "RECORDING" and app.current_workflow == WorkflowType.LOCAL
    assert not w.generate.isEnabled()
    w.close()
    assert app.state == "TRANSCRIBING"
    app.jobs.pop().run()
    assert main.transcribe.call_args.kwargs["backend"] == "faster-whisper"
    assert main.transcribe.call_args.kwargs["api_key"] == ""
    assert app.state == "IDLE" and not app.paste_service.mock_calls
    app.llm_service.client.chat.completions.create.assert_not_called()
    app.show_prompt_window()
    assert w.input.toPlainText() == "Existing draft\nOriginal"
    assert w.generate.isEnabled()


def test_latest_dictation_is_raw_without_cache_and_never_steals_hotkeys(controller):
    app = controller
    app.llm_service.rewrite = Mock(return_value="Rewritten")
    app.gui_toggle_recording(WorkflowType.TEXT_IMPROVER)
    app.gui_toggle_recording(WorkflowType.TEXT_IMPROVER)
    app.jobs.pop().run()
    app.show_prompt_window()
    w = app._prompt_window
    assert w.input.toPlainText() == "Original"
    w.input.setPlainText("In progress")
    main.transcribe.return_value = "Next"
    app._on_workflow_triggered(WorkflowType.LOCAL)
    assert not w.record.isEnabled()
    app.gui_toggle_recording(WorkflowType.LOCAL)
    app.jobs.pop().run()
    app.paste_service.paste.assert_called_with("Next")
    assert w.input.toPlainText() == "In progress"
    w.last.click()
    assert w.input.toPlainText() == "Next"
    w.input.undo()
    assert w.input.toPlainText() == "In progress"


def test_no_speech_and_save_failure_keep_input(controller, monkeypatch):
    app = controller
    app.show_prompt_window("Draft")
    w = app._prompt_window
    monkeypatch.setattr(app.config, "save", Mock(side_effect=ConfigError("disk full")))
    w.bundle.click()
    assert w.message.text() == t("prompt.save_error")
    main.transcribe.return_value = ""
    w.record.click()
    w.record.click()
    app.jobs.pop().run()
    assert w.message.text() == t("notify.no_speech.message")
    assert w.input.toPlainText() == "Draft" and w.record.isEnabled()
