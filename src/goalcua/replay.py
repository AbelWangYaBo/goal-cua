from __future__ import annotations

from pathlib import Path
from typing import Any

from .models import ArtifactContract, TaskStatus
from .trace import verify_trace
from .verifier import verify_artifact


def replay_evidence(contract: ArtifactContract, trace_path: str | Path) -> dict[str, Any]:
    events = verify_trace(trace_path)
    created = next((event for event in reversed(events) if event["type"] == "task.created"), None)
    completed = next((event for event in reversed(events) if event["type"] == "task.completed"), None)
    if created is None or completed is None:
        return {"status": TaskStatus.FAILED.value, "reason": "trace is missing task boundaries"}
    if created.get("goal_id") != contract.goal_id or created.get("contract_id") != contract.contract_id:
        return {"status": TaskStatus.FAILED.value, "reason": "trace identity does not match contract"}
    if completed.get("status") != TaskStatus.SUCCEEDED.value:
        return {"status": TaskStatus.FAILED.value, "reason": "last task did not succeed"}
    start_index = events.index(created)
    end_index = events.index(completed)
    segment = events[start_index : end_index + 1]
    if not any(event["type"] == "verification.completed" and event.get("status") == "succeeded" for event in segment):
        return {"status": TaskStatus.FAILED.value, "reason": "trace has no successful verification"}
    artifact_path = Path(completed["artifact_path"])
    try:
        verification = verify_artifact(contract, artifact_path)
    except Exception as exc:
        return {"status": TaskStatus.FAILED.value, "reason": str(exc)}
    return {
        "status": verification["status"],
        "verification": verification,
        "replay_mode": "evidence_only",
        "side_effect_reexecution": False,
        "trace_events": len(events),
    }
