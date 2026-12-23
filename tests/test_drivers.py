from goalcua.drivers.mock import MockDriver
import pytest

pytest.importorskip("ApplicationServices")

from goalcua.drivers.macos import MacOSDriver
from goalcua.drivers.macos import utf16_length
from goalcua.drivers.macos import intersection_ratio, visibility_ratio
from goalcua.drivers.base import Observation
import goalcua.drivers.macos as macos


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


def test_intersection_ratio_for_offscreen_and_partial_elements():
    assert intersection_ratio((100, 100, 50, 50), (0, 0, 200, 200)) == 1.0
    assert intersection_ratio((150, 150, 100, 100), (0, 0, 200, 200)) == 0.25
    assert intersection_ratio((300, 300, 50, 50), (0, 0, 200, 200)) == 0.0


def test_visibility_ratio_requires_window_and_screen():
    element = (500, 100, 10, 10)
    window = (100, 100, 100, 100)
    displays = [(0, 0, 1000, 1000)]
    assert visibility_ratio(element, window, displays) == 0.0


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


def test_macos_ax_copy_handles_pyobjc_out_tuple(monkeypatch):
    monkeypatch.setattr(macos, "AXUIElementCopyAttributeValue", lambda element, attribute, out: (0, "value"))
    assert macos._ax_copy(object(), "attribute") == "value"


def test_macos_ax_value_handles_pyobjc_out_tuple(monkeypatch):
    monkeypatch.setattr(macos, "AXValueGetValue", lambda value, value_type, out: (True, "parsed"))
    assert macos._ax_value(object(), "type") == "parsed"
