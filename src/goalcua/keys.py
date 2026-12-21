from __future__ import annotations

import base64
import fcntl
import json
import os
import stat
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


class KeyRing:
    def __init__(self, directory: Path, keys: dict[str, Ed25519PrivateKey], active_key_id: str, revoked: set[str] | None = None):
        self.directory = directory
        self.keys = keys
        self.active_key_id = active_key_id
        self.revoked = revoked or set()

    @contextmanager
    def _lock(self) -> Iterator[None]:
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.directory.is_symlink():
            raise ValueError("keyring directory must not be a symlink")
        fd = os.open(self.directory / ".lock", os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    @staticmethod
    def _validate_file(path: Path) -> None:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"keyring file must be a regular file: {path.name}")
        if stat.S_IMODE(path.stat().st_mode) & 0o077:
            raise ValueError(f"keyring file permissions must be owner-only: {path.name}")

    @classmethod
    def _load_unlocked(cls, root: Path) -> "KeyRing":
        manifest = root / "keyring.json"
        if not manifest.exists():
            key_id = uuid.uuid4().hex
            private_key = Ed25519PrivateKey.generate()
            fd = os.open(root / f"{key_id}.pem", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(private_key.private_bytes_raw())
            ring = cls(root, {key_id: private_key}, key_id)
            ring._save_manifest_unlocked()
            return ring
        cls._validate_file(manifest)
        data = json.loads(manifest.read_text(encoding="utf-8"))
        keys: dict[str, Ed25519PrivateKey] = {}
        for key_id in data["keys"]:
            path = root / f"{key_id}.pem"
            cls._validate_file(path)
            keys[key_id] = Ed25519PrivateKey.from_private_bytes(path.read_bytes())
        return cls(root, keys, data["active"], set(data.get("revoked", [])))

    @classmethod
    def load_or_create(cls, directory: str | Path) -> "KeyRing":
        root = Path(directory)
        ring = cls(root, {}, "")
        with ring._lock():
            return cls._load_unlocked(root)

    def _save_manifest_unlocked(self) -> None:
        data = {
            "active": self.active_key_id,
            "keys": sorted(self.keys),
            "revoked": sorted(self.revoked),
            "updated_at": time.time(),
        }
        target = self.directory / "keyring.json"
        temp = self.directory / f".keyring-{os.getpid()}-{uuid.uuid4().hex}.tmp"
        fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, target)

    def rotate(self) -> str:
        with self._lock():
            latest = self._load_unlocked(self.directory)
            key_id = uuid.uuid4().hex
            private_key = Ed25519PrivateKey.generate()
            fd = os.open(self.directory / f"{key_id}.pem", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(private_key.private_bytes_raw())
            latest.keys[key_id] = private_key
            latest.active_key_id = key_id
            latest._save_manifest_unlocked()
            self.keys = latest.keys
            self.active_key_id = latest.active_key_id
            self.revoked = latest.revoked
            return key_id

    def revoke(self, key_id: str) -> None:
        with self._lock():
            latest = self._load_unlocked(self.directory)
            if key_id not in latest.keys:
                raise ValueError("unknown key id")
            if key_id == latest.active_key_id:
                raise ValueError("rotate to a new key before revoking the active key")
            latest.revoked.add(key_id)
            latest._save_manifest_unlocked()
            self.revoked = latest.revoked

    def refresh(self) -> None:
        with self._lock():
            latest = self._load_unlocked(self.directory)
            self.keys = latest.keys
            self.active_key_id = latest.active_key_id
            self.revoked = latest.revoked

    def sign(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.active_key_id in self.revoked:
            raise ValueError("active receipt key is revoked")
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        signature = base64.b64encode(self.keys[self.active_key_id].sign(body)).decode("ascii")
        return {"payload": payload, "signature": signature, "algorithm": "ed25519", "key_id": self.active_key_id}

    def public_keys(self) -> dict[str, Ed25519PublicKey]:
        return {key_id: key.public_key() for key_id, key in self.keys.items() if key_id not in self.revoked}


class ReceiptVerifier:
    def __init__(self, public_keys: dict[str, Ed25519PublicKey]):
        self.public_keys = public_keys

    def verify(self, payload: dict[str, Any], receipt: dict[str, Any]) -> bool:
        key = self.public_keys.get(receipt.get("key_id", ""))
        if key is None or receipt.get("payload") != payload:
            return False
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        try:
            key.verify(base64.b64decode(receipt["signature"]), body)
        except Exception:
            return False
        return True
