from __future__ import annotations

from typing import Any

from .base import Driver, Observation


class MockDriver:
    platform = "mock"

    def capabilities(self) -> list[str]:
        return ["screenshot", "accessibility", "input"]

    def observe(self) -> Observation:
        return Observation(
            elements=[{"id": "button-1", "name": "Continue", "role": "button", "bounds": [10, 10, 100, 40]}],
            focused_element="button-1",
            active_app="FixtureApp",
        )

    def execute(self, command: dict[str, Any]) -> dict[str, Any]:
        if command.get("verb") == "click" and command.get("element_id") == "button-1":
            return {"status": "ok", "observed": True}
        return {"status": "error", "reason": "unsupported mock command"}
