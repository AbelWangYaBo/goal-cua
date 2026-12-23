from goalcua.computer_runner import ComputerGoal, ComputerTaskRunner
from goalcua.drivers.mock import MockDriver
import json
import pytest


class FakeModel:
    def __init__(self, actions):
        self.actions = list(actions)
        self.calls = 0

    def complete(self, endpoint, messages, **kwargs):
        self.calls += 1
        return {"content": self.actions.pop(0)}


class FakeFramework:
    def __init__(self, model):
        self.model = model
        self.telemetry = type("T", (), {"span": lambda self, *a, **k: __import__("contextlib").nullcontext(), "add_event": lambda self, *a, **k: None})()

    def route(self, **kwargs):
        return type("R", (), {"endpoint": type("E", (), {"id": "mock", "capabilities": ["vision", "text"]})()})()


def test_computer_runner_closes_loop_and_verifies_element():
    model = FakeModel(['{"verb":"click","element_id":"button-1"}', '{"verb":"done"}'])
    goal = ComputerGoal(goal_id="g-1", objective="Click Continue", allowed_apps=["FixtureApp"], success_criteria={"type": "element_present", "name": "Continue"})
    runner = ComputerTaskRunner(FakeFramework(model), MockDriver(), goal)
    result = runner.run()
    assert result.status == "succeeded"
    assert len(result.steps) == 2


def test_computer_runner_blocks_denied_app():
    model = FakeModel(['{"verb":"click","element_id":"button-1"}'])
    goal = ComputerGoal(goal_id="g-1", objective="Click", allowed_apps=["OtherApp"], success_criteria={"type": "element_present", "name": "Continue"})
    result = ComputerTaskRunner(FakeFramework(model), MockDriver(), goal).run()
    assert result.status == "blocked"


def test_computer_runner_manual_success_requires_approval():
    model = FakeModel(['{"verb":"done"}'])
    goal = ComputerGoal(goal_id="g-1", objective="Done", allowed_apps=["FixtureApp"], success_criteria={"type": "manual"})
    result = ComputerTaskRunner(FakeFramework(model), MockDriver(), goal).run()
    assert result.status == "needs_approval"


def test_computer_runner_rejects_empty_success_name():
    with pytest.raises(ValueError):
        ComputerGoal(goal_id="g", objective="x", allowed_apps=["FixtureApp"], success_criteria={"type": "element_present"})


def test_element_visible_rejects_offscreen_element():
    class OffscreenDriver(MockDriver):
        def observe(self):
            observation = super().observe()
            observation.elements = [{"id": "button-1", "name": "Continue", "role": "button", "visible": False, "visible_ratio": 0.0}]
            return observation

    model = FakeModel(['{"verb":"done"}'])
    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=["FixtureApp"], success_criteria={"type": "element_visible", "name": "Continue"})
    result = ComputerTaskRunner(FakeFramework(model), OffscreenDriver(), goal).run()
    assert result.status == "failed"


def test_element_visible_accepts_sufficiently_visible_element():
    class VisibleDriver(MockDriver):
        def observe(self):
            observation = super().observe()
            observation.elements = [{"id": "button-1", "name": "Continue", "role": "button", "visible": True, "visible_ratio": 0.9}]
            return observation

    model = FakeModel(['{"verb":"done"}'])
    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=["FixtureApp"], success_criteria={"type": "element_visible", "name": "Continue", "min_visible_ratio": 0.8})
    result = ComputerTaskRunner(FakeFramework(model), VisibleDriver(), goal).run()
    assert result.status == "succeeded"


@pytest.mark.parametrize("ratio", [-0.1, 1.1, float("nan")])
def test_element_visible_rejects_invalid_threshold(ratio):
    with pytest.raises(ValueError):
        ComputerGoal(goal_id="g", objective="x", allowed_apps=["FixtureApp"], success_criteria={"type": "element_visible", "name": "Continue", "min_visible_ratio": ratio})


def test_computer_runner_blocks_open_outside_allowed_apps():
    model = FakeModel(['{"verb":"open","target":"Safari"}'])
    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=["FixtureApp"], success_criteria={"type": "manual"})
    result = ComputerTaskRunner(FakeFramework(model), MockDriver(), goal).run()
    assert result.status == "blocked"


@pytest.mark.parametrize("target", ["https://example.com/Safari.app", "/tmp/Safari.app"])
def test_computer_runner_blocks_open_url_and_arbitrary_path(target):
    model = FakeModel([json.dumps({"verb": "open", "target": target})])
    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=["Safari"], success_criteria={"type": "manual"})
    result = ComputerTaskRunner(FakeFramework(model), MockDriver(), goal).run()
    assert result.status == "blocked"


def test_computer_runner_allows_explicit_windows_executable_path():
    class NotepadDriver(MockDriver):
        def observe(self):
            observation = super().observe()
            observation.active_app = "notepad.exe"
            return observation

        def execute(self, command):
            return {"status": "ok"}

    model = FakeModel([json.dumps({"verb": "open", "target": r"C:\Windows\System32\notepad.exe"}), '{"verb":"done"}'])
    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=[r"C:\Windows\System32\notepad.exe"], success_criteria={"type": "manual"})
    result = ComputerTaskRunner(FakeFramework(model), NotepadDriver(), goal).run()
    assert result.status == "needs_approval"


