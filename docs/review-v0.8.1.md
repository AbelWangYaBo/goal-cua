# GoalCUA v0.8.1 Review Record

## Assessment

Ready to publish as a trusted-LAN prototype.

## Changes

- Added one-click Windows setup script.
- Added Mac pairing connection script.
- Setup stops only the existing GoalCUA Agent listener before restart.
- Allowed application paths are quoted as one argument.
- Pairing data is written only after the agent health check passes.
- Pairing data excludes private-key paths.
- Documentation pins the setup script to the v0.8.1 tag.

## Verification

- `uv run pytest`：201 passed。
- `uv build`：sdist 与 wheel 构建成功。
- `bash -n scripts/connect-windows-agent.sh`：通过。
- Independent script review：no release-blocking findings.

## Boundary

The one-click installer still requires real Windows device validation, including repeated runs, PowerShell execution policy, winget availability, firewall behavior and interactive-session startup.
