from __future__ import annotations

from pathlib import Path
import os
import time
from collections import defaultdict, deque

from fastapi import Request

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .kms import LocalSoftwareSigner
from .transparency import TransparencyLog


class AppendRequest(BaseModel):
    receipt_hash: str = Field(pattern=r"^[0-9a-fA-F]{64}$")


def create_app(log_path: str | Path | None = None, key_path: str | Path | None = None) -> FastAPI:
    log_path = log_path or os.environ.get("GOALCUA_LOG_PATH", "/data/log.jsonl")
    key_path = key_path or os.environ.get("GOALCUA_LOG_KEY", "/data/signing_key.bin")
    signer = LocalSoftwareSigner.load_or_create(key_path)
    log = TransparencyLog(log_path, signer)
    app = FastAPI(title="GoalCUA Transparency Log")
    token = os.environ.get("GOALCUA_LOG_TOKEN", "")
    allow_unauthenticated = os.environ.get("GOALCUA_ALLOW_UNAUTHENTICATED", "") == "1"
    if not token and not allow_unauthenticated:
        raise RuntimeError("GOALCUA_LOG_TOKEN is required unless GOALCUA_ALLOW_UNAUTHENTICATED=1")
    calls = defaultdict(deque)

    def authorize(request: Request):
        if token and request.headers.get("authorization") != f"Bearer {token}":
            raise HTTPException(status_code=401, detail="unauthorized")
        now = time.monotonic()
        recent = calls[request.client.host if request.client else "unknown"]
        while recent and now - recent[0] > 60:
            recent.popleft()
        if len(recent) >= 60:
            raise HTTPException(status_code=429, detail="rate limit exceeded")
        recent.append(now)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/public_key")
    def public_key():
        return {"key_id": signer.key_id, "pem": signer.public_key_pem().decode("ascii")}

    @app.post("/append")
    def append(request: AppendRequest, auth: Request):
        authorize(auth)
        return log.append(request.receipt_hash)

    @app.get("/head")
    def head():
        return log.head()

    @app.get("/proof/{index}")
    def proof(index: int, auth: Request):
        authorize(auth)
        if index < 0:
            raise HTTPException(status_code=404, detail="index not found")
        try:
            return log.proof(index)
        except IndexError as exc:
            raise HTTPException(status_code=404, detail="index not found") from exc

    return app


def main() -> None:
    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=8080)


if __name__ == "__main__":
    main()
