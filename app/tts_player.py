"""Segment playlist player for read aloud, built on paplay/aplay processes.

QtMultimedia is not part of the installed PyQt6 stack, so playback keeps using
the system player. The player tracks a global timeline over all segments,
supports pause/resume (SIGSTOP/SIGCONT), seeking (restart at an offset from a
trimmed copy) and waits for segments that are still being synthesized.
"""
from __future__ import annotations

import os
import shutil
import signal
import tempfile
from pathlib import Path
from typing import Callable, Optional

from PyQt6.QtCore import QElapsedTimer, QObject, QProcess, QTimer, pyqtSignal

from app.tts_cache import trim_wav

TICK_MS = 200


def playback_command(wav_path: str) -> tuple[str, list[str]]:
    if shutil.which("paplay"):
        return "paplay", [wav_path]
    return "aplay", ["-D", "pipewire", wav_path]


class SegmentPlayer(QObject):
    STOPPED = "stopped"
    PLAYING = "playing"
    PAUSED = "paused"
    WAITING = "waiting"

    position_changed = pyqtSignal(int)   # global position in ms
    duration_changed = pyqtSignal(int)   # known total duration in ms
    segment_changed = pyqtSignal(int)    # index of the current segment, -1 = none
    state_changed = pyqtSignal(str)
    finished = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(
        self,
        parent: Optional[QObject] = None,
        command: Callable[[str], tuple[str, list[str]]] = playback_command,
        temp_dir: Optional[str] = None,
    ) -> None:
        super().__init__(parent)
        self._command = command
        self._temp_dir = temp_dir
        self._paths: list[Optional[str]] = []
        self._durations: list[int] = []
        self._index = 0
        self._offset_ms = 0          # position inside the current segment
        self._state = self.STOPPED
        self._proc: Optional[QProcess] = None
        self._trim_path: Optional[str] = None
        self._clock = QElapsedTimer()
        self._ticker = QTimer(self)
        self._ticker.setInterval(TICK_MS)
        self._ticker.timeout.connect(self._emit_position)

    # -- playlist ---------------------------------------------------------
    def reset(self, count: int) -> None:
        self._kill_process()
        self._paths = [None] * count
        self._durations = [0] * count
        self._index = 0
        self._offset_ms = 0
        self._set_state(self.STOPPED)
        self.duration_changed.emit(0)
        self.position_changed.emit(0)

    def set_segment(self, index: int, path: str, duration_ms: int) -> None:
        if not 0 <= index < len(self._paths):
            return
        self._paths[index] = path
        self._durations[index] = max(0, int(duration_ms))
        self.duration_changed.emit(self.duration_ms())
        if self._state == self.WAITING and index == self._index:
            self._start_current()

    def clear_segment(self, index: int) -> None:
        """Forget a segment whose file is gone so it is generated again."""
        if not 0 <= index < len(self._paths) or self._paths[index] is None:
            return
        self._paths[index] = None
        self._durations[index] = 0
        self.duration_changed.emit(self.duration_ms())

    def segment_count(self) -> int:
        return len(self._paths)

    def is_ready(self, index: int) -> bool:
        return 0 <= index < len(self._paths) and self._paths[index] is not None

    def all_ready(self) -> bool:
        return bool(self._paths) and all(path is not None for path in self._paths)

    def paths(self) -> list[Optional[str]]:
        return list(self._paths)

    # -- state ------------------------------------------------------------
    def state(self) -> str:
        return self._state

    def current_index(self) -> int:
        return self._index

    def duration_ms(self) -> int:
        return sum(self._durations)

    def _segment_start_ms(self, index: int) -> int:
        return sum(self._durations[:index])

    def position_ms(self) -> int:
        position = self._segment_start_ms(self._index) + self._offset_ms
        if self._state == self.PLAYING and self._clock.isValid():
            position += self._clock.elapsed()
        return min(position, self.duration_ms()) if self.all_ready() else position

    def _set_state(self, state: str) -> None:
        if state == self._state:
            return
        self._state = state
        if state == self.PLAYING:
            self._ticker.start()
        else:
            self._ticker.stop()
        self.state_changed.emit(state)

    def _emit_position(self) -> None:
        self.position_changed.emit(self.position_ms())

    # -- transport --------------------------------------------------------
    def play(self) -> None:
        if not self._paths:
            return
        if self._state == self.PAUSED:
            self._resume()
        elif self._state == self.STOPPED:
            if self._index >= len(self._paths):
                self._index, self._offset_ms = 0, 0
            self.segment_changed.emit(self._index)
            self._start_current()

    def pause(self) -> None:
        if self._state == self.PLAYING and self._proc is not None:
            pid = self._proc.processId()
            if pid:
                try:
                    os.kill(pid, signal.SIGSTOP)
                except OSError:
                    pass
            self._offset_ms += self._clock.elapsed() if self._clock.isValid() else 0
            self._clock.invalidate()
            self._set_state(self.PAUSED)
            self._emit_position()
        elif self._state == self.WAITING:
            self._set_state(self.PAUSED)

    def toggle(self) -> None:
        if self._state in (self.PLAYING, self.WAITING):
            self.pause()
        else:
            self.play()

    def stop(self) -> None:
        self._kill_process()
        self._index = 0
        self._offset_ms = 0
        self._set_state(self.STOPPED)
        self.segment_changed.emit(-1)
        self.position_changed.emit(0)

    def skip(self, delta_ms: int) -> None:
        self.seek(self.position_ms() + delta_ms)

    def seek(self, position_ms: int) -> None:
        if not self._paths:
            return
        position_ms = max(0, int(position_ms))
        index, offset = self._locate(position_ms)
        if index >= len(self._paths):
            # Seeking past the end finishes playback like a natural end.
            if self._state != self.STOPPED:
                self._finish()
            return
        changed = index != self._index
        self._index, self._offset_ms = index, offset
        if changed:
            self.segment_changed.emit(index)
        if self._state in (self.PLAYING, self.WAITING):
            self._kill_process()
            self._start_current()
        elif self._state == self.PAUSED:
            self._kill_process()  # resume restarts at the new offset
        self._emit_position()

    def _locate(self, position_ms: int) -> tuple[int, int]:
        start = 0
        for index, duration in enumerate(self._durations):
            if self._paths[index] is None:
                return index, 0
            if position_ms < start + duration:
                return index, position_ms - start
            start += duration
        return len(self._paths), 0

    def _resume(self) -> None:
        if self._proc is not None and self._proc.state() != QProcess.ProcessState.NotRunning:
            pid = self._proc.processId()
            if pid:
                try:
                    os.kill(pid, signal.SIGCONT)
                except OSError:
                    pass
            self._clock.start()
            self._set_state(self.PLAYING)
        else:
            self._start_current()

    # -- processes --------------------------------------------------------
    def _start_current(self) -> None:
        self._kill_process()
        path = self._paths[self._index] if self._index < len(self._paths) else None
        if path is None:
            self._clock.invalidate()
            self._set_state(self.WAITING)
            return
        source = path
        if self._offset_ms > 0:
            try:
                fd, trim_path = tempfile.mkstemp(prefix="blitztext-seek-", suffix=".wav", dir=self._temp_dir)
                os.close(fd)
                trim_wav(path, self._offset_ms, trim_path)
            except Exception as exc:  # pragma: no cover - defensive (disk full)
                self.error.emit(str(exc))
                self.stop()
                return
            self._trim_path = trim_path
            source = trim_path
        program, args = self._command(source)
        proc = QProcess(self)
        proc.setProgram(program)
        proc.setArguments(args)
        proc.finished.connect(self._on_process_finished)
        proc.errorOccurred.connect(self._on_process_error)
        self._proc = proc
        self._clock.start()
        self._set_state(self.PLAYING)
        proc.start()

    def _kill_process(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is not None:
            for sig in (proc.finished, proc.errorOccurred):
                try:
                    sig.disconnect()
                except TypeError:
                    pass
            if proc.state() != QProcess.ProcessState.NotRunning:
                pid = proc.processId()
                if pid:
                    try:
                        os.kill(pid, signal.SIGCONT)  # a stopped process ignores SIGTERM
                    except OSError:
                        pass
                proc.terminate()
                if not proc.waitForFinished(500):
                    proc.kill()
                    proc.waitForFinished(500)
            proc.deleteLater()
        self._clock.invalidate()
        self._drop_trim_file()

    def _drop_trim_file(self) -> None:
        if self._trim_path:
            Path(self._trim_path).unlink(missing_ok=True)
            self._trim_path = None

    def _finish(self) -> None:
        self._kill_process()
        self._index = 0
        self._offset_ms = 0
        self._set_state(self.STOPPED)
        self.segment_changed.emit(-1)
        self.position_changed.emit(0)
        self.finished.emit()

    def _on_process_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        proc = self.sender()
        if proc is not self._proc:
            return
        stderr = ""
        if exit_status != QProcess.ExitStatus.NormalExit or exit_code != 0:
            stderr = bytes(self._proc.readAllStandardError()).decode("utf-8", "replace").strip()
        self._proc = None
        if proc is not None:
            proc.deleteLater()
        self._drop_trim_file()
        if stderr or exit_status != QProcess.ExitStatus.NormalExit or exit_code != 0:
            self.stop()
            self.error.emit(stderr or f"Exit {exit_code}")
            return
        self._index += 1
        self._offset_ms = 0
        self._clock.invalidate()
        if self._index >= len(self._paths):
            self._finish()
            return
        self.segment_changed.emit(self._index)
        self._start_current()

    def _on_process_error(self, error: QProcess.ProcessError) -> None:
        if self.sender() is not self._proc:
            return
        if error == QProcess.ProcessError.FailedToStart:
            self._proc = None
            self.stop()
            self.error.emit("player-not-found")
