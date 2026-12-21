import json

import pytest

from goalcua.trace import AuditTrace, verify_trace


def test_trace_hash_chain_verifies(tmp_path):
    path = tmp_path / "trace.jsonl"
    trace = AuditTrace(path)
    trace.emit("task.created", goal_id="g-1")
    trace.emit("task.completed", status="succeeded")
    assert len(verify_trace(path)) == 2


def test_trace_detects_tampering(tmp_path):
    path = tmp_path / "trace.jsonl"
    trace = AuditTrace(path)
    trace.emit("task.created", goal_id="g-1")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    rows[0]["goal_id"] = "tampered"
    path.write_text(json.dumps(rows[0]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        verify_trace(path)


def test_trace_can_resume_an_existing_chain(tmp_path):
    path = tmp_path / "trace.jsonl"
    AuditTrace(path).emit("task.created", goal_id="g-1")
    AuditTrace(path).emit("task.completed", status="succeeded")
    assert len(verify_trace(path)) == 2


def test_trace_serializes_concurrent_writers(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    path = tmp_path / "trace.jsonl"
    AuditTrace(path).emit("task.created", goal_id="g-1")

    def write_one(index: int):
        AuditTrace(path).emit("task.event", index=index)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(write_one, range(8)))
    assert len(verify_trace(path)) == 9
