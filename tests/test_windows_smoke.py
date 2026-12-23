from goalcua.windows_smoke import save_observation
from goalcua.drivers.base import Observation


def test_windows_smoke_observe_only_skips_input(tmp_path, monkeypatch):
    import goalcua.windows_smoke as smoke

    class Backend:
        def active_window(self):
            return {"exe": "notepad.exe"}

    class Driver:
        def __init__(self, enable_input):
            self.backend = Backend()

        def observe(self):
            return Observation(observation_id="obs-1", active_app="notepad.exe", elements=[{"id": "e1", "name": "Text Editor"}])

        def execute(self, command):
            return {"status": "ok"}

        def close(self):
            pass

    monkeypatch.setattr(smoke, "WindowsDriver", Driver)
    result = smoke.run_smoke(tmp_path, "unused", observe_only=True)
    assert result["status"] == "ok"
    assert result["mode"] == "observe-only"


def test_windows_smoke_falls_back_to_window_center(tmp_path, monkeypatch):
    import goalcua.windows_smoke as smoke

    created = []

    class Backend:
        def active_window(self):
            return {"exe": "notepad.exe"}

    class Driver:
        def __init__(self, enable_input):
            created.append(self)
            self.backend = Backend()
            self.commands = []
            self.observations = [
                Observation(observation_id="obs-1", active_app="WorkBuddy.exe", elements=[]),
                Observation(observation_id="obs-2", active_app="notepad.exe", elements=[], metadata={"window_bounds": [0, 0, 800, 600]}),
                Observation(observation_id="obs-3", active_app="notepad.exe", elements=[]),
            ]

        def observe(self):
            return self.observations.pop(0)

        def execute(self, command):
            self.commands.append(command)
            return {"status": "ok"}

        def close(self):
            pass

    monkeypatch.setattr(smoke, "WindowsDriver", Driver)
    result = smoke.run_smoke(tmp_path, "hello")
    assert result["status"] == "ok"
    assert result["input_mode"] == "window-center"
    assert created[0].commands[1]["x"] == 400
    assert created[0].commands[1]["y"] == 300


def test_windows_smoke_falls_back_when_matched_element_has_no_bounds(tmp_path, monkeypatch):
    import goalcua.windows_smoke as smoke

    class Backend:
        def active_window(self):
            return {"exe": "notepad.exe"}

    class Driver:
        def __init__(self, enable_input):
            self.backend = Backend()
            self.commands = []
            self.observations = [
                Observation(observation_id="obs-1", active_app="WorkBuddy.exe", elements=[]),
                Observation(observation_id="obs-2", active_app="notepad.exe", elements=[{"id": "doc", "name": "文本编辑器", "role": "document", "bounds": None}], metadata={"window_bounds": [0, 0, 800, 600]}),
                Observation(observation_id="obs-3", active_app="notepad.exe", elements=[]),
            ]

        def observe(self):
            return self.observations.pop(0)

        def execute(self, command):
            self.commands.append(command)
            return {"status": "ok"}

        def close(self):
            pass

    monkeypatch.setattr(smoke, "WindowsDriver", Driver)
    result = smoke.run_smoke(tmp_path, "hello")
    assert result["status"] == "ok"
    assert result["input_mode"] == "window-center"


def test_save_observation_writes_json_without_screenshot(tmp_path):
    observation = Observation(observation_id="obs-1", active_app="notepad.exe", elements=[], metadata={"hwnd": 1})
    save_observation(tmp_path, "observation", observation)
    assert (tmp_path / "observation.json").exists()
    assert not (tmp_path / "observation.png").exists()
