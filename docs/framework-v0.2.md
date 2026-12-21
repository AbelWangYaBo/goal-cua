# GoalCUA Framework v0.2

## 模型边界

模型不是本地或云端的二选一，而是用户配置的受信任端点：

- 本地：loopback。
- 局域网：LAN/VPN。
- 公网：Internet API。

每个端点可配置：

- `trust_level`：0～5。
- `security_level`：permissive / balanced / strict / paranoid。
- `priority`：路由优先级。
- `capabilities`：text / vision / tools。
- `max_data_class`：public / internal / confidential / secret。
- `api_key_env`：密钥只从环境变量读取。

路由策略支持 `trust`、`latency`、`cost`，调用方还可指定最低信任等级和数据等级。

`framework.security_level` 是全局不可降低的安全地板；调用方显式传入的 `min_security` 只能提高，不能降低该地板。

## 完整框架模块

- `config.py`：模型端点、信任等级、安全等级、优先级。
- `framework.py`：统一门面。
- `drivers/macos.py`：macOS `screencapture` 截图、Accessibility、CGEvent 输入。
- macOS 输入命令必须绑定最新 `observation_id`，并校验 `expected_active_app`；前台应用变化时拒绝执行。
- `drivers/mock.py`：离线测试驱动。
- `network.py`：默认拒绝的网络执行器。
- 网络执行支持流式响应大小上限、总时限、逐跳重定向复查和跨 origin 敏感头剥离。
- 总时限为 cooperative deadline；生产环境仍需进程级或异步硬超时。
- `receipts.py`：Ed25519 签名收据。
- 网络收据记录完整请求链、最终 URL/方法、请求与响应摘要；二进制响应使用 base64 返回。
- `transactions.py`：副作用事务与补偿。
- `sandbox.py`：macOS sandbox profile。
- 现有 Contract、Policy、Runner、Verifier、Trace、Replay、RSI、MCP。

## 示例配置

见 `examples/full-framework.toml`。

## CLI

以下是 v0.2 历史接口；v0.3 起 Agent-facing CLI 仅保留模型路由与 sandbox profile，收据等敏感操作改为可信操作员/CI 库 API。

```bash
uv run goalcua-framework --config examples/full-framework.toml route \
  --capabilities vision --data-class confidential --priority latency

uv run goalcua-framework --config examples/full-framework.toml receipt \
  --payload '{"goal_id":"demo","status":"succeeded"}'

uv run goalcua-framework --config examples/full-framework.toml sandbox-profile
```

## 当前限制

- macOS 驱动已具备截图、Accessibility 焦点读取和 CGEvent 输入，但尚未做真实权限下的端到端 GUI 任务评测。
- 沙箱使用 macOS `sandbox-exec` profile，生产场景仍需 VM 隔离验证。
- 签名收据已可生成和验证，密钥轮换、外部锚点和 KMS/HSM 尚未实现。
- 事务补偿框架已具备，具体业务补偿动作需要适配器提供。
