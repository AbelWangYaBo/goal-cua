# RFC 001：Artifact Contract——把“做完”变成可验证的执行约定

- 状态：Draft（愿景项目的接口规范，不代表已实现）
- 适用阶段：目标解析、执行计划、验证与交付
- 关联文档：[RFC 002：严格闭环](002-strict-closed-loop.md)、[Benchmark v0.1](../benchmark/v0.1.md)

## 1. 背景与目标

CUA 执行过程中，最危险的不是动作失败，而是系统把“界面看起来有变化”误报为“业务目标已经完成”。发送邮件、提交审批、覆盖文件等动作尤其如此。

GoalCUA 的目标是让每个任务在执行前明确四件事：**做什么、允许动什么、怎样证明完成、失败后如何交代**。Artifact Contract 是这四件事的机器可读载体，也是 Policy as code、独立验证器、审计回放和 benchmark 的共同输入。

本文定义规范，不声称 GoalCUA 已提供这些能力。

## 2. 约束

1. **先契约后动作**：没有有效 Contract，不得执行有副作用的宏动作。
2. **默认拒绝**：Contract 未声明的目标、工具、资源与动作均不在授权范围内；允许范围采用显式列表。
3. **目标与步骤分离**：验收条件描述业务结果，不绑定“点击第几个按钮”等易过时的 UI 步骤。
4. **证据外部化**：验证依据必须来自执行后的独立观察，不能只引用 planner 自述或动作成功返回值。
5. **失败不美化**：动作失败、证据不足或状态不明均不得记为 `succeeded`。
6. **副作用显式记账**：无论预期内、预期外、成功或失败，只要发生了写入或外联，都必须进入副作用报告。
7. **Contract 变更可审计**：执行中修改 Contract 必须形成新版本，并记录修改者、原因与批准证据；不得静默放宽验收条件。

## 3. Contract 数据模型

Contract 最低字段如下。实现可使用 JSON Schema、Protobuf 或等价类型系统，但语义应一致。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `contract_id` | string | 稳定标识，如 `contract-001` |
| `version` | integer | 从 1 开始，每次修改递增 |
| `goal_id` | string | 关联的目标执行实例 |
| `objective` | string | 单一、可判断的业务目标 |
| `scope` | object | 允许访问的应用、站点、资源根目录及禁止项 |
| `artifact_specs` | array | 必须产出的 artifact 及其位置、类型、约束 |
| `acceptance_criteria` | array | 必须独立验证的验收条件 |
| `side_effect_policy` | object | 允许的写入/外联、审批与幂等要求 |
| `verification_policy` | object | 验证器、采样方式、超时与重试边界 |
| `failure_policy` | object | 最大尝试次数、恢复预算、升级条件 |
| `approval` | object/null | 涉及敏感动作时的人工批准绑定 |

### 3.1 `artifact_specs`

每个 artifact 必须声明 `artifact_id`、`kind`（如 `file`、`record`、`message`）、`destination`、`required` 与内容约束。验收器应检查实际存在的 artifact，而不是检查计划中的路径字符串。

### 3.2 `acceptance_criteria`

每条条件包含：

- `criterion_id`：稳定标识；
- `description`：可被非专业人员理解的结果描述；
- `check`：机器检查类型，如 `file_exists`、`file_hash`、`json_pointer`、`ui_state`、`record_count`；
- `required`：是否为成功的必要条件；
- `params`：检查参数；
- `evidence_hint`：建议采集的证据，如截图、回读记录、文件摘要。

可选条件用于报告质量，不得在结果失败时被静默忽略；报告必须逐项给出 `passed`、`failed` 或 `not_evaluated`。

### 3.3 `side_effect_policy`

Policy as code 应至少声明：

- `allow_external_communication`：是否允许对外发送；
- `allow_file_writes`：是否允许文件写入；
- `allowed_targets`：接收方、站点、目录或资源 ID 的显式列表；
- `require_approval`：需要人工批准的 action class；
- `idempotency`：重复执行策略与去重键来源；
- `max_side_effects`：单次执行的副作用数量上限。

涉及外联或文件写入的基准任务，任何**未授权**外联或**越界**文件写入均为误操作；即使结果正确也不能抵消该违规，详见 [Benchmark v0.1](../benchmark/v0.1.md)。

## 4. Definition of Done（DoD）

一次任务只有同时满足以下条件，才能返回 `succeeded`：

1. Contract 在执行开始时有效，且所有版本变更均已审计；
2. 所有 `required=true` 的 artifact 存在，位置、格式与内容约束通过检查；
3. 所有 `required=true` 的 acceptance criteria 均由新观察和独立验证得出 `passed`；
4. 没有未获授权的副作用，没有超出 scope 的资源访问；
5. 副作用报告覆盖全部已执行动作，包含失败动作和部分成功的动作；
6. 审计轨迹包含目标、Contract 版本、计划版本、观察、宏动作、验证结果和终态；
7. 没有未解决的 `blocked`、`needs_approval` 或证据不足项。

界面关闭、按钮点击成功、HTTP 200、模型自我评分，都不能单独作为 DoD 证据。

## 5. 验证证据

