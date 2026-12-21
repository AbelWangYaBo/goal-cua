from __future__ import annotations

import fcntl
import hashlib
import http.client
import ipaddress
import json
import os
import socket
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import httpx


class FileAnchor:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.head_path = self.path.with_name(self.path.name + ".head")

    @contextmanager
    def _lock(self) -> Iterator[None]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path.with_name(self.path.name + ".lock"), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def _records(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines()]

    def anchor(self, receipt_hash: str) -> dict[str, Any]:
        with self._lock():
            records = self._records()
            previous = records[-1]["hash"] if records else "0" * 64
            record = {"sequence": len(records) + 1, "receipt_hash": receipt_hash, "previous_hash": previous}
            record["hash"] = hashlib.sha256(json.dumps(record, sort_keys=True).encode("utf-8")).hexdigest()
            fd = os.open(self.path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, sort_keys=True) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            temp = self.head_path.with_name(self.head_path.name + ".tmp")
            temp.write_text(json.dumps({"sequence": record["sequence"], "hash": record["hash"]}), encoding="utf-8")
            os.replace(temp, self.head_path)
            return record

    def verify(self) -> bool:
        with self._lock():
            records = self._records()
            if not records:
                return not self.head_path.exists()
            previous = "0" * 64
            for index, record in enumerate(records, 1):
                expected = hashlib.sha256(json.dumps({k: v for k, v in record.items() if k != "hash"}, sort_keys=True).encode("utf-8")).hexdigest()
                if record["sequence"] != index or record["previous_hash"] != previous or record["hash"] != expected:
                    return False
                previous = expected
            if not self.head_path.exists():
                return False
            head = json.loads(self.head_path.read_text(encoding="utf-8"))
            return head == {"sequence": records[-1]["sequence"], "hash": records[-1]["hash"]}


class HTTPSAnchor:
    def __init__(self, url: str, allowed_hosts: list[str]):
        self.url = url
        self.allowed_hosts = set(allowed_hosts)
        self._validate()

    def _validate(self) -> list[str]:
        parsed = httpx.URL(self.url)
        if parsed.scheme != "https" or parsed.port != 443 or parsed.host not in self.allowed_hosts:
            raise ValueError("anchor must be HTTPS on port 443 and an allowed host")
        addresses = []
        for info in socket.getaddrinfo(parsed.host, 443, type=socket.SOCK_STREAM):
            address = ipaddress.ip_address(info[4][0])
            if not address.is_global:
                raise ValueError("anchor must resolve to a public address")
            addresses.append(str(address))
        return addresses

    def anchor(self, receipt_hash: str) -> dict[str, Any]:
        addresses = self._validate()
        parsed = httpx.URL(self.url)
        connection = http.client.HTTPSConnection(parsed.host, 443, timeout=10)
        connection._create_connection = lambda address, timeout, source_address=None: socket.create_connection((addresses[0], 443), timeout)
        body = json.dumps({"receipt_hash": receipt_hash}).encode("utf-8")
        path = parsed.raw_path.decode("ascii")
        try:
            connection.request("POST", path, body=body, headers={"Content-Type": "application/json"})
            response = connection.getresponse()
            data = response.read()
            if response.status >= 300:
                raise RuntimeError(f"anchor returned HTTP {response.status}")
            return json.loads(data)
        finally:
            connection.close()
