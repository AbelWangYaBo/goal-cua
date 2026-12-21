# GoalCUA v0.6.0 Review Record

## Assessment

Ready to publish as a local macOS prototype. Real device GUI E2E remains required.

## Verification

- `uv run pytest`：176 passed。
- `uv build`：sdist 与 wheel 构建成功。
- `goalcua-device-check`：platform、Accessibility、Screen Recording、screencapture、Python 全部通过。
- `git diff --check` 与 `compileall`：通过。

## CUA Loop Closure

- OpenAI-compatible 模型客户端：trust/data class、API key env、HTTPS、流式大小限制、deadline。
- macOS Accessibility 元素遍历、element_id 映射与 AXPress。
- 截图 data URI 注入 vision 消息。
- 严格单动作闭环与最新 observation 绑定。
- 应用与 open 目标白名单，URL/任意路径拒绝。
- element_present 非空名称校验，manual 需人工确认。
- trace 记录 observation/action/result/terminal，并对敏感字段 SHA-256 脱敏，文件权限 0600。
- 模型、驱动、策略异常统一转换 failed/blocked 终态。

## Boundaries

- 尚未在真实 macOS 设备执行端到端 GUI 任务。
- 尚未验证真实模型端点的视觉理解与动作质量。
- 浏览器、Finder、Office 等应用适配器尚未实现。
- 真实云 KMS/HSM、生产透明日志/Witness、真实 VM 逃逸仍待验证。
- 多租户暂缓。
