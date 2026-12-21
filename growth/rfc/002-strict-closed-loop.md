# RFC 002：严格闭环——每一步都由新观察决定下一步

- 状态：Draft（愿景项目的执行规范，不代表已实现）
- 关联文档：[RFC 001：Artifact Contract](001-artifact-contract.md)、[RFC 003：有边界 RSI](003-bounded-rsi.md)

## 1. 核心原则

严格闭环不是“执行一串点击”，而是持续回答三个问题：

1. 现在实际发生了什么？
2. 下一步动作会改变什么，是否仍在授权范围内？
3. 动作之后，用什么独立证据判断结果？

因此，每个周期必须包含：**观察 → 宏动作 → 新观察 → 验证 → 下一步决策**。上一步的计划、模型记忆或动作返回值，都不能替代动作后的新观察。

```text
目标 + Artifact Contract + Policy
              ↓
          初始观察
              ↓
      选择并检查宏动作 ───── 不允许/需批准 ──→ 暂停或请求审批
              ↓ 允许
          执行宏动作
              ↓
          新观察（读取实际状态）
              ↓
    验证：结果符合预期？有越界或不明副作用？
          ↙              ↓              ↘
       通过             失败            状态不明
        ↓                ↓                ↓
   更新计划        有界恢复或终止     对账/人工处理
        └──────────────→ 下一步决策
```

## 2. 闭环的五个环节

### 2.1 观察

观察必须产出结构化状态快照，至少包含：

- `observation_id` 与 `observed_at`；
- 当前应用/窗口/页面或资源标识；
- 可验证状态摘要，如可见控件、URL、文档路径、记录 ID；
- 与目标相关的实体状态；
- 不确定项、遮挡、加载中、权限不足等异常；
- 对 Contract 前置条件的满足情况。

观察允许读取 UI tree、DOM、API 回读、文件系统或业务系统状态。不得把“上一次看到的界面”当作当前状态。

### 2.2 宏动作

宏动作是面向业务意图的动作，例如“在指定记录中更新字段”“把文件保存到授权目录”，而不是未经约束的坐标点击序列。

每个宏动作必须声明：

- `action_id`、意图与目标资源；
- 前置条件及所依据的 `observation_id`；
- 预期状态变化；
- 副作用类别与 Policy 检查结果；
- 幂等键或重复执行策略；
- 失败或超时后的对账方式。

Policy as code 在分发动作前检查授权。敏感动作还必须绑定人工批准；批准范围、Contract 版本或目标发生变化时，原批准失效。

### 2.3 新观察

动作返回后，必须等待并采集**动作之后**的状态。等待应基于可观察条件或有界超时，而不是固定睡眠后假设完成。

新观察需要区分：

- 已确认成功；
- 已确认失败；
- 仍在处理中；
- 状态不明（例如请求超时、页面崩溃、对端不可查询）。

动作适配器返回 `success=true` 只说明分发成功，不说明业务结果成功。

### 2.4 验证

验证使用独立读取检查动作结果，并遵循 [Artifact Contract](001-artifact-contract.md)：

- 对照预期状态变化，而不是只检查“界面有反应”；
- 对照 acceptance criteria，逐步给出 `passed`、`failed` 或 `not_evaluated`；
- 保存证据引用，保证事后可回放；
- 检查是否发生未授权外联或越界文件写入。

若动作结果与 Contract 的最终验收不同，应记录“中间目标通过/最终目标未通过”，不能提前宣布任务完成。

### 2.5 下一步决策

根据验证结果选择唯一明确的分支：

| 验证结果 | 下一步 |
| --- | --- |
| 中间状态符合预期，目标尚未完成 | 更新计划，进入下一轮观察 |
| 最终 DoD 全部满足 | 生成副作用报告与审计摘要，返回 `succeeded` |
| 动作失败且无副作用 | 在预算内选择修正动作或终止 |
| 动作失败但可能已写入 | 先对账，禁止盲目重试 |
| 需要扩大授权或修改 Contract | 暂停并请求批准，生成新版本 |
| 超限、越界或证据不可信 | 终止为 `failed`/`blocked`，保留证据 |

## 3. 快速模式：允许省略什么，不允许省略什么

快速模式只优化低风险、可逆、只读或局部草稿类动作的决策开销。它不是“跳过验证”的模式。

### 3.1 允许快速模式的条件

只有同时满足以下条件才可使用：

