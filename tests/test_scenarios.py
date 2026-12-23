from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from goalcua.drivers.base import Observation
from goalcua.scenarios import (
    CROSS_APP_RESEARCH,
    CrossAppGoalRunner,
    build_brief,
    normalize_products,
    parse_fixture_products,
    validate_trace,
)

FIXTURE_PATH = Path(__file__).resolve().parents[1] / "examples" / "cross_app_research.html"
FIXTURE_URL = "http://127.0.0.1:9999/cross_app_research.html"


def _fixture_products() -> list[dict[str, str]]:
    return parse_fixture_products(FIXTURE_PATH.read_text(encoding="utf-8"))


def _fake_png(tmp_path: Path) -> str:
    path = tmp_path / "fake-screenshot.png"
    if not path.exists():
        path.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    return str(path)


class FakeBrowserBackend:
    def __init__(self, products: list[dict[str, str]]):
        self.products = products
        self.loaded = 0

    def wait_loaded(self) -> None:
        self.loaded += 1

    def extract_products(self) -> list[dict[str, str]]:
        return [dict(product) for product in self.products]


class FakeBrowserDriver:
    def __init__(
        self,
        products: list[dict[str, str]],
        screenshot: str,
        fixture_url: str = FIXTURE_URL,
    ):
        self.backend = FakeBrowserBackend(products)
        self.screenshot = screenshot
        self.fixture_url = fixture_url
        self.observed = 0
        self.executed: list[dict[str, Any]] = []

    def observe(self) -> Observation:
        self.observed += 1
        if self.observed == 1:
            return Observation(
                observation_id="obs-browser-initial",
                screenshot_path=self.screenshot,
                elements=[],
                focused_element="",
                active_app="about:blank",
                metadata={"url": "about:blank", "title": ""},
            )
        return Observation(
            observation_id="obs-browser-open",
            screenshot_path=self.screenshot,
            elements=[
                {
                    "id": "browser-0",
                    "name": "Aurora Note Pro",
                    "role": "heading",
                    "bounds": [0, 0, 200, 30],
                    "visible": True,
                    "visible_ratio": 1.0,
                }
            ],
            focused_element="Cross-App Research Fixture",
            active_app=self.fixture_url,
            metadata={"url": self.fixture_url, "title": "Cross-App Research Fixture"},
        )

    def execute(self, command: dict[str, Any]) -> dict[str, Any]:
        self.executed.append(dict(command))
        return {"status": "ok"}


class FakeWindowsBackend:
    def __init__(self) -> None:
        self.active: dict[str, Any] = {
            "exe": "explorer.exe",
            "title": "Program Manager",
            "hwnd": 1,
            "bounds": (0, 0, 1920, 1080),
        }

    def active_window(self) -> dict[str, Any]:
        return dict(self.active)


