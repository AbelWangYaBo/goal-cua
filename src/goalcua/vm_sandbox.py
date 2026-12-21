from __future__ import annotations

import shutil
import subprocess
from typing import Any, Protocol


class VMRunner(Protocol):
    def run(self, args: list[str]) -> dict[str, Any]: ...


class UTMVMRunner:
    def __init__(self, executable: str = "utmctl"):
        self.executable = executable

    def run(self, args: list[str]) -> dict[str, Any]:
        if shutil.which(self.executable) is None:
            raise RuntimeError(f"{self.executable} is not installed")
        result = subprocess.run([self.executable, *args], capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip())
        return {"status": "ok", "stdout": result.stdout}


class VMSandbox:
    def __init__(self, runner: VMRunner, vm_name: str):
        if not vm_name or vm_name.startswith("-"):
            raise ValueError("VM name must not be empty or start with '-'")
        self.runner = runner
        self.vm_name = vm_name

    def start(self) -> dict[str, Any]:
        return self.runner.run(["start", self.vm_name])

    def stop(self) -> dict[str, Any]:
        return self.runner.run(["stop", self.vm_name])

    def snapshot(self, name: str) -> dict[str, Any]:
        if not name or name.startswith("-"):
            raise ValueError("snapshot name must not be empty or start with '-'")
        return self.runner.run(["snapshot", self.vm_name, name])

    def restore(self, name: str) -> dict[str, Any]:
        if not name or name.startswith("-"):
            raise ValueError("snapshot name must not be empty or start with '-'")
        return self.runner.run(["restore", self.vm_name, name])

    def run(self, command: list[str]) -> dict[str, Any]:
        return self.runner.run(["exec", self.vm_name, *command])
