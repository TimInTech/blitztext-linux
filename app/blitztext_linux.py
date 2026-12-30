#!/usr/bin/env python3
"""BlitztextLinux main application.

Combines system tray operations, settings UI, and hotkey actions using evdev,
Parec, Whisper, and OpenAI.
"""

from __future__ import annotations

import logging
import os
import signal
import sys
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QObject, Qt, QThread, QTimer, QThreadPool, QRunnable, QUrl, pyqtSignal, pyqtSlot
from PyQt6.QtGui import (
    QAction, QActionGroup, QBrush, QColor, QDesktopServices, QIcon, QPainter, QPen, QPixmap,
)
from PyQt6.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget,
    QButtonGroup, QGridLayout, QFormLayout, QComboBox, QLineEdit, QCheckBox, QPlainTextEdit,
    QPushButton, QDialogButtonBox, QLabel, QMessageBox, QMenu, QSystemTrayIcon, QStyle,
    QListWidget, QScrollArea, QFrame, QInputDialog,
)

# Make project importable when running directly
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from app.agent_ui import AgentDialog, AgentSettings
from app.config import (
    Config,
    DEFAULTS,
    DEFAULT_LLM_PROVIDER_MODELS,
    VALID_HOTKEY_KEYS,
    normalize_llm_api_key_env,
    validate_llm_provider_settings,
)
from app.llm_service import LLMService, WorkflowType, LLM_WORKFLOWS, sanitize_external_error
from app.writing_presets import (
    CUSTOM_PRESET_KEY,
    WRITING_PRESET_KEYS,
    get_preset,
)
from app.hotkey_service import HotkeyWorker, hotkey_display_name
from app.audio_recorder import AudioRecorder, AudioRecorderError
from app.transcribe import transcribe
from app.transcript_cleanup import clean_transcript
from app.paste_service import PasteService
from app import focus_service, media_control, secret_store
from app.desktop_entry import DESKTOP_FILE_NAME, ensure_desktop_entry
from app.dictation_cache import DictationCache
from app.feature_settings import FeatureSettings
from app.note_collections import sanitize_name, store_from_settings
from app.collections_window import CollectionsSettingsSection, CollectionsWindow
from app.history_panel import HistoryPanel
from app.compose_window import ComposeWindow
from app.prompt_window import PromptWindow
from app.tts_window import TtsWindow
from app.main_window import MainWindow
from app.single_instance import SingleInstance
from app.snippet_menu import SnippetMenu
from app.transfer_dialog import export_file, import_file
from app.i18n import LANGUAGES, LANGUAGE_DISPLAY_NAMES, set_language, t, tq
from app import notify as notify_service
from app import theme
from app import __version__ as APP_VERSION

# Set up module logger
logger = logging.getLogger("blitztext.main")

_WORKER_ERROR_LOG_PREFIX = "Worker error: "
_MAX_ERROR_LOG_LENGTH = 240


def _configure_qt_platform(always_on_top: bool = False) -> None:
    """Prefer native Wayland when a Wayland session is available.

    Native Wayland has no protocol for "always on top", so the hint is ignored
    there. With ``always_on_top`` the app runs through XWayland (xcb) instead,
    where the window manager honours it.
    """
    if os.environ.get("QT_QPA_PLATFORM"):
        return
    if always_on_top and os.environ.get("DISPLAY"):
        os.environ["QT_QPA_PLATFORM"] = "xcb"
        return
    if _wayland_display_available(os.environ.get("WAYLAND_DISPLAY")):
        os.environ["QT_QPA_PLATFORM"] = "wayland"


def _wayland_display_available(display_name: Optional[str]) -> bool:
    """Return True when WAYLAND_DISPLAY points to an existing socket path."""
    if not display_name:
        return False

    if os.path.isabs(display_name):
        return os.path.exists(display_name)

    runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime_dir:
        return False

    return os.path.exists(os.path.join(runtime_dir, display_name))


def _infer_wayland_display() -> Optional[str]:
    """Infer a Wayland socket name from XDG_RUNTIME_DIR when env import lagged."""
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime_dir or not os.path.isdir(runtime_dir):
        return None

    candidates = []
    try:
        for name in os.listdir(runtime_dir):
            if name.startswith("wayland-") and os.path.exists(os.path.join(runtime_dir, name)):
                candidates.append(name)
    except OSError:
        return None

    return sorted(candidates)[0] if candidates else None


def _is_hotkey_device_access_error(err_msg: str) -> bool:
    """Return True for hotkey startup errors that can fall back to GUI/tray."""
    text = err_msg.casefold()
    return any(marker in text for marker in ("tastatur", "input", "evdev", "flatpak", "/dev/input", "/dev/uinput"))


def _require_display_environment() -> None:
    """Exit before QApplication when no GUI session variables are present."""
    if os.environ.get("QT_QPA_PLATFORM", "").split(":")[0] in ("offscreen", "minimal"):
        return

    if _wayland_display_available(os.environ.get("WAYLAND_DISPLAY")):
        return

    if os.environ.get("DISPLAY"):
        if os.environ.get("WAYLAND_DISPLAY"):
            print(
                "Warning: WAYLAND_DISPLAY is not usable; falling back to DISPLAY.",
                file=sys.stderr,
                flush=True,
            )
            os.environ.pop("WAYLAND_DISPLAY", None)
        return

    inferred_wayland = _infer_wayland_display()
    if inferred_wayland:
        os.environ["WAYLAND_DISPLAY"] = inferred_wayland
        return

    print("ERROR: No usable display environment set. Exiting.", file=sys.stderr, flush=True)
    sys.exit(1)


class FormScrollArea(QScrollArea):
    """Scroll area for settings tabs.

    Mit ``setWidgetResizable(True)`` würde Qt das innere Formular auf jede
    Höhe zwischen ``minimumSizeHint`` und ``sizeHint`` stauchen. Da die
    Hilfe-Labels Wortumbruch nutzen, ist ihre Minimalhöhe viel kleiner als
    die tatsächlich benötigte Höhe – dadurch überlappen die Zeilen, sobald
    das Fenster knapp zu klein für die volle Höhe ist. Wir erzwingen daher
    als Mindesthöhe stets die für die aktuelle Breite nötige Höhe, sodass
    bei Platzmangel sauber gescrollt statt gequetscht wird.
    """

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        content = self.widget()
        if content is not None:
            needed = content.heightForWidth(self.viewport().width())
            if needed > 0 and content.minimumHeight() != needed:
                content.setMinimumHeight(needed)


def create_help_label(text: str) -> QLabel:
    """Create a styled small help label for config fields."""
    label = QLabel(text)
    label.setProperty("fieldHelp", True)
    label.setProperty("role", "secondary")
    label.setWordWrap(True)
    return label


def _apply_window_icon(window: QWidget) -> None:
    """Set the branded window icon; failures are purely cosmetic and ignored."""
    try:
        window.setWindowIcon(theme.create_app_icon())
    except Exception:  # pragma: no cover - purely cosmetic
        pass


def _parked_env(config, remembered: dict, parked_provider: str, selected: str) -> str:
    """Key variable name to park for a provider that is not the one being saved."""
    if selected == parked_provider:
        return ""
    if parked_provider in remembered:
        value = remembered[parked_provider]
    elif config.llm_provider == parked_provider:
        value = config.openai_api_key_env
    else:
        value = getattr(config, f"{parked_provider}_provider_key_env")
    default = DEFAULTS["openai_api_key_env"] if parked_provider == "openai" else "OPENROUTER_API_KEY"
    return "" if value == default else value


# Key variable shown for a provider that has none stored yet; custom must be typed.
_PROVIDER_DEFAULT_KEY_ENV = {"openai": DEFAULTS["openai_api_key_env"], "openrouter": "OPENROUTER_API_KEY"}


class _ProviderTestSignals(QObject):
    finished = pyqtSignal(bool)


class _ProviderTest(QRunnable):
    """Use the existing chat path with fixed inputs and never expose the reply."""

    def __init__(self, draft: Config, api_key: str):
        super().__init__()
        self.signals = _ProviderTestSignals()
        self.draft = draft
        self.api_key = api_key

    def run(self):
        try:
            service = LLMService(
                api_key=self.api_key,
                api_key_env=self.draft.openai_api_key_env,
                base_url=self.draft.llm_base_url, model=self.draft.llm_model,
            )
            ok = bool(service.rewrite_raw("Reply with OK.", "Test"))
        except Exception:
            ok = False
        self.signals.finished.emit(ok)


def _provider_draft(dialog) -> Config:
    """Validate the same provider, endpoint and key variable for Test and Save."""
    provider, url = validate_llm_provider_settings(
        dialog.combo_llm_provider.currentData(), dialog.edit_base_url.text()
    )
    env = normalize_llm_api_key_env(dialog.edit_api_key_env.text())
    if provider != "openai" and env == DEFAULTS["openai_api_key_env"]:
        raise ValueError(t("settings.api_key.external"))
    draft = deepcopy(dialog.config)
    draft.llm_provider = provider
    draft.llm_base_url = url
    draft.openai_api_key_env = env
    draft.llm_model = dialog.edit_llm_model.text().strip()
    return draft


