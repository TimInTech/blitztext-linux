"""Modeless dictation-to-prompt editor. Only an explicit copy touches the clipboard."""
from __future__ import annotations

import logging
from threading import Event, Thread

from PyQt6.QtCore import QObject, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QKeySequence, QShortcut, QTextCursor
from PyQt6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QDialog, QHBoxLayout, QLabel,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout, QWidget,
)

from app import theme
from app.config import ConfigError
from app.feature_settings import FeatureSettings
from app.i18n import get_language, t
from app.llm_service import LLMService
from app.prompt_builder import (
    PromptMode, PromptOptions, build_system_prompt, build_user_message, split_result,
)
from app.prompt_targets import DEFAULT_TARGET_KEY, TARGETS, get_target


_log = logging.getLogger(__name__)


class _Signals(QObject):
    finished = pyqtSignal(object, str, str, str)


class _Generate:
    """One generation. Runs in its own daemon thread; the request timeout of
    the LLM client bounds it, and a cancelled result is simply ignored."""

    def __init__(self, service: LLMService, text: str, options: PromptOptions):
        self.service = service
        self.text = text
        self.options = options
        self.cancelled = Event()
        self.signals = _Signals()

    def run(self):
        if self.cancelled.is_set():
            return
        try:
            answer = self.service.rewrite_raw(
                build_system_prompt(self.options), build_user_message(self.text, self.options)
            )
            analysis, prompt = split_result(answer)
            # If analysis was requested, an unseparated answer may contain only
            # analysis. Do not offer that text as a copyable prompt.
            error = ""
            if not prompt or (self.options.explain and not analysis):
                error = "prompt.incomplete"
            if not self.options.explain:
                analysis = ""
        except Exception as exc:
            # Provider errors can contain credentials or echoed dictation: log the type only.
            _log.debug("Prompt generation failed: %s", type(exc).__name__)
            analysis, prompt, error = "", "", "prompt.request_error"
        if not self.cancelled.is_set():
            self.signals.finished.emit(self.cancelled, analysis, prompt, error)


def _button(key, callback=None):
    button = QPushButton(t(key))
    button.setAutoDefault(False)
    if callback:
        button.clicked.connect(callback)
    return button


def _label(key, role="group"):
    label = QLabel(t(key))
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setProperty("role", role)
    return label


def _editor(key):
    editor = QPlainTextEdit()
    editor.setTabChangesFocus(True)
    editor.setAccessibleName(t(key))
    return editor


