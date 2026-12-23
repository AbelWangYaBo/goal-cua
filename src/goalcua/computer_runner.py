from __future__ import annotations

import json
import base64
import hashlib
import math
from dataclasses import dataclass, field
from pathlib import Path
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import urlparse

from .config import DataClass
from .drivers.base import Driver
from .trace import AuditTrace


@dataclass
class ComputerGoal:
    goal_id: str
    objective: str
    allowed_apps: list[str]
    success_criteria: dict[str, Any]
    max_steps: int = 12
    min_trust: int = 0
    data_class: DataClass = DataClass.PUBLIC
    priority: str = "trust"

    def __post_init__(self) -> None:
        if self.max_steps < 1:
            raise ValueError("max_steps must be >= 1")
        if self.success_criteria.get("type") in {"element_present", "element_visible"} and not str(self.success_criteria.get("name", "")).strip():
            raise ValueError(f"{self.success_criteria.get('type')} requires a non-empty name")
        if self.success_criteria.get("type") == "visual" and not str(self.success_criteria.get("prompt", "")).strip():
            raise ValueError("visual requires a non-empty prompt")
        if self.success_criteria.get("type") not in {"element_present", "element_visible", "visual", "manual"}:
            raise ValueError("unsupported success criteria")
        if self.success_criteria.get("type") == "element_visible":
            ratio = self.success_criteria.get("min_visible_ratio", 0.8)
            if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or not math.isfinite(ratio) or not 0 <= ratio <= 1:
                raise ValueError("min_visible_ratio must be a finite number between 0 and 1")


@dataclass
class ComputerTaskResult:
    status: str
    steps: list[dict[str, Any]] = field(default_factory=list)
    final_observation: dict[str, Any] | None = None
    reason: str = ""
    trace_path: str | None = None


class ComputerPolicy:
    ALLOWED_VERBS = {"click", "type", "press", "scroll", "open", "done"}

    def __init__(self, goal: ComputerGoal):
        self.goal = goal

    @staticmethod
    def _identity(value: str) -> str:
        name = value.replace("\\", "/").rstrip("/").split("/")[-1]
        if name.lower().endswith(".app"):
            name = name[:-4]
        return name.lower()

    def check(self, action: dict[str, Any], active_app: str | None, active_app_path: str | None = None) -> tuple[bool, str]:
        if not isinstance(action, dict):
            return False, "model action must be a JSON object"
        verb = str(action.get("verb", "")).lower()
        if verb not in self.ALLOWED_VERBS:
            return False, f"verb is not allowed: {verb}"
        if not active_app:
            return False, "active application is unknown"
        allowed = {self._identity(app) for app in self.goal.allowed_apps}
        allowed_paths = {app.replace("\\", "/").lower() for app in self.goal.allowed_apps if "/" in app.replace("\\", "/")}
        allowed_hosts = {
            (urlparse(app).hostname if "://" in app else urlparse("//" + app).hostname or app).lower()
            for app in self.goal.allowed_apps
        }
        blank_browser_start = active_app.lower() == "about:blank" and verb == "open"
        if not blank_browser_start:
            if active_app_path:
                active_path = active_app_path.replace("\\", "/").lower()
                if active_path not in allowed_paths:
                    return False, f"application is not allowed: {active_app}"
            elif active_app.lower().startswith(("http://", "https://")):
                if (urlparse(active_app).hostname or "").lower() not in allowed_hosts:
                    return False, f"application is not allowed: {active_app}"
            elif active_app.lower() not in allowed:
                return False, f"application is not allowed: {active_app}"
        if verb == "open":
            target = str(action.get("target", "")).strip()
            if target.lower().startswith(("http://", "https://")):
                if (urlparse(target).hostname or "").lower() not in allowed_hosts:
                    return False, f"open target is not an allowed application: {target}"
                return True, ""
            if target.startswith("/"):
                pure = PurePosixPath(target)
                if pure.parent != PurePosixPath("/Applications") or pure.suffix.lower() != ".app" or ".." in pure.parts:
                    return False, f"open path is not a canonical /Applications app: {target}"
                target_name = pure.stem
            elif "\\" in target or (len(target) > 2 and target[1] == ":"):
                normalized = target.replace("\\", "/")
                pure = PurePosixPath(normalized)
                if ".." in pure.parts or pure.suffix.lower() != ".exe":
                    return False, f"open path is not a canonical Windows executable: {target}"
                allowed_paths = {app.replace("\\", "/").lower() for app in self.goal.allowed_apps if "/" in app.replace("\\", "/")}
                if normalized.lower() not in allowed_paths:
                    return False, f"open path is not explicitly allowed: {target}"
                return True, ""
            else:
                if "/" in target or "://" in target:
                    return False, f"open target must be an application name: {target}"
                target_name = target[:-4] if target.lower().endswith(".app") else target
            if target_name.lower() not in allowed:
                return False, f"open target is not an allowed application: {target}"
        return True, ""


