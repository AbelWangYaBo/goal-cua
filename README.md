# GoalCUA

**Goal-driven computer use. Verified outcomes.**

GoalCUA 是一个目标驱动、产出可验证的计算机使用执行层愿景项目。

它探索的不是“另一个会点鼠标的 Agent”，而是：

- 理解为什么操作电脑；
- 选择 API、浏览器、脚本或 CUA 中最合适的工具；
- 为任务定义产出契约与完成条件；
- 执行后验证产出，而不是只看界面变化；
- 保留完整审计、谱系与回放证据；
- 作为其他 Agent 的 MCP 执行层；
- 在明确边界内支持 RSI。

> 当前仍是愿景与早期探索阶段，尚未实现生产可用能力。页面中的任务、指标与回放均为产品概念示意。

## 核心原则

1. **Goal first**：目标和约束先于动作。
2. **Artifact contract**：先定义什么是合格产出。
3. **Verify before done**：验证通过才算完成。
4. **Policy as code**：安全边界由系统执行。
5. **Replayable by design**：决策、动作、验证和人工介入都可追溯。
6. **Bounded RSI**：自动改进不能修改安全内核、网络出口和权限模型。

## 系统闭环

```text
Intent → Strategy → Plan → Execute → Verify → Audit
   ↑                                      │
   └──────────── failure / recovery ─────┘
```

CUA 只是 Execute 层的一种执行器。官方 API、CLI、浏览器自动化和直接文件操作都可能比 CUA 更合适。

## MCP 方向

主要接口面向目标与产出，而不是坐标：

```json
{
  "tool": "run_task",
  "goal": "生成本月发票汇总",
  "constraints": {
    "apps": ["Finder", "Excel"],
    "network": "deny"
  },
  "artifact": {
    "type": "xlsx",
    "checks": ["schema", "totals", "checksum"]
  }
}
```

返回的不只是“执行成功”，还包括：

- artifact；
- verification evidence；
- trace id；
- side-effect report；
- replay handle。

## 关于未来

模型能力提升可能吸收一部分界面理解与规划能力。GoalCUA 关注的是更难被模型单独替代的部分：目标管理、产出验证、权限边界、审计回放、恢复机制和跨工具可信执行。

## 状态

- 愿景定义：进行中
- 系统实现：尚未开始
- MCP 协议：规划中
- 有边界 RSI：规划中

## License

MIT
