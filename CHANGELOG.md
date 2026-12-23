# Changelog

## v0.8.0

- Add Windows CUA driver with UIA observation, canonical executable binding, screenshot cropping, Job Object timeouts, and `--observe-only` smoke mode.
- Add BrowserDriver with DOM observation, ElementHandle actions, visible-ratio checks, and visual success criteria.
- Add Windows process-tree hard timeouts and HTTP Transparency Witness client/verifier.
- Fix Windows DPAPI protect/unprotect signatures and support legacy DPAPI key blobs.
- Fix Windows concurrent file locking and FileSystemSoR directory access.
- Verify on Windows 11: device precheck 5/5, Notepad smoke passed, browser smoke passed, pytest 200 passed / 10 skipped.
