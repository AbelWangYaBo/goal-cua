from __future__ import annotations

import argparse
import hashlib
import json
import sys
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .drivers.base import Observation
from .windows_smoke import save_observation

PRODUCT_FIELDS = ("name", "price", "source", "summary")
REQUIRED_STEP_FIELDS = ("observation_id", "action", "result", "evidence")
_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class ScenarioError(RuntimeError):
    """Raised when a cross-app scenario step cannot be completed."""


@dataclass(frozen=True)
class ScenarioStep:
    kind: str
    actor: str
    name: str
    description: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"kind": self.kind, "actor": self.actor, "name": self.name, "description": self.description}


@dataclass(frozen=True)
class Scenario:
    goal: str
    apps: tuple[str, ...]
    steps: tuple[ScenarioStep, ...]
    expected_artifacts: tuple[str, ...]
    verification: dict[str, Any] = field(default_factory=dict)
    scenario_id: str = "cross-app-research"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.scenario_id,
            "goal": self.goal,
            "apps": list(self.apps),
            "steps": [step.to_dict() for step in self.steps],
            "expected_artifacts": list(self.expected_artifacts),
            "verification": dict(self.verification),
        }


CROSS_APP_GOAL = (
    "Read the three products from the local research fixture, then open Notepad and write a "
    "structured research brief containing each product's name, price and source URL."
)

CROSS_APP_STEPS = (
    ScenarioStep("observe", "browser", "observe-fixture", "Open the local fixture URL in the browser and observe the rendered page"),
    ScenarioStep("extract", "browser", "extract-products", "Extract name, price, source URL and summary from every [data-product] card"),
    ScenarioStep("open_app", "windows", "open-notepad", "Launch Notepad and observe its window"),
    ScenarioStep("write_artifact", "windows", "write-brief", "Focus the Notepad editor and type the structured research brief"),
    ScenarioStep("verify", "runner", "verify-outputs", "Deterministically verify the brief, extracted products and trace"),
)

CROSS_APP_EXPECTED_ARTIFACTS = (
    "brief.txt",
    "trace.json",
    "summary.json",
    "01-browser-open.png",
    "02-browser-extract.json",
    "03-windows-open.png",
    "04-windows-final.png",
)

CROSS_APP_RESEARCH = Scenario(
    goal=CROSS_APP_GOAL,
    apps=("browser", "windows:notepad.exe"),
    steps=CROSS_APP_STEPS,
    expected_artifacts=CROSS_APP_EXPECTED_ARTIFACTS,
    verification={
        "expected_product_count": 3,
        "brief_contains": ["name", "price", "source"],
        "browser_extraction_matches_fixture": True,
        "ui_must_contain_brief": True,
        "trace_must_include_all_steps": True,
    },
)

EXTRACT_PRODUCTS_SCRIPT = """
() => Array.from(document.querySelectorAll('[data-product]')).map((card) => {
  const pick = (field) => {
    const node = card.querySelector('[data-field="' + field + '"]');
    if (!node) return '';
    if (field === 'source') {
      return (node.getAttribute('href') || node.textContent || '').trim();
    }
    return (node.textContent || '').trim();
  };
  return {name: pick('name'), price: pick('price'), source: pick('source'), summary: pick('summary')};
})
"""


def _collapse_ws(text: Any) -> str:
    return " ".join(str(text).split())


def normalize_product(product: dict[str, Any]) -> dict[str, str]:
    return {field: _collapse_ws(product.get(field, "")) for field in PRODUCT_FIELDS}


def normalize_products(products: Iterable[dict[str, Any]]) -> list[dict[str, str]]:
    return [normalize_product(product) for product in products]


