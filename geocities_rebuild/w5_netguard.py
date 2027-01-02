"""Procedural in-process network guard for W5.1 synthetic roles.

This monkeypatches standard-library socket entry points and records denied
attempts. It is not an OS firewall, network namespace or sandbox.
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
        self.installed = False
        self._originals = {}

    def _deny(self, operation, address=None):
        self.attempts += 1
        if self.log_path is not None:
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
        raise RuntimeError("W5_NETWORK_DENIED:" + operation)

    def install(self):
        if self.installed:
            return self
        guard = self
        self._originals = {
            "connect": socket.socket.connect,
            "connect_ex": socket.socket.connect_ex,
            "create_connection": socket.create_connection,
            "getaddrinfo": socket.getaddrinfo,
        }

        def deny_connect(sock, address):
            guard._deny("socket.connect", address)

        def deny_connect_ex(sock, address):
            guard._deny("socket.connect_ex", address)

        def deny_create(address, *args, **kwargs):
            guard._deny("socket.create_connection", address)

        def deny_getaddrinfo(host, port, *args, **kwargs):
            guard._deny("socket.getaddrinfo", f"{host}:{port}")

        socket.socket.connect = deny_connect
        socket.socket.connect_ex = deny_connect_ex
        socket.create_connection = deny_create
        socket.getaddrinfo = deny_getaddrinfo
        self.installed = True
        return self

    def restore(self):
        if not self.installed:
            return
        socket.socket.connect = self._originals["connect"]
        socket.socket.connect_ex = self._originals["connect_ex"]
        socket.create_connection = self._originals["create_connection"]
        socket.getaddrinfo = self._originals["getaddrinfo"]
        self.installed = False


def install_from_env(role):
    return NetworkGuard(os.environ.get("W5_NETWORK_LOG"), role=role).install()
