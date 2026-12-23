from __future__ import annotations

import ctypes
import ntpath
import os
import tempfile
import uuid
from pathlib import Path
from typing import Any, Protocol

from .base import Driver, Observation


class WindowsBackend(Protocol):
    def active_window(self) -> dict[str, Any]: ...
    def get_elements(self, hwnd: int) -> list[dict[str, Any]]: ...
    def screenshot(self, path: str, bounds: tuple[int, int, int, int] | None = None) -> None: ...
    def send_command(self, command: dict[str, Any]) -> dict[str, Any]: ...


class WindowsDriver:
    platform = "win32"

    def __init__(self, backend: WindowsBackend | None = None, enable_input: bool = False):
        self.enable_input = enable_input
        self.backend = backend or NativeWindowsBackend()
        self._last_observation: Observation | None = None
        self._screenshots: set[str] = set()
        self._element_bounds: dict[str, tuple[float, float, float, float]] = {}

    def capabilities(self) -> list[str]:
        return ["screenshot", "uiautomation", "input"]

    def observe(self) -> Observation:
        active = self.backend.active_window()
        handle = tempfile.NamedTemporaryFile(prefix="goalcua-win-", suffix=".png", delete=False)
        handle.close()
        self._screenshots.add(handle.name)
        try:
            self.backend.screenshot(handle.name, active.get("bounds"))
            elements = self.backend.get_elements(int(active["hwnd"]))
        except Exception:
            self.discard_screenshot(handle.name)
            raise
        self._element_bounds = {item["id"]: tuple(item["bounds"]) for item in elements if item.get("bounds")}
        self._last_observation = Observation(
            observation_id=uuid.uuid4().hex,
            screenshot_path=handle.name,
            active_app=active.get("exe"),
            focused_element=active.get("title"),
            elements=elements,
            metadata={"hwnd": active.get("hwnd"), "window_title": active.get("title"), "window_bounds": active.get("bounds"), "exe_path": active.get("exe_path")},
        )
        return self._last_observation

    def execute(self, command: dict[str, Any]) -> dict[str, Any]:
        if not self.enable_input:
            return {"status": "blocked", "reason": "input is disabled; construct WindowsDriver(enable_input=True)"}
        observation = self._last_observation
        if observation is None or command.get("observation_id") != observation.observation_id:
            return {"status": "blocked", "reason": "command is not bound to the latest observation"}
        active = self.backend.active_window()
        if int(active.get("hwnd", -1)) != int(observation.metadata.get("hwnd", -2)):
            return {"status": "blocked", "reason": "foreground window changed after observation"}
        if str(active.get("exe", "")).lower() != str(command.get("expected_active_app", "")).lower():
            return {"status": "blocked", "reason": "active application does not match the observation"}
        expected_path = command.get("expected_active_app_path")
        if expected_path and str(active.get("exe_path", "")).lower() != str(expected_path).lower():
            return {"status": "blocked", "reason": "active application path does not match the observation"}
        verb = command.get("verb")
        if verb == "open":
            target = str(command.get("target", "")).strip()
            if "://" in target or not target.lower().endswith(".exe"):
                return {"status": "blocked", "reason": "open target must be a Windows executable"}
            os.startfile(target)
            return {"status": "ok"}
        if verb == "click" and command.get("element_id") in self._element_bounds:
            x, y, width, height = self._element_bounds[command["element_id"]]
            command = dict(command, x=x + width / 2, y=y + height / 2)
        return self.backend.send_command(command)

    def close(self) -> None:
        for path in list(self._screenshots):
            try:
                os.unlink(path)
            except FileNotFoundError:
                pass
        self._screenshots.clear()
        self._last_observation = None
        self._element_bounds.clear()

    def discard_screenshot(self, path: str | None) -> None:
        if not path:
            return
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass
        self._screenshots.discard(path)

    def __del__(self):
        self.close()


