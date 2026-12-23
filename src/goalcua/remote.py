from __future__ import annotations

import base64
import os
import tempfile
from urllib.parse import urlparse
from pathlib import Path
from typing import Any

import httpx

from .drivers.base import Driver, Observation


class RemoteWindowsDriver:
    platform = "win32"

    def __init__(
        self,
        base_url: str,
        token: str,
        ca_file: str | Path | None = None,
        timeout: float = 30,
        transport: httpx.BaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        parsed = urlparse(self.base_url)
        if parsed.scheme != "https" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("remote Windows agent requires HTTPS outside loopback")
        self.token = token
        self.timeout = timeout
        self.transport = transport
        self.client = httpx.Client(
            timeout=timeout,
            verify=str(ca_file) if ca_file else True,
            transport=transport,
        )
        self._screenshots: set[str] = set()

    def capabilities(self) -> list[str]:
        return ["remote", "screenshot", "uiautomation", "input"]

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    def observe(self) -> Observation:
        response = self.client.get(f"{self.base_url}/observe", headers=self._headers())
        response.raise_for_status()
        payload = response.json()
        data = payload["observation"]
        screenshot_path = None
        if payload.get("screenshot_base64"):
            handle = tempfile.NamedTemporaryFile(prefix="goalcua-remote-", suffix=".png", delete=False)
            handle.write(base64.b64decode(payload["screenshot_base64"]))
            handle.close()
            screenshot_path = handle.name
            self._screenshots.add(screenshot_path)
        return Observation(
            observation_id=data.get("observation_id"),
            screenshot_path=screenshot_path,
            elements=data.get("elements", []),
            focused_element=data.get("focused_element"),
            active_app=data.get("active_app"),
            metadata=data.get("metadata", {}),
        )

    def execute(self, command: dict[str, Any]) -> dict[str, Any]:
        response = self.client.post(f"{self.base_url}/execute", headers=self._headers(), json=command)
        response.raise_for_status()
        return response.json()

    def close(self) -> None:
        client = getattr(self, "client", None)
        if client is not None:
            client.close()
            self.client = None
        for path in list(getattr(self, "_screenshots", set())):
            try:
                os.unlink(path)
            except FileNotFoundError:
                pass
        if hasattr(self, "_screenshots"):
            self._screenshots.clear()

    def __del__(self):
        self.close()
