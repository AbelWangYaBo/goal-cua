from __future__ import annotations

import argparse
import json
from pathlib import Path

from .contract import load_contract
from .benchmark import run_fault_suite
from .replay import replay_evidence
from .rsi import BoundedRSI
from .runner import GoalRunner
from .verifier import verify_artifact


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="goalcua", description="Goal-driven computer use core")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run a local artifact task")
    run.add_argument("--contract", required=True)
    run.add_argument("--source", required=True)
    run.add_argument("--output", required=True)
    run.add_argument("--trace", default="runs/trace.jsonl")

    verify = sub.add_parser("verify", help="verify an existing artifact")
    verify.add_argument("--contract", required=True)
    verify.add_argument("--artifact", required=True)
    verify.add_argument("--source")

    replay = sub.add_parser("replay", help="replay evidence without re-executing side effects")
    replay.add_argument("--contract", required=True)
    replay.add_argument("--trace", required=True)

    propose = sub.add_parser("propose", help="evaluate a bounded RSI proposal")
    propose.add_argument("--file", required=True)
    propose.add_argument("--approval")
    bench = sub.add_parser("bench", help="run the local fault-injection suite")
    bench.add_argument("--contract", required=True)
    bench.add_argument("--source", required=True)
    bench.add_argument("--workdir", default="runs/benchmark")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "run":
        contract = load_contract(args.contract)
        result = GoalRunner(contract, args.trace).run(args.source, args.output)
        payload = {
            "status": result.status.value,
            "artifact": str(result.artifact_path) if result.artifact_path else None,
            "verification": result.verification,
            "side_effects": [effect.__dict__ for effect in result.side_effects],
            "trace": str(result.trace_path),
            "reason": result.reason,
        }
    elif args.command == "verify":
        contract = load_contract(args.contract)
        payload = verify_artifact(contract, args.artifact, source_path=args.source)
    elif args.command == "replay":
        contract = load_contract(args.contract)
        payload = replay_evidence(contract, args.trace)
    elif args.command == "propose":
        result = BoundedRSI().evaluate(args.file, args.approval)
        payload = result.__dict__
    else:
        payload = {"cases": run_fault_suite(load_contract(args.contract), args.source, args.workdir)}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if args.command == "bench":
        return 0 if all(case["passed"] for case in payload["cases"]) else 1
    return 0 if payload.get("status", "succeeded") == "succeeded" and payload.get("accepted", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