class PromptWindow(QDialog):
    def __init__(self, controller):
        super().__init__()
        self._controller = controller
        self._config = controller.config
        self._pending: Event | None = None
        # Every generation gets its own short-lived daemon thread, so abandoned
        # (cancelled) requests never block new ones or delay application exit.
        self._threads: list[Thread] = []
        self._last_generated = ""
        self._recording = False
        self._prefilled = False
        self.setObjectName("appDialog")
        self.setWindowTitle(t("prompt.title"))
        self.resize(800, 660)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(9)

        header = QHBoxLayout()
        header.addWidget(_label("prompt.task", "title"), 1)
        self.last = _button("prompt.last", self._load_last)
        self.record = _button("prompt.record", self._toggle_recording)
        self.record.setIcon(theme.create_ui_icon("local", theme.BLITZ_300))
        header.addWidget(self.last)
        header.addWidget(self.record)
        layout.addLayout(header)
        self.input = _editor("prompt.task")
        self.input.setPlaceholderText(t("prompt.placeholder"))
        layout.addWidget(self.input, 2)

        settings = FeatureSettings.from_config(self._config)
        self.options = QWidget()
        rows = QVBoxLayout(self.options)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(10)
        targets = QHBoxLayout()
        targets.setSpacing(5)
        targets.addWidget(_label("prompt.target"))
        self._group = QButtonGroup(self)
        self.targets = {}
        for key, target in TARGETS.items():
            label = t("prompt.generic") if key == DEFAULT_TARGET_KEY else target.label
            button = QPushButton(label)
            button.setAutoDefault(False)
            button.setCheckable(True)
            self._group.addButton(button)
            self.targets[key] = button
            targets.addWidget(button)
        self.targets[get_target(settings.prompt_target).key].setChecked(True)
        rows.addLayout(targets)

        modes = QHBoxLayout()
        self.modes = {}
        for mode in PromptMode:
            box = QCheckBox(t(f"prompt.{mode.value}"))
            box.setToolTip(t(f"prompt.{mode.value}.tip"))
            box.setChecked(mode.value in settings.prompt_modes)
            self.modes[mode] = box
            modes.addWidget(box)
        modes.addStretch()
        self.deepen = QCheckBox(t("prompt.deepen"))
        self.deepen.setToolTip(t("prompt.deepen.tip"))
        self.deepen.setChecked(settings.prompt_deepen)
        self.explain = QCheckBox(t("prompt.explain"))
        self.explain.setEnabled(settings.prompt_deepen)
        self.bundle = QCheckBox(t("prompt.bundle"))
        self.bundle.setToolTip(t("prompt.bundle.tip"))
        self.bundle.setChecked(settings.prompt_bundle_checks)
        for box in (self.deepen, self.explain, self.bundle):
            modes.addWidget(box)
        rows.addLayout(modes)
        layout.addWidget(self.options)

        actions = QHBoxLayout()
        self.provider = _label("prompt.setup", "secondary")
        self.provider.setWordWrap(True)
        actions.addWidget(self.provider, 1)
        self.settings = _button("prompt.settings", lambda: controller.show_settings_dialog(1))
        actions.addWidget(self.settings)
        self.generate = _button("prompt.generate", self._generate)
        self.generate.setObjectName("primaryAction")
        self.generate.setToolTip(t("prompt.generate") + " (Ctrl+Enter)")
        self.cancel = _button("button.cancel", self._cancel)
        actions.addWidget(self.generate)
        actions.addWidget(self.cancel)
        layout.addLayout(actions)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName(t("prompt.working"))
        layout.addWidget(self.progress)
        self.message = _label("", "secondary")
        self.message.setWordWrap(True)
        self.message.hide()
        layout.addWidget(self.message)

        self.analysis_label = _label("prompt.analysis")
        self.analysis = _editor("prompt.analysis")
        self.analysis.setReadOnly(True)
        layout.addWidget(self.analysis_label)
        layout.addWidget(self.analysis, 2)
        self.output_label = _label("prompt.output")
        layout.addWidget(self.output_label)
        self.output = _editor("prompt.output")
        self.output.setPlaceholderText(t("prompt.output_hint"))
        layout.addWidget(self.output, 4)
        footer = QHBoxLayout()
        footer.addWidget(_label("prompt.manual", "secondary"), 1)
        self.copy = _button("prompt.copy", self._copy)
        self.copy.setToolTip(t("prompt.copy") + " (Ctrl+Shift+C)")
        footer.addWidget(self.copy)
        layout.addLayout(footer)

        self._group.buttonClicked.connect(self._selection_changed)
        for box in (*self.modes.values(), self.deepen, self.bundle):
            box.clicked.connect(self._selection_changed)
        self.explain.clicked.connect(self._mark_changed)
        self.input.textChanged.connect(self._input_changed)
        self.output.textChanged.connect(self.refresh_actions)
        for sequence, button in (("Ctrl+Return", self.generate), ("Ctrl+Shift+C", self.copy)):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(button.click)
        self.refresh_service()
        self.input.setFocus()

    def open_task(self, text: str = ""):
        self.refresh_service()
        if text:
            self._cancel()
            self._replace_input(text)
        elif not self.isVisible() and not self._recording:
            draft = self.input.toPlainText()
            if (self._prefilled or not draft.strip()) and draft != self._controller.last_dictation:
                self._load_last()
                self._prefilled = True
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()

    def _replace_input(self, text):
        # Keep the previous draft recoverable with Undo.
        self.input.selectAll()
        self.input.insertPlainText(text)
        self.input.selectAll()
        self.input.setFocus()

    def _load_last(self):
        self._replace_input(self._controller.last_dictation)

    def _input_changed(self):
        self._prefilled = False
        self._mark_changed()

    def _mark_changed(self):
        if self.output.toPlainText():
            self.output_label.setText(t("prompt.previous"))
        if not self.explain.isChecked():
            self.analysis.clear()
        self.show_message("")
        self.refresh_actions()

    def _selection_changed(self):
        if not any(box.isChecked() for box in self.modes.values()):
            self.modes[PromptMode.IMPROVE].setChecked(True)
        self.explain.setEnabled(self.deepen.isChecked())
        if not self.deepen.isChecked():
            self.explain.setChecked(False)
        self._mark_changed()
        values = {
            "prompt_target": self._target(),
            "prompt_modes": [mode.value for mode, box in self.modes.items() if box.isChecked()],
            "prompt_deepen": self.deepen.isChecked(),
            "prompt_bundle_checks": self.bundle.isChecked(),
        }
        saved = self._config.features
        if all(saved.get(k) == v for k, v in values.items()):
            return
        for key, value in values.items():
            self._config.set_feature(key, value)
        # A normal save removes legacy credentials. Leave migration to Settings.
        if self._config.has_legacy_openai_api_key or self._config.has_unsafe_llm_base_url:
            self.show_message("prompt.save_error", "warning")
            return
        try:
            self._config.save()
        except (ConfigError, OSError):
            self.show_message("prompt.save_error", "warning")

    def _target(self):
        return next(key for key, button in self.targets.items() if button.isChecked())

    def refresh_service(self):
        service = self._controller.llm_service
        self._ready = service.is_available() and bool((service.model or "").strip())
        if self._ready:
            name = t(f"mainwindow.provider.{self._config.llm_provider}")
            self.provider.setText(t("prompt.provider").format(provider=name, model=service.model))
        else:
            self.provider.setText(t("prompt.setup"))
        theme.set_status_role(self.provider, None if self._ready else "warning")
        self.refresh_actions()

    def refresh_actions(self):
        busy = self._pending is not None
        locked = busy or self._recording
        self.record.setEnabled(not busy and (
            self._controller.state == "IDLE" or (self._recording and self._controller.state == "RECORDING")
        ))
        self.last.setEnabled(not locked and bool(self._controller.last_dictation))
        self.input.setReadOnly(locked)
        self.options.setEnabled(not busy)
        self.settings.setEnabled(not locked)
        self.generate.setEnabled(self._ready and not locked and bool(self.input.toPlainText().strip()))
        self.generate.setVisible(not busy)
        self.cancel.setVisible(busy)
        self.progress.setVisible(busy)
        show_analysis = self.explain.isChecked() and bool(self.analysis.toPlainText())
        self.analysis_label.setVisible(show_analysis)
        self.analysis.setVisible(show_analysis)
        self.output.setReadOnly(busy)
        self.copy.setEnabled(not busy and bool(self.output.toPlainText().strip()))

    def show_message(self, key, role=None):
        self.message.setText(t(key) if key else "")
        theme.set_status_role(self.message, role)
        self.message.setVisible(bool(key))

    def _toggle_recording(self):
        self.show_message("")
        self._controller.toggle_prompt_recording()

    def update_recording(self, state, for_prompt):
        self._recording = for_prompt
        key = "prompt.record"
        if for_prompt:
            key = "prompt.stop" if state == "RECORDING" else "mainwindow.status.transcribing"
        self.record.setText(t(key))
        self.refresh_actions()

    def append_dictation(self, text):
        # Only replace an untouched, automatically suggested previous task.
        if self._prefilled:
            self._replace_input(text)
        else:
            self.input.appendPlainText(text)
        self.input.moveCursor(QTextCursor.MoveOperation.End)
        self._prefilled = False
        self.show_message("prompt.recorded", "success")

    def _generate(self):
        if not self.generate.isEnabled():
            return
        options = PromptOptions(
            target=self._target(),
            modes=frozenset(mode for mode, box in self.modes.items() if box.isChecked()),
            deepen=self.deepen.isChecked(),
            explain=self.deepen.isChecked() and self.explain.isChecked(),
            bundle_checks=self.bundle.isChecked(),
            language=get_language(),
            custom_terms=tuple(self._config.custom_terms),
        )
        if self._output_edited() and not self._confirm_replace():
            return
        job = _Generate(self._controller.llm_service, self.input.toPlainText(), options)
        self._pending = job.cancelled
        job.signals.finished.connect(self._finished)
        if self.prompt_text:
            self.output_label.setText(t("prompt.previous"))
        self.show_message("prompt.working")
        self.refresh_actions()
        self._threads = [th for th in self._threads if th.is_alive()]
        thread = Thread(target=job.run, name="prompt-generate", daemon=True)
        self._threads.append(thread)
        thread.start()

    def _output_edited(self) -> bool:
        text = self.output.toPlainText()
        return bool(text.strip()) and text != self._last_generated

    def _confirm_replace(self) -> bool:
        box = QMessageBox(QMessageBox.Icon.Question, t("prompt.title"), t("prompt.replace.text"),
                          QMessageBox.StandardButton.NoButton, self)
        replace = box.addButton(t("prompt.replace.confirm"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(t("button.cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(box.buttons()[-1])
        box.exec()
        return box.clickedButton() is replace

    def _cancel(self):
        if self._pending is None:
            return
        # rewrite_raw is synchronous. Invalidate queued and in-flight replies
        # without closing the shared client or waiting on the GUI thread.
        self._pending.set()
        self._pending = None
        self.show_message("prompt.cancelled", "warning")
        self.refresh_actions()

    @pyqtSlot(object, str, str, str)
    def _finished(self, token, analysis, prompt, error):
        if token is not self._pending:
            return
        self._pending = None
        if error:
            self.show_message(error, "error")
        else:
            self.analysis.setPlainText(analysis)
            # A cursor edit keeps Undo available for the previous prompt.
            self.output.setReadOnly(False)
            self.output.selectAll()
            self.output.insertPlainText(prompt)
            self.output.moveCursor(QTextCursor.MoveOperation.Start)
            self._last_generated = self.output.toPlainText()
            self.output_label.setText(t("prompt.output"))
            self.show_message("")
        self.refresh_actions()

    @property
    def prompt_text(self) -> str:
        return self.output.toPlainText()

    def _copy(self):
        if self.copy.isEnabled():
            QApplication.clipboard().setText(self.prompt_text)
            self.show_message("prompt.copied", "success")

    def reject(self):
        self._cancel()
        if self._recording and self._controller.state == "RECORDING":
            self._controller.toggle_prompt_recording()
            if self._controller.state == "RECORDING":
                return
        super().reject()
