from pathlib import Path

import json
import pytest

from goalcua.contract import load_contract, load_trusted_contract


def test_load_contract_from_example():
    contract = load_contract(Path("examples/invoice-summary.contract.json"))
    assert contract.goal_id == "invoice-summary-001"
    assert contract.artifact_specs[0].kind == "file"
    assert contract.side_effect_policy.allow_file_writes is True
    assert contract.side_effect_policy.allow_external_communication is False


def test_contract_rejects_missing_required_fields(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"goal_id": "x"}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_contract(path)


def test_contract_rejects_empty_acceptance_criteria(tmp_path):
    data = json.loads(Path("examples/invoice-summary.contract.json").read_text(encoding="utf-8"))
    data["acceptance_criteria"] = []
    path = tmp_path / "empty.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        load_contract(path)


def test_contract_rejects_duplicate_criterion_ids(tmp_path):
    data = json.loads(Path("examples/invoice-summary.contract.json").read_text(encoding="utf-8"))
    data["acceptance_criteria"][1]["criterion_id"] = data["acceptance_criteria"][0]["criterion_id"]
    path = tmp_path / "duplicate.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        load_contract(path)


def test_trusted_contract_rejects_paths_outside_root(tmp_path):
    with pytest.raises(ValueError):
        load_trusted_contract(tmp_path / "contract.json")


def test_contract_rejects_multiple_artifacts_in_v0_1(tmp_path):
    data = json.loads(Path("examples/invoice-summary.contract.json").read_text(encoding="utf-8"))
    data["artifact_specs"].append(dict(data["artifact_specs"][0], artifact_id="second", destination="examples/out/second.csv"))
    path = tmp_path / "multiple.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        load_contract(path)


def test_contract_rejects_unsupported_artifact_constraints(tmp_path):
    data = json.loads(Path("examples/invoice-summary.contract.json").read_text(encoding="utf-8"))
    data["artifact_specs"][0]["constraints"] = {"media_type": "application/json", "encoding": "UTF-16"}
    path = tmp_path / "constraints.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        load_contract(path)
