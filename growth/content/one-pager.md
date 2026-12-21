# GoalCUA One-Pager

## 一句话

GoalCUA 是一个目标驱动、产出可验证的计算机使用执行层愿景项目。

## 问题

现有 CUA 擅长执行动作，但经常把“界面变化”误认为“任务完成”。文件生成了、按钮点了、接口返回 200，都不等于产出正确，也不等于副作用干净。

## 方案

GoalCUA 探索以下闭环：

```text
Intent → Strategy → Plan → Execute → Verify → Audit
```

核心设计：

- Artifact Contract：执行前定义产出、验收标准和允许副作用。
- 严格闭环：动作后重新观察，验证失败后重新规划或停止。
- Strategy：优先 API、CLI、浏览器或脚本，CUA 只是执行器之一。
- Policy as code：应用、文件、网络和审批边界由系统执行。
- 审计回放：记录决策、动作、验证和人工介入。
- 有边界 RSI：自动改进必须生成 diff，通过离线评测、人工批准和灰度发布。
- MCP 执行层：其他 Agent 提交目标与契约，获得产物、证据和 trace。

## 当前状态

- Vision / RFC / Concept demo。
- 尚未实现生产运行时。
- 没有性能或用户成果声明。
- 正在寻找设计伙伴与真实失败案例。

## 适合谁

- Agent 框架与 MCP 工具开发者。
- 本地模型与 self-hosted AI 用户。
- CUA、browser automation、RPA 研究者。
- 关注 Agent 安全、审计和回放的团队。

## 如何参与

- 评审 Artifact Contract RFC。
- 提交一个“执行成功但产出错误”的脱敏案例。
- 参与 Benchmark v0.1 讨论。
- 探索 MCP 执行层或应用适配器。

## 链接

- 项目首页：https://abelwangyabo.github.io/goal-cua/
- GitHub：https://github.com/AbelWangYaBo/goal-cua
