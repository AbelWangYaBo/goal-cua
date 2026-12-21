# CUA / Computer Use 市场对比与 GoalCUA 研究方向

> 调研截至 2026-12-21。本文只讨论公开能力，不代表独立实测排名。

## 结论

市场已分化为四层：

1. 模型原生 CUA：OpenAI Skydive、Claude Computer Use、Gemini Computer Use、UI-TARS、Fara。
2. 开源执行框架：Freefall、OpenAdapt、Agent S、Browser Use、Skyvern、Cua。
3. 企业自动化平台：UiPath、Automation Anywhere、Power Automate、MultiOn。
4. 评测基准：OSWorld、WebArena、VisualWebArena、AndroidWorld、Windows Agent Arena、WorkArena、TheAgentCompany。

2026 年 12 月的重要变化是 OpenAI Skydive 把 CUA 从“截图—思考—点击”推向实时屏幕流和语音流。但**速度提升不等于任务成功率提升**，17×/26× 是响应速度，不是验证能力。

真正稀缺的能力是：

> 证明事情做成了，并且证明没有做错。

## 能力矩阵

图例：■ 公开完整实现；◐ 部分实现或依赖客户端/模型判断；— 未找到公开实现。

| 产品 | 产出验证 | 严格闭环 | 副作用管理 | 审计回放 | Policy as code | 本地优先 | MCP | 有边界 RSI | 企业治理 |
|---|---|---|---|---|---|---|---|---|---|
| OpenAI Skydive | — | ◐ | ◐ | ? | — | — | — | — | ◐ |
| Claude Computer Use | — | ◐ | ◐ | ◐ | — | — | — | — | ◐ |
| Gemini Computer Use | — | ◐ | ◐ | — | ◐ | — | — | — | — |
| UI-TARS | — | ◐ | ◐ | ◐ | — | ■ | ■ | — | — |
| Fara | — | ◐ | ◐ | — | — | ■ | — | — | — |
| Freefall | ◐ | ◐ | ◐ | ◐ | ◐ | ■ | ■ | — | — |
| **OpenAdapt** | **■** | **■** | **■** | **■** | **■** | **■** | **■** | **◐** | ◐ |
| Agent S / Sai | ◐ | ◐ | ◐ | ◐ | — | ■ | ■ | ◐ | ◐ |
| Browser Use | ◐ | ◐ | ◐ | ◐ | ◐ | ■ | ■ | ◐ | ◐ |
| Skyvern | ◐ | ◐ | ◐ | ◐ | — | ■ | ■ | — | ◐ |
| Cua | ◐ | ◐ | ◐ | ◐ | ◐ | ■ | ■ | — | ◐ |
| UiPath | ◐ | ◐ | ◐ | ■ | ◐ | ◐ | ■ | — | ■ |
| Automation Anywhere | — | ◐ | ◐ | ◐ | — | ◐ | ◐ | — | ■ |
| Power Automate | — | ◐ | ◐ | ■ | ◐ | ◐ | — | — | ■ |
| MultiOn | — | ◐ | ◐ | ◐ | — | — | ■ | — | ◐ |

## 关键差异

### OpenAdapt 最接近“可验证执行内核”

OpenAdapt 把演示编译成 workflow bundle，执行前检查右记录与审批，保存后重新打开记录回读，并输出 VERIFIED、HALTED_BEFORE_EFFECT 或 RECONCILIATION_REQUIRED。它还提供 Ed25519 signed receipt。

这说明 GoalCUA 的方向不是凭空想象，但 OpenAdapt 更偏向可演示、可编译的数据录入，不是通用探索 Agent。

### UiPath / Power Automate 强在治理，不强在业务真值

企业平台拥有 RBAC、SSO、审批、审计、凭证和部署边界，但 CUA 的 DONE 仍不等于 system-of-record 真值。

### Freefall / Cua / Browser Use 强在执行工程

