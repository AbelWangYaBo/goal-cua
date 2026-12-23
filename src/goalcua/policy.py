from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
import posixpath
from typing import Any, Iterable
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


DEFAULT_APPROVAL_KEYWORDS = ("send", "submit", "delete", "payment", "permission_change")
RISKY_METADATA_FIELDS = {
    "observation_id",
    "expected_active_app",
    "approval_id",
    "generation",
    "trigger_event_type",
    "timestamp",
}


@dataclass
class RiskDecision:
    allowed: bool
    requires_approval: bool
    reason: str
    approval_id: str | None = None
    blocked: bool = False


class ActionRiskPolicy:
    """Marks risky realtime actions as requiring human approval.

    Actions containing any of ``send`` / ``submit`` / ``delete`` /
    ``payment`` / ``permission_change`` (case-insensitive, in any string field
    such as verb/text/target/key) require approval. Without an approval id the
    action is blocked (``allowed=False``, ``blocked=True``). Once approved via
    :meth:`approve`, the decision carries the bound ``approval_id``.
    """

    def __init__(
        self,
        approval_keywords: Iterable[str] | None = None,
        approvals: dict[str, str] | None = None,
    ):
        keywords = DEFAULT_APPROVAL_KEYWORDS if approval_keywords is None else approval_keywords
        self.approval_keywords = tuple(str(item).lower() for item in keywords if str(item))
        self.approvals: dict[str, str] = dict(approvals or {})

    @staticmethod
    def fingerprint(action: dict[str, Any]) -> str:
        cleaned = {
            key: value
            for key, value in dict(action or {}).items()
            if not str(key).startswith("_") and key not in RISKY_METADATA_FIELDS
        }
        return json.dumps(cleaned, sort_keys=True, ensure_ascii=False, separators=(",", ":"))

    @staticmethod
    def _texts(action: dict[str, Any]) -> list[str]:
        collected: list[str] = []

        def walk(value: Any) -> None:
            if isinstance(value, str):
                collected.append(value.lower())
            elif isinstance(value, dict):
                for item in value.values():
                    walk(item)
            elif isinstance(value, (list, tuple)):
                for item in value:
                    walk(item)

        filtered = {
            key: value
            for key, value in dict(action or {}).items()
            if not str(key).startswith("_") and key not in RISKY_METADATA_FIELDS
        }
        walk(filtered)
        return collected

    def match_keywords(self, action: dict[str, Any]) -> list[str]:
        texts = self._texts(action)
        hits: list[str] = []
        for keyword in self.approval_keywords:
            variants = {keyword, keyword.replace("_", " "), keyword.replace("_", "-")}
            if any(variant in text for text in texts for variant in variants):
                hits.append(keyword)
        return hits

    def requires_approval(self, action: dict[str, Any]) -> bool:
        return bool(self.match_keywords(action))

    def approve(self, action: dict[str, Any], approval_id: str) -> str:
        if not str(approval_id or "").strip():
            raise ValueError("approval_id must be non-empty")
        self.approvals[self.fingerprint(action)] = str(approval_id)
        return str(approval_id)

    def check(self, action: dict[str, Any], approval_id: str | None = None) -> RiskDecision:
        hits = self.match_keywords(action)
        if not hits:
            return RiskDecision(True, False, "no approval required")
        bound = str(approval_id) if approval_id else self.approvals.get(self.fingerprint(action))
        if bound:
            return RiskDecision(True, True, f"approved: {', '.join(hits)}", approval_id=bound)
        return RiskDecision(
            False,
            True,
            f"requires approval: {', '.join(hits)}",
            approval_id=None,
            blocked=True,
        )
