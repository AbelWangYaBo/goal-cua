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
    framework = GoalCUAFramework(config)
    receipt = framework.issue_receipt({"goal_id": "g-1"})
    assert framework.signer.verify({"goal_id": "g-1"}, receipt)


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
