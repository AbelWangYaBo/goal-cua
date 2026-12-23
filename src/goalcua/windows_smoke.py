from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path
from typing import Any

from .drivers.base import Observation
from .drivers.windows import WindowsDriver


def save_observation(directory: Path, name: str, observation: Observation) -> None:
    if observation.screenshot_path:
        shutil.copy2(observation.screenshot_path, directory / f"{name}.png")
    (directory / f"{name}.json").write_text(
        json.dumps(
            {
                "observation_id": observation.observation_id,
                "active_app": observation.active_app,
                "focused_element": observation.focused_element,
                "elements": observation.elements,
                "metadata": observation.metadata,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def wait_for_notepad(driver: WindowsDriver, timeout: float = 10) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        active = driver.backend.active_window()
        if str(active.get("exe", "")).lower() == "notepad.exe":
            return active
        time.sleep(0.2)
    raise TimeoutError("Notepad did not become the foreground application")


def run_smoke(output: Path, text: str, observe_only: bool = False) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    driver = WindowsDriver(enable_input=True)
    try:
        initial = driver.observe()
        save_observation(output, "01-initial", initial)
        opened = driver.execute(
            {
                "verb": "open",
                "target": "notepad.exe",
                "observation_id": initial.observation_id,
                "expected_active_app": initial.active_app,
            }
        )
        if opened.get("status") != "ok":
            raise RuntimeError(f"open failed: {opened}")
        wait_for_notepad(driver)
        observed = driver.observe()
        save_observation(output, "02-notepad", observed)
        if observe_only:
            return {
                "status": "ok",
                "mode": "observe-only",
                "active_app": observed.active_app,
                "element_count": len(observed.elements),
                "output": str(output),
            }
        target = next(
            (
                item
                for item in observed.elements
                if "document" in str(item.get("role", "")).lower()
                or "text editor" in str(item.get("name", "")).lower()
            ),
            None,
        )
        if target is None or not target.get("bounds"):
            bounds = observed.metadata.get("window_bounds")
            if not bounds:
                raise RuntimeError("Notepad text editor element and window bounds were not found")
            left, top, right, bottom = bounds
            command = {
                "observation_id": observed.observation_id,
                "expected_active_app": observed.active_app,
            }
            clicked = driver.execute({"verb": "click", "x": (left + right) / 2, "y": (top + bottom) / 2, **command})
            if clicked.get("status") != "ok":
                raise RuntimeError(f"coordinate click failed: {clicked}")
            typed = driver.execute({"verb": "type", "text": text, **command})
            if typed.get("status") != "ok":
                raise RuntimeError(f"type failed: {typed}")
            time.sleep(0.5)
            final = driver.observe()
            save_observation(output, "03-final", final)
            return {
                "status": "ok",
                "active_app": final.active_app,
                "element_count": len(final.elements),
                "typed_text": text,
                "input_mode": "window-center",
                "output": str(output),
            }
        command = {
            "observation_id": observed.observation_id,
            "expected_active_app": observed.active_app,
        }
        clicked = driver.execute({"verb": "click", "element_id": target["id"], **command})
        if clicked.get("status") != "ok":
            raise RuntimeError(f"click failed: {clicked}")
        typed = driver.execute({"verb": "type", "text": text, **command})
        if typed.get("status") != "ok":
            raise RuntimeError(f"type failed: {typed}")
        time.sleep(0.5)
        final = driver.observe()
        save_observation(output, "03-final", final)
        return {
            "status": "ok",
            "active_app": final.active_app,
            "element_count": len(final.elements),
            "typed_text": text,
            "output": str(output),
        }
    finally:
        driver.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="goalcua-windows-smoke")
    parser.add_argument("--output", default="runs/windows-smoke")
    parser.add_argument("--text", default="GoalCUA-Windows-Smoke")
    parser.add_argument("--observe-only", action="store_true")
    args = parser.parse_args(argv)
    result = run_smoke(Path(args.output), args.text, args.observe_only)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
