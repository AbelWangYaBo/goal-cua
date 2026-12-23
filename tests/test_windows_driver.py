import ctypes
import sys
import types

from goalcua.drivers.windows import NativeWindowsBackend, WindowsDriver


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


def test_native_windows_backend_uses_supported_process_api(monkeypatch):
    win32gui = types.ModuleType("win32gui")
    win32gui.GetForegroundWindow = lambda: 123
    win32gui.GetWindowText = lambda hwnd: "Untitled - Notepad"
    win32gui.GetWindowRect = lambda hwnd: (0, 0, 800, 600)
    win32process = types.ModuleType("win32process")
    win32process.GetWindowThreadProcessId = lambda hwnd: (1, 42)
    win32api = types.ModuleType("win32api")

    class Handle:
        def __int__(self):
            return 99

    closed = []
    win32api.OpenProcess = lambda access, inherit, pid: Handle()
    win32api.CloseHandle = lambda handle: closed.append(int(handle))
    monkeypatch.setitem(sys.modules, "win32gui", win32gui)
    monkeypatch.setitem(sys.modules, "win32process", win32process)
    monkeypatch.setitem(sys.modules, "win32api", win32api)

    class Kernel32:
        class Query:
            argtypes = None
            restype = None

            def __call__(self, handle, flags, buffer, size):
                assert int(handle.value) == 99
                buffer.value = r"C:\Windows\System32\notepad.exe"
                return 1

        QueryFullProcessImageNameW = Query()

    monkeypatch.setattr(ctypes, "windll", types.SimpleNamespace(kernel32=Kernel32()), raising=False)
    active = NativeWindowsBackend().active_window()
    assert active["exe"] == "notepad.exe"
    assert active["exe_path"] == r"C:\Windows\System32\notepad.exe"
    assert closed == [99]
