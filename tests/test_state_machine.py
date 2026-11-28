"""Tests für State-Reset und Hotkey-Event-Handling (Bug v0.2.20).

Deckt die eigentliche Root Cause des "Icon bleibt orange / zweiter Toggle tot"
Bugs ab: ein blockierender Paste-Subprocess ohne Timeout liess den
Transkriptions-Worker nie zurueckkehren, sodass der App-State dauerhaft auf
TRANSCRIBING/LLM_REWRITING haengen blieb.

GUI-Tests (echte BlitztextApp-Statemaschine) laufen nur mit WHISPER_GUI_TESTS=1,
da sie QApplication + Tray-Icon (Display) benoetigen.
"""
import logging
import os
import subprocess
import sys
import types
from contextlib import nullcontext
from unittest.mock import MagicMock, patch

import pytest

from app.paste_service import PasteService, PasteServiceError
from app.hotkey_service import HotkeyWorker
from app.workflows import WorkflowType


# ---------------------------------------------------------------------------
# Phase 1: Paste-Subprocess-Timeouts (eigentliche Root Cause)
# ---------------------------------------------------------------------------

class TestPasteTimeouts:
    def test_paste_ydotool_timeout_does_not_hang(self):
        """ydotool-Timeout darf NICHT propagieren -- der Worker muss
        zurueckkehren, damit der State auf IDLE faellt. Clipboard ist gesetzt."""
        svc = PasteService(autopaste=True)
        # Pin the Wayland clipboard path so the test does not depend on the
        # session (DISPLAY without WAYLAND_DISPLAY would select xclip).
        with patch("app.paste_service.shutil.which", return_value="/usr/bin/tool"), \
             patch("app.paste_service._has_wayland_clipboard", return_value=True), \
             patch("app.paste_service.time.sleep"), \
             patch("app.paste_service.subprocess.run") as run_mock:
            def side_effect(cmd, *args, **kwargs):
                if cmd[0] == "wl-copy":
                    return subprocess.CompletedProcess(cmd, 0, b"", b"")
                raise subprocess.TimeoutExpired(cmd, kwargs.get("timeout", 5))
            run_mock.side_effect = side_effect
            # Darf nicht werfen und nicht haengen
            svc.paste("hallo welt")

    def test_paste_wl_copy_timeout_raises_pasteerror(self):
        """wl-copy-Timeout wird als PasteServiceError signalisiert -> Worker
        emittiert 'error' -> State faellt auf IDLE."""
        svc = PasteService(autopaste=True)
        with patch("app.paste_service.shutil.which", return_value="/usr/bin/wl-copy"), \
             patch("app.paste_service.subprocess.run",
                   side_effect=subprocess.TimeoutExpired(["wl-copy"], 5)):
            with pytest.raises(PasteServiceError):
                svc.paste("hallo welt")

    def test_paste_passes_timeout_to_subprocess(self):
        svc = PasteService(autopaste=False)
        with patch("app.paste_service.shutil.which", return_value="/usr/bin/wl-copy"), \
             patch("app.paste_service.subprocess.run",
                   return_value=subprocess.CompletedProcess(["wl-copy"], 0, b"", b"")) as run_mock:
            svc.paste("text")
        assert run_mock.call_args.kwargs.get("timeout") is not None

    def test_paste_uses_configured_key_delay_for_ydotool(self):
        svc = PasteService(autopaste=True, key_delay_ms=135)
        with patch("app.paste_service.shutil.which", return_value="/usr/bin/tool"), \
             patch("app.paste_service._detect_active_window_class", return_value="firefox"), \
             patch.object(PasteService, "_cleanup_copyq"), \
             patch("app.paste_service.time.sleep"), \
             patch("app.paste_service.subprocess.run") as run_mock:
            def side_effect(cmd, *args, **kwargs):
                if cmd[0] == "wl-copy":
                    return subprocess.CompletedProcess(cmd, 0, b"", b"")
                return subprocess.CompletedProcess(cmd, 0, b"", b"")
            run_mock.side_effect = side_effect
            svc.paste("hallo welt")

        ydotool_calls = [
            call for call in run_mock.call_args_list
            if call.args[0][:3] == ["ydotool", "key", "--key-delay"]
        ]
        assert len(ydotool_calls) == 1
        ydotool_call = ydotool_calls[0]
        assert ydotool_call.args[0][:4] == ["ydotool", "key", "--key-delay", "135"]

    def test_paste_missing_ydotoold_does_not_raise(self, caplog):
        svc = PasteService(autopaste=True)
        caplog.set_level(logging.WARNING, logger="blitztext.paste_service")
        with patch("app.paste_service.shutil.which", return_value="/usr/bin/tool"), \
             patch("app.paste_service.time.sleep"), \
             patch("app.paste_service.subprocess.run") as run_mock:
            def side_effect(cmd, *args, **kwargs):
                if cmd[0] == "wl-copy":
                    return subprocess.CompletedProcess(cmd, 0, b"", b"")
                return subprocess.CompletedProcess(
                    cmd,
                    1,
                    b"",
                    b"failed to connect to /run/user/1000/.ydotool_socket: No such file or directory",
                )
            run_mock.side_effect = side_effect

            svc.paste("hallo welt")

        assert "ydotoold nicht verfügbar" in caplog.text

    def test_force_autopaste_override_enables_ydotool(self):
        """force_autopaste=True überschreibt autopaste=False: Clipboard + ydotool."""
        svc = PasteService(autopaste=False)
        with patch("app.paste_service.shutil.which", return_value="/usr/bin/tool"), \
             patch("app.paste_service._detect_active_window_class", return_value="firefox"), \
             patch.object(PasteService, "_cleanup_copyq"), \
             patch.object(PasteService, "_read_clipboard", return_value="alter text"), \
             patch("app.paste_service.time.sleep"), \
             patch("app.paste_service.subprocess.run") as run_mock:
            def side_effect(cmd, *args, **kwargs):
                return subprocess.CompletedProcess(cmd, 0, b"", b"")
            run_mock.side_effect = side_effect
            svc.paste("hallo welt", force_autopaste=True)
        cmd_names = [call.args[0][0] for call in run_mock.call_args_list]
        assert any(name in ("wl-copy", "xclip") for name in cmd_names)
        ydotool_calls = [
            call for call in run_mock.call_args_list
            if call.args[0][:3] == ["ydotool", "key", "--key-delay"]
        ]
        assert len(ydotool_calls) == 1

    def test_autopaste_false_without_override_skips_ydotool(self):
        """autopaste=False ohne force_autopaste: nur Clipboard-Write, kein ydotool."""
        svc = PasteService(autopaste=False)
        with patch("app.paste_service.shutil.which", return_value="/usr/bin/tool"), \
             patch.object(PasteService, "_cleanup_copyq"), \
             patch("app.paste_service.subprocess.run") as run_mock:
            run_mock.return_value = subprocess.CompletedProcess([], 0, b"", b"")
            svc.paste("hallo welt")
        assert run_mock.call_count == 1
        cmd_names = [call.args[0][0] for call in run_mock.call_args_list]
        assert "ydotool" not in cmd_names


