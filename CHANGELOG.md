# Changelog

## v0.9.0

- Add Windows continuous screen observation with screenshot/UIA change detection and JSONL event streaming.
- Add realtime Goal controller with correction, pause/resume, stop, takeover, and generation-safe action cancellation.
- Add strict LLM planner schema, deterministic UIA verification, and human approval for risky actions.
- Add cross-app research scenario harness spanning BrowserDriver and WindowsDriver.
- Add bounded failure injection for extraction mismatch, write timeout, and missing trace steps.
- Verify on Windows: continuous stream, realtime correction/takeover, cross-app brief generation, and three fault-injection failures.
- Keep user-side voice input deferred; screen-side continuous observation is supported.

## v0.8.2

- Fix the fault-injection out-of-scope scenario to use a path outside all allowed write roots.
- Skip macOS smoke tests during Windows pytest collection.
- Validate the full run → verify → replay → benchmark task chain on macOS before Windows retest.

## v0.8.1

- Fix macOS PyObjC Accessibility out-parameter handling for `AXUIElementCopyAttributeValue` and `AXValueGetValue`.
- Use `NSScreen.screens()` for display bounds and `NSWorkspace` for the localized foreground app name.
- Fix application opening to use `open -a` for application names.
- Add `goalcua-macos-smoke` for real observe → click → type → fresh observation verification.
- Verify macOS TextEdit CUA E2E and document remaining occlusion and standards-integration limits.

## v0.8.0

- Add Windows CUA driver with UIA observation, canonical executable binding, screenshot cropping, Job Object timeouts, and `--observe-only` smoke mode.
- Add BrowserDriver with DOM observation, ElementHandle actions, visible-ratio checks, and visual success criteria.
- Add Windows process-tree hard timeouts and HTTP Transparency Witness client/verifier.
- Fix Windows DPAPI protect/unprotect signatures and support legacy DPAPI key blobs.
- Fix Windows concurrent file locking and FileSystemSoR directory access.
- Verify on Windows 11: device precheck 5/5, Notepad smoke passed, browser smoke passed, pytest 200 passed / 10 skipped.
