from __future__ import annotations

import argparse
import json

from .config import DataClass, SecurityLevel
from .framework import GoalCUAFramework


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="goalcua-framework")
    parser.add_argument("--config", default="examples/full-framework.toml")
    sub = parser.add_subparsers(dest="command", required=True)
    route = sub.add_parser("route")
    route.add_argument("--capabilities", required=True, help="comma separated")
    route.add_argument("--data-class", default="public")
    route.add_argument("--priority", default="trust")
    route.add_argument("--min-trust", type=int, default=0)
    route.add_argument("--min-security", default="balanced")
    receipt = sub.add_parser("receipt")
    receipt.add_argument("--payload", required=True)
    sandbox = sub.add_parser("sandbox-profile")
    args = parser.parse_args(argv)

    framework = GoalCUAFramework.from_file(args.config)
    if args.command == "route":
        result = framework.route(
            capabilities=[item.strip() for item in args.capabilities.split(",") if item.strip()],
            data_class=DataClass[args.data_class.upper()],
            priority=args.priority,
            min_trust=args.min_trust,
            min_security=SecurityLevel[args.min_security.upper()],
        )
        payload = {"endpoint": result.endpoint.id, "base_url": result.endpoint.base_url, "reason": result.reason}
    elif args.command == "receipt":
        payload = framework.issue_receipt(json.loads(args.payload))
    else:
        payload = {"profile": framework.sandbox.profile(framework.config.sandbox.allowed_reads, framework.config.sandbox.allowed_writes, framework.config.sandbox.allow_network)}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
