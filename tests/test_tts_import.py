"""Audio import from the read-aloud window: button, drag and drop, dialog lifetime."""
from __future__ import annotations

import os
from unittest.mock import Mock, patch

import pytest

pytestmark = pytest.mark.skipif(os.getenv("WHISPER_GUI_TESTS") != "1", reason="Qt")


@pytest.fixture
def qapp():
    from PyQt6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture
def make_window(qapp, tmp_path):
    from app.config import Config
    from app.tts_cache import TtsAudioCache
    from app.tts_window import TtsWindow

    windows = []

    def make(handler=None):
        window = TtsWindow(Config(tmp_path), cache=TtsAudioCache(tmp_path / "cache"), import_handler=handler)
        windows.append(window)
        window.show()
        return window

    yield make
    for window in windows:
        window.close()
    qapp.processEvents()


def _drop(qapp, target, mime):
    from PyQt6.QtCore import QPoint, QPointF, Qt
    from PyQt6.QtGui import QDragEnterEvent, QDropEvent

    args = (Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    qapp.sendEvent(target, QDragEnterEvent(QPoint(5, 5), *args))
    qapp.sendEvent(target, QDropEvent(QPointF(5, 5), *args))


def test_button_passes_chosen_files_and_ignores_cancel(make_window, tmp_path):
    from app import tts_window

    handler = Mock()
    window = make_window(handler)
    assert window._btn_import.isVisible()
    with patch.object(tts_window.QFileDialog, "getOpenFileNames", return_value=([], "")):
        window._btn_import.click()
    handler.assert_not_called()
    path = str(tmp_path / "note.ogg")
    with patch.object(tts_window.QFileDialog, "getOpenFileNames", return_value=([path], "")):
        window._btn_import.click()
    assert [url.toLocalFile() for url in handler.call_args.args[0]] == [path]


def test_file_drop_on_window_and_editor_starts_import(qapp, make_window, tmp_path):
    from PyQt6.QtCore import QMimeData, QUrl

    handler = Mock()
    window = make_window(handler)
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(tmp_path / "note.ogg"))])
    _drop(qapp, window, mime)
    _drop(qapp, window._text_edit.viewport(), mime)
    assert handler.call_count == 2
    assert window._text_edit.toPlainText() == ""


def test_text_drop_does_not_import(qapp, make_window):
    from PyQt6.QtCore import QMimeData

    handler = Mock()
    window = make_window(handler)
    mime = QMimeData()
    mime.setText("plain text")
    _drop(qapp, window._text_edit.viewport(), mime)
    handler.assert_not_called()


def test_without_handler_import_is_unavailable(make_window):
    window = make_window()
    assert not window._btn_import.isVisible()
    assert not window.acceptDrops()


def test_dialog_survives_closing_the_reader(qapp, tmp_path):
    """The reader is dropped on close; the import must not be destroyed with it."""
    from types import SimpleNamespace

    from PyQt6.QtCore import QUrl
    from PyQt6.QtWidgets import QWidget

    from app.blitztext_linux import BlitztextApp
    from app.import_dialog import ImportDialog

    path = tmp_path / "note.ogg"
    path.touch()
    main, reader = QWidget(), QWidget()
    controller = SimpleNamespace(_tts_window=reader, _ensure_main_window=lambda: main)
    BlitztextApp._import_audio_from_tts(controller, [QUrl.fromLocalFile(str(path))])
    assert reader.findChild(ImportDialog) is None
    dialog = main.findChild(ImportDialog)
    assert dialog.isVisible()
    assert dialog.files.count() == 1
    dialog.close()
    qapp.processEvents()
