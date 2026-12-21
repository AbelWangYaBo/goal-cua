from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import posixpath
from urllib.parse import urlparse
from urllib.parse import unquote

from .models import ArtifactContract

ACTION_ALIASES = {
    "file_read": "read",
    "file_write": "write",
    "external_send": "send",
    "payment": "pay",
}


def _canonical_action(action: str) -> str:
    normalized = action.lower()
    return ACTION_ALIASES.get(normalized, normalized)


@dataclass
class PolicyDecision:
    allowed: bool
    reason: str
    requires_approval: bool = False


class PolicyEngine:
    def __init__(self, contract: ArtifactContract):
        self.contract = contract

    def check_file_write(self, target: str | Path) -> PolicyDecision:
        if not self.contract.side_effect_policy.allow_file_writes:
            return PolicyDecision(False, "file writes are disabled")
        resolved = Path(target).expanduser().resolve()
        for allowed in self.contract.side_effect_policy.allowed_targets:
            root = Path(allowed).expanduser().resolve()
            if resolved == root or resolved.is_relative_to(root):
                return PolicyDecision(True, "target is inside allowed write scope")
        return PolicyDecision(False, "target is outside allowed write scope")

    def check_network(self, destination: str) -> PolicyDecision:
        if not self.contract.side_effect_policy.allow_external_communication:
            return PolicyDecision(False, "external communication is disabled")
        target = urlparse(destination)
        for item in self.contract.side_effect_policy.allowed_targets:
            allowed = urlparse(item)
            if allowed.scheme not in {"http", "https"}:
                continue
            default_port = 443 if allowed.scheme == "https" else 80
            if target.scheme != allowed.scheme or target.hostname != allowed.hostname:
                continue
            if (target.port or (443 if target.scheme == "https" else 80)) != (allowed.port or default_port):
                continue
            allowed_path = posixpath.normpath(unquote(allowed.path or "/"))
            target_path = posixpath.normpath(unquote(target.path or "/"))
            if target_path == allowed_path or target_path.startswith(allowed_path.rstrip("/") + "/"):
                return PolicyDecision(True, "destination is explicitly allowed")
        return PolicyDecision(False, "destination is not in the network allowlist")

    def check_action(self, action: str, target: str | Path | None = None) -> PolicyDecision:
        normalized = _canonical_action(action)
        denied = {_canonical_action(item) for item in self.contract.scope.get("denied_actions", [])}
        if normalized in denied or any(normalized.startswith(item) for item in denied):
            return PolicyDecision(False, f"action is denied by contract: {normalized}")
        if normalized in {"send", "external_send", "payment", "pay"}:
            return self.check_network(str(target or ""))
        if normalized in {_canonical_action(item) for item in self.contract.side_effect_policy.require_approval}:
            return PolicyDecision(True, "action requires human approval", requires_approval=True)
        if normalized in {"write", "file_write"}:
            if target is None:
                return PolicyDecision(False, "write action requires a target")
            return self.check_file_write(target)
        if normalized in {"read", "file_read"}:
            if target is None:
                return PolicyDecision(False, "read action requires a target")
            resolved = Path(target).expanduser().resolve()
            for root in self.contract.scope.get("resource_roots", []):
                if resolved == Path(root).expanduser().resolve() or resolved.is_relative_to(Path(root).expanduser().resolve()):
                    return PolicyDecision(True, "target is inside allowed read scope")
            return PolicyDecision(False, "target is outside allowed read scope")
        return PolicyDecision(False, f"action is not allowed by default: {normalized}")
