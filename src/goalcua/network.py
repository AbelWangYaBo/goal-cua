from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse

from .config import FrameworkConfig
from .policy import PolicyDecision


@dataclass
class NetworkRequest:
    method: str
    url: str
    headers: dict[str, str]
    body: bytes | None = None


class NetworkExecutor:
    def __init__(self, config: FrameworkConfig):
        self.config = config

    def check(self, url: str) -> PolicyDecision:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"}:
            return PolicyDecision(False, "unsupported URL scheme")
        if self.config.network.require_tls and parsed.scheme != "https":
            return PolicyDecision(False, "TLS is required")
        if url in self.config.network.allow:
            return PolicyDecision(True, "destination is explicitly allowed")
        if "*" in self.config.network.deny:
            return PolicyDecision(False, "network is deny-by-default")
        return PolicyDecision(False, "destination is not allowed")

