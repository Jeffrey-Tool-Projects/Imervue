"""Hand files to the Imervue that is already running instead of starting another.

Double-clicking three photos in Explorer started three copies of Imervue,
each loading its settings, plugins and library. The first one to start now
listens on a per-user local socket; a later launch sends it the paths it was
given (one JSON line) and exits, and the running window opens them, each
file in a tab of its own. ``--new-window`` still starts a separate copy.
"""
from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

logger = logging.getLogger("Imervue.single_instance")

_CONNECT_TIMEOUT_MS = 500
_MAX_REQUEST_BYTES = 1 << 20


def instance_server_name(home: str | None = None) -> str:
    """The local socket name for this user (so two accounts never share an instance)."""
    owner = str(Path.home()) if home is None else home
    digest = hashlib.sha256(owner.encode("utf-8")).hexdigest()[:16]
    return f"imervue-{digest}"


def encode_request(paths: list[str]) -> bytes:
    """One request line: ``{"open": [...]}`` (an empty list just brings the window up)."""
    return (json.dumps({"open": [str(p) for p in paths]}) + "\n").encode("utf-8")


def decode_request(data: bytes) -> list[str] | None:
    """The paths a request asks to open, or ``None`` for anything malformed."""
    try:
        message = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    paths = message.get("open") if isinstance(message, dict) else None
    if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
        return None
    return paths


def send_to_running_instance(paths: list[str], name: str | None = None) -> bool:
    """Give *paths* to a running Imervue; ``False`` when none is listening."""
    socket = QLocalSocket()
    socket.connectToServer(name or instance_server_name())
    if not socket.waitForConnected(_CONNECT_TIMEOUT_MS):
        return False
    socket.write(encode_request(paths))
    sent = socket.waitForBytesWritten(_CONNECT_TIMEOUT_MS)
    socket.disconnectFromServer()
    return sent


class InstanceServer(QObject):
    """Listens for later launches and emits the paths each one asked to open."""

    open_requested = Signal(list)

    def __init__(self, parent: QObject | None = None, name: str | None = None) -> None:
        super().__init__(parent)
        self._name = name or instance_server_name()
        self._server = QLocalServer(self)
        self._server.newConnection.connect(self._accept)

    def listen(self) -> bool:
        """Start listening; a socket left by a crashed run is removed first."""
        if self._server.listen(self._name):
            return True
        QLocalServer.removeServer(self._name)
        if self._server.listen(self._name):
            return True
        logger.warning("Cannot listen for other launches: %s", self._server.errorString())
        return False

    def close(self) -> None:
        """Stop listening (the window is closing)."""
        self._server.close()

    def _accept(self) -> None:
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            socket.readyRead.connect(lambda s=socket: self._read(s))
            socket.disconnected.connect(socket.deleteLater)

    def _read(self, socket: QLocalSocket) -> None:
        # Every complete line now: readyRead does not fire again for data
        # that already arrived with an earlier line.
        while socket.canReadLine():
            paths = decode_request(bytes(socket.readLine()))
            if paths is None:
                logger.warning("Ignored a malformed request from another launch")
                continue
            self.open_requested.emit(paths)
        if socket.bytesAvailable() > _MAX_REQUEST_BYTES:
            socket.abort()
