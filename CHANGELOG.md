# Changelog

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