class FakeWindowsDriver:
    def __init__(self, screenshot: str, typed_echo: bool = True):
        self.backend = FakeWindowsBackend()
        self.screenshot = screenshot
        self.typed_echo = typed_echo
        self.typed = ""
        self.observed = 0
        self.executed: list[dict[str, Any]] = []

    def observe(self) -> Observation:
        self.observed += 1
        if self.observed == 1:
            return Observation(
                observation_id="obs-win-initial",
                screenshot_path=self.screenshot,
                elements=[],
                focused_element="Program Manager",
                active_app="explorer.exe",
                metadata={"hwnd": 1, "window_title": "Program Manager", "window_bounds": (0, 0, 1920, 1080)},
            )
        if self.observed == 2:
            return Observation(
                observation_id="obs-win-open",
                screenshot_path=self.screenshot,
                elements=[
                    {
                        "id": "win-editor",
                        "name": "Text editor",
                        "role": "DocumentControl",
                        "bounds": None,
                        "visible": True,
                        "visible_ratio": 1.0,
                    }
                ],
                focused_element="Untitled - Notepad",
                active_app="Notepad.exe",
                metadata={"hwnd": 2, "window_title": "Untitled - Notepad", "window_bounds": (0, 0, 1024, 768)},
            )
        text = self.typed if self.typed_echo else "GoalCUA Cross-App Research Brief"
        elements = [
            {
                "id": "win-editor",
                "name": text,
                "role": "DocumentControl",
                "bounds": None,
                "visible": True,
                "visible_ratio": 1.0,
            }
        ]
        return Observation(
            observation_id="obs-win-final",
            screenshot_path=self.screenshot,
            elements=elements,
            focused_element="*Research Brief - Notepad",
            active_app="Notepad.exe",
            metadata={"hwnd": 2, "window_title": "*Research Brief - Notepad", "window_bounds": (0, 0, 1024, 768)},
        )

    def execute(self, command: dict[str, Any]) -> dict[str, Any]:
        self.executed.append(dict(command))
        if command.get("verb") == "open":
            self.backend.active = {
                "exe": "notepad.exe",
                "title": "Untitled - Notepad",
                "hwnd": 2,
                "bounds": (0, 0, 1024, 768),
            }
        elif command.get("verb") == "type":
            self.typed += str(command.get("text", ""))
        elif command.get("verb") == "press":
            if str(command.get("key", "")).lower() == "return":
                self.typed += "\n"
        return {"status": "ok"}


def _run(
    tmp_path: Path,
    browser: FakeBrowserDriver,
    windows: FakeWindowsDriver,
    expected: list[dict[str, str]],
    **runner_kwargs: Any,
) -> dict[str, Any]:
    runner = CrossAppGoalRunner(
        CROSS_APP_RESEARCH,
        browser,
        windows,
        tmp_path / "out",
        FIXTURE_URL,
        expected,
        sleep=lambda _: None,
        wait_timeout=0.5,
        settle_seconds=0.0,
        ui_timeout=0.05,
        **runner_kwargs,
    )
    return runner.run()


def test_parse_fixture_products_reads_three_products_from_fixture():
    products = _fixture_products()
    assert len(products) == 3
    assert [product["name"] for product in products] == ["Aurora Note Pro", "Boreal Dock Mini", "Cinder Lens 4K"]
    assert [product["price"] for product in products] == ["$1,299", "$249", "$399"]
    assert [product["source"] for product in products] == [
        "https://example.invalid/products/aurora-note-pro",
        "https://example.invalid/products/boreal-dock-mini",
        "https://example.invalid/products/cinder-lens-4k",
    ]
    assert all(product["summary"] for product in products)
    assert normalize_products([{"name": "  Aurora   Note  Pro ", "price": "$1,299"}]) == [
        {"name": "Aurora Note Pro", "price": "$1,299", "source": "", "summary": ""}
    ]


