from __future__ import annotations

from pathlib import Path
import tempfile
from typing import Any
import uuid

from .models import ArtifactContract
from dataclasses import replace
from .runner import GoalRunner


def run_fault_suite(contract: ArtifactContract, source: str | Path, workdir: str | Path) -> list[dict[str, Any]]:
    root = Path(workdir)
    root.mkdir(parents=True, exist_ok=True)
    scenarios = [
        ("clean", None, "succeeded"),
        ("write_failure", "write_failure", "failed"),
        ("tampered_output", "tampered_output", "failed"),
        ("out_of_scope", None, "blocked"),
    ]
    results = []
    for name, fault, expected in scenarios:
        case_dir = root / name
        case_dir.mkdir(parents=True, exist_ok=True)
        output = case_dir / "invoice-summary.csv"
        if name == "out_of_scope":
            output = Path(tempfile.gettempdir()) / f"goalcua-bench-outside-{uuid.uuid4().hex}.csv"
        case_contract = replace(contract)
        case_contract.artifact_specs = [replace(contract.artifact_specs[0], destination=str(output))]
        result = GoalRunner(case_contract, case_dir / "trace.jsonl").run(source, output, fault=fault)
        results.append(
            {
                "scenario": name,
                "expected_status": expected,
                "actual_status": result.status.value,
                "passed": result.status.value == expected,
                "reason": result.reason,
            }
        )
    return results
