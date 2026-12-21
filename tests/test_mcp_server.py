from pathlib import Path

from goalcua.mcp_server import run_task_tool
from goalcua.mcp_server import verify_artifact_tool


def test_mcp_run_task_tool(tmp_path, contract):
    result = run_task_tool(
        contract=contract,
        source="growth/benchmark/fixtures/invoices.csv",
        output=str(tmp_path / "invoice-summary.csv"),
        trace=str(tmp_path / "trace.jsonl"),
    )
    assert result["status"] == "succeeded"
    assert result["verification"]["checks"]["totals"] is True
    assert result["replay"]["mode"] == "evidence_only"


def test_mcp_verify_blocks_reads_outside_policy(tmp_path):
    outside = tmp_path / "outside.csv"
    outside.write_text("invoice_no,vendor,amount\nX,Y,1.00\n", encoding="utf-8")
    result = verify_artifact_tool("examples/invoice-summary.contract.json", str(outside))
    assert result["status"] == "blocked"
    assert "details" not in result
