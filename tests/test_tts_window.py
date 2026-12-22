"""TtsWindow: shared audio cache for read aloud and export, player UI, helpers."""
from __future__ import annotations

import threading
import time
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QKeyEvent

from app import tts_window
from app.config import Config
from app.i18n import t
from app.tts_cache import TtsAudioCache
from app.tts_player import SegmentPlayer


# ---------------------------------------------------------------------------
# Helpers without a window
# ---------------------------------------------------------------------------

class TestTtsHelpers:
    def test_is_piper_available_false_when_missing(self):
        with patch("app.tts_window._find_piper", return_value=None):
            assert tts_window.is_piper_available() is False

    def test_list_voices_empty_when_no_dir(self):
        with patch.object(tts_window, "VOICES_DIR", Path("/nonexistent/piper-voices")):
            assert tts_window.list_voices() == []

    def test_openai_speed_mapping_inverts_tts_scale(self):
        assert tts_window._tts_speed_to_openai_speed(0.5) == 2.0
        assert tts_window._tts_speed_to_openai_speed(1.0) == 1.0
        assert tts_window._tts_speed_to_openai_speed(2.0) == 0.5

    def test_openai_cloud_service_streams_wav_with_mapped_speed(self, tmp_path, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
        cfg = Config.load(tmp_path / "config.json")
        cfg.tts_provider = "openai"
        cfg.tts_openai_model = "gpt-4o-mini-tts"
        cfg.tts_openai_voice = "marin"
        cfg.tts_speed = 0.5

        response = MagicMock()
        output_path = tmp_path / "cloud-tts.wav"

        def _write_file(path):
            Path(path).write_bytes(b"RIFF\x00WAVE")

        response.stream_to_file.side_effect = _write_file
        client = MagicMock()
        client.audio.speech.create.return_value = response

        service = tts_window.CloudTtsService(cfg, client=client)
        result = service.synthesize("Hallo Welt", output_path=str(output_path))

        assert result == str(output_path)
        client.audio.speech.create.assert_called_once_with(
            model="gpt-4o-mini-tts",
            voice="marin",
            input="Hallo Welt",
            response_format="wav",
            speed=2.0,
            timeout=tts_window.OPENAI_TTS_TIMEOUT,
        )
        assert output_path.read_bytes().startswith(b"RIFF")

    def test_openai_cloud_service_raises_without_key(self, tmp_path, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        cfg = Config.load(tmp_path / "config.json")
        cfg.tts_provider = "openai"
        service = tts_window.CloudTtsService(cfg)
        assert service.client is None
        assert service.is_available() is False
        with pytest.raises(tts_window.CloudTtsServiceError, match="OpenAI API-Key nicht gesetzt") as exc_info:
            service.synthesize("Hallo Welt", output_path=str(tmp_path / "x.wav"))
        assert "OPENAI_API_KEY" in str(exc_info.value)
        assert "openai fehlt" not in str(exc_info.value)

    def test_openai_cloud_service_raises_without_openai_package(self, tmp_path, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
        cfg = Config.load(tmp_path / "config.json")
        cfg.tts_provider = "openai"

        with patch.dict("sys.modules", {"openai": None}):
            service = tts_window.CloudTtsService(cfg)

        assert service.client is None
        assert service.is_available() is False
        with pytest.raises(tts_window.CloudTtsServiceError, match="Python-Paket openai fehlt") as exc_info:
            service.synthesize("Hallo Welt", output_path=str(tmp_path / "x.wav"))
        assert "sk-test" not in str(exc_info.value)
        assert "API-Key nicht gesetzt" not in str(exc_info.value)

    def test_openai_cloud_service_propagates_timeout_error(self, tmp_path, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
        cfg = Config.load(tmp_path / "config.json")
        cfg.tts_provider = "openai"
        client = MagicMock()
        client.audio.speech.create.side_effect = TimeoutError("request timed out")
        service = tts_window.CloudTtsService(cfg, client=client)
        with pytest.raises(TimeoutError):
            service.synthesize("Hallo Welt", output_path=str(tmp_path / "x.wav"))

    def test_build_ffmpeg_export_command_prefers_opus_for_ogg(self):
        program, args = tts_window._build_ffmpeg_export_command("/tmp/in.wav", "/tmp/out.ogg", ffmpeg_path="/usr/bin/ffmpeg")
        assert program == "/usr/bin/ffmpeg"
        assert args == [
            "-y",
            "-i", "/tmp/in.wav",
            "-vn",
            "-c:a", "libopus",
            "-b:a", "32k",
            "/tmp/out.ogg",
        ]

    def test_build_ffmpeg_export_command_supports_opus_extension(self):
        program, args = tts_window._build_ffmpeg_export_command("/tmp/in.wav", "/tmp/out.opus", ffmpeg_path="/usr/bin/ffmpeg")
        assert program == "/usr/bin/ffmpeg"
        assert args == [
            "-y",
            "-i", "/tmp/in.wav",
            "-vn",
            "-c:a", "libopus",
            "-b:a", "32k",
            "/tmp/out.opus",
        ]

    def test_build_ffmpeg_export_command_uses_mp3_codec_for_mp3(self):
        program, args = tts_window._build_ffmpeg_export_command("/tmp/in.wav", "/tmp/out.mp3", ffmpeg_path="/usr/bin/ffmpeg")
        assert program == "/usr/bin/ffmpeg"
        assert args == [
            "-y",
            "-i", "/tmp/in.wav",
            "-vn",
            "-c:a", "libmp3lame",
            "-q:a", "4",
            "/tmp/out.mp3",
        ]

    def test_make_tts_wav_path_returns_unique_paths_without_creating_files(self, tmp_path):
        with patch.object(tts_window, "TTS_RUNTIME_DIR", str(tmp_path)):
            first = Path(tts_window._make_tts_wav_path())
            second = Path(tts_window._make_tts_wav_path())

        assert first != second
        assert first.parent.parent == tmp_path
        assert second.parent.parent == tmp_path
        assert first.parent.name.startswith("blitztext-tts-")
        assert second.parent.name.startswith("blitztext-tts-")
        assert (first.parent.stat().st_mode & 0o777) == 0o700
        assert (second.parent.stat().st_mode & 0o777) == 0o700
        assert first.parent != second.parent
        assert first.suffix == ".wav"
        assert second.suffix == ".wav"
        assert first.name == "speech.wav"
        assert second.name == "speech.wav"
        assert not first.exists()
        assert not second.exists()

    def test_normalize_export_path_uses_filter_when_suffix_missing(self):
        assert tts_window._normalize_export_path("/tmp/audio", "Opus (*.opus)") == "/tmp/audio.opus"
        assert tts_window._normalize_export_path("/tmp/audio", "MP3 (*.mp3)") == "/tmp/audio.mp3"
        assert tts_window._normalize_export_path("/tmp/audio", "Audio (*.ogg *.opus *.mp3)") == "/tmp/audio.ogg"
        assert tts_window._normalize_export_path("/tmp/audio.ogg", "MP3 (*.mp3)") == "/tmp/audio.ogg"

    def test_scrub_secret_removes_api_key(self):
        msg = tts_window._scrub_secret("Fehler mit sk-secret123 im Text", "sk-secret123")
        assert "sk-secret123" not in msg
        assert "***" in msg

    def test_scrub_secret_noop_without_secret(self):
        assert tts_window._scrub_secret("kein key", "") == "kein key"

    def test_consent_defaults_false_and_persists(self, tmp_path):
        path = tmp_path / "config.json"
        cfg = Config.load(path)
        assert cfg.tts_openai_consent is False
        cfg.tts_openai_consent = True
        cfg.save()
        assert Config.load(path).tts_openai_consent is True

    def test_normalize_export_path_supports_wav(self):
        assert tts_window._normalize_export_path("/tmp/audio", "WAV (*.wav)") == "/tmp/audio.wav"

    def test_format_ms(self):
        assert tts_window._format_ms(0) == "0:00"
        assert tts_window._format_ms(75_400) == "1:15"
        assert tts_window._format_ms(3_725_000) == "1:02:05"

    def test_utf16_offset_counts_surrogate_pairs(self):
        assert tts_window._utf16_offset("a😀b", 2) == 3


class TestCloudTtsConsentGate:
    def _fake_window(self, tmp_path):
        return SimpleNamespace(_config=Config.load(tmp_path / "config.json"))

    def test_consent_already_granted_skips_dialog(self, tmp_path):
        fake = self._fake_window(tmp_path)
        fake._config.tts_openai_consent = True
        with patch.object(tts_window, "QMessageBox") as box:
            result = tts_window.TtsWindow._ensure_openai_consent(fake)
        assert result is True
        box.question.assert_not_called()

    def test_consent_granted_when_user_accepts(self, tmp_path):
        fake = self._fake_window(tmp_path)
        assert fake._config.tts_openai_consent is False
        with patch.object(tts_window, "QMessageBox") as box:
            box.question.return_value = box.StandardButton.Yes
            result = tts_window.TtsWindow._ensure_openai_consent(fake)
        assert result is True
        assert fake._config.tts_openai_consent is True

    def test_consent_declined_when_user_rejects(self, tmp_path):
        fake = self._fake_window(tmp_path)
        with patch.object(tts_window, "QMessageBox") as box:
            box.question.return_value = box.StandardButton.No
            result = tts_window.TtsWindow._ensure_openai_consent(fake)
        assert result is False
        assert fake._config.tts_openai_consent is False

    def test_revert_provider_to_piper_persists(self, tmp_path):
        cfg = Config.load(tmp_path / "config.json")
        cfg.tts_provider = "openai"
        combo = MagicMock()
        fake = SimpleNamespace(_config=cfg, _provider_combo=combo)
        tts_window.TtsWindow._revert_provider_to_piper(fake)
        assert cfg.tts_provider == "piper"
        combo.setCurrentIndex.assert_called_once_with(0)


# ---------------------------------------------------------------------------
# Window scenarios with a fake Piper and a fake audio player
# ---------------------------------------------------------------------------

@pytest.fixture
def qapp():
    from PyQt6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def wait_until(qapp, predicate, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    qapp.processEvents()
    return predicate()


class FakePiper:
    """Counts syntheses; writes a short real WAV for every call."""

    def __init__(self, delay: float = 0.0) -> None:
        self.texts: list[str] = []
        self.delay = delay
        self.fail_next = 0
        self._lock = threading.Lock()

    def __call__(self, piper_path, model_path, speed, text, output_path, cancelled):
        with self._lock:
            self.texts.append(text)
            fail = self.fail_next > 0
            if fail:
                self.fail_next -= 1
        if self.delay:
            time.sleep(self.delay)
        if fail:
            raise RuntimeError("piper crashed")
        with wave.open(output_path, "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(8000)
            writer.writeframes(b"\x00\x00" * (8000 * (1 + len(text) % 3) // 4))


@pytest.fixture
def env(qapp, tmp_path, monkeypatch):
    voice = tmp_path / "de_DE-test.onnx"
    voice.write_bytes(b"model")
    cfg = Config.load(tmp_path / "config.json")
    cfg.tts_provider = "piper"
    monkeypatch.setattr(cfg, "save", lambda: None)
    monkeypatch.setattr(tts_window, "TTS_RUNTIME_DIR", str(tmp_path))
    monkeypatch.setattr(tts_window, "_find_piper", lambda: "/fake/piper")
    monkeypatch.setattr(tts_window, "list_voices", lambda: [(voice.name, str(voice))])
    piper = FakePiper()
    monkeypatch.setattr(tts_window, "synthesize_piper", piper)
    played: list[str] = []

    def fake_playback(path):
        played.append(path)
        return "sleep", ["5"]

    monkeypatch.setattr(tts_window, "_playback_command", fake_playback)
    cache = TtsAudioCache(tmp_path / "cache")
    windows = []

    def make_window():
        window = tts_window.TtsWindow(cfg, cache=cache)
        windows.append(window)
        return window

    yield SimpleNamespace(cfg=cfg, cache=cache, piper=piper, played=played, make=make_window, tmp=tmp_path)
    for window in windows:
        window.close()
    qapp.processEvents()


TEXT = "Erster Absatz.\n\nZweiter Absatz mit mehr Text.\n\nDritter Absatz."


def export(window, path: Path, fmt: str = "wav"):
    with patch.object(tts_window.QFileDialog, "getSaveFileName", return_value=(str(path), "")):
        window._on_export_format(fmt)


def test_read_aloud_then_export_does_not_synthesize_again(env, qapp):
    window = env.make()
    window.set_text(TEXT)

    window._on_speak_clicked()
    assert wait_until(qapp, lambda: window._player.all_ready() and not window._synth_running())
    assert len(env.piper.texts) == 3
    assert window._player.state() == SegmentPlayer.PLAYING
    window._on_stop_clicked()

    target = env.tmp / "out.wav"
    export(window, target)
    assert wait_until(qapp, lambda: target.exists())

    assert len(env.piper.texts) == 3, "export must reuse the read-aloud audio"
    assert env.cache.stats.created == 3
    total = sum(tts_window.wav_duration_ms(p) for p in window._player.paths())
    assert tts_window.wav_duration_ms(target) == total
    assert window._status_label.text() == t("tts.status.export_done")


def test_export_first_then_read_aloud_plays_from_cache(env, qapp):
    window = env.make()
    window.set_text(TEXT)
    target = env.tmp / "first.wav"
    export(window, target)
    assert wait_until(qapp, lambda: target.exists() and not window._synth_running())
    # The thread reference is cleared by the queued finished signal, not by isRunning().
    assert wait_until(qapp, lambda: window._synth_thread is None)
    assert len(env.piper.texts) == 3

    window._clear_status()
    assert window._status_label.text() == t("tts.status.cached_all")
    window._on_speak_clicked()
    assert window._player.state() == SegmentPlayer.PLAYING
    assert window._synth_thread is None
    assert len(env.piper.texts) == 3


def test_replay_and_reopened_window_use_the_cache(env, qapp):
    window = env.make()
    window.set_text("Nur ein Absatz.")
    window._on_speak_clicked()
    assert wait_until(qapp, lambda: window._player.state() == SegmentPlayer.PLAYING)
    window._on_stop_clicked()
    window._on_speak_clicked()  # play again
    assert window._player.state() == SegmentPlayer.PLAYING
    window.close()

    second = env.make()
    second.set_text("Nur ein Absatz.")
    assert second._status_label.text() == t("tts.status.cached_all")
    second._on_speak_clicked()
    assert second._player.state() == SegmentPlayer.PLAYING
    assert env.piper.texts == ["Nur ein Absatz."]


def test_editing_one_paragraph_resynthesizes_only_that_paragraph(env, qapp):
    window = env.make()
    window.set_text(TEXT)
    export(window, env.tmp / "a.wav")
    assert wait_until(qapp, lambda: (env.tmp / "a.wav").exists() and not window._synth_running())

    window.set_text(TEXT.replace("Zweiter Absatz", "Geänderter zweiter Absatz"))
    assert window._cached_count() == 2
    export(window, env.tmp / "b.wav")
    assert wait_until(qapp, lambda: (env.tmp / "b.wav").exists() and not window._synth_running())
    assert len(env.piper.texts) == 4
    assert env.piper.texts[-1].startswith("Geänderter zweiter Absatz")


def test_voice_settings_are_part_of_the_cache_key(env, qapp):
    window = env.make()
    window.set_text("Tempo-Test.")
    export(window, env.tmp / "a.wav")
    assert wait_until(qapp, lambda: (env.tmp / "a.wav").exists() and not window._synth_running())
    assert window._cached_count() == 1

    window._speed_combo.setCurrentIndex(window._speed_combo.findData(1.25))
    assert window._cached_count() == 0
    window._speed_combo.setCurrentIndex(window._speed_combo.findData(1.0))
    assert window._cached_count() == 1


def test_export_during_generation_joins_the_running_synthesis(env, qapp):
    env.piper.delay = 0.1
    window = env.make()
    window.set_text(TEXT)
    window._on_speak_clicked()
    assert window._synth_running()
    target = env.tmp / "parallel.wav"
    export(window, target)
    assert wait_until(qapp, lambda: target.exists())
    assert wait_until(qapp, lambda: not window._synth_running())
    assert len(env.piper.texts) == 3


def test_failed_synthesis_offers_retry(env, qapp):
    env.piper.fail_next = 1
    window = env.make()
    window.set_text("Fehlerfall.")
    window._on_speak_clicked()
    assert wait_until(qapp, lambda: window._error_message is not None and not window._synth_running())
    assert window._status_label.property("status") == "error"
    assert "piper crashed" in window._status_label.text()
    assert not window._btn_retry.isHidden()
    assert window._player.state() == SegmentPlayer.STOPPED

    window._on_retry_clicked()
    assert wait_until(qapp, lambda: window._player.state() == SegmentPlayer.PLAYING)
    assert window._btn_retry.isHidden()
    assert len(env.piper.texts) == 2


def test_controls_are_locked_during_playback(env, qapp):
    window = env.make()
    window.set_text("Sperre.")
    window._on_speak_clicked()
    assert wait_until(qapp, lambda: window._player.state() == SegmentPlayer.PLAYING)
    assert window._text_edit.isReadOnly()
    assert not window._speed_combo.isEnabled()
    assert window._btn_speak.text() == t("tts.button.pause")
    window._on_speak_clicked()
    assert window._player.state() == SegmentPlayer.PAUSED
    assert window._btn_speak.text() == t("tts.button.resume")
    window._on_stop_clicked()
    assert not window._text_edit.isReadOnly()
    assert window._btn_speak.text() == t("tts.button.speak")


def test_current_paragraph_is_highlighted(env, qapp):
    window = env.make()
    text = "Emoji 😀 zuerst.\n\nZweiter Absatz."
    window.set_text(text)
    window._on_player_segment_changed(1)
    selections = window._text_edit.extraSelections()
    assert len(selections) == 1
    assert selections[0].cursor.selectedText() == "Zweiter Absatz."
    window._on_player_segment_changed(-1)
    assert window._text_edit.extraSelections() == []


def test_space_and_arrow_keys_reach_the_player(env, qapp):
    window = env.make()
    with patch.object(window, "_on_speak_clicked") as speak:
        window.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier))
    speak.assert_called_once_with()
    sequences = {shortcut.key().toString() for shortcut in window._shortcuts}
    assert {"Ctrl+Space", "Alt+Left", "Alt+Right", "Ctrl+E"} <= sequences


def test_layout_adapts_to_narrow_windows(env, qapp):
    window = env.make()
    window.resize(900, 600)
    window.show()
    qapp.processEvents()
    assert window._transport_row.indexOf(window._tools_box) >= 0
    window.resize(420, 640)
    qapp.processEvents()
    assert window._tools_row.indexOf(window._tools_box) >= 0
    assert window._settings_grid.getItemPosition(window._settings_grid.indexOf(window._voice_combo))[:2] == (1, 1)


def test_controls_are_accessible(env, qapp):
    window = env.make()
    controls = [
        window._text_edit, window._provider_combo, window._voice_combo, window._model_edit,
        window._btn_back, window._btn_speak, window._btn_forward, window._btn_stop,
        window._slider, window._speed_combo, window._btn_export, window._btn_close,
    ]
    assert all(control.accessibleName() for control in controls)
    assert window._btn_speak.objectName() == "primaryAction"
    assert not any(button.autoDefault() for button in (window._btn_speak, window._btn_export, window._btn_close))
    assert window._model_edit.isHidden()  # only shown for OpenAI


def test_export_menu_disables_ffmpeg_formats_without_ffmpeg(env, qapp):
    window = env.make()
    with patch.object(tts_window, "_find_ffmpeg", return_value=None):
        window._refresh_export_menu()
    assert not window._export_actions["mp3"].isEnabled()
    assert window._export_actions["wav"].isEnabled()


def test_detach_keeps_hanging_thread_referenced(env, qapp):
    window = env.make()
    worker = MagicMock()
    thread = MagicMock()
    thread.wait.return_value = False
    window._synth_worker, window._synth_thread = worker, thread
    window._detach_synth_thread()
    assert thread in window._detached_threads
    worker.request_cancel.assert_called_once_with()
    thread.deleteLater.assert_not_called()
    assert window._synth_thread is None
    window._on_detached_thread_finished(thread)
    assert thread not in window._detached_threads
    window._detached_threads.clear()


def test_playlist_audio_is_not_evicted_while_the_window_uses_it(env, qapp):
    env.cache.max_bytes = 1  # every new segment would evict the previous one
    window = env.make()
    window.set_text(TEXT)
    target = env.tmp / "big.wav"
    export(window, target)
    assert wait_until(qapp, lambda: target.exists() and not window._synth_running())
    assert all(Path(p).is_file() for p in window._player.paths())
    assert len(env.piper.texts) == 3

    window.close()  # unpinned: the limit applies again
    env.cache.prune()
    assert not any(env.cache.contains(key) for key in window._keys)


def test_vanished_cache_file_is_generated_again_for_export(env, qapp):
    window = env.make()
    window.set_text(TEXT)
    export(window, env.tmp / "a.wav")
    assert wait_until(qapp, lambda: (env.tmp / "a.wav").exists() and not window._synth_running())
    Path(window._player.paths()[1]).unlink()  # e.g. removed by a cleanup tool

    target = env.tmp / "b.wav"
    export(window, target)
    assert wait_until(qapp, lambda: target.exists() and not window._synth_running())
    assert len(env.piper.texts) == 4
    assert env.piper.texts[-1] == "Zweiter Absatz mit mehr Text."


def test_stop_does_not_block_when_synthesis_cancels_promptly(env, qapp, monkeypatch):
    def cancellable_piper(piper_path, model_path, speed, text, output_path, cancelled):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if cancelled():
                raise tts_window.SynthesisCancelled()
            time.sleep(0.01)
        raise AssertionError("synthesis was not cancelled")

    monkeypatch.setattr(tts_window, "synthesize_piper", cancellable_piper)
    window = env.make()
    window.set_text("Abbrechen.")
    window._on_speak_clicked()
    assert wait_until(qapp, window._synth_running)

    started = time.monotonic()
    window._on_stop_clicked()
    elapsed = time.monotonic() - started

    assert elapsed < tts_window.DETACH_WAIT_MS / 1000 * 0.8
    assert window._detached_threads == []


def test_detach_requests_quit_before_waiting(env, qapp):
    window = env.make()
    thread = MagicMock()
    thread.wait.return_value = True
    window._synth_worker, window._synth_thread = MagicMock(), thread
    window._detach_synth_thread()
    names = [call[0] for call in thread.method_calls]
    assert names.index("quit") < names.index("wait")


def test_settings_start_collapsed_and_text_keeps_space(env, qapp):
    window = env.make()
    window.show()
    qapp.processEvents()
    assert window._settings_frame.isHidden()
    assert window._text_edit.minimumHeight() >= 140
    assert window._text_edit.height() > window._settings_toggle.height() * 4
    window._settings_toggle.click()
    assert not window._settings_frame.isHidden()
    window._settings_toggle.click()
    assert window._settings_frame.isHidden()


def test_word_count_follows_the_text(env, qapp):
    window = env.make()
    window.set_text("eins zwei drei")
    assert window._word_count_label.text() == t("tts.word_count").format(words=3)


def _generate(window, qapp, target):
    export(window, target)
    assert wait_until(qapp, lambda: target.exists() and not window._synth_running())


def test_two_windows_share_audio_and_protect_it_until_both_are_closed(env, qapp):
    env.cache.max_bytes = 1
    first = env.make()
    first.set_text(TEXT)
    _generate(first, qapp, env.tmp / "a.wav")
    second = env.make()
    second.set_text(TEXT)
    assert second._cached_count() == 3
    keys = list(first._keys)

    first.close()
    env.cache.prune()
    assert all(env.cache.contains(key) for key in keys), "second window still shows this audio"
    assert len(env.piper.texts) == 3

    second.close()
    env.cache.prune()
    assert not any(env.cache.contains(key) for key in keys)


def test_reject_releases_pinned_audio_like_close(env, qapp):
    env.cache.max_bytes = 1
    window = env.make()
    window.set_text(TEXT)
    _generate(window, qapp, env.tmp / "a.wav")
    keys = list(window._keys)
    window.reject()  # Esc / close button
    env.cache.prune()
    assert not any(env.cache.contains(key) for key in keys)


def test_editing_the_text_releases_audio_of_the_old_plan(env, qapp):
    env.cache.max_bytes = 1
    window = env.make()
    window.set_text("Alter Text.")
    _generate(window, qapp, env.tmp / "a.wav")
    old_keys = list(window._keys)
    window.set_text("Neuer Text.")
    env.cache.prune()
    assert not any(env.cache.contains(key) for key in old_keys)


def test_playback_after_eviction_synthesizes_only_the_missing_paragraph(env, qapp):
    window = env.make()
    window.set_text(TEXT)
    _generate(window, qapp, env.tmp / "a.wav")
    window.close()
    env.cache.path_for(window._keys[1]).unlink()
    calls = len(env.piper.texts)

    reopened = env.make()
    reopened.set_text(TEXT)
    assert reopened._cached_count() == 2
    reopened._on_speak_clicked()
    assert wait_until(qapp, lambda: reopened._synth_running() or reopened._player.all_ready())
    assert wait_until(qapp, lambda: not reopened._synth_running())
    # Starting playback fills only the evicted paragraph, nothing else.
    assert len(env.piper.texts) == calls + 1
    assert env.piper.texts[-1] == "Zweiter Absatz mit mehr Text."


class TestPiperSetupButton:
    def test_button_visible_only_when_piper_or_voice_missing(self, qapp, tmp_path):
        config = Config()
        config.tts_provider = "piper"
        with patch("app.tts_window._find_piper", return_value=None), \
                patch.object(tts_window, "VOICES_DIR", tmp_path):
            window = tts_window.TtsWindow(config)
            window._set_idle_status()
            assert window._btn_setup.isHidden() is False
            window.close()
        voice = tmp_path / "v.onnx"
        voice.write_bytes(b"x")
        (tmp_path / "v.onnx.json").write_text("{}")
        with patch("app.tts_window._find_piper", return_value="/usr/bin/piper"), \
                patch.object(tts_window, "VOICES_DIR", tmp_path):
            window = tts_window.TtsWindow(config)
            window._set_idle_status()
            assert window._btn_setup.isHidden() is True
            window.close()

    def test_declined_confirmation_starts_nothing(self, qapp, tmp_path):
        from PyQt6.QtWidgets import QMessageBox

        with patch("app.tts_window._find_piper", return_value=None), \
                patch.object(tts_window, "VOICES_DIR", tmp_path), \
                patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No), \
                patch("app.tts_installer.install_all") as install:
            cfg = Config()
            cfg.tts_provider = "piper"
            window = tts_window.TtsWindow(cfg)
            window._on_setup_clicked()
            assert window._setup_thread is None
            install.assert_not_called()
            window.close()


def test_list_voices_requires_model_and_config(tmp_path, monkeypatch):
    import app.tts_window as tw

    (tmp_path / "half.onnx").write_bytes(b"x")
    (tmp_path / "full.onnx").write_bytes(b"x")
    (tmp_path / "full.onnx.json").write_text("{}")
    monkeypatch.setattr(tw, "VOICES_DIR", tmp_path)
    assert [name for name, _ in tw.list_voices()] == ["full.onnx"]
