"""Non-modal, local audio import in the user's chosen order."""
from __future__ import annotations

from pathlib import Path
from threading import Event

from PyQt6.QtCore import QObject, QRunnable, Qt, QThreadPool, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPlainTextEdit,
    QProgressBar, QPushButton, QVBoxLayout,
)

from app import audio_import, theme
from app.i18n import t
from app.transcribe import transcribe


class _Signals(QObject):
    progress = pyqtSignal(int, str)
    finished = pyqtSignal(str)


class _Batch(QRunnable):
    def __init__(self, paths, config):
        super().__init__()
        self.paths = paths
        self.options = dict(
            backend="openai-whisper" if config.backend == "openai-whisper" else "faster-whisper",
            model=config.model, language=config.language, custom_terms=list(config.custom_terms),
        )
        self.signals = _Signals()
        self.cancelled = Event()

    def run(self):
        parts = []
        for row, path in enumerate(self.paths):
            if self.cancelled.is_set():
                return
            self.signals.progress.emit(row, "working")
            try:
                with audio_import.to_wav(path) as wav:
                    text = transcribe(wav, **self.options).strip()
            except Exception:
                # Do not expose engine diagnostics or transcript contents.
                text = ""
            if text:
                parts.append(text)
            self.signals.progress.emit(row, "done" if text else "skipped")
        self.signals.finished.emit(audio_import.merge_transcripts(parts))


def _ordered_files(urls):
    paths, skipped = [], []
    for url in urls:
        if url.isLocalFile() and len(paths) < audio_import.MAX_FILES:
            paths.append(Path(url.toLocalFile()))
        else:
            skipped.append(url.fileName() or url.scheme())
    # Revalidate the survivors if a file disappears between inspections.
    while paths:
        try:
            return audio_import.sort_inputs(paths), skipped
        except ValueError as exc:
            bad = {path for path, _ in exc.args[0]}
            skipped.extend(path.name for path in paths if path in bad)
            paths = [path for path in paths if path not in bad]
    return [], skipped


class ImportDialog(QDialog):
    def __init__(self, urls, controller, parent):
        super().__init__(parent)
        self.setObjectName("appDialog")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(t("import.title"))
        self.resize(510, 420)
        self.controller = controller
        self.batch = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)
        title = QLabel(t("import.order"))
        title.setProperty("role", "group")
        layout.addWidget(title)
        self.files = QListWidget()
        self.files.setAccessibleName(t("import.order"))
        layout.addWidget(self.files, 1)
        paths, skipped = _ordered_files(urls)
        for path in paths:
            item = QListWidgetItem(path.name, self.files)
            item.setData(Qt.ItemDataRole.UserRole, path)
            item.setToolTip(str(path))
        self.files.setCurrentRow(0)
        if skipped:
            warning = t("import.invalid").format(names=", ".join(skipped))
            self.warning = QPlainTextEdit()
            self.warning.setPlainText(warning)
            self.warning.setReadOnly(True)
            self.warning.setMaximumHeight(44)
            layout.addWidget(self.warning)
        tools = QHBoxLayout()
        layout.addLayout(tools)
        self.up = QPushButton(t("import.up"))
        self.down = QPushButton(t("import.down"))
        self.remove = QPushButton(t("import.remove"))
        for button, key, slot in (
            (self.up, "Alt+Up", lambda: self.move_file(-1)),
            (self.down, "Alt+Down", lambda: self.move_file(1)),
            (self.remove, "Delete", self.remove_file),
        ):
            tools.addWidget(button)
            button.clicked.connect(slot)
            shortcut = QShortcut(QKeySequence(key), self.files)
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.activated.connect(button.click)
            button.setToolTip(QKeySequence(key).toString(QKeySequence.SequenceFormat.NativeText))
        self.progress = QProgressBar()
        self.progress.hide()
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName(t("import.title"))
        layout.addWidget(self.progress)
        result_title = QLabel(t("import.result_heading"))
        result_title.setProperty("role", "group")
        layout.addWidget(result_title)
        self.result = QPlainTextEdit()
        self.result.setReadOnly(True)
        self.result.setPlaceholderText(t("import.result"))
        self.result.setAccessibleName(t("import.result"))
        layout.addWidget(self.result, 1)
        theme.soft_shadow(self.files)
        theme.soft_shadow(self.result)
        actions = QHBoxLayout()
        layout.addLayout(actions)
        self.start = QPushButton(t("import.start"))
        self.start.setObjectName("primaryAction")
        self.start.setDefault(True)
        self.start.clicked.connect(self.transcribe_files)
        self.read = QPushButton(t("import.read"))
        self.read.clicked.connect(self.read_result)
        actions.addWidget(self.start)
        actions.addWidget(self.read)
        self.files.currentRowChanged.connect(self.update_buttons)
        self.finished.connect(self.stop_batch)
        self.update_buttons()

    def update_buttons(self):
        row = self.files.currentRow()
        idle = self.batch is None
        self.up.setEnabled(idle and row > 0)
        self.down.setEnabled(idle and 0 <= row < self.files.count() - 1)
        self.remove.setEnabled(idle and row >= 0)
        self.start.setEnabled(idle and self.files.count() > 0)
        self.read.setEnabled(idle and bool(self.result.toPlainText()))

    def move_file(self, delta):
        row = self.files.currentRow()
        self.files.insertItem(row + delta, self.files.takeItem(row))
        self.files.setCurrentRow(row + delta)
        self.reset_result()

    def remove_file(self):
        self.files.takeItem(self.files.currentRow())
        self.reset_result()

    def reset_result(self):
        self.result.clear()
        self.progress.hide()
        for row in range(self.files.count()):
            item = self.files.item(row)
            item.setText(item.data(Qt.ItemDataRole.UserRole).name)
        self.update_buttons()

    def transcribe_files(self):
        self.reset_result()
        paths = [self.files.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.files.count())]
        self.batch = _Batch(paths, self.controller.config)
        self.update_buttons()
        self.progress.setRange(0, len(paths))
        self.progress.setValue(0)
        self.progress.show()
        self.batch.signals.progress.connect(self.show_progress)
        self.batch.signals.finished.connect(self.show_result)
        QThreadPool.globalInstance().start(self.batch)

    def stop_batch(self):
        if self.batch:
            self.batch.cancelled.set()

    def show_progress(self, row, state):
        item = self.files.item(row)
        name = item.data(Qt.ItemDataRole.UserRole).name
        item.setText(f"{t('import.' + state)} · {name}")
        self.files.scrollToItem(item)
        self.progress.setValue(row if state == "working" else row + 1)

    def show_result(self, text):
        if self.batch.cancelled.is_set():
            return
        self.batch = None
        self.result.setPlainText(text)
        if text:
            # None consumes the pending recording key. Imports have no cached recording.
            self.controller._ensure_history_panel().add_entry(text, source="import", cache_key="")
        self.update_buttons()

    def read_result(self):
        self.controller.show_tts_window()
        self.controller._tts_window.set_text(self.result.toPlainText())
