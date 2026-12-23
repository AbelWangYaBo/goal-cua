from __future__ import annotations

import os
import shutil
import sys
import importlib.util
from dataclasses import dataclass


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str


class DevicePrecheck:
    def run(self) -> list[CheckResult]:
        results = [CheckResult("platform", sys.platform in {"darwin", "win32"}, sys.platform)]
        if sys.platform == "darwin":
            try:
                from ApplicationServices import AXIsProcessTrusted

                results.append(CheckResult("accessibility", AXIsProcessTrusted(), "Accessibility permission"))
            except Exception as exc:
                results.append(CheckResult("accessibility", False, str(exc)))
            try:
                from Quartz import CGPreflightScreenCaptureAccess

                results.append(CheckResult("screen_recording", CGPreflightScreenCaptureAccess(), "Screen Recording permission"))
            except Exception as exc:
                results.append(CheckResult("screen_recording", False, str(exc)))
        if sys.platform == "darwin":
            results.append(CheckResult("screencapture", os.path.exists("/usr/sbin/screencapture"), "/usr/sbin/screencapture"))
        elif sys.platform == "win32":
            for module in ("uiautomation", "mss", "win32gui"):
                try:
                    importlib.import_module(module)
                    results.append(CheckResult(module, True, f"Python module {module} imported"))
                except Exception as exc:
                    results.append(CheckResult(module, False, str(exc)))
        results.append(CheckResult("python", sys.version_info >= (3, 11), sys.version))
        return results
