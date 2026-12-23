from __future__ import annotations

import tempfile
import uuid
import os
from typing import Any, Protocol
from urllib.parse import urlparse

from .base import Driver, Observation


class BrowserBackend(Protocol):
    def active_page(self) -> dict[str, Any]: ...
    def get_elements(self) -> list[dict[str, Any]]: ...
    def screenshot(self, path: str) -> None: ...
    def send_command(self, command: dict[str, Any]) -> dict[str, Any]: ...
    def close(self) -> None: ...


class BrowserDriver:
    platform = "browser"

    def __init__(self, backend: BrowserBackend | None = None, enable_input: bool = False):
        self.enable_input = enable_input
        self.backend = backend or NativeBrowserBackend()
        self._last_observation: Observation | None = None
        self._screenshots: set[str] = set()

    def capabilities(self) -> list[str]:
        return ["browser", "dom", "screenshot", "input"]

    def observe(self) -> Observation:
        active = self.backend.active_page()
        handle = tempfile.NamedTemporaryFile(prefix="goalcua-browser-", suffix=".png", delete=False)
        handle.close()
        self._screenshots.add(handle.name)
        self.backend.screenshot(handle.name)
        elements = self.backend.get_elements()
        self._last_observation = Observation(
            observation_id=uuid.uuid4().hex,
            screenshot_path=handle.name,
            active_app=active.get("url"),
            focused_element=active.get("title"),
            elements=elements,
            metadata={"url": active.get("url"), "title": active.get("title")},
        )
        return self._last_observation

    def execute(self, command: dict[str, Any]) -> dict[str, Any]:
        if not self.enable_input:
            return {"status": "blocked", "reason": "input is disabled; construct BrowserDriver(enable_input=True)"}
        observation = self._last_observation
        if observation is None or command.get("observation_id") != observation.observation_id:
            return {"status": "blocked", "reason": "command is not bound to the latest observation"}
        active = self.backend.active_page()
        if active.get("url") != observation.metadata.get("url"):
            return {"status": "blocked", "reason": "page URL changed after observation"}
        if str(active.get("url", "")).lower() != str(command.get("expected_active_app", "")).lower():
            return {"status": "blocked", "reason": "active page does not match the observation"}
        verb = command.get("verb")
        if verb == "open":
            target = str(command.get("target", "")).strip()
            parsed = urlparse(target)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                return {"status": "blocked", "reason": "open target must be an HTTP(S) URL"}
        return self.backend.send_command(command)

    def close(self) -> None:
        for path in list(self._screenshots):
            try:
                os.unlink(path)
            except FileNotFoundError:
                pass
        self._screenshots.clear()
        self._last_observation = None
        self.backend.close()

    def __del__(self):
        self.close()


class NativeBrowserBackend:
    def __init__(self, cdp_url: str | None = None, headless: bool = True, browser: str = "chromium", executable_path: str | None = None):
        self.cdp_url = cdp_url
        self.headless = headless
        self.browser_name = browser
        self.executable_path = executable_path
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None
        self._locators: dict[str, Any] = {}

    def _ensure_page(self):
        if self._page is not None:
            return self._page
        from playwright.sync_api import sync_playwright

        self._playwright = sync_playwright().start()
        browser_type = getattr(self._playwright, self.browser_name)
        if self.cdp_url:
            self._browser = browser_type.connect_over_cdp(self.cdp_url)
        else:
            self._browser = browser_type.launch(headless=self.headless, executable_path=self.executable_path)
        contexts = self._browser.contexts
        self._context = contexts[0] if contexts else self._browser.new_context()
        pages = self._context.pages
        self._page = pages[0] if pages else self._context.new_page()
        return self._page

    def active_page(self) -> dict[str, Any]:
        page = self._ensure_page()
        return {"url": page.url, "title": page.title()}

    def get_elements(self) -> list[dict[str, Any]]:
        page = self._ensure_page()
        locator = page.locator("button, a, input, textarea, select, [role=button]")
        count = min(locator.count(), 200)
        elements: list[dict[str, Any]] = []
        self._locators = {}
        viewport = page.evaluate("() => ({width: innerWidth, height: innerHeight})")
        for index in range(count):
            item = locator.nth(index).element_handle()
            if item is None:
                continue
            try:
                name = (
                    item.get_attribute("aria-label")
                    or item.inner_text()
                    or item.get_attribute("placeholder")
                    or item.get_attribute("name")
                    or item.get_attribute("id")
                    or ""
                )
                role = item.get_attribute("role") or item.evaluate("element => element.tagName.toLowerCase()")
                box = item.bounding_box()
                bounds = [box["x"], box["y"], box["width"], box["height"]] if box else None
                ratio = _visible_ratio(bounds, viewport, item.is_visible())
                element_id = f"browser-{index}"
                self._locators[element_id] = item
                elements.append(
                    {
                        "id": element_id,
                        "name": str(name),
                        "role": str(role),
                        "bounds": bounds,
                        "visible": ratio > 0,
                        "visible_ratio": ratio,
                    }
                )
            except Exception:
                continue
        return elements

    def screenshot(self, path: str) -> None:
        self._ensure_page().screenshot(path=path, full_page=False)

    def send_command(self, command: dict[str, Any]) -> dict[str, Any]:
        page = self._ensure_page()
        verb = command.get("verb")
        if verb == "open":
            page.goto(str(command["target"]))
        elif verb == "click":
            self._locators[str(command["element_id"])].click()
        elif verb == "type":
            self._locators[str(command["element_id"])].fill(str(command.get("text", "")))
        elif verb == "press":
            page.keyboard.press(str(command.get("key", "")))
        elif verb == "scroll":
            page.mouse.wheel(0, int(command.get("dy", 0)))
        else:
            return {"status": "error", "reason": f"unsupported command: {verb}"}
        return {"status": "ok"}

    def close(self) -> None:
        try:
            if self._browser is not None:
                self._browser.close()
        finally:
            self._browser = None
            self._context = None
            self._page = None
            self._locators = {}
            if self._playwright is not None:
                self._playwright.stop()
                self._playwright = None


def _visible_ratio(bounds: list[float] | None, viewport: dict[str, float], is_visible: bool) -> float:
    if not is_visible or not bounds:
        return 0.0
    x, y, width, height = bounds
    if width <= 0 or height <= 0:
        return 0.0
    left, top = max(x, 0), max(y, 0)
    right, bottom = min(x + width, viewport["width"]), min(y + height, viewport["height"])
    if right <= left or bottom <= top:
        return 0.0
    return ((right - left) * (bottom - top)) / (width * height)
