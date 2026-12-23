from __future__ import annotations

import argparse
import base64
import ipaddress
import os
import subprocess
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi import FastAPI, Header, HTTPException, Request
from contextlib import asynccontextmanager
from pydantic import BaseModel, ConfigDict, Field

from .computer_runner import ComputerGoal, ComputerPolicy
from .drivers.windows import WindowsDriver


class ExecuteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    verb: str
    element_id: str | None = Field(default=None, max_length=128)
    x: float | None = Field(default=None, allow_inf_nan=False)
    y: float | None = Field(default=None, allow_inf_nan=False)
    text: str | None = Field(default=None, max_length=10000)
    key: str | None = Field(default=None, max_length=32)
    dx: int | None = Field(default=None, ge=-10000, le=10000)
    dy: int | None = Field(default=None, ge=-10000, le=10000)
    target: str | None = Field(default=None, max_length=1024)
    observation_id: str | None = Field(default=None, max_length=128)
    expected_active_app: str | None = Field(default=None, max_length=260)
    expected_active_app_path: str | None = Field(default=None, max_length=1024)


class BodyTooLarge(BaseException):
    pass


class BodyLimitMiddleware:
    def __init__(self, app, max_bytes: int = 64 * 1024):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") != "POST":
            return await self.app(scope, receive, send)
        length = 0
        for key, value in scope.get("headers", []):
            if key.lower() == b"content-length":
                length = int(value)
                break
        if length > self.max_bytes:
            await self._reject(send)
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.max_bytes:
                await self._reject(send)
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break
        sent = False

        async def buffered_receive():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return {"type": "http.request", "body": b"", "more_body": False}

        await self.app(scope, buffered_receive, send)

    @staticmethod
    async def _reject(send):
        await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": b'{"detail":"request body too large"}'})


def generate_cert(cert_path: str | Path, key_path: str | Path, hostname: str) -> None:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hostname)])
    try:
        address = ipaddress.ip_address(hostname)
        san = x509.SubjectAlternativeName([x509.IPAddress(address)])
    except ValueError:
        san = x509.SubjectAlternativeName([x509.DNSName(hostname)])
    now = time.time()
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(__import__("datetime").datetime.fromtimestamp(now - 60, __import__("datetime").timezone.utc))
        .not_valid_after(__import__("datetime").datetime.fromtimestamp(now + 365 * 86400, __import__("datetime").timezone.utc))
        .add_extension(san, critical=False)
        .sign(key, hashes.SHA256())
    )
    cert_file = Path(cert_path)
    key_file = Path(key_path)
    cert_file.parent.mkdir(parents=True, exist_ok=True)
    key_file.parent.mkdir(parents=True, exist_ok=True)
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    try:
        key_file.chmod(0o600)
    except OSError:
        pass
    if os.name == "nt":  # pragma: no cover - Windows DACL
        user = subprocess.check_output(["whoami"], text=True).strip()
        subprocess.run(["icacls", str(key_file), "/inheritance:r", "/grant:r", f"{user}:(R,W)"], check=True, capture_output=True)


