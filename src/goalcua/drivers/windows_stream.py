"""Continuous Windows screen observation and change detection (no LLM).

Captures the foreground window / screen at a configurable FPS using mss,
collects a stable UIA element snapshot with uiautomation, and emits a JSONL
event stream whenever the active window, screenshot, or UIA tree changes.
All events carry an observation_id so they can be traced back to the exact
capture that produced them.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import time
import uuid
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

EVENT_ACTIVE_WINDOW = "active_window_changed"
EVENT_SCREENSHOT = "screenshot_changed"
EVENT_UIA = "uia_elements_changed"

TRACKED_ATTRIBUTES = ("name", "role", "bounds", "visible", "enabled")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def stable_element_id(role: str, name: str, occurrence: int) -> str:
    return f"{role}|{name}|{occurrence}"


def snapshot_elements(raw_elements: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Assign stable IDs to a raw UIA element list so successive snapshots can be diffed."""
    counts: dict[tuple[str, str], int] = {}
    result: list[dict[str, Any]] = []
    for item in raw_elements:
        role = str(item.get("role") or "")
        name = str(item.get("name") or "")
        key = (role, name)
        index = counts.get(key, 0)
        counts[key] = index + 1
        result.append({
            "id": stable_element_id(role, name, index),
            "role": role,
            "name": name,
            "bounds": list(item["bounds"]) if item.get("bounds") else None,
            "visible": bool(item.get("visible", True)),
            "enabled": bool(item.get("enabled", True)),
        })
    return result


