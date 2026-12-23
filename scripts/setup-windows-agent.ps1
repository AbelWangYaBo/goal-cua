param(
    [Parameter(Mandatory = $true)]
    [string]$MacIp,

    [Parameter(Mandatory = $false)]
    [string]$WindowsIp,

    [string]$AllowedApps = "notepad.exe",

    [string]$RepoPath = (Join-Path $HOME "goal-cua")
)

$ErrorActionPreference = "Stop"

function Test-Administrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not (Test-Administrator)) {
    throw "Please run this script in an Administrator PowerShell window."
}

if (-not $WindowsIp) {
    $WindowsIp = (Get-NetIPConfiguration |
        Where-Object { $_.IPv4DefaultGateway -ne $null } |
        Select-Object -First 1).IPv4Address.IPAddress
    if (-not $WindowsIp) {
        throw "Unable to detect a Windows LAN IPv4 address. Pass -WindowsIp explicitly."
    }
}

$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    winget install -e --id Git.Git
}
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    winget install -e --id Python.Python.3.13
}
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    winget install -e --id astral-sh.uv
}

$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")

if (-not (Test-Path $RepoPath)) {
    git clone https://github.com/AbelWangYaBo/goal-cua.git $RepoPath
}

Set-Location $RepoPath
uv sync

$dataDir = Join-Path $HOME ".goalcua-windows"
New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
$certPath = Join-Path $dataDir "agent-cert.pem"
$keyPath = Join-Path $dataDir "agent-key.pem"

uv run goalcua-windows-agent --generate-cert `
    --host $WindowsIp `
    --ssl-certfile $certPath `
    --ssl-keyfile $keyPath

$token = [guid]::NewGuid().ToString("N")
[Environment]::SetEnvironmentVariable("GOALCUA_AGENT_TOKEN", $token, "User")
$env:GOALCUA_AGENT_TOKEN = $token
$tokenPath = Join-Path $dataDir "token.txt"
Set-Content -Path $tokenPath -Value $token -Encoding ascii

icacls $dataDir /inheritance:r /grant:r "$($env:USERDOMAIN)\$($env:USERNAME):(OI)(CI)F" | Out-Null

$ruleName = "GoalCUA Windows Agent"
if (Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue) {
    Remove-NetFirewallRule -DisplayName $ruleName
}
New-NetFirewallRule `
    -DisplayName $ruleName `
    -Direction Inbound `
    -Protocol TCP `
    -LocalPort 18765 `
    -RemoteAddress $MacIp `
    -Action Allow | Out-Null

$uvPath = (Get-Command uv).Source
$arguments = @(
    "run",
    "goalcua-windows-agent",
    "--host", "0.0.0.0",
    "--port", "18765",
    "--allowed-apps", "`"$AllowedApps`"",
    "--enable-input",
    "--ssl-certfile", "`"$certPath`"",
    "--ssl-keyfile", "`"$keyPath`""
) -join " "

$listeners = Get-NetTCPConnection -LocalPort 18765 -State Listen -ErrorAction SilentlyContinue
foreach ($listener in $listeners) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)" -ErrorAction SilentlyContinue
    if ($process -and $process.CommandLine -like "*goalcua-windows-agent*") {
        Stop-Process -Id $listener.OwningProcess -Force
    }
}
Start-Sleep -Seconds 1

$startup = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startup "GoalCUA Windows Agent.lnk"
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $uvPath
$shortcut.Arguments = $arguments
$shortcut.WorkingDirectory = $RepoPath
$shortcut.WindowStyle = 7
$shortcut.Save()

Start-Process -FilePath $uvPath -ArgumentList $arguments -WorkingDirectory $RepoPath -WindowStyle Hidden

$healthy = $false
for ($attempt = 0; $attempt -lt 20; $attempt++) {
    Start-Sleep -Seconds 1
    $health = & curl.exe -k -s https://127.0.0.1:18765/health 2>$null
    if ($LASTEXITCODE -eq 0 -and $health -match '"status":"ok"') {
        $healthy = $true
        break
    }
}
if (-not $healthy) {
    throw "GoalCUA Windows Agent did not become healthy on port 18765."
}

$pairing = [ordered]@{
    url = "https://${WindowsIp}:18765"
    token = $token
    cert_path = $certPath
} | ConvertTo-Json
$pairingPath = Join-Path $dataDir "pairing.json"
Set-Content -Path $pairingPath -Value $pairing -Encoding utf8

Write-Host "GoalCUA Windows Agent configured."
Write-Host "Send these two files to the Mac operator:"
Write-Host "  $pairingPath"
Write-Host "  $certPath"
Write-Host "Do not send agent-key.pem or token.txt separately."
