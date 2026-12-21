import base64
import json

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import Prehashed

from goalcua.kms import AWSKMSSigner, KMSReceiptSigner, KMSReceiptVerifier, LocalSoftwareSigner


def test_local_kms_signer_roundtrip():
    signer = LocalSoftwareSigner.generate()
    receipt = KMSReceiptSigner(signer).sign({"goal_id": "g-1"})
    verifier = KMSReceiptVerifier({signer.key_id: signer.public_key_pem()})
    assert verifier.verify({"goal_id": "g-1"}, receipt)
    assert not verifier.verify({"goal_id": "g-2"}, receipt)


def test_aws_kms_signer_uses_raw_ecdsa():
    key = ec.generate_private_key(ec.SECP256R1())
    calls = []

    class Client:
        def sign(self, **kwargs):
            calls.append(kwargs)
            return {"Signature": key.sign(kwargs["Message"], ec.ECDSA(Prehashed(hashes.SHA256())))}

    signer = AWSKMSSigner(Client(), "key-1", key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo))
    receipt = KMSReceiptSigner(signer).sign({"goal_id": "g-1"})
    assert calls[0]["SigningAlgorithm"] == "ECDSA_SHA256"
    assert calls[0]["MessageType"] == "DIGEST"
    verifier = KMSReceiptVerifier({"key-1": signer.public_key_pem()})
    assert verifier.verify({"goal_id": "g-1"}, receipt)


def test_kms_verifier_rejects_bool_int_tamper():
    signer = LocalSoftwareSigner.generate()
    receipt = KMSReceiptSigner(signer).sign({"approved": 1})
    receipt["payload"]["approved"] = True
    verifier = KMSReceiptVerifier({signer.key_id: signer.public_key_pem()})
    assert not verifier.verify({"approved": 1}, receipt)


def test_local_key_id_changes_after_same_path_rotation(tmp_path):
    path = tmp_path / "kms_key.bin"
    first = LocalSoftwareSigner.load_or_create(path)
    path.unlink()
    second = LocalSoftwareSigner.load_or_create(path)
    assert first.key_id != second.key_id
