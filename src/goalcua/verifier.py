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


def _uia_text_candidates(evidence: Any) -> tuple[list[str], list[str]]:
    strings: list[str] = []
    refs: list[str] = []
    seen_refs: set[str] = set()

    def add_text(value: Any) -> None:
        if isinstance(value, str) and value:
            strings.append(value)

    def add_element(element: Any) -> None:
        if isinstance(element, dict):
            add_text(element.get("name"))
            add_text(element.get("value"))
            add_text(element.get("text"))
        elif isinstance(element, str):
            add_text(element)

    def add_change(change: Any) -> None:
        if not isinstance(change, dict):
            add_element(change)
            return
        add_element(change.get("after"))
        add_element(change.get("before"))
        add_text(change.get("name"))
        add_text(change.get("text"))

    def add_ref(ref: str) -> None:
        if ref not in seen_refs:
            seen_refs.add(ref)
            refs.append(ref)

    def add_item(item: Any) -> None:
        if isinstance(item, str):
            add_text(item)
            return
        if not isinstance(item, dict):
            return
        observation_id = item.get("observation_id")
        if observation_id:
            add_ref(f"observation:{observation_id}")
        screenshot = item.get("screenshot_path")
        if screenshot:
            add_ref(f"screenshot:{screenshot}")
        add_text(item.get("window_title"))
        elements = item.get("elements")
        if isinstance(elements, list):
            for element in elements:
                add_element(element)
        changes = item.get("changed_elements")
        if isinstance(changes, list):
            for change in changes:
                add_change(change)
        details = item.get("details")
        if isinstance(details, dict):
            if isinstance(details.get("elements"), list):
                for element in details["elements"]:
                    add_element(element)
            if isinstance(details.get("changed_elements"), list):
                for change in details["changed_elements"]:
                    add_change(change)

    items = evidence if isinstance(evidence, (list, tuple)) else [evidence]
    for entry in items:
        add_item(entry)
    return strings, refs


def verify_text_in_uia(expected_text: str, evidence: Any) -> dict[str, Any]:
    """Deterministic check that ``expected_text`` appears in UIA/window text.

    ``evidence`` may be a single observation dict, a single event dict, or a
    list of events/observations. Text is collected from ``window_title``,
    element names/values and UIA change records (``changed_elements``). This is
    independent from the Artifact Contract verification path
    (:func:`verify_artifact`).
    """
    if not isinstance(expected_text, str) or not expected_text:
        return {
            "status": "failed",
            "passed": False,
            "expected_text": expected_text,
            "matches": 0,
            "checked_strings": 0,
            "evidence_refs": [],
            "reason": "expected_text is empty",
        }
    strings, refs = _uia_text_candidates(evidence)
    matches = sum(1 for text in strings if expected_text in text)
    passed = matches > 0
    return {
        "status": "passed" if passed else "failed",
        "passed": passed,
        "expected_text": expected_text,
        "matches": matches,
        "checked_strings": len(strings),
        "evidence_refs": refs[:20],
        "reason": "text found in UIA/window evidence" if passed else "text not found in UIA/window evidence",
        "verifier": "verifier:goalcua.verify_text_in_uia",
    }
