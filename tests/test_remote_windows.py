import httpx

from goalcua.remote import RemoteWindowsDriver
import pytest


def test_remote_driver_observe_and_execute():
    calls = []

    def handler(request):
        calls.append(request)
        if request.url.path == "/observe":
            return httpx.Response(200, json={
                "observation": {
                    "observation_id": "obs-1",
                    "active_app": "notepad.exe",
                    "focused_element": "Untitled",
                    "elements": [{"id": "e1", "name": "Text Editor", "role": "document"}],
                    "metadata": {"hwnd": 1},
                },
                "screenshot_base64": "cG5n",
            })
        return httpx.Response(200, json={"status": "ok"})

    driver = RemoteWindowsDriver("https://192.168.1.10:18765", token="secret", transport=httpx.MockTransport(handler))
    observation = driver.observe()
    assert observation.active_app == "notepad.exe"
    assert observation.screenshot_path
    result = driver.execute({"verb": "click", "element_id": "e1", "observation_id": "obs-1", "expected_active_app": "notepad.exe"})
    assert result["status"] == "ok"
    assert calls[0].headers["authorization"] == "Bearer secret"
    driver.close()


def test_remote_driver_rejects_remote_http():
    with pytest.raises(ValueError):
        RemoteWindowsDriver("http://192.168.1.10:18765", token="secret")
