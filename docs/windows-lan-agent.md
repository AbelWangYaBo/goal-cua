# GoalCUA Windows 局域网 Agent 配置

如果 Mac 已启动局域网 bootstrap 服务，Windows 设备可直接打开：

```text
http://192.168.1.184:18080/windows-lan-quickstart.md
```

该页面使用当前 Mac 的真实局域网 IP，并提供一键配置命令。

## 架构

```text
Mac：模型、规划、策略、验证、trace
          │ HTTPS + Bearer Token
          ▼
Windows：GoalCUA Windows Agent
          ├─ UIAutomation 观察
          ├─ mss 截图
          └─ SendInput 执行
```

Windows Agent 只暴露 `health`、`observe`、`execute`，不提供 shell 或任意文件读取。

## 1. Windows 准备

- Windows 10/11。
- 与 Mac 处于同一局域网。
- 建议为 Windows 设置 DHCP 保留或固定 IP。
- 安装 Python 3.11+ 与 uv。

PowerShell 示例：

```powershell
winget install -e --id=Python.Python.3.13
winget install -e --id=astral-sh.uv
```

## 2. 获取代码

```powershell
git clone https://github.com/AbelWangYaBo/goal-cua.git
cd goal-cua
uv sync
```

也可以使用一键配置脚本。以管理员 PowerShell 在任意目录运行：

```powershell
Invoke-WebRequest `
  -Uri https://raw.githubusercontent.com/AbelWangYaBo/goal-cua/v0.8.1/scripts/setup-windows-agent.ps1 `
  -OutFile "$HOME\setup-windows-agent.ps1"

& "$HOME\setup-windows-agent.ps1" `
  -MacIp 192.168.1.10 `
  -WindowsIp 192.168.1.20 `
  -AllowedApps notepad.exe
```

脚本会完成后续 3～6 步，并生成：

- `$HOME\.goalcua-windows\pairing.json`
- `$HOME\.goalcua-windows\agent-cert.pem`

把这两个文件发给 Mac 操作员即可。不要发送 `agent-key.pem` 或 `token.txt`。

## 3. 生成 TLS 证书

将下面的 IP 换成 Windows 设备的局域网 IP：

```powershell
uv run goalcua-windows-agent --generate-cert `
  --host 192.168.1.20 `
  --ssl-certfile "$HOME\.goalcua-windows\agent-cert.pem" `
  --ssl-keyfile "$HOME\.goalcua-windows\agent-key.pem"
```

证书的 SAN 会绑定该 IP。Mac 端使用 `agent-cert.pem` 作为 CA 校验文件。

## 4. 设置访问 Token

PowerShell：

```powershell
$token = [guid]::NewGuid().ToString("N")
[Environment]::SetEnvironmentVariable("GOALCUA_AGENT_TOKEN", $token, "User")
```

请把 Token 保存在密码管理器中，并只发给受信任的 Mac。不要提交到 Git。

## 5. 放行防火墙端口

以管理员身份打开 PowerShell，将远程地址改成 Mac 的局域网 IP：

```powershell
New-NetFirewallRule `
  -DisplayName "GoalCUA Windows Agent" `
  -Direction Inbound `
  -Protocol TCP `
  -LocalPort 18765 `
  -RemoteAddress 192.168.1.10 `
  -Action Allow
```

不要把 18765 端口暴露到公网。

## 6. 启动 Agent

在 Windows 的交互式桌面会话中运行：

```powershell
uv run goalcua-windows-agent `
  --host 0.0.0.0 `
  --port 18765 `
  --allowed-apps notepad.exe `
  --enable-input `
  --ssl-certfile "$HOME\.goalcua-windows\agent-cert.pem" `
  --ssl-keyfile "$HOME\.goalcua-windows\agent-key.pem"
```

说明：

- `--allowed-apps` 是应用白名单，可填多个逗号分隔的 exe 名称或精确路径。
- `--enable-input` 关闭时只能观察，不能点击或输入。
- 不要以 Windows Service 或 Session 0 方式运行，否则通常无法访问用户桌面。
- UAC 提权窗口和安全桌面默认不可自动化。

## 7. Windows 本机自检

```powershell
curl.exe -k https://127.0.0.1:18765/health
```

应返回：

```json
{"status":"ok","platform":"win32","input_enabled":true}
```

## 8. Mac 连接

把 `agent-cert.pem` 复制到 Mac，然后：

```bash
export GOALCUA_WINDOWS_URL="https://192.168.1.20:18765"
export GOALCUA_WINDOWS_TOKEN="你的 Token"
export GOALCUA_WINDOWS_CA="$HOME/Downloads/agent-cert.pem"

uv run python - <<'PY'
import os
from goalcua.remote import RemoteWindowsDriver

driver = RemoteWindowsDriver(
    os.environ["GOALCUA_WINDOWS_URL"],
    token=os.environ["GOALCUA_WINDOWS_TOKEN"],
    ca_file=os.environ["GOALCUA_WINDOWS_CA"],
)
observation = driver.observe()
print(observation.active_app)
print(len(observation.elements))
driver.close()
PY
```

如果使用一键配置脚本，可在 Mac 仓库目录直接执行：

```bash
bash scripts/connect-windows-agent.sh \
  "$HOME/Downloads/pairing.json" \
  "$HOME/Downloads/agent-cert.pem"
```

## 9. 开机自启

可使用任务计划程序：

- 触发器：用户登录时。
- 操作：启动 `uv.exe`。
- 参数：`run goalcua-windows-agent --host 0.0.0.0 --port 18765 --allowed-apps notepad.exe --enable-input --ssl-certfile <repo>\agent-cert.pem --ssl-keyfile <repo>\agent-key.pem`
- 起始于：GoalCUA 仓库目录。
- 使用：当前交互式用户。

也可把同样命令放入 `shell:startup` 目录的快捷方式。

## 10. 安全边界

- Token 必须足够随机，且不要写入仓库。
- TLS 证书只绑定局域网 IP，Mac 端固定 CA 校验。
- 防火墙只允许指定 Mac IP。
- Agent 只接受白名单应用与预定义动作。
- 截图裁剪到当前允许窗口；同屏通知或其他窗口遮挡仍可能进入截图。
- Token 持有者拥有该允许应用的观察与输入权限，不等同于完整桌面隐私隔离。
- 不提供 shell、任意文件读取或任意 URL 打开。
- 定期轮换 Token 与证书。

## 常见问题

### Mac 连接被拒绝

- 检查 Windows Agent 是否在运行。
- 检查 Windows 防火墙规则。
- 检查 Mac 和 Windows 是否在同一网段。

### TLS 校验失败

- 确认证书 SAN 是 Windows 的局域网 IP。
- Mac 端使用 `agent-cert.pem`，不要使用私钥。

### UIA 元素为空

- 确认 Agent 运行在交互式桌面会话。
- 确认当前应用不是以更高权限运行。

### 输入无反应

- 确认使用了 `--enable-input`。
- 确认目标应用不是管理员权限或安全桌面窗口。
- 检查 Windows UIPI 限制。
