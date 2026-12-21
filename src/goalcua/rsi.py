from __future__ import annotations

from dataclasses import dataclass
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
