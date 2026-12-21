from __future__ import annotations

import base64
import json
import os
import stat
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


class ReceiptSigner:
    def __init__(self, private_key: Ed25519PrivateKey):
        self.private_key = private_key
        self.public_key = private_key.public_key()

    @classmethod
    def generate(cls) -> "ReceiptSigner":
        return cls(Ed25519PrivateKey.generate())

    @classmethod
    def load_or_create(cls, path: str | Path) -> "ReceiptSigner":
        key_path = Path(path).expanduser()
        if key_path.exists():
            if key_path.is_symlink() or not key_path.is_file():
                raise ValueError("receipt key must be a regular file, not a symlink")
            if stat.S_IMODE(key_path.stat().st_mode) & 0o077:
                raise ValueError("receipt key permissions must be owner-only")
            return cls(Ed25519PrivateKey.from_private_bytes(key_path.read_bytes()))
        key_path.parent.mkdir(parents=True, exist_ok=True)
        signer = cls.generate()
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(key_path, flags, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(signer.private_key.private_bytes_raw())
        return signer

    def sign(self, payload: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        signature = base64.b64encode(self.private_key.sign(body)).decode("ascii")
        return {"payload": payload, "signature": signature, "algorithm": "ed25519"}

    def verify(self, payload: dict[str, Any], receipt: dict[str, Any]) -> bool:
        if receipt.get("payload") != payload:
            return False
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        try:
            self.public_key.verify(base64.b64decode(receipt["signature"]), body)
        except Exception:
            return False
        return True
