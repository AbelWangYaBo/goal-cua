# GoalCUA Messaging Matrix

| 受众 | 主要痛点 | 核心信息 | 证据资产 | CTA |
| --- | --- | --- | --- | --- |
| Agent 框架开发者 | 设备执行散落在各 Agent 内部 | 把执行、验证、审计封装成 MCP 层 | `../mcp/`、`../rfc/002-strict-closed-loop.md` | 评审 `../mcp/run-task.example.json` |
| 本地模型用户 | 云端 CUA 的数据与成本边界 | 本地优先，模型可替换，策略可审计 | `../rfc/001-artifact-contract.md`、`../demo/` | 提交一个本地失败案例 |
| CUA 研究者 | 点击准确率不等于任务成功 | 用产出通过率和恢复率评价 CUA | `../benchmark/v0.1.md` | 运行 `../benchmark/verify_sample.py` 并提交反例 |
| 安全/审计团队 | Agent 行为不可解释、不可回放 | 决策、动作、验证、人工介入完整留痕 | `../rfc/003-bounded-rsi.md`、`../benchmark/sample-trace.jsonl` | 审查 trace 是否足以支撑回放 |
| 自动化开发者 | RPA 脆弱、跨工具编排困难 | 先选工具，再执行；CUA 是补充 | `../rfc/002-strict-closed-loop.md` | 提交一个适配器需求 |
| 企业创新团队 | 想要 Agent，但不敢给权限 | Policy as code，有边界 RSI | `../rfc/001-artifact-contract.md`、`../rfc/003-bounded-rsi.md` | 填写 `../outreach/design-partner-issue.md` |

## 语气原则

- 诚实：明确当前是愿景阶段。
- 具体：讲目标、契约、验证、trace，不讲空泛“智能”。
- 克制：不贬低其他 CUA，不宣称替代模型。
- 工程化：优先用 RFC、Demo、Benchmark 说话。
- 长期：不追逐一次性流量，吸引认同问题定义的人。