class ComputerTaskRunner:
    def __init__(self, framework: Any, driver: Driver, goal: ComputerGoal, trace_path: str | Path | None = None):
        self.framework = framework
        self.driver = driver
        self.goal = goal
        self.trace_path = Path(trace_path) if trace_path else None
        self.trace = AuditTrace(self.trace_path) if self.trace_path else None
        self.policy = ComputerPolicy(goal)
        self.steps: list[dict[str, Any]] = []

    def _observe(self) -> dict[str, Any]:
        observation = self.driver.observe()
        return {
            "observation_id": observation.observation_id,
            "active_app": observation.active_app,
            "focused_element": observation.focused_element,
            "elements": observation.elements,
            "screenshot_path": observation.screenshot_path,
            "metadata": observation.metadata,
        }

    def _messages(self, observation: dict[str, Any]) -> list[dict[str, Any]]:
        platform = getattr(self.driver, "platform", "unknown")
        capabilities = set(self.driver.capabilities())
        action_hint = (
            "For click include element_id. For type include element_id and text. "
            if "dom" in capabilities
            else "For click include element_id or x/y. For type include text. "
        )
        system = (
            f"You control a {platform} GUI. Return exactly one JSON action. "
            "Allowed verbs: click, type, press, scroll, open, done. "
            + action_hint
            + "Use done only when the goal is complete. Never output prose."
        )
        text = json.dumps({"goal": self.goal.objective, "observation": observation}, ensure_ascii=False)
        screenshot = observation.get("screenshot_path")
        if screenshot and Path(screenshot).is_file():
            image = base64.b64encode(Path(screenshot).read_bytes()).decode("ascii")
            content = [{"type": "text", "text": text}, {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image}"}}]
        else:
            content = text
        return [{"role": "system", "content": system}, {"role": "user", "content": content}]

    def _verify(self, observation: dict[str, Any]) -> str:
        criteria = self.goal.success_criteria
        if criteria.get("type") == "manual":
            return "needs_approval"
        if criteria.get("type") == "visual":
            screenshot = observation.get("screenshot_path")
            if not screenshot or not Path(screenshot).is_file():
                return "failed"
            route = self.framework.route(
                capabilities=["vision"],
                data_class=self.goal.data_class,
                priority=self.goal.priority,
                min_trust=self.goal.min_trust,
            )
            model = getattr(self.framework, "model", None) or self.framework.model_client
            image = base64.b64encode(Path(screenshot).read_bytes()).decode("ascii")
            messages = [
                {"role": "system", "content": "Verify whether the screenshot satisfies the user's success condition. Return JSON with success boolean and reason string."},
                {"role": "user", "content": [
                    {"type": "text", "text": str(criteria.get("prompt", ""))},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image}"}},
                ]},
            ]
            response = model.complete(route.endpoint, messages)
            content = response.content if hasattr(response, "content") else response["content"]
            try:
                verdict = json.loads(content)
            except json.JSONDecodeError:
                return "failed"
            return "succeeded" if isinstance(verdict, dict) and verdict.get("success") is True else "failed"
        if criteria.get("type") == "element_present":
            expected = str(criteria.get("name", "")).lower()
            if any(expected in str(element.get("name", "")).lower() for element in observation.get("elements", [])):
                return "succeeded"
        if criteria.get("type") == "element_visible":
            expected = str(criteria.get("name", "")).lower()
            threshold = float(criteria.get("min_visible_ratio", 0.8))
            for element in observation.get("elements", []):
                if expected in str(element.get("name", "")).lower() and element.get("visible") is True and float(element.get("visible_ratio", 0.0)) >= threshold:
                    return "succeeded"
        return "failed"

    def run(self) -> ComputerTaskResult:
        try:
            return self._run()
        except Exception as exc:
            result = ComputerTaskResult("failed", self.steps, None, str(exc), str(self.trace_path) if self.trace_path else None)
            self._emit_terminal(result)
            return result
        finally:
            if self.trace:
                self.trace.close()

    def _emit_terminal(self, result: ComputerTaskResult) -> None:
        if self.trace:
            self.trace.emit("computer_task.completed", goal_id=self.goal.goal_id, status=result.status, reason=result.reason)

    @staticmethod
    def _digest(value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    def _trace_observation(self, observation: dict[str, Any]) -> dict[str, Any]:
        return {
            "observation_id": observation.get("observation_id"),
            "active_app": observation.get("active_app"),
            "focused_element_sha256": self._digest(str(observation.get("focused_element") or "")),
            "elements": [
                {"id": element.get("id"), "role": element.get("role"), "name_sha256": self._digest(str(element.get("name", "")))}
                for element in observation.get("elements", [])
            ],
        }

    def _trace_action(self, action: dict[str, Any]) -> dict[str, Any]:
        redacted = dict(action)
        if redacted.get("verb") == "type" and "text" in redacted:
            redacted["text_sha256"] = self._digest(str(redacted.pop("text")))
        return redacted

    def _finish(self, status: str, observation: dict[str, Any] | None, reason: str = "") -> ComputerTaskResult:
        result = ComputerTaskResult(status, self.steps, observation, reason, str(self.trace_path) if self.trace_path else None)
        self._emit_terminal(result)
        return result

    def _run(self) -> ComputerTaskResult:
        if self.trace:
            self.trace.emit("computer_task.created", goal_id=self.goal.goal_id, objective_sha256=self._digest(self.goal.objective))
        for _ in range(self.goal.max_steps):
            observation = self._observe()
            if self.trace:
                self.trace.emit("computer_task.observation", goal_id=self.goal.goal_id, observation=self._trace_observation(observation))
            with self.framework.telemetry.span("goalcua.computer.observe", {"goal.id": self.goal.goal_id}):
                pass
            route = self.framework.route(
                capabilities=["vision", "text"],
                data_class=self.goal.data_class,
                priority=self.goal.priority,
                min_trust=self.goal.min_trust,
            )
            model = getattr(self.framework, "model", None) or self.framework.model_client
            response = model.complete(route.endpoint, self._messages(observation))
            content = response.content if hasattr(response, "content") else response["content"]
            try:
                action = json.loads(content)
            except json.JSONDecodeError:
                return self._finish("failed", observation, "model returned invalid JSON")
            if not isinstance(action, dict):
                return self._finish("failed", observation, "model action must be a JSON object")
            if self.trace:
                self.trace.emit("computer_task.action", goal_id=self.goal.goal_id, action=self._trace_action(action))
            allowed, reason = self.policy.check(action, observation.get("active_app"), observation.get("metadata", {}).get("exe_path"))
            if not allowed:
                return self._finish("blocked", observation, reason)
            if action.get("verb") == "done":
                status = self._verify(observation)
                self.steps.append({"action": action, "result": {"status": status}, "observation": observation})
                return self._finish(status, observation, "" if status == "succeeded" else "success criteria not met")
            command = dict(action)
            command["observation_id"] = observation.get("observation_id")
            command["expected_active_app"] = observation.get("active_app")
            command["expected_active_app_path"] = observation.get("metadata", {}).get("exe_path")
            result = self.driver.execute(command)
            self.steps.append({"action": action, "result": result, "observation": observation})
            if self.trace:
                self.trace.emit("computer_task.action_result", goal_id=self.goal.goal_id, action=self._trace_action(action), result=result)
            if result.get("status") != "ok":
                return self._finish("blocked", observation, result.get("reason", "action failed"))
        return self._finish("failed", None, "max steps exceeded")
