from __future__ import annotations

import subprocess
import tempfile
import os
import time
import uuid
from pathlib import Path
from typing import Any

from ApplicationServices import (
    AXIsProcessTrusted,
    AXUIElementCopyAttributeValue,
    AXUIElementCreateApplication,
    kAXFocusedApplicationAttribute,
    kAXFocusedUIElementAttribute,
)
from Quartz import (
    CGEventCreateKeyboardEvent,
    CGEventCreateMouseEvent,
    CGEventCreateScrollWheelEvent,
    CGEventKeyboardSetUnicodeString,
    CGEventPost,
    kCGHIDEventTap,
    kCGMouseButtonLeft,
    kCGScrollEventUnitPixel,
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


class MacOSDriver:
    def __init__(self, enable_input: bool = False):
        self.enable_input = enable_input
        self._screenshots: set[str] = set()
        self._last_observation: Observation | None = None

    def capabilities(self) -> list[str]:
        return ["screenshot", "accessibility", "input"]

    def observe(self) -> Observation:
        handle = tempfile.NamedTemporaryFile(prefix="goalcua-frame-", suffix=".png", delete=False)
        handle.close()
        self._screenshots.add(handle.name)
        subprocess.run(["/usr/sbin/screencapture", "-x", handle.name], check=True)
        self._last_observation = Observation(
            observation_id=uuid.uuid4().hex,
            screenshot_path=handle.name,
            focused_element=self._focused_element(),
            active_app=self._active_app(),
        )
        return self._last_observation

    def execute(self, command: dict[str, Any]) -> dict[str, Any]:
        verb = command.get("verb")
        if not self.enable_input:
            return {"status": "blocked", "reason": "input is disabled; construct MacOSDriver(enable_input=True)"}
        if verb == "open":
            subprocess.run(["/usr/bin/open", str(command["target"])], check=True)
            return {"status": "ok"}
        observation = self._last_observation
        if observation is None or command.get("observation_id") != observation.observation_id:
            return {"status": "blocked", "reason": "command is not bound to the latest observation"}
        observed_app = observation.active_app
        expected_app = command.get("expected_active_app")
        current_app = self._active_app()
        if not observed_app or not expected_app or not current_app or not (observed_app == expected_app == current_app):
            return {"status": "blocked", "reason": "active application does not match the observation"}
        if not AXIsProcessTrusted():
            return {"status": "blocked", "reason": "Accessibility permission is required"}
        if verb == "click":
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
            app = AXUIElementCreateApplication(0)
            value = AXUIElementCopyAttributeValue(app, kAXFocusedApplicationAttribute)
            focused = AXUIElementCopyAttributeValue(value, kAXFocusedUIElementAttribute)
            return str(focused)
        except Exception:
            return None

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

    def __del__(self):
        self.close()
