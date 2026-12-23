# GoalCUA Windows Support

## 当前状态

GoalCUA v0.7.0 增加 Windows CUA 驱动骨架与离线测试。真实 Windows 设备 E2E 尚未执行。

## Windows 驱动

- UI Automation：元素树、名称、角色、bounds、可见比例。
- Windows Graphics Capture / mss：截图。
- SendInput：鼠标、键盘、滚动。
- 前台窗口与 observation_id 绑定。
- 允许列表内 executable 名称或精确路径。
- Windows 私钥使用 DPAPI 加密存储，POSIX 继续使用 owner-only 权限校验。
- 拒绝 URL 与非 `.exe` open 目标。

## 平台选择

```python
from goalcua.drivers import create_driver

driver = create_driver("win32", enable_input=True)
```

可选平台值：

- `darwin`：macOS Driver。
- `win32`：Windows Driver。
- `mock`：离线 Mock Driver。

## 安装

Windows 依赖通过 platform marker 自动安装：

- `uiautomation`
- `mss`
- `pywin32`

macOS 依赖只在 macOS 安装。

## 设备预检

```powershell
uv run goalcua-device-check
```

检查：

- Windows 平台。
- `uiautomation`、`mss`、`win32gui` 是否可导入。
- Python 版本。

## 真机验证建议

- 先使用 Notepad 等允许列表内应用。
- 验证 UIA 元素名称、bounds 与可见比例。
- 验证 observation 后切换窗口会被拒绝。
- 验证输入法、中文、特殊键、滚动。
- 验证 emoji 与非 BMP 字符。
- 验证管理员权限应用与 UAC 边界。
- 记录 Windows 版本、DPI、应用版本与 trace。

局域网远程控制见 [windows-lan-agent.md](windows-lan-agent.md)。

## 已知边界

- 未在真实 Windows 设备执行端到端任务。
- UIA 对部分自绘应用支持有限。
- 安全桌面、UAC 提权窗口默认不可自动化。
- 多租户暂缓。
