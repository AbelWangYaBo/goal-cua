from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from .contract import load_trusted_contract
from .models import ArtifactContract
from .policy import PolicyEngine
from .replay import replay_evidence
from .runner import GoalRunner
from .verifier import verify_artifact

mcp = FastMCP("goalcua")


def run_task_tool(
    contract: ArtifactContract,
    source: str,
    output: str,
    trace: str,
) -> dict[str, Any]:
    result = GoalRunner(contract, trace).run(source, output)
    replay = replay_evidence(contract, trace) if result.status.value == "succeeded" else None
    replay_payload = None
    if replay is not None:
        replay_payload = {
            "mode": replay["replay_mode"],
            "handle": f"replay://{contract.goal_id}/{Path(trace).stem}",
            "status": replay["status"],
            "side_effect_reexecution": replay["side_effect_reexecution"],
        }
    return {
        "status": result.status.value,
        "artifact": str(result.artifact_path) if result.artifact_path else None,
        "verification": result.verification,
        "side_effects": [effect.__dict__ for effect in result.side_effects],
        "trace": str(result.trace_path),
        "replay": replay_payload,
        "reason": result.reason,
    }


@mcp.tool()
def run_task(
    contract_path: str,
    source_path: str,
    output_path: str,
    trace_path: str = "runs/mcp-trace.jsonl",
) -> dict[str, Any]:
    """Run a local artifact task through contract, policy, execution and verification."""
    return run_task_tool(load_trusted_contract(contract_path), source_path, output_path, trace_path)


@mcp.tool()
def verify_artifact_tool(
    contract_path: str,
    artifact_path: str,
    source_path: str | None = None,
) -> dict[str, Any]:
    """Verify an existing artifact without executing side effects."""
    contract = load_trusted_contract(contract_path)
    policy = PolicyEngine(contract)
    artifact_decision = policy.check_action("read", artifact_path)
    if not artifact_decision.allowed or artifact_decision.requires_approval:
        return {"status": "blocked", "reason": artifact_decision.reason}
    if source_path:
        source_decision = policy.check_action("read", source_path)
        if not source_decision.allowed or source_decision.requires_approval:
            return {"status": "blocked", "reason": source_decision.reason}
    expected = Path(contract.artifact_specs[0].destination).expanduser().resolve()
    if Path(artifact_path).expanduser().resolve() != expected:
        return {"status": "blocked", "reason": "artifact path does not match contract"}
    return verify_artifact(contract, artifact_path, source_path=source_path)


@mcp.tool()
def replay_trace(contract_path: str, trace_path: str) -> dict[str, Any]:
    """Replay audit evidence only; never re-execute side effects."""
    return replay_evidence(load_trusted_contract(contract_path), trace_path)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
