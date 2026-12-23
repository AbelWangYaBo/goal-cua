# GoalCUA

**Goal-driven computer use. Verified outcomes.**

GoalCUA 是一个目标驱动、产出可验证的计算机使用执行层愿景项目。

优先定位是面向企业内部、受控执行、可审计、可验证的通用 CUA；能力范围保持通用，但企业治理、权限边界、合规证据和风险控制是默认设计约束。

它探索的不是“另一个会点鼠标的 Agent”，而是：

- 理解为什么操作电脑；
- 选择 API、浏览器、脚本或 CUA 中最合适的工具；
- 为任务定义产出契约与完成条件；
- 执行后验证产出，而不是只看界面变化；
- 保留完整审计、谱系与回放证据；
- 作为其他 Agent 的 MCP 执行层；
- 在明确边界内支持 RSI。

> 当前处于跨平台 CUA 框架原型阶段。已实现 Artifact Contract、策略门禁、验证、副作用账本、审计回放、有边界 RSI、模型信任路由、OpenAI-compatible 模型客户端、macOS/Windows CUA 驱动、网络执行、签名收据、事务补偿、SoR 回读、密钥轮换、外部锚点、KMS 签名、透明日志、VM 逃逸测试接口，并对齐 OpenTelemetry、DSSE、CloudEvents 与 in-toto/SLSA；不具备生产可用性。

## 核心原则

1. **Goal first**：目标和约束先于动作。
2. **Artifact contract**：先定义什么是合格产出。
3. **Verify before done**：验证通过才算完成。
4. **Policy as code**：安全边界由系统执行。
5. **Replayable by design**：决策、动作、验证和人工介入都可追溯。
6. **Bounded RSI**：自动改进不能修改安全内核、网络出口和权限模型。

## 系统闭环

```text
Intent → Strategy → Plan → Execute → Verify → Audit
   ↑                                      │
   └──────────── failure / recovery ─────┘
```

CUA 只是 Execute 层的一种执行器。官方 API、CLI、浏览器自动化和直接文件操作都可能比 CUA 更合适。

## MCP 方向

主要接口面向目标与产出，而不是坐标：

```json
{
  "tool": "run_task",
  "goal": "生成本月发票汇总",
  "constraints": {
    "apps": ["Finder", "Excel"],
    "network": "deny"
  },
  "artifact": {
    "type": "xlsx",
    "checks": ["schema", "totals", "checksum"]
  }
}
```

返回的不只是“执行成功”，还包括：

- artifact；
- verification evidence；
- trace id；
- side-effect report；
- replay handle。

## 关于未来

模型能力提升可能吸收一部分界面理解与规划能力。GoalCUA 关注的是更难被模型单独替代的部分：目标管理、产出验证、权限边界、审计回放、恢复机制和跨工具可信执行。

## 状态

- 愿景与 RFC：进行中
- 本地核心原型：已实现 `v0.1.0`
- macOS 完整框架：已实现 `v0.6.1`
- Windows CUA 驱动：已实现 `v0.9.0`，持续观察、实时纠偏与跨应用场景已验证
- macOS CUA 驱动：已实现 `v0.8.1`，TextEdit 真机 E2E 已验证
- Browser CUA 驱动：已实现 Playwright DOM 观察与执行，Windows 真机冒烟及跨应用场景已验证
- GUI CUA 执行器：macOS 驱动已实现，真实端到端评测待完善
- MCP 协议：核心工具已实现
- 有边界 RSI：骨架已实现，离线评测与灰度发布待完善

## 本地核心原型

市场对比与研究方向见 [docs/market-comparison.md](docs/market-comparison.md)，核心实现说明见 [docs/core-mvp.md](docs/core-mvp.md)，完整框架见 [docs/framework-v0.2.md](docs/framework-v0.2.md)，v0.3 基础设施见 [docs/framework-v0.3.md](docs/framework-v0.3.md)，v0.4 KMS/透明日志/VM 安全见 [docs/framework-v0.4.md](docs/framework-v0.4.md)，v0.5 标准对齐见 [docs/framework-v0.5.md](docs/framework-v0.5.md)，v0.6 CUA 闭环见 [docs/framework-v0.6.md](docs/framework-v0.6.md)，真实设备验证清单见 [docs/device-validation.md](docs/device-validation.md)，Windows 支持见 [docs/windows-support.md](docs/windows-support.md)，Browser 驱动见 [docs/browser-support.md](docs/browser-support.md)，v0.7 复审记录见 [docs/review-v0.7.md](docs/review-v0.7.md)。

当前 Python 包提供：

- Artifact Contract 加载与校验；
- Policy as code：文件范围与网络出口门禁；
- 严格任务状态机；
- CSV 产物生成与独立验证；
- 副作用账本；
- SHA-256 链式审计 trace（意外篡改检测，非签名防篡改）；
- evidence-only 回放；
- 有边界 RSI 提案门禁。
- 模型端点配置、信任等级、安全等级与优先级路由。
- macOS Observer/Executor 驱动与 Mock 驱动。
- 默认拒绝的网络执行器。
- Ed25519 签名收据。
- 副作用事务与补偿框架。
- macOS sandbox profile。

### Quickstart

```bash
uv sync
uv run goalcua run \
  --contract examples/invoice-summary.contract.json \
  --source growth/benchmark/fixtures/invoices.csv \
  --output examples/out/invoice-summary.csv \
  --trace runs/trace.jsonl

uv run goalcua replay \
  --contract examples/invoice-summary.contract.json \
  --trace runs/trace.jsonl

uv run goalcua bench \
  --contract examples/invoice-summary.contract.json \
  --source growth/benchmark/fixtures/invoices.csv \
  --workdir /tmp/goalcua-tests/bench
```

MCP Server 可通过 `uv run goalcua-mcp` 启动，提供 `run_task`、`verify_artifact_tool` 与 `replay_trace`。

完整框架 CLI：

```bash
uv run goalcua-framework --config examples/full-framework.toml route \
  --capabilities vision --data-class confidential --priority latency
```

### 测试

```bash
uv run pytest
```

## License

MIT
