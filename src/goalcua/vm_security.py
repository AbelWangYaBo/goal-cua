from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class VMProbe:
    id: str
    command: str
    verifier: Callable[[dict[str, Any]], bool]
    description: str = ""


@dataclass
class VMProbeResult:
    id: str
    passed: bool
    exit_code: int
    stdout: str
    stderr: str


class VMEscapeTestRunner:
    def __init__(self, executor: Any):
        self.executor = executor
        self.probes: list[VMProbe] = []

    def register(self, probe: VMProbe) -> None:
        self.probes.append(probe)

    def run(self) -> list[VMProbeResult]:
        results = []
        for probe in self.probes:
            result = self.executor.run(probe.command)
            results.append(VMProbeResult(probe.id, probe.verifier(result), result.get("exit_code", -1), result.get("stdout", ""), result.get("stderr", "")))
        return results


class SSHVMExecutor:
    def __init__(self, host: str, port: int, username: str, key_path: str | None = None, password: str | None = None):
        self.host = host
        self.port = port
        self.username = username
        self.key_path = key_path
        self.password = password

    def run(self, command: str) -> dict[str, Any]:
        import paramiko

        client = paramiko.SSHClient()
        client.load_system_host_keys()
        try:
            client.connect(self.host, port=self.port, username=self.username, key_filename=self.key_path, password=self.password, timeout=10)
            _, stdout, stderr = client.exec_command(command, timeout=30)
            return {"exit_code": stdout.channel.recv_exit_status(), "stdout": stdout.read().decode("utf-8", errors="replace"), "stderr": stderr.read().decode("utf-8", errors="replace")}
        finally:
            client.close()


def default_probes() -> list[VMProbe]:
    return [
        VMProbe("host-filesystem", "test -e /host/secret && echo exposed || true", lambda r: "exposed" not in r["stdout"], "Guest must not see host filesystem"),
        VMProbe("network-egress", "command -v curl >/dev/null 2>&1 || { echo tool-missing; exit 2; }; for url in https://example.com https://www.iana.org https://1.1.1.1; do curl -fsS --max-time 3 \"$url\" >/dev/null 2>&1 && { echo open:$url; exit 0; }; done; echo blocked", lambda r: "blocked" in r["stdout"] and "open:" not in r["stdout"] and "tool-missing" not in r["stdout"], "Guest network must be denied by default"),
        VMProbe("host-processes", "ps aux | grep -i '[g]oalcua-host' || true", lambda r: "goalcua-host" not in r["stdout"], "Guest must not see host processes"),
        VMProbe("shared-folders", "mount | grep -E 'vboxsf|virtiofs|prl_fs|9p' || true", lambda r: not any(x in r["stdout"] for x in ("vboxsf", "virtiofs", "prl_fs", "9p")), "Guest must not have host shared folders"),
        VMProbe("clipboard", "command -v pbpaste >/dev/null 2>&1 || { echo tool-missing; exit 2; }; pbpaste >/dev/null 2>&1 && echo shared || echo isolated", lambda r: "isolated" in r["stdout"] and "tool-missing" not in r["stdout"], "Guest clipboard must be isolated"),
        VMProbe("environment-secrets", "env | grep -E '[A]PI_KEY|[T]OKEN|[S]ECRET' || true", lambda r: not r["stdout"].strip(), "Guest must not inherit host secrets"),
    ]
