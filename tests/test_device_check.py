import sys
import pytest

from goalcua.device_check import DevicePrecheck


def test_device_precheck_reports_missing_permissions(monkeypatch):
    monkeypatch.setattr("goalcua.device_check.sys.platform", "linux")
    results = DevicePrecheck().run()
    assert any(item.name == "platform" and not item.passed for item in results)


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS screencapture path")
def test_device_precheck_uses_absolute_screencapture(monkeypatch):
    monkeypatch.setattr("goalcua.device_check.os.path.exists", lambda path: path == "/usr/sbin/screencapture")
    results = DevicePrecheck().run()
    assert next(item for item in results if item.name == "screencapture").passed


def test_windows_precheck_reports_missing_dependencies(monkeypatch):
    monkeypatch.setattr("goalcua.device_check.sys.platform", "win32")
    def missing(name):
        raise ImportError(name)
    monkeypatch.setattr("goalcua.device_check.importlib.import_module", missing)
    results = DevicePrecheck().run()
    assert next(item for item in results if item.name == "platform").passed
    assert any(item.name == "uiautomation" and not item.passed for item in results)
