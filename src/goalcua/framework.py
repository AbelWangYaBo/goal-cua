from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import hashlib
import time
import base64
import json
import os

from .config import DataClass, FrameworkConfig, ModelRouter, SecurityLevel, load_framework_config
from .drivers.base import Driver
from .network import NetworkExecutor, NetworkRequest
from .receipts import ReceiptSigner
from .sandbox import MacOSSandbox
from .transactions import SideEffectTransaction
from .keys import KeyRing, ReceiptVerifier
from .anchors import FileAnchor, HTTPSAnchor
from .sor import FileSystemSoR, SQLiteSoR, Reconciler
from .vm_sandbox import VMSandbox, UTMVMRunner
from .kms import AWSKMSSigner, KMSReceiptSigner, LocalSoftwareSigner
from .transparency_client import TransparencyHTTPClient
from .vm_security import SSHVMExecutor, VMEscapeTestRunner, default_probes
from .dsse import DSSESigner
from .events import CloudEvent
from .telemetry import NullTelemetry, Telemetry
from .model_client import ModelClient
from .computer_runner import ComputerGoal, ComputerTaskRunner


class GoalCUAFramework:
    def __init__(self, config: FrameworkConfig, driver: Driver | None = None, transport: httpx.BaseTransport | None = None):
        self.config = config
        self.router = ModelRouter(config)
        self.network = NetworkExecutor(config)
        self.sandbox = MacOSSandbox()
        self._signer: ReceiptSigner | None = None
        self._keyring: KeyRing | None = None
        self._kms_signer = None
        self.driver = driver
        self.transport = transport
        self.max_response_bytes = 10 * 1024 * 1024
        self.total_timeout = 30
        self._telemetry: Telemetry | None = None
        self._model_client: ModelClient | None = None

    @property
    def signer(self) -> ReceiptSigner:
        if self._signer is None:
            self._signer = ReceiptSigner.load_or_create(self.config.receipts.key_path)
        return self._signer

    @property
    def keyring(self) -> KeyRing:
        if self._keyring is None:
            self._keyring = KeyRing.load_or_create(self.config.keyring.directory)
        return self._keyring

    @property
    def receipt_verifier(self) -> ReceiptVerifier:
        return ReceiptVerifier(KeyRing.load_or_create(self.config.keyring.directory).public_keys())

    @property
    def anchor(self):
        if self.config.anchor.type == "file":
            return FileAnchor(self.config.anchor.path)
        return HTTPSAnchor(self.config.anchor.url, self.config.anchor.allowed_hosts)

    @property
    def sor(self):
        if self.config.sor.type == "sqlite":
            return SQLiteSoR(self.config.sor.root)
        return FileSystemSoR(self.config.sor.root)

    @property
    def vm(self) -> VMSandbox:
        if not self.config.vm.enabled:
            raise ValueError("VM sandbox is disabled")
        return VMSandbox(UTMVMRunner(), self.config.vm.vm_name)

    @property
    def kms_signer(self):
        if self._kms_signer is not None:
            return self._kms_signer
        if self.config.kms.provider == "local":
            self._kms_signer = LocalSoftwareSigner.load_or_create(self.config.kms.local_key_path)
        elif self.config.kms.provider == "aws":
            import boto3

            client = boto3.client("kms", region_name=self.config.kms.region)
            described = client.describe_key(KeyId=self.config.kms.key_id)
            key_arn = described["KeyMetadata"]["Arn"]
            public = client.get_public_key(KeyId=key_arn)
            self._kms_signer = AWSKMSSigner(client, key_arn, public["PublicKey"])
        else:
            raise ValueError("unsupported KMS provider")
        public_path = Path(self.config.kms.public_key_path)
        public_path.parent.mkdir(parents=True, exist_ok=True)
        public_path.write_bytes(self._kms_signer.public_key_pem())
        return self._kms_signer

    @property
    def transparency(self) -> TransparencyHTTPClient:
        if not self.config.transparency.enabled:
            raise ValueError("transparency log is disabled")
        return TransparencyHTTPClient(self.config.transparency.url)

    @property
    def vm_audit(self) -> VMEscapeTestRunner:
        runner = VMEscapeTestRunner(SSHVMExecutor(self.config.vm_audit.host, self.config.vm_audit.port, self.config.vm_audit.username, self.config.vm_audit.key_path or None))
        for probe in default_probes():
            runner.register(probe)
        return runner

    @property
    def telemetry(self) -> Telemetry:
        if not self.config.telemetry.enabled:
            return NullTelemetry()
        if self._telemetry is None:
            self._telemetry = Telemetry(self.config.telemetry.service_name, self.config.telemetry.exporter_type, self.config.telemetry.endpoint or None)
        return self._telemetry

    @property
    def model_client(self) -> ModelClient:
        if self._model_client is None:
            self._model_client = ModelClient(
                timeout=self.total_timeout,
                max_response_bytes=self.max_response_bytes,
                transport=self.transport,
            )
        return self._model_client

    def run_computer_goal(self, goal: ComputerGoal, driver: Driver, trace_path: str | Path | None = None) -> ComputerTaskResult:
        return ComputerTaskRunner(self, driver, goal, trace_path).run()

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
        self.keyring.refresh()
        receipt = self.keyring.sign(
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
        self._spool_receipt(receipt)
        try:
            receipt["anchor"] = self.anchor.anchor(receipt["signature"])
        except Exception as exc:
            return {"status": "anchoring_failed", "status_code": response.status_code, "receipt": receipt, "reason": str(exc)}
        try:
            text = body.decode("utf-8")
            return {"status": "ok", "status_code": response.status_code, "body": text, "receipt": receipt}
        except UnicodeDecodeError:
            return {"status": "ok", "status_code": response.status_code, "body": None, "body_base64": base64.b64encode(body).decode("ascii"), "receipt": receipt}

    def transaction(self, transaction_id: str) -> SideEffectTransaction:
        return SideEffectTransaction(transaction_id)

    def issue_receipt(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.keyring.refresh()
        receipt = self.keyring.sign(payload)
        self._spool_receipt(receipt)
        try:
            receipt["anchor"] = self.anchor.anchor(receipt["signature"])
        except Exception as exc:
            return {"status": "anchoring_failed", "receipt": receipt, "reason": str(exc)}
        return receipt

    def issue_kms_receipt(self, payload: dict[str, Any], traceparent: str | None = None) -> dict[str, Any]:
        with self.telemetry.span("goalcua.receipt.issue", {"goal.id": payload.get("goal_id", "")}, parent_traceparent=traceparent):
            receipt = KMSReceiptSigner(self.kms_signer).sign(payload)
            if self.config.transparency.enabled:
                receipt_hash = hashlib.sha256(receipt["signature"].encode("ascii")).hexdigest()
                receipt["transparency"] = self.transparency.append(receipt_hash)
            return receipt

    def issue_dsse_receipt(self, payload: dict[str, Any]) -> dict[str, Any]:
        envelope = DSSESigner(self.kms_signer).sign(payload)
        if self.config.transparency.enabled:
            envelope_hash = hashlib.sha256(json.dumps(envelope, sort_keys=True).encode("utf-8")).hexdigest()
            envelope["transparency"] = self.transparency.append(envelope_hash)
        return envelope

    def event(self, event_type: str, data: dict[str, Any]) -> CloudEvent:
        return CloudEvent.create("/goalcua", event_type, data, traceparent=self.telemetry.traceparent())

    def _spool_receipt(self, receipt: dict[str, Any]) -> None:
        path = Path(self.config.keyring.directory).parent / "receipts.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(receipt, sort_keys=True) + "\n")

    def read_back(self, key: str, table: str | None = None) -> dict[str, Any] | None:
        if isinstance(self.sor, SQLiteSoR):
            if not table:
                raise ValueError("SQLite SoR requires a table name")
            return self.sor.read(table, key)
        return self.sor.read(key)

    def reconcile(self, expected: dict[str, Any], actual: dict[str, Any] | None) -> str:
        return Reconciler().reconcile(expected, actual)

    def close(self) -> None:
        if self.driver is not None and hasattr(self.driver, "close"):
            self.driver.close()
        if self._telemetry is not None:
            self._telemetry.shutdown()
            self._telemetry = None

    def __enter__(self) -> "GoalCUAFramework":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
