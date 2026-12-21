from __future__ import annotations

import base64
import json
from typing import Any

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519

from .kms import KMSSigner


def pae(payload_type: bytes, payload: bytes) -> bytes:
    return b"DSSEv1 " + str(len(payload_type)).encode("ascii") + b" " + payload_type + b" " + str(len(payload)).encode("ascii") + b" " + payload


class DSSESigner:
    def __init__(self, signer: KMSSigner, payload_type: str = "application/json"):
        self.signer = signer
        self.payload_type = payload_type

    def sign(self, payload: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        signature = self.signer.sign(pae(self.payload_type.encode("utf-8"), body))
        return {
            "payloadType": self.payload_type,
            "payload": base64.b64encode(body).decode("ascii"),
            "signatures": [{"keyid": self.signer.key_id, "sig": base64.b64encode(signature).decode("ascii")}],
        }


class DSSEVerifier:
    def __init__(self, public_keys: dict[str, bytes]):
        self.public_keys = public_keys

    def verify(self, payload: bytes, envelope: dict[str, Any]) -> bool:
        try:
            if base64.b64decode(envelope.get("payload", ""), validate=True) != payload:
                return False
        except Exception:
            return False
        if not isinstance(envelope.get("payloadType"), str):
            return False
        body = pae(envelope.get("payloadType", "").encode("utf-8"), payload)
        signatures = envelope.get("signatures")
        if not isinstance(signatures, list):
            return False
        for signature in signatures:
            if not isinstance(signature, dict):
                continue
            if not isinstance(signature.get("keyid"), str):
                continue
            key = self.public_keys.get(signature.get("keyid", ""))
            if key is None:
                continue
            try:
                public_key = serialization.load_pem_public_key(key)
                raw = base64.b64decode(signature["sig"])
                if isinstance(public_key, ed25519.Ed25519PublicKey):
                    public_key.verify(raw, body)
                elif isinstance(public_key, ec.EllipticCurvePublicKey):
                    public_key.verify(raw, body, ec.ECDSA(hashes.SHA256()))
                else:
                    continue
                return True
            except Exception:
                continue
        return False
