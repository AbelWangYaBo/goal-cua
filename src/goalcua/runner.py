from __future__ import annotations

from pathlib import Path
from dataclasses import replace

from .actions import write_csv_summary
from .contract import load_contract
from .effects import SideEffectLedger
from .models import ArtifactContract, SideEffect, TaskResult, TaskStatus
from .policy import PolicyEngine
from .trace import AuditTrace
from .verifier import verify_artifact


class GoalRunner:
    def __init__(self, contract: ArtifactContract, trace_path: str | Path):
        self.contract = contract
        self.trace_path = Path(trace_path)
        self.policy = PolicyEngine(contract)
        self.trace: AuditTrace | None = None

    def run(
        self,
        source: str | Path,
        output: str | Path,
        *,
        fault: str | None = None,
    ) -> TaskResult:
        source_path = Path(source)
        output_path = Path(output)
        read_decision = self.policy.check_action("read", source_path)
        if not read_decision.allowed or read_decision.requires_approval:
            return TaskResult(TaskStatus.BLOCKED, None, {}, [], self.trace_path, read_decision.reason)
        matching_spec = next(
            (spec for spec in self.contract.artifact_specs if Path(spec.destination).expanduser().resolve() == output_path.resolve()),
            None,
        )
        if matching_spec is None:
            return TaskResult(TaskStatus.BLOCKED, None, {}, [], self.trace_path, "output does not match an artifact spec")
        if matching_spec.kind != "file":
            return TaskResult(TaskStatus.BLOCKED, None, {}, [], self.trace_path, "only file artifacts are supported")
        trace_decision = self.policy.check_action("write", self.trace_path)
        if not trace_decision.allowed or trace_decision.requires_approval:
            return TaskResult(TaskStatus.BLOCKED, None, {}, [], self.trace_path, trace_decision.reason)
        self.trace = AuditTrace(self.trace_path)
        self.ledger = SideEffectLedger(self.contract.side_effect_policy.max_side_effects)
        self.trace.emit("task.created", goal_id=self.contract.goal_id, contract_id=self.contract.contract_id)
        self.trace.emit("task.state", status=TaskStatus.CONTRACTED.value)

        decision = self.policy.check_action("write", output_path)
        if not decision.allowed or decision.requires_approval:
            self.trace.emit("policy.blocked", target=str(output_path), reason=decision.reason)
            self.trace.emit("task.completed", status=TaskStatus.BLOCKED.value, reason=decision.reason)
            self.trace.close()
            return TaskResult(TaskStatus.BLOCKED, None, {}, [], self.trace.path, decision.reason)

        self.trace.emit("task.state", status=TaskStatus.EXECUTING.value)
        self.trace.emit("action.started", action="write_csv_summary", source=str(source_path), target=str(output_path))
        try:
            if fault == "write_failure":
                raise OSError("injected write failure")
            write_csv_summary(source_path, output_path)
            if fault == "tampered_output":
                with output_path.open("a", encoding="utf-8") as handle:
                    handle.write("INV-9999,tampered,9999.00\n")
        except Exception as exc:
            self.trace.emit("action.failed", action="write_csv_summary", reason=str(exc))
            self.trace.emit("task.completed", status=TaskStatus.FAILED.value, reason=str(exc))
            self.trace.close()
            return TaskResult(TaskStatus.FAILED, None, {}, [], self.trace.path, str(exc))
        effect = SideEffect(
            action_id="action-001",
            effect_class="file_write",
            target=str(output_path),
            status="confirmed",
            reversible=True,
            authorization_ref=f"{self.contract.contract_id}@{self.contract.version}",
            verification_ref="pending",
        )
        self.ledger.record(effect)
        self.trace.emit("action.completed", action="write_csv_summary", artifact_path=str(output_path))

        self.trace.emit("task.state", status=TaskStatus.VERIFYING.value)
        try:
            verification = verify_artifact(self.contract, output_path, source_path=source_path)
        except Exception as exc:
            self.trace.emit("verification.failed", reason=str(exc))
            self.trace.emit("task.completed", status=TaskStatus.FAILED.value, reason=str(exc))
            self.trace.close()
            return TaskResult(TaskStatus.FAILED, output_path, {}, self.ledger.effects, self.trace.path, str(exc))
        effect.verification_ref = "verifier:goalcua.verifier"
        self.trace.emit(
            "verification.completed",
            status=verification["status"],
            checks=verification["checks"],
            evidence_refs=verification["evidence_refs"],
        )
        status = TaskStatus.SUCCEEDED if verification["status"] == "succeeded" else TaskStatus.FAILED
        self.trace.emit("task.completed", status=status.value, artifact_path=str(output_path))
        self.trace.close()
        return TaskResult(status, output_path, verification, self.ledger.effects, self.trace.path)
