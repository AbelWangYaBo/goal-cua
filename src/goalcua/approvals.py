from __future__ import annotations

import base64
import hashlib
import json
import os
import stat
import time
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


class ApprovalStore:
    @staticmethod
    def _proposal_hash(proposal: str | Path) -> str:
        return hashlib.sha256(Path(proposal).read_bytes()).hexdigest()

    @staticmethod
    def _command_hash(command: list[str]) -> str:
        body = json.dumps(command, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(body).hexdigest()

    @staticmethod
    def _validate_key(path: str | Path, private: bool) -> None:
        key_path = Path(path)
        if key_path.is_symlink() or not key_path.is_file():
            raise ValueError("approval key must be a regular file")
        if stat.S_IMODE(key_path.stat().st_mode) & 0o077:
            raise ValueError("approval key permissions must be owner-only")

    @classmethod
    def issue(cls, path: str | Path, proposal: str | Path, command: list[str], approver: str, private_key_path: str | Path) -> dict:
        cls._validate_key(private_key_path, private=True)
        private_key = Ed25519PrivateKey.from_private_bytes(Path(private_key_path).read_bytes())
        record = {
            "proposal_sha256": cls._proposal_hash(proposal),
            "command_sha256": cls._command_hash(command),
            "approver": approver,
            "issued_at": time.time(),
            "expires_at": time.time() + 3600,
        }
        body = json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")
        record["signature"] = base64.b64encode(private_key.sign(body)).decode("ascii")
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(record, handle)
        return record

    @classmethod
    def verify(cls, path: str | Path, proposal: str | Path, command: list[str], public_key_path: str | Path) -> bool:
        approval_path = Path(path)
        if approval_path.is_symlink() or not approval_path.is_file():
            raise ValueError("approval must be a regular file")
        cls._validate_key(public_key_path, private=False)
        public_key = Ed25519PublicKey.from_public_bytes(Path(public_key_path).read_bytes())
        record = json.loads(approval_path.read_text(encoding="utf-8"))
        signature = base64.b64decode(record.pop("signature", ""))
        body = json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")
        try:
            public_key.verify(signature, body)
        except Exception:
            return False
        return (
            record.get("proposal_sha256") == cls._proposal_hash(proposal)
            and record.get("command_sha256") == cls._command_hash(command)
            and record.get("expires_at", 0) > time.time()
            and bool(record.get("approver"))
        )