def test_computer_runner_prompt_uses_driver_platform():
    model = FakeModel(['{"verb":"done"}'])
    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=["FixtureApp"], success_criteria={"type": "manual"})
    runner = ComputerTaskRunner(FakeFramework(model), MockDriver(), goal)
    assert "mock GUI" in runner._messages(runner._observe())[0]["content"]


def test_computer_runner_invalid_action_type_returns_failed():
    model = FakeModel(['[]'])
    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=["FixtureApp"], success_criteria={"type": "manual"})
    result = ComputerTaskRunner(FakeFramework(model), MockDriver(), goal).run()
    assert result.status == "failed"


def test_computer_runner_writes_trace_terminal(tmp_path):
    model = FakeModel(['{"verb":"done"}'])
    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=["FixtureApp"], success_criteria={"type": "manual"})
    trace = tmp_path / "trace.jsonl"
    result = ComputerTaskRunner(FakeFramework(model), MockDriver(), goal, trace).run()
    events = [json.loads(line) for line in trace.read_text().splitlines()]
    assert result.status == "needs_approval"
    assert events[-1]["type"] == "computer_task.completed"
    assert events[-1]["status"] == "needs_approval"


def test_computer_trace_redacts_sensitive_observation_and_action(tmp_path):
    class SensitiveDriver(MockDriver):
        def observe(self):
            observation = super().observe()
            observation.elements = [{"id": "secret-field", "name": "patient-secret-value", "role": "textfield"}]
            return observation

    model = FakeModel([json.dumps({"verb": "type", "text": "typed-secret"})])
    goal = ComputerGoal(goal_id="g", objective="objective-secret", allowed_apps=["FixtureApp"], success_criteria={"type": "manual"})
    trace = tmp_path / "trace.jsonl"
    ComputerTaskRunner(FakeFramework(model), SensitiveDriver(), goal, trace).run()
    content = trace.read_text()
    assert "patient-secret-value" not in content
    assert "typed-secret" not in content
    assert "objective-secret" not in content


def test_computer_runner_includes_screenshot_in_vision_message(tmp_path):
    screenshot = tmp_path / "screen.png"
    screenshot.write_bytes(b"png-data")
    model = FakeModel(['{"verb":"done"}'])
    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=["FixtureApp"], success_criteria={"type": "manual"})
    runner = ComputerTaskRunner(FakeFramework(model), MockDriver(), goal)
    observation = runner._observe()
    observation["screenshot_path"] = str(screenshot)
    messages = runner._messages(observation)
    assert messages[1]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")


def test_computer_runner_visual_success_uses_vision_model(tmp_path):
    screenshot = tmp_path / "screen.png"
    screenshot.write_bytes(b"png-data")

    class ScreenshotDriver(MockDriver):
        def observe(self):
            observation = super().observe()
            observation.screenshot_path = str(screenshot)
            return observation

    model = FakeModel(['{"verb":"done"}', '{"success":true,"reason":"invoice visible"}'])
    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=["FixtureApp"], success_criteria={"type": "visual", "prompt": "Invoice is visible"})
    result = ComputerTaskRunner(FakeFramework(model), ScreenshotDriver(), goal).run()
    assert result.status == "succeeded"
    assert model.calls == 2


def test_computer_policy_allows_browser_origin():
    from goalcua.computer_runner import ComputerPolicy

    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=["example.com"], success_criteria={"type": "manual"})
    allowed, reason = ComputerPolicy(goal).check({"verb": "click"}, "https://example.com/page")
    assert allowed, reason


def test_computer_policy_blocks_untrusted_browser_origin():
    from goalcua.computer_runner import ComputerPolicy

    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=["example.com"], success_criteria={"type": "manual"})
    allowed, _ = ComputerPolicy(goal).check({"verb": "click"}, "https://evil.example/page")
    assert not allowed


def test_computer_policy_allows_browser_open_to_allowed_origin():
    from goalcua.computer_runner import ComputerPolicy

    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=["https://example.com"], success_criteria={"type": "manual"})
    allowed, reason = ComputerPolicy(goal).check({"verb": "open", "target": "https://example.com/next"}, "https://example.com")
    assert allowed, reason


def test_computer_policy_allows_browser_open_from_blank_page():
    from goalcua.computer_runner import ComputerPolicy

    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=["example.com"], success_criteria={"type": "manual"})
    allowed, reason = ComputerPolicy(goal).check({"verb": "open", "target": "https://example.com"}, "about:blank")
    assert allowed, reason


def test_exact_windows_path_does_not_allow_same_name_elsewhere():
    from goalcua.computer_runner import ComputerPolicy

    goal = ComputerGoal(goal_id="g", objective="x", allowed_apps=[r"C:\Windows\System32\notepad.exe"], success_criteria={"type": "manual"})
    allowed, _ = ComputerPolicy(goal).check({"verb": "click"}, "notepad.exe", r"C:\Users\Public\notepad.exe")
    assert not allowed
