# GoalCUA 设计伙伴外联手册

> 本地草稿，不授权实际发送。当前 GoalCUA 是愿景/RFC 项目；联系话术不得暗示已有生产产品、性能数据或合作伙伴。不要群发、 scraping 私人邮箱或编造具体联系人。

## 外联目标

第一阶段不是获客，而是获得**可审查的失败案例和契约反馈**。合格伙伴应满足至少一项：

1. 经历过“Agent/RPA 执行成功但产物错误”；
2. 能说明现有验证器、回放或策略的缺口；
3. 愿意用脱敏任务共同设计 Artifact Contract；
4. 愿意对设计提出反驳，而不仅是表达兴趣。

## 通用联系话术

### 冷启动短消息（开发者/社区）

```text
Hi — I'm exploring GoalCUA, an early-stage design for a goal-driven computer-use execution layer. The core idea is to verify an agreed artifact and its side effects instead of treating a successful click as task completion.

I'm not launching a product or asking for a demo. I'm looking for one concrete failure case: a workflow that completed but produced the wrong output, and what evidence your verifier was missing.

If that overlaps with your work, would you be open to a 20-minute critique? A synthetic or sanitized example is enough.
```

### 技术维护者/研究者

```text
I read your work on <specific public artifact> and noticed <one accurate, specific observation>. I'm drafting an Artifact Contract and strict verification loop for computer-use tasks, and I'd like to stress-test the design against <their known failure mode>.

GoalCUA is still a vision/RFC project. No performance claims yet. Would you be willing to review a one-page contract sketch and tell me which verification claim is least defensible?
```

发送前必须替换两个占位符，并确认公开材料中的描述准确；无法具体化就不要发送。

### 团队运营/QA 负责人

```text
We're researching why some automation workflows report success while delivering an incorrect artifact. GoalCUA is an early design exploration around pre-defined output contracts, verification evidence, and side-effect reporting.

Before building anything, I'd like to understand one recurring false-success case in your workflow: what looked complete, what was actually wrong, and how it was detected. A 20-minute conversation, no data sharing required.
```

### 设计伙伴邀请（完成首次交流后）

```text
Thanks for the failure case. The part I still cannot specify is <open design question>. Would you be open to a 3-session co-design review?

Session 1: define one synthetic task and its contract.
Session 2: red-team the verifier and failure behavior.
Session 3: review replay and policy boundaries.

This is design feedback, not a commitment to use or promote a product. We'll only quote your workflow with explicit permission.
```

## 20 类设计伙伴与筛选标准

