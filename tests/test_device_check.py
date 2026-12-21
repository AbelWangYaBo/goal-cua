from goalcua.device_check import DevicePrecheck


def test_device_precheck_reports_missing_permissions(monkeypatch):
    monkeypatch.setattr("goalcua.device_check.sys.platform", "linux")
    results = DevicePrecheck().run()
    assert any(item.name == "platform" and not item.passed for item in results)


def test_device_precheck_uses_absolute_screencapture(monkeypatch):
    monkeypatch.setattr("goalcua.device_check.os.path.exists", lambda path: path == "/usr/sbin/screencapture")
    results = DevicePrecheck().run()
    assert next(item for item in results if item.name == "screencapture").passed