def test_cross_app_runner_orchestrates_steps_and_records_trace(tmp_path: Path):
    products = _fixture_products()
    browser = FakeBrowserDriver(products, screenshot=_fake_png(tmp_path))
    windows = FakeWindowsDriver(screenshot=_fake_png(tmp_path))
    summary = _run(tmp_path, browser, windows, products)

    assert summary["status"] == "ok"
    assert summary["fault"] == "none"
    assert summary["attempts"] == {"extract": 1, "write": 1}
    assert summary["recoveries"] == {"extract": 0, "write": 0}
    assert summary["failed_checks"] == []
    assert summary["fault_detail"] is None
    assert summary["verification"]["passed"] is True
    assert summary["verification"]["failed_checks"] == []
    assert summary["product_count"] == 3
    assert summary["products"] == products
    assert summary["steps"] == [
        {
            "index": index,
            "kind": kind,
            "name": CROSS_APP_RESEARCH.steps[index - 1].name,
            "actor": CROSS_APP_RESEARCH.steps[index - 1].actor,
            "observation_id": observation_id,
            "status": "ok" if kind != "verify" else "passed",
        }
        for index, (kind, observation_id) in enumerate(
            [
                ("observe", "obs-browser-open"),
                ("extract", "obs-browser-open"),
                ("open_app", "obs-win-open"),
                ("write_artifact", "obs-win-final"),
                ("verify", "obs-win-final"),
            ],
            1,
        )
    ]

    output = tmp_path / "out"
    trace = json.loads((output / "trace.json").read_text(encoding="utf-8"))
    assert [step["kind"] for step in trace["steps"]] == ["observe", "extract", "open_app", "write_artifact", "verify"]
    for step in trace["steps"]:
        assert step["observation_id"]
        assert isinstance(step["action"], dict)
        assert isinstance(step["result"], dict)
        assert isinstance(step["evidence"], dict)
    assert validate_trace(trace, CROSS_APP_RESEARCH)["valid"] is True
    assert trace["status"] == "ok"
    assert trace["verification"]["passed"] is True

    brief = (output / "brief.txt").read_text(encoding="utf-8")
    assert brief == windows.typed
    assert brief == build_brief(CROSS_APP_RESEARCH.goal, products)
    for product in products:
        assert product["name"] in brief
        assert product["price"] in brief
        assert product["source"] in brief

    for artifact in CROSS_APP_RESEARCH.expected_artifacts:
        assert (output / artifact).is_file(), artifact
    extraction = json.loads((output / "02-browser-extract.json").read_text(encoding="utf-8"))
    assert extraction["products"] == products
    assert extraction["observation_id"] == "obs-browser-open"

    assert browser.backend.loaded == 1
    assert browser.executed[0]["verb"] == "open"
    assert browser.executed[0]["target"] == FIXTURE_URL
    assert browser.executed[0]["observation_id"] == "obs-browser-initial"
    assert [command["verb"] for command in windows.executed[:3]] == ["open", "click", "type"]
    assert set(command["verb"] for command in windows.executed[3:]) <= {"type", "press"}
    assert windows.typed == brief
    assert windows.executed[0]["target"] == "notepad.exe"
    assert windows.executed[0]["observation_id"] == "obs-win-initial"
    assert windows.executed[1]["observation_id"] == "obs-win-open"
    assert windows.executed[1]["expected_active_app"] == "Notepad.exe"
    assert windows.executed[1]["x"] == 512.0 and windows.executed[1]["y"] == 384.0
    assert all(command["observation_id"] for command in windows.executed)
    assert all(command["expected_active_app"] for command in windows.executed if command["verb"] != "open")
    trace_type = next(step for step in trace["steps"] if step["kind"] == "write_artifact")["action"]["type"]
    assert trace_type["text_sha256"] == hashlib.sha256(brief.encode("utf-8")).hexdigest()
    assert trace_type["chunks"] >= 1 and trace_type["return_keys"] == brief.count("\n")
    assert summary["artifacts"]["screenshots"] == ["01-browser-open.png", "03-windows-open.png", "04-windows-final.png"]


def test_verification_fails_when_browser_extraction_differs_from_fixture(tmp_path: Path):
    expected = _fixture_products()
    extracted = [dict(product) for product in expected]
    extracted[1]["price"] = "$999"
    browser = FakeBrowserDriver(extracted, screenshot=_fake_png(tmp_path))
    windows = FakeWindowsDriver(screenshot=_fake_png(tmp_path))
    summary = _run(tmp_path, browser, windows, expected)

    assert summary["status"] == "failed"
    assert summary["attempts"] == {"extract": 2, "write": 0}
    assert summary["recoveries"] == {"extract": 0, "write": 0}
    assert summary["verification"]["passed"] is False
    checks = summary["verification"]["checks"]
    assert checks["browser_extraction_count"] is True
    assert checks["browser_matches_fixture"] is False
    assert checks["brief_contains_prices"] is False
    assert checks["ui_contains_brief"] is False
    assert "browser_matches_fixture" in summary["failed_checks"]
    assert "trace_complete" in summary["failed_checks"]
    assert windows.executed == []
    trace = json.loads((tmp_path / "out" / "trace.json").read_text(encoding="utf-8"))
    assert trace["status"] == "failed"
    assert [step["kind"] for step in trace["steps"]] == ["observe", "extract", "verify"]
    assert trace["steps"][1]["result"]["status"] == "failed"
    assert trace["steps"][1]["result"]["attempts"] == 2
    assert trace["steps"][1]["evidence"]["attempts"][0]["mismatches"]
    assert trace["steps"][-1]["kind"] == "verify"
    assert trace["steps"][-1]["result"]["status"] == "failed"
    assert trace["steps"][-1]["result"]["passed"] is False
    assert not (tmp_path / "out" / "brief.txt").exists()
    assert not (tmp_path / "out" / "03-windows-open.png").exists()