class NativeWindowsBackend:
    def active_window(self) -> dict[str, Any]:
        import ctypes
        from ctypes import wintypes

        import win32gui
        import win32api
        import win32process

        hwnd = win32gui.GetForegroundWindow()
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        process = win32api.OpenProcess(0x1000, False, pid)
        try:
            kernel32 = ctypes.windll.kernel32
            kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
            kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
            buffer = ctypes.create_unicode_buffer(32768)
            size = wintypes.DWORD(len(buffer))
            if not kernel32.QueryFullProcessImageNameW(wintypes.HANDLE(int(process)), 0, buffer, ctypes.byref(size)):
                raise ctypes.WinError(ctypes.get_last_error())
            exe = buffer.value
        finally:
            win32api.CloseHandle(process)
        return {
            "hwnd": hwnd,
            "exe": ntpath.basename(exe),
            "exe_path": exe,
            "title": win32gui.GetWindowText(hwnd),
            "bounds": win32gui.GetWindowRect(hwnd),
        }

    def get_elements(self, hwnd: int) -> list[dict[str, Any]]:
        import uiautomation
        import win32api
        import win32gui

        window_bounds = win32gui.GetWindowRect(hwnd)
        screen = (
            win32api.GetSystemMetrics(76),
            win32api.GetSystemMetrics(77),
            win32api.GetSystemMetrics(78),
            win32api.GetSystemMetrics(79),
        )
        root = uiautomation.ControlFromHandle(hwnd)
        elements: list[dict[str, Any]] = []
        queue = [(root, 0)]
        while queue and len(elements) < 500:
            control, depth = queue.pop(0)
            try:
                name = control.Name or control.ControlTypeName or ""
                role = str(control.ControlTypeName or "")
            except Exception:
                name, role = "", ""
            try:
                rect = control.BoundingRectangle
                bounds = (rect.left, rect.top, rect.width, rect.height)
                ratio = _intersection_ratio(bounds, window_bounds, screen)
            except Exception:
                bounds, ratio = None, 0.0
            if name or role:
                element_id = f"win-{uuid.uuid4().hex}"
                element = {
                    "id": element_id,
                    "name": str(name),
                    "role": role,
                    "bounds": list(bounds) if bounds else None,
                    "visible": ratio > 0,
                    "visible_ratio": ratio,
                }
                if "document" in role.lower() or "edit" in role.lower():
                    try:
                        value = control.GetValuePattern().Value
                        if value:
                            element["value"] = str(value)
                    except Exception:
                        pass
                elements.append(element)
            if depth < 20:
                try:
                    queue.extend((child, depth + 1) for child in list(control.GetChildren())[:100])
                except Exception:
                    continue
        return elements

    def screenshot(self, path: str, bounds: tuple[int, int, int, int] | None = None) -> None:
        import mss

        with mss.mss() as capture:
            if bounds:
                left, top, right, bottom = bounds
                image = capture.grab({"left": left, "top": top, "width": right - left, "height": bottom - top})
                mss.tools.to_png(image.rgb, image.size, output=path)
            else:
                capture.shot(output=path)

    def send_command(self, command: dict[str, Any]) -> dict[str, Any]:
        verb = command.get("verb")
        if verb == "click":
            _click(command["x"], command["y"])
        elif verb == "type":
            _type_text(command.get("text", ""))
        elif verb == "press":
            _press_key(command.get("key", ""))
        elif verb == "scroll":
            _scroll(command.get("dy", 0))
        else:
            return {"status": "error", "reason": f"unsupported command: {verb}"}
        return {"status": "ok"}


def _intersection_ratio(element, window, screen) -> float:
    ex, ey, ew, eh = element
    wx, wy, ww, wh = window
    sx, sy, sw, sh = screen
    ww = ww - wx
    wh = wh - wy
    left, top = max(ex, wx, sx), max(ey, wy, sy)
    right, bottom = min(ex + ew, wx + ww, sx + sw), min(ey + eh, wy + wh, sy + sh)
    if right <= left or bottom <= top or ew <= 0 or eh <= 0:
        return 0.0
    return ((right - left) * (bottom - top)) / (ew * eh)


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", ctypes.c_uint), ("dwFlags", ctypes.c_uint), ("time", ctypes.c_uint), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort), ("dwFlags", ctypes.c_uint), ("time", ctypes.c_uint), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_uint), ("union", INPUTUNION)]


def _send_input(*inputs: INPUT) -> None:
    array = (INPUT * len(inputs))(*inputs)
    sent = ctypes.windll.user32.SendInput(len(array), array, ctypes.sizeof(INPUT))
    if sent != len(array):
        raise RuntimeError("SendInput failed")


def _click(x: float, y: float) -> None:
    if not ctypes.windll.user32.SetCursorPos(int(x), int(y)):
        raise RuntimeError("SetCursorPos failed")
    down = INPUT(type=0, union=INPUTUNION(mi=MOUSEINPUT(0, 0, 0, 0x0002, 0, None)))
    up = INPUT(type=0, union=INPUTUNION(mi=MOUSEINPUT(0, 0, 0, 0x0004, 0, None)))
    _send_input(down, up)


def _type_text(text: str) -> None:
    for char in text:
        encoded = char.encode("utf-16-le")
        for index in range(0, len(encoded), 2):
            unit = int.from_bytes(encoded[index : index + 2], "little")
            down = INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(0, unit, 0x0004, 0, None)))
            up = INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(0, unit, 0x0004 | 0x0002, 0, None)))
            _send_input(down, up)


def _press_key(key: str) -> None:
    codes = {"return": 0x0D, "tab": 0x09, "space": 0x20, "escape": 0x1B, "left": 0x25, "right": 0x27, "down": 0x28, "up": 0x26}
    code = codes.get(key.lower())
    if code is None:
        raise ValueError(f"unsupported key: {key}")
    down = INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, 0, 0, None)))
    up = INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, 0x0002, 0, None)))
    _send_input(down, up)


def _scroll(delta: int) -> None:
    event = INPUT(type=0, union=INPUTUNION(mi=MOUSEINPUT(0, 0, int(delta) * 120, 0x0800, 0, None)))
    _send_input(event)