class SettingsDialog(QDialog):
    """Settings dialog for configuring BlitztextLinux."""

    def __init__(self, config: Config, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("appDialog")
        self.config = config
        self.setWindowTitle(t("settings.window_title"))
        self.resize(520, 430)
        self.init_ui()

    @staticmethod
    def _scrollable(content: QWidget) -> QScrollArea:
        """Wrap a tab page so long forms scroll instead of overflowing the dialog."""
        scroll = FormScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        return scroll

    def init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Tabs
        self.tabs = QTabWidget()

        # Tab 1: Whisper & Audio
        tab_whisper = QWidget()
        form_whisper = QFormLayout(tab_whisper)
        form_whisper.setSpacing(10)
        form_whisper.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

        self.combo_backend = QComboBox()
        self.combo_backend.setAccessibleName(t("settings.transcription_backend.label"))
        self.combo_backend.addItems(["openai-whisper", "faster-whisper", "openrouter", "openai-cloud"])
        self.combo_backend.setCurrentText(self.config.backend)

        self.models = QButtonGroup(self)
        grid = QGridLayout()
        grid.setSpacing(5)
        for index, name in enumerate(("tiny", "base", "small", "medium",
                                      "large", "large-v2", "large-v3", "large-v3-turbo")):
            button = QPushButton(name)
            button.setObjectName("whisperModel")
            button.setCheckable(True)
            button.setAutoDefault(False)
            button.setChecked(name == self.config.model)
            button.setAccessibleName(t("settings.model_name").format(model=name))
            button.setToolTip(f'{t("settings.whisper_model.info." + name)}\n{t("settings.whisper_model.help")}')
            self.models.addButton(button)
            grid.addWidget(button, index // 4, index % 4)

        self.edit_language = QLineEdit()
        self.edit_language.setText(self.config.language)
        self.edit_language.setPlaceholderText("de, en, auto...")

        self.edit_audio_device = QLineEdit()
        self.edit_audio_device.setText(self.config.audio_device)
        self.edit_audio_device.setPlaceholderText("@DEFAULT_SOURCE@")

        self.combo_hotkey_mode = QComboBox()
        self.combo_hotkey_mode.addItems(["toggle", "hold"])
        self.combo_hotkey_mode.setCurrentText(self.config.hotkey_mode)

        self.combo_transcription_key = QComboBox()
        self.combo_transcription_key.addItems(sorted(VALID_HOTKEY_KEYS))
        self.combo_transcription_key.setCurrentText(self.config.transcription_hotkey)

        form_whisper.addRow(t("settings.transcription_backend.label"), self.combo_backend)
        self.backend_hint = create_help_label("")
        form_whisper.addRow(self.backend_hint)
        self.combo_backend.currentTextChanged.connect(self._refresh_backend_hint)
        self._refresh_backend_hint()
        form_whisper.addRow(QLabel(t("settings.whisper_model.label")))
        form_whisper.addRow(grid)
        form_whisper.addRow(t("settings.language.label"), self.edit_language)
        form_whisper.addRow(create_help_label(t("settings.language.help")))

        form_whisper.addRow(t("settings.audio_device.label"), self.edit_audio_device)
        form_whisper.addRow(create_help_label(t("settings.audio_device.help")))

        form_whisper.addRow(t("settings.hotkey_mode.label"), self.combo_hotkey_mode)
        form_whisper.addRow(create_help_label(t("settings.hotkey_mode.help")))

        form_whisper.addRow(t("settings.record_key.label"), self.combo_transcription_key)
        form_whisper.addRow(create_help_label(t("settings.record_key.help")))

        self.tabs.addTab(self._scrollable(tab_whisper), tq("settings.tab.speech"))

        # Tab 2: LLM (KI)
        tab_llm = QWidget()
        form_llm = QFormLayout(tab_llm)
        form_llm.setSpacing(10)
        form_llm.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

        self.edit_api_key_env = QLineEdit()
        self.edit_api_key_env.setText(self.config.openai_api_key_env)
        self.edit_api_key_env.setPlaceholderText("OPENAI_API_KEY")
        self.edit_api_key_env.textChanged.connect(lambda *_: self._refresh_api_key_status())
        self.edit_api_key_env.textChanged.connect(self._move_pasted_key)
        # The key itself: stored in secrets.env on save, never in config.json.
        self.edit_api_key_value = QLineEdit()
        self.edit_api_key_value.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit_api_key_value.setPlaceholderText(t("settings.api_key.paste"))
        self.edit_api_key_value.setAccessibleName(t("settings.api_key.label"))
        self.edit_api_key_value.textChanged.connect(lambda *_: self._refresh_api_key_status())
        self.btn_show_key = QPushButton(t("settings.api_key.show"))
        self.btn_show_key.setCheckable(True)
        self.btn_show_key.setAutoDefault(False)
        self.btn_show_key.toggled.connect(self._toggle_key_visibility)
        key_row = QHBoxLayout()
        key_row.addWidget(self.edit_api_key_value, 1)
        key_row.addWidget(self.btn_show_key)
        # Key variable last used per provider, so a switch never carries one provider's
        # variable over to another and switching back restores what the user typed.
        self._urls = {self.config.llm_provider: self.config.llm_base_url}
        self._selected_provider = self.config.llm_provider
        self._env_by_provider = {self._selected_provider: self.config.openai_api_key_env}
        if self._selected_provider != "openai" and self.config.openai_provider_key_env:
            self._env_by_provider["openai"] = self.config.openai_provider_key_env
        if self._selected_provider != "openrouter" and self.config.openrouter_provider_key_env:
            self._env_by_provider["openrouter"] = self.config.openrouter_provider_key_env
        self._model_by_provider = {self.config.llm_provider: self.config.llm_model}
        if self.config.llm_provider != "openai" and self.config.openai_provider_model:
            self._model_by_provider["openai"] = self.config.openai_provider_model
        if self.config.llm_provider != "openrouter" and self.config.openrouter_provider_model:
            self._model_by_provider["openrouter"] = self.config.openrouter_provider_model

        self.lbl_api_key_status = QLabel()
        self.lbl_api_key_status.setWordWrap(True)

        api_key_layout = QVBoxLayout()
        api_key_layout.addWidget(self.edit_api_key_env)
        api_key_layout.addWidget(self.lbl_api_key_status)
        if self.config.has_legacy_openai_api_key:
            self.lbl_legacy_api_key_notice = QLabel(
                t("settings.api_key.legacy_notice")
            )
            self.lbl_legacy_api_key_notice.setWordWrap(True)
            self.lbl_legacy_api_key_notice.setProperty("status", "warning")
            api_key_layout.addWidget(self.lbl_legacy_api_key_notice)
        else:
            self.lbl_legacy_api_key_notice = None

        self.combo_llm_provider = QComboBox()
        self.combo_llm_provider.setAccessibleName(t("settings.llm_provider.label"))
        self.combo_llm_provider.addItem(t("mainwindow.provider.openai"), "openai")
        self.combo_llm_provider.addItem(t("mainwindow.provider.openrouter"), "openrouter")
        self.combo_llm_provider.addItem(t("settings.llm_provider.custom_endpoint"), "custom")
        provider_index = self.combo_llm_provider.findData(self.config.llm_provider)
        self.combo_llm_provider.setCurrentIndex(provider_index if provider_index >= 0 else 0)
        self.combo_llm_provider.currentIndexChanged.connect(lambda *_: self._on_llm_provider_changed())

        self._refresh_api_key_status()
        self.edit_base_url = QLineEdit()
        self.edit_base_url.setText(self.config.llm_base_url)
        if self.config.llm_provider == "openai":
            self.edit_base_url.setPlaceholderText(t("settings.base_url.default"))
        self.edit_base_url.setEnabled(self.config.llm_provider != "openai")
        base_url_layout = QVBoxLayout()
        base_url_layout.addWidget(self.edit_base_url)
        if self.config.has_unsafe_llm_base_url:
            self.lbl_unsafe_llm_base_url_notice = QLabel(
                t("settings.base_url.unsafe_legacy_notice")
            )
            self.lbl_unsafe_llm_base_url_notice.setWordWrap(True)
            self.lbl_unsafe_llm_base_url_notice.setProperty("status", "warning")
            base_url_layout.addWidget(self.lbl_unsafe_llm_base_url_notice)
        else:
            self.lbl_unsafe_llm_base_url_notice = None

        self.edit_llm_model = QLineEdit()
        self.edit_llm_model.setText(self.config.llm_model)
        self.edit_llm_model.setPlaceholderText(DEFAULTS["llm_model"])

        self.combo_tone = QComboBox()
        for value in ("locker", "neutral", "formal"):
            self.combo_tone.addItem(t(f"tone.{value}"), value)
        tone_index = self.combo_tone.findData(self.config.text_improver_tone)
        if tone_index < 0:
            tone_index = self.combo_tone.findData("neutral")
        self.combo_tone.setCurrentIndex(tone_index if tone_index >= 0 else 0)

        self.combo_writing_preset = QComboBox()
        for key in WRITING_PRESET_KEYS:
            if key == CUSTOM_PRESET_KEY:
                self.combo_writing_preset.insertSeparator(
                    self.combo_writing_preset.count()
                )
            self.combo_writing_preset.addItem(t(f"preset.{key}.name"), key)
        selected_preset = self.combo_writing_preset.findData(
            self.config.writing_preset
        )
        self.combo_writing_preset.setCurrentIndex(
            selected_preset if selected_preset >= 0 else 0
        )

        self.edit_compose_custom_preset = QPlainTextEdit()
        self.edit_compose_custom_preset.setPlainText(self.config.compose_custom_preset_text)
        self.edit_compose_custom_preset.setPlaceholderText(t("settings.compose_custom_preset.placeholder"))
        self.edit_compose_custom_preset.setMinimumHeight(60)
        self.edit_compose_custom_preset.setMaximumHeight(110)

        self.combo_emoji = QComboBox()
        for density, label_key in (
            ("wenig", "settings.emoji_density.low"),
            ("mittel", "settings.emoji_density.medium"),
            ("viel", "settings.emoji_density.high"),
        ):
            # The stored value stays language independent; only the caption is translated.
            self.combo_emoji.addItem(t(label_key), density)
        self.combo_emoji.setCurrentIndex(
            max(0, self.combo_emoji.findData(self.config.emoji_density))
        )

        self.edit_dampf_prompt = QPlainTextEdit()
        self.edit_dampf_prompt.setPlainText(self.config.dampf_system_prompt)
        self.edit_dampf_prompt.setPlaceholderText(t("settings.dampf_prompt.placeholder"))
        self.edit_dampf_prompt.setMinimumHeight(72)
        self.edit_dampf_prompt.setMaximumHeight(120)

        self.edit_custom_term = QLineEdit()
        self.edit_custom_term.setPlaceholderText(t("settings.custom_terms.placeholder"))
        self.edit_custom_term.returnPressed.connect(self._add_custom_term)
        self.list_custom_terms = QListWidget()
        self.list_custom_terms.addItems(self.config.custom_terms)
        self.list_custom_terms.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.list_custom_terms.setMaximumHeight(120)
        self.btn_add_custom_term = QPushButton(t("settings.custom_terms.add"))
        self.btn_add_custom_term.clicked.connect(self._add_custom_term)
        self.btn_remove_custom_term = QPushButton(t("settings.custom_terms.remove_selected"))
        self.btn_remove_custom_term.clicked.connect(self._remove_selected_custom_term)

        custom_terms_input_layout = QHBoxLayout()
        custom_terms_input_layout.addWidget(self.edit_custom_term)
        custom_terms_input_layout.addWidget(self.btn_add_custom_term)

        custom_terms_layout = QVBoxLayout()
        custom_terms_layout.addLayout(custom_terms_input_layout)
        custom_terms_layout.addWidget(self.list_custom_terms)
        custom_terms_layout.addWidget(self.btn_remove_custom_term)

        custom_terms_widget = QWidget()
        custom_terms_widget.setLayout(custom_terms_layout)

        self.test_button = QPushButton(t("settings.test.button"))
        self.test_button.setAutoDefault(False)
        self.test_button.clicked.connect(self._test_provider)
        self.test_status = create_help_label(t("settings.test.help"))
        test_row = QHBoxLayout()
        test_row.setSpacing(12)
        test_row.addWidget(self.test_button)
        test_row.addWidget(self.test_status, 1)
        self._testing = False
        for field in (self.edit_api_key_env, self.edit_api_key_value, self.edit_base_url, self.edit_llm_model):
            field.textChanged.connect(self._reset_test)
        self.combo_llm_provider.currentIndexChanged.connect(self._reset_test)

        form_llm.addRow(t("settings.llm_provider.label"), self.combo_llm_provider)
        form_llm.addRow(create_help_label(t("settings.llm_provider.help")))
        form_llm.addRow(t("settings.llm_model.label"), self.edit_llm_model)
        form_llm.addRow(create_help_label(t("settings.llm_model.help")))
        form_llm.addRow(t("settings.base_url.label"), base_url_layout)
        form_llm.addRow(create_help_label(t("settings.base_url.help")))
        form_llm.addRow(t("settings.api_key.label"), key_row)
        form_llm.addRow(t("settings.api_key_env.label"), api_key_layout)
        form_llm.addRow(test_row)
        form_llm.addRow(create_help_label(t("settings.api_key_env.help")))
        QWidget.setTabOrder(self.combo_llm_provider, self.edit_llm_model)
        QWidget.setTabOrder(self.edit_llm_model, self.edit_base_url)
        QWidget.setTabOrder(self.edit_base_url, self.edit_api_key_value)
        QWidget.setTabOrder(self.edit_api_key_value, self.btn_show_key)
        QWidget.setTabOrder(self.btn_show_key, self.edit_api_key_env)
        QWidget.setTabOrder(self.edit_api_key_env, self.test_button)
        form_llm.addRow(t("settings.tone.label"), self.combo_tone)
        QWidget.setTabOrder(self.test_button, self.combo_tone)
        self._llm_form = form_llm
        self.combo_writing_preset.currentIndexChanged.connect(self._update_settings_tone)
        form_llm.addRow(t("settings.writing_preset.label"), self.combo_writing_preset)
        form_llm.addRow(create_help_label(t("settings.writing_preset.help")))
        form_llm.addRow(t("compose.custom.label"), self.edit_compose_custom_preset)
        form_llm.addRow(create_help_label(t("compose.custom.settings_help")))
        form_llm.addRow(t("settings.emoji_density.label"), self.combo_emoji)

        form_llm.addRow(t("settings.dampf_prompt.label"), self.edit_dampf_prompt)
        form_llm.addRow(create_help_label(t("settings.dampf_prompt.help")))
        form_llm.addRow(t("settings.custom_terms.label"), custom_terms_widget)
        form_llm.addRow(create_help_label(t("settings.custom_terms.help")))
        self._update_settings_tone()

        self.tabs.addTab(self._scrollable(tab_llm), tq("settings.tab.workflows"))

        # Tab 3: Allgemein
        tab_general = QWidget()
        form_general = QFormLayout(tab_general)
        form_general.setSpacing(10)
        form_general.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

        self.check_autopaste = QCheckBox(t("settings.autopaste.label"))
        self.check_autopaste.setChecked(self.config.autopaste)
        form_general.addRow(self.check_autopaste)
        form_general.addRow(create_help_label(t("settings.autopaste.help")))

        self.check_always_on_top = QCheckBox(t("settings.always_on_top.label"))
        self.check_always_on_top.setChecked(self.config.always_on_top)
        form_general.addRow(self.check_always_on_top)
        form_general.addRow(create_help_label(t("settings.always_on_top.help")))

        self.edit_notes_folder = QLineEdit()
        self.edit_notes_folder.setText(self.config.notes_folder)
        self.edit_notes_folder.setPlaceholderText(str(Path.home() / "Blitztext-Notizen"))
        form_general.addRow(t("settings.notes_folder.label"), self.edit_notes_folder)
        form_general.addRow(create_help_label(t("settings.notes_folder.help")))

        self.collections_settings = CollectionsSettingsSection(self.config, tab_general)
        form_general.addRow(self.collections_settings)

        self.combo_history_size = QComboBox()
        self.combo_history_size.addItems(["10", "25", "50", "75", "100"])
        self.combo_history_size.setCurrentText(str(self.config.history_size))
        form_general.addRow(t("settings.history_size.label"), self.combo_history_size)
        form_general.addRow(create_help_label(t("settings.history_size.help")))

        self.combo_ui_language = QComboBox()
        for lang in LANGUAGES:
            self.combo_ui_language.addItem(LANGUAGE_DISPLAY_NAMES[lang], lang)
        ui_language_index = self.combo_ui_language.findData(self.config.ui_language)
        self.combo_ui_language.setCurrentIndex(ui_language_index if ui_language_index >= 0 else 0)
        form_general.addRow(t("settings.ui_language.label"), self.combo_ui_language)
        form_general.addRow(create_help_label(t("settings.ui_language.help")))

        self.edit_compose_signature = QPlainTextEdit()
        self.edit_compose_signature.setPlainText(self.config.compose_signature_text)
        self.edit_compose_signature.setMaximumHeight(80)
        form_general.addRow(t("settings.general.signature_label"), self.edit_compose_signature)

        self.check_compose_signature_auto_append = QCheckBox(t("settings.general.signature_auto_append"))
        self.check_compose_signature_auto_append.setChecked(self.config.compose_signature_auto_append)
        form_general.addRow(self.check_compose_signature_auto_append)

        transfer = QHBoxLayout()
        self.btn_export = QPushButton(t("transfer.export"))
        self.btn_import = QPushButton(t("transfer.import"))
        self.btn_export.clicked.connect(lambda: export_file(self, self.config))
        self.btn_import.clicked.connect(self._import_settings)
        transfer.addWidget(self.btn_export)
        transfer.addWidget(self.btn_import)
        form_general.addRow(transfer)
        form_general.addRow(create_help_label(t("transfer.help")))

        self.btn_open_config = QPushButton(t("settings.open_config.button"))
        self.btn_open_config.clicked.connect(self._open_config_file)
        form_general.addRow(self.btn_open_config)
        form_general.addRow(create_help_label(t("settings.open_config.help")))

        # Dezente Versionsanzeige ganz unten auf der letzten Einstellungsseite
        version_label = QLabel(t("settings.version").format(version=APP_VERSION))
        version_label.setProperty("role", "muted")
        version_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        form_general.addRow(version_label)

        self.tabs.addTab(self._scrollable(tab_general), tq("settings.tab.general"))

        from app.update_widget import UpdateWidget
        self.update_widget = UpdateWidget(self)
        self.tabs.addTab(self._scrollable(self.update_widget), t("updates.tab"))

        self.agent_settings = AgentSettings(self.config)
        self.agent_tab = self.tabs.addTab(self._scrollable(self.agent_settings), t("agent.tab"))
        theme.soft_shadow(self.tabs)
        layout.addWidget(self.tabs)

        def _target_widgets(item) -> list[QWidget]:
            if item is None:
                return []
            widget = item.widget()
            if widget is not None:
                layout = widget.layout()
                if layout is not None:
                    targets = [widget]
                    for i in range(layout.count()):
                        targets.extend(_target_widgets(layout.itemAt(i)))
                    return targets
                return [widget]
            layout = item.layout()
            if layout is not None:
                targets = []
                for i in range(layout.count()):
                    targets.extend(_target_widgets(layout.itemAt(i)))
                return targets
            return []

        # Put supplemental explanations on their fields, keeping forms short.
        # Security notices and the direct prompt-editor link remain visible.
        for form in (form_whisper, form_llm, form_general):
            form.setVerticalSpacing(8)
            form.setHorizontalSpacing(12)
            form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            for row in range(form.rowCount()):
                item = form.itemAt(row, QFormLayout.ItemRole.SpanningRole)
                help_label = item.widget() if item is not None else None
                if not isinstance(help_label, QLabel) or not help_label.property("fieldHelp"):
                    continue
                if help_label is self.backend_hint or help_label.text() in (
                    t("compose.custom.settings_help"), t("settings.api_key_env.help")
                ):
                    continue
                for role in (QFormLayout.ItemRole.LabelRole, QFormLayout.ItemRole.FieldRole):
                    previous = form.itemAt(row - 1, role) if row else None
                    for widget in _target_widgets(previous):
                        if widget.property("status") == "warning":
                            continue
                        widget.setToolTip(help_label.text())
                        widget.setAccessibleDescription(help_label.text())
                form.setRowVisible(row, False)

        # Dialog Button Box
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.save_button = button_box.button(QDialogButtonBox.StandardButton.Save)
        self.save_button.setText(t("button.save"))
        self.save_button.setObjectName("primaryAction")
        self.save_button.clicked.connect(self.save_settings)
        self.download_warning = create_help_label("")
        self.download_warning.setProperty("status", "warning")
        self.download_warning.hide()
        layout.addWidget(self.download_warning)
        self.confirm_button = button_box.addButton(
            t("settings.model.confirm"), QDialogButtonBox.ButtonRole.ActionRole
        )
        self.confirm_button.setObjectName("primaryAction")
        self.confirm_button.setAutoDefault(False)
        self.confirm_button.hide()
        self.confirm_button.clicked.connect(lambda: self.save_settings(confirm_download=True))
        self.models.buttonToggled.connect(self._refresh_download_warning)
        button_box.button(QDialogButtonBox.StandardButton.Cancel).setText(t("button.cancel"))
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def _refresh_backend_hint(self):
        cloud = self.combo_backend.currentText() in ("openrouter", "openai-cloud")
        self.backend_hint.setText(t("settings.backend.cloud" if cloud else "settings.backend.local"))

    def _needs_download_confirmation(self, model: str) -> bool:
        return model != self.config.model and model not in ("tiny", "base")

    def _refresh_download_warning(self):
        if self.models.checkedButton() is None:
            return
        model = self.models.checkedButton().text()
        warn = self._needs_download_confirmation(model)
        self.download_warning.setText(t("mainwindow.model.download.message").format(model=model))
        self.download_warning.setVisible(warn)
        self.save_button.setVisible(not warn)
        self.confirm_button.setVisible(warn)

    def _reset_test(self):
        self._test_changed = True
        self.test_status.setText(t("settings.test.help"))

    def _test_provider(self):
        if self._testing:
            return
        try:
            draft = _provider_draft(self)
        except ValueError:
            self.test_status.setText(t("settings.test.invalid"))
            return
        key = self.edit_api_key_value.text().strip() or draft.resolve_llm_api_key()
        if not key:
            self.test_status.setText(t("mainwindow.provider.no_key.title"))
            return
        try:
            key = secret_store.clean_value(key)
        except secret_store.SecretError:
            self.test_status.setText(t("settings.api_key.invalid"))
            return
        self._testing = True
        self._test_changed = False
        self.test_button.setEnabled(False)
        self.test_status.setText(t("settings.test.running"))
        job = _ProviderTest(draft, key)
        job.signals.finished.connect(self._test_finished)
        QThreadPool.globalInstance().start(job)

    @pyqtSlot(bool)
    def _test_finished(self, ok):
        self._testing = False
        self.test_button.setEnabled(True)
        if not self._test_changed:
            self.test_status.setText(t("settings.test.ok" if ok else "settings.test.failed"))

    def _update_settings_tone(self) -> None:
        """Expose the tone control only when the selected action needs it."""
        self._llm_form.setRowVisible(
            self.combo_tone, self.combo_writing_preset.currentData() == "change_tone"
        )

    def _toggle_key_visibility(self, shown: bool) -> None:
        self.edit_api_key_value.setEchoMode(
            QLineEdit.EchoMode.Normal if shown else QLineEdit.EchoMode.Password
        )
        self.btn_show_key.setText(t("settings.api_key.hide" if shown else "settings.api_key.show"))

    def _move_pasted_key(self, text: str) -> None:
        """A key pasted into the variable-name field belongs in the key field."""
        if not secret_store.looks_like_key(text):
            return
        self.edit_api_key_value.setText(text.strip())
        provider = self.combo_llm_provider.currentData()
        self.edit_api_key_env.blockSignals(True)
        self.edit_api_key_env.setText(
            self._env_by_provider.get(provider) or _PROVIDER_DEFAULT_KEY_ENV.get(provider, "")
        )
        self.edit_api_key_env.blockSignals(False)
        self._refresh_api_key_status()

    def _refresh_api_key_status(self) -> None:
        if self.edit_api_key_value.text().strip():
            self.lbl_api_key_status.setText(t("settings.api_key.pending"))
            theme.set_status_role(self.lbl_api_key_status, "success")
            return
        env_name = self.edit_api_key_env.text().strip() or DEFAULTS["openai_api_key_env"]
        if not self.edit_api_key_env.text().strip() and self.combo_llm_provider.currentData() != "openai":
            self.lbl_api_key_status.setText(t("settings.api_key.external"))
            theme.set_status_role(self.lbl_api_key_status, "warning")
            return
        env_value = os.environ.get(env_name, "").strip()
        status = t(
            "settings.api_key.status_set" if env_value else "settings.api_key.status_unset"
        )
        self.lbl_api_key_status.setText(
            t("settings.api_key.status").format(status=status, env_name=env_name)
        )
        theme.set_status_role(
            self.lbl_api_key_status, "success" if env_value else "warning"
        )

    def _on_llm_provider_changed(self) -> None:
        provider = self.combo_llm_provider.currentData()
        previous = self._selected_provider
        self._env_by_provider[previous] = self.edit_api_key_env.text().strip()
        self._model_by_provider[previous] = self.edit_llm_model.text().strip()
        self._urls[previous] = self.edit_base_url.text().strip()
        self._selected_provider = provider
        self.edit_llm_model.setText(
            self._model_by_provider.get(provider) or DEFAULT_LLM_PROVIDER_MODELS.get(provider, "")
        )
        self.edit_api_key_env.setText(
            self._env_by_provider.get(provider) or _PROVIDER_DEFAULT_KEY_ENV.get(provider, "")
        )
        # Never pair the previous provider's URL with a different key.
        default_url = "https://openrouter.ai/api/v1" if provider == "openrouter" else ""
        self.edit_base_url.setText("" if provider == "openai" else self._urls.get(provider) or default_url)
        self.edit_base_url.setPlaceholderText(t("settings.base_url.default") if provider == "openai" else "")
        self.edit_base_url.setEnabled(provider != "openai")
        self._refresh_api_key_status()

    def _open_config_file(self) -> None:
        """Open the config.json in the desktop's default editor.

        Falls die Datei noch nie gespeichert wurde oder noch ein Legacy-API-Key
        im Speicher hängt, wird sie zuvor über die bestehende, atomare
        ``config.save()``-Logik (0o600) angelegt bzw. bereinigt.
        """
        try:
            if (not self.config.config_file.is_file()) or self.config.has_legacy_openai_api_key:
                self.config.save()
            opened = QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(self.config.config_file)))
            if not opened:
                QMessageBox.warning(
                    self,
                    t("settings.open_config.warning_title"),
                    t("settings.open_config.warning_message").format(path=self.config.config_file),
                )
        except Exception as e:
            QMessageBox.critical(
                self,
                t("settings.open_config.error_title"),
                t("settings.open_config.error_message").format(error=e),
            )

    def _collect_custom_terms(self) -> list[str]:
        terms: list[str] = []
        seen: set[str] = set()
        for index in range(self.list_custom_terms.count()):
            item = self.list_custom_terms.item(index)
            if item is None:
                continue
            term = item.text().strip()
            if not term or term in seen:
                continue
            seen.add(term)
            terms.append(term)
        return terms

    def _add_custom_term(self) -> None:
        term = self.edit_custom_term.text().strip()
        if not term:
            self.edit_custom_term.clear()
            return
        if term not in self._collect_custom_terms():
            self.list_custom_terms.addItem(term)
        self.edit_custom_term.clear()
        self.edit_custom_term.setFocus()

    def _remove_selected_custom_term(self) -> None:
        for item in self.list_custom_terms.selectedItems():
            row = self.list_custom_terms.row(item)
            self.list_custom_terms.takeItem(row)

    def _restore_provider(self):
        self.combo_llm_provider.setCurrentIndex(self.combo_llm_provider.findData(self.config.llm_provider))
        self.edit_base_url.setText(self.config.llm_base_url)
        self.edit_api_key_env.setText(self.config.openai_api_key_env)
        self.edit_llm_model.setText(self.config.llm_model)

    def _import_settings(self) -> None:
        if import_file(self, self.config):
            # The imported draft is already saved. Do not write stale form fields.
            self.accept()

    def save_settings(self, *, confirm_download=False) -> None:
        try:
            model = self.models.checkedButton().text()
            if self._needs_download_confirmation(model) and not confirm_download:
                self._refresh_download_warning()
                return
            draft = _provider_draft(self)
            provider = draft.llm_provider
            typed_key = self.edit_api_key_value.text().strip()
            if typed_key:
                # Store the key first so the provider switch below sees it.
                secret_store.write_secret(draft.openai_api_key_env, typed_key, self.config.config_dir)
                self.edit_api_key_value.clear()
            if provider != self.config.llm_provider and not draft.resolve_llm_api_key():
                self.tabs.setCurrentIndex(1)
                self._restore_provider()
                QMessageBox.warning(
                    self, t("mainwindow.provider.no_key.title"),
                    t("mainwindow.provider.no_key.message").format(env=draft.openai_api_key_env),
                )
                self.combo_llm_provider.setFocus()
                return
            draft.model = model
            draft.backend = self.combo_backend.currentText()
            draft.language = self.edit_language.text().strip()
            draft.audio_device = self.edit_audio_device.text().strip()
            draft.hotkey_mode = self.combo_hotkey_mode.currentText()
            draft.transcription_hotkey = self.combo_transcription_key.currentText()

            remembered = getattr(self, "_env_by_provider", {})
            draft.openai_provider_key_env = _parked_env(self.config, remembered, "openai", provider)
            draft.openrouter_provider_key_env = _parked_env(
                self.config, remembered, "openrouter", provider)
            remembered_models = getattr(self, "_model_by_provider", {})
            draft.openai_provider_model = (
                "" if provider == "openai" else remembered_models.get("openai", "")
            )
            draft.openrouter_provider_model = (
                "" if provider == "openrouter" else remembered_models.get("openrouter", "")
            )
            draft.text_improver_tone = self.combo_tone.currentData()
            draft.writing_preset = self.combo_writing_preset.currentData()
            draft.compose_custom_preset_text = self.edit_compose_custom_preset.toPlainText()
            draft.emoji_density = self.combo_emoji.currentData()
            draft.dampf_system_prompt = self.edit_dampf_prompt.toPlainText().strip()
            draft.custom_terms = self._collect_custom_terms()

            draft.autopaste = self.check_autopaste.isChecked()
            draft.always_on_top = self.check_always_on_top.isChecked()
            draft.notes_folder = self.edit_notes_folder.text().strip()
            draft.history_size = int(self.combo_history_size.currentText())
            draft.ui_language = self.combo_ui_language.currentData()
            draft.compose_signature_text = self.edit_compose_signature.toPlainText()
            draft.compose_signature_auto_append = self.check_compose_signature_auto_append.isChecked()

            if hasattr(self, "agent_settings"):
                self.agent_settings.apply_to(draft)
            collections_settings = getattr(self, "collections_settings", None)
            if collections_settings is not None:
                collections_error = collections_settings.validate()
                if collections_error:
                    self.tabs.setCurrentIndex(2)
                    QMessageBox.warning(self, t("collection.settings.group"), collections_error)
                    return
                collections_settings.apply_to(draft)

            self.config.save_settings_from(draft)
            self.accept()
        except Exception as e:
            if self.combo_llm_provider.currentData() != self.config.llm_provider:
                self._restore_provider()
            for button in self.models.buttons():
                if button.text() == self.config.model:
                    button.setChecked(True)
                    self._refresh_download_warning()
                    break
            QMessageBox.critical(
                self,
                t("settings.save_error.title"),
                t("settings.save_error.message").format(error=e),
            )


