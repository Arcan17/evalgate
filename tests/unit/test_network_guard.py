import socket

import pytest


def test_external_connections_are_blocked():
    s = socket.socket()
    with pytest.raises(RuntimeError, match="blocked"):
        s.connect(("93.184.216.34", 80))
    s.close()


def test_dns_is_blocked_but_loopback_works():
    with pytest.raises(RuntimeError, match="blocked"):
        socket.getaddrinfo("example.com", 80)
    assert socket.getaddrinfo("127.0.0.1", 80)