class ProductFixtureParser(HTMLParser):
    """Parse product cards marked with data-product / data-field attributes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.products: list[dict[str, str]] = []
        self._card: dict[str, str] | None = None
        self._card_depth = 0
        self._depth = 0
        self._field: str | None = None
        self._field_depth = 0
        self._field_parts: list[str] = []
        self._field_href: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _VOID_TAGS:
            return
        self._depth += 1
        attributes = {key: value or "" for key, value in attrs}
        if "data-product" in attributes and self._card is None:
            self._card = {field_name: "" for field_name in PRODUCT_FIELDS}
            self._card_depth = self._depth
            return
        if self._card is not None and "data-field" in attributes and self._field is None:
            name = attributes["data-field"].strip()
            if name in PRODUCT_FIELDS:
                self._field = name
                self._field_depth = self._depth
                self._field_parts = []
                self._field_href = attributes.get("href") or None

    def handle_data(self, data: str) -> None:
        if self._field is not None:
            self._field_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in _VOID_TAGS:
            return
        if self._field is not None and self._depth == self._field_depth:
            if self._field == "source" and self._field_href:
                value = self._field_href.strip()
            else:
                value = _collapse_ws("".join(self._field_parts))
            if self._card is not None:
                self._card[self._field] = value
            self._field = None
            self._field_parts = []
            self._field_href = None
        if self._card is not None and self._field is None and self._depth == self._card_depth:
            self.products.append(self._card)
            self._card = None
        self._depth -= 1


def parse_fixture_products(html: str) -> list[dict[str, str]]:
    parser = ProductFixtureParser()
    parser.feed(html)
    parser.close()
    return normalize_products(parser.products)


def extract_products(driver: Any) -> list[dict[str, str]]:
    """Extract product records from a browser driver's current page."""

    backend = getattr(driver, "backend", None)
    if backend is None:
        raise ScenarioError("browser driver has no backend to extract products from")
    extractor = getattr(backend, "extract_products", None)
    if callable(extractor):
        return normalize_products(extractor())
    ensure_page = getattr(backend, "_ensure_page", None)
    if callable(ensure_page):
        page = ensure_page()
        return normalize_products(page.evaluate(EXTRACT_PRODUCTS_SCRIPT))
    raise ScenarioError("browser backend does not support product extraction")


def build_brief(goal: str, products: list[dict[str, Any]]) -> str:
    lines = ["GoalCUA Cross-App Research Brief", "================================", f"Goal: {goal}", ""]
    for index, raw in enumerate(products, 1):
        product = normalize_product(raw)
        lines.extend(
            [
                f"{index}. {product['name']}",
                f"   Price: {product['price']}",
                f"   Source: {product['source']}",
                f"   Summary: {product['summary']}",
                "",
            ]
        )
    lines.append(f"Total products: {len(products)}")
    return "\n".join(lines) + "\n"


def _check(name: str, passed: bool, detail: Any = None) -> dict[str, Any]:
    entry: dict[str, Any] = {"name": name, "passed": bool(passed)}
    if detail is not None:
        entry["detail"] = detail
    return entry


def _normalize_newlines(text: str) -> str:
    return str(text).replace("\r\n", "\n").replace("\r", "\n")


def _observation_text(observation: Any) -> str:
    if isinstance(observation, Observation):
        data: dict[str, Any] = {
            "focused_element": observation.focused_element,
            "elements": observation.elements,
            "metadata": observation.metadata,
        }
    elif isinstance(observation, dict):
        data = observation
    else:
        return ""
    parts: list[str] = []
    focused = data.get("focused_element")
    if isinstance(focused, str) and focused:
        parts.append(focused)
    metadata = data.get("metadata")
    if isinstance(metadata, dict) and isinstance(metadata.get("window_title"), str):
        parts.append(metadata["window_title"])
    if isinstance(data.get("window_title"), str):
        parts.append(data["window_title"])
    for element in data.get("elements") or []:
        if isinstance(element, dict):
            for key in ("name", "value", "text"):
                value = element.get(key)
                if isinstance(value, str) and value:
                    parts.append(value)
    return _normalize_newlines("\n".join(parts))