class TestComposeVoiceRoutingWorker:
    def test_unrouted_transcription_keeps_standard_autopaste(self, tmp_path):
        from app.blitztext_linux import _TranscribeWorker

        wav_path = tmp_path / "recording.wav"
        wav_path.write_bytes(b"fake audio")
        paste_service = MagicMock()
        worker = _TranscribeWorker(
            wav_file=wav_path,
            model="base",
            language="de",
            backend="openai-whisper",
            workflow=WorkflowType.TRANSCRIPTION,
            llm_service=MagicMock(),
            autopaste=True,
            paste_service=paste_service,
        )

        with patch("app.blitztext_linux.transcribe", return_value="Standardtext"):
            worker.run()

        paste_service.paste.assert_called_once_with("Standardtext")
        paste_service.clipboard_only.assert_not_called()

    def test_routed_transcription_skips_clipboard_and_autopaste(self, tmp_path):
        from app.blitztext_linux import _TranscribeWorker

        wav_path = tmp_path / "recording.wav"
        wav_path.write_bytes(b"fake audio")
        paste_service = MagicMock()
        results = []
        worker = _TranscribeWorker(
            wav_file=wav_path,
            model="base",
            language="de",
            backend="openai-whisper",
            workflow=WorkflowType.TRANSCRIPTION,
            llm_service=MagicMock(),
            autopaste=True,
            paste_service=paste_service,
            route_to_compose=True,
        )
        worker.signals.result.connect(results.append)

        with patch("app.blitztext_linux.transcribe", return_value="Gesprochener Text"):
            worker.run()

        assert results == ["Gesprochener Text"]
        paste_service.paste.assert_not_called()
        paste_service.clipboard_only.assert_not_called()

    def test_routed_recording_uses_raw_transcript_instead_of_rewrite(self, tmp_path):
        from app.blitztext_linux import _TranscribeWorker

        wav_path = tmp_path / "recording.wav"
        wav_path.write_bytes(b"fake audio")
        llm_service = MagicMock()
        llm_service.rewrite.return_value = "Umgeschriebener Text"
        results = []
        worker = _TranscribeWorker(
            wav_file=wav_path,
            model="base",
            language="de",
            backend="openai-whisper",
            workflow=WorkflowType.TEXT_IMPROVER,
            llm_service=llm_service,
            autopaste=True,
            paste_service=MagicMock(),
            route_to_compose=True,
        )
        worker.signals.result.connect(results.append)

        with patch("app.blitztext_linux.transcribe", return_value="Rohes Transkript"):
            worker.run()

        assert results == ["Rohes Transkript"]
        llm_service.rewrite.assert_not_called()


