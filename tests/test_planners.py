from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from goalcua.config import ModelEndpoint
from goalcua.planners import (
    ALLOWED_VERBS,
    MAX_PLAN_ACTIONS,
    LLMPlanner,
    Planner,
    PlannerError,
    parse_plan,
    validate_plan,
)


def _endpoint() -> ModelEndpoint:
    return ModelEndpoint(id="fake", base_url="https://example.invalid/v1", model="fake-model", api_key_env="FAKE_KEY")


class FakeClient:
    def __init__(self, content):
        self.content = content
        self.calls = []

    def chat(self, endpoint, messages, **kwargs):
        self.calls.append({"endpoint": endpoint, "messages": messages, "kwargs": kwargs})
        content = self.content if isinstance(self.content, str) else json.dumps(self.content, ensure_ascii=False)
        return SimpleNamespace(content=content)


def _plan(**overrides):
    plan = {
        "actions": [
            {"verb": "click", "x": 10, "y": 20},
            {"verb": "type", "text": "GoalCUA-LLM-Test"},
            {"verb": "press", "key": "ENTER"},
            {"verb": "scroll", "direction": "down", "amount": 3},
            {"verb": "open", "target": "notepad.exe"},
            {"verb": "select_all"},
        ],
        "done": False,
        "reason": "typing",
    }
    plan.update(overrides)
    return plan


def test_validate_plan_accepts_allowed_verbs_and_normalizes():
    normalized = validate_plan(_plan())
    assert [action["verb"] for action in normalized["actions"]] == [
        "click", "type", "press", "scroll", "open", "select_all",
    ]
    assert normalized["done"] is False
    assert normalized["reason"] == "typing"
    assert set(ALLOWED_VERBS) == {"click", "type", "press", "scroll", "open", "select_all", "done"}


def test_parse_plan_rejects_invalid_json():
    with pytest.raises(PlannerError):
        parse_plan("{not valid json")
    with pytest.raises(PlannerError):
        parse_plan("")


def test_validate_plan_rejects_extra_top_level_fields():
    with pytest.raises(PlannerError, match="extra fields"):
        validate_plan(_plan(notes="extra"))


def test_validate_plan_rejects_extra_action_fields():
    with pytest.raises(PlannerError, match="extra fields"):
        validate_plan({"actions": [{"verb": "type", "text": "hi", "confidence": 0.9}], "done": False, "reason": ""})


def test_validate_plan_rejects_unknown_verb():
    with pytest.raises(PlannerError, match="unknown verb"):
        validate_plan({"actions": [{"verb": "launch", "target": "calc"}], "done": False, "reason": ""})
    with pytest.raises(PlannerError, match="unknown verb"):
        validate_plan({"actions": [{"verb": "submit"}], "done": False, "reason": ""})


def test_validate_plan_rejects_too_many_actions():
    actions = [{"verb": "select_all"} for _ in range(MAX_PLAN_ACTIONS + 1)]
    with pytest.raises(PlannerError, match="too many actions"):
        validate_plan({"actions": actions, "done": False, "reason": ""})
    assert len(validate_plan({"actions": actions[:-1], "done": False, "reason": ""})["actions"]) == MAX_PLAN_ACTIONS


def test_validate_plan_rejects_missing_or_mistyped_fields():
    with pytest.raises(PlannerError):
        validate_plan({"actions": []})
    with pytest.raises(PlannerError):
        validate_plan({"actions": [], "done": "no"})
    with pytest.raises(PlannerError):
        validate_plan({"actions": "none", "done": False})
    with pytest.raises(PlannerError):
        validate_plan({"actions": [{"verb": "click", "x": "10", "y": 20}], "done": False})
    with pytest.raises(PlannerError):
        validate_plan({"actions": [{"verb": "type", "text": ""}], "done": False})
    with pytest.raises(PlannerError):
        validate_plan({"actions": [{"verb": "scroll"}], "done": False})


def test_llm_planner_sends_screenshot_as_image_url(tmp_path):
    screenshot = tmp_path / "obs.png"
    screenshot.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    client = FakeClient({"actions": [{"verb": "type", "text": "GoalCUA-LLM-Test"}], "done": False, "reason": "type"})
    planner = LLMPlanner(client, _endpoint())
    assert isinstance(planner, Planner)

    plan = planner.plan(
        "在记事本输入 GoalCUA-LLM-Test",
        {"observation_id": "obs-1", "active_app": "Notepad.exe", "window_title": "*Untitled - Notepad", "screenshot_path": str(screenshot)},
        [{"event_type": "uia_elements_changed", "observation_id": "obs-1", "changed_elements": []}],
    )
    assert plan["actions"] == [{"verb": "type", "text": "GoalCUA-LLM-Test"}]
    assert len(client.calls) == 1
    messages = client.calls[0]["messages"]
    assert messages[0]["role"] == "system"
    assert "click" in messages[0]["content"] and "select_all" in messages[0]["content"]
    content = messages[1]["content"]
    assert content[0]["type"] == "text"
    payload = json.loads(content[0]["text"])
    assert payload["goal"] == "在记事本输入 GoalCUA-LLM-Test"
    assert payload["observation"]["observation_id"] == "obs-1"
    assert payload["recent_events"][0]["event_type"] == "uia_elements_changed"
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")


def test_llm_planner_without_screenshot_has_only_text():
    client = FakeClient({"actions": [], "done": True, "reason": "already done"})
    planner = LLMPlanner(client, _endpoint())
    plan = planner.plan("check", {"observation_id": "obs-1", "active_app": "Notepad.exe"}, [])
    assert plan["done"] is True
    content = client.calls[0]["messages"][1]["content"]
    assert len(content) == 1
    assert content[0]["type"] == "text"


def test_llm_planner_skips_missing_screenshot_file(tmp_path):
    client = FakeClient({"actions": [], "done": True, "reason": ""})
    planner = LLMPlanner(client, _endpoint())
    planner.plan("check", {"observation_id": "obs-1", "screenshot_path": str(tmp_path / "missing.png")}, [])
    content = client.calls[0]["messages"][1]["content"]
    assert len(content) == 1


def test_llm_planner_rejects_bad_model_output():
    client = FakeClient("not json at all")
    planner = LLMPlanner(client, _endpoint())
    with pytest.raises(PlannerError):
        planner.plan("goal", {}, [])
    assert planner.call_count == 1


def test_llm_planner_enforces_custom_max_actions():
    client = FakeClient({"actions": [{"verb": "select_all"}, {"verb": "select_all"}], "done": False, "reason": ""})
    planner = LLMPlanner(client, _endpoint(), max_actions=1)
    with pytest.raises(PlannerError, match="too many actions"):
        planner.plan("goal", {}, [])
