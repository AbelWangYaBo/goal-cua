# GoalCUA v0.8 验证矩阵

## 已验证

| 路径 | 环境 | 结果 |
|---|---|---|
| Windows CUA | Windows 11 / Notepad | observe → click → type → fresh UIA observation 通过 |
| Windows BrowserDriver | Windows 11 / Chromium 161 | `Hello GoalCUA` 冒烟通过 |
| Windows 全量测试 | Windows 11 / Python 3.13 | 200 passed / 10 skipped / 0 failed |
| Windows 完整任务链 | Windows 11 / v0.8.2 | run → verify → replay → bench 全部通过，pytest 201 passed / 11 skipped |
| macOS CUA | macOS / TextEdit | observe → click → type → fresh AX observation 通过 |
| macOS BrowserDriver | macOS / Chromium 1248 | `Hello GoalCUA` 冒烟通过 |
| macOS 全量测试 | macOS / Python 3.13 | 221 passed |
| macOS 完整任务链 | macOS / v0.8.2 | run → verify → replay → bench 全部通过，pytest 223 passed |
| 设备权限 | macOS / Windows | Accessibility、Screen Recording、UIA、mss 等预检通过 |

## GitHub Discussion 可见性反馈

- 已实现 `element_visible`：元素 bounds 同时与窗口和屏幕求交，支持 `min_visible_ratio`。
- 单元测试覆盖完全不可见、部分可见、阈值拒绝。
- 真实 macOS CUA 冒烟确认目标元素 `visible_ratio=1.0`。
- **尚未实现**：其他窗口遮挡检测；当前可见性只判断窗口/屏幕几何关系，不判断 occlusion。

## 尚未验证或接入

- SPIFFE/SPIRE、OPA/Cedar、WebDriver BiDi、SCITT/Rekor/Trillian/Witness 仅完成映射或列入后续，未做真实集成验证。
- Windows DPI/UAC/输入法极端场景未做专项矩阵验证。
- 旧 Discussion 中关于 Windows LAN Agent / 一键安装的 v0.8.0/v0.8.1 说明属于已回滚方案，不代表当前 release。
