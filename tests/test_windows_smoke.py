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


def test_save_observation_writes_json_without_screenshot(tmp_path):
    observation = Observation(observation_id="obs-1", active_app="notepad.exe", elements=[], metadata={"hwnd": 1})
    save_observation(tmp_path, "observation", observation)
    assert (tmp_path / "observation.json").exists()
    assert not (tmp_path / "observation.png").exists()
