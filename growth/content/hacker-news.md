# Hacker News 发布包

> 状态：本地草稿，尚未发布。GoalCUA 当前是愿景与早期探索项目；发布时不得把概念演示、规划中的接口或路线图写成已实现能力。

## 当前阶段：只做 RFC / 失败案例征集

在真实 MVP 出现之前，不使用 Show HN 标题，不占用产品发布位。当前只适合在 GitHub Discussions、定向评审和少量技术社区发起“设计反馈”讨论。

当前 CTA：

1. 提交一个“执行成功但产出错误”的脱敏案例。
2. 评审 Artifact Contract RFC。
3. 对 Benchmark v0.1 提出可复现任务与指标建议。

## MVP 后启用的 Show HN 标题

**Show HN: GoalCUA – Designing computer use around verified outcomes**

备选说明：标题强调 “designing”，避免让读者误以为已有生产可用的执行层。

## 备选标题

1. **Show HN: GoalCUA – An RFC for verified computer-use outcomes**
2. **Show HN: GoalCUA – What if computer-use agents returned evidence, not clicks?**
3. **Show HN: GoalCUA – Contract-first computer use, before the implementation**
4. **Show HN: GoalCUA – Designing a policy-checked execution layer for other agents**
5. **Show HN: GoalCUA – The unit of success should be an artifact, not a trajectory**
6. **Show HN: GoalCUA – A vision for bounded RSI and replayable computer use**

不推荐：“autonomous”, “production-ready”, “self-improving”, “solves CUA reliability”。这些词会暗示当前没有证据支持的能力。

## 正文

```text
Show HN: GoalCUA – Designing computer use around verified outcomes

I'm sharing GoalCUA, an early-stage vision/RFC project about a different unit of success for computer-use agents: not "the click worked," but "the requested artifact passed checks we agreed on before execution."

Important status note: this is not a production runtime yet. The repository currently contains the product thesis, conceptual interface sketches, and design direction. The task replay on the site is an illustrative animation, not a live agent run.

The problem I'm trying to solve:

A trajectory can look perfect while the outcome is wrong. A file saves but has the wrong period. A web form returns 200 but the change did not persist. A workflow clicks through ten screens and produces a spreadsheet that no downstream consumer can trust. Screenshots and DOM changes are useful observations, but they are not a general definition of task completion.

GoalCUA explores a strict loop:

Intent -> Strategy -> Plan -> Execute -> Verify -> Audit
   ^                                      |
   +--------- failure / recovery ---------+

CUA is only one executor. An API, CLI, browser automation, or direct file operation may be safer and more reliable for the same goal. The executor is chosen after the goal, constraints, and artifact contract are known.

The central design object is an Artifact Contract. Before execution, it describes the expected output, its schema and invariants, what evidence a verifier must produce, and which side effects are allowed. A simplified proposed MCP input looks like this:

{
  "tool": "run_task",
  "goal": "Prepare the October expense summary",
  "constraints": {
    "apps": ["Finder", "Numbers"],
    "network": "deny"
  },
  "artifact": {
    "type": "xlsx",
    "checks": ["schema", "period", "totals", "checksum"]
  }
}

The proposed response is not just "success." It includes the artifact, verification evidence, a trace ID, a side-effect report, and a replay handle. Policy is treated as executable code: app scope, file scope, network egress, approvals, and irreversible-action rules are checked before and after execution.

I'm also interested in bounded RSI, but the boundary is deliberately boring: proposed improvements must appear as reviewable diffs and pass offline replay, regression checks, human approval, and staged rollout. They cannot rewrite the security kernel, network policy, or permission model.

What I would most like feedback on:

1. Where should an Artifact Contract end and domain-specific business logic begin?
2. Which verifier evidence is credible enough to return "verified" without becoming a false guarantee?
3. How should replay distinguish deterministic re-verification from dangerous re-execution of side effects?

If you work on browser agents, MCP servers, evaluation harnesses, policy engines, or audit/replay systems, I'd especially like a concrete failure case from your workflow. A task that "completed" but was wrong is more useful than a benchmark leaderboard.

GoalCUA is currently a vision project with no production deployment or measured performance claims. I'm looking for design partners and adversarial feedback before committing to a runtime architecture.
```

发布前检查：只在已有可运行 MVP、可复现 Demo 或真实 Benchmark 证据时启用本段。把公开仓库地址补到正文末尾；只使用真实可访问的 URL。若届时仍无公开仓库，改为“本地设计稿，可按需提供”，不要伪造 GitHub 链接。

当前公开入口：

- https://github.com/AbelWangYaBo/goal-cua
- https://abelwangyabo.github.io/goal-cua/growth/demo/
- https://github.com/AbelWangYaBo/goal-cua/discussions/1

## 发布时机

- 当前没有生产运行时：不发布 Show HN，只发 RFC 摘要或失败案例征集。
- 首选窗口：周二至周四，北美东部时间 09:00–11:00（新加坡时间 22:00–次日 00:00）。
- 次选窗口：周二至周四，北美东部时间 14:00–16:00（新加坡时间次日 03:00–05:00），但作者需要在线回复。
- 首发尽量选一个维护者能连续 3 小时回复的窗口；不要为了“整点”牺牲回复质量。
- 不在周五下午或大型模型/产品发布同日首发。节假日前后先观察讨论质量，再决定是否发布。
- 发布前 24 小时只做最终校对，不再加功能或改叙事。发布后 48 小时内不重复开帖“补充宣传”。

## 回复原则

1. **先纠正错误前提。** 如果评论把项目当成已完成的 CUA 产品，第一句就说明当前是愿景/RFC 阶段。
2. **区分证据与愿景。** “设计目标”“拟议接口”“已实现”分开说；不拿页面动画当运行结果。
3. **用失败案例换技术深度。** 请评论者给出任务、期望产出、实际产出和缺失的验证器，而不是只争论 “agentic” 定义。
4. **不防御性反驳 CUA。** 承认点击轨迹、DOM 和截图有价值；GoalCUA 讨论的是它们是否足以证明业务任务完成。
5. **不承诺路线图日期。** 对“何时支持 X”回答取决于设计伙伴任务、验证器边界与安全审查，不给虚构日期。
6. **不泄露伙伴数据。** 讨论失败案例时只使用脱敏、合成或已获许可的材料。
7. **把高质量问题转成公开设计记录。** 回复后补充进 Artifact Contract、验证或 replay RFC，并注明是开放问题。
8. **不刷票、不换小号、不诱导点赞。** 维护者可以解释、感谢和追问，但不组织“捧场”。

## 发布后 48 小时动作

- 0–2 小时：每 15 分钟查看一次；优先回复技术质疑、失败案例和安全边界问题。
- 2–24 小时：每 2–3 小时回复一次；把重复问题合并成一个清晰回复，不复制粘贴刷屏。
- 24–48 小时：整理未决问题，发给真正相关的设计伙伴，形成下一轮访谈清单。
- 48 小时后：写一页内部复盘：哪些问题改变了设计，哪些流量带来了合格伙伴，哪些只是围观。
