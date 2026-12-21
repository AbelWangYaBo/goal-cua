import base64
import json

import pytest

from goalcua.dsse import DSSESigner, DSSEVerifier, pae
from goalcua.events import CloudEvent
from goalcua.kms import LocalSoftwareSigner
from goalcua.attestations import InTotoStatement, SLSAProvenance


def test_dsse_sign_and_verify():
    signer = LocalSoftwareSigner.generate()
    envelope = DSSESigner(signer).sign({"goal_id": "g-1"})
    verifier = DSSEVerifier({signer.key_id: signer.public_key_pem()})
    assert verifier.verify(json.dumps({"goal_id": "g-1"}, separators=(",", ":")).encode(), envelope)
    assert not verifier.verify(json.dumps({"goal_id": "g-2"}, separators=(",", ":")).encode(), envelope)


def test_dsse_pae_encoding():
    assert pae(b"application/json", b"{}") == b"DSSEv1 16 application/json 2 {}"


def test_cloud_event_roundtrip():
    event = CloudEvent.create("/goalcua", "goalcua.task.completed", {"goal_id": "g-1"}, traceparent="00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01")
    restored = CloudEvent.from_dict(event.to_dict())
    assert restored.id == event.id
    assert restored.data["goal_id"] == "g-1"
    assert restored.traceparent == event.traceparent


def test_cloud_event_rejects_invalid_and_preserves_optional_fields():
    import pytest

    with pytest.raises(ValueError):
        CloudEvent.from_dict({"specversion": "0.3", "id": "x", "source": "/x", "type": "x"})
    event = CloudEvent.from_dict({"specversion": "1.0", "id": "x", "source": "/x", "type": "x", "subject": "goal-1", "dataschema": "https://example.com/schema"})
    assert event.to_dict()["subject"] == "goal-1"
    assert "time" not in event.to_dict()


def test_dsse_verifier_fails_closed_on_malformed_envelope():
    signer = LocalSoftwareSigner.generate()
    verifier = DSSEVerifier({signer.key_id: signer.public_key_pem()})
    assert verifier.verify(b"{}", {"payloadType": "application/json", "payload": "!!!", "signatures": []}) is False
    assert verifier.verify(b"{}", {"payloadType": "application/json", "payload": "e30=", "signatures": None}) is False
    assert verifier.verify(b"{}", {"payloadType": None, "payload": "e30=", "signatures": []}) is False
    assert verifier.verify(b"{}", {"payloadType": "application/json", "payload": "e30=", "signatures": [None]}) is False
    assert verifier.verify(b"{}", {"payloadType": "application/json", "payload": "e30=", "signatures": [{"keyid": [], "sig": ""}]}) is False


def test_cloud_event_create_rejects_empty_source_and_type():
    import pytest

    with pytest.raises(ValueError):
        CloudEvent.create("", "", {})
    with pytest.raises(ValueError):
        CloudEvent.from_dict({"specversion": "1.0", "id": "x", "source": "/x", "type": "x", "time": 123})


@pytest.mark.parametrize("time_value", ["2026-12-21", "2026-12-21T03:35:52", "2026-12-21 03:35:52+00:00"])
def test_cloud_event_rejects_non_rfc3339_time(time_value):
    with pytest.raises(ValueError):
        CloudEvent.from_dict({"specversion": "1.0", "id": "x", "source": "/x", "type": "x", "time": time_value})


def test_cloud_event_rejects_non_string_core_fields_and_extension_override():
    with pytest.raises(ValueError):
        CloudEvent(source="/x", type="x", data={}, id=123)
    with pytest.raises(ValueError):
        CloudEvent(source="/x", type="x", data={}, extensions={"specversion": "0.3"})


def test_in_toto_slsa_statement():
    statement = InTotoStatement.create(
        subject_name="candidate-001",
        subject_sha256="a" * 64,
        predicate=SLSAProvenance(builder_id="https://goalcua.local/builder", build_parameters={"candidate": "candidate-001"}),
    )
    assert statement["_type"] == "https://in-toto.io/Statement/v1"
    assert statement["subject"][0]["digest"]["sha256"] == "a" * 64
    assert statement["predicateType"] == "https://slsa.dev/provenance/v1"