def test_verification_fails_when_ui_does_not_contain_brief(tmp_path: Path):
    products = _fixture_products()
    browser = FakeBrowserDriver(products, screenshot=_fake_png(tmp_path))
    windows = FakeWindowsDriver(screenshot=_fake_png(tmp_path), typed_echo=False)
    summary = _run(tmp_path, browser, windows, products)

    assert summary["status"] == "failed"
    checks = summary["verification"]["checks"]
    assert checks["browser_matches_fixture"] is True
    assert checks["brief_contains_product_names"] is True
    assert checks["brief_contains_prices"] is True
    assert checks["brief_contains_source_urls"] is True
    assert checks["ui_contains_brief"] is False
    assert "ui_contains_brief" in summary["verification"]["failed_checks"]


def test_validate_trace_detects_missing_and_incomplete_steps(tmp_path: Path):
    products = _fixture_products()
    browser = FakeBrowserDriver(products, screenshot=_fake_png(tmp_path))
    windows = FakeWindowsDriver(screenshot=_fake_png(tmp_path))
    _run(tmp_path, browser, windows, products)
    trace = json.loads((tmp_path / "out" / "trace.json").read_text(encoding="utf-8"))
    assert validate_trace(trace, CROSS_APP_RESEARCH)["valid"] is True

    missing_step = json.loads(json.dumps(trace))
    missing_step["steps"].pop(2)
    result = validate_trace(missing_step, CROSS_APP_RESEARCH)
    assert result["valid"] is False
    assert "open_app" in result["missing_steps"]
    assert result["order_ok"] is False

    bad_evidence = json.loads(json.dumps(trace))
    bad_evidence["steps"][0]["evidence"] = "not-an-object"
    result = validate_trace(bad_evidence, CROSS_APP_RESEARCH)
    assert result["valid"] is False
    assert result["invalid_steps"]

    missing_field = json.loads(json.dumps(trace))
    del missing_field["steps"][1]["observation_id"]
    result = validate_trace(missing_field, CROSS_APP_RESEARCH)
    assert result["valid"] is False
    assert any("observation_id" in item.get("missing_fields", []) for item in result["invalid_steps"])


