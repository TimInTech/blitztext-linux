"""SegmentPlayer: timeline, waiting for segments, pause, seeking and finishing."""
from __future__ import annotations

import time
import wave
from pathlib import Path

import pytest

from app.tts_player import SegmentPlayer


@pytest.fixture
def qapp():
    from PyQt6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def make_wav(path: Path, ms: int, rate: int = 8000) -> str:
    with wave.open(str(path), "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(b"\x00\x00" * int(rate * ms / 1000))
    return str(path)


def wait_until(qapp, predicate, timeout=3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


@pytest.fixture
def make_player(qapp, tmp_path):
    players = []

    def factory(program="sleep", args=("5",)):
        commands = []

        def command(path):
            commands.append(path)
            return program, list(args)

        player = SegmentPlayer(command=command, temp_dir=str(tmp_path))
        player.commands = commands
        players.append(player)
        return player

    yield factory
    for player in players:
        player.stop()
    qapp.processEvents()


def test_waits_for_missing_segment_then_plays(make_player, tmp_path):
    player = make_player()
    player.reset(2)
    player.play()
    assert player.state() == SegmentPlayer.WAITING

    player.set_segment(0, make_wav(tmp_path / "a.wav", 1000), 1000)
    assert player.state() == SegmentPlayer.PLAYING
    assert player.commands == [str(tmp_path / "a.wav")]
    assert player.duration_ms() == 1000


def test_pause_freezes_position_and_resume_continues(make_player, qapp, tmp_path):
    player = make_player()
    player.reset(1)
    player.set_segment(0, make_wav(tmp_path / "a.wav", 5000), 5000)
    player.play()
    time.sleep(0.15)
    player.pause()
    assert player.state() == SegmentPlayer.PAUSED
    frozen = player.position_ms()
    time.sleep(0.15)
    assert player.position_ms() == frozen
    player.play()
    assert player.state() == SegmentPlayer.PLAYING
    assert player.commands == [str(tmp_path / "a.wav")]  # resumed, not restarted


def test_seek_into_next_segment_plays_trimmed_copy(make_player, tmp_path):
    player = make_player()
    player.reset(2)
    player.set_segment(0, make_wav(tmp_path / "a.wav", 2000), 2000)
    player.set_segment(1, make_wav(tmp_path / "b.wav", 3000), 3000)
    segments = []
    player.segment_changed.connect(segments.append)
    player.play()

    player.seek(3000)  # 1 s into the second segment

    assert player.current_index() == 1
    assert segments[-1] == 1
    trimmed = player.commands[-1]
    assert trimmed != str(tmp_path / "b.wav") and Path(trimmed).exists()
    assert 2990 <= player.position_ms() <= 3300

    player.skip(-10_000)
    assert player.current_index() == 0
    assert not Path(trimmed).exists()  # trimmed copies are cleaned up


def test_plays_all_segments_and_finishes(make_player, qapp, tmp_path):
    player = make_player(program="true", args=())
    player.reset(2)
    player.set_segment(0, make_wav(tmp_path / "a.wav", 100), 100)
    player.set_segment(1, make_wav(tmp_path / "b.wav", 100), 100)
    finished = []
    player.finished.connect(lambda: finished.append(True))
    player.play()

    assert wait_until(qapp, lambda: finished)
    assert player.state() == SegmentPlayer.STOPPED
    assert player.commands == [str(tmp_path / "a.wav"), str(tmp_path / "b.wav")]


def test_missing_player_binary_reports_error(make_player, qapp, tmp_path):
    player = make_player(program="/nonexistent/paplay", args=())
    player.reset(1)
    player.set_segment(0, make_wav(tmp_path / "a.wav", 100), 100)
    errors = []
    player.error.connect(errors.append)
    player.play()
    assert wait_until(qapp, lambda: errors)
    assert errors == ["player-not-found"]
    assert player.state() == SegmentPlayer.STOPPED