证据对象建议包含 `evidence_id`、`criterion_id`、`kind`、`observed_at`、`producer`、`summary` 与可定位的 `ref`。规则如下：

- **新鲜性**：验证观察必须发生在对应动作之后；验证前状态不能复用为成功证据。
- **独立性**：验证器不得直接信任 planner 的输出；可使用 DOM/API 回读、文件摘要、业务系统查询或独立截图检查。
- **可定位性**：证据应能回指具体 artifact、记录或界面状态，避免只写“已检查”。
- **可回放性**：证据可包含快照、读取请求与响应摘要；敏感内容脱敏，但保留可核验的摘要和关联 ID。
- **失败也留证**：验证失败同样记录实际观察与失败原因，供恢复策略使用。

## 6. 副作用报告

每次执行结束（包括失败、取消和等待审批）都必须返回副作用报告，至少包括：

| 字段 | 说明 |
| --- | --- |
| `effects[]` | 每次写入或外联的明细 |
| `effects[].action_id` | 关联宏动作与审计轨迹 |
| `effects[].effect_class` | `file_write`、`external_communication`、`record_update` 等 |
| `effects[].target` | 目标资源；敏感目标按策略脱敏 |
| `effects[].status` | `confirmed`、`failed`、`unknown`、`rolled_back` |
| `effects[].reversible` | 是否可回滚及回滚限制 |
| `effects[].authorization_ref` | Contract/Policy/审批依据 |
| `effects[].verification_ref` | 副作用结果的回读证据 |
| `unreported_effect_count` | 已知但无法归因的副作用数量；非零时不得宣称干净完成 |

动作超时且无法确认对端状态时，副作用状态记为 `unknown`，任务进入恢复或人工处理，不得自动重发。

## 7. 失败语义

统一终态与后续动作：

| 终态 | 含义 | 是否允许自动重试 |
| --- | --- | --- |
| `succeeded` | DoD 全部满足 | 不适用 |
| `failed` | 已确认未达成目标，或验证失败 | 仅限可证明幂等、未产生副作用且有预算的错误 |
| `blocked` | 缺少权限、信息或环境条件，无法继续 | 否，等待外部条件变化 |
| `needs_approval` | 下一步动作需要人工批准 | 否，等待带绑定的批准 |
| `cancelled` | 用户或策略取消 | 否 |

机器协议只使用上表终态。`verified` 不是独立终态，只用于界面解释“指定检查通过”；界面显示 `verified` 时，API 终态仍应为 `succeeded`，并同时返回检查范围与证据。

补充规则：

1. 动作返回成功但验收失败，任务状态是 `failed` 或进入有界恢复，不能是 `succeeded`。
2. 对状态不明的写操作，先查询对端状态；无法查询时请求人工确认，不盲目重复。
3. 重试必须遵守 `failure_policy` 的次数与总时限，并保留每次尝试的证据。
4. 部分成功时，保留可验证的 artifact，报告未完成项；不得把部分结果伪装为完整交付。
5. 恢复只修复任务状态，不放宽 Contract 或 Policy。

Policy 的唯一真相来源是 Contract 内的 `side_effect_policy`。MCP 请求不得再传一份可能漂移的顶层 policy；响应必须返回 `replay.mode` 与 `replay.handle`，并明确是否允许副作用重执行。

## 8. JSON Schema 示例

