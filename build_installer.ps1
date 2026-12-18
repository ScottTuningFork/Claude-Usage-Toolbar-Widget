# Builds "Claude Usage Widget Installer.zip": a standalone exe of the widget
# plus the files in installer\, ready to give to someone without Python.
#
#   powershell -ExecutionPolicy Bypass -File build_installer.ps1 [-Out <zip path>]
#
# Needs Python with PyInstaller (python -m pip install pyinstaller).
# Default output: Claude Usage Widget Installer.zip in this folder (git ignores it).

param([string]$Out)

$ErrorActionPreference = 'Stop'
$root  = Split-Path -Parent $MyInvocation.MyCommand.Path
# build outside the repo: sync tools such as Dropbox lock the exe mid-write
$build = Join-Path ([IO.Path]::GetTempPath()) 'claude-usage-widget-build'
$stage = Join-Path $build 'Claude Usage Widget'
if (-not $Out) { $Out = Join-Path $root 'Claude Usage Widget Installer.zip' }

Remove-Item $build -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force (Join-Path $build 'pyi') | Out-Null

# 1. exe (PyInstaller names it after the script, so copy it under the exe name)
$src = Join-Path $build 'pyi\ClaudeUsageWidget.pyw'
Copy-Item (Join-Path $root 'claude_usage_widget.pyw') $src
$ErrorActionPreference = 'Continue'   # PyInstaller logs to stderr
python -m PyInstaller --noconfirm --onefile --noconsole --name ClaudeUsageWidget `
    --distpath (Join-Path $build 'pyi\dist') --workpath (Join-Path $build 'pyi\work') `
    --specpath (Join-Path $build 'pyi') $src
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed ($LASTEXITCODE)" }
$ErrorActionPreference = 'Stop'

# 2. stage: installer files + exe
Copy-Item (Join-Path $root 'installer') $stage -Recurse
Copy-Item (Join-Path $build 'pyi\dist\ClaudeUsageWidget.exe') (Join-Path $stage 'files')

# 3. zip
New-Item -ItemType Directory -Force (Split-Path -Parent $Out) | Out-Null
if (Test-Path $Out) { Remove-Item $Out -Force }
Compress-Archive -Path $stage -DestinationPath $Out
Remove-Item $build -Recurse -Force
Write-Host "Built $Out" -ForegroundColor Green