class TestTranscribeWorkerNoSpeech:
    def test_empty_transcript_emits_no_speech_not_error(self, tmp_path):
        from app.blitztext_linux import _TranscribeWorker

        wav_path = tmp_path / "recording.wav"
        wav_path.write_bytes(b"fake audio")
        worker = _TranscribeWorker(
            wav_file=wav_path,
            model="base",
            language="de",
            backend="openai-whisper",
            workflow=WorkflowType.TRANSCRIPTION,
            llm_service=MagicMock(),
            autopaste=False,
            paste_service=MagicMock(),
        )
        no_speech = []
        results = []
        errors = []
        worker.signals.no_speech.connect(lambda: no_speech.append(True))
        worker.signals.result.connect(results.append)
        worker.signals.error.connect(errors.append)

        with patch("app.blitztext_linux.transcribe", return_value="   "):
            worker.run()

        assert no_speech == [True]
        assert results == []
        assert errors == []
        worker.paste_service.paste.assert_not_called()
        worker.paste_service.clipboard_only.assert_not_called()
        assert not wav_path.exists()


# ---------------------------------------------------------------------------
# Hilfen: minimales Fake-evdev fuer den HotkeyWorker-Event-Loop
# ---------------------------------------------------------------------------

_KEYCODES = {
    "EV_KEY": 1,
    "KEY_LEFTALT": 56, "KEY_RIGHTALT": 100,
    "KEY_LEFTCTRL": 29, "KEY_RIGHTCTRL": 97,
    "KEY_LEFTMETA": 125, "KEY_RIGHTMETA": 126,
    "KEY_LEFTSHIFT": 42, "KEY_RIGHTSHIFT": 54,
    "KEY_H": 35, "KEY_T": 20, "KEY_D": 32, "KEY_E": 18,
}


def _make_fake_ecodes():
    ec = types.SimpleNamespace(**_KEYCODES)
    # _FakeDevice.capabilities() uses ecodes.KEY.
    ec.KEY = {code: name for name, code in _KEYCODES.items() if name != "EV_KEY"}
    return ec


class _FakeEvent:
    def __init__(self, code, value, etype):
        self.type = etype
        self.code = code
        self.value = value


class _FakeDevice:
    def __init__(self, worker, batch, ec):
        self.fd = 4242
        self.path = "/dev/input/event-fake"
        self._worker = worker
        self._batch = batch
        self._ec = ec
        self._read_done = False

    def capabilities(self):
        return {self._ec.EV_KEY: list(self._ec.KEY.keys())}

    def read(self):
        # Nach dem ersten Batch den Loop beenden
        self._worker._running = False
        if self._read_done:
            return []
        self._read_done = True
        return list(self._batch)

    def close(self):
        pass


def _run_worker_with_events(
    events,
    transcription_key="KEY_LEFTALT",
    hotkey_mode="toggle",
    monotonic_values=None,
):
    """Run one fake evdev batch and capture all emitted worker signals."""
    ec = _make_fake_ecodes()
    worker = HotkeyWorker(hotkey_mode=hotkey_mode, transcription_key=transcription_key)

    triggered = []
    stopped = []
    discarded = []
    worker.workflow_triggered.connect(lambda wf: triggered.append(wf))
    worker.recording_stop.connect(lambda: stopped.append(True))
    worker.recording_discard.connect(lambda: discarded.append(True))

    fake_dev_holder = {}

    def fake_input_device(path):
        dev = _FakeDevice(worker, [], ec)
        fake_dev_holder["dev"] = dev
        return dev

    fake_evdev = types.ModuleType("evdev")
    fake_evdev.ecodes = ec
    fake_evdev.list_devices = lambda: ["/dev/input/event-fake"]
    fake_evdev.InputDevice = fake_input_device

    batch = [_FakeEvent(code, value, ec.EV_KEY) for (code, value) in events]

    def fake_select(rlist, wlist, xlist, timeout):
        # Batch jetzt in das aktive Device legen
        dev = fake_dev_holder.get("dev")
        if dev is not None:
            dev._batch = batch
        return (list(rlist), [], [])

    if monotonic_values is not None:
        monotonic_iter = iter(monotonic_values)
        last_monotonic = monotonic_values[-1]

        def fake_monotonic():
            nonlocal last_monotonic
            last_monotonic = next(monotonic_iter, last_monotonic)
            return last_monotonic

        monotonic_patch = patch("app.hotkey_service.time.monotonic", side_effect=fake_monotonic)
    else:
        monotonic_patch = nullcontext()
    with patch.dict(sys.modules, {"evdev": fake_evdev}), \
         patch("select.select", side_effect=fake_select), monotonic_patch:
        worker.run()

    if hotkey_mode == "toggle":
        return triggered
    return triggered, stopped, discarded


