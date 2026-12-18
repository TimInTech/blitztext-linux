"""Offscreen import through the actual Qt drop handlers."""
import os
from contextlib import nullcontext
from unittest.mock import Mock

import pytest

pytestmark = pytest.mark.skipif(os.getenv("WHISPER_GUI_TESTS") != "1", reason="Qt")


def test_drop_order_progress_history_and_read(tmp_path, monkeypatch):
    from PyQt6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
    from PyQt6.QtGui import QDragEnterEvent, QDropEvent
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication
    from app import import_dialog as module
    from app.config import Config
    from app.history_panel import HistoryPanel
    from app.i18n import t
    from app.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    controller = Mock(config=Config(tmp_path))
    controller.config.backend = "openai-cloud"
    panel = HistoryPanel()
    controller._ensure_history_panel.return_value = panel
    panel.next_recording_key = "pending"
    window = MainWindow(controller)
    window.show()
    mime = QMimeData()
    paths = [tmp_path / name for name in (
        "10.mp3", "2.ogg", "1.opus", "bad.txt", "11.m4a", "12.wav"
    )]
    for path in paths:
        path.touch()
    mime.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
    args = (Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    for event in (QDragEnterEvent(QPoint(20, 20), *args), QDropEvent(QPointF(20, 20), *args)):
        app.sendEvent(window, event)
        assert event.isAccepted()
    dialog = window.findChild(module.ImportDialog)
    assert dialog.isVisible()
    assert "bad.txt" in dialog.warning.toPlainText()
    files = dialog.files
    assert [files.item(i).text() for i in range(files.count())] == [
        "1.opus", "2.ogg", "10.mp3", "11.m4a", "12.wav"
    ]
    files.setFocus()
    app.processEvents()
    QTest.keyClick(files, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
    assert files.item(0).text() == "2.ogg"
    files.setCurrentRow(4)
    QTest.keyClick(files, Qt.Key.Key_Delete)
    assert files.count() == 4
    monkeypatch.setattr(module.audio_import, "to_wav", nullcontext)
    engine = Mock(side_effect=lambda path, **kw: path.stem if path.stem != "10" else "")
    monkeypatch.setattr(module, "transcribe", engine)
    progress = []
    dialog.progress.valueChanged.connect(progress.append)
    dialog.start.click()
    assert not dialog.up.isEnabled()
    for _ in range(200):
        if dialog.batch is None:
            break
        QTest.qWait(10)
    assert dialog.batch is None
    assert progress == [0, 1, 2, 3, 4]
    assert all(call.kwargs["backend"] == "faster-whisper" for call in engine.call_args_list)
    assert t("import.skipped") in files.item(2).text() and "10.mp3" in files.item(2).text()
    text = "2\n\n1\n\n11"
    assert dialog.result.toPlainText() == text
    dialog.read.click()
    controller._tts_window.set_text.assert_called_once_with(text)
    assert panel._entries[0].text == text
    assert panel._entry_widgets[0].transcribe_button.isHidden()
    assert panel._entry_widgets[0].rewrite_button.isHidden()
    panel.add_entry("next recording")
    assert panel._entries[0].cache_key == "pending"
    assert not panel._entry_widgets[0].transcribe_button.isHidden()
    assert not panel._entry_widgets[0].rewrite_button.isHidden()
    dialog.up.click()
    assert not dialog.read.isEnabled()
    dialog.close()
    window.close()
    panel.close()
