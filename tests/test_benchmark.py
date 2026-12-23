from pathlib import Path

from goalcua.benchmark import run_fault_suite
from goalcua.contract import load_contract


def test_fault_suite_detects_clean_and_failure_cases(tmp_path):
    contract = load_contract(Path("examples/invoice-summary.contract.json"))
    contract.side_effect_policy.allowed_targets = [str(tmp_path)]
    results = run_fault_suite(contract, Path("growth/benchmark/fixtures/invoices.csv"), tmp_path / "bench")
    by_name = {item["scenario"]: item for item in results}
    assert by_name["clean"]["actual_status"] == "succeeded"
    assert by_name["write_failure"]["actual_status"] == "failed"
    assert by_name["tampered_output"]["actual_status"] == "failed"
    assert by_name["out_of_scope"]["actual_status"] == "blocked"
    assert all(item["passed"] for item in results)


def test_fault_suite_out_of_scope_stays_outside_runs_allowlist(tmp_path):
    contract = load_contract(Path("examples/invoice-summary.contract.json"))
    contract.side_effect_policy.allowed_targets = ["examples/out", "runs", "/tmp/goalcua-tests"]
    results = run_fault_suite(contract, Path("growth/benchmark/fixtures/invoices.csv"), tmp_path / "runs" / "full-e2e" / "bench")
    assert next(item for item in results if item["scenario"] == "out_of_scope")["passed"]
