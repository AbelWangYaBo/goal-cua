# Security

GoalCUA 当前提供跨平台 CUA 框架原型 `v0.8.0`，包含 CSV 产物任务、OpenAI-compatible 模型客户端、macOS/Windows CUA 驱动、Windows 局域网 Agent、网络执行、签名收据、事务补偿、SoR 回读、密钥轮换、外部锚点、KMS 签名、透明日志、VM 逃逸测试接口，以及 OpenTelemetry、DSSE、CloudEvents、in-toto/SLSA 标准对齐。

当前已实现：

- 模型端点由用户配置，可按本地、局域网或公网设置信任等级、安全等级和优先级；
- 网络出口白名单；
- 应用、数据与文件范围策略；
- 严格闭环与副作用验证；
- 哈希链审计、Ed25519 签名收据与 evidence-only 回放；
- 有边界 RSI，不自动修改安全内核；
- 不在日志中保存密钥或敏感内容。

当前限制：

- 哈希链可检测意外篡改，但不能抵抗能重算整条链的攻击者；签名收据、密钥轮换、文件/HTTPS 外部锚点、KMS 签名与透明日志接口已实现，真实 KMS/HSM 与生产日志尚未部署。
- `goalcua-framework` 是 Agent-facing CLI，仅保留模型路由与 sandbox profile 生成。
- `goalcua` 是可信操作员核心 CLI，提供 run/verify/replay/bench/propose，不应直接交给不可信 Agent。
- RSI 评测、收据、密钥轮换、锚点、SoR 与 VM 操作只通过可信操作员/CI 的库 API 调用。
- MCP 公共工具只接受可信合同根目录内的 Contract。
- 已提供 FileSystem/SQLite SoR 与 VM 沙箱接口，但尚未完成生产 VM 逃逸测试、多租户治理或 macOS/Windows 真实 GUI 端到端评测。
- Windows 局域网 Agent 要求 Token、TLS 和应用白名单；不应暴露到公网。
- Windows 截图裁剪到允许窗口，但同屏通知/遮挡仍可能被捕获；Token 持有者有权观察允许应用。

如发现安全问题，请通过 GitHub 的私有安全报告功能联系维护者，不要公开包含敏感细节。
