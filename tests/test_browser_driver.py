from goalcua.drivers.browser import BrowserDriver, _visible_ratio


class FakeBackend:
    def __init__(self):
        self.commands = []
        self.page = {"url": "https://example.com", "title": "Example"}
        self.elements = [{"id": "browser-1", "name": "More", "role": "button", "bounds": [10, 10, 100, 40], "visible": True}]

    def active_page(self):
        return dict(self.page)

    def get_elements(self):
        return list(self.elements)

    def screenshot(self, path):
        with open(path, "wb") as handle:
            handle.write(b"png")

    def send_command(self, command):
        self.commands.append(command)
        if command.get("verb") == "open":
            self.page["url"] = command["target"]
        return {"status": "ok"}

    def close(self):
        pass


def test_browser_driver_observe_and_execute(tmp_path):
    backend = FakeBackend()
    driver = BrowserDriver(backend=backend, enable_input=True)
    observation = driver.observe()
    assert observation.active_app == "https://example.com"
    assert observation.elements[0]["name"] == "More"
    result = driver.execute({"verb": "click", "element_id": "browser-1", "observation_id": observation.observation_id, "expected_active_app": observation.active_app})
    assert result["status"] == "ok"
    assert backend.commands[0]["verb"] == "click"


def test_browser_driver_blocks_stale_observation():
    backend = FakeBackend()
    driver = BrowserDriver(backend=backend, enable_input=True)
    driver.observe()
    result = driver.execute({"verb": "click", "element_id": "browser-1", "observation_id": "old", "expected_active_app": "https://example.com"})
    assert result["status"] == "blocked"


def test_browser_driver_rejects_non_http_open():
    backend = FakeBackend()
    driver = BrowserDriver(backend=backend, enable_input=True)
    observation = driver.observe()
    result = driver.execute({"verb": "open", "target": "file:///etc/passwd", "observation_id": observation.observation_id, "expected_active_app": observation.active_app})
    assert result["status"] == "blocked"


def test_visible_ratio_uses_viewport_and_css_visibility():
    assert _visible_ratio([10, 10, 100, 100], {"width": 200, "height": 200}, True) == 1.0
    assert _visible_ratio([150, 10, 100, 100], {"width": 200, "height": 200}, True) == 0.5
    assert _visible_ratio([10, 10, 100, 100], {"width": 200, "height": 200}, False) == 0.0


def test_computer_runner_can_open_browser_from_blank_page():
    from goalcua.computer_runner import ComputerGoal, ComputerTaskRunner

    class Model:
        def __init__(self):
            self.actions = ['{"verb":"open","target":"https://example.com"}', '{"verb":"done"}']

        def complete(self, endpoint, messages, **kwargs):
            return {"content": self.actions.pop(0)}

    class Framework:
        def __init__(self):
            self.model = Model()
            self.telemetry = type("T", (), {"span": lambda self, *a, **k: __import__("contextlib").nullcontext()})()

        def route(self, **kwargs):
            return type("R", (), {"endpoint": object()})()

    backend = FakeBackend()
    backend.page = {"url": "about:blank", "title": ""}
    goal = ComputerGoal(goal_id="g", objective="open example", allowed_apps=["example.com"], success_criteria={"type": "manual"})
    result = ComputerTaskRunner(Framework(), BrowserDriver(backend=backend, enable_input=True), goal).run()
    assert result.status == "needs_approval"