它们解决屏幕捕获、输入、后台执行、MCP 和模型路由，但验证仍主要依赖局部 UI 检查或事后模型判断。

### 原生模型强在感知与规划

UI-TARS、Fara、Claude、Gemini 强在 grounding 和动作生成，但安全边界与验证责任不能只压在模型里。

## 现有基准的缺口

- OSWorld 2.x 任务更长、更真实，但 binary 与 partial 分数不可混用，很多成绩为厂商自报。
- WebArena / VisualWebArena 偏受控网站，不测桌面副作用。
- AndroidWorld 测移动端状态，不外推桌面。
- WorkArena 偏单一企业平台。
- TheAgentCompany 是模拟公司，LLM evaluator 有噪声。

现有基准主要奖励最终状态，不足以回答：

- 是否发生未授权副作用？
- 写入失败后是否停止重试？
- 状态不明时是否进入对账？
- 证据是否可被第三方复查？
- 回放是否会重复外部动作？

## GoalCUA 值得深入研究的方向

| 优先级 | 方向 | 研究问题 | 价值 |
|---|---|---|---|
| P0 | System-of-record 验证与写入对账 | 无 API 应用如何证明保存成功？ | 直接解决假成功 |
| P0 | Policy-as-code 能力代理 | 所有 CUA/MCP/API 动作统一过闸 | 安全边界成为架构 |
| P0 | 假成功与副作用故障注入基准 | 保存失败、延迟、重复提交、权限撤销 | 定义下一代 CUA 评价语言 |
| P1 | 副作用事务、幂等与补偿 | click/type 如何具备事务语义 | 医疗/ERP/财务刚需 |
| P1 | 有边界 RSI | 技能编译、离线评测、人工批准、灰度回滚 | 可控自我改进 |
| P1 | 防篡改审计与确定性回放 | 签名证据链、脱敏回放 | 企业采购与事故复盘 |
| P2 | 本地优先混合感知 | AXTree + OCR + 本地小模型 | 16GB Mac mini 可运行 |
| P2 | 流式执行与严格闭环融合 | 动态 barrier 与 speculative execution | 兼顾速度与可靠性 |
| P2 | Prompt injection 来源追踪 | taint 传播与敏感动作重新授权 | 浏览器 CUA 共性风险 |
| P3 | 本地 MCP Gateway | 租户、配额、审计、审批、模型路由 | 商业化与生态 |

## 对 GoalCUA 当前实现的意义

当前 `v0.1.0` 已实现：

- Artifact Contract；
- 文件/网络策略门禁；
- 严格状态机；
- 独立产物验证；
- 副作用账本；
- 哈希链审计；
- evidence-only 回放；
- 有边界 RSI 骨架；
- MCP 工具接口。

下一步优先补齐：

1. 故障注入基准；
2. 能力代理动作分类；
3. 写入后 read-back 证据；
4. 签名收据；
5. 离线 RSI 评测与 canary。

## 来源

- OpenAdapt：https://docs.openadapt.ai/explanation/how-it-works/
- Freefall：https://github.com/walidboulanouar/freefall
- Agent S：https://github.com/simular-ai/Agent-S
- Browser Use：https://github.com/browser-use/browser-use
- Skyvern：https://github.com/Skyvern-AI/Skyvern
- Cua：https://cua.ai/docs/cua-driver
- UI-TARS：https://github.com/bytedance/UI-TARS
- OSWorld：https://osworld-v2.xlang.ai/
- WebArena：https://arxiv.org/abs/2307.13854
- VisualWebArena：https://arxiv.org/abs/2401.13649
- AndroidWorld：https://arxiv.org/abs/2405.14573
- WorkArena：https://servicenow.github.io/WorkArena/
- TheAgentCompany：https://the-agent-company.com/
- UiPath：https://www.uipath.com/platform/agentic-automation/rpa
- Power Automate Computer Use：https://learn.microsoft.com/en-us/microsoft-copilot-studio/computer-use
- Relay.app 停服说明：https://relay.app/
