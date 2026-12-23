from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path
from typing import Any

from .drivers.base import Observation
from .drivers.macos import MacOSDriver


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


def wait_for_textedit(driver: MacOSDriver, timeout: float = 10) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if driver._active_app() in {"TextEdit", "文本编辑"}:
            return
        time.sleep(0.2)
    raise TimeoutError("TextEdit did not become the foreground application")


def run_smoke(output: Path, text: str, observe_only: bool = False) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    driver = MacOSDriver(enable_input=True)
    try:
        initial = driver.observe()
        save_observation(output, "01-initial", initial)
        opened = driver.execute(
            {
                "verb": "open",
                "target": "TextEdit",
                "observation_id": initial.observation_id,
                "expected_active_app": initial.active_app,
            }
        )
        if opened.get("status") != "ok":
            raise RuntimeError(f"open failed: {opened}")
        wait_for_textedit(driver)
        observed = driver.observe()
        save_observation(output, "02-textedit", observed)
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
                if "text" in str(item.get("role", "")).lower()
                and item.get("bounds")
                and float(item.get("visible_ratio", 0)) > 0
            ),
            None,
        )
        if target is None:
            raise RuntimeError("TextEdit text area was not found")
        left, top, width, height = target["bounds"]
        command = {
            "observation_id": observed.observation_id,
            "expected_active_app": observed.active_app,
        }
        clicked = driver.execute({"verb": "click", "x": left + width / 2, "y": top + height / 2, **command})
        if clicked.get("status") != "ok":
            raise RuntimeError(f"click failed: {clicked}")
        typed = driver.execute({"verb": "type", "text": text, **command})
        if typed.get("status") != "ok":
            raise RuntimeError(f"type failed: {typed}")
        time.sleep(0.5)
        final = driver.observe()
        save_observation(output, "03-final", final)
        verified = any(text in str(item.get("name", "")) for item in final.elements)
        if not verified:
            raise RuntimeError("typed text was not present in the fresh accessibility observation")
        return {
            "status": "ok",
            "active_app": final.active_app,
            "element_count": len(final.elements),
            "typed_text": text,
            "verified": True,
            "target_role": target.get("role"),
            "target_visible_ratio": target.get("visible_ratio"),
            "output": str(output),
        }
    finally:
        driver.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="goalcua-macos-smoke")
    parser.add_argument("--output", default="runs/macos-smoke")
    parser.add_argument("--text", default="GoalCUA-macOS-Smoke")
    parser.add_argument("--observe-only", action="store_true")
    args = parser.parse_args(argv)
    result = run_smoke(Path(args.output), args.text, args.observe_only)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