def create_app(
    driver: WindowsDriver | None = None,
    token: str | None = None,
    allowed_apps: list[str] | None = None,
    enable_input: bool = False,
) -> FastAPI:
    token = token or os.environ.get("GOALCUA_AGENT_TOKEN", "")
    if not token:
        raise RuntimeError("GOALCUA_AGENT_TOKEN is required")
    allowed_apps = allowed_apps or [item.strip() for item in os.environ.get("GOALCUA_ALLOWED_APPS", "").split(",") if item.strip()]
    if not allowed_apps:
        raise RuntimeError("at least one allowed application is required")
    driver = driver or WindowsDriver(enable_input=enable_input)
    goal = ComputerGoal(goal_id="windows-agent", objective="remote execution", allowed_apps=allowed_apps, success_criteria={"type": "manual"})
    policy = ComputerPolicy(goal)
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        driver.close()

    app = FastAPI(title="GoalCUA Windows Agent", lifespan=lifespan)
    app.add_middleware(BodyLimitMiddleware, max_bytes=64 * 1024)
    calls = defaultdict(deque)

    def authorize(request: Request, authorization: str | None = Header(default=None)) -> None:
        if authorization != f"Bearer {token}":
            raise HTTPException(status_code=401, detail="unauthorized")
        now = time.monotonic()
        recent = calls[request.client.host if request.client else "unknown"]
        while recent and now - recent[0] > 60:
            recent.popleft()
        if len(recent) >= 120:
            raise HTTPException(status_code=429, detail="rate limit exceeded")
        recent.append(now)

    @app.get("/health")
    def health():
        return {"status": "ok", "platform": "win32", "input_enabled": enable_input}

    @app.get("/observe")
    def observe(request: Request, authorization: str | None = Header(default=None)):
        authorize(request, authorization)
        identity = driver.current_identity()
        allowed, reason = policy.check({"verb": "done"}, identity.get("exe"), identity.get("exe_path"))
        if not allowed:
            from fastapi.responses import JSONResponse

            return JSONResponse(status_code=403, content={"status": "blocked", "reason": reason})
        observation = driver.observe()
        observed_allowed, observed_reason = policy.check(
            {"verb": "done"},
            observation.active_app,
            observation.metadata.get("exe_path"),
        )
        if not observed_allowed:
            if hasattr(driver, "discard_screenshot"):
                driver.discard_screenshot(observation.screenshot_path)
            from fastapi.responses import JSONResponse

            return JSONResponse(status_code=403, content={"status": "blocked", "reason": observed_reason})
        screenshot = None
        if observation.screenshot_path:
            try:
                screenshot = base64.b64encode(Path(observation.screenshot_path).read_bytes()).decode("ascii")
            finally:
                if hasattr(driver, "discard_screenshot"):
                    driver.discard_screenshot(observation.screenshot_path)
        return {
            "observation": {
                "observation_id": observation.observation_id,
                "active_app": observation.active_app,
                "focused_element": observation.focused_element,
                "elements": observation.elements,
                "metadata": observation.metadata,
            },
            "screenshot_base64": screenshot,
        }

    @app.post("/execute")
    def execute(payload: ExecuteRequest, request: Request, authorization: str | None = Header(default=None)):
        authorize(request, authorization)
        command = payload.model_dump(exclude_none=True)
        identity = driver.current_identity()
        active_app = identity.get("exe")
        active_path = identity.get("exe_path")
        allowed, reason = policy.check(command, active_app, active_path)
        if not allowed:
            return {"status": "blocked", "reason": reason}
        return driver.execute(command)

    return app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="goalcua-windows-agent")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--allowed-apps", help="comma separated executable names or exact paths")
    parser.add_argument("--enable-input", action="store_true")
    parser.add_argument("--ssl-certfile")
    parser.add_argument("--ssl-keyfile")
    parser.add_argument("--generate-cert", action="store_true")
    args = parser.parse_args(argv)
    if args.generate_cert:
        generate_cert(args.ssl_certfile or "agent-cert.pem", args.ssl_keyfile or "agent-key.pem", args.host)
        return 0
    if not args.allowed_apps:
        parser.error("--allowed-apps is required unless --generate-cert is used")
    if args.host not in {"127.0.0.1", "localhost"} and not (args.ssl_certfile and args.ssl_keyfile):
        parser.error("LAN binding requires --ssl-certfile and --ssl-keyfile")
    app = create_app(
        token=os.environ.get("GOALCUA_AGENT_TOKEN"),
        allowed_apps=[item.strip() for item in args.allowed_apps.split(",") if item.strip()],
        enable_input=args.enable_input,
    )
    uvicorn.run(app, host=args.host, port=args.port, ssl_certfile=args.ssl_certfile, ssl_keyfile=args.ssl_keyfile)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
