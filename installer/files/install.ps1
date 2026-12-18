# Installs the Claude Usage Widget for the current Windows user.
# Run it through Install.cmd (double-click), which sits next to this folder.

$ErrorActionPreference = 'Stop'
$here     = Split-Path -Parent $MyInvocation.MyCommand.Path
$appName  = 'Claude Usage Widget'
$exeName  = 'ClaudeUsageWidget.exe'
$dest     = Join-Path $env:LOCALAPPDATA "Programs\$appName"
$startup  = [Environment]::GetFolderPath('Startup')
$programs = [Environment]::GetFolderPath('Programs')
$creds    = Join-Path $env:USERPROFILE '.claude\.credentials.json'

function Write-Step($t) { Write-Host ''; Write-Host "== $t" -ForegroundColor Cyan }

function New-Shortcut($path, $target, $workdir, $arguments = '') {
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($path)
    $s.TargetPath = $target
    $s.Arguments = $arguments
    $s.WorkingDirectory = $workdir
    $s.Save()
}

function Find-Claude {
    $c = Get-Command claude -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    $p = Join-Path $env:USERPROFILE '.local\bin\claude.exe'
    if (Test-Path $p) { return $p }
    return $null
}

Write-Host "Claude Usage Widget installer" -ForegroundColor White

# 1. Copy the program ---------------------------------------------------------
Write-Step "Installing to $dest"
Get-Process -Name 'ClaudeUsageWidget' -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item (Join-Path $here $exeName)        $dest -Force
Copy-Item (Join-Path $here 'uninstall.ps1') $dest -Force
Get-ChildItem $dest -Recurse | Unblock-File -ErrorAction SilentlyContinue
$exe = Join-Path $dest $exeName

# 2. Shortcuts: start with Windows + Start menu -------------------------------
Write-Step "Adding shortcuts (start with Windows, Start menu)"
New-Shortcut (Join-Path $startup  "$appName.lnk") $exe $dest
New-Shortcut (Join-Path $programs "$appName.lnk") $exe $dest
New-Shortcut (Join-Path $programs "Uninstall $appName.lnk") `
    (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe') $dest `
    "-NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $dest 'uninstall.ps1')`""

# 3. Claude Code sign-in -----------------------------------------------------
Write-Step "Checking the Claude Code sign-in"
if (Test-Path $creds) {
    Write-Host "Already signed in."
} else {
    Write-Host "The widget reads your usage through Claude Code (Anthropic's command-line tool)."
    Write-Host "It needs to be installed and signed in once."
    $claude = Find-Claude
    if (-not $claude) {
        $a = Read-Host "Claude Code is not installed. Install it now from claude.ai? [Y/n]"
        if ($a -eq '' -or $a -match '^[Yy]') {
            Invoke-RestMethod https://claude.ai/install.ps1 | Invoke-Expression
            $claude = Find-Claude
        }
    }
    if ($claude) {
        Write-Host ''
        Write-Host "Claude Code will open now. In it:" -ForegroundColor Yellow
        Write-Host "  1. type  /login  and press Enter, then finish signing in in your browser"
        Write-Host "  2. once it says you are logged in, type  /exit  and press Enter"
        Read-Host "Press Enter to open Claude Code"
        & $claude
        if (Test-Path $creds) {
            Write-Host "Signed in." -ForegroundColor Green
        } else {
            Write-Host "Not signed in yet. You can do it later: open PowerShell, run  claude  then  /login" -ForegroundColor Yellow
        }
    } else {
        Write-Host "Skipped. Install Claude Code later from https://claude.ai/code, run  claude  and type  /login" -ForegroundColor Yellow
    }
}

# 4. Start it -----------------------------------------------------------------
Write-Step "Starting the widget"
Start-Process $exe -WorkingDirectory $dest
Write-Host ''
Write-Host "Done. The widget sits in the middle of your taskbar." -ForegroundColor Green
Write-Host "Drag it sideways to move it, hover for reset times, right-click for options."
Write-Host "If you quit it, start it again from the Start menu: $appName."
Write-Host "To remove it: Start menu > Uninstall $appName."
