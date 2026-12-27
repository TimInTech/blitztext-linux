"""Lifecycle tests for TtsWindow: closing via done() and late thread signals."""
from __future__ import annotations

import time
import wave
from unittest.mock import patch

import pytest

from app.config import Config
from app import tts_window


@pytest.fixture
def qapp():
    from PyQt6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("close_via", ["accept", "reject"])
def test_done_shuts_down_playback_before_owner_releases_dialog(qapp, tmp_path, close_via):
    cfg = Config.load(tmp_path / "config.json")
    window = tts_window.TtsWindow(cfg)
    window.show()
    with patch.object(tts_window.TtsWindow, "_shutdown_playback") as shutdown:
        getattr(window, close_via)()
    shutdown.assert_called_once_with()
    window.close()
    qapp.processEvents()
