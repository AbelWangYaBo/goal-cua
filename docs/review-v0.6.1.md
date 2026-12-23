# GoalCUA v0.6.1 Review Record

## Assessment

Ready to publish as a local macOS prototype.

## Trigger

Discussion feedback identified a false-pass class: an element can exist in the accessibility tree while being outside the visible window or screen.

## Fix

- Added `element_visible` success criteria.
- macOS driver records AX bounds, window bounds, display bounds, visibility and visible ratio.
- Visibility ratio is `min(window_ratio, max(display_ratios))`; missing window/display fails closed.
- `min_visible_ratio` must be a finite number between 0 and 1.
- Offscreen and partially visible regression tests added.

## Verification

- `uv run pytest`：183 passed。
- `uv build`：sdist 与 wheel 构建成功。
- Independent focused review：no open Critical/Important。

## Boundary

AX geometry visibility does not prove freedom from occlusion by other windows. Real macOS E2E remains required.