# ---------------------------------------------------------------------------
# Phase 3: evdev value-Handling (KEY_LEFTALT)
# ---------------------------------------------------------------------------

class TestHoldWorkerEvents:
    def test_lost_device_during_hold_closes_it_and_stops_recording(self):
        ec = _make_fake_ecodes()
        worker = HotkeyWorker(hotkey_mode="hold", transcription_key="KEY_LEFTALT")
        triggered, stopped, discarded = [], [], []
        worker.workflow_triggered.connect(lambda wf: triggered.append(wf))
        worker.recording_stop.connect(lambda: stopped.append(True))
        worker.recording_discard.connect(lambda: discarded.append(True))

        class _VanishingDevice(_FakeDevice):
            closed = 0

            def read(self):
                if not self._read_done:
                    self._read_done = True
                    return [_FakeEvent(_KEYCODES["KEY_LEFTALT"], 1, self._ec.EV_KEY)]
                self._worker._running = False
                raise OSError(19, "No such device")

            def close(self):
                _VanishingDevice.closed += 1

        devices = []

        def fake_input_device(_path):
            dev = _VanishingDevice(worker, [], ec)
            devices.append(dev)
            return dev

        fake_evdev = types.ModuleType("evdev")
        fake_evdev.ecodes = ec
        fake_evdev.list_devices = lambda: ["/dev/input/event-fake"]
        fake_evdev.InputDevice = fake_input_device

        with patch.dict(sys.modules, {"evdev": fake_evdev}), \
             patch("select.select", side_effect=lambda r, w, x, t: (list(r), [], [])), \
             patch("app.hotkey_service._discover_keyboards", side_effect=[[fake_input_device("x")], []]), \
             patch("app.hotkey_service.time.monotonic", side_effect=[10.0, 10.0, 10.0, 11.0, 11.0]):
            worker.run()

        assert triggered == [WorkflowType.TRANSCRIPTION]
        assert stopped == [True]
        assert discarded == []
        assert _VanishingDevice.closed == 1

    def test_short_hold_emits_discard_not_stop(self):
        result = _run_worker_with_events(
            [(_KEYCODES["KEY_LEFTALT"], 1), (_KEYCODES["KEY_LEFTALT"], 0)],
            hotkey_mode="hold",
            monotonic_values=[10.0, 10.0, 10.0, 10.149],
        )
        triggered, stopped, discarded = result
        assert triggered == [WorkflowType.TRANSCRIPTION]
        assert stopped == []
        assert discarded == [True]

    def test_short_hold_allows_immediate_corrective_hold(self):
        result = _run_worker_with_events(
            [
                (_KEYCODES["KEY_LEFTALT"], 1),
                (_KEYCODES["KEY_LEFTALT"], 0),
                (_KEYCODES["KEY_LEFTALT"], 1),
            ],
            hotkey_mode="hold",
            monotonic_values=[10.0, 10.0, 10.0, 10.149, 10.200],
        )
        triggered, stopped, discarded = result
        assert triggered == [WorkflowType.TRANSCRIPTION, WorkflowType.TRANSCRIPTION]
        assert stopped == []
        assert discarded == [True]

    def test_hold_at_threshold_emits_stop_not_discard(self):
        result = _run_worker_with_events(
            [(_KEYCODES["KEY_LEFTALT"], 1), (_KEYCODES["KEY_LEFTALT"], 0)],
            hotkey_mode="hold",
            monotonic_values=[10.0, 10.0, 10.0, 10.150],
        )
        triggered, stopped, discarded = result
        assert triggered == [WorkflowType.TRANSCRIPTION]
        assert stopped == [True]
        assert discarded == []


class TestLeftAltEvents:
    def test_worker_debug_logs_exclude_raw_key_events_and_still_trigger_hotkeys(self, caplog):
        """Debug diagnostics must not expose arbitrary key events."""
        caplog.set_level(logging.DEBUG, logger="blitztext.hotkey")

        triggered = _run_worker_with_events([
            (_KEYCODES["KEY_E"], 1),
            (_KEYCODES["KEY_LEFTALT"], 1),
        ])

        log_messages = [record.getMessage() for record in caplog.records]
        assert triggered == [WorkflowType.TRANSCRIPTION]
        assert all("KEY_E" not in message for message in log_messages)
        assert all("code=18" not in message for message in log_messages)
        assert all("evdev key event" not in message for message in log_messages)

    def test_leftalt_keydown_triggers_toggle(self):
        """value=1 (key-down) loest die Transkription aus."""
        triggered = _run_worker_with_events([(_KEYCODES["KEY_LEFTALT"], 1)])
        assert triggered == [WorkflowType.TRANSCRIPTION]

    def test_leftalt_repeat_events_ignored(self):
        """value=2 (auto-repeat) darf KEINEN Toggle ausloesen."""
        triggered = _run_worker_with_events([(_KEYCODES["KEY_LEFTALT"], 2)])
        assert triggered == []

    def test_leftalt_keyup_does_not_trigger_in_toggle(self):
        """value=0 (key-up) loest im Toggle-Modus nichts aus."""
        triggered = _run_worker_with_events([(_KEYCODES["KEY_LEFTALT"], 0)])
        assert triggered == []


