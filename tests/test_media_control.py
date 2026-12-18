import subprocess
from unittest.mock import Mock, patch

import pytest

from app.media_control import pause_playing, resume


def test_multiple():
    with patch("app.media_control.subprocess.run") as run:
        run.side_effect = [Mock(stdout=s) for s in
                           ("a\nb\nc", "Playing", "", "Paused", "Playing", "", "", "")]
        paused = pause_playing()
        assert paused == ["a", "c"]
        resume(paused)
        assert [c.args[0][1:] for c in run.call_args_list] == [
            ["--list-all"], ["--player", "a", "status"], ["--player", "a", "pause"],
            ["--player", "b", "status"], ["--player", "c", "status"],
            ["--player", "c", "pause"], ["--player", "a", "play"], ["--player", "c", "play"]]
        assert all(c.kwargs["timeout"] == 2 for c in run.call_args_list)


@pytest.mark.parametrize("responses", [
    [FileNotFoundError()], [subprocess.TimeoutExpired("playerctl", 2)],
    [Mock(stdout="a"), Mock(stdout="Stopped")],
    [Mock(stdout="a"), Mock(stdout="Playing"), subprocess.CalledProcessError(1, "pause")],
])
def test_no_resume(responses):
    with patch("app.media_control.subprocess.run", side_effect=responses) as run:
        assert pause_playing() == []
        resume([])
        assert run.call_count == len(responses)


def test_resume_continues():
    with patch("app.media_control.subprocess.run", side_effect=OSError) as run:
        resume(["a", "b"])
        assert run.call_count == 2
