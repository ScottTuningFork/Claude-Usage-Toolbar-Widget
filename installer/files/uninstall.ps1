# Removes the Claude Usage Widget for the current Windows user.
# Leaves Claude Code and its sign-in alone.

$appName  = 'Claude Usage Widget'
$dest     = Join-Path $env:LOCALAPPDATA "Programs\$appName"
$startup  = [Environment]::GetFolderPath('Startup')
$programs = [Environment]::GetFolderPath('Programs')

Get-Process -Name 'ClaudeUsageWidget' -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500

Remove-Item (Join-Path $startup  "$appName.lnk")           -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $programs "$appName.lnk")           -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $programs "Uninstall $appName.lnk") -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $env:USERPROFILE '.claude-usage-widget.json') -Force -ErrorAction SilentlyContinue
Remove-Item $dest -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "Claude Usage Widget removed." -ForegroundColor Green
Start-Sleep -Seconds 3
