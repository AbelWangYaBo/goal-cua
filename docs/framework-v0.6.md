# GoalCUA Framework v0.6

## 模型客户端

- `ModelClient` 支持 OpenAI-compatible `/chat/completions`。
- 端点信任等级与数据等级在请求前校验。
- API key 只从环境变量读取。
- 禁用重定向，流式增量限制响应大小并检查 cooperative deadline。
- 非 loopback 端点强制 HTTPS。
- 支持 JSON response format。

## Computer Task Runner

- `ComputerGoal` 定义目标、允许应用、成功条件、最大步数、模型信任与优先级。
- `ComputerPolicy` 对应用与动作做默认拒绝。
- `open` 目标必须是允许列表内的应用。
- `ComputerTaskRunner` 实现：

```text
observe → route model → single action → policy → execute → new observation → verify
```

- 模型每次只返回一个 JSON action。
- 截图以 data URI 注入 vision 消息。
- macOS 驱动读取 Accessibility 元素并支持 `element_id` AXPress。
- `done` 必须经过成功条件验证。
- 支持 `element_present`、`element_visible` 与 `manual` 成功条件。
- 支持 `visual` 成功条件：使用 vision 模型对最新截图进行 JSON 判定。
- `element_visible` 根据 AX bounds、窗口 bounds、屏幕 bounds 与可见比例验收。
- 可选写入审计 trace。
- trace 包含 observation、action、result 与终态。
- trace 对目标、AX 元素名称与输入文本做 SHA-256 脱敏，文件权限为 0600。

## 设备预检

`goalcua-device-check` 检查：

- macOS 平台。
- Accessibility 权限。
- Screen Recording 权限。
- `screencapture` 可用性。
- Python 版本。

真实设备验证清单见 [device-validation.md](device-validation.md)。

Windows 驱动与设备预检见 [windows-support.md](windows-support.md)。

Browser 驱动见 [browser-support.md](browser-support.md)。

## 边界

- Computer Task Runner 仍是原型，尚未在真实 macOS 设备上执行端到端任务。
- 当前成功验证以 Accessibility 元素或人工确认为主，视觉模型验证尚未接入。
- 浏览器、Finder、Office 等应用适配器尚未实现。
- 多租户暂缓。
