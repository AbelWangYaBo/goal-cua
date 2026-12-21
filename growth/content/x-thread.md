# X / Twitter Thread

> 本地草稿。以下为 14 段英文 thread，每段附中文释义。发布前再次检查字符数、链接与项目状态描述；当前不得暗示已有生产运行时。

## Thread

### 1/14

**A click can succeed while the task fails.**

The file saves with the wrong month. The form returns 200 but the change does not persist. We need a better unit of success than a clean trajectory.

中文释义：点击可以成功，任务仍然失败。文件保存了，但月份不对；表单返回 200，但修改没有真正生效。我们需要比“轨迹看起来干净”更好的成功单位。

### 2/14

**GoalCUA is an early-stage exploration of a goal-driven execution layer.**

Not another computer-use agent. A layer that defines the goal, chooses an executor, verifies the artifact, and returns evidence.

中文释义：GoalCUA 是一次早期探索，想做一个目标驱动的执行层。它不是另一个 CUA，而是定义目标、选择执行器、验证产物并返回证据的一层。

### 3/14

**CUA should not be the default just because a screen exists.**

For a given goal, an API, CLI, script, browser automation, or GUI action may be the best executor. Choose after understanding the constraints.

中文释义：有界面，不意味着默认就该用 CUA。面对同一个目标，API、CLI、脚本、浏览器自动化或 GUI 操作都可能更合适。选择应该发生在理解约束之后。

### 4/14

**The core object is an Artifact Contract.**

Before execution: expected type, schema, invariants, freshness window, allowed side effects, and the evidence required to call the output valid.

中文释义：核心对象是 Artifact Contract。执行前就定义：期望类型、结构约束、业务不变量、时效窗口、允许的副作用，以及判定产出有效所需的证据。

### 5/14

**Verification is not one magic model call.**

Think structural checks, business invariants, provenance, freshness, and side-effect confirmation. Each check should say what it proves and what it cannot prove.

中文释义：验证不是一次神奇的模型调用。它包括结构检查、业务不变量、来源、时效和副作用确认。每项检查都应说明自己证明了什么，以及不能证明什么。

### 6/14

**The loop must be strict: Intent → Strategy → Plan → Execute → Verify → Audit.**

When verification fails, the system should replan or stop. It should not keep clicking until something looks greener.

中文释义：闭环必须严格：意图 → 策略 → 计划 → 执行 → 验证 → 审计。验证失败时，系统应重新规划或停止，而不是一直点到界面“看起来更绿”。

### 7/14

**Policy as code means the boundary is executable.**

App scope, file scope, network egress, approvals, and irreversible actions should be enforced by the execution layer, not hidden in a prompt.

中文释义：Policy as code 意味着边界是可执行的。应用范围、文件范围、网络出口、人工审批和不可逆操作，应由执行层强制约束，而不是藏在提示词里。

### 8/14

**Replay needs two modes.**

Re-verifying an existing artifact is different from re-executing a task with side effects. A replay handle should never silently mean “click everything again.”

中文释义：回放需要两种模式。重新验证已有产物，与重新执行一个带副作用的任务，不是一回事。回放句柄不应该默认意味着“把所有点击重来一遍”。

### 9/14

**The MCP interface should speak in goals and artifacts.**

Other agents submit a goal, constraints, and a contract. They receive an artifact, verification evidence, a trace, a side-effect report, and a replay handle.

中文释义：MCP 接口应该面向目标和产物。其他 Agent 提交目标、约束和契约，拿回产物、验证证据、trace、副作用报告和回放句柄。

### 10/14

**Bounded RSI should produce reviewable diffs, not mystery self-rewrites.**

Offline replay, regression checks, human approval, staged rollout. No edits to the security kernel, network policy, or permission model.

中文释义：有边界 RSI 应产生可审查的 diff，而不是神秘地自我重写。离线回放、回归检查、人工批准、灰度发布；不能修改安全内核、网络策略或权限模型。

### 11/14

**The hard part is not drawing a nicer agent diagram.**

It is defining when evidence is sufficient, handling partial side effects, recovering without duplicates, and making failures legible to the next agent.

中文释义：难点不是画一张更漂亮的 Agent 图，而是定义证据何时充分、处理部分副作用、无重复地恢复，并让失败对下一个 Agent 可理解。

### 12/14

**Honest status: GoalCUA is a vision/RFC project today.**

No production runtime. No benchmark claims. The site replay is a concept animation, not a live agent execution.

中文释义：诚实说明：GoalCUA 今天是愿景/RFC 项目。没有生产运行时，没有跑分声明。网站上的回放是概念动画，不是真实 Agent 执行。

### 13/14

**I'm looking for failure cases before users.**

If your workflow once “completed” but produced the wrong artifact, tell me what the verifier was missing. That is the design input I need.

中文释义：在找用户之前，我先找失败案例。如果你的工作流曾“完成”却产出错误结果，告诉我验证器漏掉了什么。这才是我需要的设计输入。

### 14/14

**The design questions I want to debate:**

Where does a contract end? What evidence justifies “verified”? How do we replay without repeating side effects?

If you work on agents, MCP, evaluation, policy, or audit: I'd like your critique.

中文释义：我想讨论的设计问题是：契约边界在哪里？什么证据能支撑“已验证”？如何回放而不重复副作用？如果你做 Agent、MCP、评测、策略或审计，欢迎来挑错。

## 发布前检查

- 确认每段不超过当前账号限制；上方草稿以短段落为主，发布工具可能额外计入空格和 URL。
- 第 1 段不放长线程说明；第 2 段再明确项目阶段。
- 最后一段只保留一个行动号召：邀请架构批评或提供失败案例。
- 不添加未经测量的结果、用户 logo、合作伙伴名称或“领先/最强”等表述。
- 不把页面中的 `verified` 状态解释为真实运行结果。
