# GoalCUA v0.2.0 Review Record

## Assessment

Ready to publish as a local macOS prototype.

## Verification

- `uv run pytest`：83 passed。
- `uv build`：sdist 与 wheel 构建成功。
- Framework CLI：模型路由、签名收据、sandbox profile 均通过。
- `git diff --check` 与 `compileall`：通过。

## Security Closure

- 模型端点支持本地、局域网、公网；信任等级、安全等级、优先级和数据等级参与路由。
- 全局安全等级是不可降低地板。
- macOS 输入默认关闭；命令绑定最新 observation，且 observed/expected/current App 必须非空三方一致。
- 网络默认拒绝、TLS、精确 allowlist、逐跳重定向复查、跨 origin 安全头 allowlist、流式大小限制与 cooperative deadline。
- 收据记录 final URL/method、完整请求链和请求/响应 hash；二进制响应使用 base64。
- 签名密钥拒绝 symlink 和过宽权限，创建使用 O_EXCL/O_NOFOLLOW。
- 事务区分 committed、compensated、compensation_failed、compensation_incomplete。
- Sandbox 路径绝对化、反穿越、SBPL 转义、超时与返回码检查。

## Boundaries

- 仅支持 macOS 原型。
- macOS 驱动尚未完成真实权限下的端到端 GUI 评测。
- sandbox-exec 不是生产 VM 沙箱。
- 签名收据尚未接入 KMS/HSM、密钥轮换或外部锚点。
- 尚不支持 system-of-record API、多租户治理或完整 GUI 安全保证。
