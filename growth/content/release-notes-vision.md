# GoalCUA — Vision Announcement

## 短版本

今天开始公开 GoalCUA 的愿景：一个目标驱动、产出可验证的计算机使用执行层。

我们关注的不再是“Agent 能不能点对按钮”，而是：

- 为什么执行这个动作；
- 为什么选择 CUA，而不是 API 或脚本；
- 产出是否满足任务目标；
- 失败能否恢复；
- 决策、动作和验证能否审计与回放。

当前仍是 RFC 与概念演示阶段，不代表生产可用。欢迎参与 Artifact Contract、严格闭环和有边界 RSI 的讨论。

## 中等版本

GoalCUA 是一个愿景项目，探索把 CUA 从“动作执行器”升级为“对产出负责的执行层”。

核心闭环：

```text
Intent → Strategy → Plan → Execute → Verify → Audit
```

我们正在定义：

1. Artifact Contract 与 Definition of Done。
2. 严格观察—执行—验证闭环。
3. Policy as code 的安全边界。
4. 目标级 MCP 接口。
5. 有边界 RSI：允许改进工作流，不允许自动修改安全内核。

目前没有生产实现，也不宣称解决模型能力上限。我们更关注模型单独难以提供的系统工程：验证、治理、审计、恢复和跨工具执行。

如果你在做 Agent、CUA、MCP、本地模型或自动化平台，欢迎提交真实失败案例，参与 RFC 与 Benchmark 讨论。

## 一句话版本

GoalCUA：让 Agent 不只操作电脑，更为结果负责。
