# 为 CUA 设计 Artifact Contract 与严格闭环

> 状态说明：GoalCUA 当前是愿景/RFC 项目，尚未实现生产运行时。本文给出的是可讨论的工程设计，不是已上线能力说明；示例接口和字段名都可能随设计伙伴反馈调整。

## 0. 先说结论

如果只给 CUA 增加一个“自检提示词”，得到的仍然是一个会解释自己为什么成功的 Agent。

更可靠的工程方向是把任务完成从“动作轨迹属性”改成“产物与副作用属性”：

1. 执行前生成 Artifact Contract；
2. 执行中维护严格状态机，任何验证失败都改变后续动作；
3. 执行后返回产物、验证证据、副作用报告和审计记录；
4. 回放区分“重新验证证据”和“重新执行外部动作”。

下面按一个具体任务展开：**从本地目录读取本月发票明细，生成汇总工作簿，并验证期间、结构和合计。**

---

## 1. 为什么点击状态不够

假设 Agent 完成了这些动作：

```text
open Finder
select invoices
open workbook
click Save
close dialog
```

轨迹没有异常，但它仍可能失败：

| 表象 | 真实失败 | 需要的证据 |
| --- | --- | --- |
| 保存弹窗消失 | 写入临时副本 | 目标路径的最终文件摘要 |
| 工作簿能打开 | 月份或 sheet 错误 | schema 与业务字段检查 |
| 合计显示正常 | 公式缓存未更新 | 重新计算或独立汇总 |
| 主文件正确 | 重复发送了邮件 | 通知日志与副作用查询 |

所以执行层不能把 `last_action_succeeded = true` 直接映射为 `task_status = completed`。

更合理的映射是：

```text
succeeded = artifact_verified
         AND side_effects_verified
         AND policy_checks_passed
         AND evidence_complete
```

这里的 `AND` 不是产品口号，而是状态机约束。

## 2. Artifact Contract 的职责边界

Artifact Contract 是执行前协议，不应该承担所有业务逻辑。它负责描述：

- 交付物是什么；
- 哪些检查构成最低验收；
- 允许哪些外部变化；
- 验证失败如何分类；
- 需要保留哪些证据。

业务规则本身应放进可版本化的验证器。例如“发票合计必须等于明细之和”属于验证器逻辑，“合计必须被验证”属于契约要求。

一个最小契约可以是：

```yaml
contract_version: "0.1"
artifact:
  id: monthly-invoice-summary
  type: xlsx
  location: "./out/invoice-summary.xlsx"
  overwrite: false

schema:
  required_sheets: ["Summary", "Detail"]
  required_columns:
    Summary: ["period", "currency", "total"]
    Detail: ["invoice_id", "issued_at", "amount", "currency"]

invariants:
  - id: target-period
    rule: "Summary.period == requested_period"
  - id: single-currency
    rule: "Detail.currency has exactly one value"
  - id: total-matches-detail
    rule: "Summary.total == sum(Detail.amount)"

freshness:
  source_snapshot_at: required
  max_age: 24h

side_effects:
  allowed: ["write:./out"]
  forbidden: ["network", "send:email", "delete"]

verification:
  evidence: ["artifact_hash", "check_results", "source_manifest"]
  on_failure: replan_or_stop
```

这份契约还缺少生产实现所需的错误码、验证器输入输出 schema、权限主体和版本固定方式。它是设计起点，不是完整规范。

## 3. Contract 不是 YAML，而是可测试对象

如果 Contract 只是一段自然语言或静态 YAML，它很快会退化成文档装饰。工程上至少需要四类测试。

### 3.1 正向样例

给定一个符合期间、schema 和合计规则的工作簿，所有验证器应通过，并产生完整证据。

### 3.2 负向样例

每个业务不变量至少准备一个已知失败样例：月份错误、缺列、重复发票、币种混合、合计不一致。系统必须失败，不能“尝试修复后顺手通过”。

### 3.3 变异测试

对正确产物做最小变异，例如改一个金额、删除一行、修改工作表名、更新文件但保留旧 hash。验证器应能捕获对应变异，否则说明检查不够具体。

