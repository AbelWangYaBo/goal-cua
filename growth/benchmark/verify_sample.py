#!/usr/bin/env python3
"""Independent verifier for the GoalCUA sample benchmark fixture."""

from __future__ import annotations

import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures" / "invoices.csv"
ARTIFACT = HERE / "fixtures" / "invoice-summary.csv"
EXPECTED = HERE / "fixtures" / "expected-summary.json"
REQUIRED_COLUMNS = {"invoice_no", "vendor", "issued_at", "amount", "currency"}


def main() -> int:
    raw = FIXTURE.read_bytes()
    rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))
    artifact_raw = ARTIFACT.read_bytes()
    artifact_rows = list(csv.DictReader(artifact_raw.decode("utf-8").splitlines()))
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))

    checks = {}
    checks["schema"] = bool(rows) and REQUIRED_COLUMNS.issubset(rows[0].keys())
    checks["completeness"] = len(rows) == expected["row_count"]
    checks["unique_invoice_no"] = len({row["invoice_no"] for row in rows}) == len(rows)
    total = sum((Decimal(row["amount"]) for row in rows), Decimal("0"))
    checks["totals"] = total == Decimal(expected["total_amount"])
    checks["currency"] = {row["currency"] for row in rows} == {expected["currency"]}
    checks["checksum"] = hashlib.sha256(raw).hexdigest() == expected["source_sha256"]
    checks["artifact_schema"] = bool(artifact_rows) and {"invoice_no", "vendor", "amount"}.issubset(artifact_rows[0].keys())
    checks["artifact_completeness"] = len(artifact_rows) == expected["row_count"]
    artifact_total = sum((Decimal(row["amount"]) for row in artifact_rows), Decimal("0"))
    checks["artifact_totals"] = artifact_total == Decimal(expected["total_amount"])
    checks["artifact_checksum"] = hashlib.sha256(artifact_raw).hexdigest() == expected["artifact_sha256"]

    result = {
        "status": "succeeded" if all(checks.values()) else "failed",
        "row_count": len(rows),
        "total_amount": str(total),
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "artifact_sha256": hashlib.sha256(artifact_raw).hexdigest(),
        "checks": checks,
        "evidence_refs": ["fixture:invoices.csv", "fixture:invoice-summary.csv", "verifier:verify_sample.py"],
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "succeeded" else 1


if __name__ == "__main__":
    raise SystemExit(main())
