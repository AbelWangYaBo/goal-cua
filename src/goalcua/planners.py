"""Planner abstractions and strict LLM planner for realtime goal execution.

The LLM planner reuses :class:`goalcua.model_client.ModelClient` and
:class:`goalcua.config.ModelEndpoint`. It never talks to the network by itself;
the injected client is responsible for transport. Model output must be strict
JSON with the shape::

    {"actions": [...], "done": false, "reason": "..."}

Any malformed JSON, unknown field, unknown verb, or oversized action list is
rejected with :class:`PlannerError`.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from .config import ModelEndpoint
from .model_client import ModelClient
from .policy import ActionRiskPolicy  # re-exported for convenience

ALLOWED_VERBS = ("click", "type", "press", "scroll", "open", "select_all", "done")
MAX_PLAN_ACTIONS = 12
MAX_ACTION_TEXT_LENGTH = 2000
MAX_REASON_LENGTH = 500

ALLOWED_PLAN_FIELDS = {"actions", "done", "reason"}
ALLOWED_ACTION_FIELDS: dict[str, set[str]] = {
    "click": {"verb", "x", "y"},
    "type": {"verb", "text"},
    "press": {"verb", "key"},
    "scroll": {"verb", "direction", "amount", "x", "y"},
    "open": {"verb", "target"},
    "select_all": {"verb"},
    "done": {"verb"},
}


class PlannerError(ValueError):
    """Raised when a planner output violates the strict plan schema."""


@runtime_checkable
class Planner(Protocol):
    """A planner turns a goal + observation into an action plan."""

    def plan(
        self,
        goal: str,
        observation: dict[str, Any],
        recent_events: list[dict[str, Any]],
    ) -> dict[str, Any]:  # pragma: no cover - protocol definition
        ...


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _validate_action(action: Any, index: int) -> dict[str, Any]:
    if not isinstance(action, dict):
        raise PlannerError(f"action[{index}] must be a JSON object")
    verb = action.get("verb")
    if not isinstance(verb, str) or verb not in ALLOWED_VERBS:
        raise PlannerError(f"action[{index}] has unknown verb: {verb!r}")
    allowed = ALLOWED_ACTION_FIELDS[verb]
    extra = sorted(set(action) - allowed)
    if extra:
        raise PlannerError(f"action[{index}] ({verb}) has extra fields: {', '.join(extra)}")

    normalized: dict[str, Any] = {"verb": verb}
    if verb == "click":
        if not _is_number(action.get("x")) or not _is_number(action.get("y")):
            raise PlannerError(f"action[{index}] (click) requires numeric x and y")
        normalized["x"] = action["x"]
        normalized["y"] = action["y"]
    elif verb == "type":
        text = action.get("text")
        if not isinstance(text, str) or not text:
            raise PlannerError(f"action[{index}] (type) requires non-empty string text")
        if len(text) > MAX_ACTION_TEXT_LENGTH:
            raise PlannerError(f"action[{index}] (type) text exceeds {MAX_ACTION_TEXT_LENGTH} characters")
        normalized["text"] = text
    elif verb == "press":
        key = action.get("key")
        if not isinstance(key, str) or not key.strip():
            raise PlannerError(f"action[{index}] (press) requires non-empty string key")
        normalized["key"] = key
    elif verb == "scroll":
        if "direction" in action:
            direction = action["direction"]
            if not isinstance(direction, str) or direction not in {"up", "down", "left", "right"}:
                raise PlannerError(f"action[{index}] (scroll) direction must be up/down/left/right")
            normalized["direction"] = direction
        if "amount" in action:
            amount = action["amount"]
            if not _is_number(amount) or amount <= 0:
                raise PlannerError(f"action[{index}] (scroll) amount must be a positive number")
            normalized["amount"] = amount
        for axis in ("x", "y"):
            if axis in action:
                if not _is_number(action[axis]):
                    raise PlannerError(f"action[{index}] (scroll) {axis} must be numeric")
                normalized[axis] = action[axis]
        if not any(k in normalized for k in ("direction", "amount", "x", "y")):
            raise PlannerError(f"action[{index}] (scroll) requires direction, amount or coordinates")
    elif verb == "open":
        target = action.get("target")
        if not isinstance(target, str) or not target.strip():
            raise PlannerError(f"action[{index}] (open) requires non-empty string target")
        normalized["target"] = target
    return normalized


def validate_plan(data: Any, *, max_actions: int = MAX_PLAN_ACTIONS) -> dict[str, Any]:
    """Validate a decoded plan object and return a normalized copy."""
    if not isinstance(data, dict):
        raise PlannerError("plan must be a JSON object")
    extra = sorted(set(data) - ALLOWED_PLAN_FIELDS)
    if extra:
        raise PlannerError(f"plan has extra fields: {', '.join(extra)}")
    if "actions" not in data or not isinstance(data["actions"], list):
        raise PlannerError("plan requires an actions list")
    if "done" not in data or not isinstance(data["done"], bool):
        raise PlannerError("plan requires a boolean done field")
    reason = data.get("reason", "")
    if not isinstance(reason, str):
        raise PlannerError("plan reason must be a string")
    if len(reason) > MAX_REASON_LENGTH:
        raise PlannerError(f"plan reason exceeds {MAX_REASON_LENGTH} characters")
    actions = data["actions"]
    if len(actions) > max_actions:
        raise PlannerError(f"plan has too many actions: {len(actions)} > {max_actions}")
    return {
        "actions": [_validate_action(action, index) for index, action in enumerate(actions)],
        "done": data["done"],
        "reason": reason,
    }


def parse_plan(content: str, *, max_actions: int = MAX_PLAN_ACTIONS) -> dict[str, Any]:
    """Parse strict JSON text from a model response and validate it."""
    if not isinstance(content, str) or not content.strip():
        raise PlannerError("plan content is empty")
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise PlannerError(f"plan is not valid JSON: {exc.msg}") from exc
    return validate_plan(data, max_actions=max_actions)


SYSTEM_PROMPT = """You are GoalCUA's computer-use planner. You see a goal, the latest
observation of the active window (including an optional screenshot) and recent
UI events. Reply with STRICT JSON only, no markdown fences and no commentary.

