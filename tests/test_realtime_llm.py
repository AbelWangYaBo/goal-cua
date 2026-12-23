from __future__ import annotations

import json
import threading
from types import SimpleNamespace

import pytest

from goalcua.config import ModelEndpoint
from goalcua.planners import LLMPlanner, PlannerError
from goalcua.policy import ActionRiskPolicy
from goalcua.realtime import (
    STATUS_FAILED,
    STATUS_REPLANNING,
    STATUS_RUNNING,
    STATUS_SUCCEEDED,
    STATUS_TAKEOVER,
    STATUS_VERIFYING,
    RealtimeGoalController,
    llm_config_blocker,
    main_llm,
)
from goalcua.verifier import verify_text_in_uia


def _event(observation_id: str, active_app: str = "Notepad.exe", text: str | None = None, event_type: str = "uia_elements_changed"):
    event = {
        "timestamp": "2026-12-23T00:00:00+00:00",
        "event_type": event_type,
        "observation_id": observation_id,
        "active_app": active_app,
        "window_title": "*Untitled - Notepad",
        "changed_elements": [],
        "screenshot_path": None,
    }
    if text is not None:
        event["window_title"] = f"*{text} - Notepad"
        event["changed_elements"] = [
            {"change": "added", "element_id": "el-1", "after": {"role": "TextControl", "name": text}}
        ]
    return event


class FakeModelClient:
    def __init__(self, plan):
        self.plan = plan
        self.calls = 0

    def chat(self, endpoint, messages, **kwargs):
        self.calls += 1
        return SimpleNamespace(content=json.dumps(self.plan, ensure_ascii=False))


def _endpoint() -> ModelEndpoint:
    return ModelEndpoint(id="fake", base_url="https://example.invalid/v1", model="fake-model", api_key_env="FAKE_KEY")


class DeferredSequencePlanner:
    structured = True
    defer_until_observation = True

    def __init__(self, plans):
        self.plans = list(plans)
        self.calls = 0

    def plan(self, goal, observation, recent_events):
        self.calls += 1
        item = self.plans[min(self.calls - 1, len(self.plans) - 1)]
        if isinstance(item, Exception):
            raise item
        return item


class DeferredBadPlanner:
    structured = True
    defer_until_observation = True

    def plan(self, goal, observation, recent_events):
        raise PlannerError("plan is not valid JSON")


def test_llm_controller_done_enters_verifying_then_succeeds():
    expected = "GoalCUA-LLM-Test"
    client = FakeModelClient({
        "actions": [{"verb": "type", "text": expected}],
        "done": True,
        "reason": "typed final text",
    })
    planner = LLMPlanner(client, _endpoint())
    executed: list[dict] = []
    seen_statuses: list[str] = []

    controller = RealtimeGoalController(
        planner=planner,
        executor=lambda action: executed.append(action) or {"status": "ok"},
        verifier=lambda goal, observation, events: (
            seen_statuses.append(controller.status)
            or verify_text_in_uia(expected, list(events) + [observation])
        ),
    )
    controller.submit_goal(f"在记事本输入 {expected}")
    assert controller.status == STATUS_RUNNING
    assert controller.plan == []
    assert client.calls == 0

    controller.consume_event(_event("obs-1"))
    assert client.calls == 1
    assert len(executed) == 1
    assert executed[0]["verb"] == "type"
    assert executed[0]["observation_id"] == "obs-1"
    assert executed[0]["expected_active_app"] == "Notepad.exe"
    assert controller.status == STATUS_RUNNING
    assert controller.verified is False

    controller.consume_event(_event("obs-2", text=expected))
    assert seen_statuses == [STATUS_VERIFYING]
    assert controller.status == STATUS_SUCCEEDED
    assert controller.verified is True
    assert controller.verification["passed"] is True
    assert all(entry["observation_id"] for entry in controller.action_log)


def test_verification_failure_marks_failed_by_default():
    planner = lambda goal, observation: {"actions": [], "done": True, "reason": "done"}
    controller = RealtimeGoalController(
        planner=planner,
        executor=lambda action: {"status": "ok"},
        verifier=lambda goal, observation, events: {"passed": False, "reason": "text not found"},
    )
    controller.submit_goal("输入 GoalCUA-LLM-Test")
    controller.consume_event(_event("obs-1"))
    assert controller.status == STATUS_FAILED
    assert controller.verified is False
    assert controller.verification["passed"] is False
    assert controller.verifications[-1]["attempt"] == 1
    assert controller.last_error == "text not found"


