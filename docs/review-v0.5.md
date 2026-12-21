# GoalCUA v0.5.0 Review Record

## Assessment

Ready to publish as a local prototype.

## Verification

- `uv run pytest`：157 passed。
- `uv build`：sdist 与 wheel 构建成功。
- `git diff --check` 与 `compileall`：通过。

## Standards Closure

- DSSE PAE、Ed25519/ECDSA 验签与畸形信封 fail-closed。
- CloudEvents 1.0 必填字段、RFC3339 time、可选字段与扩展字段保护。
- OpenTelemetry memory/OTLP、W3C traceparent 提取/注入、provider shutdown 与幂等 close。
- in-toto Statement v1 与 SLSA provenance。
- Canary provenance 绑定实际 artifact SHA-256，目录 digest 使用长度前缀避免碰撞。
- artifact 缺失或 provenance 生成失败时回滚 Canary 状态与文件系统。
- SLSA/in-toto 时间戳使用 UTC `Z`。
- SECURITY 明确区分 Agent-facing `goalcua-framework` 与可信操作员 `goalcua`。

## Research

标准映射与来源见 [standards-map.md](standards-map.md)。

## Boundaries

- OpenTelemetry 仅提供可观测性，不替代签名收据和透明日志。
- DSSE/CloudEvents/in-toto 适配仍为原型实现，未做完整外部互操作测试。
- SPIFFE/SPIRE、OPA/Cedar、WebDriver BiDi、SCITT/Rekor/Trillian/Witness 仍为后续接入项。
- 真实云 KMS/HSM、生产透明日志/Witness、真实 VM 逃逸与 macOS GUI E2E 仍未验证。
