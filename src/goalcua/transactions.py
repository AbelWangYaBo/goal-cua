from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class TransactionStep:
    name: str
    action: Callable[[], Any]
    verify: Callable[[], bool]
    compensate: Callable[[], Any] | None = None


@dataclass
class TransactionResult:
    transaction_id: str
    status: str
    completed_steps: list[str] = field(default_factory=list)
    compensated_steps: list[str] = field(default_factory=list)
    reason: str = ""


class SideEffectTransaction:
    def __init__(self, transaction_id: str):
        self.transaction_id = transaction_id
        self.steps: list[TransactionStep] = []

    def add_step(
        self,
        name: str,
        action: Callable[[], Any],
        verify: Callable[[], bool],
        compensate: Callable[[], Any] | None = None,
    ) -> None:
        self.steps.append(TransactionStep(name, action, verify, compensate))

    def run(self) -> TransactionResult:
        completed: list[TransactionStep] = []
        for step in self.steps:
            action_started = False
            try:
                action_started = True
                step.action()
                completed.append(step)
                verified = step.verify()
            except Exception as exc:
                verified = False
                reason = f"{step.name}: {exc}"
            else:
                reason = f"verification failed for {step.name}"
            if not verified:
                candidates = list(completed)
                if action_started and step not in candidates:
                    candidates.append(step)
                if not candidates:
                    return TransactionResult(self.transaction_id, "failed", [], [], reason)
                compensated: list[str] = []
                compensation_errors: list[str] = []
                incomplete = False
                for previous in reversed(candidates):
                    if previous.compensate:
                        try:
                            previous.compensate()
                            compensated.append(previous.name)
                        except Exception as exc:
                            compensation_errors.append(f"{previous.name}: {exc}")
                    else:
                        incomplete = True
                status = "compensation_failed" if compensation_errors else ("compensation_incomplete" if incomplete else "compensated")
                return TransactionResult(
                    self.transaction_id,
                    status,
                    [item.name for item in completed],
                    compensated,
                    reason + ("; " + "; ".join(compensation_errors) if compensation_errors else ""),
                )
        return TransactionResult(self.transaction_id, "committed", [item.name for item in completed])
