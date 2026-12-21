import hashlib
from pathlib import Path

from goalcua.replay import replay_evidence
from goalcua.runner import GoalRunner


def test_replay_rechecks_artifact_without_writing(tmp_path, contract):
    output = tmp_path / "invoice-summary.csv"
    trace_path = tmp_path / "trace.jsonl"
    GoalRunner(contract, trace_path=trace_path).run(
        source=Path("growth/benchmark/fixtures/invoices.csv"), output=output
    )
    before = hashlib.sha256(output.read_bytes()).hexdigest()
    replay = replay_evidence(contract, trace_path)
    after = hashlib.sha256(output.read_bytes()).hexdigest()
    assert replay["status"] == "succeeded"
    assert before == after


def test_replay_rejects_trace_without_successful_terminal_event(tmp_path, contract):
    from goalcua.trace import AuditTrace

    trace_path = tmp_path / "trace.jsonl"
    trace = AuditTrace(trace_path)
    trace.emit("task.created", goal_id=contract.goal_id, contract_id=contract.contract_id)
    trace.emit("action.completed", artifact_path=str(tmp_path / "invoice-summary.csv"))
    replay = replay_evidence(contract, trace_path)
    assert replay["status"] == "failed"
