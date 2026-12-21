from __future__ import annotations

from .models import SideEffect


class SideEffectLedger:
    def __init__(self, max_effects: int):
        self.max_effects = max_effects
        self.effects: list[SideEffect] = []

    def record(self, effect: SideEffect) -> None:
        if len(self.effects) >= self.max_effects:
            raise ValueError("side-effect budget exceeded")
        self.effects.append(effect)

