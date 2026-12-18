import subprocess
from unittest.mock import patch

import pytest

from app.focus_service import active_window_id, same_target


@pytest.mark.parametrize("session,tool", [("x11", "xdotool"), ("wayland", "kdotool")])
def test_focus(monkeypatch, session, tool):
    monkeypatch.setenv("XDG_SESSION_TYPE", session)
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    with patch("app.focus_service.subprocess.run") as run:
        run.return_value.stdout = "42\n"
        assert same_target(active_window_id(), "42")
        run.assert_called_once_with([tool, "getactivewindow"], timeout=2, check=True,
                                    capture_output=True, text=True)
        run.return_value.stdout = " "
        assert active_window_id() is None
        for error in (FileNotFoundError(), subprocess.TimeoutExpired(tool, 2),
                      subprocess.CalledProcessError(1, tool)):
            run.side_effect = error
            assert active_window_id() is None


def test_unknown():
    with patch.dict("os.environ", {"XDG_SESSION_TYPE": "wayland", "DISPLAY": ":1"}, clear=True):
        assert active_window_id() is None
    assert not same_target(None, None)
    assert not same_target("1", "2")
    assert not same_target("", "")
