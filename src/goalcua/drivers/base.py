from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Observation:
    observation_id: str | None = None
    screenshot_path: str | None = None
    elements: list[dict[str, Any]] = field(default_factory=list)
    focused_element: str | None = None
    active_app: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class Observer(Protocol):
    def observe(self) -> Observation: ...


class Executor(Protocol):
    def execute(self, command: dict[str, Any]) -> dict[str, Any]: ...


class Driver(Observer, Executor, Protocol):
    def capabilities(self) -> list[str]: ...