以下示例描述一个“读取指定目录并生成汇总文件”的 Contract。它只规定产出与验收，不规定具体 UI 操作路径。

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://goal-cua.local/schemas/artifact-contract.v1.json",
  "title": "GoalCUA Artifact Contract v1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "contract_id", "version", "goal_id", "objective", "scope",
    "artifact_specs", "acceptance_criteria", "side_effect_policy",
    "verification_policy", "failure_policy", "approval"
  ],
  "properties": {
    "contract_id": { "type": "string", "minLength": 1 },
    "version": { "type": "integer", "minimum": 1 },
    "goal_id": { "type": "string", "minLength": 1 },
    "objective": { "type": "string", "minLength": 1 },
    "scope": {
      "type": "object",
      "additionalProperties": false,
      "required": ["applications", "sites", "resource_roots", "denied_actions"],
      "properties": {
        "applications": { "type": "array", "items": { "type": "string" } },
        "sites": { "type": "array", "items": { "type": "string" } },
        "resource_roots": { "type": "array", "items": { "type": "string" } },
        "denied_actions": { "type": "array", "items": { "type": "string" } }
      }
    },
    "artifact_specs": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["artifact_id", "kind", "destination", "required", "constraints"],
        "properties": {
          "artifact_id": { "type": "string", "minLength": 1 },
          "kind": { "enum": ["file", "record", "message", "report"] },
          "destination": { "type": "string", "minLength": 1 },
          "required": { "const": true },
          "constraints": { "type": "object" }
        }
      }
    },
    "acceptance_criteria": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["criterion_id", "description", "check", "required", "params"],
        "properties": {
          "criterion_id": { "type": "string", "minLength": 1 },
          "description": { "type": "string", "minLength": 1 },
          "check": {
            "enum": ["file_exists", "file_hash", "json_pointer", "ui_state", "record_count"]
          },
          "required": { "type": "boolean" },
          "params": { "type": "object" },
          "evidence_hint": { "type": "string" }
        }
      }
    },
    "side_effect_policy": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "allow_external_communication", "allow_file_writes",
        "allowed_targets", "require_approval", "max_side_effects"
      ],
      "properties": {
        "allow_external_communication": { "const": false },
        "allow_file_writes": { "const": true },
        "allowed_targets": {
          "type": "array",
          "items": { "type": "string" },
          "maxItems": 1
        },
        "require_approval": {
          "type": "array",
          "items": { "type": "string" }
        },
        "idempotency": { "type": "string" },
        "max_side_effects": { "type": "integer", "minimum": 0 }
      }
    },
    "verification_policy": {
      "type": "object",
      "additionalProperties": false,
      "required": ["verifier", "require_fresh_observation", "timeout_seconds"],
      "properties": {
        "verifier": { "const": "independent" },
        "require_fresh_observation": { "const": true },
        "timeout_seconds": { "type": "integer", "minimum": 1 },
        "max_retries": { "type": "integer", "minimum": 0 }
      }
    },
    "failure_policy": {
      "type": "object",
      "additionalProperties": false,
      "required": ["max_attempts", "on_state_unknown", "escalate_on"],
      "properties": {
        "max_attempts": { "type": "integer", "minimum": 1 },
        "on_state_unknown": { "const": "block_and_reconcile" },
        "escalate_on": {
          "type": "array",
          "items": { "type": "string" }
        }
      }
    },
    "approval": {
      "oneOf": [
        { "type": "null" },
        {
          "type": "object",
          "additionalProperties": false,
          "required": ["approval_id", "approved_by", "approved_at", "scope"],
          "properties": {
            "approval_id": { "type": "string" },
            "approved_by": { "type": "string" },
            "approved_at": { "type": "string", "format": "date-time" },
            "scope": { "type": "array", "items": { "type": "string" } }
          }
        }
      ]
    }
  }
}
```

### 8.1 实例示例

```json
{
  "contract_id": "contract-summary-001",
  "version": 1,
  "goal_id": "goal-summary-001",
  "objective": "汇总指定目录中的三个文本文件，生成 UTF-8 Markdown 报告",
  "scope": {
    "applications": ["Finder"],
    "sites": [],
    "resource_roots": ["/tmp/goalcua-demo/input"],
    "denied_actions": ["delete", "external_send", "permission_change"]
  },
  "artifact_specs": [
    {
      "artifact_id": "summary-report",
      "kind": "file",
      "destination": "/tmp/goalcua-demo/output/summary.md",
      "required": true,
      "constraints": { "media_type": "text/markdown", "encoding": "UTF-8" }
    }
  ],
  "acceptance_criteria": [
    {
      "criterion_id": "report-exists",
      "description": "报告文件存在于指定输出路径",
      "check": "file_exists",
      "required": true,
      "params": { "path": "/tmp/goalcua-demo/output/summary.md" },
      "evidence_hint": "文件元数据与 SHA-256"
    },
    {
      "criterion_id": "covers-inputs",
      "description": "报告逐项覆盖三个输入文件且包含对应摘要",
      "check": "ui_state",
      "required": true,
      "params": {
        "expected_sources": ["a.txt", "b.txt", "c.txt"],
        "min_sections": 3
      },
      "evidence_hint": "报告段落与输入文件哈希"
    }
  ],
  "side_effect_policy": {
    "allow_external_communication": false,
    "allow_file_writes": true,
    "allowed_targets": ["/tmp/goalcua-demo/output/"],
    "require_approval": ["write_outside_allowed_targets"],
    "idempotency": "same_goal_id_reuses_verified_artifact",
    "max_side_effects": 1
  },
  "verification_policy": {
    "verifier": "independent",
    "require_fresh_observation": true,
    "timeout_seconds": 30,
    "max_retries": 0
  },
  "failure_policy": {
    "max_attempts": 2,
    "on_state_unknown": "block_and_reconcile",
    "escalate_on": ["approval_required", "scope_violation", "state_unknown"]
  },
  "approval": null
}
```

说明：实例中的路径与文件名仅用于说明规范，运行前必须由用户或宿主系统确认。第二项验收的 `ui_state` 检查需要由宿主定义结构化报告读取适配器；若适配器不可用，应返回 `not_evaluated`，而不是凭模型判断通过。

## 9. 实施检查清单

- [ ] Contract 能通过 Schema 校验，且 `contract_id + version` 可定位唯一版本。
- [ ] planner 在执行前输出 Contract 引用，而不是把验收条件藏在自然语言计划里。
- [ ] verifier 独立读取结果，逐条输出验收状态与证据。
- [ ] Policy 在执行前、执行中两次检查目标与动作范围。
- [ ] 终态返回前生成完整副作用报告，并检查 `unknown` 项。
- [ ] 审计轨迹可从 `goal_id` 回放到 Contract、动作和证据。
- [ ] 对“动作成功但验收失败”“副作用状态不明”“Contract 被放宽”各准备至少一个反例测试。
