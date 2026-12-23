from __future__ import annotations

import subprocess
import tempfile
import os
import time
import uuid
import ctypes
from pathlib import Path
from pathlib import PurePosixPath
from typing import Any

from ApplicationServices import (
    AXIsProcessTrusted,
    AXUIElementPerformAction,
    AXValueGetValue,
    AXUIElementCopyAttributeValue,
    AXUIElementCreateApplication,
    kAXChildrenAttribute,
    kAXHiddenAttribute,
    kAXPositionAttribute,
    kAXSizeAttribute,
    kAXWindowsAttribute,
    kAXValueCGPointType,
    kAXValueCGSizeType,
    kAXPressAction,
    kAXRoleAttribute,
    kAXTitleAttribute,
    kAXValueAttribute,
    kAXFocusedApplicationAttribute,
    kAXFocusedUIElementAttribute,
)
from AppKit import NSWorkspace
from Quartz import (
    CGEventCreateKeyboardEvent,
    CGEventCreateMouseEvent,
    CGEventCreateScrollWheelEvent,
    CGEventKeyboardSetUnicodeString,
    CGEventPost,
    kCGHIDEventTap,
    kCGMouseButtonLeft,
    kCGScrollEventUnitPixel,
    CGDisplayBounds,
    CGGetActiveDisplayList,
)

from .base import Driver, Observation

KEYCODES = {
    "return": 36,
    "tab": 48,
    "space": 49,
    "escape": 53,
    "left": 123,
    "right": 124,
    "down": 125,
    "up": 126,
}


def utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def intersection_ratio(element: tuple[float, float, float, float], container: tuple[float, float, float, float]) -> float:
    ex, ey, ew, eh = element
    cx, cy, cw, ch = container
    left = max(ex, cx)
    top = max(ey, cy)
    right = min(ex + ew, cx + cw)
    bottom = min(ey + eh, cy + ch)
    if right <= left or bottom <= top or ew <= 0 or eh <= 0:
        return 0.0
    return ((right - left) * (bottom - top)) / (ew * eh)


def visibility_ratio(
    element: tuple[float, float, float, float],
    window_bounds: tuple[float, float, float, float] | None,
    display_bounds: list[tuple[float, float, float, float]],
) -> float:
    if not window_bounds or not display_bounds:
        return 0.0
    window_ratio = intersection_ratio(element, window_bounds)
    display_ratio = max(intersection_ratio(element, display) for display in display_bounds)
    return min(window_ratio, display_ratio)


def _ax_bounds(element: Any) -> tuple[float, float, float, float] | None:
    position = AXUIElementCopyAttributeValue(element, kAXPositionAttribute)
    size = AXUIElementCopyAttributeValue(element, kAXSizeAttribute)
    if not position or not size:
        return None
    point = (ctypes.c_double * 2)()
    dimensions = (ctypes.c_double * 2)()
    if not AXValueGetValue(position, kAXValueCGPointType, point) or not AXValueGetValue(size, kAXValueCGSizeType, dimensions):
        return None
    return (float(point[0]), float(point[1]), float(dimensions[0]), float(dimensions[1]))


def _display_bounds() -> list[tuple[float, float, float, float]]:
    displays = (ctypes.c_uint32 * 32)()
    count = ctypes.c_uint32(0)
    if CGGetActiveDisplayList(32, displays, ctypes.byref(count)) != 0:
        return []
    return [tuple(CGDisplayBounds(displays[index])) for index in range(count.value)]


