"""Minimal in-process network guard for the W4 synthetic demonstration.

This is a procedural guard (monkeypatched standard-library socket entry points),
not an operating-system firewall or network namespace.
"""
import json
import os
from pathlib import Path
import socket


class NetworkGuard:
    def __init__(self, log_path=None, role="unknown"):
        self.log_path = Path(log_path) if log_path else None
        self.role = role
        self.attempts = 0
        self._installed = False
        self._originals = {}

    def _deny(self, operation, address=None):
        self.attempts += 1
        self._write_attempt(operation, address)
        raise RuntimeError(f"W4_NETWORK_DENIED:{operation}")

    def _write_attempt(self, operation, address):
        if self.log_path is None:
            return
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps({
                    "pid": os.getpid(), "role": self.role,
                    "operation": operation, "address": str(address),
                    "attempt": self.attempts,
                }, sort_keys=True) + "\n")
        except OSError:
            pass

    def install(self):
        if self._installed:
            return self
        guard = self
        self._originals = {
            "socket.connect": socket.socket.connect,
            "socket.connect_ex": socket.socket.connect_ex,
            "socket.create_connection": socket.create_connection,
            "socket.getaddrinfo": socket.getaddrinfo,
        }

        def denied_connect(sock_self, address):
            guard._deny("socket.connect", address)

        def denied_connect_ex(sock_self, address):
            guard._deny("socket.connect_ex", address)

        def denied_create_connection(address, *args, **kwargs):
            guard._deny("socket.create_connection", address)

        def denied_getaddrinfo(host, port, *args, **kwargs):
            guard._deny("socket.getaddrinfo", f"{host}:{port}")

        socket.socket.connect = denied_connect
        socket.socket.connect_ex = denied_connect_ex
        socket.create_connection = denied_create_connection
        socket.getaddrinfo = denied_getaddrinfo
        self._installed = True
        return self

    def restore(self):
        if not self._installed:
            return
        socket.socket.connect = self._originals["socket.connect"]
        socket.socket.connect_ex = self._originals["socket.connect_ex"]
        socket.create_connection = self._originals["socket.create_connection"]
        socket.getaddrinfo = self._originals["socket.getaddrinfo"]
        self._installed = False


def install_from_env(role):
    guard = NetworkGuard(os.environ.get("W4_NETWORK_LOG"), role=role)
    return guard.install()
