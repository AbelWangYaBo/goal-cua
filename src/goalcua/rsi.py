from __future__ import annotations

from dataclasses import dataclass
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from pathlib import PurePosixPath

FORBIDDEN_SEGMENTS = ("policy", "network", "permission", "safety", "executor", "audit", "trace", "update", "sign")
ALLOWED_ROOTS = ("prompts/", "adapters/", "evals/", "docs/")


@dataclass
class ProposalResult:
    accepted: bool
    requires_canary: bool
    reason: str


class BoundedRSI:
    def evaluate(self, proposal_path: str | Path, approval: str | None) -> ProposalResult:
        if not approval:
            raise ValueError("human approval is required")
        text = Path(proposal_path).read_text(encoding="utf-8")
        paths = []
        for line in text.splitlines():
            if line.startswith("+++ b/"):
                paths.append(line[6:])
            elif line.startswith("--- a/"):
                paths.append(line[6:])
        if not paths:
            raise ValueError("proposal does not name any files")
        for path in paths:
            lowered = path.lower()
            pure = PurePosixPath(path)
            if pure.is_absolute() or ".." in pure.parts:
                raise ValueError(f"proposal path is not normalized: {path}")
            if any(segment in lowered for segment in FORBIDDEN_SEGMENTS):
                raise ValueError(f"proposal touches a protected core file: {path}")
            if not lowered.startswith(ALLOWED_ROOTS):
                raise ValueError(f"proposal path is outside the auto-improvement allowlist: {path}")
        return ProposalResult(True, True, "proposal is eligible for offline evaluation and canary rollout")


@dataclass
class EvaluationResult:
    passed: bool
    returncode: int
    stdout: str
    stderr: str


class OfflineEvaluator:
    def run(self, command: list[str], timeout: float = 60, env: dict[str, str] | None = None, cwd: str | Path | None = None) -> EvaluationResult:
        safe_env = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", ""), "LANG": os.environ.get("LANG", "C.UTF-8"), "TERM": os.environ.get("TERM", "dumb")}
        if env:
            safe_env.update(env)
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, env=safe_env, cwd=cwd)
        return EvaluationResult(result.returncode == 0, result.returncode, result.stdout, result.stderr)


@dataclass
class CanaryResult:
    status: str
    evaluation: EvaluationResult
    reason: str = ""


class CanaryDeployer:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.state_path = self.root / "state.json"

    def _read_state(self) -> dict:
        return json.loads(self.state_path.read_text(encoding="utf-8")) if self.state_path.exists() else {"active": None}

    def _write_state(self, state: dict) -> None:
        self.state_path.write_text(json.dumps(state), encoding="utf-8")

    def promote(self, candidate: str, eval_command: list[str]) -> CanaryResult:
        previous = self._read_state()
        backup = Path(tempfile.mkdtemp(prefix="goalcua-canary-", dir=str(self.root.parent)))
        shutil.copytree(self.root, backup / "root")
        self._write_state({"active": candidate, "canary": True})
        try:
            evaluation = OfflineEvaluator().run(eval_command, cwd=self.root)
        except Exception as exc:
            evaluation = EvaluationResult(False, -1, "", str(exc))
        if evaluation.passed:
            shutil.rmtree(backup)
            self._write_state({"active": candidate, "canary": False})
            return CanaryResult("promoted", evaluation)
        shutil.rmtree(self.root)
        shutil.copytree(backup / "root", self.root)
        shutil.rmtree(backup)
        self._write_state(previous)
        return CanaryResult("rolled_back", evaluation, "offline evaluation failed")
