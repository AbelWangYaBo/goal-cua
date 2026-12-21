# GoalCUA Framework v0.3

## 本轮目标

在 macOS 完整框架基础上继续推进生产化基础设施，暂缓多租户和真实 GUI 端到端评测。

## 新增能力

### System-of-record 回读与对账

- `FileSystemSoR`：读取授权目录中的文件、大小、SHA-256 与文本内容。
- `SQLiteSoR`：只读查询业务记录。
- `Reconciler`：根据期望状态与实际回读结果返回 `commit`、`compensate` 或 `block`。

### 密钥轮换与外部锚点

- `KeyRing`：多版本 Ed25519 密钥、活跃密钥、轮换与旧收据验证。
- `ReceiptVerifier`：按 `key_id` 选择公钥验证收据。
- `FileAnchor`：追加写入、哈希链和完整性校验。
- `HTTPSAnchor`：向允许列表中的锚点服务提交收据签名。

### VM 沙箱接口

- `VMSandbox`：启动、停止、快照、恢复和命令执行接口。
- `UTMVMRunner`：基于 `utmctl` 的 macOS VM 驱动。
- 当前仅提供接口与驱动骨架，未进行真实 VM 逃逸测试。
- `enabled=false` 时 Framework 拒绝构造 VM 执行器。

### RSI 离线评测与灰度回滚

- `OfflineEvaluator`：在子进程中运行评测命令。
- `CanaryDeployer`：候选晋级、失败回滚和状态记录。
- 仍需要与真实 CI、签名发布和人工审批流程深度集成。
- RSI 晋级只通过可信操作员/CI 的库 API 调用，不暴露 Agent 可调用的任意 `--eval` CLI 入口。
- 审批文件由可信 Ed25519 私钥签名，CLI 只信任配置中的公钥；审批绑定提案 SHA-256 与完整评测命令 SHA-256。
- 命令白名单默认仅允许 `uv`、`python`、`python3`、`pytest`；私钥应由独立人工/CI 流程保管，不暴露给 Agent。
- Canary 对评测根目录做快照，失败时恢复文件系统与状态。

### 收据可靠性

- 网络收据在锚点写入前先进入本地 append-only spool。
- 锚点失败返回 `anchoring_failed` 并保留收据，调用方不应盲目重试已产生副作用的请求。

## 配置

`examples/full-framework.toml` 新增：

```toml
[keyring]
directory = ".goalcua/keys"

[anchor]
type = "file"
path = ".goalcua/anchor.jsonl"

[sor]
type = "filesystem"
root = "examples/out"

[vm]
enabled = false
runner = "utm"
vm_name = "goalcua-vm"

[rsi]
root = "runs/rsi"
```

## CLI

```bash
```

`goalcua-framework` 仅保留模型路由与 sandbox profile 生成。收据、密钥轮换、锚点、SoR、VM 与 RSI 晋级只通过可信操作员/CI 的库 API 使用，不暴露 Agent 可调用的敏感子命令。

## 暂缓项

- 多租户、RBAC、SSO。
- 真实 macOS GUI 端到端评测，等待部署到设备后执行。
- 生产 VM 沙箱逃逸测试。
- KMS/HSM 实物集成、密钥轮换运维流程。
- 外部透明日志/时间戳服务的生产部署。