### 3.4 契约版本测试

旧 trace 必须绑定旧契约和旧验证器版本。不能用今天的规则悄悄重新解释昨天的结果。

这组测试比“Agent 能否点完整个流程”更重要，因为它定义了我们到底在验收什么。

## 4. 验证器分层：不要追求一个万能裁判

建议把验证拆成独立、可组合的检查，每项检查都声明输入、证据和局限。

```text
L1 Structural     file parses, schema matches, required fields exist
L2 Business       period, totals, status transitions, domain invariants
L3 Provenance     source manifest, source hash, transformation record
L4 Freshness      snapshot age, external version, allowed staleness
L5 Side effect    expected write/read confirmed; forbidden action absent
L6 Consistency    artifact, downstream readback, and trace agree
```

验证器返回的不应只有布尔值：

```json
{
  "check_id": "total-matches-detail",
  "status": "failed",
  "observed": {"summary_total": "1000.00", "detail_total": "999.00"},
  "evidence_refs": ["artifact://sheet/Summary!C2", "artifact://sheet/Detail!F8:F20"],
  "failure_class": "business_invariant",
  "recoverable": true,
  "limitations": ["Does not prove invoice authenticity"]
}
```

`failure_class` 决定下一步，而不是让模型自由发挥：

| failure_class | 示例 | 默认动作 |
| --- | --- | --- |
| transient_read | 文件尚未出现 | 有界重试 |
| stale_observation | 页面版本已变化 | 重新观察 |
| contract_violation | 缺列、期间错误 | replan 或停止 |
| permission_denied | 策略拒绝目录 | 请求授权 |
| partial_side_effect | 文件写入成功、通知结果未知 | 进入恢复状态 |
| verifier_error | 验证器自身异常 | 不判完成，记录失败 |

## 5. 严格闭环的状态机

建议先实现一个不性感但可靠的状态机：

这里的 `VERIFIED` 是内部完成状态；对外终态沿用 RFC 001 的 `succeeded`。两者都要求 Contract、验证证据和副作用检查全部通过。

```text
CREATED
  -> CONTRACTED
  -> PLANNED
  -> EXECUTING
  -> VERIFYING
  -> VERIFIED

EXECUTING -> RECOVERING -> EXECUTING
EXECUTING -> WAITING_APPROVAL -> EXECUTING
VERIFYING -> REPLANNING -> PLANNED
VERIFYING -> FAILED
VERIFYING -> WAITING_APPROVAL
```

几个关键约束：

1. **只有 VERIFYING 能进入 VERIFIED。** 执行器不能自行宣布完成。
2. **契约未冻结不能执行有副作用的动作。** 至少要冻结 schema、允许写入范围和验证器版本。
3. **高风险动作前重新观察。** 对象 ID、版本、金额、目标路径必须与计划一致。
4. **恢复必须幂等。** 重试写入前检查是否已经发生，避免重复记录或重复通知。
5. **未知副作用结果不是失败回滚成功。** “通知超时”需要查询通知日志或人工确认，不能直接当无事发生。
6. **重试有上限。** 同一失败连续出现时停止，不把成本转嫁给用户。

## 6. 副作用是一等公民

很多闭环设计只验证主产物，忽略外部动作。结果是主任务成功，系统却重复发送、重复提交或错误覆盖。

建议把副作用记录为计划的一部分：

```yaml
side_effects:
  - id: write-summary
    type: file.write
    target: "./out/invoice-summary.xlsx"
    idempotency_key: "invoice-summary:2026-12:sha256:..."
    precondition: "target does not exist or hash matches expected"
    confirmation: "readback_hash"
  - id: optional-email
    type: email.send
    enabled: false
    approval: required
```

执行后返回 `side_effect_report`，至少包括：计划动作、实际动作、状态、幂等键、确认方式和未确认原因。

这会让“部分完成”成为可处理状态，而不是一个含糊的 error。

## 7. 策略检查放在动作边界

Policy as code 不等于在系统提示词里写“不要访问网络”。策略需要在动作边界执行：

