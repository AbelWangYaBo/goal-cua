# Round 1 — Critical Review Fixes

## 已修复

### P0

- Demo 不再接受任意目标：非预设目标进入“需要新的 Contract”，不会执行固定发票剧本。
- 首页增加“体验概念 Demo”和“提交失败案例”入口。
- 发布策略统一：当前只做 RFC/失败案例征集，Show HN 等待真实 MVP。

### P1

- MCP 请求只保留 Contract 内的 `side_effect_policy`，移除顶层重复 policy。
- MCP 响应增加 `replay.mode`、`replay.handle`，机器终态统一为 `succeeded`。
- Benchmark 增加可复现 fixture、期望结果和独立验证器；`completeness` 纳入 task 与 trace。
- Benchmark 产物改为真实 `invoice-summary.csv`，验证器同时检查源数据与汇总产物，不再用源文件校验冒充 xlsx 产物。
- 分镜按实际 Demo 重写：失败原因是合计不一致，不是缺发票。
- Quality gate 增加首页入口、Demo 拒绝逻辑、MCP 结构、task/trace 一致性和 verifier 实跑检查。
- 新增首 14 天单渠道计划与失败案例 issue 模板。

## 真实验证

- 非预设恶意目标：被拒绝，未执行任何操作。
- 预设发票任务：验证失败 → 重新规划 → 4/4 证据通过。
- 暂停/继续：状态正确切换，恢复后继续执行。
- 恢复态绕过：失败后目标输入被禁用；恢复函数再次校验预设目标，拒绝跨目标恢复。
- 首页 Demo 链接：真实 Chrome 点击后进入 Demo。
- Benchmark verifier：实跑输出 `status=succeeded`，6 项检查通过。
- 本地录屏：33.9 秒 MP4，覆盖执行、失败、恢复和验证通过。

## 待确认

- 公开仓库与 Pages 尚未推送 `growth/`，这是用户要求的“只保存在本地”状态。
- 外部发布仍需在获得授权后执行，并先完成线上 URL 检查。
