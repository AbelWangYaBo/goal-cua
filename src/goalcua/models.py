from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class TaskStatus(str, Enum):
    CREATED = "created"
    CONTRACTED = "contracted"
    PLANNED = "planned"
    EXECUTING = "executing"
    VERIFYING = "verifying"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    BLOCKED = "blocked"
    NEEDS_APPROVAL = "needs_approval"
    CANCELLED = "cancelled"


@dataclass
class ArtifactSpec:
    artifact_id: str
    kind: str
    destination: str
    required: bool = True
    constraints: dict[str, Any] = field(default_factory=dict)


@dataclass
class AcceptanceCriterion:
    criterion_id: str
    description: str
    check: str
    required: bool = True
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class SideEffectPolicy:
    allow_external_communication: bool = False
    allow_file_writes: bool = False
    allowed_targets: list[str] = field(default_factory=list)
    require_approval: list[str] = field(default_factory=list)
    idempotency: str = "same_goal_id_reuses_verified_artifact"
    max_side_effects: int = 0


@dataclass
class VerificationPolicy:
    verifier: str = "independent"
    require_fresh_observation: bool = True
    timeout_seconds: int = 30
    max_retries: int = 0


@dataclass
class FailurePolicy:
    max_attempts: int = 1
    on_state_unknown: str = "block_and_reconcile"
    escalate_on: list[str] = field(default_factory=list)


@dataclass
class ArtifactContract:
    contract_id: str
    version: int
    goal_id: str
    objective: str
    scope: dict[str, Any]
    artifact_specs: list[ArtifactSpec]
    acceptance_criteria: list[AcceptanceCriterion]
    side_effect_policy: SideEffectPolicy
    verification_policy: VerificationPolicy
    failure_policy: FailurePolicy
    approval: dict[str, Any] | None = None


@dataclass
class SideEffect:
    action_id: str
    effect_class: str
    target: str
    status: str
    reversible: bool
    authorization_ref: str
    verification_ref: str | None = None


@dataclass
class TaskResult:
    status: TaskStatus
    artifact_path: Path | None
    verification: dict[str, Any]
    side_effects: list[SideEffect]
    trace_path: Path
    reason: str = ""

