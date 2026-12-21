# GoalCUA v0.3.0 Review Record

## Assessment

Ready to publish as a local macOS prototype.

## Verification

- `uv run pytest`：119 passed。
- `uv build`：sdist 与 wheel 构建成功。
- `git diff --check` 与 `compileall`：通过。

## Security Closure

- SoR 使用逐组件 `openat + O_NOFOLLOW`，拒绝中间目录与最终文件 symlink。
- KeyRing 使用文件锁、原子 manifest、权限校验、轮换与撤销语义。
- FileAnchor 使用文件锁与 head 锚点，检测并发分叉和尾部截断。
- HTTPSAnchor 强制 HTTPS:443、公网地址与固定 IP 连接。
- 网络收据先写本地 spool，再写外部锚点；锚点失败返回 `anchoring_failed`。
- RSI 晋级仅通过可信操作员/CI 库 API，必须经过提案门禁、命令白名单与 Ed25519 签名审批。
- Canary 在快照目录中执行评测，失败时恢复文件系统与状态。
- Agent-facing CLI 仅保留 `route` 与 `sandbox-profile`；receipt/keyring/anchor/sor/vm/rsi 均不暴露。

## Boundaries

- 多租户暂缓。
- 真实 macOS GUI 端到端评测暂缓，等待部署到设备后执行。
- VM 沙箱仅提供 UTM 接口与驱动骨架，未进行生产逃逸测试。
- KMS/HSM、外部透明日志生产部署和 system-of-record API 尚未完成。
