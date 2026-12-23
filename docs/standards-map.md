# GoalCUA 成熟标准映射

## 结论

GoalCUA 不需要重新发明所有基础协议。当前最值得立即接入的是：

1. **OpenTelemetry + W3C Trace Context + OTLP**：任务可观测性。
2. **DSSE**：签名收据的标准信封。
3. **CloudEvents**：跨服务事件信封。
4. **in-toto + SLSA**：RSI/发布 provenance。
5. **Rekor/Trillian/Witness 或 SCITT Transparency Service**：生产透明日志。

## 能力映射

| GoalCUA 能力 | 当前状态 | 可借鉴标准/项目 | 建议 |
|---|---|---|---|
| 任务追踪、模型调用、工具调用 | 已有自定义 trace | OpenTelemetry、W3C Trace Context、OTLP、`gen_ai.*` semantic conventions | 立即接入 |
| 签名收据 | 自定义 Ed25519/ECDSA JSON | DSSE、JWS、COSE | 立即接入 DSSE |
| 审计事件交换 | 自定义 JSONL | CloudEvents 1.0 | 立即接入 |
| 透明日志 | 自建 Merkle log | RFC 6962、RFC 9162、Trillian、Rekor、SCITT RFC 9943 | 保留实现，生产对接标准服务 |
| 独立见证 | HTTP Witness 客户端与 Ed25519 验证接口 | Trillian Witness、Sigstore Witness、SCITT witness quorum | 后续接入生产服务 |
| 发布/RSI provenance | Canary 状态记录 | in-toto Statement v1、SLSA Provenance | 立即接入 |
| 供应链签名 | 未实现 | Sigstore Cosign/Fulcio、TUF | 发布链路后续接入 |
| 工作负载身份 | 单用户本地 | SPIFFE/SPIRE、JWT-SVID、X.509-SVID | 生产服务后续接入 |
| 授权策略 | 自研 PolicyEngine | OPA/Rego、Cedar、OpenFGA | 单用户保留自研，多租户再接入 |
| 网络策略 | 自研 allowlist | OPA、Cedar、Kubernetes NetworkPolicy | 保留自研，复杂场景外接 PDP |
| 浏览器自动化 | 未实现 | W3C WebDriver、WebDriver BiDi、CDP | 浏览器适配器优先 BiDi，CDP 兜底 |
| macOS CUA | 已实现驱动骨架 | macOS Accessibility、ScreenCaptureKit、CGEvent | 平台 API，无跨平台标准可直接替代 |
| 密钥管理 | 本地 KeyRing + AWS KMS | Cloud KMS/HSM、Vault、PKCS#11、Keychain | 按部署形态选择 |
| 时间戳 | 日志时间 | RFC 3161、OpenTimestamps | 生产审计后续接入 |
| 事件溯源 | 哈希链 trace | CloudEvents + append-only log | 用 CloudEvents 统一信封 |

## 标准边界

- OpenTelemetry 提供可观测性，不保证 append-only、完整捕获或密码学可验证。
- DSSE 只负责签名信封，不负责密钥托管、透明度或撤销。
- CloudEvents 只负责事件互操作，不负责防篡改。
- in-toto/SLSA 负责 provenance 语义，不替代业务真值验证。
- 透明日志需要独立 Witness 才能更好抵抗 split-view。

## 来源

- OpenTelemetry Specification: https://opentelemetry.io/docs/specs/otel/
- OpenTelemetry GenAI Semantic Conventions: https://opentelemetry.io/docs/specs/semconv/gen-ai/
- Sigstore Bundle Format / DSSE: https://docs.sigstore.dev/about/bundle/
- Sigstore Security Model: https://docs.sigstore.dev/about/security/
- Rekor: https://docs.sigstore.dev/logging/overview/
- SCITT Architecture RFC 9943: https://www.rfc-editor.org/rfc/rfc9943.pdf
- CloudEvents 1.0: https://www.cncf.io/announcements/2019/10/28/serverless-specification-cloudevents-reaches-version-1-0/
- SPIFFE Standards: https://spiffe.io/docs/latest/spiffe-specs/
- Cedar: https://www.cncf.io/projects/cedar/
- W3C WebDriver BiDi: https://www.w3.org/news/2024/first-public-working-draft-webdriver-bidi/
- SLSA / in-toto: https://slsa.dev/spec/v1.0/attestation
