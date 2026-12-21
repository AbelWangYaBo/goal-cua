from __future__ import annotations

import os
import httpx

from .transparency import MerkleTree


class TransparencyHTTPClient:
    def __init__(self, base_url: str, timeout: float = 10, transport: httpx.BaseTransport | None = None, token: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.transport = transport
        self.token = token if token is not None else os.environ.get("GOALCUA_LOG_TOKEN", "")

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def append(self, receipt_hash: str) -> dict:
        with httpx.Client(timeout=self.timeout, follow_redirects=False, transport=self.transport) as client:
            response = client.post(f"{self.base_url}/append", json={"receipt_hash": receipt_hash}, headers=self._headers())
            response.raise_for_status()
            return response.json()

    def head(self) -> dict:
        with httpx.Client(timeout=self.timeout, follow_redirects=False, transport=self.transport) as client:
            response = client.get(f"{self.base_url}/head", headers=self._headers())
            response.raise_for_status()
            return response.json()

    def proof(self, index: int) -> dict:
        with httpx.Client(timeout=self.timeout, follow_redirects=False, transport=self.transport) as client:
            response = client.get(f"{self.base_url}/proof/{index}", headers=self._headers())
            response.raise_for_status()
            return response.json()

    def verify_inclusion(self, receipt_hash: str, index: int, proof_bundle: dict, head: dict, public_key_pem: bytes) -> bool:
        from .kms import KMSReceiptVerifier

        verifier = KMSReceiptVerifier({head["key_id"]: public_key_pem})
        body = {key: value for key, value in head.items() if key != "signature"}
        signed_receipt = {"payload": body, "signature": head["signature"], "key_id": head["key_id"], "algorithm": "ed25519"}
        if not verifier.verify(body, signed_receipt):
            return False
        if index < 0 or index >= head.get("tree_size", 0):
            return False
        import json
        leaf_record = json.loads(proof_bundle.get("leaf", "{}"))
        if leaf_record.get("sequence") != index + 1 or leaf_record.get("receipt_hash") != receipt_hash:
            return False
        return MerkleTree.verify(proof_bundle["leaf"].encode("utf-8"), proof_bundle["proof"], bytes.fromhex(head["root_hash"]))
