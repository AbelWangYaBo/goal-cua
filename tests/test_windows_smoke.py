from goalcua.windows_smoke import save_observation
from goalcua.drivers.base import Observation


def test_save_observation_writes_json_without_screenshot(tmp_path):
    observation = Observation(observation_id="obs-1", active_app="notepad.exe", elements=[], metadata={"hwnd": 1})
    save_observation(tmp_path, "observation", observation)
    assert (tmp_path / "observation.json").exists()
    assert not (tmp_path / "observation.png").exists()