def ui_contains_brief(brief_text: str, ui_text: str) -> bool:
    expected = _normalize_newlines(brief_text).strip()
    actual = _normalize_newlines(ui_text)
    if not expected or not actual:
        return False
    if expected in actual:
        return True
    compact_expected = "".join(expected.split())
    compact_actual = "".join(actual.split())
    if compact_expected and compact_expected in compact_actual:
        return True
    lines = [line.strip() for line in expected.splitlines() if line.strip()]
    return bool(lines) and all(line in actual for line in lines)


def validate_trace(trace: dict[str, Any], scenario: Scenario) -> dict[str, Any]:
    steps = trace.get("steps") if isinstance(trace.get("steps"), list) else []
    required = [step.kind for step in scenario.steps]
    present = [str(step.get("kind")) for step in steps if isinstance(step, dict)]
    missing = [kind for kind in required if kind not in present]
    order_ok = present == required
    invalid: list[dict[str, Any]] = []
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            invalid.append({"index": index, "reason": "step is not an object"})
            continue
        absent = [name for name in REQUIRED_STEP_FIELDS if name not in step]
        if absent:
            invalid.append({"index": index, "kind": step.get("kind"), "missing_fields": absent})
        elif not (
            isinstance(step.get("action"), dict)
            and isinstance(step.get("result"), dict)
            and isinstance(step.get("evidence"), dict)
        ):
            invalid.append({"index": index, "kind": step.get("kind"), "reason": "action/result/evidence must be objects"})
        elif not step.get("observation_id"):
            invalid.append({"index": index, "kind": step.get("kind"), "reason": "observation_id must not be empty"})
    valid = bool(steps) and not missing and not invalid and order_ok
    return {
        "valid": valid,
        "required_steps": required,
        "step_kinds": present,
        "missing_steps": missing,
        "order_ok": order_ok,
        "invalid_steps": invalid,
    }


def _core_checks(
    scenario: Scenario,
    extracted_products: list[dict[str, Any]],
    expected_products: list[dict[str, Any]],
    brief_text: str,
    brief_file_text: str,
    ui_text: str,
) -> list[dict[str, Any]]:
    extracted = normalize_products(extracted_products)
    expected = normalize_products(expected_products)
    count = int(scenario.verification.get("expected_product_count", len(expected)))
    checks = [
        _check(
            "browser_extraction_count",
            len(extracted) == count,
            {"expected": count, "actual": len(extracted)},
        ),
        _check(
            "browser_matches_fixture",
            bool(expected) and extracted == expected,
            {"extracted": extracted, "expected": expected},
        ),
    ]
    field_check_names = (
        ("name", "brief_contains_product_names"),
        ("price", "brief_contains_prices"),
        ("source", "brief_contains_source_urls"),
    )
    for field_name, check_name in field_check_names:
        values = [product[field_name] for product in expected if product[field_name]]
        missing = [value for value in values if value not in brief_text]
        checks.append(
            _check(
                check_name,
                len(values) == count and not missing,
                {"expected": count, "found": len(values) - len(missing), "missing": missing},
            )
        )
    checks.append(
        _check(
            "brief_artifact_saved",
            bool(brief_file_text) and brief_file_text == brief_text,
            {"chars": len(brief_file_text)},
        )
    )
    checks.append(
        _check(
            "ui_contains_brief",
            ui_contains_brief(brief_text, ui_text),
            {"ui_chars": len(ui_text)},
        )
    )
    return checks