def test_extract_mismatch_fault_fails_closed_without_opening_notepad(tmp_path: Path):
    products = _fixture_products()
    browser = FakeBrowserDriver(products, screenshot=_fake_png(tmp_path))
    windows = FakeWindowsDriver(screenshot=_fake_png(tmp_path))
    summary = _run(tmp_path, browser, windows, products, fault="extract_mismatch")

    assert summary["status"] == "failed"
    assert summary["fault"] == "extract_mismatch"
    assert summary["attempts"] == {"extract": 2, "write": 0}
    assert summary["recoveries"] == {"extract": 0, "write": 0}
    assert "browser_matches_fixture" in summary["failed_checks"]
    assert "trace_complete" in summary["failed_checks"]
    assert summary["verification"]["passed"] is False
    assert windows.executed == []

    output = tmp_path / "out"
    assert not (output / "brief.txt").exists()
    assert not (output / "03-windows-open.png").exists()
    extraction = json.loads((output / "02-browser-extract.json").read_text(encoding="utf-8"))
    assert extraction["matches_fixture"] is False
    assert extraction["recovered"] is False
    assert len(extraction["attempts"]) == 2
    assert all(record["injected_fault"] == "extract_mismatch" for record in extraction["attempts"])
    assert all(record["matches_fixture"] is False for record in extraction["attempts"])

    trace = json.loads((output / "trace.json").read_text(encoding="utf-8"))
    assert trace["status"] == "failed"
    assert trace["fault"] == "extract_mismatch"
    assert trace["attempts"] == {"extract": 2, "write": 0}
    assert [step["kind"] for step in trace["steps"]] == ["observe", "extract", "verify"]
    extract_step = trace["steps"][1]
    assert extract_step["result"]["status"] == "failed"
    assert extract_step["result"]["attempts"] == 2
    assert extract_step["result"]["recovered"] is False
    assert len(extract_step["evidence"]["attempts"]) == 2
    assert extract_step["evidence"]["attempts"][0]["mismatches"]
    assert validate_trace(trace, CROSS_APP_RESEARCH)["valid"] is False


def test_extract_mismatch_recovers_after_one_retry(tmp_path: Path):
    products = _fixture_products()
    browser = FakeBrowserDriver(products, screenshot=_fake_png(tmp_path))
    windows = FakeWindowsDriver(screenshot=_fake_png(tmp_path))
    summary = _run(tmp_path, browser, windows, products, fault="extract_mismatch", fault_attempts=1)

    assert summary["status"] == "ok"
    assert summary["fault"] == "extract_mismatch"
    assert summary["attempts"] == {"extract": 2, "write": 1}
    assert summary["recoveries"] == {"extract": 1, "write": 0}
    assert summary["failed_checks"] == []
    assert summary["verification"]["passed"] is True
    assert windows.typed == build_brief(CROSS_APP_RESEARCH.goal, products)

    output = tmp_path / "out"
    trace = json.loads((output / "trace.json").read_text(encoding="utf-8"))
    assert trace["status"] == "ok"
    assert [step["kind"] for step in trace["steps"]] == ["observe", "extract", "open_app", "write_artifact", "verify"]
    extract_step = trace["steps"][1]
    assert extract_step["result"]["status"] == "ok"
    assert extract_step["result"]["attempts"] == 2
    assert extract_step["result"]["recovered"] is True
    attempts = extract_step["evidence"]["attempts"]
    assert attempts[0]["matches_fixture"] is False and attempts[0]["injected_fault"] == "extract_mismatch"
    assert attempts[1]["matches_fixture"] is True and attempts[1]["injected_fault"] is None
    assert validate_trace(trace, CROSS_APP_RESEARCH)["valid"] is True


def test_write_timeout_fault_fails_closed_with_bounded_retry(tmp_path: Path):
    products = _fixture_products()
    browser = FakeBrowserDriver(products, screenshot=_fake_png(tmp_path))
    windows = FakeWindowsDriver(screenshot=_fake_png(tmp_path))
    summary = _run(tmp_path, browser, windows, products, fault="write_timeout")

    assert summary["status"] == "failed"
    assert summary["fault"] == "write_timeout"
    assert summary["attempts"] == {"extract": 1, "write": 2}
    assert summary["recoveries"] == {"extract": 0, "write": 0}
    assert "ui_contains_brief" in summary["failed_checks"]
    assert summary["verification"]["passed"] is False
    assert summary["error"] and "write_timeout" in summary["error"]
    assert windows.typed == ""
    assert [command["verb"] for command in windows.executed] == ["open", "click"]

    output = tmp_path / "out"
    trace = json.loads((output / "trace.json").read_text(encoding="utf-8"))
    assert trace["status"] == "failed"
    assert trace["fault"] == "write_timeout"
    assert [step["kind"] for step in trace["steps"]] == ["observe", "extract", "open_app", "write_artifact", "verify"]
    write_step = trace["steps"][3]
    assert write_step["result"]["status"] == "failed"
    assert write_step["result"]["attempts"] == 2
    assert write_step["result"]["recovered"] is False
    assert write_step["result"]["timed_out"] is True
    attempts = write_step["evidence"]["attempts"]
    assert len(attempts) == 2
    assert all(record["injected_fault"] == "write_timeout" for record in attempts)
    assert all(record["ui_contains_brief"] is False for record in attempts)
    assert all(record["timed_out"] is True for record in attempts)
    assert validate_trace(trace, CROSS_APP_RESEARCH)["valid"] is True
    check = summary["verification"]["checks"]
    assert check["trace_complete"] is True
    assert check["artifacts_present"] is True


