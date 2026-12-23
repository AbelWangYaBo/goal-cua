import base64
import json

import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from goalcua.transparency import MerkleTree, TransparencyLog, TransparencyLogClient, WitnessClient, WitnessVerifier
from goalcua.kms import LocalSoftwareSigner
from goalcua.transparency_server import create_app
from fastapi.testclient import TestClient
from goalcua.transparency_client import TransparencyHTTPClient
import httpx
import json
import pytest


def test_merkle_proof_verifies():
    leaves = [b"a", b"b", b"c", b"d"]
    root = MerkleTree.root(leaves)
    proof = MerkleTree.proof(leaves, 2)
    assert MerkleTree.verify(leaves[2], proof, root)


def test_transparency_log_append_and_inclusion(tmp_path):
    signer = LocalSoftwareSigner.generate()
    log = TransparencyLog(tmp_path / "log.jsonl", signer)
    client = TransparencyLogClient(log)
    client.append("a" * 64)
    client.append("b" * 64)
    head = client.head()
    proof = client.proof(1)
    assert client.verify_inclusion("b" * 64, 1, proof, head)


def test_transparency_http_service(tmp_path, monkeypatch):
    monkeypatch.setenv("GOALCUA_ALLOW_UNAUTHENTICATED", "1")
    app = create_app(tmp_path / "log.jsonl", tmp_path / "key.bin")
    client = TestClient(app)
    assert client.get("/health").json()["status"] == "ok"
    assert client.post("/append", json={"receipt_hash": "a" * 64}).status_code == 200
    assert client.get("/head").json()["tree_size"] == 1
    assert client.get("/proof/0").status_code == 200
    assert client.get("/proof/-1").status_code == 404
    assert client.post("/append", json={"receipt_hash": "not-a-hash"}).status_code == 422


def test_transparency_service_requires_token(tmp_path, monkeypatch):
    monkeypatch.delenv("GOALCUA_ALLOW_UNAUTHENTICATED", raising=False)
    monkeypatch.setenv("GOALCUA_LOG_TOKEN", "secret")
    app = create_app(tmp_path / "log.jsonl", tmp_path / "key.bin")
    client = TestClient(app)
    assert client.post("/append", json={"receipt_hash": "a" * 64}).status_code == 401
    assert client.post("/append", json={"receipt_hash": "a" * 64}, headers={"Authorization": "Bearer secret"}).status_code == 200


def test_transparency_http_client_verifies_inclusion(tmp_path):
    signer = LocalSoftwareSigner.generate()
    log = TransparencyLog(tmp_path / "log.jsonl", signer)
    log.append("a" * 64)
    head = log.head()
    proof = log.proof(0)
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={}))
    client = TransparencyHTTPClient("https://log.example", transport=transport)
    assert client.verify_inclusion("a" * 64, 0, proof, head, signer.public_key_pem())


def test_transparency_service_requires_token_by_default(tmp_path, monkeypatch):
    monkeypatch.delenv("GOALCUA_ALLOW_UNAUTHENTICATED", raising=False)
    monkeypatch.delenv("GOALCUA_LOG_TOKEN", raising=False)
    with pytest.raises(RuntimeError):
        create_app(tmp_path / "log.jsonl", tmp_path / "key.bin")


def test_inclusion_rejects_out_of_range_index(tmp_path):
    signer = LocalSoftwareSigner.generate()
    log = TransparencyLog(tmp_path / "log.jsonl", signer)
    log.append("a" * 64)
    client = TransparencyLogClient(log)
    assert not client.verify_inclusion("a" * 64, 999, [], client.head())


def test_transparency_log_recovers_partial_tail(tmp_path):
    signer = LocalSoftwareSigner.generate()
    path = tmp_path / "log.jsonl"
    log = TransparencyLog(path, signer)
    log.append("a" * 64)
    with path.open("a", encoding="utf-8") as handle:
        handle.write('{"sequence":2,"receipt_hash":"bbbb')
    assert log.head()["tree_size"] == 1
    log.append("b" * 64)
    assert log.head()["tree_size"] == 2


def test_transparency_log_adds_newline_to_valid_unterminated_tail(tmp_path):
    signer = LocalSoftwareSigner.generate()
    path = tmp_path / "log.jsonl"
    log = TransparencyLog(path, signer)
    log.append("a" * 64)
    path.write_bytes(path.read_bytes().rstrip(b"\n"))
    log.append("b" * 64)
    assert log.head()["tree_size"] == 2
    assert log.verify()


def test_transparency_http_client_sends_token():
    seen = {}
    def handler(request):
        seen["authorization"] = request.headers.get("authorization")
        return httpx.Response(200, json={})
    client = TransparencyHTTPClient("https://log.example", transport=httpx.MockTransport(handler), token="secret")
    client.append("a" * 64)
    assert seen["authorization"] == "Bearer secret"


def test_timestamp_is_committed_by_merkle_leaf(tmp_path):
    signer = LocalSoftwareSigner.generate()
    path = tmp_path / "log.jsonl"
    log = TransparencyLog(path, signer)
    log.append("a" * 64)
    data = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    data["timestamp"] += 100
    path.write_text(json.dumps(data) + "\n", encoding="utf-8")
    assert log.verify() is False
def test_witness_client_submits_signed_head():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"root_hash": "abc", "tree_size": 1, "key_id": "w1", "signature": "sig"})

    client = WitnessClient("https://witness.example/submit", token="secret", transport=httpx.MockTransport(handler))
    receipt = client.submit({"root_hash": "abc", "tree_size": 1})
    assert receipt["root_hash"] == "abc"
    assert calls[0].headers["authorization"] == "Bearer secret"


def test_witness_verifier_accepts_valid_signature():
    private_key = Ed25519PrivateKey.generate()
    public_pem = private_key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    head = {"root_hash": "abc", "tree_size": 1, "key_id": "w1"}
    body = json.dumps(head, sort_keys=True, separators=(",", ":")).encode()
    receipt = {**head, "signature": base64.b64encode(private_key.sign(body)).decode()}
    assert WitnessVerifier({"w1": public_pem}).verify(head, receipt)


def test_witness_verifier_rejects_root_mismatch():
    private_key = Ed25519PrivateKey.generate()
    public_pem = private_key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    head = {"root_hash": "abc", "tree_size": 1, "key_id": "w1"}
    body = json.dumps(head, sort_keys=True, separators=(",", ":")).encode()
    receipt = {**head, "root_hash": "evil", "signature": base64.b64encode(private_key.sign(body)).decode()}
    assert not WitnessVerifier({"w1": public_pem}).verify(head, receipt)