```text
Proposed Action
     ↓
Normalize target / effect / sensitivity
     ↓
Evaluate policy(version, principal, action, context)
     ↓
allow | deny | require_approval
     ↓
Execute + record policy decision
```

策略输入要足够具体。`open_file` 不够，应该是 `read_file(path, principal, purpose, data_class)`；`use_browser` 不够，应该是 `navigate(url, egress_policy, allowed_domain_set)`。

策略结果也要进入 trace。否则审计只能看到动作发生了，不能解释为什么被允许。

## 8. MCP 接口面向目标和证据

GoalCUA 更适合作为其他 Agent 的执行层。拟议输入：

```json
{
  "tool": "run_task",
  "goal": "Prepare the December invoice summary",
  "constraints": {
    "apps": ["Finder", "Numbers"],
    "network": "deny",
    "write_root": "./out"
  },
  "artifact": {
    "type": "xlsx",
    "contract_ref": "invoice-summary@0.1",
    "checks": ["schema", "period", "totals", "checksum"]
  }
}
```

拟议返回：

```json
{
  "status": "succeeded",
  "artifact": {"uri": "artifact://...", "sha256": "..."},
  "verification": {
    "contract_version": "0.1",
    "passed": ["schema", "period", "totals", "checksum"],
    "failed": [],
    "evidence_refs": ["evidence://..."]
  },
  "side_effect_report": {"confirmed": ["file.write"], "unknown": []},
  "trace_id": "trace-...",
  "replay": {"mode": "evidence_only", "handle": "replay-..."}
}
```

注意两点：`contract_ref` 必须绑定版本；`replay.mode` 必须显式，不能默认允许重新执行外部动作。

## 9. 回放：证据回放与副作用回放

### 证据回放

输入已有产物、trace、契约版本和验证器版本，重新执行验证。适合回归测试、审计和争议排查。它不应再次发送邮件或覆盖文件。

### 副作用回放

在隔离环境中重新执行动作。必须满足：显式授权、外部系统 mock 或沙箱、幂等键、独立审计、结果对比。没有这些条件时，应拒绝而不是“试试看”。

非确定性输入也要记录：模型版本、提示词版本、工具版本、页面版本、数据快照。没有这些信息，回放只能讲故事，不能复现实验。

## 10. 最小原型的实现顺序

如果要把愿景压缩成一个可验证原型，我建议不要从 GUI Agent 开始，而是按以下顺序：

1. **契约解析与版本化**：先把 YAML/JSON Contract 变成可测试对象。
2. **三个验证器**：结构、期间、合计；全部使用合成数据。
3. **状态机与失败分类**：确保验证失败不能进入 `VERIFIED`。
4. **副作用账本**：先支持本地文件写入和 readback。
5. **证据包导出**：产物 hash、检查结果、策略记录和 trace。
6. **MCP 适配层**：把已有能力包装成 `run_task`、`get_artifact`、`replay`。
7. **再接一个真实执行器**：优先本地脚本，再接浏览器，最后考虑复杂 CUA。

这个顺序的好处是：架构问题会先暴露，而不是被 GUI 自动化的噪音掩盖。

## 11. 我们需要警惕的设计失败

- **Contract 过度工程化**：字段很多，但没有真实失败案例支撑。
- **验证器虚假精确**：只检查文件存在，却宣称任务正确。
- **重试掩盖根因**：所有失败都重试，导致重复副作用。
- **回放变成重新执行**：一个按钮悄悄重复外部动作。
- **策略无法解释**：只返回 deny，不说明规则、主体和上下文。
- **指标只看成功率**：小样本、简单任务和人工兜底被隐藏。

GoalCUA 当前没有解决这些问题。我们先把它们写成明确的设计约束，再寻找设计伙伴用真实任务压力测试。

## 12. 讨论问题

如果你在做 Agent、MCP、RPA 或评测，欢迎带一个“执行成功但结果错误”的脱敏案例来讨论。我们尤其需要反馈：

1. Contract 应该薄到什么程度？
2. 哪些验证证据足以支持 `verified`？
3. 部分副作用应如何表达和恢复？
4. 证据回放和副作用回放应该如何授权？

点击成功是动作事件。任务完成必须是一项有证据的工程判断。
