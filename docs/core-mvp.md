# GoalCUA Core MVP v0.1.0

## 已实现

- Artifact Contract 加载与必需字段校验。
- 非空 artifact/criteria、唯一 ID、受支持 check 与 checksum 期望值校验。
- v0.1 每个 Contract 仅支持一个 `text/csv`、UTF-8 artifact spec。
- PolicyEngine：
- source read、artifact destination、output write、trace write 范围；
- 网络 scheme/host/port/path 出口；
  - read/write/send/delete 动作分类；
  - 默认拒绝。
- GoalRunner 严格状态机：
  - created → contracted → executing → verifying → succeeded/failed/blocked。
- CSV 汇总动作与原子写入。
- 独立验证器：
  - file_exists；
  - csv_schema；
  - row_count；
  - csv_total；
  - sha256。
- 副作用账本与预算。
- SHA-256 哈希链审计 trace，支持续写与意外篡改检测；不抵抗能重算整条链的攻击者，签名收据仍待实现。
- evidence-only 回放，不重执行副作用。
- 有边界 RSI 提案门禁：
  - 人工批准；
  - 路径 allowlist；
  - 安全内核保护。
- MCP Server：
  - run_task；
  - verify_artifact_tool；
  - replay_trace。
- MCP 公共工具只接受 `GOALCUA_CONTRACT_ROOT` 内的可信合同，默认目录为 `examples/`。
- 故障注入基准：
  - clean；
  - write_failure；
  - tampered_output；
  - out_of_scope。

## 尚未实现

- GUI CUA 执行器与屏幕感知。
- 真实 system-of-record API 回读。
- 签名收据。
- 副作用补偿事务。
- RSI 离线评测、canary 与自动回滚。
- 多租户、RBAC、SSO。
- 生产级沙箱。

## 运行

```bash
uv sync
uv run goalcua run \
  --contract examples/invoice-summary.contract.json \
  --source growth/benchmark/fixtures/invoices.csv \
  --output examples/out/invoice-summary.csv \
  --trace runs/trace.jsonl
```

```bash
uv run goalcua-mcp
```

## 安全边界

当前 MVP 只执行本地 CSV 文件操作，不包含网络访问、GUI 输入或任意 shell 执行。PolicyEngine 默认拒绝网络和越界文件写入。
