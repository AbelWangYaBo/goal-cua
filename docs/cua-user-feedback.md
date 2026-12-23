# CUA 用户反馈与真实诉求调研

日期：2026-12-23

## 结论

CUA 用户的核心诉求不是“AI 能点击鼠标”，而是：

1. 把一件真实工作从头做完，而不是只完成其中几步。
2. 明确证明结果正确，而不是看到界面变化就宣布成功。
3. 出错时能停、能解释、能恢复、能让人接管。
4. 知道 Agent 代表了谁、能访问什么、做了哪些副作用。
5. 控制成本、延迟和数据外发风险。

TextEdit/Notepad 输入只能证明驱动连通性，不能证明业务价值。

## 用户反馈中的高频痛点

| 痛点 | 具体表现 | 对 GoalCUA 的启示 |
|---|---|---|
| 长任务中途失效 | 工作流前几步成功，随后因界面变化、上下文丢失或脚本错误失败 | 需要任务状态、约束记忆、失败归因和恢复点 |
| 假成功 | 元素存在但不可见；表单提交成功但业务状态未改变；报告数字错误 | 需要 Artifact Contract、独立验证和 fresh observation |
| 隐藏状态与约束丢失 | 忘记用户限制、忽略任务中途出现的新信息、该问却猜 | 需要显式约束、暂停提问和状态对账 |
| 黑盒执行 | 只看到“失败”，无法定位是哪一步、哪个证据出错 | 需要逐步 trace、截图/AX/DOM 证据和回放 |
| 无法接管 | 用户想停止或修正时只能中断整个任务 | 需要人工介入、审批和取消机制 |
| 验证码、登录、支付、反自动化 | 基础设施直接阻断，Agent 无法继续 | 需要人工接管点，不应尝试绕过安全机制 |
| 成本与延迟 | 多轮截图和长上下文导致 token、时间成本高 | 需要步数预算、局部观察、模型路由和成本指标 |
| 隐私与权限 | 截图可能包含敏感信息；Agent 可能越权 | 需要本地/内网执行、最小权限、脱敏和可审计授权 |

## 研究证据

- OpenAI Operator 早期用户反馈：复杂界面、幻灯片和日历任务不可靠；有用户花数小时配置流程，使用一两次后失效，却没有提前警告。
- Anthropic 将 computer use 明确描述为 experimental、cumbersome、error-prone；截图“翻页式”观察可能错过短暂通知和动作。
- OSWorld 2.0 指出当前 Agent 的失败不只是 GUI 控制，而是丢失约束、忽略任务中途信息、该问不猜、跳过验证以及无法恢复隐藏状态。
- TheAgentCompany 使用真实软件公司任务评测，最强 Agent 也只能自主完成约 30% 的任务，说明长流程专业任务仍远未解决。
- 对盲屏阅读用户的三周日记研究（1,258 条真实命令）显示：最佳 Agent 成功率约 52.5%；失败集中在界面定位、隐藏路径发现、约束丢失和终止识别。用户还需要界面解释、情境帮助和动作控制权。
- Microsoft Copilot Studio 明确说明：human supervision 是概率性行为，不能作为 fail-safe；高风险动作仍需确定性策略、隔离环境和验证。

## 真实业务场景候选

| 场景 | 业务价值 | 主要挑战 | GoalCUA 匹配度 |
|---|---|---|---|
| 发票/报销处理 | 高频、规则明确、可量化 | PDF/邮件附件解析、字段映射、审批、对账 | 高 |
| 跨系统数据迁移 | 老旧系统无 API 时价值巨大 | 导出、转换、逐条录入、异常处理、记录数核对 | 高 |
| 周报/运营报表 | 每周重复、跨应用取数 | 登录、日期筛选、导出、合并、图表、数字验证 | 高 |
| 客服工单处理 | 减少检索和起草时间 | 知识库检索、上下文理解、发送前审批 | 高 |
| 软件 QA 回归 | 替代部分手工冒烟 | 长流程、动态页面、误报/漏报、截图证据 | 高 |
| 无障碍辅助 | 社会价值高、需求真实 | 非视觉交互、界面解释、控制权、可访问性 | 中高 |
| 采购/预订/支付 | 用户愿望强 | 高风险、验证码、支付安全、反自动化 | 低，适合人工接管 |

## 建议优先验证的三个场景

### 1. 发票/报销处理

输入：合成发票 PDF、报销政策、员工信息。

流程：读取附件 → 提取字段 → 校验政策 → 打开内部报销网页 → 填写表单 → 提交前人工审批 → 生成对账 CSV。

验证：字段准确率、总金额、记录数、提交回执、审批记录、产物 SHA-256。

### 2. 跨系统 CSV 迁移

输入：旧系统导出的客户 CSV、新系统字段映射。

流程：导出 → 清洗 → 逐条录入 → 失败重试 → 生成迁移报告。

验证：源记录数、目标记录数、失败清单、抽样字段一致、幂等重跑。

### 3. 客服工单起草

输入：合成工单、知识库文档、回复模板。

流程：读取工单 → 检索知识库 → 起草回复 → 附证据 → 人工批准后发送。

验证：引用来源、回复完整性、审批绑定、发送回执、审计回放。

## GoalCUA 下一步应补充的验证指标

- 端到端任务成功率，而不只是动作成功率。
- 假成功率：Agent 宣称成功但独立验证失败的比例。
- 人工接管率与接管发生点。
- 失败恢复率和重试成本。
- 单任务 token、截图数、模型调用数和耗时。
- 产物可验证率：是否有独立 checksum/schema/业务状态证据。
- 审计完整性：是否能回放每一步而不重新执行副作用。

## 来源

- OpenAI Operator 介绍与限制：https://openai.com/index/introducing-operator/
- OpenAI 用户反馈：https://community.openai.com/t/openai-operator-preview-warning/1378843
- Anthropic computer use：https://www.anthropic.com/news/3-5-models-and-computer-use
- OSWorld 2.0：https://arxiv.org/abs/2606.29537
- TheAgentCompany：https://proceedings.neurips.cc/paper_files/paper/2025/hash/0d744742f6fac4d1134c019b7cef3c8a-Abstract-Datasets_and_Benchmarks_Track.html
- 盲屏用户真实命令研究：https://arxiv.org/html/2612.07780
- Microsoft human supervision：https://learn.microsoft.com/en-ca/microsoft-copilot-studio/human-supervision-computer-use
- Cloud Security Alliance HITL：https://cloudsecurityalliance.org/blog/2026/11/19/human-in-the-loop-when-should-a-human-approve-an-ai-action
- Manus Browser Operator：https://www.manus.im/docs/features/browser-operator