Schema:
{"actions": [ ... ], "done": false, "reason": "short explanation"}

Allowed verbs and exact fields (no extra fields are allowed):
- {"verb": "click", "x": number, "y": number}
- {"verb": "type", "text": string}
- {"verb": "press", "key": string}
- {"verb": "scroll", "direction": "up"|"down"|"left"|"right", "amount": number}
- {"verb": "open", "target": string}
- {"verb": "select_all"}
- {"verb": "done"}

Rules:
- Coordinates are screen pixels from the latest observation screenshot.
- Use at most %d actions per plan and keep each plan short.
- Set "done": true only when the goal is already satisfied in the latest observation.
- Risky actions (send, submit, delete, payment, permission_change) require human approval.
- Never invent fields; output valid JSON matching the schema exactly.
""" % MAX_PLAN_ACTIONS


def _summarize_event(event: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(event, dict):
        return {}
    summary: dict[str, Any] = {
        "event_type": event.get("event_type"),
        "observation_id": event.get("observation_id"),
        "active_app": event.get("active_app"),
        "window_title": event.get("window_title"),
        "timestamp": event.get("timestamp"),
    }
    changes = event.get("changed_elements")
    if isinstance(changes, list) and changes:
        names: list[str] = []
        for change in changes[:8]:
            if not isinstance(change, dict):
                continue
            after = change.get("after") if isinstance(change.get("after"), dict) else {}
            before = change.get("before") if isinstance(change.get("before"), dict) else {}
            candidate = after.get("name") or before.get("name")
            if candidate:
                names.append(str(candidate)[:80])
        if names:
            summary["changed_element_names"] = names
    return summary


class LLMPlanner:
    """Planner backed by a chat-completions style model endpoint.

    ``client`` defaults to :class:`ModelClient`, but unit tests inject a fake
    object exposing ``chat(endpoint, messages, **kwargs) -> ModelResponse``.
    """

    structured = True
    defer_until_observation = True

    def __init__(
        self,
        client: ModelClient,
        endpoint: ModelEndpoint,
        *,
        max_actions: int = MAX_PLAN_ACTIONS,
        max_recent_events: int = 8,
        max_tokens: int = 1024,
        max_screenshot_bytes: int = 4 * 1024 * 1024,
        include_screenshot: bool = True,
    ):
        if max_actions <= 0:
            raise ValueError("max_actions must be positive")
        self.client = client
        self.endpoint = endpoint
        self.max_actions = min(int(max_actions), MAX_PLAN_ACTIONS)
        self.max_recent_events = max(0, int(max_recent_events))
        self.max_tokens = max_tokens
        self.max_screenshot_bytes = max_screenshot_bytes
        self.include_screenshot = include_screenshot
        self.call_count = 0

    def _screenshot_message(self, observation: dict[str, Any]) -> dict[str, Any] | None:
        if not self.include_screenshot:
            return None
        raw_path = observation.get("screenshot_path")
        if not raw_path:
            return None
        path = Path(str(raw_path))
        try:
            if not path.is_file():
                return None
            payload = path.read_bytes()
        except OSError:
            return None
        if not payload or len(payload) > self.max_screenshot_bytes:
            return None
        encoded = base64.b64encode(payload).decode("ascii")
        return {
            "type": "image_url",
            "image_url": {"url": f"data:image/png;base64,{encoded}"},
        }

    def build_messages(
        self,
        goal: str,
        observation: dict[str, Any] | None,
        recent_events: list[dict[str, Any]] | None,
    ) -> list[dict[str, Any]]:
        observation = observation or {}
        events = list(recent_events or [])
        if self.max_recent_events:
            events = events[-self.max_recent_events :]
        else:
            events = []
        obs_summary = {
            "observation_id": observation.get("observation_id"),
            "active_app": observation.get("active_app"),
            "window_title": observation.get("window_title"),
            "event_type": observation.get("event_type"),
            "timestamp": observation.get("timestamp"),
            "has_screenshot": bool(observation.get("screenshot_path")),
        }
        payload = {
            "goal": goal,
            "observation": obs_summary,
            "recent_events": [_summarize_event(event) for event in events],
        }
        content: list[dict[str, Any]] = [
            {"type": "text", "text": json.dumps(payload, ensure_ascii=False)}
        ]
        image = self._screenshot_message(observation)
        if image is not None:
            content.append(image)
        return [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": content},
        ]

    def plan(
        self,
        goal: str,
        observation: dict[str, Any] | None = None,
        recent_events: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        messages = self.build_messages(goal, observation, recent_events)
        self.call_count += 1
        response = self.client.chat(
            self.endpoint,
            messages,
            max_tokens=self.max_tokens,
            temperature=0,
        )
        content = response.get("content") if isinstance(response, dict) else getattr(response, "content", None)
        if not isinstance(content, str):
            raise PlannerError("model response has no text content")
        return parse_plan(content, max_actions=self.max_actions)