class CrossAppGoalRunner:
    """Orchestrate BrowserDriver and WindowsDriver through a cross-app Goal scenario."""

    def __init__(
        self,
        scenario: Scenario,
        browser: Any,
        windows: Any,
        output: str | Path,
        fixture_url: str,
        expected_products: list[dict[str, Any]] | None = None,
        *,
        sleep: Callable[[float], None] = time.sleep,
        wait_timeout: float = 15.0,
        notepad_target: str = "notepad.exe",
        settle_seconds: float = 0.8,
        poll_interval: float = 0.2,
        ui_timeout: float = 10.0,
        type_chunk_size: int = 8,
        type_interval: float = 0.03,
    ) -> None:
        self.scenario = scenario
        self.browser = browser
        self.windows = windows
        self.output = Path(output)
        self.fixture_url = fixture_url
        self.expected_products = normalize_products(expected_products or [])
        self.sleep = sleep
        self.wait_timeout = wait_timeout
        self.notepad_target = notepad_target
        self.settle_seconds = settle_seconds
        self.poll_interval = poll_interval
        self.ui_timeout = max(0.0, float(ui_timeout))
        self.type_chunk_size = max(1, int(type_chunk_size))
        self.type_interval = max(0.0, float(type_interval))

    def run(self) -> dict[str, Any]:
        self.output.mkdir(parents=True, exist_ok=True)
        trace: dict[str, Any] = {
            "scenario": self.scenario.to_dict(),
            "fixture_url": self.fixture_url,
            "status": "running",
            "steps": [],
            "extracted_products": [],
            "artifacts": {},
            "verification": {},
        }
        error: str | None = None
        products: list[dict[str, str]] = []
        brief_text = ""
        final_observation: Observation | None = None
        try:
            observed_browser = self._observe_browser(trace)
            products = self._extract(trace, observed_browser)
            trace["extracted_products"] = products
            brief_text = build_brief(self.scenario.goal, products)
            trace["brief"] = self._brief_meta(brief_text)
            (self.output / "brief.txt").write_text(brief_text, encoding="utf-8")
            notepad_observation = self._open_notepad(trace)
            final_observation = self._write_brief(trace, notepad_observation, brief_text)
        except Exception as exc:  # keep writing trace/summary for failed runs
            error = f"{type(exc).__name__}: {exc}"
            trace["error"] = error
            if not brief_text:
                brief_text = build_brief(self.scenario.goal, products)
            if not trace.get("brief"):
                trace["brief"] = self._brief_meta(brief_text)
            brief_path = self.output / "brief.txt"
            if not brief_path.exists():
                brief_path.write_text(brief_text, encoding="utf-8")
        return self._finalize(
            trace,
            error=error,
            final_observation=final_observation,
            products=products,
            brief_text=brief_text,
        )

    def _definition(self, kind: str) -> ScenarioStep:
        for step in self.scenario.steps:
            if step.kind == kind:
                return step
        return ScenarioStep(kind, "runner", kind)

    def _brief_meta(self, brief_text: str) -> dict[str, Any]:
        return {
            "path": "brief.txt",
            "sha256": hashlib.sha256(brief_text.encode("utf-8")).hexdigest(),
            "chars": len(brief_text),
        }

    def _record_step(
        self,
        trace: dict[str, Any],
        *,
        kind: str,
        observation_id: str | None,
        action: dict[str, Any],
        result: dict[str, Any],
        evidence: dict[str, Any],
        actor: str | None = None,
        name: str | None = None,
    ) -> dict[str, Any]:
        definition = self._definition(kind)
        step = {
            "index": len(trace["steps"]) + 1,
            "kind": kind,
            "name": name or definition.name,
            "actor": actor or definition.actor,
            "observation_id": observation_id,
            "action": action,
            "result": result,
            "evidence": evidence,
        }
        trace["steps"].append(step)
        return step

    def _wait_browser_loaded(self) -> None:
        backend = getattr(self.browser, "backend", None)
        wait_loaded = getattr(backend, "wait_loaded", None)
        if callable(wait_loaded):
            wait_loaded()
            return
        ensure_page = getattr(backend, "_ensure_page", None)
        if callable(ensure_page):
            try:
                ensure_page().wait_for_load_state("domcontentloaded")
            except Exception:
                pass

    def _observe_browser(self, trace: dict[str, Any]) -> Observation:
        initial = self.browser.observe()
        open_command = {
            "verb": "open",
            "target": self.fixture_url,
            "observation_id": initial.observation_id,
            "expected_active_app": initial.active_app,
        }
        opened = self.browser.execute(open_command)
        if not isinstance(opened, dict) or opened.get("status") != "ok":
            raise ScenarioError(f"browser open failed: {opened}")
        self._wait_browser_loaded()
        observed = self.browser.observe()
        save_observation(self.output, "01-browser-open", observed)
        result = {
            "status": "ok",
            "open_status": opened.get("status"),
            "active_app": observed.active_app,
            "title": observed.focused_element,
            "element_count": len(observed.elements),
        }
        evidence = {
            "screenshot": "01-browser-open.png",
            "observation": "01-browser-open.json",
            "url": observed.metadata.get("url", observed.active_app),
            "title": observed.focused_element,
            "initial_observation_id": initial.observation_id,
        }
        self._record_step(
            trace,
            kind="observe",
            observation_id=observed.observation_id,
            action={"verb": "observe", "app": "browser", "open": open_command},
            result=result,
            evidence=evidence,
        )
        return observed

    def _extract(self, trace: dict[str, Any], observed: Observation) -> list[dict[str, str]]:
        products = extract_products(self.browser)
        extraction = {
            "observation_id": observed.observation_id,
            "url": observed.metadata.get("url", observed.active_app),
            "title": observed.focused_element,
            "source": "browser-dom:[data-product]",
            "products": products,
        }
        (self.output / "02-browser-extract.json").write_text(
            json.dumps(extraction, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self._record_step(
            trace,
            kind="extract",
            observation_id=observed.observation_id,
            action={"verb": "extract", "app": "browser", "selector": "[data-product]", "fields": list(PRODUCT_FIELDS)},
            result={"status": "ok", "product_count": len(products), "products": products},
            evidence={
                "observation": "02-browser-extract.json",
                "screenshot": "01-browser-open.png",
                "selector": "[data-product]",
                "product_count": len(products),
            },
        )
        return products

    def _notepad_exe(self) -> str:
        return self.notepad_target.replace("\\", "/").rsplit("/", 1)[-1].lower()

    def _wait_for_notepad(self) -> None:
        backend = getattr(self.windows, "backend", None)
        active_window = getattr(backend, "active_window", None)
        if not callable(active_window):
            raise ScenarioError("windows backend does not expose active_window()")
        target_exe = self._notepad_exe()
        deadline = time.monotonic() + self.wait_timeout
        stable_hwnd: Any = None
        stable_count = 0
        last_active: dict[str, Any] = {}
        while time.monotonic() < deadline:
            active = active_window()
            last_active = active
            exe = str(active.get("exe", "")).lower()
            hwnd = active.get("hwnd")
            title = str(active.get("title", "")).lstrip()
            fresh_window = exe == target_exe and not title.startswith("*")
            if fresh_window and hwnd == stable_hwnd:
                stable_count += 1
                if stable_count >= 2:
                    return
            elif fresh_window:
                stable_hwnd = hwnd
                stable_count = 1
            else:
                stable_hwnd = None
                stable_count = 0
            self.sleep(self.poll_interval)
        if str(last_active.get("exe", "")).lower() == target_exe:
            return
        raise ScenarioError(f"{self.notepad_target} did not become the foreground application")

    def _open_notepad(self, trace: dict[str, Any]) -> Observation:
        initial = self.windows.observe()
        open_command = {
            "verb": "open",
            "target": self.notepad_target,
            "observation_id": initial.observation_id,
            "expected_active_app": initial.active_app,
        }
        opened = self.windows.execute(open_command)
        if not isinstance(opened, dict) or opened.get("status") != "ok":
            raise ScenarioError(f"open app failed: {opened}")
        self._wait_for_notepad()
        observed = self.windows.observe()
        save_observation(self.output, "03-windows-open", observed)
        result = {
            "status": "ok",
            "open_status": opened.get("status"),
            "active_app": observed.active_app,
            "window_title": observed.focused_element,
            "element_count": len(observed.elements),
        }
        evidence = {
            "screenshot": "03-windows-open.png",
            "observation": "03-windows-open.json",
            "window_title": observed.metadata.get("window_title", observed.focused_element),
            "initial_observation_id": initial.observation_id,
        }
        self._record_step(
            trace,
            kind="open_app",
            observation_id=observed.observation_id,
            action={"verb": "open_app", "app": "windows", "target": self.notepad_target, "open": open_command},
            result=result,
            evidence=evidence,
        )
        return observed

    def _find_editor(self, observed: Observation) -> dict[str, Any] | None:
        for item in observed.elements:
            role = str(item.get("role", "")).lower()
            name = str(item.get("name", ""))
            if "document" in role or "text editor" in name.lower() or "文本编辑器" in name:
                return item
        return None

    def _execute_bound(
        self,
        observed: Observation,
        build_command: Callable[[Observation], dict[str, Any]],
        *,
        attempts: int = 3,
    ) -> tuple[Observation, dict[str, Any], Any]:
        current = observed
        command: dict[str, Any] = {}
        result: Any = None
        for attempt in range(attempts):
            command = build_command(current)
            result = self.windows.execute(command)
            if isinstance(result, dict) and result.get("status") == "ok":
                return current, command, result
            if attempt + 1 >= attempts:
                break
            self.sleep(self.poll_interval)
            fresh = self.windows.observe()
            if str(fresh.active_app or "").lower() != self._notepad_exe():
                return current, command, result
            current = fresh
        return current, command, result

    def _write_brief(self, trace: dict[str, Any], observed: Observation, brief_text: str) -> Observation:
        target = self._find_editor(observed)

        def click_command(observation: Observation) -> dict[str, Any]:
            base = {"observation_id": observation.observation_id, "expected_active_app": observation.active_app}
            editor = self._find_editor(observation) or target
            if editor is not None and editor.get("bounds"):
                return {"verb": "click", "element_id": editor["id"], **base}
            bounds = observation.metadata.get("window_bounds")
            if not bounds or len(bounds) != 4:
                raise ScenarioError("Notepad editor element and window bounds were not found")
            left, top, right, bottom = bounds
            return {"verb": "click", "x": (left + right) / 2, "y": (top + bottom) / 2, **base}

        clicked_observation, click_action, clicked = self._execute_bound(observed, click_command)
        if not isinstance(clicked, dict) or clicked.get("status") != "ok":
            raise ScenarioError(f"click failed: {clicked}")
        type_observation, chunk_count, return_count = self._type_brief(clicked_observation, brief_text)
        if self.settle_seconds > 0:
            self.sleep(self.settle_seconds)
        final = self._wait_for_ui_text(brief_text)
        save_observation(self.output, "04-windows-final", final)
        result = {
            "status": "ok",
            "chars_typed": len(brief_text),
            "lines": len(brief_text.split("\n")),
            "chunks": chunk_count,
            "return_keys": return_count,
            "active_app": final.active_app,
            "window_title": final.focused_element,
            "element_count": len(final.elements),
        }
        evidence = {
            "screenshot": "04-windows-final.png",
            "observation": "04-windows-final.json",
            "brief": "brief.txt",
            "window_title": final.focused_element,
            "typed_chars": len(brief_text),
        }
        self._record_step(
            trace,
            kind="write_artifact",
            observation_id=final.observation_id,
            action={
                "verb": "write_artifact",
                "app": "windows",
                "click": click_action,
                "type": {
                    "verb": "type",
                    "observation_id": type_observation.observation_id,
                    "expected_active_app": type_observation.active_app,
                    "text_chars": len(brief_text),
                    "text_sha256": hashlib.sha256(brief_text.encode("utf-8")).hexdigest(),
                    "chunks": chunk_count,
                    "return_keys": return_count,
                },
            },
            result=result,
            evidence=evidence,
        )
        return final

    def _wait_for_ui_text(self, brief_text: str) -> Observation:
        final = self.windows.observe()
        deadline = time.monotonic() + self.ui_timeout
        while not ui_contains_brief(brief_text, _observation_text(final)) and time.monotonic() < deadline:
            self.sleep(self.poll_interval)
            final = self.windows.observe()
        return final

    def _type_brief(self, observed: Observation, text: str) -> tuple[Observation, int, int]:
        current = observed
        chunks = 0
        returns = 0
        lines = text.split("\n")
        for line_index, line in enumerate(lines):
            for offset in range(0, len(line), self.type_chunk_size):
                chunk = line[offset : offset + self.type_chunk_size]
                current, _, result = self._execute_bound(
                    current,
                    lambda observation, chunk=chunk: {
                        "verb": "type",
                        "text": chunk,
                        "observation_id": observation.observation_id,
                        "expected_active_app": observation.active_app,
                    },
                )
                if not isinstance(result, dict) or result.get("status") != "ok":
                    raise ScenarioError(f"type failed: {result}")
                chunks += 1
                if self.type_interval > 0:
                    self.sleep(self.type_interval)
            if line_index < len(lines) - 1:
                current, _, result = self._execute_bound(
                    current,
                    lambda observation: {
                        "verb": "press",
                        "key": "return",
                        "observation_id": observation.observation_id,
                        "expected_active_app": observation.active_app,
                    },
                )
                if not isinstance(result, dict) or result.get("status") != "ok":
                    raise ScenarioError(f"press return failed: {result}")
                returns += 1
                if self.type_interval > 0:
                    self.sleep(self.type_interval)
        return current, chunks, returns

    def _finalize(
        self,
        trace: dict[str, Any],
        *,
        error: str | None,
        final_observation: Observation | None,
        products: list[dict[str, str]],
        brief_text: str,
    ) -> dict[str, Any]:
        brief_path = self.output / "brief.txt"
        brief_file_text = brief_path.read_text(encoding="utf-8") if brief_path.exists() else ""
        checks = _core_checks(
            self.scenario,
            products,
            self.expected_products,
            brief_text,
            brief_file_text,
            _observation_text(final_observation),
        )
        observation_id = None
        if final_observation is not None:
            observation_id = final_observation.observation_id
        elif trace["steps"]:
            observation_id = trace["steps"][-1].get("observation_id")
        verify_step = self._record_step(
            trace,
            kind="verify",
            observation_id=observation_id,
            action={
                "verb": "verify",
                "app": "runner",
                "verifier": "goalcua.scenarios.verify_outputs",
                "checks": [check["name"] for check in checks] + ["trace_complete", "artifacts_present"],
            },
            result={"status": "pending", "passed": False},
            evidence={
                "brief": "brief.txt",
                "screenshot": "04-windows-final.png" if final_observation is not None else None,
                "observation": "04-windows-final.json" if final_observation is not None else None,
            },
        )
        trace_check = validate_trace(trace, self.scenario)
        checks.append(_check("trace_complete", trace_check["valid"], {key: value for key, value in trace_check.items() if key != "valid"}))
        deferred_artifacts = {"trace.json", "summary.json"}
        missing_artifacts = [
            name for name in self.scenario.expected_artifacts if name not in deferred_artifacts and not (self.output / name).exists()
        ]
        checks.append(_check("artifacts_present", not missing_artifacts, {"missing": missing_artifacts}))
        failed_checks = [check["name"] for check in checks if not check["passed"]]
        passed = not failed_checks and error is None
        verification = {
            "passed": passed,
            "status": "passed" if passed else "failed",
            "checks": checks,
            "failed_checks": failed_checks,
            "trace": trace_check,
        }
        trace["verification"] = verification
        trace["status"] = "ok" if passed else "failed"
        verify_step["result"] = {"status": verification["status"], "passed": passed, "failed_checks": failed_checks}
        trace["artifacts"] = {
            "brief": "brief.txt",
            "trace": "trace.json",
            "summary": "summary.json",
            "screenshots": [
                name for name in ("01-browser-open.png", "03-windows-open.png", "04-windows-final.png") if (self.output / name).exists()
            ],
            "observations": [
                name
                for name in ("01-browser-open.json", "02-browser-extract.json", "03-windows-open.json", "04-windows-final.json")
                if (self.output / name).exists()
            ],
        }
        (self.output / "trace.json").write_text(json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8")
        steps_summary = [
            {
                "index": step["index"],
                "kind": step["kind"],
                "name": step["name"],
                "actor": step["actor"],
                "observation_id": step["observation_id"],
                "status": step["result"].get("status") if isinstance(step.get("result"), dict) else None,
            }
            for step in trace["steps"]
        ]
        summary = {
            "status": trace["status"],
            "scenario_id": self.scenario.scenario_id,
            "goal": self.scenario.goal,
            "apps": list(self.scenario.apps),
            "fixture_url": self.fixture_url,
            "output": str(self.output),
            "product_count": len(products),
            "products": products,
            "steps": steps_summary,
            "verification": {
                "passed": passed,
                "failed_checks": failed_checks,
                "checks": {check["name"]: check["passed"] for check in checks},
            },
            "artifacts": trace["artifacts"],
            "error": error,
        }
        (self.output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        return summary


class FixtureRequestHandler(BaseHTTPRequestHandler):
    page = b""

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path not in ("/", "/cross_app_research.html"):
            self.send_error(404, "not found")
            return
        body = self.page
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args: Any) -> None:
        pass


@contextmanager
def fixture_server(html: str) -> Iterator[str]:
    body = html.encode("utf-8")
    handler = type("BoundFixtureRequestHandler", (FixtureRequestHandler,), {"page": body})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/cross_app_research.html"
    finally:
        server.shutdown()
        server.server_close()


def default_fixture_path() -> Path:
    candidate = Path(__file__).resolve().parents[2] / "examples" / "cross_app_research.html"
    if candidate.is_file():
        return candidate
    return Path("examples") / "cross_app_research.html"


def run_cross_app_smoke(
    output: str | Path,
    fixture: str | Path | None = None,
    executable_path: str | None = None,
    wait_timeout: float = 15.0,
) -> dict[str, Any]:
    fixture_path = Path(fixture) if fixture else default_fixture_path()
    html = fixture_path.read_text(encoding="utf-8")
    expected_products = parse_fixture_products(html)
    if not expected_products:
        raise ScenarioError(f"fixture contains no products: {fixture_path}")
    from .drivers.browser import BrowserDriver, NativeBrowserBackend
    from .drivers.windows import WindowsDriver

    with fixture_server(html) as url:
        browser = BrowserDriver(
            backend=NativeBrowserBackend(headless=True, executable_path=executable_path),
            enable_input=True,
        )
        windows = WindowsDriver(enable_input=True)
        try:
            runner = CrossAppGoalRunner(
                CROSS_APP_RESEARCH,
                browser,
                windows,
                output,
                url,
                expected_products,
                wait_timeout=wait_timeout,
            )
            return runner.run()
        finally:
            browser.close()
            windows.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="goalcua-cross-app-smoke")
    parser.add_argument("--fixture", default=None, help="Path to the local HTML fixture (defaults to examples/cross_app_research.html)")
    parser.add_argument("--output", default="runs/cross-app-smoke")
    parser.add_argument("--executable-path", help="Optional Playwright Chromium executable path")
    parser.add_argument("--wait-timeout", type=float, default=15.0)
    args = parser.parse_args(argv)
    if sys.platform != "win32":
        parser.error("goalcua-cross-app-smoke requires Windows")
    summary = run_cross_app_smoke(args.output, args.fixture, args.executable_path, args.wait_timeout)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
