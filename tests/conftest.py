"""Tests never reach the internet: outgoing sockets are blocked except loopback (FR-014)."""
import ipaddress
import socket

import pytest

_real_connect = socket.socket.connect


def _is_loopback(address) -> bool:
    if isinstance(address, tuple) and address:
        host = address[0]
        if host in ("localhost", ""):
            return True
        try:
            return ipaddress.ip_address(host).is_loopback
        except ValueError:
            return False
    return True  # AF_UNIX and friends


@pytest.fixture(autouse=True)
def _no_internet(monkeypatch):
    def guarded(self, address):
        if not _is_loopback(address):
            raise RuntimeError(f"network access blocked in tests: {address!r}")
        return _real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded)
    monkeypatch.setattr(socket, "getaddrinfo", _guard_getaddrinfo(socket.getaddrinfo))


def _guard_getaddrinfo(real):
    def guarded(host, *args, **kwargs):
        if host not in (None, "localhost", "127.0.0.1", "::1", ""):
            raise RuntimeError(f"DNS lookup blocked in tests: {host!r}")
        return real(host, *args, **kwargs)

    return guarded
