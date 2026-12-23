from __future__ import annotations

import json

from goalcua.drivers.windows_stream import (
    EVENT_ACTIVE_WINDOW,
    EVENT_SCREENSHOT,
    EVENT_UIA,
    diff_active_window,
    diff_elements,
    run_stream,
    screenshot_diff,
    screenshot_sha256,
    snapshot_elements,
)


def _element(role="TextControl", name="Hello", bounds=(0, 0, 10, 10), visible=True, enabled=True):
    return {"role": role, "name": name, "bounds": list(bounds), "visible": visible, "enabled": enabled}


def test_uia_diff_detects_added_removed_and_changed():
    before = snapshot_elements([
        _element(name="Alpha", bounds=(0, 0, 20, 10)),
        _element(name="Beta", bounds=(0, 0, 20, 10)),
    ])
    after = snapshot_elements([
        _element(name="Alpha", bounds=(0, 0, 40, 10)),
        _element(name="Gamma", bounds=(0, 0, 20, 10)),
    ])

    changes = diff_elements(before, after)
    by_change = {item["change"]: item for item in changes}
    assert set(by_change) == {"added", "removed", "changed"}
    assert "Gamma" in by_change["added"]["after"]["name"]
    assert "Beta" in by_change["removed"]["before"]["name"]
    assert "bounds" in by_change["changed"]["attributes"]


def test_uia_diff_detects_attribute_change():
    before = snapshot_elements([_element(name="Edit", bounds=(0, 0, 10, 10), visible=True)])
    after = snapshot_elements([_element(name="Edit", bounds=(0, 0, 40, 10), visible=False)])
    changes = diff_elements(before, after)
    assert len(changes) == 1
    assert changes[0]["change"] == "changed"
    assert changes[0]["attributes"]["visible"] == {"before": True, "after": False}
    assert changes[0]["attributes"]["bounds"]["after"] == [0, 0, 40, 10]


def test_screenshot_change_produces_event_and_no_change_does_not():
    first = b"\x00\x01\x02\x03" * 16
    second = b"\xff\x01\x02\x03" * 16
    assert screenshot_diff(first, first)["changed"] is False
    assert screenshot_sha256(first) == screenshot_sha256(first)
    difference = screenshot_diff(first, second)
    assert difference["changed"] is True
    assert difference["changed_ratio"] > 0


def test_stream_emits_no_duplicate_events_when_nothing_changes(tmp_path):
    rgb = b"\x10\x20\x30\x00" * 192
    elements = [_element(name="Static")]
    window = {"hwnd": 1, "exe": "Notepad.exe", "title": "Untitled - Notepad", "bounds": (0, 0, 100, 100)}

    summary = run_stream(
        tmp_path,
        duration=0.5,
        fps=10,
        region="window",
        active_window_fn=lambda: window,
        uia_elements_fn=lambda hwnd: elements,
        capture_fn=lambda region: (rgb, (16, 16)),
    )
    assert summary["frames"] >= 3
    assert summary["event_count"] == 0
    assert summary["event_types"] == {}
    assert (tmp_path / "events.jsonl").read_text(encoding="utf-8") == ""


def test_stream_emits_traceable_events_on_change(tmp_path):
    win0 = {"hwnd": 1, "exe": "Notepad.exe", "title": "Untitled - Notepad", "bounds": (0, 0, 100, 100)}
    win1 = {"hwnd": 1, "exe": "Notepad.exe", "title": "*Untitled - Notepad", "bounds": (0, 0, 100, 100)}
    sequence = [
        (b"\x00" * 144, [_element(name="Before")], win0),
        (b"\xff" * 144, [_element(name="After")], win1),
        (b"\xff" * 144, [_element(name="After")], win1),
    ]
    state = {"index": 0, "frame": sequence[0]}

    def capture_fn(region):
        if state["index"] > 0:
            state["frame"] = sequence[min(state["index"], len(sequence) - 1)]
        state["index"] += 1
        return state["frame"][0], (12, 4)

    summary = run_stream(
        tmp_path,
        duration=0.6,
        fps=10,
        region="window",
        active_window_fn=lambda: state["frame"][2],
        uia_elements_fn=lambda hwnd: state["frame"][1],
        capture_fn=capture_fn,
    )
    events = [json.loads(line) for line in (tmp_path / "events.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    assert summary["event_count"] == len(events) >= 3
    assert {EVENT_ACTIVE_WINDOW, EVENT_SCREENSHOT, EVENT_UIA}.issubset(summary["event_types"])
    assert len({event["observation_id"] for event in events}) >= 1
    by_observation: dict[str, set[str]] = {}
    for event in events:
        by_observation.setdefault(event["observation_id"], set()).add(event["timestamp"])
    assert all(len(timestamps) == 1 for timestamps in by_observation.values())
    for event in events:
        assert all(key in event for key in ("timestamp", "event_type", "observation_id", "active_app", "window_title", "changed_elements", "screenshot_path"))
    shot_event = next(event for event in events if event["event_type"] == EVENT_SCREENSHOT)
    assert (tmp_path / ("obs-" + shot_event["observation_id"] + ".png")).exists()
    assert (tmp_path / "summary.json").exists()


def test_active_window_diff():
    old = {"hwnd": 1, "exe": "Notepad.exe", "title": "A", "exe_path": "C:/a.exe"}
    assert diff_active_window(old, old) is None
    changes = diff_active_window(old, {**old, "title": "B"})
    assert changes["title"] == {"before": "A", "after": "B"}
