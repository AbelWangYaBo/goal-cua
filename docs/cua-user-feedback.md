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

## Skydive 代表的当前 CUA 水平

OpenAI Skydive 不是把 RPA 流程换成自然语言，而是改变了 CUA 的交互模型：

- 持续桌面视频流 + 实时音频输入，不再逐步截图等待。
- 默认响应速度较上一代 computer use 快约 17 倍，最快模式约 26 倍。
- 真实任务平均耗时从约 11 分钟降到约 2 分钟，准确率保持相近。
- 可以用语音或文字跨应用完成任务，并在执行过程中随时补充、修改和纠偏。
- 能用自己的光标、箭头、图画和注释指导用户操作。
- 用户移动鼠标或输入即可接管，双击 Esc 或点击停止可结束任务。

首批用户实测已覆盖：

- 跨应用抓取 YouTube 数据并写入 Google 文档。
- 从 X 搜索内容并把链接回填到其他应用。
- 用语音控制 Spotify 切歌。
- 在 Photoshop 中指导图层蒙版操作，并用屏幕箭头指出工具位置。
- 进入 Premiere/iMovie 剪片。
- 修改旧数据库、取消云端账号、整理文件。
- 打开新生成的策略游戏并通过实时观察学习玩法。

这些任务共同点是：跨应用、非结构化、现场判断、持续纠偏、结果导向。它们不是固定 RPA 流程。

Skydive 仍有成本、额度、过度积极、确认不足、提示词注入和 occasional wrong-target 等问题，但这些问题不能否定其能力已经跨过“可用”的门槛。

## GoalCUA 的产品边界

GoalCUA 不复制 Skydive，而是把“把事情做对”作为核心差异：

- 实时性、跨应用协作、开放目标和创意任务都属于 Goal 能力，不是可选项。
- 边做边纠偏、用户随时接管必须与执行过程一致。
- 屏幕侧持续视觉输入需要支持，并由 LLM 决定如何消费变化。
- 用户侧语音输入暂缓，先支持文字纠偏、鼠标/键盘接管和停止。
- 所有实时动作仍必须绑定 observation、策略和验证证据；不能为了速度放弃 Artifact Contract。

## 由此推导的 Next Capabilities

1. **持续屏幕观察**：屏幕流 + AX/DOM 变化检测，只把有意义的状态变化交给规划层。
2. **事件驱动执行**：模型可以在完整计划形成前开始低风险动作，但每个动作仍受策略和 observation 绑定约束。
3. **实时纠偏**：用户文字指令、鼠标/键盘活动或停止信号立即暂停当前计划，从最新已验证状态重规划。
4. **跨应用 Goal 编排**：应用会话、焦点、窗口和驱动统一编排，支持研究、创作、办公等长任务。
5. **视觉与业务双重验证**：既验证界面状态，也验证最终产物和业务状态。

## RPA 与 CUA 的边界

固定流程、固定字段、固定选择器的“导出 → 清洗 → 录入”本质上是 RPA。CUA 原生场景必须包含以下至少一项：

- 输入是非结构化或格式持续变化的。
- 界面无法提前穷举，Agent 必须根据当前屏幕现场判断。
- 流程中会出现缺失信息、冲突数据、异常弹窗或隐藏状态。
- Agent 需要决定何时继续、何时重试、何时询问或升级给人。
- 成功标准不是“点击完成”，而是业务状态或产物被独立验证。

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
| 杂乱发票/报销 intake | 高频、格式多变、异常多 | 版式各异的 PDF、缺失字段、政策判断、动态表单、澄清提问 | 高 |
| 财务对账调查 | 专业判断价值高 | 银行流水/ERP/邮件 unstructured 数据、匹配决策、异常解释 | 高 |
| 客服问题诊断与解决 | 自由文本、多知识源、需升级判断 | 工单理解、截图/日志分析、知识检索、修复操作、升级 | 高 |
| 无障碍桌面助手 | 需求真实、界面不可预知 | 任意应用导航、隐藏路径、界面解释、用户控制 | 高 |
| 软件 QA 回归 | 替代部分手工冒烟 | 长流程、动态页面、误报/漏报、截图证据 | 高 |
| 无障碍辅助 | 社会价值高、需求真实 | 非视觉交互、界面解释、控制权、可访问性 | 中高 |
| 采购/预订/支付 | 用户愿望强 | 高风险、验证码、支付安全、反自动化 | 低，适合人工接管 |

## 建议优先验证的三个 CUA 原生场景

### 1. 跨应用研究与内容生产

输入：一个开放研究目标，例如“调研某领域三个产品，整理成带引用的报告并生成演示文稿”。

流程：Agent 跨浏览器、文档和幻灯片应用检索、阅读、综合、写作、排版；用户可以随时说“换个角度”“压缩到三页”“把这张图放大”。

验证：来源引用、内容完整性、版式可读性、用户纠偏响应、最终文件独立打开和 checksum。

### 2. 创意软件实时协作

输入：用户的口头或文字目标，以及 Photoshop、Premiere、Figma 等应用中的真实项目。

流程：Agent 观察当前界面 → 指出工具位置 → 执行或指导操作 → 根据用户反馈实时调整 → 保存并验证最终产物。

验证：任务完成度、误操作率、纠偏响应时间、最终视觉结果、用户接管体验。

### 3. 实时软件学习与指导

输入：用户在当前应用中提问，例如“这个按钮在哪里”“帮我把图表改成条形图并移动图例”。

流程：Agent 在当前屏幕上绘制箭头/注释 → 解释界面 → 在用户允许后代为操作 → 用户随时接管或改目标。

验证：指导准确性、操作正确率、接管延迟、用户理解度、是否造成不可逆副作用。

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
- Skydive 官方说明：https://help.openai.com/zh-hans-cn/articles/20001745-using-skydive-on-mac-and-windows
- Skydive 发布：https://community.openai.com/t/meet-skydive-use-your-computer-at-the-speed-of-thought/1431315
- Skydive 首批实测：https://post.smzdm.com/p/a3mrm8r5/
- ZDNET 编辑体验：https://www.sohu.com/a/1115391910_122066678
