# GoalCUA Framework v0.5

## 标准对齐

完整映射见 [standards-map.md](standards-map.md)。

### OpenTelemetry

- `Telemetry` 支持 memory 与 OTLP HTTP exporter。
- span 与 event 使用 OpenTelemetry API。
- 支持 W3C Trace Context `traceparent` 提取、注入与远程父 span。
- 可为 `OTEL_EXPORTER_OTLP_ENDPOINT` 配置 collector。
- 当前先在收据签发路径接入，后续扩展到 observe/plan/execute/verify 全链路。

### DSSE

- `DSSESigner` / `DSSEVerifier` 实现 DSSEv1 PAE。
- 支持 Ed25519 与 ECDSA P-256/SHA-256。
- Framework 提供 `issue_dsse_receipt`。

### CloudEvents

- `CloudEvent` 实现 CloudEvents 1.0 JSON 结构。
- 支持 `traceparent` 扩展属性。
- Framework 提供统一 `event()` 工厂。

### in-toto / SLSA

- `InTotoStatement` 生成 in-toto Statement v1。
- `SLSAProvenance` 生成 SLSA provenance predicate。
- Canary 晋级结果包含绑定实际 artifact SHA-256 的 provenance，并记录评测命令与 artifact 路径。

## 后续标准

- SPIFFE/SPIRE：生产工作负载身份。
- OPA/Cedar：复杂策略与多租户授权。
- WebDriver BiDi：浏览器适配器。
- SCITT/Rekor/Trillian/Witness：生产透明日志与独立见证。
- RFC 3161/OpenTimestamps：可信时间戳。
