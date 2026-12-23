# GoalCUA v0.9 方向

日期：2026-12-23

## 当前事实

- 已发布 v0.1.0 至 v0.8.2，共 11 个 release。
- macOS 全量测试 223 passed；Windows 全量测试 201 passed / 11 skipped。
- macOS TextEdit CUA、Windows Notepad CUA、双平台 BrowserDriver 真机验证通过。
- Windows 完整 run → verify → replay → bench 任务链通过。
- GitHub Discussion #1 已出现外部用户反馈，并直接促成 v0.6.1 的 `element_visible` 改进。
- PyPI 尚未发布，缺少凭证或 Trusted Publishing 配置。

## 与 Skydive 的实际差距

Skydive 已经把实时屏幕流、语音、跨应用操作、随时打断和纠偏做成产品能力。GoalCUA 当前仍是回合制 `observe → 单动作 → 新观察`，主要差距是：

1. 没有持续屏幕观察和变化检测。
2. 没有事件驱动的实时执行通道。
3. 没有成熟的用户接管和改目标机制。
4. 没有跨应用 Goal 编排器。
5. 没有开放研究/创意任务的实测 harness。

## Windows 是否继续推进

继续，但目标改变：

- Windows 是企业桌面主战场，也是当前验证最完整的平台。
- 不再把“修驱动兼容问题”作为主线，除非新场景暴露真实缺陷。
- Windows 作为实时 CUA、跨应用 Goal 和企业治理能力的首选真机验证平台。
- macOS 作为第二验证平台，确保 AX/ScreenCaptureKit 路径一致。

## v0.9 优先方向

### P0：持续屏幕观察

- 屏幕流 + AX/DOM 变化检测。
- 只把有意义的状态变化交给规划层，避免每帧调用模型。
- 保持 observation 绑定和新鲜度校验。

当前状态：Windows 原型已实现并真机验证。5fps 运行 15 秒采集 74 帧，产生 22 个事件，平均检测延迟约 130ms；Notepad 输入过程被 UIA 事件完整捕获。Mac 已审查并合入，PNG 编码改为标准库实现以保持跨平台测试可运行。

### P0：实时纠偏与接管

- 文字指令、鼠标/键盘活动、停止信号立即可中断当前计划。
- 从最新已验证状态重规划，不继续执行旧计划。
- 高风险和不可逆动作仍走确定性审批。

当前状态：Windows 控制原型已实现并真机验证。纠偏会取消旧计划并从最新 observation 重规划；takeover 后动作数不再增加。Mac 审查时补充了多动作周期内的 generation 校验，避免纠偏/接管发生在批次执行过程中时继续跑旧动作。

### P0：跨应用 Goal 编排

- 统一管理应用、窗口、焦点、驱动和任务状态。
- 支持研究、文档、幻灯片、浏览器、创意软件之间的长任务。
- 每个子目标都有 Artifact Contract 和独立验证。

### P0：真实场景 harness

- 跨应用研究与内容生产。
- 创意软件实时协作。
- 软件学习与屏幕指导。
- 评价指标包括任务成功率、假成功率、接管率、纠偏延迟和产物可验证率。

当前状态：第一个跨应用场景已在 Windows 真机通过。BrowserDriver 从本地 fixture 提取 3 个产品，WindowsDriver 在 Notepad 生成完整研究简报，9 项确定性验证全部通过；Mac 已审查并合入，并补充非 Windows 平台 CLI 拦截。

故障注入状态：`extract_mismatch`、`write_timeout`、`trace_missing` 三类故障均在 Windows 真机以非零退出、`status=failed` 关闭；提取和写入最多重试 1 次，trace 缺失不可恢复。Mac 已合入并独立核对三份 summary。

### P1：企业运行时

- 身份、授权、策略、审计、数据边界和模型治理的默认开启。
- 内网/私有模型端点部署。
- 高风险动作审批和不可逆副作用控制。

当前状态：LLM planner 接口、严格 Schema、确定性 UIA 验证和高风险动作审批已实现并通过 fake model 测试。Mac 审查时补充了非阻塞规划/验证：模型调用和验证过程不持有控制器锁，纠偏/takeover 可立即生效，迟到结果会被 generation 校验丢弃。真实模型 smoke 因 Windows 无端点/Key 保持 blocked。

### P2：后续能力

- 用户侧语音输入。
- SPIFFE/SPIRE、OPA/Cedar、WebDriver BiDi、SCITT/Rekor/Trillian/Witness 真实集成。
- 多租户和生产级部署。

## 明确不做

- 不再把 TextEdit/Notepad 输入当作业务验收。
- 不再把固定导出→清洗→录入流水线当作 CUA 主场景。
- 不为追求速度放弃 Artifact Contract 和验证。
- 不在 v0.9 优先做语音。
