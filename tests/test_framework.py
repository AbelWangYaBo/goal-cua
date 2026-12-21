from dataclasses import replace
from pathlib import Path

import pytest

from goalcua.config import DataClass, load_framework_config
from goalcua.drivers.mock import MockDriver
from goalcua.framework import GoalCUAFramework
from goalcua.config import SecurityLevel


def test_framework_routes_and_delegates_driver(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    framework = GoalCUAFramework(config, MockDriver())
    route = framework.route(capabilities=["vision"], data_class=DataClass.CONFIDENTIAL, priority="latency")
    assert route.endpoint.id == "lan-vision"
    assert framework.observe().elements[0]["id"] == "button-1"
    assert framework.execute({"verb": "click", "element_id": "button-1"})["status"] == "ok"


def test_framework_issues_verifiable_receipt(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    config.keyring.directory = str(tmp_path / "keys")
    config.anchor.path = str(tmp_path / "anchor.jsonl")
    framework = GoalCUAFramework(config)
    receipt = framework.issue_receipt({"goal_id": "g-1"})
    assert framework.receipt_verifier.verify({"goal_id": "g-1"}, {k: v for k, v in receipt.items() if k != "anchor"})


def test_framework_issues_anchored_receipt_and_reads_back(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    config.keyring.directory = str(tmp_path / "keys")
    config.anchor.path = str(tmp_path / "anchor.jsonl")
    config.sor.root = str(tmp_path)
    (tmp_path / "record.txt").write_text("saved", encoding="utf-8")
    framework = GoalCUAFramework(config)
    receipt = framework.issue_receipt({"goal_id": "g-1"})
    assert receipt["anchor"]["sequence"] == 1
    assert framework.receipt_verifier.verify({"goal_id": "g-1"}, {k: v for k, v in receipt.items() if k != "anchor"})
    assert framework.read_back("record.txt")["content"] == "saved"


def test_vm_commands_are_blocked_when_disabled(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    framework = GoalCUAFramework(config)
    with pytest.raises(ValueError):
        _ = framework.vm


def test_anchor_failure_still_spools_receipt(tmp_path, monkeypatch):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    config.keyring.directory = str(tmp_path / "keys")
    config.anchor.path = str(tmp_path / "anchor.jsonl")
    framework = GoalCUAFramework(config)
    def broken_anchor(self, value):
        raise RuntimeError("anchor down")
    monkeypatch.setattr("goalcua.framework.FileAnchor.anchor", broken_anchor)
    result = framework.issue_receipt({"goal_id": "g-1"})
    assert result["status"] == "anchoring_failed"
    assert (tmp_path / "receipts.jsonl").exists()


def test_framework_issues_kms_receipt(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    config.keyring.directory = str(tmp_path / "keys")
    config.kms.local_key_path = str(tmp_path / "kms_key.bin")
    config.kms.public_key_path = str(tmp_path / "kms_public.pem")
    framework = GoalCUAFramework(config)
    receipt = framework.issue_kms_receipt({"goal_id": "g-kms"})
    assert receipt["algorithm"] == "ed25519"
    assert receipt["key_id"]
    assert Path(config.kms.public_key_path).exists()


def test_framework_appends_kms_signature_hash_to_transparency(tmp_path, monkeypatch):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.keyring.directory = str(tmp_path / "keys")
    config.kms.local_key_path = str(tmp_path / "kms_key.bin")
    config.kms.public_key_path = str(tmp_path / "kms_public.pem")
    config.transparency.enabled = True
    framework = GoalCUAFramework(config)
    captured = {}
    class FakeTransparency:
        def append(self, value):
            captured["value"] = value
            return {"sequence": 1}
    monkeypatch.setattr("goalcua.framework.TransparencyHTTPClient", lambda url: FakeTransparency())
    framework.issue_kms_receipt({"goal_id": "g"})
    assert len(captured["value"]) == 64
    int(captured["value"], 16)


def test_framework_issues_dsse_receipt(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.keyring.directory = str(tmp_path / "keys")
    config.kms.local_key_path = str(tmp_path / "kms_key.bin")
    config.kms.public_key_path = str(tmp_path / "kms_public.pem")
    config.telemetry.exporter_type = "memory"
    framework = GoalCUAFramework(config)
    envelope = framework.issue_dsse_receipt({"goal_id": "g-dsse"})
    assert envelope["payloadType"] == "application/json"
    assert envelope["signatures"][0]["keyid"]


def test_framework_close_shuts_down_telemetry(tmp_path, monkeypatch):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    config.keyring.directory = str(tmp_path / "keys")
    config.telemetry.enabled = True
    config.telemetry.exporter_type = "memory"
    framework = GoalCUAFramework(config)
    called = []
    monkeypatch.setattr(framework.telemetry, "shutdown", lambda: called.append(True))
    framework.close()
    assert called == [True]
    framework.close()
    assert called == [True]


def test_framework_route_respects_min_trust_and_security(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    framework = GoalCUAFramework(config)
    with pytest.raises(ValueError):
        framework.route(capabilities=["vision"], min_trust=5)
    with pytest.raises(ValueError):
        framework.route(capabilities=["vision"], min_security=SecurityLevel.PARANOID)


def test_route_does_not_create_receipt_key(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    key_path = tmp_path / "missing" / "key.pem"
    config.receipts.key_path = str(key_path)
    framework = GoalCUAFramework(config)
    framework.route(capabilities=["text"])
    assert not key_path.exists()
