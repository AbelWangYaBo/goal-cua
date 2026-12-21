#!/usr/bin/env python3
"""Local quality gate for the GoalCUA growth kit.

This script is intentionally conservative. It cannot judge writing quality, but it
can catch missing assets, broken local references, placeholder media, accidental
secrets, and overclaim language before anything is published.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GROWTH = ROOT / "growth"

REQUIRED = [
    "README.md",
    "positioning.md",
    "launch-checklist.md",
    "rfc/001-artifact-contract.md",
    "rfc/002-strict-closed-loop.md",
    "rfc/003-bounded-rsi.md",
    "benchmark/v0.1.md",
    "benchmark/task.schema.json",
    "benchmark/sample-task.json",
    "benchmark/sample-trace.jsonl",
    "benchmark/verify_sample.py",
    "benchmark/fixtures/invoices.csv",
    "benchmark/fixtures/invoice-summary.csv",
    "benchmark/fixtures/expected-summary.json",
    "demo/index.html",
    "demo/styles.css",
    "demo/main.js",
    "demo/storyboard.md",
    "mcp/run-task.example.json",
    "mcp/response.example.json",
    "content/hacker-news.md",
    "content/x-thread.md",
    "content/zhihu.md",
    "content/juejin.md",
    "content/faq.md",
    "content/messaging-matrix.md",
    "talk/outline.md",
    "outreach/design-partners.md",
    "plan/90-days.md",
    "plan/metrics.md",
]

PLACEHOLDER_PATTERNS = [
    r"unsplash",
    r"picsum",
    r"placeholder\.com",
    r"placehold\.co",
    r"via\.placeholder",
    r"lorem\.space",
    r"dummyimage",
]

SECRET_PATTERNS = [
    r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"][^'\"]{12,}['\"]",
    r"gh[pousr]_[A-Za-z0-9]{20,}",
    r"sk-[A-Za-z0-9]{20,}",
]

PERSONAL_PATH_PATTERNS = [
    r"/Volumes/APFS_2/abel",
    r"/Users/abel",
    r"lifetechmed",
]

OVERCLAIM_PATTERNS = [
    r"100%\s*安全",
    r"绝对安全",
    r"保证不会",
    r"已经生产可用",
    r"已实现生产级",
]


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []
    checks: list[dict[str, str]] = []

    for item in REQUIRED:
        path = GROWTH / item
        if not path.is_file():
            errors.append(f"missing required file: growth/{item}")
        elif path.stat().st_size == 0:
            errors.append(f"empty required file: growth/{item}")
        else:
            checks.append({"check": "required_file", "target": f"growth/{item}", "status": "pass"})

    text_files = [
        path
        for path in GROWTH.rglob("*")
        if path.is_file() and path.suffix.lower() in {".md", ".html", ".css", ".js", ".json"}
    ]

    for path in text_files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for pattern in PLACEHOLDER_PATTERNS:
            if re.search(pattern, text, re.I):
                errors.append(f"placeholder media reference in {rel(path)}: {pattern}")
        for pattern in SECRET_PATTERNS:
            if re.search(pattern, text):
                errors.append(f"possible secret in {rel(path)}: {pattern}")
        for pattern in PERSONAL_PATH_PATTERNS:
            if re.search(pattern, text, re.I):
                errors.append(f"personal path or identity in {rel(path)}: {pattern}")
        for pattern in OVERCLAIM_PATTERNS:
            if re.search(pattern, text, re.I):
                warnings.append(f"overclaim phrase in {rel(path)}: {pattern}")

        if path.suffix.lower() == ".md":
            if text.count("```") % 2 != 0:
                errors.append(f"unbalanced Markdown code fences in {rel(path)}")
            for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", text):
                target = target.strip()
                if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                local_target = target.split("#", 1)[0]
                if local_target and not (path.parent / local_target).exists():
                    errors.append(f"broken local markdown link in {rel(path)}: {target}")

    demo_html = GROWTH / "demo" / "index.html"
    if demo_html.is_file():
        html = demo_html.read_text(encoding="utf-8", errors="replace")
        if "Concept demo" not in html and "概念演示" not in html:
            errors.append("demo/index.html must visibly label itself as a concept demo")
        for target in re.findall(r"(?:src|href)=[\"']\./([^\"']+)[\"']", html):
            if not (demo_html.parent / target).exists():
                errors.append(f"broken local demo asset reference: {target}")

    for path in (GROWTH / "mcp").glob("*.json"):
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"invalid JSON in {rel(path)}: {exc}")

    demo_js = GROWTH / "demo" / "main.js"
    if demo_js.is_file():
        js_text = demo_js.read_text(encoding="utf-8", errors="replace")
        if "goal !== PRESET_GOAL" not in js_text or "超出当前 Demo 范围" not in js_text:
            errors.append("demo must reject non-preset goals instead of running the fixed invoice script")
        if "goalInput.value.trim() !== PRESET_GOAL" not in js_text or "拒绝跨目标恢复" not in js_text:
            errors.append("demo recovery must revalidate the preset goal")
        result = subprocess.run(["node", "--check", str(demo_js)], capture_output=True, text=True)
        if result.returncode != 0:
            errors.append(f"demo JS syntax error: {result.stderr.strip()}")
        else:
            checks.append({"check": "js_syntax", "target": "growth/demo/main.js", "status": "pass"})

    landing = ROOT / "index.html"
    if landing.is_file():
        landing_text = landing.read_text(encoding="utf-8", errors="replace")
        if 'href="./growth/demo/"' not in landing_text:
            errors.append("landing page must link to the local concept demo")
        if 'href="https://github.com/AbelWangYaBo/goal-cua/discussions/1"' not in landing_text:
            errors.append("landing page must link to the single design-feedback discussion")
    else:
        errors.append("missing root landing page")

    mcp_request = GROWTH / "mcp" / "run-task.example.json"
    mcp_response = GROWTH / "mcp" / "response.example.json"
    if mcp_request.is_file() and mcp_response.is_file():
        request_data = json.loads(mcp_request.read_text(encoding="utf-8"))
        response_data = json.loads(mcp_response.read_text(encoding="utf-8"))
        arguments = request_data.get("params", {}).get("arguments", {})
        if "policy" in arguments:
            errors.append("MCP request must keep policy only inside the artifact contract")
        if "side_effect_policy" not in arguments.get("contract", {}):
            errors.append("MCP request contract is missing side_effect_policy")
        structured = response_data.get("result", {}).get("structuredContent", {})
        if structured.get("status") != "succeeded":
            errors.append("MCP response must use the canonical succeeded terminal state")
        replay = structured.get("replay", {})
        if replay.get("mode") != "evidence_only" or not replay.get("handle"):
            errors.append("MCP response must include replay mode and handle")

    sample_task = GROWTH / "benchmark" / "sample-task.json"
    sample_trace = GROWTH / "benchmark" / "sample-trace.jsonl"
    if sample_task.is_file() and sample_trace.is_file():
        task_data = json.loads(sample_task.read_text(encoding="utf-8"))
        checks_required = set(task_data.get("artifact", {}).get("checks", []))
        if "completeness" not in checks_required:
            errors.append("sample benchmark task must include completeness")
        if task_data.get("artifact", {}).get("type") != "csv":
            errors.append("sample benchmark artifact must match the CSV fixture")
        trace_rows = [json.loads(line) for line in sample_trace.read_text(encoding="utf-8").splitlines() if line.strip()]
        passed = [row for row in trace_rows if row.get("type") == "verification.passed"]
        if not passed or "completeness" not in passed[-1].get("checks", []):
            errors.append("sample trace final verification must include completeness")

    verifier = GROWTH / "benchmark" / "verify_sample.py"
    if verifier.is_file():
        result = subprocess.run([sys.executable, str(verifier)], capture_output=True, text=True)
        if result.returncode != 0:
            errors.append(f"sample benchmark verifier failed: {result.stderr.strip() or result.stdout.strip()}")
        else:
            checks.append({"check": "benchmark_verifier", "target": "growth/benchmark/verify_sample.py", "status": "pass"})

    report = {
        "root": str(ROOT),
        "required_files": len(REQUIRED),
        "text_files_scanned": len(text_files),
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
    }

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