def _resume_media(app) -> None:
    """Resume exactly the players paused at recording start (works on partial test doubles)."""
    players = getattr(app, "_paused_players", None) or []
    app._paused_players = []
    if players:
        media_control.resume(players)


class _WorkerSignals(QObject):
    """Signals for background transcription/rewrite tasks."""
    status_changed = pyqtSignal(str)  # "transcribing" | "rewriting"
    recognized = pyqtSignal(str)
    result = pyqtSignal(str)
    no_speech = pyqtSignal()
    error = pyqtSignal(str)
    finished = pyqtSignal(object)
    recording_cached = pyqtSignal(str, str)


class _TranscribeWorker(QRunnable):
    """Task worker running Whisper transcription and LLM rewrite asynchronously."""

    def __init__(
        self,
        wav_file: Path,
        model: str,
        language: str,
        backend: str,
        workflow: WorkflowType,
        llm_service: LLMService,
        autopaste: bool,
        paste_service: PasteService,
        custom_terms: Optional[list[str]] = None,
        route_to_compose: bool = False,
        skip_llm: bool = False,
        replacements: Optional[list[dict[str, str]]] = None,
        cleanup_wav: Callable[[], None] | None = None,
        transcription_api_key: str = "",
        dictation_cache: Optional[DictationCache] = None,
        focus_before: Optional[str] = None,
        route_to_prompt: bool = False,
    ) -> None:
        super().__init__()
        self.signals = _WorkerSignals()
        self.dictation_cache = dictation_cache
        self.focus_before = focus_before
        self.wav_file = wav_file
        self._cleanup_wav = cleanup_wav
        self.model = model
        self.language = language
        self.backend = backend
        self.workflow = workflow
        self.llm_service = llm_service
        self.autopaste = autopaste
        self.paste_service = paste_service
        self.custom_terms = list(custom_terms or [])
        self.replacements = list(replacements or [])
        self.route_to_compose = route_to_compose
        self.route_to_prompt = route_to_prompt
        self.skip_llm = skip_llm or route_to_compose or route_to_prompt
        self.transcription_api_key = transcription_api_key

    def _emit(self, signal_name: str, *args) -> None:
        try:
            getattr(self.signals, signal_name).emit(*args)
        except RuntimeError as exc:
            logger.debug("Skipping worker signal %s after Qt object cleanup: %s", signal_name, exc)

    def _cache_call(self, name: str, *args, **kwargs):
        """Cache failures must never break dictation."""
        if self.dictation_cache is None:
            return None
        try:
            return getattr(self.dictation_cache, name)(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Dictation cache %s failed: %s", name, exc)
            return None

    def _deliver(self, text: str) -> None:
        """Paste into the focused window, unless the focus is known to have changed."""
        if self.autopaste:
            now = focus_service.active_window_id()
            if self.focus_before and now and not focus_service.same_target(self.focus_before, now):
                logger.info("Focus changed since recording started; copying only")
                self.paste_service.clipboard_only(text)
                notify_service.notify(t("notify.focus_changed.title"), t("notify.focus_changed.message"))
                return
            self.paste_service.paste(text)
        else:
            self.paste_service.clipboard_only(text)

    def run(self) -> None:
        cache_key = None
        try:
            if self.dictation_cache is not None:
                try:
                    wav_bytes = self.wav_file.read_bytes()
                except OSError:
                    wav_bytes = b""
                if wav_bytes:
                    cache_key = self._cache_call(
                        "put", wav_bytes, mode=self.workflow.value, language=self.language,
                        backend=self.backend,
                    )
            self._emit("status_changed", "transcribing")
            transcript = transcribe(
                wav_file=self.wav_file,
                model=self.model,
                language=self.language,
                backend=self.backend,
                custom_terms=self.custom_terms,
                api_key=self.transcription_api_key,
            )
            transcript = clean_transcript(transcript, self.custom_terms, self.replacements, self.language)

            if not transcript or not transcript.strip():
                if cache_key:
                    self._cache_call("delete", cache_key)
                self._emit("no_speech")
                return
            self._emit("recognized", transcript)
            if cache_key:
                self._cache_call("update", cache_key, status="transcribed", raw_transcript=transcript)

            # Compose routing always receives the raw recognized text; the
            # compose window owns any later rewrite workflow selected there. A recording
            # started for compose stays raw even if the window closed meanwhile; it then
            # falls back to the normal clipboard/autopaste delivery below.
            # rewrite() reports a missing API key as LLMServiceError itself.
            if self.workflow in LLM_WORKFLOWS and not self.skip_llm:
                self._emit("status_changed", "rewriting")
                try:
                    result_text = self.llm_service.rewrite(self.workflow, transcript)
                except Exception as exc:
                    # Never lose what was said: keep the raw text on the clipboard.
                    if cache_key:
                        self._cache_call("update", cache_key, status="rewrite_failed")
                        self._emit("recording_cached", cache_key, transcript)
                    try:
                        self.paste_service.clipboard_only(transcript)
                        hint = t("error.rewrite_failed.saved")
                    except Exception:  # noqa: BLE001
                        hint = t("error.rewrite_failed.not_saved")
                    self._emit("error", f"{exc}\n{hint}")
                    return
            else:
                result_text = transcript

            # Private editor destinations are delivered by the GUI coordinator.
            if not (self.route_to_compose or self.route_to_prompt):
                self._deliver(result_text)

            if cache_key:
                self._cache_call("update", cache_key, status="done", result=result_text)
                self._emit("recording_cached", cache_key, "")
            self._emit("result", result_text)
        except Exception as e:
            if cache_key:
                self._cache_call("update", cache_key, status="failed")
            self._emit("error", str(e))
        finally:
            # Clean up WAV file
            try:
                if self._cleanup_wav is not None:
                    self._cleanup_wav()
                else:
                    self.wav_file.unlink(missing_ok=True)
            except (OSError, AudioRecorderError) as exc:
                logger.warning("Failed to delete temp WAV file %s: %s", self.wav_file, exc)
            self._emit("finished", self)


class _RerunSignals(QObject):
    result = pyqtSignal(object, str)
    error = pyqtSignal(str)
    finished = pyqtSignal(object)


class _RerunWorker(QRunnable):
    """Read an immutable recording and deliver only to the clipboard."""

    def __init__(self, config, entry, paste_service, workflow=None, preset=None, llm=None):
        super().__init__()
        self.signals = _RerunSignals()
        self.config = config
        self.entry = entry
        self.paste_service = paste_service
        self.workflow = workflow
        self.preset = preset
        self.llm = llm
        self.raw = None
        self.result_entry = None

    def _transcribe(self, meta, audio):
        from tempfile import NamedTemporaryFile
        from app.tts_cache import runtime_dir

        cfg = self.config
        backend = cfg.backend
        cloud = {"openrouter", "openai-cloud"}
        if meta["mode"] == WorkflowType.LOCAL.value and backend in cloud:
            backend = "faster-whisper"
        with NamedTemporaryFile(dir=runtime_dir(), suffix=".wav") as wav:
            wav.write(audio)
            wav.flush()
            text = transcribe(
                wav_file=Path(wav.name), model=cfg.model, language=cfg.language,
                backend=backend, custom_terms=cfg.custom_terms,
                api_key=cfg.resolve_transcription_api_key() if backend in cloud else "",
            )
        return clean_transcript(text, cfg.custom_terms, cfg.replacements, cfg.language)

    def run(self):
        try:
            cached = DictationCache(self.config).get(self.entry.cache_key)
            if not cached:
                raise ValueError(t("history.cache_missing"))
            meta, audio = cached
            if self.workflow is None:
                self.raw = result = self._transcribe(meta, audio)
                if not result or not result.strip():
                    raise ValueError(t("notify.no_speech.message"))
            else:
                # A second transcription has its own raw text for this recording.
                self.raw = self.entry.raw_override or meta.get("raw_transcript")
                if not self.raw or not self.raw.strip():
                    raise ValueError(t("history.raw_missing"))
                result = self.llm.rewrite_text(self.workflow, self.raw, writing_preset=self.preset)
                if not result or not result.strip():
                    raise ValueError(t("history.empty_result"))
            self.paste_service.clipboard_only(result)
            self.signals.result.emit(self, result)
        except Exception as exc:
            self.signals.error.emit(sanitize_external_error(str(exc) or type(exc).__name__))
        finally:
            self.signals.finished.emit(self)


class BlitztextApp(QObject):
    """Main Blitztext Linux application coordinator."""

    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self.app = app
        self.config = Config.load()
        set_language(self.config.ui_language)
        self.app.setApplicationName(t("app.name"))

        self.llm_service = self._build_llm_service()
        self.audio_recorder = AudioRecorder()
        self.paste_service = PasteService(autopaste=self.config.autopaste, key_delay_ms=self.config.paste_key_delay_ms)

        # State machine state: "IDLE", "RECORDING", "TRANSCRIBING", "LLM_REWRITING"
        self.state = "IDLE"
        self.current_workflow: Optional[WorkflowType] = None
        self._tray_error_message: Optional[str] = None
        self._active_workers: list[_TranscribeWorker] = []
        self._recording_routes_to_compose = False
        self._recording_routes_to_prompt = False
        self.last_dictation = ""
        self._prompt_window: Optional[PromptWindow] = None

        # Diktat-/Verlauf-/TTS-Zustand
        self._dictation_mode = FeatureSettings.from_config(self.config).collecting
        self._history_panel: Optional[HistoryPanel] = None
        self._history_count = 0
        self._focus_before: Optional[str] = None
        self._paused_players: list[str] = []
        self._compose_window: Optional[ComposeWindow] = None
        self._collections_window: Optional[CollectionsWindow] = None
        self._tts_window: Optional[TtsWindow] = None
        self._main_window: Optional[MainWindow] = None
        self._agent_dialog: Optional[AgentDialog] = None

        # Tray setup
        self.setup_tray()

        # Start hotkey worker
        self.hotkey_worker: Optional[HotkeyWorker] = None
        self.hotkey_thread: Optional[QThread] = None
        # Threads that did not stop in time stay referenced until they finish;
        # dropping a running parentless QThread aborts the process (qFatal).
        self._retired_hotkey_threads: list[QThread] = []
        self.start_hotkey_worker()

    def _build_llm_service(self) -> LLMService:
        """Baut den LLMService aus der aktuellen Config.

        Einziger Konstruktionsort, damit Init und Settings-Save nicht
        auseinanderlaufen (z. B. base_url/model vergessen). Der Provider ist
        autoritativ: bei "openai" wird eine evtl. gespeicherte base_url ignoriert,
        damit der OpenAI-Standardendpunkt genutzt wird (OpenRouter nur bei Auswahl).
        """
        provider = self.config.llm_provider
        base_url = "" if provider == "openai" else self.config.llm_base_url
        api_key = self.config.resolve_llm_api_key()
        if provider != "openai" and not base_url:
            api_key = ""
        return LLMService(
            api_key=api_key,
            tone=self.config.text_improver_tone,
            emoji_density=self.config.emoji_density,
            dampf_system_prompt=self.config.dampf_system_prompt,
            custom_terms=self.config.custom_terms,
            api_key_env=self.config.openai_api_key_env,
            writing_preset=self.config.writing_preset,
            base_url=base_url,
            model=self.config.llm_model,
            writing_custom_prompt=self.config.compose_custom_preset_text,
        )

    def _rebuild_llm_service(self) -> None:
        """Baut den Service neu und aktualisiert ein bereits offenes Compose."""
        self.llm_service = self._build_llm_service()
        if self._compose_window is not None:
            self._compose_window.set_llm_service(self.llm_service)
        if self._prompt_window is not None:
            self._prompt_window.refresh_service()

    def setup_tray(self) -> None:
        self.tray_icon = QSystemTrayIcon(self)
        self._tray_icons = {
            "IDLE": self._create_microphone_icon(QColor(theme.STATE_IDLE)),
            "RECORDING": self._create_microphone_icon(QColor(theme.STATE_RECORDING)),
            "TRANSCRIBING": self._create_microphone_icon(QColor(theme.STATE_PROCESSING)),
            "LLM_REWRITING": self._create_microphone_icon(QColor(theme.STATE_PROCESSING)),
            "ERROR": self._create_microphone_icon(QColor(theme.STATE_ERROR)),
        }

        # Load standard icon fallback
        icon = self._tray_icons["IDLE"]
        if icon.isNull():
            icon = QIcon.fromTheme("audio-input-microphone")
        if icon.isNull():
            icon = self.app.style().standardIcon(QStyle.StandardPixmap.SP_MediaVolume)
        self.tray_icon.setIcon(icon)
        self.tray_icon.setToolTip(t("app.name"))

        # Show window via single/double click on the tray icon
        self.tray_icon.activated.connect(self._on_tray_activated)

        # Create menu
        self.menu = QMenu()
        self.menu.setObjectName("trayMenu")

        # Fenster anzeigen (grafischer Fallback)
        self.action_show_window = QAction(t("tray.show_window"), self)
        self.action_show_window.setIcon(theme.create_app_icon())
        self.action_show_window.triggered.connect(self.show_main_window)
        self.menu.addAction(self.action_show_window)
        self.action_compose = QAction(t("tray.compose"), self)
        self.action_compose.setIcon(theme.create_ui_icon("edit"))
        self.action_compose.triggered.connect(lambda _checked=False: self.show_compose_window())
        self.menu.addAction(self.action_compose)
        self.action_prompt = QAction(t("prompt.title"), self)
        self.action_prompt.setIcon(theme.create_ui_icon("edit", theme.BLITZ_300))
        self.action_prompt.triggered.connect(lambda: self.show_prompt_window())
        self.menu.addAction(self.action_prompt)
        self.action_custom_prompt = QAction(t("compose.custom.edit"), self)
        self.action_custom_prompt.setIcon(theme.create_ui_icon("edit", theme.BLITZ_400))
        self.action_custom_prompt.triggered.connect(self.show_custom_prompt)
        self.menu.addAction(self.action_custom_prompt)
        self.action_agent = QAction(t("agent.launch"), self)
        self.action_agent.triggered.connect(self.show_agent_dialog)
        self.menu.addAction(self.action_agent)
        self.action_discard = QAction(t("mainwindow.button.discard"), self)
        self.action_discard.setVisible(self.state == "RECORDING")
        self.action_discard.setEnabled(self.state == "RECORDING")
        self.action_discard.triggered.connect(self.gui_discard)
        self.menu.addAction(self.action_discard)
        self.menu.addSeparator()

        # Actions für die fünf Workflows
        self.action_transcription = QAction(
            f"{tq('workflow.transcription.name')}\t{hotkey_display_name(self.config.transcription_hotkey)}", self
        )
        self.action_transcription.triggered.connect(lambda: self._trigger_menu_workflow(WorkflowType.TRANSCRIPTION))
        self.menu.addAction(self.action_transcription)

        self.action_local = QAction(f"{tq('workflow.local.name')}\tMeta+Shift+H", self)
        self.action_local.triggered.connect(lambda: self._trigger_menu_workflow(WorkflowType.LOCAL))
        self.menu.addAction(self.action_local)

        self.action_improver = QAction(f"{tq('workflow.text_improver.name')}\tMeta+Shift+T", self)
        self.action_improver.triggered.connect(lambda: self._trigger_menu_workflow(WorkflowType.TEXT_IMPROVER))
        self.menu.addAction(self.action_improver)

        self.action_dampf = QAction(f"{tq('workflow.dampf_ablassen.name')}\tMeta+Shift+D", self)
        self.action_dampf.triggered.connect(lambda: self._trigger_menu_workflow(WorkflowType.DAMPF_ABLASSEN))
        self.menu.addAction(self.action_dampf)

        self.action_emoji = QAction(f"{tq('workflow.emoji_text.name')}\tMeta+Shift+E", self)
        self.action_emoji.triggered.connect(lambda: self._trigger_menu_workflow(WorkflowType.EMOJI_TEXT))
        self.menu.addAction(self.action_emoji)

        # Submenu: Schreibstil-Vorlage für Blitztext+ (Text-Verbesserer).
        # Exklusive, abhakbare Auswahl gespeist aus dem Preset-Katalog; die
        # Vorauswahl spiegelt die persistierte config.writing_preset wider.
        self.menu_preset = self.menu.addMenu(t("tray.writing_preset"))
        self.preset_action_group = QActionGroup(self)
        self.preset_action_group.setExclusive(True)
        self.preset_actions: dict[str, QAction] = {}
        for key in WRITING_PRESET_KEYS:
            if key == CUSTOM_PRESET_KEY:
                self.menu_preset.addSeparator()
            preset_action = QAction(t(f"preset.{key}.name"), self)
            preset_action.setCheckable(True)
            preset_action.triggered.connect(
                lambda _checked=False, preset_key=key: self._on_writing_preset_selected(preset_key)
            )
            self.preset_action_group.addAction(preset_action)
            self.menu_preset.addAction(preset_action)
            self.preset_actions[key] = preset_action
        self._refresh_preset_menu()

        self.menu.addSeparator()

        # Diktat-Modus (Toggle): sammelt Transkripte als Notizen
        self.action_dictation = QAction(t("tray.dictation_mode"), self)
        self.action_dictation.setCheckable(True)
        self.action_dictation.setChecked(self._dictation_mode)
        self.action_dictation.toggled.connect(self._on_dictation_toggled)
        self.menu.addAction(self.action_dictation)

        # Sammlungen-Untermenü
        self.menu_collections = self.menu.addMenu(t("collection.tray.menu"))
        self.menu_collections.aboutToShow.connect(self._refresh_tray_collections_menu)
        self._refresh_tray_collections_menu()

        # Verlauf anzeigen
        self.action_history = QAction(t("tray.history"), self)
        self.action_history.setIcon(theme.create_ui_icon("history"))
        self.action_history.triggered.connect(self.show_history_panel)
        self.menu.addAction(self.action_history)

        # Vorlesen (TTS)
        self.action_tts = QAction(t("tray.tts"), self)
        self.action_tts.setIcon(theme.create_ui_icon("speaker"))
        self.action_tts.triggered.connect(self.show_tts_window)
        self.menu.addAction(self.action_tts)
        self.menu_snippets = SnippetMenu(self, self.menu)
        self.menu.addMenu(self.menu_snippets)

        self.menu.addSeparator()

        # Settings action
        self.action_settings = QAction(f"{t('tray.settings')}…", self)
        self.action_settings.setIcon(theme.create_ui_icon("settings"))
        self.action_settings.triggered.connect(lambda: self.show_settings_dialog())
        self.menu.addAction(self.action_settings)

        # Quit action
        self.action_quit = QAction(t("tray.quit"), self)
        self.action_quit.triggered.connect(self.quit_app)
        self.menu.addAction(self.action_quit)

        self.tray_icon.setContextMenu(self.menu)

        # Enable/disable items dynamically
        self.update_menu_availability()

        self.tray_icon.show()

    def _create_microphone_icon(self, color: QColor) -> QIcon:
        # In doppelter Aufloesung zeichnen — das Panel skaliert herunter,
        # dadurch bleibt der Glyph auch bei kleinen Tray-Groessen scharf.
        pixmap = QPixmap(128, 128)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(2, 2)
        painter.setPen(QPen(color, 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QBrush(color))
        painter.drawRoundedRect(23, 8, 18, 29, 9, 9)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(15, 23, 34, 25, 200 * 16, 140 * 16)
        painter.drawLine(32, 46, 32, 55)
        painter.drawLine(24, 55, 40, 55)
        painter.end()
        return QIcon(pixmap)

    def update_menu_availability(self) -> None:
        available = self.llm_service.is_available()
        self.action_improver.setEnabled(available)
        self.action_dampf.setEnabled(available)
        self.action_emoji.setEnabled(available)
        # Schreibstil-Vorlage wirkt nur auf Blitztext+ (Text-Verbesserer); ohne
        # nutzbaren LLM-Dienst wird das Submenu mitdeaktiviert.
        self.menu_preset.setEnabled(available)

    def _refresh_i18n_texts(self) -> None:
        """Aktualisiert Texte, die nach Settings-Save bereits existieren."""
        self.app.setApplicationName(t("app.name"))
        if hasattr(self, "action_show_window"):
            self.action_show_window.setText(t("tray.show_window"))
        if hasattr(self, "action_compose"):
            self.action_compose.setText(t("tray.compose"))
        if hasattr(self, "action_prompt"):
            self.action_prompt.setText(t("prompt.title"))
        if hasattr(self, "action_agent"):
            self.action_agent.setText(t("agent.launch"))
        if hasattr(self, "action_custom_prompt"):
            self.action_custom_prompt.setText(t("compose.custom.edit"))
        if hasattr(self, "action_discard"):
            self.action_discard.setText(t("mainwindow.button.discard"))
        if hasattr(self, "action_transcription"):
            self.action_transcription.setText(
                f"{tq('workflow.transcription.name')}\t{hotkey_display_name(self.config.transcription_hotkey)}"
            )
        if hasattr(self, "action_local"):
            self.action_local.setText(f"{tq('workflow.local.name')}\tMeta+Shift+H")
        if hasattr(self, "action_improver"):
            self.action_improver.setText(f"{tq('workflow.text_improver.name')}\tMeta+Shift+T")
        if hasattr(self, "action_dampf"):
            self.action_dampf.setText(f"{tq('workflow.dampf_ablassen.name')}\tMeta+Shift+D")
        if hasattr(self, "action_emoji"):
            self.action_emoji.setText(f"{tq('workflow.emoji_text.name')}\tMeta+Shift+E")
        if hasattr(self, "menu_preset"):
            self.menu_preset.setTitle(t("tray.writing_preset"))
        if hasattr(self, "menu_collections"):
            self.menu_collections.setTitle(t("collection.tray.menu"))
            self._refresh_tray_collections_menu()
        if hasattr(self, "menu_snippets"):
            self.menu_snippets.setTitle(t("snippet.menu"))
            self.action_dictation.setText(t("tray.dictation_mode"))
            self.action_history.setText(t("tray.history"))
            self.action_tts.setText(t("tray.tts"))
        self.action_settings.setText(f"{t('tray.settings')}…")
        self.action_quit.setText(t("tray.quit"))
        if hasattr(self, "preset_actions"):
            self._refresh_preset_menu()
        if self._main_window is not None:
            self._main_window.setWindowTitle(t("app.name"))
            if hasattr(self, "config") and hasattr(self._main_window, "set_active_collection"):
                self._main_window.set_active_collection(
                    FeatureSettings.from_config(self.config).active_collection.strip()
                )
        compose_window = getattr(self, "_compose_window", None)
        if compose_window is not None:
            compose_window.retranslate_ui()
        collections_window = getattr(self, "_collections_window", None)
        if collections_window is not None:
            collections_window.retranslate_ui()
        self.update_tray_state()

    def _refresh_preset_menu(self) -> None:
        """Spiegelt die aktuelle ``config.writing_preset`` im Preset-Submenu.

        Gemeinsamer Helper für Init (``setup_tray``) und Settings-Save: setzt das
        Häkchen auf den gespeicherten Preset. ``get_preset`` liefert immer einen
        gültigen Schlüssel (Fallback auf ``standard``), sodass auch ein unbekannt
        gewordener Config-Wert eine konsistente Auswahl ergibt.
        """
        current_key = get_preset(self.config.writing_preset).key
        for key, preset_action in self.preset_actions.items():
            preset_action.setText(t(f"preset.{key}.name"))
        action = self.preset_actions.get(current_key)
        if action is not None:
            action.setChecked(True)

    def _persist_writing_preset(self, key: str) -> bool:
        """Persist a preset change or restore the previous in-memory selection."""
        previous_key = self.config.writing_preset
        self.config.writing_preset = key
        try:
            self.config.save()
        except Exception as exc:
            self.config.writing_preset = previous_key
            self._refresh_preset_menu()
            logger.error("Failed to save writing preset: %s", exc)
            self.show_tray_error(
                t("settings.save_error.title"),
                t("settings.save_error.message").format(error=exc),
            )
            return False
        return True

    def _on_writing_preset_selected(self, key: str) -> None:
        """Übernimmt die im Tray gewählte Schreibstil-Vorlage.

        Persistiert den neuen Preset und baut den LLM-Service neu, damit
        Blitztext+ ab sofort mit dem gewählten Stil arbeitet. Ein erneutes
        Auswählen des bereits aktiven Presets ist ein No-Op (kein Disk-Write).
        """
        if key == self.config.writing_preset:
            return
        if not self._persist_writing_preset(key):
            return
        self._rebuild_llm_service()
        self.update_menu_availability()
        if self._main_window is not None:
            self._main_window.set_preset(key)
        logger.info("Writing preset changed via tray: %s", key)

    def main_window_preset_changed(self, key: str) -> None:
        """Vom Hauptfenster aufgerufen, wenn die Preset-Combo geändert wird."""
        if key == self.config.writing_preset:
            return
        if not self._persist_writing_preset(key):
            if self._main_window is not None:
                self._main_window.set_preset(self.config.writing_preset)
            return
        self._rebuild_llm_service()
        self.update_menu_availability()
        self._refresh_preset_menu()
        logger.info("Writing preset changed via main window: %s", key)

    def start_hotkey_worker(self) -> None:
        self.stop_hotkey_worker()

        self.hotkey_thread = QThread()
        self.hotkey_worker = HotkeyWorker(
            hotkey_mode=self.config.hotkey_mode,
            transcription_key=self.config.transcription_hotkey,
        )
        self.hotkey_worker.moveToThread(self.hotkey_thread)

        self.hotkey_thread.started.connect(self.hotkey_worker.run)
        self.hotkey_worker.workflow_triggered.connect(self._on_workflow_triggered)
        self.hotkey_worker.recording_stop.connect(self._on_recording_stop)
        self.hotkey_worker.recording_discard.connect(self.gui_discard)
        self.hotkey_worker.error.connect(self._on_hotkey_error)

        self.hotkey_thread.start()

    def stop_hotkey_worker(self) -> None:
        worker, thread = self.hotkey_worker, self.hotkey_thread
        self.hotkey_worker = None
        self.hotkey_thread = None
        if worker:
            worker.stop()
        if thread:
            thread.quit()
            if not thread.wait(2000):
                logger.warning("Hotkey thread did not stop within 2s; keeping it until it ends")
                thread._retired_worker = worker  # type: ignore[attr-defined]
                self._retired_hotkey_threads.append(thread)
        self._retired_hotkey_threads = [t for t in self._retired_hotkey_threads if not t.isFinished()]

    def join_retired_hotkey_threads(self, timeout_ms: int) -> bool:
        """Wait for hotkey threads that outlived stop_hotkey_worker() (shutdown only).

        Returns True when no retired thread is still running.
        """
        for thread in self._retired_hotkey_threads:
            thread.wait(timeout_ms)
        self._retired_hotkey_threads = [t for t in self._retired_hotkey_threads if not t.isFinished()]
        return not self._retired_hotkey_threads

    def show_agent_dialog(self) -> None:
        dialog = self._agent_dialog
        prompt = getattr(getattr(self, "_prompt_window", None), "prompt_text", "")
        if dialog is None or not dialog.isVisible():
            dialog = AgentDialog(self.config, prompt)
            _apply_window_icon(dialog)
            dialog.settings.clicked.connect(lambda: self.show_settings_dialog(tab="agent"))
            self._agent_dialog = dialog
            dialog.show()
        elif prompt and not dialog.prompt.document().isModified():
            dialog.prompt.setPlainText(prompt)
        dialog.raise_()
        dialog.activateWindow()

    def show_settings_dialog(self, tab: int | str = 0) -> None:
        dialog = SettingsDialog(self.config)
        if self.state != "IDLE":
            dialog.btn_import.setEnabled(False)
            dialog.btn_import.setToolTip(t("transfer.busy"))
        if tab == "agent":
            dialog.tabs.setCurrentIndex(dialog.agent_tab)
        elif tab:
            dialog.tabs.setCurrentIndex(tab)
            if tab == 1:
                dialog.combo_llm_provider.setFocus()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            agent_dialog = getattr(self, "_agent_dialog", None)
            if agent_dialog is not None and agent_dialog.isVisible():
                agent_dialog.reload(self.config)
            set_language(self.config.ui_language)
            # Update LLM Service parameters from saved configuration
            self._rebuild_llm_service()
            self._refresh_i18n_texts()
            self.update_menu_availability()
            # Preset kann im Dialog geändert worden sein -> Häkchen + Combo angleichen.
            self._refresh_preset_menu()
            if self._main_window is not None:
                self._main_window.retranslate_ui()
                self._main_window.set_preset(self.config.writing_preset)
                self._main_window.update_state(self.state, self.current_workflow, self._tray_error_message)
                self._main_window.refresh_audio_route()
                self._main_window.set_active_collection(self._active_collection_name())
                self._main_window.apply_always_on_top()
            if self.config.always_on_top and QApplication.platformName() == "wayland":
                QMessageBox.information(
                    None, t("app.name"), t("settings.always_on_top.restart"))
            if self._collections_window is not None:
                self._collections_window.reload_collections()

            # Restart hotkey listener if mode or key changed
            if self.hotkey_worker and (
                self.hotkey_worker._mode != self.config.hotkey_mode
                or self.hotkey_worker._transcription_key != self.config.transcription_hotkey
            ):
                logger.info(
                    "Hotkey config changed (mode=%s, key=%s). Restarting hotkey worker.",
                    self.config.hotkey_mode,
                    self.config.transcription_hotkey,
                )
                self.start_hotkey_worker()

    def _trigger_menu_workflow(self, workflow: WorkflowType) -> None:
        self._on_workflow_triggered(workflow)

    @pyqtSlot(object)
    def _on_workflow_triggered(self, workflow: WorkflowType) -> None:
        logger.info(
            "Workflow trigger received: workflow=%s state=%s current_workflow=%s "
            "tray_error=%s main_window_visible=%s",
            workflow,
            self.state,
            self.current_workflow,
            bool(self._tray_error_message),
            bool(self._main_window and self._main_window.isVisible()),
        )

        if self.state == "IDLE":
            self._start_recording(workflow)

        elif self.state == "RECORDING":
            if self.config.hotkey_mode == "toggle":
                if workflow != self.current_workflow:
                    # Any hotkey press stops the active recording — same-key or different-key.
                    # After processing finishes (IDLE), the user can trigger a new workflow.
                    logger.info(
                        "Different workflow %s pressed — stopping active recording %s.",
                        workflow, self.current_workflow,
                    )
                self._stop_recording_and_process()
            else:
                logger.info("Ignored hotkey trigger %s during recording %s in hold mode", workflow, self.current_workflow)

        else:
            logger.info("Ignored hotkey trigger %s while busy", workflow)

    def _start_recording(self, workflow: WorkflowType, *, for_prompt: bool = False) -> None:
        if (
            workflow in LLM_WORKFLOWS
            and not self._compose_voice_routing_enabled()
            and not self.llm_service.is_available()
        ):
            # Fail before speaking: otherwise the transcript is lost at the rewrite step.
            # Compose routing delivers the raw text and never calls the LLM.
            self.show_tray_warning(
                t("mainwindow.provider.no_key.title"),
                t("mainwindow.recording.no_key.message").format(env=self.config.openai_api_key_env),
            )
            return
        had_tray_error = self._tray_error_message is not None
        self._tray_error_message = None
        logger.info(
            "Starting recording: workflow=%s clearing_prior_tray_error=%s",
            workflow,
            had_tray_error,
        )
        self._recording_routes_to_compose = False
        self._recording_routes_to_prompt = for_prompt
        self._focus_before = focus_service.active_window_id()
        try:
            self.audio_recorder.start(device=self.config.audio_device)
            self._paused_players = media_control.pause_playing() if self.config.pause_media else []
            self._recording_routes_to_compose = not for_prompt and self._compose_voice_routing_enabled()
            self.current_workflow = workflow
            self._set_state("RECORDING", f"workflow {workflow.value} started")
        except AudioRecorderError as e:
            logger.error("Failed to start recording: %s", e)
            self.show_tray_error(t("error.recording.title"), t("error.recording.start_failed").format(error=e))
            self._recording_routes_to_compose = False
            self.current_workflow = None
            self._set_state("IDLE", "recording start failed")

    def toggle_prompt_recording(self) -> None:
        if self.state == "IDLE":
            self._start_recording(WorkflowType.LOCAL, for_prompt=True)
        elif self._recording_routes_to_prompt and self.state == "RECORDING":
            self._stop_recording_and_process()

    def gui_toggle_recording(self, workflow: WorkflowType) -> None:
        """Start/Stopp per Maus-Klick — unabhaengig vom Hotkey-Modus.

        Fallback wenn der Hotkey nicht greift oder keine Tastatur zur Hand ist.
        """
        if self.state == "IDLE":
            # A hotkey may have mirrored cloud-capable TRANSCRIPTION into the
            # window. New recordings from its Local side must still stay local.
            if workflow == WorkflowType.TRANSCRIPTION:
                workflow = WorkflowType.LOCAL
            self._start_recording(workflow)
        elif self.state == "RECORDING":
            self._stop_recording_and_process()
        else:
            logger.info("GUI-Toggle ignoriert (State=%s, busy)", self.state)

    def gui_discard(self) -> None:
        """Laufende Aufnahme verwerfen, ohne zu transkribieren."""
        if self.state == "RECORDING":
            self.audio_recorder.discard()
            if self.audio_recorder.is_recording():
                self.show_tray_error(t("error.recording.title"), t("error.recording.stop_failed").format(
                    error="Aufnahme-Prozess konnte nicht sicher gestoppt werden."
                ))
                return
            self._recording_routes_to_compose = False
            _resume_media(self)
            self.current_workflow = None
            self._set_state("IDLE", "discarded via gui")

    @pyqtSlot()
    def _on_recording_stop(self) -> None:
        logger.info("Recording stop signal received (current state: %s)", self.state)
        if self.state == "RECORDING":
            if self.config.hotkey_mode == "hold":
                self._stop_recording_and_process()
            else:
                logger.info("Ignored recording stop signal because hotkey mode is toggle")

    def _stop_recording_and_process(self) -> None:
        try:
            # The processing path was fixed when the recording started: a compose recording
            # never reaches the LLM, even if the window is closed or routing is switched
            # off meanwhile. Only the delivery follows the current window state.
            skip_llm = self._recording_routes_to_compose
            route_to_compose = skip_llm and self._compose_voice_routing_enabled()
            wav_path = self.audio_recorder.stop()
            _resume_media(self)
            # A previous stop attempt may have failed while leaving the owned recorder
            # alive for retry. Once stop() succeeds, that stale error no longer applies.
            self._tray_error_message = None
            self._recording_routes_to_compose = False
            if not wav_path:
                logger.warning("No audio was recorded")
                if self._recording_routes_to_prompt:
                    self._prompt_window.show_message("notify.no_speech.message", "warning")
                self.show_tray_warning("Blitztext", "Keine Audioaufnahme erfasst.")
                self.current_workflow = None
                self._set_state("IDLE", "empty recording")
                return

            self._set_state("TRANSCRIBING", "recording stopped")

            # Ensure PasteService has the latest autopaste configuration
            self.paste_service.autopaste = self.config.autopaste
            self.paste_service.key_delay_ms = self.config.paste_key_delay_ms

            effective_backend = (
                "faster-whisper"
                if self.current_workflow == WorkflowType.LOCAL and self.config.backend in {"openrouter", "openai-cloud"}
                else self.config.backend
            )
            transcription_api_key = (
                self.config.resolve_transcription_api_key()
                if effective_backend in {"openrouter", "openai-cloud"}
                else ""
            )

            # Create the transcribe worker
            worker = _TranscribeWorker(
                wav_file=wav_path,
                model=self.config.model,
                language=self.config.language,
                backend=effective_backend,
                workflow=self.current_workflow,
                llm_service=self.llm_service,
                autopaste=self.config.autopaste,
                paste_service=self.paste_service,
                custom_terms=self.config.custom_terms,
                replacements=self.config.replacements,
                route_to_compose=route_to_compose,
                route_to_prompt=self._recording_routes_to_prompt,
                skip_llm=skip_llm,
                cleanup_wav=lambda: AudioRecorder.cleanup_recording(wav_path),
                transcription_api_key=transcription_api_key,
                dictation_cache=DictationCache(self.config),
                focus_before=getattr(self, "_focus_before", None),
            )

            worker.signals.recording_cached.connect(self._recording_cached)
            worker.signals.recognized.connect(self._remember_dictation)
            worker.signals.status_changed.connect(self._on_worker_status_changed)
            worker.signals.result.connect(
                lambda result_text, routed=route_to_compose: self._on_worker_result(
                    result_text, route_to_compose=routed
                )
            )
            worker.signals.no_speech.connect(self._on_no_speech)
            worker.signals.error.connect(self._on_worker_error)
            worker.signals.finished.connect(self._on_worker_finished)
            worker.signals.finished.connect(self._refresh_history_actions)

            self._active_workers.append(worker)
            QThreadPool.globalInstance().start(worker)

        except AudioRecorderError as e:
            logger.error("Failed to stop recording: %s", e)
            self.show_tray_error(t("error.recording.title"), t("error.recording.stop_failed").format(error=e))
            if self.audio_recorder.is_recording():
                return
            self._recording_routes_to_compose = False
            self.current_workflow = None
            self._set_state("IDLE", "recording stop failed")

    @pyqtSlot(str)
    def _on_worker_status_changed(self, status: str) -> None:
        if status == "transcribing":
            self._set_state("TRANSCRIBING", "worker status transcribing")
        elif status == "rewriting":
            self._set_state("LLM_REWRITING", "worker status rewriting")
        else:
            self.update_tray_state()

    @pyqtSlot(str)
    def _remember_dictation(self, text: str) -> None:
        # Keep the last raw task in memory even without the optional audio cache.
        self.last_dictation = text
        if self._prompt_window is not None:
            self._prompt_window.refresh_actions()

    def _on_worker_result(self, result_text: str, route_to_compose: bool = False) -> None:
        logger.info("Transcription/Rewrite success. Result length: %d chars", len(result_text))
        in_editor = False
        if self._recording_routes_to_prompt:
            # The modeless window retains its draft even when closed during STT.
            self._prompt_window.append_dictation(result_text)
            in_editor = True
        elif route_to_compose:
            window = self._compose_window
            if window is not None and window.isVisible():
                window.append_input_text(result_text)
                in_editor = True
            elif self.config.autopaste:
                self.paste_service.paste(result_text)
            else:
                self.paste_service.clipboard_only(result_text)
        active_collection = (
            self._active_collection_name()
            if self._dictation_mode and not in_editor
            else ""
        )
        if active_collection:
            entry = self._add_to_history(result_text, is_dictation=False)
            self._append_to_collection(active_collection, result_text)
        else:
            entry = self._add_to_history(result_text, is_dictation=self._dictation_mode)
            if self._dictation_mode:
                notify_service.notify(
                    t("notify.dictation.title"),
                    t("notify.dictation.entry_saved").format(count=len(result_text.split())),
                )
        self.current_workflow = None
        self._set_state("IDLE", "worker result")
        if entry and self._main_window:
            self._main_window.show_result(entry, self._history_panel.can_rewrite(entry), in_editor)

    def rewrite_result(self, entry):
        panel = self._history_panel
        if panel:
            panel.refresh_actions()
            if panel.can_rewrite(entry):
                panel._rewrite(entry)
            else:
                self.show_history_panel()

    @pyqtSlot()
    def _on_no_speech(self) -> None:
        logger.info("No speech detected; returning to idle without persistent error")
        self.current_workflow = None
        self._tray_error_message = None
        self.show_tray_warning(t("app.name"), t("notify.no_speech.message"))
        if self._recording_routes_to_prompt:
            self._prompt_window.show_message("notify.no_speech.message", "warning")
        self._set_state("IDLE", "no speech detected")

    @pyqtSlot(str)
    def _on_worker_error(self, err_msg: str) -> None:
        safe_error = sanitize_external_error(
            err_msg, max_length=_MAX_ERROR_LOG_LENGTH - len(_WORKER_ERROR_LOG_PREFIX)
        )
        logger.error("%s%s", _WORKER_ERROR_LOG_PREFIX, safe_error)
        self._finish_worker_with_error(safe_error, "worker error")

    def _finish_worker_with_error(self, err_msg: str, reason: str) -> None:
        self.show_tray_error(t("notify.error.title"), err_msg)
        notify_service.notify(t("notify.error.title"), err_msg, urgency="critical")
        self._recording_routes_to_compose = False
        self.current_workflow = None
        self._set_state("IDLE", reason)

    # ------------------------------------------------------------------
    # Diktat / Verlauf / Vorlesen
    # ------------------------------------------------------------------

    @pyqtSlot(object)
    def _refresh_history_actions(self, worker):
        if self._history_panel is not None:
            self._history_panel.refresh_actions()
            if self._main_window and self._main_window.result_entry:
                self._main_window.refresh_result(self._history_panel.can_rewrite(self._main_window.result_entry))

    @pyqtSlot(str, str)
    def _recording_cached(self, key, failed_raw):
        panel = self._ensure_history_panel()
        if failed_raw:
            panel.recover_failed(key, failed_raw)
        else:
            panel.next_recording_key = key

    def _rerun_llm(self, provider):
        if provider == self.config.llm_provider:
            return self.llm_service
        if provider not in ("openai", "openrouter") or self.config.llm_provider == "custom":
            raise ValueError(t("mainwindow.provider.custom_in_settings.message"))

        # Resolve the parked provider credentials without changing global settings.
        from copy import deepcopy
        cfg = deepcopy(self.config)
        cfg.llm_provider = provider
        cfg.openai_api_key_env = getattr(cfg, f"{provider}_provider_key_env") or _PROVIDER_DEFAULT_KEY_ENV[provider]
        return LLMService(
            api_key=cfg.resolve_llm_api_key(), api_key_env=cfg.openai_api_key_env,
            base_url="https://openrouter.ai/api/v1" if provider == "openrouter" else "",
            model=getattr(cfg, f"{provider}_provider_model") or DEFAULT_LLM_PROVIDER_MODELS[provider],
            tone=cfg.text_improver_tone, emoji_density=cfg.emoji_density,
            dampf_system_prompt=cfg.dampf_system_prompt, custom_terms=cfg.custom_terms,
            writing_custom_prompt=cfg.compose_custom_preset_text,
        )

    def rerun_busy(self):
        return self.state != "IDLE" or bool(self._active_workers)

    def start_rerun(self, entry, workflow=None, preset=None, provider=None):
        from copy import deepcopy

        panel = self._history_panel
        if not panel or self.rerun_busy() or not entry.cache_key:
            return False
        worker = None
        try:
            llm = self._rerun_llm(provider or self.config.llm_provider) if workflow else None
            worker = _RerunWorker(deepcopy(self.config), entry, self.paste_service,
                                  workflow, preset, llm)
            worker.signals.result.connect(self._rerun_result)
            worker.signals.error.connect(panel.show_status)
            worker.signals.finished.connect(self._rerun_finished)
            self._active_workers.append(worker)
            self._set_state("LLM_REWRITING" if workflow else "TRANSCRIBING", "history rerun")
            panel.show_status(t("mainwindow.status.processing" if workflow else "mainwindow.status.transcribing"))
            panel.refresh_actions()
            QThreadPool.globalInstance().start(worker)
            return True
        except Exception as exc:
            if worker in self._active_workers:
                self._rerun_finished(worker)
            panel.show_status(sanitize_external_error(exc))
            return False

    @pyqtSlot(object, str)
    def _rerun_result(self, worker, text):
        if self._history_panel is not None:
            worker.result_entry = self._history_panel.add_entry(
                text, cache_key=worker.entry.cache_key, raw_override=worker.raw, preserve=worker.entry
            )
            self._history_panel.show_status(t("history.status.copied"))

    @pyqtSlot(object)
    def _rerun_finished(self, worker):
        self._on_worker_finished(worker)
        self._set_state("IDLE", "history rerun finished")
        if self._history_panel is not None:
            self._history_panel.refresh_actions()
            entry = worker.result_entry
            if entry and self._main_window:
                self._main_window.show_result(entry, self._history_panel.can_rewrite(entry))

    def _ensure_history_panel(self) -> HistoryPanel:
        if self._history_panel is None:
            panel = HistoryPanel(
                max_entries=self.config.history_size,
                notes_folder=self.config.notes_folder,
            )
            panel.setWindowTitle(t("history.window_title"))
            panel.resize(420, 500)
            panel.merged.connect(self._on_dictation_merged)
            panel.count_changed.connect(self._on_history_count_changed)
            self._history_panel = panel
            panel.bind_reruns(self)
        else:
            # Konfiguration aktuell halten
            self._history_panel.notes_folder = self.config.notes_folder
            self._history_panel.set_max_entries(self.config.history_size)
        return self._history_panel

    def _add_to_history(self, text: str, is_dictation: bool):
        if not text or not text.strip():
            return
        panel = self._ensure_history_panel()
        return panel.add_entry(text, is_dictation=is_dictation)

    def show_history_panel(self) -> None:
        panel = self._ensure_history_panel()
        panel.show()
        panel.raise_()
        panel.activateWindow()

    def _on_dictation_toggled(self, enabled: bool) -> None:
        self.set_dictation_mode(enabled)

    def _sync_dictation_controls(self, enabled: bool) -> None:
        if hasattr(self, "action_dictation"):
            self.action_dictation.blockSignals(True)
            self.action_dictation.setChecked(enabled)
            self.action_dictation.blockSignals(False)
        if self._main_window is not None:
            self._main_window.set_dictation_checked(enabled)
            self._main_window.set_active_collection(self._active_collection_name())

    def set_dictation_mode(self, enabled: bool) -> None:
        """Zentrale Umschaltung — haelt Tray-Action und Hauptfenster synchron."""
        if self._dictation_mode == enabled:
            return
        self._dictation_mode = enabled
        logger.info("Diktat-Modus %s", "aktiviert" if enabled else "deaktiviert")

        if not enabled and self._active_collection_name():
            self._persist_active_collection("", allow_in_memory_fallback=True)
            if self._collections_window is not None:
                self._collections_window.reload_collections()

        self._sync_dictation_controls(enabled)

        if enabled:
            active_name = self._active_collection_name()
            if active_name:
                notify_service.notify(
                    t("collection.notify.title"),
                    t("collection.notify.active").format(name=active_name),
                )
            else:
                self._ensure_history_panel()
                self.show_history_panel()
                notify_service.notify(
                    t("notify.dictation.title"),
                    t("notify.dictation.mode_active"),
                )

    def _active_collection_name(self) -> str:
        return FeatureSettings.from_config(self.config).active_collection.strip()

    def _persist_active_collection(
        self, name: str, *, allow_in_memory_fallback: bool = False
    ) -> bool:
        previous = self._active_collection_name()
        if previous == name:
            return True
        self.config.set_feature("active_collection", name)
        try:
            self.config.save()
        except Exception as exc:
            if not allow_in_memory_fallback:
                self.config.set_feature("active_collection", previous)
            logger.error("Failed to save active collection: %s", exc)
            self.show_tray_error(
                t("settings.save_error.title"),
                t("settings.save_error.message").format(error=exc),
            )
            return False
        return True

    def _refresh_tray_collections_menu(self) -> None:
        if hasattr(self, "menu_collections"):
            self.populate_collection_menu(self.menu_collections, self._main_window)

    def populate_collection_menu(
        self, menu: QMenu, parent: Optional[QWidget] = None
    ) -> None:
        """Populate a menu with the default mode, existing collections and actions."""
        menu.clear()
        settings = FeatureSettings.from_config(self.config)
        active_name = settings.active_collection.strip()

        standard_action = QAction(t("collection.menu.standard"), menu)
        standard_action.setCheckable(True)
        standard_action.setChecked(not active_name)
        standard_action.triggered.connect(
            lambda _checked=False: self.select_standard_collection()
        )
        menu.addAction(standard_action)
        menu.addSeparator()

        try:
            store = store_from_settings(settings)
            collections = store.list()
        except FileNotFoundError:
            missing_action = QAction(t("collection.menu.vault_missing"), menu)
            missing_action.setEnabled(False)
            menu.addAction(missing_action)
            settings_action = QAction(t("collection.menu.open_settings"), menu)
            settings_action.triggered.connect(
                lambda _checked=False: self.show_settings_dialog(2)
            )
            menu.addAction(settings_action)
        except OSError as exc:
            err_action = QAction(t("collection.error.read_failed").format(error=exc), menu)
            err_action.setEnabled(False)
            menu.addAction(err_action)
        else:
            if collections:
                for col in collections:
                    action = QAction(col.name.replace("&", "&&"), menu)
                    action.setCheckable(True)
                    action.setChecked(col.name == active_name)
                    action.triggered.connect(
                        lambda _checked=False, col_name=col.name: self.select_collection(col_name)
                    )
                    menu.addAction(action)
            else:
                empty_action = QAction(t("collection.menu.empty"), menu)
                empty_action.setEnabled(False)
                menu.addAction(empty_action)

        menu.addSeparator()
        new_action = QAction(t("collection.menu.new"), menu)
        new_action.triggered.connect(
            lambda _checked=False: self.prompt_new_collection(parent)
        )
        menu.addAction(new_action)

        editor_action = QAction(t("collection.menu.open_editor"), menu)
        editor_action.triggered.connect(
            lambda _checked=False: self.show_collections_window()
        )
        menu.addAction(editor_action)

        if settings.collections_backend == "vault" and active_name:
            obsidian_action = QAction(t("collection.menu.open_obsidian"), menu)
            obsidian_action.triggered.connect(
                lambda _checked=False: self.open_active_collection_in_obsidian()
            )
            menu.addAction(obsidian_action)

    def select_standard_collection(self) -> None:
        """Switch collecting target back to the default history mode."""
        if not self._persist_active_collection(""):
            return
        self._sync_dictation_controls(self._dictation_mode)
        if self._collections_window is not None:
            self._collections_window.reload_collections()
        if self._dictation_mode:
            self._ensure_history_panel()
            self.show_history_panel()

    def select_collection(self, name: str) -> bool:
        """Select a named collection, persist active_collection, and start collecting."""
        cleaned = (name or "").strip()
        if not cleaned:
            self.select_standard_collection()
            return True
        if not self._persist_active_collection(cleaned):
            return False
        self._dictation_mode = True
        self._sync_dictation_controls(True)
        if self._collections_window is not None:
            self._collections_window.reload_collections()
        notify_service.notify(
            t("collection.notify.title"),
            t("collection.notify.active").format(name=cleaned),
        )
        return True

    def prompt_new_collection(self, parent: Optional[QWidget] = None) -> Optional[str]:
        """Prompt for a new collection name, create it and select it."""
        host = parent or self._main_window
        entered, ok = QInputDialog.getText(
            host, t("collection.new.title"), t("collection.new.prompt")
        )
        if not ok or not entered.strip():
            return None
        return self.create_and_select_collection(entered, parent=host)

    def create_and_select_collection(
        self, name: str, *, parent: Optional[QWidget] = None
    ) -> Optional[str]:
        """Create a named collection in the configured store and activate it."""
        cleaned = (name or "").strip()
        if not cleaned:
            return None
        settings = FeatureSettings.from_config(self.config)
        host = parent or self._main_window
        try:
            store = store_from_settings(settings)
            created = store.get_or_create(cleaned)
        except FileNotFoundError:
            msg = t("collection.error.vault_missing").format(path=settings.collections_vault_dir)
            QMessageBox.warning(host, t("collection.error.vault_missing_title"), msg)
            return None
        except ValueError as exc:
            msg = t("collection.error.invalid_name").format(error=exc)
            QMessageBox.warning(host, t("collection.new.title"), msg)
            return None
        except OSError as exc:
            msg = t("collection.error.save_failed").format(error=exc)
            QMessageBox.warning(host, t("collection.new.title"), msg)
            return None

        if not self.select_collection(created.name):
            return None
        return created.name

    def _append_to_collection(self, name: str, text: str) -> bool:
        """Append a dictation block to ``name``, preserving text on any error."""
        if not text or not text.strip():
            return False
        settings = FeatureSettings.from_config(self.config)
        try:
            store = store_from_settings(settings)
            store.append(name, text)
        except FileNotFoundError:
            # Keep the dictation available on the clipboard (and already in history).
            try:
                self.paste_service.clipboard_only(text)
            except Exception:  # noqa: BLE001
                logger.warning("Failed to copy dictation fallback to clipboard", exc_info=True)
            msg = t("collection.error.vault_missing_dictation").format(
                path=settings.collections_vault_dir, name=name
            )
            self.show_tray_warning(t("collection.error.vault_missing_title"), msg)
            notify_service.notify(
                t("collection.error.vault_missing_title"), msg, urgency="critical"
            )
            return False
        except (ValueError, OSError) as exc:
            try:
                self.paste_service.clipboard_only(text)
            except Exception:  # noqa: BLE001
                logger.warning("Failed to copy dictation fallback to clipboard", exc_info=True)
            msg = t("collection.error.append_failed").format(name=name, error=exc)
            self.show_tray_warning(t("collection.notify.title"), msg)
            notify_service.notify(t("collection.notify.title"), msg, urgency="critical")
            return False

        notify_service.notify(
            t("collection.notify.title"),
            t("collection.notify.appended").format(name=name, count=len(text.split())),
        )
        if self._collections_window is not None:
            self._collections_window.on_collection_appended(name)
        return True

    def open_active_collection_in_obsidian(self) -> bool:
        """Open the active collection in Obsidian when vault mode is enabled."""
        active_name = self._active_collection_name()
        if not active_name:
            return False
        settings = FeatureSettings.from_config(self.config)
        try:
            store = store_from_settings(settings)
            uri = store.obsidian_uri(active_name)
        except FileNotFoundError:
            msg = t("collection.error.vault_missing").format(path=settings.collections_vault_dir)
            QMessageBox.warning(self._main_window, t("collection.error.vault_missing_title"), msg)
            return False
        except (ValueError, OSError) as exc:
            msg = t("collection.error.read_failed").format(error=exc)
            QMessageBox.warning(self._main_window, t("collection.window.title"), msg)
            return False
        if not uri:
            return False
        opened = QDesktopServices.openUrl(QUrl(uri))
        if not opened:
            candidate = store.root / f"{active_name}.md"
            path = candidate if candidate.is_file() else store.root / f"{sanitize_name(active_name)}.md"
            QMessageBox.warning(
                self._main_window,
                t("collection.window.title"),
                t("collection.error.obsidian_open_failed").format(path=path),
            )
            return False
        return True

    def _ensure_collections_window(self) -> CollectionsWindow:
        if self._collections_window is None:
            window = CollectionsWindow(self.config)
            window.use_as_prompt_requested.connect(self.open_collection_as_prompt)
            window.use_in_compose_requested.connect(self.show_compose_window)
            window.active_collection_changed.connect(self.select_collection)
            _apply_window_icon(window)
            self._collections_window = window
        return self._collections_window

    def show_collections_window(self, collection_name: Optional[str] = None) -> CollectionsWindow:
        window = self._ensure_collections_window()
        if collection_name and window.is_dirty and collection_name != window.current_collection:
            window.select_collection(collection_name)
        else:
            window.reload_collections(select=collection_name)
        window.show()
        window.raise_()
        window.activateWindow()
        return window

    def open_collection_as_prompt(self, text: str) -> bool:
        """Hand collection text over to the prompt window if package P2 is present."""
        handler = getattr(self, "show_prompt_window", None)
        if callable(handler):
            handler(text)
            return True
        if self._collections_window is not None:
            self._collections_window.show_status(
                t("collection.status.prompt_unavailable"), "warning"
            )
        return False

    def _on_dictation_merged(self, path: str) -> None:
        notify_service.notify(t("notify.dictation.title"), t("notify.dictation.merged").format(path=path))

    def show_tts_window(self) -> None:
        if self._tts_window is None:
            self._tts_window = TtsWindow(self.config, import_handler=self._import_audio_from_tts)
            self._tts_window.finished.connect(self._on_tts_closed)
        self._tts_window.show()
        self._tts_window.raise_()
        self._tts_window.activateWindow()

    def _import_audio_from_tts(self, urls) -> None:
        from app.import_dialog import ImportDialog

        # The reader window is destroyed on close; the main window outlives a running import.
        ImportDialog(urls, self, self._ensure_main_window()).show()

    def show_prompt_window(self, text: str = "") -> None:
        if self._prompt_window is None:
            self._prompt_window = PromptWindow(self)
            _apply_window_icon(self._prompt_window)
        self._prompt_window.open_task(text)

    def _ensure_compose_window(self) -> ComposeWindow:
        if self._compose_window is None:
            window = ComposeWindow(self.llm_service, self.paste_service, self.config)
            window.prompt_saved.connect(self._on_custom_prompt_saved)
            _apply_window_icon(window)
            self._compose_window = window
        return self._compose_window

    def show_compose_window(self, text: str = "") -> None:
        window = self._ensure_compose_window()
        if text:
            window.set_input_text(text)
        window.show()
        window.raise_()
        window.activateWindow()

    def show_custom_prompt(self) -> None:
        """Open the one shared instruction editor from the window or tray."""
        self.show_compose_window()
        self._ensure_compose_window().edit_custom_prompt()

    def _on_custom_prompt_saved(self) -> None:
        self._rebuild_llm_service()
        self._refresh_preset_menu()
        self.update_menu_availability()
        if self._main_window is not None:
            self._main_window.set_preset(CUSTOM_PRESET_KEY)

    def _compose_voice_routing_enabled(self) -> bool:
        window = self._compose_window
        return bool(
            window is not None
            and window.isVisible()
            and window.voice_routing_enabled()
        )

    def _on_tts_closed(self, _result: int) -> None:
        self._tts_window = None

    def _on_history_count_changed(self, count: int) -> None:
        # Refreshing an already empty panel during transcription also emits 0.
        if self._history_count and not count:
            self._remember_dictation("")
        self._history_count = count
        if self._main_window is not None:
            self._main_window.set_history_count(count)

    # ------------------------------------------------------------------
    # Hauptfenster
    # ------------------------------------------------------------------

    def _ensure_main_window(self) -> MainWindow:
        if self._main_window is None:
            window = MainWindow(self)
            _apply_window_icon(window)
            window.set_dictation_checked(self._dictation_mode)
            window.set_active_collection(self._active_collection_name())
            if self._history_panel is not None:
                window.set_history_count(self._history_panel.entry_count)
            window.update_state(self.state, self.current_workflow, self._tray_error_message)
            window.set_preset(self.config.writing_preset)
            self._main_window = window
        return self._main_window

    def show_main_window(self) -> None:
        window = self._ensure_main_window()
        # The frameless panel can be minimized; show() alone would keep it iconified.
        if window.isMinimized():
            window.showNormal()
        else:
            window.show()
        window.raise_()
        window.activateWindow()

    @pyqtSlot(QSystemTrayIcon.ActivationReason)
    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_main_window()

    @pyqtSlot(object)
    def _on_worker_finished(self, worker: object) -> None:
        try:
            self._active_workers.remove(worker)
        except ValueError:
            pass

    def _set_state(self, new_state: str, reason: str) -> None:
        old_state = self.state
        if old_state != new_state:
            logger.debug("State changed: %s -> %s (%s)", old_state, new_state, reason)
        else:
            logger.debug("State unchanged: %s (%s)", new_state, reason)
        self.state = new_state
        if new_state == "IDLE":
            self._recording_routes_to_prompt = False
        self._on_state_changed()

    def _on_state_changed(self) -> None:
        self.update_tray_state()
        if self._prompt_window is not None:
            self._prompt_window.update_recording(self.state, self._recording_routes_to_prompt)
        if self._main_window is not None:
            self._main_window.update_state(self.state, self.current_workflow, self._tray_error_message)

    def update_tray_state(self) -> None:
        self.action_discard.setVisible(self.state == "RECORDING")
        self.action_discard.setEnabled(self.state == "RECORDING")
        if self._tray_error_message:
            self.tray_icon.setIcon(self._tray_icons["ERROR"])
            self.tray_icon.setToolTip(t("tray.tooltip.error").format(message=self._tray_error_message))
        elif self.state == "IDLE":
            self.tray_icon.setIcon(self._tray_icons["IDLE"])
            self.tray_icon.setToolTip(t("app.name"))
        elif self.state == "RECORDING":
            self.tray_icon.setIcon(self._tray_icons["RECORDING"])
            wf_name = self.current_workflow.value if self.current_workflow else ""
            self.tray_icon.setToolTip(t("tray.tooltip.recording").format(workflow=wf_name))
        elif self.state == "TRANSCRIBING":
            self.tray_icon.setIcon(self._tray_icons["TRANSCRIBING"])
            self.tray_icon.setToolTip(t("mainwindow.status.transcribing"))
        elif self.state == "LLM_REWRITING":
            self.tray_icon.setIcon(self._tray_icons["LLM_REWRITING"])
            self.tray_icon.setToolTip(t("mainwindow.status.processing"))

    @pyqtSlot(str)
    def _on_hotkey_error(self, err_msg: str) -> None:
        if _is_hotkey_device_access_error(err_msg):
            logger.warning("Hotkey worker unavailable, continuing with GUI/tray fallback: %s", err_msg)
            self.show_tray_warning(
                "Hotkey Hinweis",
                f"{err_msg}\nStart/Stopp läuft über Fenster/Tray.",
            )
            return

        logger.error("Hotkey worker error: %s", err_msg)
        self.show_tray_error("Hotkey Fehler", err_msg)

    def show_tray_error(self, title: str, message: str) -> None:
        self._tray_error_message = message
        if self._recording_routes_to_prompt:
            self._prompt_window.show_message("prompt.record_error", "error")
        self.update_tray_state()
        self.tray_icon.showMessage(title, message, QSystemTrayIcon.MessageIcon.Critical, 10000)

    def show_tray_warning(self, title: str, message: str) -> None:
        self.tray_icon.showMessage(title, message, QSystemTrayIcon.MessageIcon.Warning, 5000)

    def quit_app(self) -> None:
        logger.info("Quitting application...")
        self.audio_recorder.discard()
        if self.audio_recorder.is_recording():
            self.show_tray_error(t("error.recording.title"), t("error.recording.stop_failed").format(
                error="Aufnahme-Prozess konnte nicht sicher gestoppt werden."
            ))
            return
        collections_window = getattr(self, "_collections_window", None)
        if collections_window is not None:
            if not collections_window.close():
                return
            self._collections_window = None
        self.stop_hotkey_worker()
        if self._tts_window is not None:
            self._tts_window.close()
            self._tts_window = None
        if self._history_panel is not None:
            self._history_panel.close()
            self._history_panel = None
        if self._compose_window is not None:
            self._compose_window.close()
        if getattr(self, "_prompt_window", None) is not None:
            self._prompt_window.update_recording("IDLE", False)
            self._prompt_window.close()
        if self._main_window is not None:
            self._main_window.hide()
            self._main_window = None
        self.tray_icon.hide()
        self.app.quit()


def _finish_hotkey_shutdown(blitztext, exit_code: int, join_timeout_ms: int = 7000) -> int:
    """Stop the hotkey thread and return exit_code, or hard-exit if a thread is stuck.

    Returning from main() would free the still running parentless QThread and Qt
    aborts the process (qFatal, exit 134); the OS reclaims everything on _exit.
    """
    blitztext.stop_hotkey_worker()
    if blitztext.join_retired_hotkey_threads(join_timeout_ms):
        return exit_code
    logging.error("Hotkey thread still running after %d ms; exiting without Qt teardown", join_timeout_ms)
    logging.shutdown()
    os._exit(exit_code)


def install_signal_handlers(quit_callback: Callable[[], None], parent: Optional[QObject] = None) -> QTimer:
    """Quit via quit_callback on SIGINT/SIGTERM (Ctrl+C, systemd stop).

    Qt's event loop blocks Python signal handling, so an idle timer hands
    control back to the interpreter regularly. Keep the returned timer alive.
    """
    def _handler(signum, _frame) -> None:
        logger.info("Received signal %s; quitting", signum)
        quit_callback()

    signal.signal(signal.SIGINT, _handler)
    signal.signal(signal.SIGTERM, _handler)
    timer = QTimer(parent)
    timer.setInterval(250)
    timer.timeout.connect(lambda: None)
    timer.start()
    return timer


def main() -> int:
    """Application entry point."""
    logging.basicConfig(
        level=logging.DEBUG if os.environ.get("BLITZTEXT_DEBUG") else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    if any(arg in {"--transcribe", "--read", "--help", "-h"} for arg in sys.argv[1:]):
        import argparse

        from app.transcribe_cli import run

        config = Config.load()
        set_language(config.ui_language)
        parser = argparse.ArgumentParser(prog="blitztext-linux", allow_abbrev=False)
        parser.add_argument("--transcribe", nargs="+", type=Path, metavar=t("cli.file"),
                            required=True, help=t("cli.transcribe"))
        parser.add_argument("--read", action="store_true", help=t("cli.read"))
        args = parser.parse_args()
        if args.read:
            _require_display_environment()
            _configure_qt_platform()
        return run(args.transcribe, config, args.read)

    _require_display_environment()
    _configure_qt_platform(always_on_top=Config.load().always_on_top)

    try:
        app = QApplication(sys.argv)
    except Exception as exc:
        logging.critical(
            "QApplication init failed (WAYLAND_DISPLAY=%s, DISPLAY=%s): %s",
            os.environ.get("WAYLAND_DISPLAY", "<unset>"),
            os.environ.get("DISPLAY", "<unset>"),
            exc,
        )
        return 1

    app.setApplicationName(t("app.name"))
    # Wayland shells match windows to the .desktop file via the app_id.
    app.setDesktopFileName(os.environ.get("FLATPAK_ID") or DESKTOP_FILE_NAME)
    app.setQuitOnLastWindowClosed(False)
    ensure_desktop_entry(theme.ASSETS_DIR / "blitztext-linux.svg")

    # Central design system and branded application icon.
    try:
        theme.apply_theme(app)
        app.setWindowIcon(theme.create_app_icon())
    except Exception as exc:  # pragma: no cover - rein kosmetisch
        logging.warning("Theme/App-Icon konnte nicht angewendet werden: %s", exc)

    guard = SingleInstance()
    holder: list = []
    if not guard.acquire(lambda: holder and holder[0].show_main_window()):
        logging.info("Blitztext is already running; brought the existing window to the front")
        return 0

    blitztext = BlitztextApp(app)
    holder.append(blitztext)
    signal_timer = install_signal_handlers(blitztext.quit_app, app)  # noqa: F841
    blitztext.show_main_window()
    blitztext._ensure_main_window().show_upgrade_hint(blitztext.config)

    exit_code = app.exec()
    guard.release()

    return _finish_hotkey_shutdown(blitztext, exit_code)


if __name__ == "__main__":
    raise SystemExit(main())