class MacOSDriver:
    platform = "darwin"

    def __init__(self, enable_input: bool = False):
        self.enable_input = enable_input
        self._screenshots: set[str] = set()
        self._last_observation: Observation | None = None
        self._element_map: dict[str, Any] = {}

    def capabilities(self) -> list[str]:
        return ["screenshot", "accessibility", "input"]

    def observe(self) -> Observation:
        handle = tempfile.NamedTemporaryFile(prefix="goalcua-frame-", suffix=".png", delete=False)
        handle.close()
        self._screenshots.add(handle.name)
        subprocess.run(["/usr/sbin/screencapture", "-x", handle.name], check=True)
        elements = self._ax_elements()
        self._last_observation = Observation(
            observation_id=uuid.uuid4().hex,
            screenshot_path=handle.name,
            focused_element=self._focused_element(),
            active_app=self._active_app(),
            elements=elements,
        )
        return self._last_observation

    def execute(self, command: dict[str, Any]) -> dict[str, Any]:
        verb = command.get("verb")
        if not self.enable_input:
            return {"status": "blocked", "reason": "input is disabled; construct MacOSDriver(enable_input=True)"}
        observation = self._last_observation
        if observation is None or command.get("observation_id") != observation.observation_id:
            return {"status": "blocked", "reason": "command is not bound to the latest observation"}
        observed_app = observation.active_app
        expected_app = command.get("expected_active_app")
        current_app = self._active_app()
        if not observed_app or not expected_app or not current_app or not (observed_app == expected_app == current_app):
            return {"status": "blocked", "reason": "active application does not match the observation"}
        if verb == "open":
            target = str(command["target"]).strip()
            if target.startswith("/"):
                pure = PurePosixPath(target)
                if pure.parent != PurePosixPath("/Applications") or pure.suffix.lower() != ".app" or ".." in pure.parts:
                    return {"status": "blocked", "reason": "open path is not a canonical /Applications app"}
            elif "/" in target or "://" in target:
                return {"status": "blocked", "reason": "open target must be an application name"}
            subprocess.run(["/usr/bin/open", target], check=True)
            return {"status": "ok"}
        if not AXIsProcessTrusted():
            return {"status": "blocked", "reason": "Accessibility permission is required"}
        if verb == "click":
            element_id = command.get("element_id")
            if element_id in self._element_map:
                result = AXUIElementPerformAction(self._element_map[element_id], kAXPressAction)
                if result == 0:
                    return {"status": "ok"}
            x, y = command["x"], command["y"]
            down = CGEventCreateMouseEvent(None, 1, (x, y), kCGMouseButtonLeft)
            up = CGEventCreateMouseEvent(None, 2, (x, y), kCGMouseButtonLeft)
            CGEventPost(kCGHIDEventTap, down)
            CGEventPost(kCGHIDEventTap, up)
            return {"status": "ok"}
        if verb == "type":
            for char in command["text"]:
                event = CGEventCreateKeyboardEvent(None, 0, True)
                CGEventKeyboardSetUnicodeString(event, utf16_length(char), char)
                CGEventPost(kCGHIDEventTap, event)
                up = CGEventCreateKeyboardEvent(None, 0, False)
                CGEventPost(kCGHIDEventTap, up)
            return {"status": "ok"}
        if verb == "press":
            key = command["key"].lower()
            code = KEYCODES.get(key)
            if code is None:
                return {"status": "error", "reason": f"unsupported key: {key}"}
            down = CGEventCreateKeyboardEvent(None, code, True)
            up = CGEventCreateKeyboardEvent(None, code, False)
            CGEventPost(kCGHIDEventTap, down)
            CGEventPost(kCGHIDEventTap, up)
            return {"status": "ok"}
        if verb == "scroll":
            event = CGEventCreateScrollWheelEvent(None, kCGScrollEventUnitPixel, 2, command.get("dy", 0), command.get("dx", 0))
            CGEventPost(kCGHIDEventTap, event)
            return {"status": "ok"}
        return {"status": "error", "reason": f"unsupported command: {verb}"}

    def _focused_element(self) -> str | None:
        try:
            pid = NSWorkspace.sharedWorkspace().frontmostApplication().processIdentifier()
            focused = AXUIElementCopyAttributeValue(AXUIElementCreateApplication(pid), kAXFocusedUIElementAttribute)
            title = AXUIElementCopyAttributeValue(focused, kAXTitleAttribute) if focused else None
            return str(title or focused)
        except Exception:
            return None

    def _ax_elements(self) -> list[dict[str, Any]]:
        elements: list[dict[str, Any]] = []
        self._element_map = {}
        try:
            pid = NSWorkspace.sharedWorkspace().frontmostApplication().processIdentifier()
            root = AXUIElementCreateApplication(pid)
        except Exception:
            return elements
        displays = _display_bounds()
        windows = AXUIElementCopyAttributeValue(root, kAXWindowsAttribute) or []
        queue = []
        for window in list(windows)[:20]:
            queue.append((window, 0, _ax_bounds(window)))
        if not queue:
            queue.append((root, 0, None))
        while queue and len(elements) < 500:
            element, depth, window_bounds = queue.pop(0)
            try:
                role = AXUIElementCopyAttributeValue(element, kAXRoleAttribute)
                title = AXUIElementCopyAttributeValue(element, kAXTitleAttribute)
                value = AXUIElementCopyAttributeValue(element, kAXValueAttribute)
                hidden = AXUIElementCopyAttributeValue(element, kAXHiddenAttribute)
                bounds = _ax_bounds(element)
                visible_ratio = 0.0
                if bounds and not hidden:
                    visible_ratio = visibility_ratio(bounds, window_bounds, displays)
                name = str(title or value or role or "")
                if role or title or value:
                    element_id = f"ax-{uuid.uuid4().hex}"
                    self._element_map[element_id] = element
                    elements.append({
                        "id": element_id,
                        "name": name,
                        "role": str(role or ""),
                        "bounds": list(bounds) if bounds else None,
                        "visible": visible_ratio > 0.0,
                        "visible_ratio": visible_ratio,
                    })
                if depth < 20:
                    children = AXUIElementCopyAttributeValue(element, kAXChildrenAttribute) or []
                    queue.extend((child, depth + 1, window_bounds) for child in list(children)[:100])
            except Exception:
                continue
        return elements

    def _active_app(self) -> str | None:
        try:
            result = subprocess.run(
                ["/usr/bin/osascript", "-e", 'tell application "System Events" to get name of first application process whose frontmost is true'],
                capture_output=True,
                text=True,
                check=True,
            )
            return result.stdout.strip()
        except Exception:
            return None

    def close(self) -> None:
        for path in list(self._screenshots):
            try:
                os.unlink(path)
            except FileNotFoundError:
                pass
        self._screenshots.clear()
        self._last_observation = None
        self._element_map = {}

    def __del__(self):
        self.close()
