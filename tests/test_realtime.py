from __future__ import annotations

import json

from goalcua.drivers.windows_stream import iter_events, run_stream
from goalcua.realtime import (
    STATUS_PAUSED,
    STATUS_RUNNING,
    STATUS_STOPPED,
    STATUS_TAKEOVER,
    RealtimeGoalController,
    deterministic_planner,
)


def _event(observation_id: str, active_app: str = "Notepad.exe", event_type: str = "screenshot_changed"):
    return {
        "timestamp": "2026-12-23T00:00:00+00:00",
        "event_type": event_type,
        "observation_id": observation_id,
        "active_app": active_app,
        "window_title": "*Untitled - Notepad",
        "changed_elements": [],
        "screenshot_path": None,
    }


def _make_controller(executor=None, actions_per_event=1, on_action=None):
    executed: list[dict] = []

    def default_executor(action):
        executed.append(action)
        return {"status": "ok"}

    controller = RealtimeGoalController(
        planner=deterministic_planner(chunk_size=4),
        executor=executor or default_executor,
        actions_per_event=actions_per_event,
        on_action=on_action,
    )
    return controller, executed


def test_correction_cancels_old_plan_and_applies_next_cycle():
    controller, executed = _make_controller()
    controller.submit_goal("输入 GoalCUA-Realtime-Test")
    old_plan = list(controller.plan)
    assert any(item.get("goal_text") == "GoalCUA-Realtime-Test" for item in old_plan)

    controller.consume_event(_event("obs-1"))
    assert len(executed) == 1
    assert executed[0]["observation_id"] == "obs-1"

    assert controller.correct("改为 GoalCUA-Realtime-Corrected")
    assert controller.status == STATUS_RUNNING
    assert len(controller.cancelled_plans) == 1
    cancelled_texts = [item.get("goal_text") for item in controller.cancelled_plans[0]["cancelled_actions"]]
    assert "GoalCUA-Realtime-Test" in cancelled_texts
    assert len(executed) == 1

    controller.consume_event(_event("obs-2"))
    controller.consume_event(_event("obs-3"))
    assert len(executed) == 3
    assert executed[1]["observation_id"] == "obs-2"
    assert executed[2]["observation_id"] == "obs-3"
    assert executed[2].get("goal_text") == "GoalCUA-Realtime-Corrected"
    assert all(item["observation_id"] and item["expected_active_app"] for item in controller.action_log)


def test_pause_and_resume():
    controller, executed = _make_controller()
    controller.submit_goal("输入 GoalCUA-Realtime-Test")
    controller.consume_event(_event("obs-1"))
    assert len(executed) == 1

    assert controller.pause()
    assert controller.status == STATUS_PAUSED
    controller.consume_event(_event("obs-2"))
    assert len(executed) == 1

    assert controller.resume()
    assert controller.status == STATUS_RUNNING
    controller.consume_event(_event("obs-3"))
    assert len(executed) == 2
    assert executed[1]["observation_id"] == "obs-3"


def test_stop_cancels_plan():
    controller, executed = _make_controller()
    controller.submit_goal("输入 GoalCUA-Realtime-Test")
    controller.consume_event(_event("obs-1"))
    assert controller.stop()
    assert controller.status == STATUS_STOPPED
    assert len(controller.cancelled_plans) == 1
    controller.consume_event(_event("obs-2"))
    assert len(executed) == 1


def test_takeover_stops_actions_and_cancels_plan():
    controller, executed = _make_controller()
    controller.submit_goal("输入 GoalCUA-Realtime-Test")
    controller.consume_event(_event("obs-1"))
    assert controller.takeover()
    assert controller.status == STATUS_TAKEOVER
    assert controller.correct("改为 GoalCUA-Realtime-Corrected") is False
    controller.consume_event(_event("obs-2"))
    controller.consume_event(_event("obs-3"))
    assert len(executed) == 1
    assert len(controller.cancelled_plans) == 1
    assert controller.cancelled_plans[0]["reason"] == "takeover"


def test_takeover_during_multi_action_cycle_skips_remaining_bound_actions():
    def on_action(entry):
        if entry["status"] == "ok":
            controller.takeover()

    controller, executed = _make_controller(actions_per_event=2, on_action=on_action)
    controller.submit_goal("输入 GoalCUA-Realtime-Test")
    controller.consume_event(_event("obs-1"))
    assert len(executed) == 1
    assert controller.action_log[-1]["status"] == "cancelled"


def test_actions_bound_to_latest_observation():
    controller, executed = _make_controller()
    controller.submit_goal("输入 GoalCUA-Realtime-Test")
    for index in range(4):
        controller.consume_event(_event(f"obs-{index}", active_app="Notepad.exe"))
    assert len(executed) == 4
    assert [item["observation_id"] for item in executed] == [f"obs-{index}" for index in range(4)]
    assert all(item["expected_active_app"] == "Notepad.exe" for item in executed)
    assert controller.latest_observation["observation_id"] == "obs-3"


def test_iter_events_generator_matches_run_stream(tmp_path):
    rgb = b"\x10\x20\x30" * 64
    elements = [{"role": "TextControl", "name": "Static", "bounds": (0, 0, 10, 10), "visible": True, "enabled": True}]
    window = {"hwnd": 1, "exe": "Notepad.exe", "title": "Untitled", "bounds": (0, 0, 100, 100)}
    stats = {}
    events = list(iter_events(
        tmp_path, duration=0.3, fps=10, region="window",
        active_window_fn=lambda: window,
        uia_elements_fn=lambda hwnd: elements,
        capture_fn=lambda region: (rgb, (8, 8)),
        stats=stats,
    ))
    assert events == []
    assert stats["frames"] >= 2
    summary = run_stream(
        tmp_path, duration=0.3, fps=10, region="window",
        active_window_fn=lambda: window,
        uia_elements_fn=lambda hwnd: elements,
        capture_fn=lambda region: (rgb, (8, 8)),
    )
    assert summary["event_count"] == 0
    assert json.loads((tmp_path / "summary.json").read_text(encoding="utf-8")) == summary
