from goalcua.drivers.windows import WindowsDriver


class FakeBackend:
    def __init__(self):
        self.commands = []
        self.active = {"hwnd": 1, "exe": "notepad.exe", "exe_path": r"C:\Windows\System32\notepad.exe", "title": "Untitled - Notepad", "bounds": (0, 0, 800, 600)}
        self.elements = [{"id": "win-1", "name": "Text Editor", "role": "document", "bounds": [10, 10, 200, 100], "visible": True, "visible_ratio": 1.0}]

    def active_window(self):
        return dict(self.active)

    def get_elements(self, hwnd):
        return list(self.elements)

    def screenshot(self, path, bounds=None):
        self.screenshot_bounds = bounds
        with open(path, "wb") as handle:
            handle.write(b"png")

    def send_command(self, command):
        self.commands.append(command)
        return {"status": "ok"}


def test_windows_driver_observe_and_execute(tmp_path):
    backend = FakeBackend()
    driver = WindowsDriver(backend=backend, enable_input=True)
    observation = driver.observe()
    assert observation.active_app == "notepad.exe"
    assert observation.elements[0]["name"] == "Text Editor"
    assert backend.screenshot_bounds == (0, 0, 800, 600)
    result = driver.execute({"verb": "click", "element_id": "win-1", "observation_id": observation.observation_id, "expected_active_app": "notepad.exe"})
    assert result["status"] == "ok"
    assert backend.commands[0]["verb"] == "click"


def test_windows_driver_blocks_stale_observation():
    backend = FakeBackend()
    driver = WindowsDriver(backend=backend, enable_input=True)
    driver.observe()
    result = driver.execute({"verb": "click", "element_id": "win-1", "observation_id": "old", "expected_active_app": "notepad.exe"})
    assert result["status"] == "blocked"


def test_windows_driver_rejects_open_url():
    backend = FakeBackend()
    driver = WindowsDriver(backend=backend, enable_input=True)
    observation = driver.observe()
    result = driver.execute({"verb": "open", "target": "https://example.com", "observation_id": observation.observation_id, "expected_active_app": "notepad.exe"})
    assert result["status"] == "blocked"


def test_windows_driver_rejects_same_name_from_different_path():
    backend = FakeBackend()
    driver = WindowsDriver(backend=backend, enable_input=True)
    observation = driver.observe()
    backend.active["exe_path"] = r"C:\Users\Public\notepad.exe"
    result = driver.execute({
        "verb": "click",
        "element_id": "win-1",
        "observation_id": observation.observation_id,
        "expected_active_app": "notepad.exe",
        "expected_active_app_path": r"C:\Windows\System32\notepad.exe",
    })
    assert result["status"] == "blocked"