# ---------------------------------------------------------------------------
# Phase 2/3: BlitztextApp-Statemaschine (GUI-gated)
# ---------------------------------------------------------------------------

_GUI = os.environ.get("WHISPER_GUI_TESTS") == "1"
gui_only = pytest.mark.skipif(not _GUI, reason="benötigt WHISPER_GUI_TESTS=1 (Display)")


@pytest.fixture
def gui_app():
    from PyQt6.QtWidgets import QApplication
    from app.blitztext_linux import BlitztextApp
    qapp = QApplication.instance() or QApplication([])
    app = BlitztextApp(qapp)
    app.stop_hotkey_worker()  # kein echter evdev-Thread im Test
    try:
        yield app
    finally:
        app.stop_hotkey_worker()
        for window in (
            app._compose_window,
            app._main_window,
            app._history_panel,
            app._tts_window,
        ):
            if window is not None:
                window.hide()
        app.tray_icon.hide()
        app.menu.close()
        # Qt-Ereignisse verarbeiten, solange alle Python-Referenzen gültig sind.
        qapp.processEvents()


@gui_only
class TestStateMachine:
    def test_worker_error_sanitizes_log_tray_and_desktop_notification(self, gui_app, caplog):
        hostile_error = (
            "  request\x00 failed\tBearer DUMMY_BEARER_TOKEN_123456\n"
            "sk-DUMMYKEY1234567890\rapi_key=DUMMY_API_KEY_123456\x1f"
            "https://alice:dummy-password@example.invalid/v1  "
        )
        expected_message = (
            "request failed Bearer [REDACTED] [REDACTED] api_key=[REDACTED] "
            "https://[REDACTED]@example.invalid/v1"
        )
        caplog.set_level(logging.DEBUG, logger="blitztext.main")

        with patch.object(gui_app, "show_tray_error") as tray_error, \
             patch("app.blitztext_linux.notify_service.notify") as notify:
            gui_app._on_worker_error(hostile_error)

        error_messages = [
            record.getMessage() for record in caplog.records if record.levelno == logging.ERROR
        ]
        assert error_messages == [f"Worker error: {expected_message}"]
        assert all(hostile_error not in record.getMessage() for record in caplog.records)
        assert tray_error.call_args.args[1] == expected_message
        assert notify.call_args.args[1] == expected_message

    def test_worker_error_limits_the_complete_error_log_record(self, gui_app, caplog):
        hostile_error = "x" * 300
        expected_message = "x" * 225 + "…"
        caplog.set_level(logging.DEBUG, logger="blitztext.main")

        with patch.object(gui_app, "show_tray_error") as tray_error, \
             patch("app.blitztext_linux.notify_service.notify") as notify:
            gui_app._on_worker_error(hostile_error)

        error_messages = [
            record.getMessage() for record in caplog.records if record.levelno == logging.ERROR
        ]
        assert error_messages == [f"Worker error: {expected_message}"]
        assert len(error_messages[0]) <= 240
        assert tray_error.call_args.args[1] == expected_message
        assert notify.call_args.args[1] == expected_message

    def test_state_returns_to_idle_after_result(self, gui_app):
        gui_app.state = "LLM_REWRITING"
        gui_app.current_workflow = WorkflowType.TEXT_IMPROVER
        gui_app._on_worker_result("fertiger text")
        assert gui_app.state == "IDLE"
        assert gui_app.current_workflow is None

    def test_no_speech_result_is_neutral_and_clears_tray_error(self, gui_app):
        gui_app.state = "TRANSCRIBING"
        gui_app.current_workflow = WorkflowType.TRANSCRIPTION
        gui_app._tray_error_message = "alter Fehler"

        gui_app._on_no_speech()

        assert gui_app.state == "IDLE"
        assert gui_app.current_workflow is None
        assert gui_app._tray_error_message is None

    def test_state_returns_to_idle_after_error(self, gui_app):
        gui_app.state = "TRANSCRIBING"
        gui_app.current_workflow = WorkflowType.TRANSCRIPTION
        gui_app._on_worker_error("boom")
        assert gui_app.state == "IDLE"
        assert gui_app.current_workflow is None

    def test_successful_retry_clears_prior_recorder_stop_error(self, gui_app, tmp_path):
        from app.audio_recorder import AudioRecorderError

        wav_path = tmp_path / "retry.wav"
        pool = MagicMock()
        gui_app.state = "RECORDING"
        gui_app.current_workflow = WorkflowType.TRANSCRIPTION
        with patch.object(
            gui_app, "show_tray_error",
            side_effect=lambda _title, message: setattr(gui_app, "_tray_error_message", message),
        ), patch.object(gui_app.audio_recorder, "is_recording", return_value=True), \
             patch.object(gui_app.audio_recorder, "stop", side_effect=[
                 AudioRecorderError("transient stop failure"), wav_path,
             ]), patch("app.blitztext_linux.QThreadPool.globalInstance", return_value=pool):
            gui_app._stop_recording_and_process()
            assert gui_app._tray_error_message is not None

            gui_app._stop_recording_and_process()

        assert gui_app._tray_error_message is None
        assert gui_app.state == "TRANSCRIBING"
        pool.start.assert_called_once()

    def test_orange_clears_after_result(self, gui_app):
        """Nach result darf der State nicht mehr auf einem Orange-Zustand stehen."""
        gui_app.state = "TRANSCRIBING"
        gui_app._on_worker_result("text")
        assert gui_app.state not in ("TRANSCRIBING", "LLM_REWRITING")
        assert gui_app._tray_error_message is None

    def test_second_toggle_possible_after_result(self, gui_app):
        """Nach einem vollstaendigen Zyklus muss ein neuer Toggle eine
        Aufnahme starten (State == IDLE -> RECORDING)."""
        gui_app.state = "LLM_REWRITING"
        gui_app._on_worker_result("text")
        assert gui_app.state == "IDLE"
        with patch.object(gui_app.audio_recorder, "start") as start_mock:
            gui_app._on_workflow_triggered(WorkflowType.TRANSCRIPTION)
            start_mock.assert_called_once()
        assert gui_app.state == "RECORDING"

    def test_empty_transcript_is_neutral_and_next_hotkey_starts_without_window(self, gui_app, tmp_path):
        wav_path = tmp_path / "empty.wav"
        wav_path.write_bytes(b"fake audio")
        pool = MagicMock()

        gui_app.config.hotkey_mode = "toggle"
        assert gui_app._main_window is None
        with patch.object(gui_app.audio_recorder, "start") as start_mock, \
             patch.object(gui_app.audio_recorder, "stop", return_value=wav_path), \
             patch("app.blitztext_linux.QThreadPool.globalInstance", return_value=pool):
            gui_app._on_workflow_triggered(WorkflowType.TRANSCRIPTION)
            assert gui_app.state == "RECORDING"
            assert gui_app.tray_icon.icon().cacheKey() == gui_app._tray_icons["RECORDING"].cacheKey()

            gui_app._on_workflow_triggered(WorkflowType.TRANSCRIPTION)
            worker = pool.start.call_args.args[0]
            with patch("app.blitztext_linux.transcribe", return_value=""):
                worker.run()

            assert gui_app.state == "IDLE"
            assert gui_app.current_workflow is None
            assert gui_app._tray_error_message is None
            assert gui_app.tray_icon.icon().cacheKey() == gui_app._tray_icons["IDLE"].cacheKey()
            assert gui_app._main_window is None

            gui_app.update_tray_state()
            assert gui_app.tray_icon.icon().cacheKey() == gui_app._tray_icons["IDLE"].cacheKey()

            gui_app._on_workflow_triggered(WorkflowType.TRANSCRIPTION)

        assert start_mock.call_count == 2
        assert gui_app.state == "RECORDING"
        assert gui_app._tray_error_message is None
        assert gui_app.tray_icon.icon().cacheKey() == gui_app._tray_icons["RECORDING"].cacheKey()

    def test_routed_worker_result_reaches_compose_draft(self, gui_app):
        window = gui_app._ensure_compose_window()
        window.show()
        window.chkVoiceRouting.setChecked(True)

        gui_app._on_worker_result("Gesprochener Text", route_to_compose=True)

        assert window.txtInput.toPlainText() == "Gesprochener Text"
        assert gui_app.state == "IDLE"

    def test_new_recording_uses_current_compose_routing_state(self, gui_app):
        window = gui_app._ensure_compose_window()
        window.show()
        window.chkVoiceRouting.setChecked(True)

        with patch.object(gui_app.audio_recorder, "start"):
            gui_app._start_recording(WorkflowType.TRANSCRIPTION)

        assert gui_app._recording_routes_to_compose is True

        window.close()
        with patch.object(gui_app.audio_recorder, "discard"):
            gui_app.gui_discard()
        with patch.object(gui_app.audio_recorder, "start"):
            gui_app._start_recording(WorkflowType.TRANSCRIPTION)

        assert gui_app._recording_routes_to_compose is False

    def test_closing_compose_before_stop_cancels_captured_voice_routing(self, gui_app):
        from pathlib import Path

        window = gui_app._ensure_compose_window()
        window.show()
        window.chkVoiceRouting.setChecked(True)
        pool = MagicMock()

        with patch.object(gui_app.audio_recorder, "start"), \
             patch.object(gui_app.audio_recorder, "stop", return_value=Path("/tmp/voice.wav")), \
             patch("app.blitztext_linux.QThreadPool.globalInstance", return_value=pool):
            gui_app._start_recording(WorkflowType.TRANSCRIPTION)
            window.close()
            gui_app._stop_recording_and_process()

        worker = pool.start.call_args.args[0]
        assert worker.route_to_compose is False

    def test_routed_result_falls_back_to_paste_when_compose_closed_after_stop(self, gui_app):
        window = gui_app._ensure_compose_window()
        window.show()
        window.close()

        with patch.object(gui_app.paste_service, "paste") as paste:
            gui_app._on_worker_result("Gerouteter Text", route_to_compose=True)

        paste.assert_called_once_with("Gerouteter Text")
        assert window.txtInput.toPlainText() == ""

    def test_stop_wires_routed_worker_result_into_compose(self, gui_app):
        from pathlib import Path

        window = gui_app._ensure_compose_window()
        window.show()
        window.chkVoiceRouting.setChecked(True)
        pool = MagicMock()

        with patch.object(gui_app.audio_recorder, "start"), \
             patch.object(gui_app.audio_recorder, "stop", return_value=Path("/tmp/voice.wav")), \
             patch("app.blitztext_linux.QThreadPool.globalInstance", return_value=pool):
            gui_app._start_recording(WorkflowType.TRANSCRIPTION)
            gui_app._stop_recording_and_process()

        worker = pool.start.call_args.args[0]
        assert worker.route_to_compose is True

        worker.signals.result.emit("Gerouteter Text")

        assert window.txtInput.toPlainText() == "Gerouteter Text"


