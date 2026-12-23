# GoalCUA v0.8.0 Review Record

## Assessment

Ready to publish as a trusted-LAN prototype. Real Windows E2E remains pending.

## Verification

- `uv run pytest`：201 passed。
- `uv build`：sdist 与 wheel 构建成功。
- Independent review：no open Critical/Important.

## LAN Agent Closure

- Bearer Token required; non-loopback listener requires TLS.
- Remote driver enforces HTTPS outside loopback.
- Application identity uses one foreground-window snapshot and canonical exe path.
- Observe and execute both enforce the application allowlist.
- Screenshots are cropped to the observed window.
- Pure ASGI body limit caps buffered request bodies at 64 KiB, including chunked requests.
- Pydantic rejects extra fields, non-finite coordinates, invalid ranges and oversized text.
- Windows private keys use DPAPI; TLS private keys receive a restricted Windows DACL.
- Screenshot cleanup covers success, exception and shutdown paths.

## Boundaries

- No real Windows device E2E has been executed.
- DPI, UAC, secure desktop and input-method behavior require device validation.
- Same-screen notifications or overlapping windows may still appear in a cropped screenshot.
- Token holders have observation and input permission for allowed applications.
