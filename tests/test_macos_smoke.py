import pytest

pytest.importorskip("ApplicationServices")

from goalcua.drivers.base import Observation
from goalcua.macos_smoke import run_smoke


def test_macos_smoke_observes_clicks_types_and_verifies(tmp_path, monkeypatch):
    import goalcua.macos_smoke as smoke

    created = []

    class Driver:
        def __init__(self, enable_input):
            created.append(self)
            self.commands = []
            self.observations = [
                Observation(observation_id="obs-1", active_app="Finder", elements=[]),
                Observation(observation_id="obs-2", active_app="TextEdit", elements=[{"id": "text", "role": "AXTextArea", "bounds": [10, 20, 300, 100], "visible_ratio": 1.0}]),
                Observation(observation_id="obs-3", active_app="TextEdit", elements=[{"id": "text", "role": "AXTextArea", "name": "GoalCUA-test", "bounds": [10, 20, 300, 100], "visible_ratio": 1.0}]),
            ]

        def observe(self):
            return self.observations.pop(0)

        def execute(self, command):
            self.commands.append(command)
            return {"status": "ok"}

        def _active_app(self):
            return "TextEdit"

        def close(self):
            pass

    monkeypatch.setattr(smoke, "MacOSDriver", Driver)
    result = run_smoke(tmp_path, "GoalCUA-test")
    assert result["status"] == "ok"
    assert result["verified"] is True
    assert created[0].commands[1]["verb"] == "click"
    assert created[0].commands[2]["verb"] == "type"
