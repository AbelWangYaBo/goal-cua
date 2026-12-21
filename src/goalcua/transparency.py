from __future__ import annotations

import base64
import fcntl
import hashlib
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .kms import LocalSoftwareSigner


class MerkleTree:
    @staticmethod
    def _leaf(data: bytes) -> bytes:
        return hashlib.sha256(b"\x00" + data).digest()

    @staticmethod
    def _node(left: bytes, right: bytes) -> bytes:
        return hashlib.sha256(b"\x01" + left + right).digest()

    @classmethod
    def root(cls, leaves: list[bytes]) -> bytes:
        if not leaves:
            return hashlib.sha256(b"").digest()
        level = [cls._leaf(leaf) for leaf in leaves]
        while len(level) > 1:
            level = [cls._node(level[i], level[i + 1] if i + 1 < len(level) else level[i]) for i in range(0, len(level), 2)]
        return level[0]

    @classmethod
    def proof(cls, leaves: list[bytes], index: int) -> list[dict[str, str]]:
        level = [cls._leaf(leaf) for leaf in leaves]
        proof = []
        while len(level) > 1:
            if index % 2:
                proof.append({"position": "left", "hash": level[index - 1].hex()})
            else:
                proof.append({"position": "right", "hash": level[index + 1].hex() if index + 1 < len(level) else level[index].hex()})
            level = [cls._node(level[i], level[i + 1] if i + 1 < len(level) else level[i]) for i in range(0, len(level), 2)]
            index //= 2
        return proof

    @classmethod
    def verify(cls, leaf: bytes, proof: list[dict[str, str]], root: bytes) -> bool:
        value = cls._leaf(leaf)
        for item in proof:
            sibling = bytes.fromhex(item["hash"])
            value = cls._node(sibling, value) if item["position"] == "left" else cls._node(value, sibling)
        return value == root


class TransparencyLog:
    def __init__(self, path: str | Path, signer: LocalSoftwareSigner):
        self.path = Path(path)
        self.signer = signer

    @contextmanager
    def _lock(self) -> Iterator[None]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path.with_name(self.path.name + ".lock"), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def _entries(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        raw = self.path.read_bytes()
        lines = raw.splitlines(keepends=True)
        entries = []
        valid_length = 0
        for index, line in enumerate(lines):
            try:
                entries.append(json.loads(line))
                valid_length += len(line)
            except json.JSONDecodeError:
                if index != len(lines) - 1:
                    raise
                self.path.write_bytes(raw[:valid_length])
                break
        if raw and not raw.endswith(b"\n") and valid_length == len(raw):
            with self.path.open("ab") as handle:
                handle.write(b"\n")
        return entries

    @staticmethod
    def _leaf_data(entry: dict[str, Any]) -> str:
        return json.dumps(
            {"sequence": entry["sequence"], "receipt_hash": entry["receipt_hash"], "timestamp": entry["timestamp"]},
            sort_keys=True,
            separators=(",", ":"),
        )

    def append(self, receipt_hash: str) -> dict[str, Any]:
        with self._lock():
            entries = self._entries()
            record = {"sequence": len(entries) + 1, "receipt_hash": receipt_hash, "timestamp": time.time()}
            leaves = [self._leaf_data(entry).encode("utf-8") for entry in entries] + [self._leaf_data(record).encode("utf-8")]
            root = MerkleTree.root(leaves)
            record["root_hash"] = root.hex()
            record["leaf_hash"] = hashlib.sha256(self._leaf_data(record).encode("utf-8")).hexdigest()
            fd = os.open(self.path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, sort_keys=True) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            return record

    def head(self) -> dict[str, Any]:
        with self._lock():
            entries = self._entries()
            leaves = [self._leaf_data(entry).encode("utf-8") for entry in entries]
            head = {
                "tree_size": len(entries),
                "root_hash": MerkleTree.root(leaves).hex(),
                "timestamp": time.time(),
                "key_id": self.signer.key_id,
            }
            body = json.dumps(head, sort_keys=True, separators=(",", ":")).encode("utf-8")
            head["signature"] = base64.b64encode(self.signer.sign(body)).decode("ascii")
            return head

    def proof(self, index: int) -> dict[str, Any]:
        with self._lock():
            entries = self._entries()
            if index < 0 or index >= len(entries):
                raise IndexError("index out of range")
            leaves = [self._leaf_data(entry).encode("utf-8") for entry in entries]
            return {"leaf": self._leaf_data(entries[index]), "proof": MerkleTree.proof(leaves, index)}

    def verify(self) -> bool:
        with self._lock():
            entries = self._entries()
            leaves = []
            for index, entry in enumerate(entries, 1):
                leaf = self._leaf_data(entry).encode("utf-8")
                if entry.get("sequence") != index or entry.get("leaf_hash") != hashlib.sha256(leaf).hexdigest():
                    return False
                leaves.append(leaf)
                if entry.get("root_hash") != MerkleTree.root(leaves).hex():
                    return False
            return True


class TransparencyLogClient:
    def __init__(self, log: TransparencyLog):
        self.log = log

    def append(self, receipt_hash: str) -> dict[str, Any]:
        return self.log.append(receipt_hash)

    def head(self) -> dict[str, Any]:
        return self.log.head()

    def proof(self, index: int) -> dict[str, Any]:
        return self.log.proof(index)

    def verify_inclusion(self, receipt_hash: str, index: int, proof_bundle: dict[str, Any], head: dict[str, Any]) -> bool:
        if index < 0 or index >= head.get("tree_size", 0):
            return False
        leaf_record = json.loads(proof_bundle.get("leaf", "{}"))
        if leaf_record.get("sequence") != index + 1 or leaf_record.get("receipt_hash") != receipt_hash:
            return False
        body = {key: value for key, value in head.items() if key != "signature"}
        expected = base64.b64encode(self.log.signer.sign(json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8"))).decode("ascii")
        if head.get("signature") != expected:
            return False
        return MerkleTree.verify(proof_bundle["leaf"].encode("utf-8"), proof_bundle["proof"], bytes.fromhex(head["root_hash"]))
