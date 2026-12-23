# GoalCUA Windows 局域网快速配置

本页由 Mac 控制端提供：

- 控制端局域网 IP：`192.168.1.184`
- HTTP 服务端口：`18080`
- Windows Agent 端口：`18765`

请在与 Mac 同一局域网的 Windows 设备上操作。

## 1. 检查能否访问 Mac

在 Windows PowerShell 中执行：

```powershell
Invoke-RestMethod http://192.168.1.184:18080/health
```

应返回：

```json
{"status":"ok","service":"goalcua-lan-bootstrap"}
```

## 2. 下载一键配置脚本

```powershell
Invoke-WebRequest `
  -Uri http://192.168.1.184:18080/setup-windows-agent.ps1 `
  -OutFile "$HOME\setup-windows-agent.ps1"
```

## 3. 以管理员 PowerShell 执行配置

```powershell
& "$HOME\setup-windows-agent.ps1" `
  -MacIp 192.168.1.184 `
  -AllowedApps notepad.exe
```

脚本会自动：

- 识别 Windows 设备的局域网 IPv4 地址；
- 安装 Git、Python、uv；
- 克隆 GoalCUA 仓库并同步依赖；
- 生成 TLS 证书与随机 Token；
- 放行仅来自 `192.168.1.184` 的 `18765` 端口；
- 停止旧 GoalCUA Agent 并启动新 Agent；
- 创建开机自启；
- 等待健康检查通过。

`-AllowedApps` 可以改成需要控制的应用，例如：

```powershell
-AllowedApps "notepad.exe,chrome.exe"
```

也支持精确路径：

```powershell
-AllowedApps "C:\Program Files\Google\Chrome\Application\chrome.exe"
```

## 4. 确认 Agent 健康

```powershell
curl.exe -k https://127.0.0.1:18765/health
```

应返回：

```json
{"status":"ok","platform":"win32","input_enabled":true}
```

## 5. 发送配对文件给 Mac 操作员

配置成功后，把下面两个文件发给 Mac 操作员：

```text
$HOME\.goalcua-windows\pairing.json
$HOME\.goalcua-windows\agent-cert.pem
```

不要发送：

```text
agent-key.pem
token.txt
```

Mac 操作员收到后会执行：

```bash
bash scripts/connect-windows-agent.sh \
  "$HOME/Downloads/pairing.json" \
  "$HOME/Downloads/agent-cert.pem"
```

然后即可远程观察和操作允许列表内的 Windows 应用。

## 网络与安全说明

- 本页仅通过局域网 HTTP 提供，不暴露到公网。
- 一键脚本仍需要访问互联网安装依赖和克隆 GitHub 仓库。
- Windows Agent 使用 HTTPS + Bearer Token。
- 防火墙只允许 Mac 的局域网 IP `192.168.1.184` 连接。
- 截图会裁剪到当前允许窗口；同屏通知或其他窗口遮挡仍可能进入截图。
- UAC 提权窗口和安全桌面默认不可自动化。

## 常见问题

### 无法访问 `192.168.1.184:18080`

- 确认 Mac 与 Windows 在同一局域网。
- 确认 Mac 上的 HTTP 服务正在运行。
- 检查 Windows 防火墙是否阻止出站 HTTP。

### Agent 启动失败

- 使用管理员 PowerShell 重新执行配置脚本。
- 检查 `18765` 端口是否被其他程序占用。
- 查看 PowerShell 输出中的健康检查错误。

### Mac 连接返回 401

- 确认 Mac 使用的是最新 `pairing.json`。
- 重新运行配置脚本会生成新 Token。
