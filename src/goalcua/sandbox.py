from __future__ import annotations

import subprocess
from pathlib import Path, PurePosixPath


class MacOSSandbox:
    @staticmethod
    def _validate_path(path: str) -> str:
        pure = PurePosixPath(path)
        if not pure.is_absolute() or ".." in pure.parts:
            raise ValueError(f"sandbox path must be absolute and normalized: {path}")
        return path.replace("\\", "\\\\").replace('"', '\\"')

    def profile(self, allowed_reads: list[str], allowed_writes: list[str], allow_network: bool = False) -> str:
        read_rules = "\n".join(f"  (allow file-read* (subpath \"{self._validate_path(path)}\"))" for path in allowed_reads)
        write_rules = "\n".join(f"  (allow file-write* (subpath \"{self._validate_path(path)}\"))" for path in allowed_writes)
        network_rule = "  (allow network*)" if allow_network else "  (deny network*)"
        return f"""(version 1)
(deny default)
{read_rules}
{write_rules}
{network_rule}
(allow process-exec)
(allow sysctl-read)
(allow mach-lookup
  (global-name \"com.apple.cs.agent\")
  (global-name \"com.apple.coreservices.launchservicesd\"))
"""

    def run(self, command: list[str], *, allowed_reads: list[str], allowed_writes: list[str], allow_network: bool = False, timeout: float = 30) -> subprocess.CompletedProcess:
        profile = self.profile(allowed_reads, allowed_writes, allow_network)
        result = subprocess.run(["/usr/bin/sandbox-exec", "-p", profile, *command], capture_output=True, text=True, timeout=timeout)
        if result.returncode != 0:
            raise RuntimeError(f"sandbox command failed: {result.stderr.strip()}")
        return result