def diff_elements(previous: list[dict[str, Any]], current: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return added / removed / changed UIA elements between two snapshots."""
    prev = {item["id"]: item for item in previous}
    curr = {item["id"]: item for item in current}
    changes: list[dict[str, Any]] = []
    for eid in sorted(curr.keys() - prev.keys()):
        changes.append({"element_id": eid, "change": "added", "after": curr[eid]})
    for eid in sorted(prev.keys() - curr.keys()):
        changes.append({"element_id": eid, "change": "removed", "before": prev[eid]})
    for eid in sorted(prev.keys() & curr.keys()):
        before, after = prev[eid], curr[eid]
        attributes = {
            key: {"before": before.get(key), "after": after.get(key)}
            for key in TRACKED_ATTRIBUTES
            if before.get(key) != after.get(key)
        }
        if attributes:
            changes.append({"element_id": eid, "change": "changed", "attributes": attributes})
    return changes


def screenshot_sha256(rgb: bytes) -> str:
    return hashlib.sha256(rgb).hexdigest()


def screenshot_diff(previous_rgb: bytes, current_rgb: bytes, block_size: int = 64) -> dict[str, Any]:
    """Compare raw RGB bytes; estimate changed block ratio for diagnostics."""
    if previous_rgb == current_rgb:
        return {"changed": False, "changed_ratio": 0.0, "size_changed": False}
    if len(previous_rgb) != len(current_rgb):
        return {"changed": True, "changed_ratio": 1.0, "size_changed": True}
    blocks = 0
    changed = 0
    for offset in range(0, len(current_rgb), block_size):
        blocks += 1
        if previous_rgb[offset : offset + block_size] != current_rgb[offset : offset + block_size]:
            changed += 1
    return {
        "changed": True,
        "changed_ratio": round(changed / blocks, 6) if blocks else 0.0,
        "size_changed": False,
    }


def diff_active_window(previous: dict[str, Any] | None, current: dict[str, Any]) -> dict[str, Any] | None:
    if previous is None:
        return None
    changed = {}
    for key in ("hwnd", "exe", "title", "exe_path"):
        if previous.get(key) != current.get(key):
            changed[key] = {"before": previous.get(key), "after": current.get(key)}
    return changed or None


def _native_active_window() -> dict[str, Any]:
    from .windows import NativeWindowsBackend

    return NativeWindowsBackend().active_window()


def _native_uia_elements(hwnd: int) -> list[dict[str, Any]]:
    """Collect UIA elements with stable identities (no random IDs)."""
    import uiautomation as auto
    import win32api
    import win32gui

    from .windows import _intersection_ratio

    window_bounds = win32gui.GetWindowRect(hwnd)
    screen = (
        win32api.GetSystemMetrics(76),
        win32api.GetSystemMetrics(77),
        win32api.GetSystemMetrics(78),
        win32api.GetSystemMetrics(79),
    )
    root = auto.ControlFromHandle(hwnd)
    elements: list[dict[str, Any]] = []
    queue: list[tuple[Any, int]] = [(root, 0)]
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
        try:
            enabled = bool(control.IsEnabled)
        except Exception:
            enabled = True
        if name or role:
            elements.append({
                "role": role,
                "name": str(name),
                "bounds": list(bounds) if bounds else None,
                "visible": ratio > 0,
                "enabled": enabled,
            })
        if depth < 20:
            try:
                queue.extend((child, depth + 1) for child in list(control.GetChildren())[:100])
            except Exception:
                continue
    return elements


def _native_capture(region: tuple[int, int, int, int] | None) -> tuple[bytes, tuple[int, int]]:
    import mss

    with mss.mss() as capture:
        if region:
            left, top, right, bottom = region
            image = capture.grab({"left": left, "top": top, "width": right - left, "height": bottom - top})
        else:
            image = capture.shot()
        return image.rgb, image.size


def build_event(
    event_type: str,
    observation_id: str,
    active_app: str,
    window_title: str,
    changed_elements: list[dict[str, Any]],
    screenshot_path: str | None,
    details: dict[str, Any] | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    return {
        "timestamp": timestamp or utc_now(),
        "event_type": event_type,
        "observation_id": observation_id,
        "active_app": active_app,
        "window_title": window_title,
        "changed_elements": changed_elements,
        "screenshot_path": screenshot_path,
        "details": details or {},
    }


def iter_events(
    output_dir: str | Path = "",
    duration: float = 15.0,
    fps: float = 5.0,
    region: str = "window",
    active_window_fn: Callable[[], dict[str, Any]] = _native_active_window,
    uia_elements_fn: Callable[[int], list[dict[str, Any]]] = _native_uia_elements,
    capture_fn: Callable[[tuple[int, int, int, int] | None], tuple[bytes, tuple[int, int]]] = _native_capture,
    stop_fn: Callable[[], bool] | None = None,
    stats: dict[str, Any] | None = None,
):
    """Yield change-detection events in real time as frames are captured."""
    if fps <= 0 or duration <= 0:
        raise ValueError("duration and fps must be positive")
    out = Path(output_dir) if output_dir else None
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
    interval = 1.0 / fps
    deadline = time.monotonic() + duration

    previous_window: dict[str, Any] | None = None
    previous_elements: list[dict[str, Any]] = []
    previous_rgb: bytes | None = None
    previous_sha: str | None = None
    latencies: list[float] = []
    capture_ms: list[float] = []
    frames = 0

    if stats is not None:
        stats.update({"frames": 0, "latencies": latencies, "capture_ms": capture_ms})

    while True:
        if stop_fn and stop_fn():
            break
        frame_start = time.monotonic()
        if frame_start >= deadline:
            break
        observation_id = uuid.uuid4().hex
        observation_ts = utc_now()
        try:
            active = active_window_fn()
            hwnd = int(active.get("hwnd", 0))
            bounds = active.get("bounds")
            capture_region = tuple(bounds) if region == "window" and bounds else None
            rgb, size = capture_fn(capture_region)
            elements = snapshot_elements(uia_elements_fn(hwnd)) if hwnd else []
        except Exception as exc:
            frames += 1
            if stats is not None:
                stats["frames"] = frames
            yield build_event(
                "capture_error", observation_id, "", "", [], None,
                {"error": f"{type(exc).__name__}: {exc}"},
                timestamp=observation_ts,
            )
            if time.monotonic() + interval >= deadline:
                break
            time.sleep(max(0.0, interval - (time.monotonic() - frame_start)))
            continue

        frames += 1
        capture_ms.append(round((time.monotonic() - frame_start) * 1000, 2))
        if stats is not None:
            stats["frames"] = frames
        active_app = str(active.get("exe") or "")
        window_title = str(active.get("title") or "")
        sha = screenshot_sha256(rgb)
        if previous_rgb is None:
            previous_window, previous_elements, previous_rgb, previous_sha = active, elements, rgb, sha
            elapsed = time.monotonic() - frame_start
            if elapsed < interval and time.monotonic() + (interval - elapsed) < deadline:
                time.sleep(interval - elapsed)
            continue
        shot_diff = screenshot_diff(previous_rgb, rgb)
        window_changes = diff_active_window(previous_window, active)
        element_changes = diff_elements(previous_elements, elements)
        latency_ms = round((time.monotonic() - frame_start) * 1000, 2) if (window_changes or shot_diff["changed"] or element_changes) else 0.0
        if latency_ms:
            latencies.append(latency_ms)

        screenshot_path: str | None = None
        frame_events: list[dict[str, Any]] = []
        if window_changes:
            frame_events.append(build_event(
                EVENT_ACTIVE_WINDOW, observation_id, active_app, window_title,
                [], None, {"changes": window_changes, "detection_latency_ms": latency_ms, "size": list(size)},
                timestamp=observation_ts,
            ))
        if shot_diff["changed"]:
            if out is not None:
                screenshot_path = str(out / f"obs-{observation_id}.png")
                (out / f"obs-{observation_id}.png").write_bytes(_png_from_rgb(rgb, size))
            frame_events.append(build_event(
                EVENT_SCREENSHOT, observation_id, active_app, window_title,
                [], screenshot_path,
                {"sha256": sha, "previous_sha256": previous_sha, "diff": shot_diff,
                 "detection_latency_ms": latency_ms, "size": list(size)},
                timestamp=observation_ts,
            ))
        if element_changes:
            frame_events.append(build_event(
                EVENT_UIA, observation_id, active_app, window_title,
                element_changes, screenshot_path,
                {"change_count": len(element_changes), "element_count": len(elements),
                 "detection_latency_ms": latency_ms},
                timestamp=observation_ts,
            ))
        for event in frame_events:
            yield event

        previous_window, previous_elements, previous_rgb, previous_sha = active, elements, rgb, sha
        elapsed = time.monotonic() - frame_start
        if elapsed < interval and time.monotonic() + (interval - elapsed) < deadline:
            time.sleep(interval - elapsed)


def run_stream(
    output_dir: str | Path,
    duration: float = 15.0,
    fps: float = 5.0,
    region: str = "window",
    active_window_fn: Callable[[], dict[str, Any]] = _native_active_window,
    uia_elements_fn: Callable[[int], list[dict[str, Any]]] = _native_uia_elements,
    capture_fn: Callable[[tuple[int, int, int, int] | None], tuple[bytes, tuple[int, int]]] = _native_capture,
    stop_fn: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Run the observation loop and write events.jsonl + changed screenshots."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    events_path = out / "events.jsonl"
    stats: dict[str, Any] = {}
    events: list[dict[str, Any]] = []
    with events_path.open("w", encoding="utf-8") as handle:
        for event in iter_events(
            out, duration=duration, fps=fps, region=region,
            active_window_fn=active_window_fn, uia_elements_fn=uia_elements_fn,
            capture_fn=capture_fn, stop_fn=stop_fn, stats=stats,
        ):
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
            handle.flush()
            events.append(event)
    latencies, capture_ms = stats.get("latencies", []), stats.get("capture_ms", [])
    summary = {
        "output": str(out),
        "events_path": str(events_path),
        "duration_seconds": duration,
        "fps": fps,
        "region": region,
        "frames": stats.get("frames", 0),
        "event_count": len(events),
        "event_types": {kind: sum(1 for e in events if e["event_type"] == kind) for kind in sorted({e["event_type"] for e in events})},
        "avg_detection_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
        "max_detection_latency_ms": round(max(latencies), 2) if latencies else 0.0,
        "avg_capture_ms": round(sum(capture_ms) / len(capture_ms), 2) if capture_ms else 0.0,
        "screenshots": sum(1 for e in events if e["event_type"] == EVENT_SCREENSHOT),
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def _png_from_rgb(rgb: bytes, size: tuple[int, int]) -> bytes:
    width, height = size
    row_bytes = width * 3
    if len(rgb) != row_bytes * height:
        raise ValueError("RGB buffer does not match image size")

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + rgb[index * row_bytes : (index + 1) * row_bytes] for index in range(height))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Windows continuous screen observation and change detection")
    parser.add_argument("--duration", type=float, default=15.0, help="duration in seconds")
    parser.add_argument("--fps", type=float, default=5.0, help="capture frames per second")
    parser.add_argument("--output", default="runs/windows-stream", help="output directory")
    parser.add_argument("--region", choices=("window", "screen"), default="window", help="capture region")
    args = parser.parse_args(argv)
    if sys.platform != "win32":
        parser.error("goalcua-windows-stream requires Windows")
    summary = run_stream(args.output, duration=args.duration, fps=args.fps, region=args.region)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
