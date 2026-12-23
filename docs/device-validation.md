# GoalCUA 真实设备验证清单

## 1. 环境准备

- 在一台非主力 macOS 设备或测试账户上验证。
- 安装 Python 3.11+ 与 `uv`。
- 运行 `uv sync`。
- 给运行 GoalCUA 的终端/应用授予 Accessibility 与 Screen Recording 权限。
- 准备一个允许列表内的测试应用，例如 TextEdit 或自带的 FixtureApp。

## 2. 权限预检

```bash
uv run goalcua-device-check
```

所有项目应为 `passed: true`。

## 3. 最小闭环任务

建议第一个任务：

- 打开 TextEdit。
- 输入固定测试文本。
- 使用 `element_present` 或 `manual` 成功条件。
- 最大步数设置为 6。

验证重点：

- 观察是否包含正确 active app 与元素。
- 模型是否每次只返回一个动作。
- 动作是否带最新 `observation_id`。
- 执行后是否重新观察。
- 成功条件是否基于新观察。
- 元素存在但位于窗口/屏幕外时，`element_visible` 必须失败。
- 部分可见元素必须按 `min_visible_ratio` 阈值判断。

## 4. 安全边界

- 切换到允许列表外应用，确认任务被 blocked。
- 撤销 Accessibility 权限，确认 fail-closed。
- 断开模型网络，确认任务失败且不继续点击。
- 在观察后手动切换前台应用，确认旧 observation 被拒绝。

## 5. 审计与回放

- 检查 trace 是否包含每次 observe、action、result。
- 确认 trace 不包含输入文本、AX value 或目标原文等敏感内容。
- 确认失败任务有明确终态。
- 确认 replay 不重新执行副作用。

## 6. 记录

至少记录：

- macOS 版本、设备型号、CPU/内存。
- 模型端点、模型版本、信任等级。
- 权限状态。
- 任务目标、步数、耗时、失败原因。
- trace 路径与最终 observation。
