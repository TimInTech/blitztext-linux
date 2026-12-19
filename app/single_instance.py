"""Per-user single-instance guard based on a local socket in the runtime dir."""
import logging
import os
import tempfile
from pathlib import Path
from typing import Callable, Optional

from PyQt6.QtNetwork import QLocalServer, QLocalSocket

from app.safe_paths import trusted_env_dir

log = logging.getLogger(__name__)

_CONNECT_TIMEOUT_MS = 500


def default_socket_path() -> str:
    runtime = trusted_env_dir("XDG_RUNTIME_DIR")
    base = runtime if runtime is not None and runtime.is_dir() else Path(tempfile.gettempdir())
    return str(base / f"blitztext-linux-{os.getuid()}.sock")


class SingleInstance:
    """Own the per-user socket, or tell the running instance to show its window."""

    def __init__(self, path: Optional[str] = None) -> None:
        self._path = path or default_socket_path()
        self._server: Optional[QLocalServer] = None
        self._on_show: Optional[Callable[[], None]] = None

    def _notify_running(self) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(self._path)
        if not socket.waitForConnected(_CONNECT_TIMEOUT_MS):
            return False
        socket.write(b"show\n")
        socket.waitForBytesWritten(_CONNECT_TIMEOUT_MS)
        socket.disconnectFromServer()
        return True

    def acquire(self, on_show: Callable[[], None]) -> bool:
        """Return True if this process is the primary instance."""
        self._on_show = on_show
        if self._notify_running():
            return False
        # Nobody answered: a socket file left behind by a crash is stale.
        QLocalServer.removeServer(self._path)
        server = QLocalServer()
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not server.listen(self._path):
            # Lost a start-up race against another instance.
            if self._notify_running():
                return False
            log.warning("Single-instance socket unavailable (%s); continuing without guard",
                        server.errorString())
            return True
        server.newConnection.connect(self._on_connection)
        self._server = server
        return True

    def _on_connection(self) -> None:
        while self._server is not None and self._server.hasPendingConnections():
            conn = self._server.nextPendingConnection()
            conn.readyRead.connect(lambda c=conn: self._read(c))
            conn.disconnected.connect(conn.deleteLater)
            if conn.bytesAvailable():
                self._read(conn)

    def _read(self, conn: QLocalSocket) -> None:
        data = bytes(conn.readAll())
        if b"show" in data and self._on_show is not None:
            self._on_show()

    def release(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server = None