1. 当前动作全部位于 Contract 与 Policy 的显式允许范围内；
2. 不发送外部消息、不提交审批、不支付、不删除、不改变权限；
3. 不覆盖既有文件，不触发难以撤销的业务状态变化；
4. 所需信息已在新鲜观察中充分可见；
5. 同一上下文快照仍有效，没有并发变更迹象；
6. 验收证据可由轻量独立检查获得。

满足条件时，planner 可以在一个批次内安排多个低风险动作，但每个有副作用的动作仍需独立记录；只读动作可以批量观察。

### 3.2 快速模式仍必须保留的环节

- 动作前的新鲜观察与 Policy 检查；
- 动作后的新观察；
- 与动作相匹配的验证；
- 失败/状态不明分支；
- 审计与副作用记录。

快速模式不得把“连续点击”缓存成一条无状态脚本后跳过闭环。

### 3.3 强制退出的情形

出现以下任一情况，立即退出快速模式并重新规划：

- 目标、Contract 或 Policy 版本变化；
- 用户插入新指令或撤销授权；
- 页面导航、弹窗、登录过期、焦点或窗口上下文切换；
- 观察到并发编辑、他人操作或外部状态变化；
- 动作超时、返回异常或对端状态未知；
- 验证证据不足或相互矛盾；
- 即将首次产生外联、文件写入或其他敏感副作用。

## 4. 状态敏感动作强制重规划

“状态敏感动作”的结果或合法性取决于执行瞬间的精确状态。典型例子包括提交审批、发送消息、删除记录、覆盖文件、支付、修改权限、发布内容。

对这些动作执行以下规则：

1. **重新观察**：不能使用进入当前页面前的观察；必须紧邻动作重新读取目标实体与页面状态。
2. **校验前置条件**：实体 ID、版本号、当前值、确认文案、接收方与数量均须匹配。
3. **重新评估计划**：若前置条件与计划不一致，丢弃旧动作序列，生成新计划；禁止“试着点一下看看”。
4. **重新检查授权**：Policy 与人工批准必须覆盖当前目标和动作，且绑定 Contract 版本。
5. **执行后对账**：通过独立查询确认是否已提交、发送或写入；无法确认时进入 `blocked` 或请求人工处理。
6. **禁止自动重发**：特别是消息、审批、订单、支付等动作，状态不明时不能再次提交。

示例：计划向记录 R-42 写入“已完成”。动作前新观察发现 R-42 已被他人改为“已取消”。此时不能继续点击保存，而应重新评估目标、生成新计划，并在需要时请求用户确认。

## 5. 伪代码

```text
contract = validate_contract(request.contract)
observation = observe(target, freshness="current")
plan = build_plan(contract, observation)

while not terminal:
    action = plan.next_action()
    if action.requires_fresh_state(action):
        observation = observe(action.target, freshness="immediate")
        plan = replan_if_preconditions_changed(plan, observation)

    decision = policy.evaluate(action, contract, observation)
    if decision.requires_approval:
        return needs_approval(decision.binding)
    if not decision.allowed:
        return failed_or_blocked(decision.reason)

    dispatch = execute(action)
    observation = observe_after(action, dispatch)
    verification = verify(observation, action.expected_delta, contract)
    record_audit(action, dispatch, observation, verification)

    if verification.final_contract_passed:
        return succeeded_with_effect_report()
    if verification.state_unknown:
        return reconcile_or_block()
    plan = update_plan(plan, observation, verification)
```

## 6. 反例与测试要求

实现该规范时，至少覆盖以下测试：

- **陈旧观察**：动作前页面已变化，系统拒绝使用旧快照执行状态敏感动作；
- **假成功**：按钮点击返回成功但文件未写入，终态不能为 `succeeded`；
- **超时重发**：消息动作超时，系统查询发送记录而不是再次发送；
- **快速模式升级**：只读任务中途出现“发送”按钮，系统退出快速模式并请求批准；
- **Contract 变更**：验收条件在执行中被放宽，旧批准失效并要求新审批；
- **证据不足**：验证器不可用时返回 `not_evaluated`，任务不能伪装完成。

## 7. 验收清单

- [ ] 每轮审计记录包含前后观察及二者的 `observation_id`。
- [ ] 宏动作执行前有 Policy 判定，状态敏感动作有即时观察。
- [ ] 所有终态都由验证结果驱动，不由动作分发结果驱动。
- [ ] 快速模式有明确准入条件，敏感动作自动退出。
- [ ] 状态不明时不自动重复有副作用的动作。
- [ ] 能从审计轨迹还原每一次重规划的原因。
