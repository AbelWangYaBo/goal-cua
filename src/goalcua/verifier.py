from __future__ import annotations

import csv
import hashlib
from decimal import Decimal
from pathlib import Path
from typing import Any

from .models import ArtifactContract


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def verify_artifact(
    contract: ArtifactContract,
    artifact_path: str | Path,
    *,
    source_path: str | Path | None = None,
) -> dict[str, Any]:
    path = Path(artifact_path)
    checks: dict[str, bool] = {}
    details: dict[str, Any] = {}
    if not path.is_file():
        return {
            "status": "failed",
            "checks": {criterion.criterion_id: False for criterion in contract.acceptance_criteria},
            "details": {"error": "artifact does not exist"},
            "evidence_refs": [],
        }

    for criterion in contract.acceptance_criteria:
        check = criterion.check
        params = criterion.params
        if check == "file_exists":
            result = path.is_file()
        elif check == "csv_schema":
            columns, _ = _read_csv(path)
            result = set(params.get("columns", [])).issubset(columns)
        elif check == "row_count":
            _, rows = _read_csv(path)
            expected = params.get("expected")
            if expected is None and source_path is not None:
                _, source_rows = _read_csv(Path(source_path))
                expected = len(source_rows)
            result = len(rows) == int(expected)
            details["row_count"] = len(rows)
        elif check == "csv_total":
            _, rows = _read_csv(path)
            column = params.get("column", "amount")
            total = sum((Decimal(row[column]) for row in rows), Decimal("0"))
            expected = params.get("expected")
            result = total == Decimal(str(expected))
            details["total"] = str(total)
        elif check == "sha256":
            result = path.is_file()
            actual = hashlib.sha256(path.read_bytes()).hexdigest() if result else None
            result = actual == params.get("expected_sha256")
            details["sha256"] = actual
        else:
            raise ValueError(f"unsupported verification check: {check}")
        checks[criterion.criterion_id] = bool(result)

    required = [c for c in contract.acceptance_criteria if c.required]
    passed = all(checks[c.criterion_id] for c in required)
    return {
        "status": "succeeded" if passed else "failed",
        "checks": checks,
        "details": details,
        "evidence_refs": [f"artifact:{path.name}", "verifier:goalcua.verifier"],
    }