def test_verification_failure_enters_replanning_and_retries():
    expected = "GoalCUA-LLM-Test"
    planner = DeferredSequencePlanner([
        {"actions": [], "done": True, "reason": "first attempt"},
        {"actions": [{"verb": "type", "text": expected}], "done": True, "reason": "retry"},
    ])
    outcomes = iter([
        {"passed": False, "reason": "text not found"},
        {"passed": True, "reason": "text found"},
    ])
    executed: list[dict] = []
    controller = RealtimeGoalController(
        planner=planner,
        executor=lambda action: executed.append(action) or {"status": "ok"},
        verifier=lambda goal, observation, events: next(outcomes),
        max_verify_replans=1,
    )
    controller.submit_goal(f"输入 {expected}")

    controller.consume_event(_event("obs-1"))
    assert controller.status == STATUS_REPLANNING
    assert controller.verification_failures == 1
    assert len(controller.verifications) == 1
    assert controller.generation == 2
    assert len(executed) == 0

    controller.consume_event(_event("obs-2"))
    assert controller.status == STATUS_RUNNING
    assert len(executed) == 1
    assert executed[0]["observation_id"] == "obs-2"

    controller.consume_event(_event("obs-3", text=expected))
    assert controller.status == STATUS_SUCCEEDED
    assert controller.verified is True
    assert [item["attempt"] for item in controller.verifications] == [1, 2]
    assert planner.calls == 2


def test_planner_error_marks_failed_without_raising():
    controller = RealtimeGoalController(
        planner=DeferredBadPlanner(),
        executor=lambda action: {"status": "ok"},
        verifier=lambda goal, observation, events: True,
    )
    controller.submit_goal("输入 GoalCUA-LLM-Test")
    assert controller.consume_event(_event("obs-1")) is None
    assert controller.status == STATUS_FAILED
    assert "PlannerError" in controller.last_error
    assert "not valid JSON" in controller.last_error
    assert controller.plan_count == 1


def test_action_risk_policy_requires_approval_for_risky_actions():
    policy = ActionRiskPolicy()
    for text in ("send email to boss", "submit the form", "delete old file", "payment 100", "permission_change admin"):
        action = {"verb": "type", "text": text}
        assert policy.requires_approval(action), text
        decision = policy.check(action)
        assert decision.allowed is False
        assert decision.blocked is True
        assert decision.requires_approval is True
        assert decision.approval_id is None
    assert policy.requires_approval({"verb": "type", "text": "hello world"}) is False
    safe = policy.check({"verb": "type", "text": "hello world"})
    assert safe.allowed is True and safe.requires_approval is False


def test_controller_blocks_unapproved_risky_action_and_binds_approval_id():
    risky = {"verb": "type", "text": "send report"}
    safe = {"verb": "type", "text": "hello"}
    planner = lambda goal, observation: {"actions": [dict(risky), dict(safe)], "done": False, "reason": ""}
    policy = ActionRiskPolicy()
    executed: list[dict] = []
    controller = RealtimeGoalController(
        planner=planner,
        executor=lambda action: executed.append(action) or {"status": "ok"},
        actions_per_event=2,
        risk_policy=policy,
    )
    controller.submit_goal("do both")
    controller.consume_event(_event("obs-1"))
    assert len(executed) == 1
    assert executed[0]["text"] == "hello"
    assert controller.action_log[0]["status"] == "blocked"
    assert "requires approval" in controller.action_log[0]["detail"]
    assert "approval_id" not in controller.action_log[0]["action"]
    assert controller.action_log[1]["status"] == "ok"

    policy.approve(risky, "apr-42")
    executed.clear()
    controller = RealtimeGoalController(
        planner=planner,
        executor=lambda action: executed.append(action) or {"status": "ok"},
        actions_per_event=2,
        risk_policy=policy,
    )
    controller.submit_goal("do both")
    controller.consume_event(_event("obs-2"))
    assert len(executed) == 2
    assert controller.action_log[0]["status"] == "ok"
    assert controller.action_log[0]["action"]["approval_id"] == "apr-42"
    assert controller.action_log[1].get("action", {}).get("approval_id") is None


