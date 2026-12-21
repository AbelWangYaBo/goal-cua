from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .models import (
    AcceptanceCriterion,
    ArtifactContract,
    ArtifactSpec,
    FailurePolicy,
    SideEffectPolicy,
    VerificationPolicy,
)

REQUIRED_TOP_LEVEL = {
    "contract_id",
    "version",
    "goal_id",
    "objective",
    "scope",
    "artifact_specs",
    "acceptance_criteria",
    "side_effect_policy",
    "verification_policy",
    "failure_policy",
}

SUPPORTED_CHECKS = {"file_exists", "csv_schema", "row_count", "csv_total", "sha256"}


def _require_mapping(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be an object")
    return value


def load_contract(path: str | Path) -> ArtifactContract:
    contract_path = Path(path)
    data = json.loads(contract_path.read_text(encoding="utf-8"))
    missing = REQUIRED_TOP_LEVEL - set(data)
    if missing:
        raise ValueError(f"contract missing fields: {', '.join(sorted(missing))}")
    if int(data["version"]) < 1:
        raise ValueError("contract version must be >= 1")
    if not isinstance(data["artifact_specs"], list) or not data["artifact_specs"]:
        raise ValueError("artifact_specs must be a non-empty list")
    if len(data["artifact_specs"]) != 1:
        raise ValueError("GoalCUA v0.1 supports exactly one artifact spec")
    if not isinstance(data["acceptance_criteria"], list) or not data["acceptance_criteria"]:
        raise ValueError("acceptance_criteria must be a non-empty list")

    artifact_ids = [item.get("artifact_id") for item in data["artifact_specs"]]
    if len(set(artifact_ids)) != len(artifact_ids) or not all(artifact_ids):
        raise ValueError("artifact_id values must be non-empty and unique")
    criterion_ids = [item.get("criterion_id") for item in data["acceptance_criteria"]]
    if len(set(criterion_ids)) != len(criterion_ids) or not all(criterion_ids):
        raise ValueError("criterion_id values must be non-empty and unique")
    for item in data["acceptance_criteria"]:
        if item.get("check") not in SUPPORTED_CHECKS:
            raise ValueError(f"unsupported verification check: {item.get('check')}")
        if item["check"] == "sha256" and not item.get("params", {}).get("expected_sha256"):
            raise ValueError("sha256 criterion requires params.expected_sha256")
    for item in data["artifact_specs"]:
        constraints = item.get("constraints", {})
        if constraints.get("media_type", "text/csv") != "text/csv":
            raise ValueError("GoalCUA v0.1 only supports text/csv artifacts")
        if constraints.get("encoding", "UTF-8").upper() != "UTF-8":
            raise ValueError("GoalCUA v0.1 only supports UTF-8 artifacts")

    artifact_specs = [
        ArtifactSpec(
            artifact_id=item["artifact_id"],
            kind=item["kind"],
            destination=item["destination"],
            required=item.get("required", True),
            constraints=item.get("constraints", {}),
        )
        for item in data["artifact_specs"]
    ]
    criteria = [
        AcceptanceCriterion(
            criterion_id=item["criterion_id"],
            description=item["description"],
            check=item["check"],
            required=item.get("required", True),
            params=item.get("params", {}),
        )
        for item in data["acceptance_criteria"]
    ]
    side_effect = _require_mapping(data["side_effect_policy"], "side_effect_policy")
    verification = _require_mapping(data["verification_policy"], "verification_policy")
    failure = _require_mapping(data["failure_policy"], "failure_policy")
    if side_effect.get("allow_file_writes") and not side_effect.get("allowed_targets"):
        raise ValueError("file writes require allowed_targets")
    if side_effect.get("allow_file_writes") and int(side_effect.get("max_side_effects", 0)) < 1:
        raise ValueError("file writes require max_side_effects >= 1")

    return ArtifactContract(
        contract_id=data["contract_id"],
        version=int(data["version"]),
        goal_id=data["goal_id"],
        objective=data["objective"],
        scope=_require_mapping(data["scope"], "scope"),
        artifact_specs=artifact_specs,
        acceptance_criteria=criteria,
        side_effect_policy=SideEffectPolicy(
            allow_external_communication=side_effect.get("allow_external_communication", False),
            allow_file_writes=side_effect.get("allow_file_writes", False),
            allowed_targets=side_effect.get("allowed_targets", []),
            require_approval=side_effect.get("require_approval", []),
            idempotency=side_effect.get("idempotency", "same_goal_id_reuses_verified_artifact"),
            max_side_effects=int(side_effect.get("max_side_effects", 0)),
        ),
        verification_policy=VerificationPolicy(
            verifier=verification.get("verifier", "independent"),
            require_fresh_observation=verification.get("require_fresh_observation", True),
            timeout_seconds=int(verification.get("timeout_seconds", 30)),
            max_retries=int(verification.get("max_retries", 0)),
        ),
        failure_policy=FailurePolicy(
            max_attempts=int(failure.get("max_attempts", 1)),
            on_state_unknown=failure.get("on_state_unknown", "block_and_reconcile"),
            escalate_on=failure.get("escalate_on", []),
        ),
        approval=data.get("approval"),
    )


def load_trusted_contract(path: str | Path) -> ArtifactContract:
    root = Path(os.environ.get("GOALCUA_CONTRACT_ROOT", "examples")).expanduser().resolve()
    resolved = Path(path).expanduser().resolve()
    if resolved != root and not resolved.is_relative_to(root):
        raise ValueError("contract path is outside the trusted contract root")
    return load_contract(resolved)
