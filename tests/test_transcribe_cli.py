from contextlib import nullcontext
from pathlib import Path
import sys
from unittest.mock import Mock

import pytest

from app import blitztext_linux as main, transcribe_cli as cli


@pytest.fixture
def entry(tmp_path, monkeypatch):
    config = main.Config(tmp_path)
    config.backend = "openrouter"
    monkeypatch.setattr(main.Config, "load", lambda: config)
    monkeypatch.setattr(main, "_require_display_environment", Mock())
    monkeypatch.setattr(main, "_configure_qt_platform", Mock())

    def invoke(*args):
        monkeypatch.setattr(sys, "argv", ["blitztext-linux", *args])
        return main.main()
    return invoke


def test_no_flags_starts_tray(entry, monkeypatch):
    app = Mock()
    app.exec.return_value = 7
    tray = Mock()
    monkeypatch.setattr(main, "QApplication", Mock(return_value=app))
    monkeypatch.setattr(main, "BlitztextApp", Mock(return_value=tray))
    monkeypatch.setattr(main.theme, "apply_theme", Mock())
    monkeypatch.setattr(main.theme, "create_app_icon", Mock())
    monkeypatch.setattr(main, "install_signal_handlers", Mock())
    assert entry() == 7
    tray.show_main_window.assert_called_once_with()
    tray.stop_hotkey_worker.assert_called_once_with()


def test_help_and_missing_input(entry, capsys):
    with pytest.raises(SystemExit) as exc:
        entry("--help")
    assert exc.value.code == 0
    output = capsys.readouterr().out
    assert "--transcribe" in output and "--read" in output
    for flag in ("--read", "--transcribe"):
        with pytest.raises(SystemExit) as exc:
            entry(flag)
        assert exc.value.code != 0
    main._require_display_environment.assert_not_called()


@pytest.mark.parametrize("read", [True, False])
def test_order_and_read(entry, read, monkeypatch, capsys):
    from PyQt6 import QtWidgets
    from app import tts_window

    app = Mock()
    app.exec.return_value = 0
    window = Mock()
    monkeypatch.setattr(QtWidgets, "QApplication", Mock(return_value=app))
    monkeypatch.setattr(tts_window, "TtsWindow", Mock(return_value=window))
    monkeypatch.setattr(cli.audio_import, "to_wav", nullcontext)
    engine = Mock(side_effect=lambda path, **kw: path.stem)
    monkeypatch.setattr(cli, "transcribe", engine)
    flags = ["--read"] if read else []
    assert entry("--transcribe", "Z 1.ogg", "A.wav", *flags) == 0
    assert capsys.readouterr().out == "Z 1\n\nA\n"
    assert engine.call_args_list[0].args == (Path("Z 1.ogg"),)
    assert all(call.kwargs["backend"] == "faster-whisper" for call in engine.call_args_list)
    if read:
        window.set_text.assert_called_once_with("Z 1\n\nA")
        window.show.assert_called_once_with()
    else:
        main._require_display_environment.assert_not_called()
        QtWidgets.QApplication.assert_not_called()


def test_partial_error(entry, monkeypatch, capsys):
    monkeypatch.setattr(cli.audio_import, "to_wav", nullcontext)
    monkeypatch.setattr(cli, "transcribe", Mock(side_effect=[RuntimeError(), "OK"]))
    assert entry("--transcribe", "bad.wav", "good.wav") != 0
    output = capsys.readouterr()
    assert output.out == "OK\n"
    assert "bad.wav" in output.err
