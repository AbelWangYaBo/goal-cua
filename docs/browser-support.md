# GoalCUA Browser Driver

## 能力

- 基于 Playwright 的 Chromium 驱动。
- DOM 元素观察：按钮、链接、输入框、选择器及 `role=button`。
- 页面截图。
- 点击、输入、按键、滚动、URL 打开。
- `observation_id` 与当前页面 URL 绑定。
- 元素使用 Playwright ElementHandle 绑定，DOM 重排不会把旧 ID 解析到其他元素。
- `visible_ratio` 结合 CSS 可见性与视口交集。
- 只允许 HTTP(S) URL。

## 使用

无头浏览器：

```python
from goalcua.drivers import create_driver

driver = create_driver("browser", enable_input=True, browser_headless=True)
```

连接已有 Chrome CDP：

```python
driver = create_driver(
    "browser",
    enable_input=True,
    browser_cdp_url="http://127.0.0.1:9222",
)
```

建议使用项目内独立 Chrome 用户目录，并确认调试端口未被其他实例占用。

也可以指定系统 Chrome 可执行文件，Playwright 会使用独立临时配置：

```python
driver = create_driver(
    "browser",
    enable_input=True,
    browser_executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)
```

## 冒烟测试

```bash
uv run goalcua-browser-smoke --output runs/browser-smoke
```

测试会启动本地 HTTP 页面，在真实 Chromium 中完成输入、点击和结果验证，并保存截图与观察 JSON。

## 边界

- 当前元素定位以 DOM 为准，不包含视觉 grounding。
- iframe、Shadow DOM 和复杂自定义组件需要后续适配。
- 浏览器下载、CDP 会话权限和页面登录状态需要设备侧验证。
