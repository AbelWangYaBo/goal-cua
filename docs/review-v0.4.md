# GoalCUA v0.4.0 Review Record

## Assessment

Ready to publish as a local prototype.

## Verification

- `uv run pytest`：139 passed。
- `uv build`：sdist 与 wheel 构建成功。
- 透明日志真实 HTTP 运行：health、append、head、proof 均返回 200。
- `docker compose config --quiet`：通过。
- Docker daemon 未运行，因此未执行镜像构建。
- `git diff --check` 与 `compileall`：通过。

## Security Closure

- KMS 收据使用 canonical JSON 严格比较，避免 bool/int 类型混淆。
- 本地 KMS key_id 使用公钥指纹；AWS 使用不可变 key ARN。
- AWS KMS 使用 SHA-256 DIGEST 签名，绕过 RAW 消息大小限制。
- Framework 导出 KMS 公钥到配置路径。
- Merkle 包含证明校验 index、tree_size、leaf sequence 与 receipt hash。
- 日志 leaf 承诺 sequence、receipt hash 与 timestamp，并提供完整性校验。
- JSONL 支持尾部截断恢复和无换行完整行修复。
- 透明日志默认要求 token，支持限流、hex 校验和越界 index 拒绝。
- KMS signature 以 SHA-256 形式追加到透明日志。
- VM 网络探针使用多个独立目标，工具缺失不会误报通过。
- 透明日志部署使用命名卷、非 root 用户和固定依赖版本。

## Boundaries

- 未连接真实云 KMS 或硬件 HSM。
- 未部署生产透明日志或 Witness。
- 未执行真实 VM 逃逸测试。
- 多租户与真实 macOS GUI E2E 仍暂缓。
