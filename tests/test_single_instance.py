"""A later launch hands its files to the running Imervue instead of starting another."""
from __future__ import annotations

import uuid

import pytest

from Imervue.system import single_instance as si


def test_the_server_name_is_per_user_and_stable():
    assert si.instance_server_name("C:/Users/a") == si.instance_server_name("C:/Users/a")
    assert si.instance_server_name("C:/Users/a") != si.instance_server_name("C:/Users/b")
    assert si.instance_server_name("C:/Users/a").startswith("imervue-")


def test_requests_round_trip():
    assert si.decode_request(si.encode_request(["a.png", "b c.jpg"])) == ["a.png", "b c.jpg"]
    assert si.decode_request(si.encode_request([])) == []


@pytest.mark.parametrize("data", [b"\xff", b"not json", b"[1]", b'{"open": "a"}',
                                  b'{"open": [1]}', b"{}"])
def test_malformed_requests_are_refused(data):
    assert si.decode_request(data) is None


def test_no_running_instance_means_start_normally(qapp):
    assert si.send_to_running_instance(["a.png"], name=f"imervue-test-{uuid.uuid4().hex}") is False


def test_a_later_launch_hands_its_files_over(qapp, pump_until):
    name = f"imervue-test-{uuid.uuid4().hex}"
    server = si.InstanceServer(None, name=name)
    received: list = []
    server.open_requested.connect(received.append)
    try:
        assert server.listen()
        # The sender blocks while the server's event loop is not turning, so
        # connect from a thread-free socket and let pump_until drive delivery.
        from PySide6.QtNetwork import QLocalSocket
        socket = QLocalSocket()
        socket.connectToServer(name)
        assert pump_until(lambda: socket.state() == QLocalSocket.LocalSocketState.ConnectedState)
        socket.write(si.encode_request(["C:/photos/a.png"]))
        socket.flush()
        assert pump_until(lambda: received, timeout=5.0)
        assert received == [["C:/photos/a.png"]]
        socket.disconnectFromServer()
    finally:
        server.close()
        server.deleteLater()


def test_a_malformed_request_is_ignored(qapp, pump_until):
    name = f"imervue-test-{uuid.uuid4().hex}"
    server = si.InstanceServer(None, name=name)
    received: list = []
    server.open_requested.connect(received.append)
    try:
        assert server.listen()
        from PySide6.QtNetwork import QLocalSocket
        socket = QLocalSocket()
        socket.connectToServer(name)
        assert pump_until(lambda: socket.state() == QLocalSocket.LocalSocketState.ConnectedState)
        socket.write(b"garbage\n")
        socket.write(si.encode_request(["ok.png"]))
        socket.flush()
        assert pump_until(lambda: received, timeout=5.0)
        assert received == [["ok.png"]]
    finally:
        server.close()
        server.deleteLater()
