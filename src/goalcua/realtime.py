"""Realtime Goal execution loop with stream-driven correction and takeover.

Every action emitted by RealtimeGoalController is bound to the latest
observation_id and expected_active_app. Corrections and takeover cancel the
current plan immediately and take effect on the next event cycle. No LLM is
called by this module.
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

from .drivers.windows_stream import iter_events

STATUS_IDLE = "idle"
STATUS_RUNNING = "running"
STATUS_PAUSED = "paused"
STATUS_STOPPED = "stopped"
STATUS_TAKEOVER = "takeover"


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
        planner: Callable[[str, dict[str, Any]], list[dict[str, Any]]],
        executor: Callable[[dict[str, Any]], dict[str, Any]],
        actions_per_event: int = 1,
        on_action: Callable[[dict[str, Any]], None] | None = None,
    ):
        if actions_per_event <= 0:
            raise ValueError("actions_per_event must be positive")
        self.planner = planner
        self.executor = executor
        self.actions_per_event = actions_per_event
        self.on_action = on_action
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

    def _replan(self, instruction: str) -> None:
        observation = self.latest_observation or {}
        self.plan = list(self.planner(instruction, observation) or [])
        self.plan_index = 0

    def submit_goal(self, goal: str) -> dict[str, Any]:
        with self._lock:
            if self.plan[self.plan_index :]:
                self._cancel_plan("new_goal")
            self.goal = goal
            self.generation += 1
            self.status = STATUS_RUNNING
            self.pending_replan = None
            self._replan(goal)
            return self.snapshot()

    def correct(self, instruction: str) -> bool:
        with self._lock:
            if self.status not in (STATUS_RUNNING, STATUS_PAUSED):
                return False
            self._cancel_plan("corrected")
            self.corrections.append(instruction)
            self.generation += 1
            self.goal = instruction
            if self.status == STATUS_RUNNING:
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
                self._replan(self.pending_replan)
                self.pending_replan = None
            return True

    def stop(self) -> bool:
        with self._lock:
            if self.status in (STATUS_STOPPED, STATUS_TAKEOVER, STATUS_IDLE):
                return False
            self._cancel_plan("stopped")
            self.status = STATUS_STOPPED
            self.pending_replan = None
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
            return True

    def consume_event(self, event: dict[str, Any]) -> dict[str, Any] | None:
        """Update observation state and execute at most actions_per_event bound actions."""
        with self._lock:
            self.event_history.append(event)
            observation_id = event.get("observation_id")
            active_app = str(event.get("active_app") or "")
            if observation_id and active_app:
                self.latest_observation = {
                    "observation_id": observation_id,
                    "active_app": active_app,
                    "window_title": str(event.get("window_title") or ""),
                    "screenshot_path": event.get("screenshot_path"),
                    "event_type": event.get("event_type"),
                    "timestamp": event.get("timestamp"),
                    "details": event.get("details") or {},
                }
            if self.status != STATUS_RUNNING or self.plan_index >= len(self.plan):
                return None
            bound_actions: list[dict[str, Any]] = []
            for _ in range(self.actions_per_event):
                if self.plan_index >= len(self.plan):
                    break
                action = dict(self.plan[self.plan_index])
                self.plan_index += 1
                if self.latest_observation is None:
                    entry = self._record(action, None, None, "blocked: no observation", event)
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


def realtime_smoke(
    output_dir: str | Path = "runs/realtime-smoke",
    duration: float = 16.0,
    fps: float = 5.0,
    test_text: str = "GoalCUA-Realtime-Test",
    corrected_text: str = "GoalCUA-Realtime-Corrected",
) -> dict[str, Any]:
    """Deterministic real-machine smoke for correction and takeover (no LLM)."""
    import os

    from .drivers.windows import NativeWindowsBackend

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    backend = NativeWindowsBackend()

    os.startfile("notepad.exe")
    deadline = time.monotonic() + 6.0
    active = backend.active_window()
    while str(active.get("exe", "")).lower() != "notepad.exe" and time.monotonic() < deadline:
        time.sleep(0.2)
        active = backend.active_window()
    if str(active.get("exe", "")).lower() != "notepad.exe":
        raise RuntimeError("Notepad did not become foreground")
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


if __name__ == "__main__":
    raise SystemExit(main())