def test_verify_text_in_uia_event_and_observation():
    expected = "GoalCUA-LLM-Test"
    events = [
        _event("obs-1", text=expected),
        {"observation_id": "obs-0", "window_title": "Untitled", "changed_elements": []},
    ]
    result = verify_text_in_uia(expected, events)
    assert result["passed"] is True
    assert result["status"] == "passed"
    assert result["matches"] >= 1
    assert "observation:obs-1" in result["evidence_refs"]

    observation = {"observation_id": "obs-2", "window_title": f"*{expected} - Notepad"}
    assert verify_text_in_uia(expected, observation)["passed"] is True

    missing = verify_text_in_uia("GoalCUA-Missing", events)
    assert missing["passed"] is False
    assert missing["status"] == "failed"

    empty = verify_text_in_uia("", events)
    assert empty["passed"] is False
    assert "empty" in empty["reason"]


def test_llm_config_blocker_checks_only_explicit_values(monkeypatch):
    monkeypatch.setenv("GOALCUA_TEST_KEY", "dummy")
    monkeypatch.delenv("GOALCUA_ABSENT_KEY", raising=False)
    assert llm_config_blocker("https://api.example.com/v1", "m", "GOALCUA_TEST_KEY") is None
    assert llm_config_blocker("http://127.0.0.1:8000/v1", "m", "GOALCUA_TEST_KEY") is None
    assert "HTTPS" in llm_config_blocker("http://api.example.com/v1", "m", "GOALCUA_TEST_KEY")
    assert "missing API key" in llm_config_blocker("https://api.example.com/v1", "m", "GOALCUA_ABSENT_KEY")
    assert "--model" in llm_config_blocker("https://api.example.com/v1", "", "GOALCUA_TEST_KEY")
    assert "--base-url" in llm_config_blocker("", "m", "GOALCUA_TEST_KEY")


def test_llm_smoke_cli_blocked_without_endpoint(tmp_path):
    output = tmp_path / "out"
    rc = main_llm(["--output", str(output)])
    assert rc == 2
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    assert summary["status"] == "blocked"
    assert summary["llm_called"] is False
    assert "--base-url" in summary["reason"]


def test_takeover_during_blocking_planner_discards_late_plan():
    started = threading.Event()
    release = threading.Event()
    executed = []

    class BlockingPlanner:
        structured = True
        defer_until_observation = True

        def plan(self, goal, observation, recent_events):
            started.set()
            release.wait(2)
            return {"actions": [{"verb": "type", "text": "late"}], "done": False, "reason": ""}

    controller = RealtimeGoalController(BlockingPlanner(), lambda action: executed.append(action) or {"status": "ok"})
    controller.submit_goal("输入 late")
    worker = threading.Thread(target=controller.consume_event, args=(_event("obs-1"),))
    worker.start()
    assert started.wait(1)
    assert controller.takeover()
    release.set()
    worker.join(2)
    assert controller.status == STATUS_TAKEOVER
    assert executed == []


def test_takeover_during_blocking_verifier_discards_late_success():
    started = threading.Event()
    release = threading.Event()

    class DonePlanner:
        structured = True
        defer_until_observation = True

        def plan(self, goal, observation, recent_events):
            return {"actions": [], "done": True, "reason": "done"}

    def verifier(goal, observation, events):
        started.set()
        release.wait(2)
        return {"passed": True, "status": "passed"}

    controller = RealtimeGoalController(DonePlanner(), lambda action: {"status": "ok"}, verifier=verifier)
    controller.submit_goal("输入 late")
    worker = threading.Thread(target=controller.consume_event, args=(_event("obs-1"),))
    worker.start()
    assert started.wait(1)
    assert controller.status == STATUS_VERIFYING
    assert controller.takeover()
    release.set()
    worker.join(2)
    assert controller.status == STATUS_TAKEOVER
    assert controller.verified is False


def test_llm_smoke_cli_blocked_without_api_key_env(tmp_path, monkeypatch):
    monkeypatch.delenv("GOALCUA_MISSING_KEY_ABC", raising=False)
    output = tmp_path / "out2"
    rc = main_llm([
        "--output", str(output),
        "--base-url", "https://example.invalid/v1",
        "--model", "demo-model",
        "--api-key-env", "GOALCUA_MISSING_KEY_ABC",
        "--goal", "在记事本输入 GoalCUA-LLM-Test",
        "--expected-text", "GoalCUA-LLM-Test",
    ])
    assert rc == 2
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    assert summary["status"] == "blocked"
    assert "GOALCUA_MISSING_KEY_ABC" in summary["reason"]
    assert summary["llm_called"] is False