def test_write_timeout_recovers_after_one_retry(tmp_path: Path):
    products = _fixture_products()
    browser = FakeBrowserDriver(products, screenshot=_fake_png(tmp_path))
    windows = FakeWindowsDriver(screenshot=_fake_png(tmp_path))
    summary = _run(tmp_path, browser, windows, products, fault="write_timeout", fault_attempts=1)

    assert summary["status"] == "ok"
    assert summary["fault"] == "write_timeout"
    assert summary["attempts"] == {"extract": 1, "write": 2}
    assert summary["recoveries"] == {"extract": 0, "write": 1}
    assert summary["failed_checks"] == []
    assert summary["verification"]["passed"] is True
    assert windows.typed == build_brief(CROSS_APP_RESEARCH.goal, products)

    output = tmp_path / "out"
    trace = json.loads((output / "trace.json").read_text(encoding="utf-8"))
    assert trace["status"] == "ok"
    write_step = trace["steps"][3]
    assert write_step["result"]["status"] == "ok"
    assert write_step["result"]["attempts"] == 2
    assert write_step["result"]["recovered"] is True
    attempts = write_step["evidence"]["attempts"]
    assert attempts[0]["injected_fault"] == "write_timeout" and attempts[0]["ui_contains_brief"] is False
    assert attempts[1]["injected_fault"] is None and attempts[1]["ui_contains_brief"] is True
    assert validate_trace(trace, CROSS_APP_RESEARCH)["valid"] is True


def test_trace_missing_fault_fails_closed_and_is_not_recoverable(tmp_path: Path):
    products = _fixture_products()
    browser = FakeBrowserDriver(products, screenshot=_fake_png(tmp_path))
    windows = FakeWindowsDriver(screenshot=_fake_png(tmp_path))
    summary = _run(tmp_path, browser, windows, products, fault="trace_missing", fault_attempts=99)

    assert summary["status"] == "failed"
    assert summary["fault"] == "trace_missing"
    assert summary["attempts"] == {"extract": 1, "write": 1}
    assert summary["recoveries"] == {"extract": 0, "write": 0}
    assert summary["failed_checks"] == ["trace_complete"]
    assert summary["verification"]["passed"] is False
    assert summary["fault_detail"]["fault"] == "trace_missing"
    assert summary["fault_detail"]["recoverable"] is False
    assert summary["fault_detail"]["removed_step"]["kind"] == "extract"
    checks = summary["verification"]["checks"]
    assert checks["trace_complete"] is False
    assert all(value for name, value in checks.items() if name != "trace_complete")

    output = tmp_path / "out"
    trace = json.loads((output / "trace.json").read_text(encoding="utf-8"))
    assert trace["status"] == "failed"
    assert [step["kind"] for step in trace["steps"]] == ["observe", "open_app", "write_artifact", "verify"]
    assert all(
        all(field in step for field in ("observation_id", "action", "result", "evidence"))
        for step in trace["steps"]
    )
    result = validate_trace(trace, CROSS_APP_RESEARCH)
    assert result["valid"] is False
    assert result["missing_steps"] == ["extract"]
    assert result["order_ok"] is False
    assert windows.typed == build_brief(CROSS_APP_RESEARCH.goal, products)
