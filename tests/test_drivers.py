from goalcua.drivers.mock import MockDriver
from goalcua.drivers.macos import MacOSDriver
from goalcua.drivers.macos import utf16_length
from goalcua.drivers.base import Observation


def test_mock_driver_observe_and_execute():
    driver = MockDriver()
    observation = driver.observe()
    assert observation.elements[0]["id"] == "button-1"
    result = driver.execute({"verb": "click", "element_id": "button-1"})
    assert result["status"] == "ok"


def test_macos_driver_blocks_open_when_input_disabled():
    result = MacOSDriver(enable_input=False).execute({"verb": "open", "target": "https://example.com"})
    assert result["status"] == "blocked"


def test_utf16_length_counts_surrogate_pairs():
    assert utf16_length("A") == 1
    assert utf16_length("😀") == 2


def test_macos_driver_blocks_stale_or_wrong_app_observation(monkeypatch):
    driver = MacOSDriver(enable_input=True)
    monkeypatch.setattr(driver, "_active_app", lambda: "Terminal")
    result = driver.execute({"verb": "click", "x": 1, "y": 1, "observation_id": "old", "expected_active_app": "Safari"})
    assert result["status"] == "blocked"


def test_macos_driver_requires_three_way_app_match(monkeypatch):
    driver = MacOSDriver(enable_input=True)
    driver._last_observation = Observation(observation_id="obs-1", active_app="Safari")
    monkeypatch.setattr(driver, "_active_app", lambda: "Terminal")
    result = driver.execute({"verb": "click", "x": 1, "y": 1, "observation_id": "obs-1", "expected_active_app": "Terminal"})
    assert result["status"] == "blocked"


def test_macos_driver_fails_closed_when_app_unknown(monkeypatch):
    driver = MacOSDriver(enable_input=True)
    driver._last_observation = Observation(observation_id="obs-1", active_app=None)
    monkeypatch.setattr(driver, "_active_app", lambda: None)
    result = driver.execute({"verb": "click", "x": 1, "y": 1, "observation_id": "obs-1"})
    assert result["status"] == "blocked"


def test_macos_driver_open_requires_observation(monkeypatch):
    driver = MacOSDriver(enable_input=True)
    monkeypatch.setattr(driver, "_active_app", lambda: "FixtureApp")
    result = driver.execute({"verb": "open", "target": "FixtureApp"})
    assert result["status"] == "blocked"


def test_macos_driver_open_rejects_url_and_arbitrary_path(monkeypatch):
    driver = MacOSDriver(enable_input=True)
    driver._last_observation = Observation(observation_id="obs", active_app="FixtureApp")
    monkeypatch.setattr(driver, "_active_app", lambda: "FixtureApp")
    for target in ("https://example.com/Safari.app", "/tmp/Safari.app"):
        result = driver.execute({"verb": "open", "target": target, "observation_id": "obs", "expected_active_app": "FixtureApp"})
        assert result["status"] == "blocked"