@gui_only
class TestMainWindowControl:
    def test_editor_is_created_only_after_user_opens_it(self, gui_app):
        win = gui_app._ensure_main_window()

        assert gui_app._compose_window is None

        win._btn_edit_text.click()

        assert gui_app._compose_window is not None
        assert gui_app._compose_window.isVisible() is True

    def test_panel_close_button_hides_window_and_keeps_tray_running(self, gui_app):
        from PyQt6.QtCore import Qt

        gui_app.app.setQuitOnLastWindowClosed(False)
        win = gui_app._ensure_main_window()
        win.show()
        win._btn_options.click()
        gui_app.app.processEvents()

        assert win.windowFlags() & Qt.WindowType.FramelessWindowHint
        assert gui_app.tray_icon.isVisible() is True

        win._btn_close.click()
        gui_app.app.processEvents()

        assert win.isVisible() is False
        assert win._options_popup.isVisible() is False
        assert gui_app.tray_icon.isVisible() is True
        assert gui_app.app.quitOnLastWindowClosed() is False

        gui_app.show_main_window()
        gui_app.app.processEvents()
        assert win.isVisible() is True

    def test_show_main_window_restores_minimized_panel(self, gui_app):
        win = gui_app._ensure_main_window()
        win.show()
        win.showMinimized()
        gui_app.app.processEvents()
        assert win.isMinimized() is True

        gui_app.show_main_window()
        gui_app.app.processEvents()

        assert win.isMinimized() is False
        assert win.isVisible() is True

    def test_gui_toggle_starts_and_stops(self, gui_app):
        """Maus-Klick startet im IDLE eine Aufnahme und stoppt sie im RECORDING,
        unabhaengig vom Hotkey-Modus."""
        with patch.object(gui_app.audio_recorder, "start") as start_mock:
            gui_app.gui_toggle_recording(WorkflowType.TRANSCRIPTION)
            start_mock.assert_called_once()
        assert gui_app.state == "RECORDING"

        from pathlib import Path
        with patch.object(gui_app.audio_recorder, "stop", return_value=Path("/tmp/x.wav")):
            gui_app.gui_toggle_recording(WorkflowType.TRANSCRIPTION)
        assert gui_app.state == "TRANSCRIBING"

    def test_gui_toggle_ignored_while_busy(self, gui_app):
        gui_app.state = "TRANSCRIBING"
        with patch.object(gui_app.audio_recorder, "start") as start_mock:
            gui_app.gui_toggle_recording(WorkflowType.TRANSCRIPTION)
            start_mock.assert_not_called()
        assert gui_app.state == "TRANSCRIBING"

    def test_gui_discard_returns_to_idle(self, gui_app):
        with patch.object(gui_app.audio_recorder, "start"):
            gui_app.gui_toggle_recording(WorkflowType.TRANSCRIPTION)
        assert gui_app.state == "RECORDING"
        with patch.object(gui_app.audio_recorder, "discard") as discard_mock:
            gui_app.gui_discard()
            discard_mock.assert_called_once()
        assert gui_app.state == "IDLE"

    def test_main_window_reflects_state(self, gui_app):
        win = gui_app._ensure_main_window()
        gui_app._set_state("RECORDING", "test")
        assert win._btn_toggle.text() == "Stopp"
        gui_app._set_state("IDLE", "test")
        assert win._btn_toggle.text() == "Start"

    def test_main_window_text_edit_opens_existing_compose_window(self, gui_app):
        win = gui_app._ensure_main_window()
        existing = gui_app._ensure_compose_window()
        existing.set_input_text("Bestehender Entwurf")
        existing.hide()

        win._btn_edit_text.click()

        assert gui_app._compose_window is existing
        assert existing.isVisible() is True
        assert existing.txtInput.toPlainText() == "Bestehender Entwurf"

    def test_tray_and_main_window_reuse_same_compose_state(self, gui_app):
        win = gui_app._ensure_main_window()

        win._btn_edit_text.click()
        compose = gui_app._compose_window
        compose.set_input_text("Gemeinsamer Zustand")
        compose.hide()
        gui_app.action_compose.trigger()

        assert gui_app._compose_window is compose
        assert compose.isVisible() is True
        assert compose.txtInput.toPlainText() == "Gemeinsamer Zustand"

    def test_text_edit_action_is_keyboard_reachable(self, gui_app):
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QKeySequence
        from PyQt6.QtTest import QTest

        win = gui_app._ensure_main_window()
        win.show()
        gui_app.app.processEvents()

        assert win._btn_edit_text.focusPolicy() == Qt.FocusPolicy.StrongFocus
        assert win._btn_edit_text.shortcut() == QKeySequence("Ctrl+E")

        win._btn_edit_text.setFocus()
        assert win._btn_edit_text.hasFocus() is True
        QTest.keyClick(win._btn_edit_text, Qt.Key.Key_Space)
        gui_app.app.processEvents()
        assert gui_app._compose_window is not None
        assert gui_app._compose_window.isVisible() is True

    def test_text_edit_trigger_and_toolbar_fit_neumorphic_widget(self, gui_app):
        from app.i18n import t

        win = gui_app._ensure_main_window()
        win.show()
        gui_app.app.processEvents()

        panel = win._main_panel
        button_rect = win._btn_edit_text.geometry()
        # The window follows its content instead of a fixed oversized client area.
        assert win.size() == win.layout().sizeHint()
        assert not hasattr(win, "_toolbar")
        assert win._btn_edit_text.parentWidget() is panel
        assert panel.contentsRect().contains(button_rect)
        assert win._btn_toggle.geometry().bottom() < button_rect.top()
        assert panel.geometry().right() <= win.contentsRect().right()
        assert win._btn_edit_text.accessibleName() == t("mainwindow.button.edit_text")

    def test_history_reset_timers_are_owned_by_their_widgets(self, gui_app):
        from PyQt6.QtCore import QCoreApplication, QEvent
        from PyQt6.QtTest import QTest
        from app.history_panel import HistoryEntry, HistoryEntryWidget, HistoryPanel

        entry_widget = HistoryEntryWidget(HistoryEntry("Testtext"))
        entry_widget.highlight()

        assert entry_widget._highlight_reset_timer.parent() is entry_widget
        assert entry_widget._highlight_reset_timer.isSingleShot() is True
        assert entry_widget._highlight_reset_timer.isActive() is True
        assert entry_widget._copy_reset_timer.parent() is entry_widget

        panel = HistoryPanel()
        assert panel._scroll_reset_timer.parent() is panel
        assert panel._clear_disarm_timer.parent() is panel
        assert panel._merge_reset_timer.parent() is panel

        # Kurze echte Timeouts wuerden bei kontextlosen singleShot-Lambdas nach
        # der C++-Zerstoerung einen Prozess-Abort ausloesen.
        entry_widget._copy_reset_timer.start(1)
        entry_widget._highlight_reset_timer.start(1)
        panel._scroll_reset_timer.start(1)
        panel._clear_disarm_timer.start(1)
        panel._merge_reset_timer.start(1)
        entry_widget.deleteLater()
        panel.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        QTest.qWait(20)

    def test_dictation_mode_syncs_window_and_tray(self, gui_app):
        win = gui_app._ensure_main_window()
        gui_app.set_dictation_mode(True)
        assert gui_app._dictation_mode is True
        assert gui_app.action_dictation.isChecked() is True
        assert win._btn_dictation.isChecked() is True
        gui_app.set_dictation_mode(False)
        assert win._btn_dictation.isChecked() is False
