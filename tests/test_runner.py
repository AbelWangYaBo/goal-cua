import csv
import hashlib
import json
from pathlib import Path

from goalcua.contract import load_contract
from goalcua.runner import GoalRunner


def _rows(path: Path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_runner_succeeds_and_writes_audit_trace(tmp_path, contract):
    output = tmp_path / "invoice-summary.csv"
    trace_path = tmp_path / "trace.jsonl"
    runner = GoalRunner(contract, trace_path=trace_path)
    result = runner.run(source=Path("growth/benchmark/fixtures/invoices.csv"), output=output)

    assert result.status == "succeeded"
    assert result.artifact_path == output
    assert len(_rows(output)) == 3
    assert result.verification["checks"]["totals"] is True
    assert result.side_effects[0].effect_class == "file_write"
    assert result.side_effects[0].status == "confirmed"

    events = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines()]
    assert events[0]["type"] == "task.created"
    assert events[-1]["type"] == "task.completed"
    assert all(event["hash"] for event in events)


def test_runner_fails_when_artifact_is_tampered(tmp_path, contract):
    for criterion in contract.acceptance_criteria:
        if criterion.check == "csv_total":
            criterion.params["expected"] = "999.00"
    output = tmp_path / "invoice-summary.csv"
    runner = GoalRunner(contract, trace_path=tmp_path / "trace.jsonl")
    result = runner.run(source=Path("growth/benchmark/fixtures/invoices.csv"), output=output)
    assert result.status == "failed"
    assert result.verification["checks"]["totals"] is False


def test_runner_blocks_source_outside_read_scope(tmp_path, contract):
    runner = GoalRunner(contract, trace_path=tmp_path / "trace.jsonl")
    result = runner.run(source=tmp_path.parent / "outside.csv", output=tmp_path / "invoice-summary.csv")
    assert result.status == "blocked"


def test_runner_blocks_trace_outside_write_scope(tmp_path, contract):
    runner = GoalRunner(contract, trace_path=tmp_path.parent / "trace.jsonl")
    result = runner.run(source=Path("growth/benchmark/fixtures/invoices.csv"), output=tmp_path / "invoice-summary.csv")
    assert result.status == "blocked"


def test_runner_respects_denied_write_action(tmp_path, contract):
    contract.scope["denied_actions"] = ["write"]
    runner = GoalRunner(contract, trace_path=tmp_path / "trace.jsonl")
    result = runner.run(source=Path("growth/benchmark/fixtures/invoices.csv"), output=tmp_path / "invoice-summary.csv")
    assert result.status == "blocked"
    assert not (tmp_path / "trace.jsonl").exists()
    assert not (tmp_path / "trace.jsonl.lock").exists()


def test_runner_blocks_write_requiring_approval(tmp_path, contract):
    contract.side_effect_policy.require_approval = ["write"]
    runner = GoalRunner(contract, trace_path=tmp_path / "trace.jsonl")
    result = runner.run(source=Path("growth/benchmark/fixtures/invoices.csv"), output=tmp_path / "invoice-summary.csv")
    assert result.status == "blocked"
    assert not (tmp_path / "trace.jsonl").exists()


def test_runner_respects_file_write_alias_denial(tmp_path, contract):
    contract.scope["denied_actions"] = ["file_write"]
    runner = GoalRunner(contract, trace_path=tmp_path / "trace.jsonl")
    result = runner.run(source=Path("growth/benchmark/fixtures/invoices.csv"), output=tmp_path / "invoice-summary.csv")
    assert result.status == "blocked"
    assert not (tmp_path / "trace.jsonl").exists()


def test_runner_blocks_out_of_scope_write(tmp_path, contract):
    runner = GoalRunner(contract, trace_path=tmp_path / "trace.jsonl")
    result = runner.run(source=Path("growth/benchmark/fixtures/invoices.csv"), output=tmp_path.parent / "outside.csv")
    assert result.status == "blocked"
    assert not (tmp_path.parent / "outside.csv").exists()
