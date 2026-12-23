"""Realtime Goal execution loop with stream-driven correction and takeover.

Every action emitted by RealtimeGoalController is bound to the latest
observation_id and expected_active_app. Corrections and takeover cancel the
current plan immediately and take effect on the next event cycle. The
deterministic smoke path calls no model; the LLM smoke path uses
:class:`goalcua.planners.LLMPlanner` with deterministic verification and an
action risk policy.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator
from urllib.parse import urlparse

from .config import DataClass, ModelEndpoint
from .drivers.windows_stream import iter_events
from .policy import ActionRiskPolicy
from .verifier import verify_text_in_uia

STATUS_IDLE = "idle"
STATUS_RUNNING = "running"
STATUS_PAUSED = "paused"
STATUS_STOPPED = "stopped"
STATUS_TAKEOVER = "takeover"
STATUS_VERIFYING = "verifying"
STATUS_REPLANNING = "replanning"
STATUS_SUCCEEDED = "succeeded"
STATUS_FAILED = "failed"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def extract_target_text(instruction: str) -> str:
    match = re.search(r"GoalCUA-[A-Za-z0-9_-]+", instruction)
    if match:
        return match.group(0)
    tokens = (instruction or "").strip().split()
    return tokens[-1] if tokens else ""


def deterministic_planner(
    click_point: tuple[float, float] | None = None,
    chunk_size: int = 4,
) -> Callable[[str, dict[str, Any]], list[dict[str, Any]]]:
    """Deterministic, model-free planner used by the realtime smoke CLI."""
    def plan(instruction: str, observation: dict[str, Any]) -> list[dict[str, Any]]:
        text = extract_target_text(instruction)
        clear = any(token in instruction for token in ("改为", "更正", "改成", "correct", "replace"))
        actions: list[dict[str, Any]] = []
        if click_point is not None:
            actions.append({"verb": "click", "x": click_point[0], "y": click_point[1]})
        if clear:
            actions.append({"verb": "select_all"})
        for index in range(0, len(text), chunk_size):
            actions.append({"verb": "type", "text": text[index : index + chunk_size], "goal_text": text})
        return actions

    return plan


class RealtimeGoalController:
    def __init__(
        self,
        planner: Callable[..., Any],
        executor: Callable[[dict[str, Any]], dict[str, Any]],
        actions_per_event: int = 1,
        on_action: Callable[[dict[str, Any]], None] | None = None,
        verifier: Callable[[str, dict[str, Any], list[dict[str, Any]]], Any] | None = None,
        risk_policy: ActionRiskPolicy | None = None,
        max_verify_replans: int = 0,
        max_plans: int = 50,
        max_empty_plans: int = 3,
    ):
        if actions_per_event <= 0:
            raise ValueError("actions_per_event must be positive")
        if max_verify_replans < 0:
            raise ValueError("max_verify_replans must be non-negative")
        if max_plans <= 0:
            raise ValueError("max_plans must be positive")
        if max_empty_plans <= 0:
            raise ValueError("max_empty_plans must be positive")
        self.planner = planner
        self.executor = executor
        self.actions_per_event = actions_per_event
        self.on_action = on_action
        self.verifier = verifier
        self.risk_policy = risk_policy
        self.max_verify_replans = max_verify_replans
        self.max_plans = max_plans
        self.max_empty_plans = max_empty_plans
        self._lock = threading.RLock()
        self.status = STATUS_IDLE
        self.goal = ""
        self.generation = 0
        self.plan: list[dict[str, Any]] = []
        self.plan_index = 0
        self.latest_observation: dict[str, Any] | None = None
        self.event_history: list[dict[str, Any]] = []
        self.action_log: list[dict[str, Any]] = []
        self.cancelled_plans: list[dict[str, Any]] = []
        self.corrections: list[str] = []
        self.pending_replan: str | None = None
        self._structured = bool(getattr(planner, "structured", False))
        self._defer_planning = bool(getattr(planner, "defer_until_observation", False))
        self._needs_plan = False
        self.pending_done = False
        self.plan_reason = ""
        self.plan_count = 0
        self._empty_plans = 0
        self.verified = False
        self.verification: dict[str, Any] | None = None
        self.verifications: list[dict[str, Any]] = []
        self.verification_failures = 0
        self.last_error = ""

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "status": self.status,
                "goal": self.goal,
                "generation": self.generation,
                "plan_length": len(self.plan),
                "plan_index": self.plan_index,
                "latest_observation": self.latest_observation,
                "event_count": len(self.event_history),
                "action_count": len(self.action_log),
                "cancelled_plans": len(self.cancelled_plans),
                "corrections": list(self.corrections),
                "plan_count": self.plan_count,
                "verified": self.verified,
                "verification": self.verification,
                "last_error": self.last_error,
            }

    def _cancel_plan(self, reason: str) -> None:
        remaining = self.plan[self.plan_index :]
        if remaining:
            self.cancelled_plans.append({
                "reason": reason,
                "generation": self.generation,
                "cancelled_actions": remaining,
                "timestamp": utc_now(),
            })
        self.plan = []
        self.plan_index = 0
        self.pending_done = False

    def _call_planner(
        self,
        instruction: str,
        observation: dict[str, Any] | None = None,
        recent: list[dict[str, Any]] | None = None,
    ) -> Any:
        if observation is None:
            observation = dict(self.latest_observation or {})
        else:
            observation = dict(observation)
        if recent is None:
            recent = list(self.event_history[-8:])
        else:
            recent = list(recent)
        plan_method = getattr(self.planner, "plan", None)
        if callable(plan_method):
            return plan_method(instruction, observation, recent)
        return self.planner(instruction, observation)

    def _apply_plan(self, result: Any) -> None:
        if isinstance(result, dict):
            actions = result.get("actions")
            if not isinstance(actions, list):
                raise ValueError("planner plan must contain an actions list")
            self.plan = [dict(action) for action in actions]
            self.pending_done = bool(result.get("done", False))
            self.plan_reason = str(result.get("reason") or "")
            self._structured = True
        else:
            self.plan = list(result or [])
            self.pending_done = False
            self.plan_reason = ""
            if not self._defer_planning:
                self._structured = False
        self.plan_index = 0

    def _replan(self, instruction: str) -> None:
        result = self._call_planner(instruction)
        self._apply_plan(result)
        self._needs_plan = False

    def _plan_now(self) -> bool:
        """Fetch a structured plan for the current goal; returns False on failure."""
        with self._lock:
            if self.status not in (STATUS_RUNNING, STATUS_REPLANNING):
                return False
            if self.plan_count >= self.max_plans:
                self.status = STATUS_FAILED
                self.last_error = f"planner call budget exceeded ({self.max_plans})"
                self._needs_plan = False
                return False
            goal = self.goal
            generation = self.generation
            observation = dict(self.latest_observation or {})
            recent = list(self.event_history[-8:])
        try:
            result = self._call_planner(goal, observation, recent)
        except Exception as exc:
            with self._lock:
                if generation != self.generation or self.status not in (STATUS_RUNNING, STATUS_REPLANNING):
                    return False
                self.plan_count += 1
                self.status = STATUS_FAILED
                self.last_error = f"planner error: {type(exc).__name__}: {exc}"
                self._needs_plan = False
                return False
        with self._lock:
            if generation != self.generation or self.status not in (STATUS_RUNNING, STATUS_REPLANNING):
                return False
            self.plan_count += 1
            try:
                self._apply_plan(result)
            except Exception as exc:
                self.status = STATUS_FAILED
                self.last_error = f"planner error: {type(exc).__name__}: {exc}"
                self._needs_plan = False
                return False
            self._needs_plan = False
            if self.status == STATUS_REPLANNING:
                self.status = STATUS_RUNNING
            return True

    def submit_goal(self, goal: str) -> dict[str, Any]:
        with self._lock:
            if self.plan[self.plan_index:]:
                self._cancel_plan("new_goal")
            self.goal = goal
            self.generation += 1
            self.status = STATUS_RUNNING
            self.pending_replan = None
            self.plan = []
            self.plan_index = 0
            self.pending_done = False
            self.plan_reason = ""
            self.plan_count = 0
            self._empty_plans = 0
            self.verified = False
            self.verification = None
            self.verification_failures = 0
            self.last_error = ""
            if self._defer_planning:
                self._structured = True
                self._needs_plan = True
            else:
                self._replan(goal)
            return self.snapshot()

    def correct(self, instruction: str) -> bool:
        with self._lock:
            if self.status not in (STATUS_RUNNING, STATUS_PAUSED, STATUS_REPLANNING):
                return False
            self._cancel_plan("corrected")
            self.corrections.append(instruction)
            self.generation += 1
            self.goal = instruction
            self.verified = False
            self.verification = None
            if self.status in (STATUS_RUNNING, STATUS_REPLANNING):
                self.status = STATUS_RUNNING
                if self._defer_planning:
                    self.plan = []
                    self.plan_index = 0
                    self._needs_plan = True
                else:
                    self._replan(instruction)
            else:
                self.plan = []
                self.plan_index = 0
                self.pending_replan = instruction
            return True

    def pause(self) -> bool:
        with self._lock:
            if self.status != STATUS_RUNNING:
                return False
            self.status = STATUS_PAUSED
            return True

    def resume(self) -> bool:
        with self._lock:
            if self.status != STATUS_PAUSED:
                return False
            self.status = STATUS_RUNNING
            if self.pending_replan is not None:
                instruction = self.pending_replan
                self.pending_replan = None
                if self._defer_planning:
                    self.plan = []
                    self.plan_index = 0
                    self._needs_plan = True
                else:
                    self._replan(instruction)
            return True

    def stop(self) -> bool:
        with self._lock:
            if self.status in (STATUS_STOPPED, STATUS_TAKEOVER, STATUS_IDLE):
                return False
            self._cancel_plan("stopped")
            self.status = STATUS_STOPPED
            self.pending_replan = None
            self._needs_plan = False
            return True

    def takeover(self) -> bool:
        with self._lock:
            if self.status in (STATUS_STOPPED, STATUS_TAKEOVER, STATUS_IDLE):
                return False
            self._cancel_plan("takeover")
            self.status = STATUS_TAKEOVER
            self.plan = []
            self.plan_index = 0
            self.pending_replan = None
            self._needs_plan = False
            return True

    def _verify_current(self, event: dict[str, Any]) -> None:
        with self._lock:
            if self.status not in (STATUS_RUNNING, STATUS_REPLANNING):
                return
            self._needs_plan = False
            self.status = STATUS_VERIFYING
            generation = self.generation
            goal = self.goal
            observation = dict(self.latest_observation or {})
            events = list(self.event_history)
        if self.verifier is None:
            passed = False
            detail: dict[str, Any] = {"passed": False, "status": "failed", "reason": "verifier not configured"}
        else:
            try:
                raw = self.verifier(goal, observation, events)
            except Exception as exc:
                raw = {"passed": False, "status": "failed", "reason": f"verifier error: {type(exc).__name__}: {exc}"}
        with self._lock:
            if generation != self.generation or self.status != STATUS_VERIFYING:
                return
            if isinstance(raw, bool):
                passed = raw
                detail = {"passed": raw, "status": "passed" if raw else "failed", "reason": ""}
            elif isinstance(raw, dict):
                if "passed" in raw:
                    passed = bool(raw.get("passed"))
                else:
                    passed = str(raw.get("status", "")).lower() in {"passed", "succeeded", "ok"}
                detail = dict(raw)
                detail.setdefault("passed", passed)
                detail.setdefault("status", "passed" if passed else "failed")
            else:
                passed = False
                detail = {"passed": False, "status": "failed", "reason": f"unsupported verifier result: {type(raw).__name__}"}
            record = {
                "goal": goal,
                "attempt": self.verification_failures + 1,
                "passed": passed,
                "detail": detail,
                "trigger_observation_id": observation.get("observation_id") or event.get("observation_id"),
                "timestamp": utc_now(),
            }
            self.verification = record
            self.verifications.append(record)
            if passed:
                self.verified = True
                self.status = STATUS_SUCCEEDED
                self.plan = []
                self.plan_index = 0
                self.pending_done = False
                return
            self.verification_failures += 1
            if self.verification_failures <= self.max_verify_replans:
                self.status = STATUS_REPLANNING
                self.generation += 1
                self.plan = []
                self.plan_index = 0
                self.pending_done = False
                self._needs_plan = True
            else:
                self.status = STATUS_FAILED
                self.last_error = str(detail.get("reason") or "verification failed")

    def consume_event(self, event: dict[str, Any]) -> dict[str, Any] | None:
        """Update observation state and execute at most actions_per_event bound actions."""
        with self._lock:
            self.event_history.append(event)
            observation_id = event.get("observation_id")
            active_app = str(event.get("active_app") or "")
            if observation_id and active_app:
                previous_screenshot = (self.latest_observation or {}).get("screenshot_path")
                self.latest_observation = {
                    "observation_id": observation_id,
                    "active_app": active_app,
                    "window_title": str(event.get("window_title") or ""),
                    "screenshot_path": event.get("screenshot_path") or previous_screenshot,
                    "event_type": event.get("event_type"),
                    "timestamp": event.get("timestamp"),
                    "details": event.get("details") or {},
                }
        while True:
            with self._lock:
                if self.status not in (STATUS_RUNNING, STATUS_REPLANNING):
                    return None
                needs_plan = self._structured and self._needs_plan
                verify = False
                if not needs_plan:
                    if self._structured and self.plan_index >= len(self.plan):
                        if self.pending_done:
                            verify = True
                        else:
                            self._empty_plans += 1
                            if self._empty_plans >= self.max_empty_plans:
                                self.status = STATUS_FAILED
                                self.last_error = "planner returned no actions repeatedly"
                                self._needs_plan = False
                                return None
                            self._needs_plan = True
                            return None
            if needs_plan:
                if not self._plan_now():
                    return None
                continue
            if verify:
                self._verify_current(event)
                return None
            break

        with self._lock:
            if self.status != STATUS_RUNNING:
                return None
            if self._structured:
                self._empty_plans = 0
            if self.plan_index >= len(self.plan):
                return None
            bound_actions: list[dict[str, Any]] = []
            for _ in range(self.actions_per_event):
                if self.plan_index >= len(self.plan):
                    break
                action = dict(self.plan[self.plan_index])
                self.plan_index += 1
                if self.latest_observation is None:
                    self._record(action, None, None, "blocked: no observation", event)
                    continue
                bound_actions.append(dict(
                    action,
                    observation_id=self.latest_observation["observation_id"],
                    expected_active_app=self.latest_observation["active_app"],
                    _generation=self.generation,
                ))

        last_entry: dict[str, Any] | None = None
        for bound in bound_actions:
            with self._lock:
                if self.status != STATUS_RUNNING or bound.get("_generation") != self.generation:
                    last_entry = self._record(
                        bound, None, bound["observation_id"], "cancelled", event,
                        "generation changed before execution",
                    )
                    continue
            if self.risk_policy is not None:
                decision = self.risk_policy.check(bound)
                if not decision.allowed:
                    with self._lock:
                        entry = self._record(
                            bound,
                            {"blocked": True, "requires_approval": decision.requires_approval},
                            bound["observation_id"],
                            "blocked",
                            event,
                            decision.reason,
                        )
                    last_entry = entry
                    if self.on_action is not None:
                        self.on_action(entry)
                    continue
                if decision.approval_id:
                    bound["approval_id"] = decision.approval_id
            try:
                result = self.executor(bound) or {}
                status = str(result.get("status", "ok"))
                detail = str(result.get("reason", ""))
            except Exception as exc:
                result = {"status": "error", "reason": str(exc)}
                status, detail = "error", str(exc)
            with self._lock:
                entry = self._record(bound, result, bound["observation_id"], status, event, detail)
            last_entry = entry
            if self.on_action is not None:
                self.on_action(entry)

        with self._lock:
            if (
                self._structured
                and self.status == STATUS_RUNNING
                and self.plan_index >= len(self.plan)
                and not self.pending_done
            ):
                self._needs_plan = True
        return last_entry

    def _record(
        self,
        action: dict[str, Any],
        result: dict[str, Any] | None,
        observation_id: str | None,
        status: str,
        event: dict[str, Any],
        detail: str = "",
    ) -> dict[str, Any]:
        entry = {
            "timestamp": utc_now(),
            "generation": self.generation,
            "status": status,
            "action": action,
            "observation_id": observation_id,
            "expected_active_app": action.get("expected_active_app"),
            "trigger_event_type": event.get("event_type"),
            "result": result or {},
            "detail": detail,
        }
        self.action_log.append(entry)
        return entry

    def run(self, events: Iterable[dict[str, Any]]) -> dict[str, Any]:
        for event in events:
            self.consume_event(event)
        return self.result()

    def result(self) -> dict[str, Any]:
        with self._lock:
            return {
                "status": self.status,
                "goal": self.goal,
                "generation": self.generation,
                "event_count": len(self.event_history),
                "action_count": len(self.action_log),
                "cancelled_plans": self.cancelled_plans,
                "corrections": self.corrections,
                "action_log": self.action_log,
                "latest_observation": self.latest_observation,
                "plan_count": self.plan_count,
                "pending_done": self.pending_done,
                "planner_reason": self.plan_reason,
                "verified": self.verified,
                "verification": self.verification,
                "verifications": self.verifications,
                "last_error": self.last_error,
            }


def _select_all() -> None:
    """Send Ctrl+A via SendInput (Windows only)."""
    import ctypes

    class _KeyBdInput(ctypes.Structure):
        _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort), ("dwFlags", ctypes.c_uint),
                    ("time", ctypes.c_uint), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

    class _MouseInput(ctypes.Structure):
        _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", ctypes.c_uint),
                    ("dwFlags", ctypes.c_uint), ("time", ctypes.c_uint), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

    class _Union(ctypes.Union):
        _fields_ = [("ki", _KeyBdInput), ("mi", _MouseInput)]

    class _Input(ctypes.Structure):
        _fields_ = [("type", ctypes.c_uint), ("union", _Union)]

    ctrl_down = _Input(type=1, union=_Union(ki=_KeyBdInput(0x11, 0, 0, 0, None)))
    a_down = _Input(type=1, union=_Union(ki=_KeyBdInput(0x41, 0, 0, 0, None)))
    a_up = _Input(type=1, union=_Union(ki=_KeyBdInput(0x41, 0, 0x0002, 0, None)))
    ctrl_up = _Input(type=1, union=_Union(ki=_KeyBdInput(0x11, 0, 0x0002, 0, None)))
    array = (_Input * 4)(ctrl_down, a_down, a_up, ctrl_up)
    if ctypes.windll.user32.SendInput(4, array, ctypes.sizeof(_Input)) != 4:
        raise RuntimeError("SendInput Ctrl+A failed")


def _ensure_notepad_foreground(backend: Any, timeout: float = 6.0) -> dict[str, Any]:
    import os

    os.startfile("notepad.exe")
    deadline = time.monotonic() + timeout
    active = backend.active_window()
    while str(active.get("exe", "")).lower() != "notepad.exe" and time.monotonic() < deadline:
        time.sleep(0.2)
        active = backend.active_window()
    if str(active.get("exe", "")).lower() != "notepad.exe":
        raise RuntimeError("Notepad did not become foreground")
    return active


def realtime_smoke(
    output_dir: str | Path = "runs/realtime-smoke",
    duration: float = 16.0,
    fps: float = 5.0,
    test_text: str = "GoalCUA-Realtime-Test",
    corrected_text: str = "GoalCUA-Realtime-Corrected",
) -> dict[str, Any]:
    """Deterministic real-machine smoke for correction and takeover (no LLM)."""
    from .drivers.windows import NativeWindowsBackend

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    backend = NativeWindowsBackend()
    active = _ensure_notepad_foreground(backend)
    left, top, right, bottom = active["bounds"]
    click_point = ((left + right) / 2, (top + bottom) / 2)

    def executor(action: dict[str, Any]) -> dict[str, Any]:
        verb = action.get("verb")
        if verb == "select_all":
            _select_all()
            return {"status": "ok"}
        if verb in ("click", "type", "press", "scroll"):
            return backend.send_command(action)
        return {"status": "error", "reason": f"unsupported verb: {verb}"}

    state = {"corrected": False, "takeover": False, "first_old_actions": 0, "first_new_actions": 0, "takeover_action_count": None}

    def on_action(entry: dict[str, Any]) -> None:
        text = str((entry.get("action") or {}).get("goal_text") or "")
        if not state["corrected"] and text == test_text and entry["status"] == "ok":
            state["first_old_actions"] += 1
            if state["first_old_actions"] >= 2:
                state["corrected"] = True
                controller.correct("改为 " + corrected_text)
            return
        if state["corrected"] and not state["takeover"] and text == corrected_text and entry["status"] == "ok":
            state["first_new_actions"] += 1
            if state["first_new_actions"] >= (len(corrected_text) + 3) // 4:
                state["takeover"] = True
                state["takeover_action_count"] = len(controller.action_log)
                controller.takeover()

    controller = RealtimeGoalController(
        planner=deterministic_planner(click_point=click_point, chunk_size=4),
        executor=executor,
        on_action=on_action,
    )
    controller.submit_goal("输入 " + test_text)

    events_path = out / "events.jsonl"
    events: list[dict[str, Any]] = []
    with events_path.open("w", encoding="utf-8") as handle:
        for event in iter_events(out, duration=duration, fps=fps, region="window"):
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
            handle.flush()
            events.append(event)
            controller.consume_event(event)

    final = controller.result()
    final_cancelled_text = [a.get("goal_text") for c in final["cancelled_plans"] for a in c["cancelled_actions"]]
    last_screenshot = next(
        (event["screenshot_path"] for event in reversed(events) if event.get("screenshot_path")),
        None,
    )
    uia_texts = [
        str(change.get("after", {}).get("name", ""))
        for event in events if event.get("event_type") == "uia_elements_changed"
        for change in event.get("changed_elements", []) if change.get("change") == "added"
    ]
    summary = {
        "status": "ok",
        "duration_seconds": duration,
        "fps": fps,
        "events_path": str(events_path),
        "event_count": len(events),
        "event_types": {kind: sum(1 for e in events if e["event_type"] == kind) for kind in sorted({e["event_type"] for e in events})},
        "controller_status": final["status"],
        "generation": final["generation"],
        "corrections": final["corrections"],
        "action_count": final["action_count"],
        "cancelled_plan_count": len(final["cancelled_plans"]),
        "cancelled_goal_texts": sorted({t for t in final_cancelled_text if t}),
        "old_plan_stopped": test_text in final_cancelled_text and all(
            str(entry["action"].get("goal_text")) != test_text
            for entry in final["action_log"] if entry["generation"] > 1
        ),
        "corrected_text_seen_in_uia": any(corrected_text in name for name in uia_texts),
        "actions_after_takeover": (
            len(final["action_log"]) - state["takeover_action_count"]
            if state["takeover_action_count"] is not None else -1
        ),
        "all_actions_observation_bound": all(
            entry["observation_id"] and entry["expected_active_app"]
            for entry in final["action_log"]
        ),
        "final_screenshot": last_screenshot,
    }
    (out / "result.json").write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def llm_config_blocker(
    base_url: str | None,
    model: str | None,
    api_key_env: str | None,
) -> str | None:
    """Return a human-readable blocker when the LLM smoke cannot run.

    Never guesses endpoints or searches for credentials: only the explicitly
    provided CLI arguments and the named environment variable are checked.
    """
    import os

    missing = []
    if not str(base_url or "").strip():
        missing.append("--base-url")
    if not str(model or "").strip():
        missing.append("--model")
    if not str(api_key_env or "").strip():
        missing.append("--api-key-env")
    if missing:
        return "missing required arguments: " + ", ".join(missing)
    if not os.environ.get(str(api_key_env)):
        return f"missing API key environment variable: {api_key_env}"
    parsed = urlparse(str(base_url))
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return f"invalid base URL: {base_url}"
    if parsed.scheme != "https" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        return "remote model endpoints require HTTPS"
    return None


def realtime_llm_smoke(
    output_dir: str | Path = "runs/realtime-llm-smoke",
    *,
    base_url: str,
    model: str,
    api_key_env: str,
    goal: str,
    expected_text: str,
    duration: float = 20.0,
    fps: float = 2.0,
    actions_per_event: int = 1,
    max_plans: int = 12,
    max_verify_replans: int = 1,
    request_timeout: float = 60.0,
) -> dict[str, Any]:
    """Real-LLM Notepad smoke with deterministic verification and risk policy."""
    from .drivers.windows import NativeWindowsBackend
    from .model_client import ModelClient
    from .planners import LLMPlanner

    blocker = llm_config_blocker(base_url, model, api_key_env)
    if blocker:
        raise ValueError(blocker)

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    endpoint = ModelEndpoint(
        id="realtime-llm-smoke",
        base_url=base_url,
        model=model,
        api_key_env=api_key_env,
        trust_level=0,
        max_data_class=DataClass.PUBLIC,
    )
    planner = LLMPlanner(ModelClient(timeout=request_timeout), endpoint)
    backend = NativeWindowsBackend()
    active = _ensure_notepad_foreground(backend)
    left, top, right, bottom = active["bounds"]
    click_point = ((left + right) / 2, (top + bottom) / 2)

    def executor(action: dict[str, Any]) -> dict[str, Any]:
        verb = action.get("verb")
        if verb == "select_all":
            _select_all()
            return {"status": "ok"}
        if verb in ("click", "type", "press", "scroll"):
            return backend.send_command(action)
        if verb == "open":
            target = str(action.get("target") or "").strip().lower()
            if target in {"notepad", "notepad.exe"}:
                return {"status": "ok"}
            return {"status": "blocked", "reason": f"open target not allowed: {target}"}
        if verb == "done":
            return {"status": "ok"}
        return {"status": "error", "reason": f"unsupported verb: {verb}"}

    def verifier(goal: str, observation: dict[str, Any], events: list[dict[str, Any]]) -> dict[str, Any]:
        evidence: list[dict[str, Any]] = list(events)
        if observation:
            evidence.append(observation)
        return verify_text_in_uia(expected_text, evidence)

    risk_policy = ActionRiskPolicy()
    controller = RealtimeGoalController(
        planner=planner,
        executor=executor,
        actions_per_event=actions_per_event,
        verifier=verifier,
        risk_policy=risk_policy,
        max_verify_replans=max_verify_replans,
        max_plans=max_plans,
    )
    controller.submit_goal(goal)

    events_path = out / "events.jsonl"
    events: list[dict[str, Any]] = []
    with events_path.open("w", encoding="utf-8") as handle:
        for event in iter_events(out, duration=duration, fps=fps, region="window"):
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
            handle.flush()
            events.append(event)
            controller.consume_event(event)
            if controller.status in (STATUS_SUCCEEDED, STATUS_FAILED, STATUS_STOPPED, STATUS_TAKEOVER):
                break

    final = controller.result()
    succeeded = final["status"] == STATUS_SUCCEEDED and bool(final.get("verified"))
    last_screenshot = next(
        (event["screenshot_path"] for event in reversed(events) if event.get("screenshot_path")),
        None,
    )
    if succeeded:
        reason = "verified"
    elif final.get("last_error"):
        reason = str(final["last_error"])
    elif final["status"] == STATUS_RUNNING:
        reason = f"timed out after {duration}s before verification"
    else:
        reason = f"controller ended with status {final['status']}"
    summary = {
        "status": "ok" if succeeded else "failed",
        "reason": reason,
        "goal": goal,
        "expected_text": expected_text,
        "model": model,
        "base_url": base_url,
        "llm_called": planner.call_count > 0,
        "verified": bool(final.get("verified")),
        "controller_status": final["status"],
        "plan_count": final.get("plan_count"),
        "action_count": final.get("action_count"),
        "event_count": len(events),
        "verification": final.get("verification"),
        "events_path": str(events_path),
        "result_path": str(out / "result.json"),
        "final_screenshot": last_screenshot,
    }
    (out / "result.json").write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Realtime Goal execution smoke (deterministic, no LLM)")
    parser.add_argument("--duration", type=float, default=16.0)
    parser.add_argument("--fps", type=float, default=5.0)
    parser.add_argument("--output", default="runs/realtime-smoke")
    parser.add_argument("--text", default="GoalCUA-Realtime-Test")
    parser.add_argument("--corrected", default="GoalCUA-Realtime-Corrected")
    args = parser.parse_args(argv)
    if sys.platform != "win32":
        parser.error("goalcua-realtime-smoke requires Windows")
    summary = realtime_smoke(
        output_dir=args.output, duration=args.duration, fps=args.fps,
        test_text=args.text, corrected_text=args.corrected,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def main_llm(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Realtime LLM planner smoke with deterministic verification")
    parser.add_argument("--base-url", default="")
    parser.add_argument("--model", default="")
    parser.add_argument("--api-key-env", default="")
    parser.add_argument("--goal", default="在记事本输入 GoalCUA-LLM-Test")
    parser.add_argument("--expected-text", default="GoalCUA-LLM-Test")
    parser.add_argument("--output", default="runs/realtime-llm-smoke")
    parser.add_argument("--duration", type=float, default=20.0)
    parser.add_argument("--fps", type=float, default=2.0)
    parser.add_argument("--actions-per-event", type=int, default=1)
    parser.add_argument("--max-plans", type=int, default=12)
    args = parser.parse_args(argv)

    blocker = llm_config_blocker(args.base_url, args.model, args.api_key_env)
    if blocker is None and sys.platform != "win32":
        blocker = "goalcua-realtime-llm-smoke requires Windows"
    if blocker is not None:
        out = Path(args.output)
        out.mkdir(parents=True, exist_ok=True)
        summary = {
            "status": "blocked",
            "reason": blocker,
            "goal": args.goal,
            "expected_text": args.expected_text,
            "model": args.model,
            "base_url": args.base_url,
            "api_key_env": args.api_key_env,
            "llm_called": False,
        }
        (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 2

    summary = realtime_llm_smoke(
        output_dir=args.output,
        base_url=args.base_url,
        model=args.model,
        api_key_env=args.api_key_env,
        goal=args.goal,
        expected_text=args.expected_text,
        duration=args.duration,
        fps=args.fps,
        actions_per_event=args.actions_per_event,
        max_plans=args.max_plans,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
