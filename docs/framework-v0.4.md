# GoalCUA Framework v0.4

## KMS/HSM 签名

- `KMSSigner` 统一签名接口。
- `LocalSoftwareSigner`：本地开发与测试用 Ed25519 密钥。
- `AWSKMSSigner`：AWS KMS ECDSA P-256/SHA-256 DIGEST 签名，避免 RAW 4096 字节上限。
- `KMSReceiptSigner` / `KMSReceiptVerifier`：签发与验证 KMS 收据。
- Framework 可通过 `issue_kms_receipt` 使用 KMS，并可选追加到透明日志。

真实 KMS/HSM 需要配置云凭据、硬件模块、密钥策略和审计，不在本轮自动开通。

## 外部透明日志

- Merkle Tree、包含证明与 Signed Tree Head。
- `TransparencyLog`：追加写入、文件锁、签名头。
- `TransparencyLogClient`：本地/HTTP 客户端与包含证明验证。
- `transparency_server.py`：FastAPI 服务。
- `deploy/transparency-log/`：Dockerfile 与 compose 示例。

部署示例仅绑定本机端口，数据目录需要持久化并由运维权限保护。

## VM 逃逸测试

- `VMEscapeTestRunner`：探针注册、执行与结果收集。
- `SSHVMExecutor`：通过 SSH 在 Guest 内执行探针。
- 默认探针覆盖宿主文件、网络外联、宿主进程、共享目录、剪贴板和环境密钥。

当前提供测试运行器与探针，未对真实 UTM/VMware/VirtualBox Guest 执行逃逸测试。

## 配置

`examples/full-framework.toml` 新增 `[kms]`、`[transparency]`、`[vm_audit]`。

## 边界

- 未连接真实云 KMS 或硬件 HSM。
- 未部署生产透明日志或 Witness。
- 已实现 HTTP Witness 客户端与 Ed25519 收据验证接口，可对接独立见证服务。
- 未执行真实 VM 逃逸测试。
- 多租户与真实 macOS GUI E2E 仍暂缓。