| # | 类型 | 为什么适合 | 定制联系话术切口 | 通过标准 | 淘汰信号 |
| --- | --- | --- | --- | --- | --- |
| 1 | Browser automation / Playwright 维护者 | 熟悉 DOM、网络、下载和重试的真实失败 | “哪些 wait 条件最容易产生假阳性？” | 能给出至少一个可复现的 false-success 场景 | 只谈框架功能，不讨论产物正确性 |
| 2 | CUA / computer-use 评测研究者 | 知道轨迹指标和任务成功指标的缝隙 | “你的 benchmark 如何定义 done？” | 愿意共同定义验证证据与失败分类 | 只提供单一跑分，不开放任务定义 |
| 3 | Agent evaluation / harness 开发者 | 能把失败样例变成回归测试 | “怎样把一次错误产物固化成 mutation test？” | 有负向样例或变异测试经验 | 只关注排行榜和平均分 |
| 4 | MCP server 开发者 | 关心工具返回值、trace 和幂等 | “客户端怎样区分执行成功与结果可验证？” | 愿意审查 `run_task` 输入输出 | 只想增加工具数量，不讨论错误语义 |
| 5 | RPA 迁移从业者 | 有大量旧流程和隐藏业务规则 | “旧机器人误报成功时，人工最后检查什么？” | 能描述一个脱敏流程和兜底步骤 | 把目标理解为替旧机器人换 UI |
| 6 | 财务运营 / 月结团队 | 对期间、合计、凭证和审计高度敏感 | “报表能打开之后，你还会核对哪些不变量？” | 愿意用合成数据定义验收规则 | 要求提供真实敏感数据作为入场条件 |
| 7 | 数据运营 / 数据 QA | 熟悉 schema、freshness、provenance | “数据管道里哪类错误最常晚被发现？” | 能列出可机器检查的数据质量规则 | 只讨论模型生成内容，不讨论数据正确性 |
| 8 | 企业软件 QA / SDET | 擅长设计端到端验证和失败注入 | “你会怎样注入一个假成功？” | 愿意共同设计负向与故障测试 | 测试仅依赖最终截图 |
| 9 | 安全与 policy engine 工程师 | 能把权限约束落到动作边界 | “deny 决策需要保留哪些上下文？” | 能审查策略输入、版本和审计记录 | 认为提示词已足够表达权限 |
| 10 | 审计 / 合规自动化从业者 | 关注证据链、可追溯和最小权限 | “审计员会追问哪些无法从 trace 回答的问题？” | 能给出证据完整性检查清单 | 要求把敏感日志默认长期保存 |
| 11 | 可观测性 / trace 平台开发者 | 关心跨步骤因果和回放 | “什么信息缺失会让 trace 无法复现？” | 愿意审查 trace schema 和证据引用 | 只提供链路可视化，不讨论复现 |
| 12 | CRM / RevOps 自动化开发者 | 有大量状态流转和重复副作用风险 | “写入 CRM 成功后，你如何确认下游真的更新？” | 能描述 readback、幂等和去重策略 | 只关心减少点击次数 |
| 13 | 客服工单 / 支持运营自动化团队 | 长尾 GUI、规则例外和人工兜底并存 | “哪些工单看似处理完，实际下一轮又回来了？” | 有明确的 false-success 案例和检测方式 | 无法描述失败后的实际成本 |
| 14 | 招聘 / 人事运营自动化开发者 | 状态敏感、隐私要求高、误操作代价大 | “哪些动作必须人工确认，为什么？” | 愿意讨论隐私、审批和回放边界 | 希望绕过权限换取全自动 |
| 15 | 采购 / 审批流程自动化团队 | 多系统、不可逆动作和部分完成常见 | “提交超时后，你如何判断是否已经生效？” | 能定义副作用确认与恢复策略 | 把所有超时都当未发生 |
| 16 | Local-first / 离线优先开发者 | 与默认本地、数据不出域的方向契合 | “离线回放需要记录哪些非确定性？” | 重视数据最小化和本地证据 | 只寻找云端模型 wrapper |
| 17 | Indie hacker / 小型 SaaS 创始人 | 可能亲自维护真实自动化流程 | “有没有一个你不敢完全交给 Agent 的流程？” | 有明确任务、每周真实使用频率 | 只有产品 idea，没有工作流 |
| 18 | 高校 Agent / HCI 实验室 | 能研究人机协作、失败解释和信任校准 | “用户何时应该接管，界面需要展示什么证据？” | 愿意做任务研究而非只做 demo | 只追求视觉惊艳的演示 |
| 19 | Low-code / 内部工具平台工程师 | 面临权限、审计和多租户隔离 | “执行层怎样把 policy 结果传给低代码平台？” | 能提供权限模型和失败语义反馈 | 只希望 GoalCUA 生成页面 |
| 20 | Accessibility / macOS automation 开发者 | 理解观察能力缺失和状态敏感操作 | “哪些 UI 状态无法可靠从可访问性树获得？” | 愿意提供观察失败案例和降级策略 | 假设视觉回退总能解决 |

## 分层外联节奏

### 第一层：10 个高信号对象

优先选择有公开失败讨论、评测工作或具体工具实现的开发者/维护者。每人只发一条定制消息，不群发。

### 第二层：10 个相邻领域对象

从 MCP、数据 QA、policy、trace 中找能审查契约边界的人。目标不是数量，而是补齐验证、权限和回放视角。

### 第三层：5 个真实流程持有人

只接触愿意描述脱敏失败案例的团队。没有具体任务，不进入“设计伙伴”名单。

## 筛选问题（20 分钟首次交流）

1. 请描述一个“执行成功但结果错误”的任务。
2. 旧系统依据什么信号判断完成？
3. 错误是何时、被谁、如何发现的？
4. 如果可以增加一个机器检查，它应读取什么？
5. 哪些动作有外部副作用？如何确认没有重复？
6. 失败后当前的人工兜底是什么？
7. 哪个验证规则最容易被写错？
8. 是否愿意用合成任务参与 3 次契约审查？

## 记录字段

每次交流只记录必要信息：

```text
partner_id
category
public_reference
failure_case_summary
missing_evidence
side_effects
contract_feedback
open_question
permission_to_quote: yes/no
next_step
```

不记录私人敏感信息，不在未获许可时保存完整流程截图或业务数据。

## 停止与升级规则

- 连续 20 条高度定制消息无回复：暂停扩大名单，先检查定位和话术，不增加发送量。
- 有回复但无具体失败案例：转入内容互动，不称为设计伙伴。
- 伙伴要求真实敏感数据：拒绝作为设计前提，改用合成数据或脱敏 schema。
- 伙伴要求性能承诺：说明当前没有数据，不承诺日期或成功率。
- 出现高质量反驳：升级为联合设计讨论；出现明显安全风险：停止外联细节，先审查设计。
