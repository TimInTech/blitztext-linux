"""Help pop-up: content, hotkey label and the main window button."""
from __future__ import annotations

import os

import pytest

from app.help_dialog import HelpDialog, record_key_label
from app.i18n import LANGUAGES, TRANSLATIONS, set_language

pytestmark = pytest.mark.skipif(not os.environ.get("WHISPER_GUI_TESTS"), reason="needs Qt offscreen")


@pytest.fixture(autouse=True)
def _lang():
    yield
    set_language("de")


def test_record_key_label():
    set_language("de")
    assert record_key_label("KEY_LEFTALT") == "Alt (links)"
    assert record_key_label("KEY_RIGHTCTRL") == "Ctrl (rechts)"
    assert record_key_label("KEY_RIGHTALT") == "AltGr"
    assert record_key_label("KEY_SCROLLLOCK") == "Scroll Lock"


@pytest.mark.parametrize("lang", LANGUAGES)
def test_help_keys_exist_in_both_languages(lang):
    for feature in ("dictation", "ai", "edit", "prompt", "tts", "history", "collection", "agent", "tray", "settings"):
        assert TRANSLATIONS[lang][f"help.feature.{feature}.name"]
        assert TRANSLATIONS[lang][f"help.feature.{feature}.text"]


@pytest.fixture
def qapp():
    from PyQt6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_dialog_builds(qapp):
    from PyQt6.QtWidgets import QLabel
    dialog = HelpDialog(None, "KEY_LEFTALT", "hold")
    texts = " ".join(label.text() for label in dialog.findChildren(QLabel))
    assert "Ctrl+E" in texts and "Alt (links)" in texts
    dialog.deleteLater()


def test_main_window_button_opens_help_with_configured_key(qapp, tmp_path, monkeypatch):
    from unittest.mock import Mock

    from PyQt6.QtWidgets import QLabel

    from app.config import Config
    from app.main_window import MainWindow

    config = Config(tmp_path)
    config.transcription_hotkey = "KEY_RIGHTALT"
    config.hotkey_mode = "toggle"
    shown = []
    monkeypatch.setattr(
        HelpDialog, "exec",
        lambda self: shown.append(" ".join(label.text() for label in self.findChildren(QLabel))),
    )
    window = MainWindow(Mock(config=config))
    window._btn_help.click()
    assert len(shown) == 1
    assert "AltGr" in shown[0]
    window.deleteLater()
