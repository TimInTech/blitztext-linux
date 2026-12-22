"""Vorlese-Fenster (Text-to-Speech) mit lokalem Piper und optionalem OpenAI Cloud-TTS.

Read aloud and export share one generation path (``app.tts_cache``): every
paragraph is synthesized at most once per voice/speed/model and reused for
replay, seeking and export.
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
import wave
from uuid import uuid4
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from PyQt6.QtCore import QObject, QProcess, QThread, QTimer, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import (
    QCloseEvent,
    QColor,
    QKeyEvent,
    QKeySequence,
    QResizeEvent,
    QShortcut,
    QTextCharFormat,
    QTextCursor,
)
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.i18n import t
from app import theme
from app.tts_cache import (
    Segment,
    SynthesisCancelled,
    TtsAudioCache,
    TtsParams,
    concat_wavs,
    piper_engine_id,
    runtime_dir,
    segment_key,
    shared_cache,
    split_segments,
    wav_duration_ms,
)
from app.tts_player import SegmentPlayer, playback_command
from app import tts_installer

log = logging.getLogger(__name__)

PIPER_VENV_PATH = str(Path(__file__).resolve().parents[1] / ".venv" / "bin" / "piper")
VOICES_DIR = Path.home() / ".local" / "share" / "piper-voices"
TTS_RUNTIME_DIR = runtime_dir()
OPENAI_TTS_MODEL_DEFAULT = "gpt-4o-mini-tts"
OPENAI_TTS_VOICE_DEFAULT = "marin"
OPENAI_TTS_VOICES = [
    "alloy",
    "ash",
    "ballad",
    "coral",
    "echo",
    "fable",
    "nova",
    "onyx",
    "sage",
    "shimmer",
    "verse",
    "marin",
    "cedar",
]
OPENAI_TTS_TIMEOUT = 30.0


def _piper_install_hint() -> str:
    return t("tts.error.piper_not_found")


def _openai_tts_install_hint() -> str:
    return t("tts.error.openai_not_available")


def _find_ffmpeg() -> Optional[str]:
    return shutil.which("ffmpeg")


def _openai_tts_consent_text() -> str:
    return t("tts.consent.message")


def _scrub_secret(text: str, secret: str) -> str:
    """Entfernt einen API-Key aus Fehlertexten, damit er nie in der UI/Logs erscheint."""
    if secret and text:
        return text.replace(secret, "***")
    return text


def _set_status(label: QLabel, text: str, role: Optional[str] = None) -> None:
    """Set status copy and its shared semantic theme role together."""
    label.setText(text)
    theme.set_status_role(label, role)


def _find_piper() -> Optional[str]:
    if os.path.isfile(PIPER_VENV_PATH) and os.access(PIPER_VENV_PATH, os.X_OK):
        return PIPER_VENV_PATH
    return shutil.which("piper")


def is_piper_available() -> bool:
    return _find_piper() is not None


def list_voices() -> list[tuple[str, str]]:
    """Gibt eine Liste (Label, voller .onnx-Pfad) aus VOICES_DIR zurueck."""
    voices: list[tuple[str, str]] = []
    if not VOICES_DIR.is_dir():
        return voices
    for f in sorted(VOICES_DIR.glob("*.onnx")):
        # Playback needs the model and its configuration; a half download must not count.
        if not f.with_name(f.name + ".json").is_file():
            continue
        voices.append((f.name, str(f)))
    return voices


def list_openai_voices() -> list[str]:
    return list(OPENAI_TTS_VOICES)


def _tts_speed_to_openai_speed(speed: float) -> float:
    speed = max(0.5, min(2.0, float(speed)))
    return round(1.0 / speed, 3)


def _playback_command(wav_path: str) -> tuple[str, list[str]]:
    return playback_command(wav_path)


def _build_ffmpeg_export_command(input_wav: str, output_path: str, ffmpeg_path: Optional[str] = None) -> tuple[str, list[str]]:
    program = ffmpeg_path or _find_ffmpeg() or "ffmpeg"
    suffix = Path(output_path).suffix.lower()
    if suffix in {".ogg", ".opus"}:
        args = [
            "-y",
            "-i", input_wav,
            "-vn",
            "-c:a", "libopus",
            "-b:a", "32k",
            output_path,
        ]
    elif suffix == ".mp3":
        args = [
            "-y",
            "-i", input_wav,
            "-vn",
            "-c:a", "libmp3lame",
            "-q:a", "4",
            output_path,
        ]
    else:
        raise ValueError(f"unsupported export format: {suffix or '(none)'}")
    return program, args


def _safe_unlink(path: Optional[str]) -> None:
    if not path:
        return
    try:
        Path(path).unlink(missing_ok=True)
    except OSError:
        pass


def _save_config_safely(config) -> None:
    """Persist the config; write errors are deliberately ignored."""
    try:
        config.save()
    except Exception:
        pass


def _make_tts_runtime_job_dir() -> Path:
    return Path(tempfile.mkdtemp(prefix=f"blitztext-tts-{uuid4().hex}-", dir=TTS_RUNTIME_DIR))


def _make_tts_wav_path() -> str:
    job_dir = _make_tts_runtime_job_dir()
    return str(job_dir / "speech.wav")


def _make_export_temp_path(output_path: str) -> str:
    target = Path(output_path)
    fd, temp_path = tempfile.mkstemp(
        prefix=f".{target.stem}.blitztext-",
        suffix=target.suffix,
        dir=str(target.parent),
    )
    os.close(fd)
    return temp_path


def _normalize_export_path(selected_path: str, selected_filter: str) -> str:
    path = Path(selected_path)
    if path.suffix:
        return str(path)

    normalized_filter = selected_filter.lower()
    if "wav" in normalized_filter and "ogg" not in normalized_filter:
        return str(path.with_suffix(".wav"))
    if "mp3" in normalized_filter and "ogg" not in normalized_filter and "opus" not in normalized_filter:
        return str(path.with_suffix(".mp3"))
    if "opus" in normalized_filter and "ogg" not in normalized_filter:
        return str(path.with_suffix(".opus"))
    return str(path.with_suffix(".ogg"))


class CloudTtsServiceError(Exception):
    """Raised when OpenAI Cloud-TTS cannot be synthesized."""


class CloudTtsService:
    def __init__(self, config, client: Optional[object] = None) -> None:
        self.config = config
        self.api_key = config.resolve_tts_openai_api_key()
        self.api_key_env = config.tts_openai_api_key_env
        self._openai_installed = True
        self.client = client
        if client is not None:
            return
        if not self.api_key:
            self.client = None
            return
        try:
            import openai
        except ImportError:
            self._openai_installed = False
            self.client = None
        else:
            self.client = openai.OpenAI(api_key=self.api_key)

    def is_available(self) -> bool:
        return self.config.tts_provider == "openai" and bool(self.api_key) and self.client is not None

    def _missing_key_message(self) -> str:
        return (
            f"OpenAI API-Key nicht gesetzt. Bitte die Umgebungsvariable "
            f"{self.api_key_env} in ~/.config/blitztext-linux/secrets.env setzen."
        )

    def _missing_openai_package_message(self) -> str:
        return "Python-Paket openai fehlt. Bitte installieren: pip install openai"

    def _check_ready(self) -> None:
        if self.config.tts_provider != "openai":
            raise CloudTtsServiceError("OpenAI Cloud-TTS ist nicht aktiviert.")
        if not self.api_key:
            raise CloudTtsServiceError(self._missing_key_message())
        if not self._openai_installed or self.client is None:
            raise CloudTtsServiceError(self._missing_openai_package_message())

    def synthesize(self, text: str, output_path: Optional[str] = None) -> str:
        self._check_ready()
        if not text or not text.strip():
            raise ValueError("text must not be empty")
        if output_path is None:
            output_path = _make_tts_wav_path()

        response = self.client.audio.speech.create(
            model=self.config.tts_openai_model,
            voice=self.config.tts_openai_voice,
            input=text.strip(),
            response_format="wav",
            speed=_tts_speed_to_openai_speed(self.config.tts_speed),
            timeout=OPENAI_TTS_TIMEOUT,
        )

        if hasattr(response, "stream_to_file"):
            response.stream_to_file(output_path)
        elif hasattr(response, "write_to_file"):
            response.write_to_file(output_path)
        else:
            data = None
            if hasattr(response, "read"):
                data = response.read()
            elif hasattr(response, "content"):
                data = response.content
            elif hasattr(response, "body"):
                data = response.body
            if data is None:
                raise CloudTtsServiceError("OpenAI-Antwort kann nicht in eine Datei geschrieben werden.")
            if isinstance(data, str):
                data = data.encode("utf-8")
            Path(output_path).write_bytes(data)
        return output_path


SEEK_STEP_MS = 10_000
NARROW_BREAKPOINT = 640
HIGHLIGHT_BACKGROUND = "#4a3f26"
DETACH_WAIT_MS = 500

# (format id, menu label key, file dialog filter, suffix, needs ffmpeg)
EXPORT_FORMATS = (
    ("mp3", "tts.export.mp3", "MP3 (*.mp3)", ".mp3", True),
    ("ogg", "tts.export.opus", "Ogg Opus (*.ogg *.opus)", ".ogg", True),
    ("wav", "tts.export.wav", "WAV (*.wav)", ".wav", False),
)

SynthFn = Callable[[str, str, Callable[[], bool]], None]


def synthesize_piper(
    piper_path: str,
    model_path: str,
    speed: float,
    text: str,
    output_path: str,
    cancelled: Callable[[], bool],
) -> None:
    """Run one Piper synthesis; blocking, meant for the synthesis thread."""
    with tempfile.TemporaryFile() as stderr_file:
        proc = subprocess.Popen(
            [
                piper_path,
                "--model", model_path,
                "--length_scale", str(float(speed)),
                "--output_file", output_path,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=stderr_file,
        )
        try:
            assert proc.stdin is not None
            proc.stdin.write(text.encode("utf-8"))
            proc.stdin.close()
        except BrokenPipeError:
            pass
        while True:
            try:
                exit_code = proc.wait(timeout=0.1)
                break
            except subprocess.TimeoutExpired:
                if cancelled():
                    proc.terminate()
                    try:
                        proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                    raise SynthesisCancelled() from None
        if exit_code != 0:
            stderr_file.seek(0)
            lines = stderr_file.read().decode("utf-8", "replace").strip().splitlines()
            raise RuntimeError(lines[-1] if lines else f"Exit {exit_code}")


def _format_ms(ms: int) -> str:
    seconds = max(0, int(ms) // 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def _utf16_offset(text: str, index: int) -> int:
    """Qt text positions count UTF-16 code units, Python counts code points."""
    return len(text[:index].encode("utf-16-le")) // 2


class _SynthesisWorker(QObject):
    """Synthesizes missing segments one after another through the shared cache."""

    segment_ready = pyqtSignal(int, int, str, bool)  # generation, index, path, from_cache
    failed = pyqtSignal(int, str)
    finished = pyqtSignal(int)

    def __init__(
        self,
        generation: int,
        cache: TtsAudioCache,
        jobs: list[tuple[int, str, str]],
        synth: SynthFn,
        secret: str = "",
    ) -> None:
        super().__init__()
        self._generation = generation
        self._cache = cache
        self._jobs = jobs
        self._synth = synth
        self._secret = secret
        self._cancelled = False

    def request_cancel(self) -> None:
        self._cancelled = True

    def _is_cancelled(self) -> bool:
        return self._cancelled or QThread.currentThread().isInterruptionRequested()

    @pyqtSlot()
    def run(self) -> None:
        try:
            for index, key, text in self._jobs:
                if self._is_cancelled():
                    return
                path, from_cache = self._cache.get_or_create(
                    key,
                    lambda output, text=text: self._synth(text, output, self._is_cancelled),
                    self._is_cancelled,
                )
                if self._is_cancelled():
                    return
                self.segment_ready.emit(self._generation, index, str(path), from_cache)
        except SynthesisCancelled:
            pass
        except Exception as exc:
            if not self._is_cancelled():
                self.failed.emit(self._generation, _scrub_secret(str(exc), self._secret))
        finally:
            self.finished.emit(self._generation)


class _PiperSetupWorker(QObject):
    """Installs piper-tts and the default voice off the GUI thread."""

    progress = pyqtSignal(str, int, int)
    succeeded = pyqtSignal()
    failed = pyqtSignal(str)
    cancelled = pyqtSignal()
    finished = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._cancel = False

    def request_cancel(self) -> None:
        self._cancel = True

    @pyqtSlot()
    def run(self) -> None:
        try:
            tts_installer.install_all(
                tts_installer.default_venv_python(),
                VOICES_DIR,
                lambda: self._cancel,
                lambda step, done, total: self.progress.emit(step, done, total),
            )
            self.succeeded.emit()
        except tts_installer.InstallCancelled:
            self.cancelled.emit()
        except Exception as exc:  # shown to the user, never raised into Qt
            log.exception("Piper setup failed")
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()


class TtsWindow(QDialog):
    """Read aloud: text, voice settings, a full player with seeking and export.

    Playback and export use the same cached audio, so exporting after reading
    aloud (or replaying) never synthesizes again.
    """

    def __init__(
        self,
        config,
        parent: Optional[QWidget] = None,
        cache: Optional[TtsAudioCache] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("appDialog")
        self._config = config
        self._cache = cache if cache is not None else shared_cache()
        self.setWindowTitle(t("tts.window_title"))
        self.setMinimumSize(380, 460)
        self.resize(720, 580)

        self._piper_path = _find_piper()
        self._setup_thread: Optional[QThread] = None
        self._setup_worker: Optional[_PiperSetupWorker] = None
        self._segments: list[Segment] = []
        self._keys: list[str] = []
        self._pinned_keys: list[str] = []
        self._plan_text = ""
        self._generation = 0
        self._synth_thread: Optional[QThread] = None
        self._synth_worker: Optional[_SynthesisWorker] = None
        # Cancelled synthesis threads stay referenced until 'finished' so PyQt never
        # destroys a running QThread ("destroyed while running").
        self._detached_threads: list[QThread] = []
        self._synth_done = 0
        self._synth_total = 0
        self._error_message: Optional[str] = None
        self._retry_play = False
        self._retry_export: Optional[str] = None
        self._pending_export_path: Optional[str] = None
        self._export_proc: Optional[QProcess] = None
        self._export_temp_path: Optional[str] = None
        self._export_source_temp: Optional[str] = None
        self._provider_available = False
        self._transient = False
        self._status_clear_generation = 0
        self._slider_dragging = False
        self._narrow: Optional[bool] = None

        self._player = SegmentPlayer(self, command=_playback_command, temp_dir=TTS_RUNTIME_DIR)
        self._player.state_changed.connect(self._on_player_state_changed)
        self._player.segment_changed.connect(self._on_player_segment_changed)
        self._player.position_changed.connect(self._on_player_position_changed)
        self._player.duration_changed.connect(self._on_player_duration_changed)
        self._player.finished.connect(self._on_player_finished)
        self._player.error.connect(self._on_player_error)

        self._plan_timer = QTimer(self)
        self._plan_timer.setSingleShot(True)
        self._plan_timer.setInterval(250)
        self._plan_timer.timeout.connect(self._rebuild_plan)

        self._setup_ui()
        self._populate_voices()
        self._update_settings_summary()
        self._refresh_availability()
        self._rebuild_plan()

    # ------------------------------------------------------------------ UI
    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(12)

        title = QLabel(t("tts.window_title"))
        title.setProperty("role", "title")
        root.addWidget(title)

        # Settings: provider, voice, model (cloud only).
        self._settings_frame = QFrame(self)
        self._settings_frame.setObjectName("sectionSurface")
        theme.soft_shadow(self._settings_frame)
        self._settings_grid = QGridLayout(self._settings_frame)
        self._settings_grid.setContentsMargins(12, 10, 12, 10)
        self._settings_grid.setHorizontalSpacing(8)
        self._settings_grid.setVerticalSpacing(8)

        self._provider_label = QLabel(t("tts.provider.label"))
        self._provider_combo = QComboBox()
        self._provider_combo.addItem(t("tts.provider.piper_local"), "piper")
        self._provider_combo.addItem(t("tts.provider.openai_cloud"), "openai")
        self._provider_combo.setAccessibleName(t("tts.a11y.provider"))
        self._provider_label.setBuddy(self._provider_combo)

        self._voice_label = QLabel(t("tts.voice.label"))
        self._voice_combo = QComboBox()
        self._voice_combo.setAccessibleName(t("tts.a11y.voice"))
        self._voice_combo.currentIndexChanged.connect(self._on_voice_changed)
        self._voice_label.setBuddy(self._voice_combo)

        self._model_label = QLabel(t("tts.model.label"))
        self._model_edit = QLineEdit()
        self._model_edit.setPlaceholderText(OPENAI_TTS_MODEL_DEFAULT)
        self._model_edit.setAccessibleName(t("tts.a11y.model"))
        self._model_edit.editingFinished.connect(self._on_model_changed)
        self._model_label.setBuddy(self._model_edit)
        # Rarely changed settings stay collapsed so the text keeps the space.
        self._settings_toggle = QPushButton("", self)
        self._settings_toggle.setObjectName("menuButton")
        self._settings_toggle.setCheckable(True)
        self._settings_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self._settings_toggle.setAccessibleName(t("tts.settings.toggle"))
        self._settings_toggle.setToolTip(t("tts.settings.toggle_tip"))
        self._settings_toggle.toggled.connect(self._on_settings_toggled)
        root.addWidget(self._settings_toggle, 0, Qt.AlignmentFlag.AlignLeft)
        self._settings_frame.setVisible(False)
        root.addWidget(self._settings_frame)

        # Reading area: full width, current paragraph is highlighted.
        self._text_edit = QTextEdit()
        self._text_edit.setObjectName("readerText")
        self._text_edit.setAcceptRichText(False)
        self._text_edit.setPlaceholderText(t("tts.text.placeholder"))
        self._text_edit.setAccessibleName(t("tts.a11y.text"))
        self._text_edit.textChanged.connect(self._on_text_changed)
        self._text_edit.textChanged.connect(self._update_word_count)
        self._text_edit.setMinimumHeight(140)
        root.addWidget(self._text_edit, 1)

        # Player.
        player = QFrame(self)
        player.setObjectName("sectionSurface")
        theme.soft_shadow(player)
        player_layout = QVBoxLayout(player)
        player_layout.setContentsMargins(12, 10, 12, 10)
        player_layout.setSpacing(8)

        self._transport_row = QHBoxLayout()
        self._transport_row.setSpacing(6)
        self._btn_back = self._make_button(t("tts.button.back10"), t("tts.a11y.back"), t("tts.tooltip.back"))
        self._btn_back.clicked.connect(lambda: self._player.skip(-SEEK_STEP_MS))
        self._btn_speak = self._make_button(t("tts.button.speak"), t("tts.a11y.play"), t("tts.tooltip.play"))
        self._btn_speak.setObjectName("primaryAction")
        self._btn_speak.setMinimumWidth(124)
        self._btn_speak.clicked.connect(self._on_speak_clicked)
        self._btn_forward = self._make_button(t("tts.button.forward10"), t("tts.a11y.forward"), t("tts.tooltip.forward"))
        self._btn_forward.clicked.connect(lambda: self._player.skip(SEEK_STEP_MS))
        self._btn_stop = self._make_button(t("tts.button.stop"), t("tts.a11y.stop"), t("tts.tooltip.stop"))
        self._btn_stop.clicked.connect(self._on_stop_clicked)
        for button in (self._btn_back, self._btn_speak, self._btn_forward, self._btn_stop):
            self._transport_row.addWidget(button)
        self._transport_row.addStretch(1)
        player_layout.addLayout(self._transport_row)

        timeline = QHBoxLayout()
        timeline.setSpacing(8)
        self._time_label = QLabel(_format_ms(0))
        self._time_label.setObjectName("timeLabel")
        self._time_label.setMinimumWidth(42)
        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(0, 0)
        self._slider.setSingleStep(SEEK_STEP_MS)
        self._slider.setPageStep(3 * SEEK_STEP_MS)
        self._slider.setAccessibleName(t("tts.a11y.progress"))
        self._slider.sliderPressed.connect(self._on_slider_pressed)
        self._slider.sliderReleased.connect(self._on_slider_released)
        self._slider.sliderMoved.connect(self._on_slider_moved)
        self._slider.valueChanged.connect(self._on_slider_value_changed)
        self._duration_label = QLabel(_format_ms(0))
        self._duration_label.setObjectName("timeLabel")
        self._duration_label.setMinimumWidth(42)
        self._duration_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        timeline.addWidget(self._time_label)
        timeline.addWidget(self._slider, 1)
        timeline.addWidget(self._duration_label)
        player_layout.addLayout(timeline)

        # Speed + export move next to the transport buttons on wide windows.
        self._tools_box = QWidget(player)
        self._tools_box.setObjectName("transparentBox")
        tools = QHBoxLayout(self._tools_box)
        tools.setContentsMargins(0, 0, 0, 0)
        tools.setSpacing(6)
        speed_label = QLabel(t("tts.speed.label"))
        self._speed_combo = QComboBox()
        self._speed_combo.addItem(t("tts.speed.very_fast"), 0.6)
        self._speed_combo.addItem(t("tts.speed.fast"), 0.8)
        self._speed_combo.addItem(t("tts.speed.normal"), 1.0)
        self._speed_combo.addItem(t("tts.speed.slow"), 1.25)
        self._speed_combo.addItem(t("tts.speed.very_slow"), 1.5)
        self._speed_combo.setAccessibleName(t("tts.a11y.speed"))
        speed_label.setBuddy(self._speed_combo)
        saved_speed = float(self._config.tts_speed)
        idx = self._speed_combo.findData(saved_speed)
        self._speed_combo.setCurrentIndex(idx if idx >= 0 else 2)
        self._speed_combo.currentIndexChanged.connect(self._on_speed_changed)
        self._btn_export = self._make_button(t("tts.button.export"), t("tts.a11y.export"), t("tts.tooltip.export"))
        self._btn_export.setObjectName("menuButton")
        self._export_menu = QMenu(self._btn_export)
        self._export_actions = {}
        for fmt, label_key, _filter, _suffix, _needs_ffmpeg in EXPORT_FORMATS:
            action = self._export_menu.addAction(t(label_key))
            action.triggered.connect(lambda _checked=False, f=fmt: self._on_export_format(f))
            self._export_actions[fmt] = action
        self._export_menu.aboutToShow.connect(self._refresh_export_menu)
        self._btn_export.setMenu(self._export_menu)
        tools.addWidget(speed_label)
        tools.addWidget(self._speed_combo)
        tools.addWidget(self._btn_export)
        self._tools_row = QHBoxLayout()
        self._tools_row.setSpacing(6)
        self._tools_row.addStretch(1)
        player_layout.addLayout(self._tools_row)
        root.addWidget(player)

        # Status: one line plus retry and a slim generation progress bar.
        status_row = QHBoxLayout()
        status_row.setSpacing(8)
        self._status_label = QLabel("")
        self._status_label.setWordWrap(True)
        self._status_label.setAccessibleName(t("tts.a11y.status"))
        self._status_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._btn_retry = self._make_button(t("tts.button.retry"), t("tts.button.retry"), "")
        self._btn_retry.clicked.connect(self._on_retry_clicked)
        self._btn_retry.hide()
        self._btn_setup = self._make_button(
            t("tts.setup.button"), t("tts.setup.button"), t("tts.setup.tooltip"))
        self._btn_setup.clicked.connect(self._on_setup_clicked)
        self._btn_setup.hide()
        status_row.addWidget(self._status_label, 1)
        status_row.addWidget(self._btn_setup)
        status_row.addWidget(self._btn_retry)
        self._word_count_label = QLabel("")
        self._word_count_label.setObjectName("timeLabel")
        self._word_count_label.setAccessibleName(t("tts.a11y.word_count"))
        status_row.addWidget(self._word_count_label)
        root.addLayout(status_row)
        self._update_word_count()
        self._progress = QProgressBar()
        self._progress.setTextVisible(False)
        self._progress.setAccessibleName(t("tts.a11y.generation"))
        self._progress.hide()
        root.addWidget(self._progress)

        footer = QHBoxLayout()
        hint = QLabel(t("tts.hint.shortcuts"))
        hint.setProperty("role", "muted")
        hint.setWordWrap(True)
        footer.addWidget(hint, 1)
        self._btn_close = self._make_button(t("tts.button.close"), t("tts.button.close"), "")
        self._btn_close.clicked.connect(self.accept)
        footer.addWidget(self._btn_close, 0, Qt.AlignmentFlag.AlignBottom)
        root.addLayout(footer)

        self._provider_combo.setCurrentIndex(0 if self._config.tts_provider == "piper" else 1)
        self._provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        self._model_edit.setText(self._config.tts_openai_model)

        self._install_shortcuts()
        # Place the settings widgets first: tab order needs them inside the window.
        self._apply_responsive_layout(self.width() < NARROW_BREAKPOINT)
        self.setTabOrder(self._text_edit, self._provider_combo)
        self.setTabOrder(self._provider_combo, self._voice_combo)
        self.setTabOrder(self._voice_combo, self._model_edit)
        self.setTabOrder(self._model_edit, self._btn_back)
        self.setTabOrder(self._btn_back, self._btn_speak)
        self.setTabOrder(self._btn_speak, self._btn_forward)
        self.setTabOrder(self._btn_forward, self._btn_stop)
        self.setTabOrder(self._btn_stop, self._slider)
        self.setTabOrder(self._slider, self._speed_combo)
        self.setTabOrder(self._speed_combo, self._btn_export)
        self.setTabOrder(self._btn_export, self._btn_retry)
        self.setTabOrder(self._btn_retry, self._btn_close)
        self._text_edit.setFocus()

    def _make_button(self, text: str, accessible_name: str, tooltip: str) -> QPushButton:
        button = QPushButton(text)
        button.setAutoDefault(False)
        button.setDefault(False)
        button.setAccessibleName(accessible_name)
        if tooltip:
            button.setToolTip(tooltip)
        return button

    def _install_shortcuts(self) -> None:
        self._shortcuts: list[QShortcut] = []
        for sequence, handler in (
            ("Ctrl+Space", self._on_speak_clicked),
            (QKeySequence(Qt.Key.Key_MediaTogglePlayPause), self._on_speak_clicked),
            (QKeySequence(Qt.Key.Key_MediaPlay), self._on_speak_clicked),
            ("Alt+Left", lambda: self._player.skip(-SEEK_STEP_MS)),
            ("Alt+Right", lambda: self._player.skip(SEEK_STEP_MS)),
            ("Ctrl+E", self._open_export_menu),
        ):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.activated.connect(handler)
            self._shortcuts.append(shortcut)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        # Keys reach the dialog only when the focused widget ignored them, so
        # typing in the text field and native control keys keep working.
        key = event.key()
        if event.modifiers() == Qt.KeyboardModifier.NoModifier:
            if key == Qt.Key.Key_Space:
                self._on_speak_clicked()
                return
            if key == Qt.Key.Key_Left and self._player.state() != SegmentPlayer.STOPPED:
                self._player.skip(-SEEK_STEP_MS)
                return
            if key == Qt.Key.Key_Right and self._player.state() != SegmentPlayer.STOPPED:
                self._player.skip(SEEK_STEP_MS)
                return
        super().keyPressEvent(event)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._apply_responsive_layout(event.size().width() < NARROW_BREAKPOINT)
        self._update_settings_summary()

    def _apply_responsive_layout(self, narrow: bool) -> None:
        if narrow == self._narrow:
            return
        self._narrow = narrow
        grid = self._settings_grid
        pairs = (
            (self._provider_label, self._provider_combo),
            (self._voice_label, self._voice_combo),
            (self._model_label, self._model_edit),
        )
        for label, field in pairs:
            grid.removeWidget(label)
            grid.removeWidget(field)
        if narrow:
            for row, (label, field) in enumerate(pairs):
                grid.addWidget(label, row, 0)
                grid.addWidget(field, row, 1)
        else:
            for pos, (label, field) in enumerate(pairs):
                grid.addWidget(label, 0, pos * 2)
                grid.addWidget(field, 0, pos * 2 + 1)
        self._apply_settings_stretch()

        self._transport_row.removeWidget(self._tools_box)
        self._tools_row.removeWidget(self._tools_box)
        if narrow:
            self._tools_row.insertWidget(0, self._tools_box)  # left-aligned before the stretch
        else:
            self._transport_row.addWidget(self._tools_box)

    def _apply_settings_stretch(self) -> None:
        grid = self._settings_grid
        if self._narrow is None:
            return
        for column in range(6):
            grid.setColumnStretch(column, 0)
        grid.setColumnStretch(1, 1)
        if not self._narrow:
            # Without the cloud model field the voice takes the remaining width.
            grid.setColumnStretch(3, 2)
            grid.setColumnStretch(5, 1 if self._current_provider() == "openai" else 0)

    def set_text(self, text: str) -> None:
        self._text_edit.setPlainText(text)
        self._rebuild_plan()

    # ------------------------------------------------------- voices/settings
    def _populate_voices(self) -> None:
        provider = self._current_provider()
        self._voice_combo.blockSignals(True)
        self._voice_combo.clear()

        if provider == "openai":
            for voice in list_openai_voices():
                self._voice_combo.addItem(voice, userData=voice)
            selected = self._voice_combo.findData(self._config.tts_openai_voice)
            self._voice_combo.setCurrentIndex(selected if selected >= 0 else self._voice_combo.findData(OPENAI_TTS_VOICE_DEFAULT))
        else:
            voices = list_voices()
            if not voices:
                self._voice_combo.addItem(t("tts.voice.none_found"))
            else:
                for label, path in voices:
                    self._voice_combo.addItem(label, userData=path)
                selected = self._voice_combo.findData(self._config.tts_voice)
                self._voice_combo.setCurrentIndex(selected if selected >= 0 else 0)

        self._voice_combo.blockSignals(False)
        is_cloud = provider == "openai"
        self._model_label.setVisible(is_cloud)
        self._model_edit.setVisible(is_cloud)
        self._apply_settings_stretch()
        self._update_controls()

    def _refresh_availability(self) -> None:
        if self._current_provider() == "openai":
            self._provider_available = CloudTtsService(self._config).is_available()
        else:
            self._provider_available = bool(self._piper_path) and bool(self._current_voice())

    def _current_provider(self) -> str:
        provider = self._provider_combo.currentData()
        return provider if isinstance(provider, str) else "piper"

    def _current_voice(self) -> str:
        voice = self._voice_combo.currentData()
        if isinstance(voice, str) and voice:
            return voice
        if self._current_provider() == "openai":
            return self._config.tts_openai_voice
        voices = list_voices()
        return voices[0][1] if voices else ""

    def _current_params(self) -> TtsParams:
        speed = float(self._config.tts_speed)
        if self._current_provider() == "openai":
            return TtsParams(
                provider="openai",
                voice=self._current_voice(),
                speed=speed,
                model=self._config.tts_openai_model,
            )
        voice = self._current_voice()
        return TtsParams(provider="piper", voice=voice, speed=speed, engine=piper_engine_id(voice))

    def _current_tts_text(self) -> str:
        return self._text_edit.toPlainText().strip()

    def _ensure_openai_consent(self) -> bool:
        """Einmalige Datenschutz-Bestaetigung fuer Cloud-TTS. True, wenn erteilt."""
        if self._config.tts_openai_consent:
            return True
        answer = QMessageBox.question(
            self,
            t("tts.consent.title"),
            _openai_tts_consent_text(),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return False
        self._config.tts_openai_consent = True
        _save_config_safely(self._config)
        return True

    def _revert_provider_to_piper(self) -> None:
        self._provider_combo.blockSignals(True)
        self._provider_combo.setCurrentIndex(0)
        self._provider_combo.blockSignals(False)
        if self._config.tts_provider != "piper":
            self._config.tts_provider = "piper"
            _save_config_safely(self._config)

    def _on_settings_changed(self) -> None:
        self._update_settings_summary()
        self._refresh_availability()
        self._rebuild_plan()

    @pyqtSlot(int)
    def _on_provider_changed(self, _idx: int) -> None:
        provider = self._current_provider()
        if provider == "openai" and not self._ensure_openai_consent():
            self._revert_provider_to_piper()
        elif self._config.tts_provider != provider:
            self._config.tts_provider = provider
            _save_config_safely(self._config)
        self._populate_voices()
        self._on_settings_changed()

    @pyqtSlot(int)
    def _on_voice_changed(self, _idx: int) -> None:
        voice = self._voice_combo.currentData()
        if isinstance(voice, str) and voice:
            if self._current_provider() == "openai":
                if self._config.tts_openai_voice != voice:
                    self._config.tts_openai_voice = voice
                    _save_config_safely(self._config)
            elif self._config.tts_voice != voice:
                self._config.tts_voice = voice
                _save_config_safely(self._config)
        self._on_settings_changed()

    def _on_model_changed(self) -> None:
        model = self._model_edit.text().strip() or OPENAI_TTS_MODEL_DEFAULT
        if self._config.tts_openai_model != model:
            self._config.tts_openai_model = model
            _save_config_safely(self._config)
            self._on_settings_changed()

    @pyqtSlot(int)
    def _on_speed_changed(self, _idx: int) -> None:
        speed = self._speed_combo.currentData()
        if not isinstance(speed, float) or self._config.tts_speed == speed:
            return
        self._config.tts_speed = speed
        _save_config_safely(self._config)
        self._on_settings_changed()

    # ------------------------------------------------------------ compact UI
    def _update_word_count(self) -> None:
        words = len(self._text_edit.toPlainText().split())
        self._word_count_label.setText(t("tts.word_count").format(words=words))

    def _update_settings_summary(self) -> None:
        """One line with the active provider, voice and speed; click to edit."""
        if not hasattr(self, "_settings_toggle"):
            return
        provider = self._provider_combo.currentText()
        voice = self._voice_combo.currentText()
        speed = self._speed_combo.currentText() if hasattr(self, "_speed_combo") else ""
        summary = " · ".join(part for part in (provider, voice, speed) if part)
        arrow = "▴" if self._settings_toggle.isChecked() else "▾"
        label = self._settings_toggle.fontMetrics().elidedText(
            summary, Qt.TextElideMode.ElideMiddle, max(100, self.width() - 112)
        )
        self._settings_toggle.setText(f"{label}  {arrow}")
        self._settings_toggle.setToolTip(f"{summary}\n{t('tts.settings.toggle_tip')}")
        self._settings_toggle.setAccessibleName(f"{t('tts.settings.toggle')} · {summary}")

    def _on_settings_toggled(self, checked: bool) -> None:
        self._settings_frame.setVisible(checked)
        self._update_settings_summary()

    # ------------------------------------------------------------ planning
    def _on_text_changed(self) -> None:
        if self._is_active():
            return
        self._plan_timer.start()

    def _rebuild_plan(self) -> None:
        """Split the text, derive cache keys and pick up already cached audio."""
        self._plan_timer.stop()
        if self._is_active():
            return
        text = self._text_edit.toPlainText()
        params = self._current_params()
        self._plan_text = text
        self._segments = split_segments(text)
        self._keys = [segment_key(segment.text, params) for segment in self._segments]
        # Audio of the open playlist must not be evicted by later segments.
        self._cache.pin(self._keys)
        self._cache.unpin(self._pinned_keys)
        self._pinned_keys = list(self._keys)
        self._generation += 1  # late signals of older workers are ignored
        self._error_message = None
        self._retry_play = False
        self._retry_export = None
        self._player.reset(len(self._segments))
        for index, key in enumerate(self._keys):
            path = self._cache.get(key)
            if path is not None:
                self._player.set_segment(index, str(path), wav_duration_ms(path))
        self._highlight_segment(-1)
        self._update_status()
        self._update_controls()

    def _cached_count(self) -> int:
        return sum(1 for index in range(len(self._segments)) if self._player.is_ready(index))

    # -------------------------------------------------------- activity state
    def _synth_running(self) -> bool:
        return self._synth_thread is not None and self._synth_thread.isRunning()

    def _is_active(self) -> bool:
        return (
            self._player.state() != SegmentPlayer.STOPPED
            or self._synth_running()
            or self._export_proc is not None
            or self._pending_export_path is not None
        )

    def _is_speaking(self) -> bool:
        return self._is_active()

    def _can_synthesize(self) -> bool:
        return self._provider_available

    def _update_controls(self) -> None:
        if not hasattr(self, "_btn_speak"):
            return
        active = self._is_active()
        state = self._player.state()
        has_segments = bool(self._segments)
        audio_available = has_segments and (self._player.all_ready() or self._can_synthesize())

        self._text_edit.setReadOnly(active)
        self._provider_combo.setEnabled(not active)
        self._voice_combo.setEnabled(not active and self._voice_combo.currentData() is not None)
        self._model_edit.setEnabled(not active)
        self._speed_combo.setEnabled(not active)

        if state in (SegmentPlayer.PLAYING, SegmentPlayer.WAITING):
            self._btn_speak.setText(t("tts.button.pause"))
        elif state == SegmentPlayer.PAUSED:
            self._btn_speak.setText(t("tts.button.resume"))
        else:
            self._btn_speak.setText(t("tts.button.speak"))
        self._btn_speak.setEnabled(state != SegmentPlayer.STOPPED or audio_available or not has_segments)

        playing = state != SegmentPlayer.STOPPED
        self._btn_back.setEnabled(playing)
        self._btn_forward.setEnabled(playing)
        self._btn_stop.setEnabled(active)
        self._slider.setEnabled(self._player.duration_ms() > 0)
        exporting = self._export_proc is not None or self._pending_export_path is not None
        self._btn_export.setEnabled(audio_available and not exporting)

    def _refresh_export_menu(self) -> None:
        has_ffmpeg = bool(_find_ffmpeg())
        for fmt, label_key, _filter, _suffix, needs_ffmpeg in EXPORT_FORMATS:
            action = self._export_actions[fmt]
            available = has_ffmpeg or not needs_ffmpeg
            action.setEnabled(available)
            label = t(label_key)
            action.setText(label if available else t("tts.export.needs_ffmpeg").format(label=label))

    def _open_export_menu(self) -> None:
        if self._btn_export.isEnabled():
            self._btn_export.showMenu()

    # -------------------------------------------------------------- status
    def _invalidate_status_clear(self) -> None:
        self._status_clear_generation += 1
        self._transient = False

    def _schedule_status_clear(self, delay_ms: int) -> None:
        self._status_clear_generation += 1
        generation = self._status_clear_generation
        QTimer.singleShot(delay_ms, lambda: self._clear_status_if_current(generation))

    def _clear_status_if_current(self, generation: int) -> None:
        if generation == self._status_clear_generation:
            self._clear_status()

    def _clear_status(self) -> None:
        self._transient = False
        if not self._is_active():
            self._update_status()

    def _show_transient(self, text: str, role: Optional[str], delay_ms: int = 2500) -> None:
        _set_status(self._status_label, text, role)
        self._transient = True
        self._schedule_status_clear(delay_ms)

    def _refresh_status_hint(self) -> None:
        self._invalidate_status_clear()
        self._update_status()

    def _update_status(self) -> None:
        if not hasattr(self, "_status_label"):
            return
        if self._error_message is not None:
            self._transient = False
            _set_status(self._status_label, t("tts.status.error").format(message=self._error_message), "error")
            self._btn_retry.show()
            self._progress.hide()
            return
        self._btn_retry.hide()

        synth = self._synth_running()
        if synth and self._synth_total > 1:
            self._progress.setRange(0, self._synth_total)
            self._progress.setValue(self._synth_done)
            self._progress.show()
        elif synth:
            self._progress.setRange(0, 0)  # busy indicator for a single segment
            self._progress.show()
        else:
            self._progress.hide()

        state = self._player.state()
        total = len(self._segments)
        if self._export_proc is not None:
            _set_status(self._status_label, t("tts.status.exporting"))
        elif state == SegmentPlayer.PLAYING:
            index = min(self._player.current_index(), max(total - 1, 0)) + 1
            text = t("tts.status.playing_segment").format(index=index, total=total)
            if synth:
                text += " · " + t("tts.status.generating").format(done=self._synth_done, total=self._synth_total)
            _set_status(self._status_label, text)
        elif state == SegmentPlayer.PAUSED:
            _set_status(self._status_label, t("tts.status.paused"))
        elif synth or state == SegmentPlayer.WAITING:
            _set_status(
                self._status_label,
                t("tts.status.generating").format(done=self._synth_done, total=self._synth_total or total),
            )
        elif not self._transient:
            self._set_idle_status()

    def _set_idle_status(self) -> None:
        self._refresh_setup_button()
        total = len(self._segments)
        cached = self._cached_count()
        if total and cached == total:
            _set_status(self._status_label, t("tts.status.cached_all"), "success")
            return
        if self._current_provider() == "openai":
            if self._provider_available:
                text = t("tts.status.openai_ready")
                role = "success"
            else:
                text, role = _openai_tts_install_hint(), "error"
        elif not self._piper_path:
            text, role = _piper_install_hint(), "error"
        elif not self._current_voice():
            text, role = t("tts.status.no_voice_path"), "error"
        else:
            text, role = t("tts.status.piper_ready"), "success"
        if total and cached:
            text = t("tts.status.cached_partial").format(cached=cached, total=total) + " " + text
        _set_status(self._status_label, text, role)

    # ------------------------------------------------------------ synthesis
    def _ensure_audio(self) -> bool:
        """Start synthesizing every missing segment once. False if that is impossible."""
        self._drop_vanished_segments()
        missing = [i for i in range(len(self._segments)) if not self._player.is_ready(i)]
        if not missing or self._synth_running():
            return True

        provider = self._current_provider()
        secret = ""
        synth: SynthFn
        if provider == "openai":
            if not self._config.tts_openai_consent:
                self._show_error_status(t("tts.status.openai_not_confirmed"))
                return False
            service = CloudTtsService(self._config)
            if not service.is_available():
                self._show_error_status(_openai_tts_install_hint())
                return False
            secret = getattr(service, "api_key", "")

            def synth(text: str, output: str, _cancelled: Callable[[], bool], service=service) -> None:
                service.synthesize(text, output_path=output)
        else:
            if not self._piper_path:
                self._show_error_status(_piper_install_hint())
                return False
            model_path = self._current_voice()
            if not model_path:
                self._show_error_status(t("tts.status.no_voice_path"))
                return False
            piper_path = self._piper_path
            speed = float(self._config.tts_speed)

            def synth(text: str, output: str, cancelled: Callable[[], bool]) -> None:
                synthesize_piper(piper_path, model_path, speed, text, output, cancelled)

        # Start where playback stands, then wrap around for the rest.
        start = self._player.current_index()
        ordered = [i for i in missing if i >= start] + [i for i in missing if i < start]
        jobs = [(i, self._keys[i], self._segments[i].text) for i in ordered]
        self._synth_total = len(self._segments)
        self._synth_done = self._synth_total - len(missing)
        self._start_synth_thread(jobs, synth, secret)
        return True

    def _drop_vanished_segments(self) -> None:
        """Segments whose cached file disappeared (cleanup, logout) count as missing."""
        if self._player.state() != SegmentPlayer.STOPPED and not self._synth_running():
            current = self._player.current_index()
        else:
            current = -1
        for index, path in enumerate(self._player.paths()):
            if path and index != current and not Path(path).is_file():
                self._player.clear_segment(index)

    def _start_synth_thread(self, jobs: list[tuple[int, str, str]], synth: SynthFn, secret: str) -> None:
        thread = QThread(self)
        worker = _SynthesisWorker(self._generation, self._cache, jobs, synth, secret)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.segment_ready.connect(self._on_segment_ready)
        worker.failed.connect(self._on_synth_failed)
        worker.finished.connect(thread.quit)
        # No deleteLater on 'finished': Qt could delete worker/thread before the
        # dialog drops its references. The worker is owned by Python, the thread
        # is released in _on_synth_thread_finished.
        thread.finished.connect(self._on_synth_thread_finished)
        self._synth_thread = thread
        self._synth_worker = worker
        thread.start()
        self._update_status()
        self._update_controls()

    def _show_error_status(self, message: str) -> None:
        self._invalidate_status_clear()
        _set_status(self._status_label, message, "error")
        self._update_controls()

    @pyqtSlot(int, int, str, bool)
    def _on_segment_ready(self, generation: int, index: int, path: str, from_cache: bool) -> None:
        if generation != self._generation:
            return
        if not self._player.is_ready(index):
            self._synth_done += 1
        self._player.set_segment(index, path, wav_duration_ms(path))
        if self._pending_export_path and self._player.all_ready():
            self._run_export()
        self._update_status()
        self._update_controls()

    @pyqtSlot(int, str)
    def _on_synth_failed(self, generation: int, message: str) -> None:
        if generation != self._generation:
            return
        self._retry_play = self._player.state() in (SegmentPlayer.WAITING, SegmentPlayer.PLAYING)
        self._retry_export = self._pending_export_path
        self._pending_export_path = None
        if self._player.state() == SegmentPlayer.WAITING:
            self._player.stop()
        self._invalidate_status_clear()
        self._error_message = message
        self._update_status()
        self._update_controls()

    def _on_synth_thread_finished(self) -> None:
        # A cancelled thread can report 'finished' (queued) after a new job has
        # started; it must not clear the references of the newer thread.
        sender = self.sender()
        if sender is not None and sender not in self._detached_threads:
            sender.deleteLater()
        if sender is not None and self._synth_thread is not None and sender is not self._synth_thread:
            return
        self._synth_thread = None
        self._synth_worker = None
        self._update_status()
        self._update_controls()

    def _detach_synth_thread(self) -> None:
        """Cancel the synthesis thread. If it does not stop in time (blocking network
        call), it is detached from the dialog but kept referenced until 'finished'.
        Idempotent."""
        worker = self._synth_worker
        thread = self._synth_thread
        if worker is not None:
            for sig, callback in (
                (worker.segment_ready, self._on_segment_ready),
                (worker.failed, self._on_synth_failed),
            ):
                try:
                    sig.disconnect(callback)
                except TypeError:
                    pass
            worker.request_cancel()
        if thread is not None:
            thread.requestInterruption()
            # quit() here: the queued worker.finished -> quit cannot be delivered
            # while the GUI thread blocks in wait().
            thread.quit()
            if not thread.wait(DETACH_WAIT_MS):
                try:
                    thread.setParent(None)
                except Exception:
                    pass
                thread._detached_worker = worker  # type: ignore[attr-defined]
                self._detached_threads.append(thread)
                thread.finished.connect(lambda t=thread: self._on_detached_thread_finished(t))
        self._synth_worker = None
        self._synth_thread = None

    def _on_detached_thread_finished(self, thread: QThread) -> None:
        self._detached_threads = [t for t in self._detached_threads if t is not thread]
        thread.deleteLater()

    @pyqtSlot()
    def _on_retry_clicked(self) -> None:
        self._error_message = None
        retry_play, retry_export = self._retry_play, self._retry_export
        self._retry_play, self._retry_export = False, None
        self._pending_export_path = retry_export
        if not self._ensure_audio():
            self._pending_export_path = None
            return
        if retry_play or not retry_export:
            self._player.play()
        if self._pending_export_path and self._player.all_ready():
            self._run_export()
        self._update_status()
        self._update_controls()

    # ------------------------------------------------------------ playback
    @pyqtSlot()
    def _on_speak_clicked(self) -> None:
        state = self._player.state()
        if state in (SegmentPlayer.PLAYING, SegmentPlayer.WAITING):
            self._player.pause()
            return
        if state == SegmentPlayer.PAUSED:
            self._player.play()
            return
        if self._plan_timer.isActive() or self._plan_text != self._text_edit.toPlainText():
            self._rebuild_plan()
        if not self._segments:
            self._invalidate_status_clear()
            _set_status(self._status_label, t("tts.status.no_text"), "error")
            return
        self._error_message = None
        if not self._ensure_audio():
            return
        self._player.play()

    @pyqtSlot()
    def _on_stop_clicked(self) -> None:
        was_active = self._is_active()
        self._stop_tts()
        if was_active:
            self._invalidate_status_clear()
            self._show_transient(t("tts.status.cancelled"), "warning", 2000)

    def _stop_tts(self) -> None:
        self._player.stop()
        self._detach_synth_thread()
        self._kill_export_process()
        self._cleanup_export_temp()
        self._cleanup_export_source()
        self._pending_export_path = None
        self._retry_play = False
        self._retry_export = None
        self._highlight_segment(-1)
        self._update_controls()

    def _on_player_state_changed(self, state: str) -> None:
        if state == SegmentPlayer.STOPPED:
            self._highlight_segment(-1)
        self._update_status()
        self._update_controls()
        if state == SegmentPlayer.STOPPED and not self._is_active():
            # Text edits made while playback was locked are planned now.
            if self._plan_text != self._text_edit.toPlainText():
                self._rebuild_plan()

    def _on_player_segment_changed(self, index: int) -> None:
        self._highlight_segment(index)
        self._update_status()

    def _on_player_position_changed(self, position: int) -> None:
        if self._slider_dragging:
            return
        self._slider.blockSignals(True)
        self._slider.setValue(position)
        self._slider.blockSignals(False)
        self._time_label.setText(_format_ms(position))

    def _on_player_duration_changed(self, duration: int) -> None:
        self._slider.blockSignals(True)
        self._slider.setMaximum(max(0, duration))
        self._slider.blockSignals(False)
        self._duration_label.setText(_format_ms(duration))
        self._slider.setEnabled(duration > 0)

    def _on_player_finished(self) -> None:
        self._invalidate_status_clear()
        self._show_transient(t("tts.status.done"), "success")
        self._update_controls()

    def _on_player_error(self, message: str) -> None:
        if message == "player-not-found":
            message = t("tts.status.player_missing")
        self._invalidate_status_clear()
        _set_status(self._status_label, t("tts.status.error").format(message=message), "error")
        self._update_controls()

    def _on_slider_pressed(self) -> None:
        self._slider_dragging = True

    def _on_slider_moved(self, value: int) -> None:
        self._time_label.setText(_format_ms(value))

    def _on_slider_released(self) -> None:
        self._slider_dragging = False
        self._player.seek(self._slider.value())

    def _on_slider_value_changed(self, value: int) -> None:
        # Keyboard steps and clicks on the groove; drags seek on release.
        if not self._slider_dragging:
            self._player.seek(value)

    def _highlight_segment(self, index: int) -> None:
        if not hasattr(self, "_text_edit"):
            return
        if not 0 <= index < len(self._segments) or self._plan_text != self._text_edit.toPlainText():
            self._text_edit.setExtraSelections([])
            return
        segment = self._segments[index]
        start = _utf16_offset(self._plan_text, segment.start)
        end = _utf16_offset(self._plan_text, segment.end)
        cursor = QTextCursor(self._text_edit.document())
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        selection = QTextEdit.ExtraSelection()
        selection.cursor = cursor
        fmt = QTextCharFormat()
        fmt.setBackground(QColor(HIGHLIGHT_BACKGROUND))
        fmt.setForeground(QColor(theme.APP_TEXT))
        selection.format = fmt
        self._text_edit.setExtraSelections([selection])

        # Keep the spoken paragraph visible (jump, no animation).
        anchor = QTextCursor(self._text_edit.document())
        anchor.setPosition(start)
        rect = self._text_edit.cursorRect(anchor)
        viewport_height = self._text_edit.viewport().height()
        if rect.top() < 0 or rect.bottom() > viewport_height:
            bar = self._text_edit.verticalScrollBar()
            bar.setValue(bar.value() + rect.top() - viewport_height // 4)

    # -------------------------------------------------------------- export
    def _on_export_clicked(self) -> None:
        self._open_export_menu()

    def _on_export_format(self, fmt: str) -> None:
        spec = next(item for item in EXPORT_FORMATS if item[0] == fmt)
        _fmt, _label, file_filter, suffix, needs_ffmpeg = spec
        if self._plan_timer.isActive() or self._plan_text != self._text_edit.toPlainText():
            self._rebuild_plan()
        if not self._segments:
            self._invalidate_status_clear()
            _set_status(self._status_label, t("tts.status.no_text"), "error")
            return
        if needs_ffmpeg and not _find_ffmpeg():
            self._invalidate_status_clear()
            _set_status(self._status_label, t("tts.status.export_ffmpeg_missing"), "error")
            self._schedule_status_clear(2500)
            return
        default_name = t("tts.export.default_filename_prefix") + datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + suffix
        selected_path, selected_filter = QFileDialog.getSaveFileName(
            self,
            t("tts.export.dialog_title"),
            str(Path.home() / default_name),
            file_filter,
        )
        if not selected_path:
            return
        self._error_message = None
        self._pending_export_path = _normalize_export_path(selected_path, selected_filter)
        if not self._ensure_audio():
            self._pending_export_path = None
            self._update_controls()
            return
        if self._player.all_ready():
            self._run_export()
        self._update_status()
        self._update_controls()

    def _run_export(self) -> None:
        output_path = self._pending_export_path
        if not output_path:
            return
        self._drop_vanished_segments()
        if not self._player.all_ready():
            # Regenerate what vanished; export continues when it is ready.
            if not self._ensure_audio():
                self._pending_export_path = None
                self._update_controls()
            return
        paths = [p for p in self._player.paths() if p]
        try:
            if len(paths) == 1:
                source = paths[0]
            else:
                fd, source = tempfile.mkstemp(prefix="blitztext-export-", suffix=".wav", dir=TTS_RUNTIME_DIR)
                os.close(fd)
                self._export_source_temp = source
                concat_wavs(paths, source)
        except (OSError, ValueError, EOFError, wave.Error) as exc:
            self._abort_export(t("tts.status.error").format(message=str(exc)))
            return

        if Path(output_path).suffix.lower() == ".wav":
            temp_path: Optional[str] = None
            try:
                temp_path = _make_export_temp_path(output_path)
                shutil.copyfile(source, temp_path)
                os.replace(temp_path, output_path)
            except OSError as exc:
                _safe_unlink(temp_path)
                self._abort_export(t("tts.status.error").format(message=str(exc)))
                return
            self._pending_export_path = None
            self._cleanup_export_source()
            self._invalidate_status_clear()
            self._show_transient(t("tts.status.export_done"), "success")
            self._update_controls()
            return
        self._start_export_process(source)

    def _start_export_process(self, input_wav: str) -> None:
        output_path = self._pending_export_path
        ffmpeg_path = _find_ffmpeg()
        if not output_path or not ffmpeg_path:
            self._abort_export(t("tts.status.export_ffmpeg_missing"))
            return

        export_temp_path: Optional[str] = None
        try:
            export_temp_path = _make_export_temp_path(output_path)
            program, args = _build_ffmpeg_export_command(input_wav, export_temp_path, ffmpeg_path=ffmpeg_path)
        except ValueError:
            _safe_unlink(export_temp_path)
            self._abort_export(t("tts.status.export_format_unsupported"))
            return
        except OSError as exc:
            _safe_unlink(export_temp_path)
            self._abort_export(t("tts.status.error").format(message=str(exc)))
            return

        self._cleanup_export_temp()
        self._export_temp_path = export_temp_path
        export_proc = QProcess(self)
        export_proc.setProgram(program)
        export_proc.setArguments(args)
        export_proc.finished.connect(self._on_export_finished)
        export_proc.errorOccurred.connect(self._on_export_error)
        self._export_proc = export_proc
        self._invalidate_status_clear()
        self._update_status()
        self._update_controls()
        export_proc.start()

    def _abort_export(self, status_text: str) -> None:
        self._invalidate_status_clear()
        self._kill_export_process()
        self._cleanup_export_temp()
        self._cleanup_export_source()
        self._pending_export_path = None
        _set_status(self._status_label, status_text, "error")
        self._update_controls()
        self._schedule_status_clear(4000)

    @pyqtSlot(int, QProcess.ExitStatus)
    def _on_export_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        proc = self._export_proc
        export_temp_path = self._export_temp_path
        output_path = self._pending_export_path
        self._export_proc = None
        self._pending_export_path = None
        if exit_status == QProcess.ExitStatus.NormalExit and exit_code == 0 and export_temp_path and output_path:
            try:
                os.replace(export_temp_path, output_path)
                self._export_temp_path = None
                self._invalidate_status_clear()
                self._show_transient(t("tts.status.export_done"), "success")
            except OSError as exc:
                self._invalidate_status_clear()
                _set_status(self._status_label, t("tts.status.error").format(message=str(exc)), "error")
                self._cleanup_export_temp()
        else:
            stderr = ""
            if proc is not None:
                stderr = bytes(proc.readAllStandardError()).decode("utf-8", "replace").strip()
            lines = stderr.splitlines()
            msg = lines[-1] if lines else f"Exit {exit_code}"
            self._invalidate_status_clear()
            _set_status(self._status_label, t("tts.status.error").format(message=msg), "error")
            self._cleanup_export_temp()
        if proc is not None:
            proc.deleteLater()
        self._cleanup_export_source()
        self._update_controls()
        if not self._is_active() and not self._transient and self._status_label.property("status") != "error":
            self._update_status()

    @pyqtSlot(QProcess.ProcessError)
    def _on_export_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self._abort_export(t("tts.status.export_ffmpeg_missing"))
        else:
            self._abort_export(t("tts.status.error").format(message=error.name))

    def _kill_export_process(self) -> None:
        proc = self._export_proc
        self._export_proc = None
        if proc is None:
            return
        for sig in (proc.finished, proc.errorOccurred):
            try:
                sig.disconnect()
            except TypeError:
                pass
        if proc.state() != QProcess.ProcessState.NotRunning:
            proc.terminate()
            if not proc.waitForFinished(500):
                proc.kill()
                proc.waitForFinished(500)
        proc.deleteLater()

    def _cleanup_export_temp(self) -> None:
        _safe_unlink(self._export_temp_path)
        self._export_temp_path = None

    def _cleanup_export_source(self) -> None:
        # Only the concatenated temp file; cached segments stay for reuse.
        _safe_unlink(self._export_source_temp)
        self._export_source_temp = None

    # ------------------------------------------------------------ piper setup
    def _setup_needed(self) -> bool:
        return (
            self._current_provider() == "piper"
            and (not self._piper_path or not list_voices())
        )

    def _setup_running(self) -> bool:
        return self._setup_thread is not None and self._setup_thread.isRunning()

    def _refresh_setup_button(self) -> None:
        if not hasattr(self, "_btn_setup"):
            return
        if self._setup_running():
            self._btn_setup.setText(t("tts.setup.cancel"))
            self._btn_setup.show()
        else:
            self._btn_setup.setText(t("tts.setup.button"))
            self._btn_setup.setVisible(self._setup_needed())

    def _on_setup_clicked(self) -> None:
        if self._setup_running():
            if self._setup_worker is not None:
                self._setup_worker.request_cancel()
            return
        voice = tts_installer.DEFAULT_VOICE
        answer = QMessageBox.question(
            self,
            t("tts.setup.confirm_title"),
            t("tts.setup.confirm_message").format(voice=voice.label, mb=voice.approx_mb, dir=str(VOICES_DIR)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        worker = _PiperSetupWorker()
        thread = QThread()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(self._on_setup_progress)
        worker.succeeded.connect(self._on_setup_succeeded)
        worker.failed.connect(self._on_setup_failed)
        worker.cancelled.connect(self._on_setup_cancelled)
        worker.finished.connect(thread.quit)
        thread.finished.connect(self._on_setup_thread_finished)
        self._setup_worker, self._setup_thread = worker, thread
        self._progress.setRange(0, 0)
        self._progress.show()
        _set_status(self._status_label, t("tts.setup.running"), None)
        self._refresh_setup_button()
        thread.start()

    def _on_setup_progress(self, step: str, done: int, total: int) -> None:
        if total:
            self._progress.setRange(0, total)
            self._progress.setValue(done)
            text = t("tts.setup.downloading").format(name=step, done=done // 1048576, total=total // 1048576)
        else:
            self._progress.setRange(0, 0)
            text = t("tts.setup.running")
        _set_status(self._status_label, text, None)

    def _on_setup_succeeded(self) -> None:
        self._piper_path = _find_piper()
        self._populate_voices_after_setup()
        _set_status(self._status_label, t("tts.setup.done"), "success")

    def _on_setup_failed(self, message: str) -> None:
        _set_status(self._status_label, t("tts.setup.failed").format(error=message), "error")

    def _on_setup_cancelled(self) -> None:
        _set_status(self._status_label, t("tts.setup.cancelled"), None)

    def _on_setup_thread_finished(self) -> None:
        thread = self._setup_thread
        self._setup_thread = None
        self._setup_worker = None
        if thread is not None:
            thread.deleteLater()
        self._progress.hide()
        self._refresh_setup_button()
        self._update_controls()

    def _populate_voices_after_setup(self) -> None:
        self._on_provider_changed(self._provider_combo.currentIndex())

    def _cancel_setup(self) -> None:
        if self._setup_worker is not None:
            self._setup_worker.request_cancel()
        thread = self._setup_thread
        if thread is not None and thread.isRunning():
            # Keep the QThread referenced until it ends; destroying it while running aborts the app.
            self._detached_threads.append(thread)
            thread.finished.connect(lambda t_=thread: self._detached_threads.remove(t_) if t_ in self._detached_threads else None)

    # ------------------------------------------------------------ lifecycle
    def _shutdown_playback(self) -> None:
        """Stops processes and detaches the synthesis thread. Idempotent."""
        self._plan_timer.stop()
        self._cancel_setup()
        self._cache.unpin(self._pinned_keys)
        self._pinned_keys = []
        self._player.stop()
        self._detach_synth_thread()
        self._kill_export_process()
        self._cleanup_export_temp()
        self._cleanup_export_source()
        self._pending_export_path = None

    def done(self, result: int) -> None:
        # accept()/reject() (close button, Esc) go through done() without a
        # closeEvent. The owner releases the dialog on 'finished'; a running
        # child QThread would then abort the app via qFatal.
        self._shutdown_playback()
        super().done(result)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._shutdown_playback()
        super().closeEvent(event)
