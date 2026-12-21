from __future__ import annotations

import base64
import json
import hashlib
import os
import stat
import uuid
from dataclasses import dataclass
from typing import Any, Protocol

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from pathlib import Path


class KMSSigner(Protocol):
    key_id: str
    algorithm: str

    def sign(self, message: bytes) -> bytes: ...
    def public_key_pem(self) -> bytes: ...


class LocalSoftwareSigner:
    algorithm = "ed25519"

    def __init__(self, private_key: ed25519.Ed25519PrivateKey, key_id: str | None = None):
        self.private_key = private_key
        public_der = private_key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        self.key_id = key_id or "local-" + hashlib.sha256(public_der).hexdigest()

    @classmethod
    def generate(cls) -> "LocalSoftwareSigner":
        return cls(ed25519.Ed25519PrivateKey.generate())

    def sign(self, message: bytes) -> bytes:
        return self.private_key.sign(message)

    def public_key_pem(self) -> bytes:
        return self.private_key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )

    @classmethod
    def load_or_create(cls, path: str | Path) -> "LocalSoftwareSigner":
        key_path = Path(path)
        if key_path.exists():
            if key_path.is_symlink() or not key_path.is_file():
                raise ValueError("local KMS key must be a regular file")
            if stat.S_IMODE(key_path.stat().st_mode) & 0o077:
                raise ValueError("local KMS key permissions must be owner-only")
            return cls(ed25519.Ed25519PrivateKey.from_private_bytes(key_path.read_bytes()))
        key_path.parent.mkdir(parents=True, exist_ok=True)
        signer = cls.generate()
        fd = os.open(key_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(signer.private_key.private_bytes_raw())
        return signer


class AWSKMSSigner:
    algorithm = "ecdsa-sha256"

    def __init__(self, client: Any, key_id: str, public_key_der: bytes):
        self.client = client
        self.key_id = key_id
        self.public_key_der = public_key_der

    def sign(self, message: bytes) -> bytes:
        digest = hashlib.sha256(message).digest()
        result = self.client.sign(
            KeyId=self.key_id,
            Message=digest,
            SigningAlgorithm="ECDSA_SHA256",
            MessageType="DIGEST",
        )
        return result["Signature"]

    def public_key_pem(self) -> bytes:
        return serialization.load_der_public_key(self.public_key_der).public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )


class KMSReceiptSigner:
    def __init__(self, signer: KMSSigner):
        self.signer = signer

    def sign(self, payload: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        signature = self.signer.sign(body)
        return {
            "payload": payload,
            "signature": base64.b64encode(signature).decode("ascii"),
            "algorithm": self.signer.algorithm,
            "key_id": self.signer.key_id,
        }


class KMSReceiptVerifier:
    def __init__(self, public_keys: dict[str, bytes]):
        self.public_keys = public_keys

    def verify(self, payload: dict[str, Any], receipt: dict[str, Any]) -> bool:
        pem = self.public_keys.get(receipt.get("key_id", ""))
        expected_body = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        receipt_body = json.dumps(receipt.get("payload"), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        if pem is None or receipt_body != expected_body:
            return False
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        try:
            key = serialization.load_pem_public_key(pem)
            signature = base64.b64decode(receipt["signature"])
            if isinstance(key, ed25519.Ed25519PublicKey):
                key.verify(signature, body)
            elif isinstance(key, ec.EllipticCurvePublicKey):
                key.verify(signature, body, ec.ECDSA(hashes.SHA256()))
            else:
                return False
        except Exception:
            return False
        return True
