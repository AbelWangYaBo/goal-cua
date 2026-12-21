from __future__ import annotations

import argparse
import json

from .device_check import DevicePrecheck


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="goalcua-device-check")
    parser.parse_args(argv)
    results = DevicePrecheck().run()
    print(json.dumps([{"name": item.name, "passed": item.passed, "detail": item.detail} for item in results], ensure_ascii=False, indent=2))
    return 0 if all(item.passed for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
