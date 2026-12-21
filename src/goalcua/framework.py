from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import hashlib
import time
import base64

from .config import DataClass, FrameworkConfig, ModelRouter, SecurityLevel, load_framework_config
from .drivers.base import Driver
from .network import NetworkExecutor, NetworkRequest
from .receipts import ReceiptSigner
from .sandbox import MacOSSandbox
from .transactions import SideEffectTransaction


class GoalCUAFramework:
    def __init__(self, config: FrameworkConfig, driver: Driver | None = None, transport: httpx.BaseTransport | None = None):
        self.config = config
        self.router = ModelRouter(config)
        self.network = NetworkExecutor(config)
        self.sandbox = MacOSSandbox()
        self._signer: ReceiptSigner | None = None
        self.driver = driver
        self.transport = transport
        self.max_response_bytes = 10 * 1024 * 1024
        self.total_timeout = 30

    @property
    def signer(self) -> ReceiptSigner:
        if self._signer is None:
            self._signer = ReceiptSigner.load_or_create(self.config.receipts.key_path)
        return self._signer

    @classmethod
    def from_file(cls, path: str | Path, driver: Driver | None = None) -> "GoalCUAFramework":
        return cls(load_framework_config(path), driver)

    def route(
        self,
        *,
        capabilities: list[str],
        data_class: DataClass = DataClass.PUBLIC,
        priority: str | None = None,
        min_trust: int = 0,
        min_security: SecurityLevel | None = None,
    ):
        return self.router.route(
            capabilities=capabilities,
            data_class=data_class,
            priority=priority,
            min_trust=min_trust,
            min_security=min_security,
        )

    def observe(self):
        if self.driver is None:
            raise ValueError("no CUA driver configured")
        return self.driver.observe()

    def execute(self, command: dict[str, Any]):
        if self.driver is None:
            raise ValueError("no CUA driver configured")
        return self.driver.execute(command)

    def execute_network(self, request: NetworkRequest) -> dict[str, Any]:
        decision = self.network.check(request.url)
        if not decision.allowed:
            return {"status": "blocked", "reason": decision.reason}
        started = time.monotonic()
        with httpx.Client(timeout=self.total_timeout, follow_redirects=False, transport=self.transport) as client:
            url = request.url
            method = request.method
            headers = dict(request.headers)
            body = request.body
            request_chain: list[dict[str, Any]] = []
            def record_request(method_value: str, url_value: str, body_value: bytes | None) -> None:
                request_chain.append({
                    "method": method_value,
                    "url": url_value,
                    "body_sha256": hashlib.sha256(body_value or b"").hexdigest(),
                })
            record_request(method, url, body)
            response = client.send(client.build_request(method, url, headers=headers, content=body), stream=True)
            redirects = 0
            while response.is_redirect and self.config.network.follow_redirects:
                if time.monotonic() - started > self.total_timeout:
                    return {"status": "blocked", "reason": "total request timeout exceeded"}
                redirects += 1
                if redirects > 5:
                    return {"status": "blocked", "reason": "too many redirects"}
                next_url = str(response.url.join(response.headers["location"]))
                decision = self.network.check(next_url)
                if not decision.allowed:
                    return {"status": "blocked", "reason": f"redirect denied: {decision.reason}"}
                if response.status_code == 303 or (response.status_code in {301, 302} and method.upper() == "POST"):
                    method = "GET"
                    body = None
                    headers.pop("Content-Length", None)
                    headers.pop("Content-Type", None)
                if (response.url.scheme, response.url.host, response.url.port) != (httpx.URL(next_url).scheme, httpx.URL(next_url).host, httpx.URL(next_url).port):
                    safe_headers = {"accept", "content-type", "user-agent", "accept-language"}
                    headers = {key: value for key, value in headers.items() if key.lower() in safe_headers}
                url = next_url
                record_request(method, url, body)
                response = client.send(client.build_request(method, url, headers=headers, content=body), stream=True)
            if int(response.headers.get("content-length", "0")) > self.max_response_bytes:
                return {"status": "blocked", "reason": "response exceeds size limit"}
            chunks: list[bytes] = []
            total = 0
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > self.max_response_bytes:
                    return {"status": "blocked", "reason": "response exceeds size limit"}
                if time.monotonic() - started > self.total_timeout:
                    return {"status": "blocked", "reason": "total request timeout exceeded"}
                chunks.append(chunk)
            body = b"".join(chunks)
        receipt = self.signer.sign(
            {
                "method": request.method,
                "url": request.url,
                "final_url": url,
                "final_method": method,
                "request_chain": request_chain,
                "status_code": response.status_code,
                "request_body_sha256": hashlib.sha256(request.body or b"").hexdigest(),
                "response_body_sha256": hashlib.sha256(body).hexdigest(),
            }
        )
        try:
            text = body.decode("utf-8")
            return {"status": "ok", "status_code": response.status_code, "body": text, "receipt": receipt}
        except UnicodeDecodeError:
            return {"status": "ok", "status_code": response.status_code, "body": None, "body_base64": base64.b64encode(body).decode("ascii"), "receipt": receipt}

    def transaction(self, transaction_id: str) -> SideEffectTransaction:
        return SideEffectTransaction(transaction_id)

    def issue_receipt(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.signer.sign(payload)

    def close(self) -> None:
        if self.driver is not None and hasattr(self.driver, "close"):
            self.driver.close()

    def __enter__(self) -> "GoalCUAFramework":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
