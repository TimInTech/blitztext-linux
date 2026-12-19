import os

import pytest

pytest.importorskip("PyQt6.QtNetwork")
from PyQt6.QtCore import QCoreApplication
from PyQt6.QtNetwork import QLocalServer

from app.single_instance import SingleInstance


@pytest.fixture
def qapp():
    from PyQt6.QtCore import QCoreApplication
    from PyQt6.QtWidgets import QApplication

    return QCoreApplication.instance() or QApplication([])


@pytest.fixture
def sock(tmp_path):
    return str(tmp_path / "bt.sock")


def test_second_instance_signals_first(qapp, sock):
    shown = []
    first = SingleInstance(sock)
    assert first.acquire(lambda: shown.append(1))
    second = SingleInstance(sock)
    assert second.acquire(lambda: None) is False
    for _ in range(20):
        QCoreApplication.processEvents()
        if shown:
            break
    assert shown
    first.release()


def test_stale_socket_file_is_replaced(qapp, sock):
    server = QLocalServer()
    assert server.listen(sock)
    server.close()
    # Simulate a crash: leave the socket file behind without a listener.
    open(sock, "a").close() if not os.path.exists(sock) else None
    guard = SingleInstance(sock)
    assert guard.acquire(lambda: None)
    guard.release()


def test_signal_handlers_call_quit_callback(qapp):
    import signal

    from app.blitztext_linux import install_signal_handlers

    calls = []
    old = signal.getsignal(signal.SIGINT), signal.getsignal(signal.SIGTERM)
    try:
        timer = install_signal_handlers(lambda: calls.append(1))
        assert timer.isActive() and timer.interval() <= 500
        signal.getsignal(signal.SIGINT)(signal.SIGINT, None)
        signal.getsignal(signal.SIGTERM)(signal.SIGTERM, None)
        assert calls == [1, 1]
        timer.stop()
    finally:
        signal.signal(signal.SIGINT, old[0])
        signal.signal(signal.SIGTERM, old[1])
