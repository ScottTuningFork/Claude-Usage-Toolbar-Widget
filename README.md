# Claude Usage Toolbar Widget

A small Windows widget that shows your Claude plan limits on the taskbar:

```
5h 2h19m 27%   Week 6d7h 7%   Fable 8%
```

- **5h**: the 5-hour session limit, with the time until it resets
- **Week**: the weekly all-models limit, with the time until it resets
- **Per-model weekly limits** (such as Fable), when your plan has them

Each limit has a thin bar under it: blue below 70%, amber from 70%, red from 85% (within 15% of the limit).

## Requirements

- Windows 10 or 11
- Python 3.10+ (standard library only; nothing to `pip install`)
- Claude Code CLI, signed in once:

  ```powershell
  irm https://claude.ai/install.ps1 | iex
  claude
  ```

  then type `/login` and finish the sign-in in the browser.

The widget reads the CLI's sign-in from `%USERPROFILE%\.claude\.credentials.json`.
It renews the token itself when it expires and writes it back, so the CLI keeps working too.

## Run

```powershell
pythonw claude_usage_widget.pyw
```

### Start with Windows

Put a shortcut in your Startup folder (`Win+R`, `shell:startup`) with the target:

```
pythonw.exe "C:\path\to\claude_usage_widget.pyw"
```

## Installer for people without Python

`build_installer.ps1` makes `Claude Usage Widget Installer.zip` in this folder: the widget as a standalone
exe (PyInstaller) plus the files in `installer\`. The person unzips it and double-clicks
`Install.cmd`, which:

- copies the exe to `%LOCALAPPDATA%\Programs\Claude Usage Widget` (no admin rights needed)
- adds shortcuts to start it with Windows, reopen it from the Start menu, and uninstall it
- installs Claude Code from claude.ai if it is missing (asks first), then opens it for `/login`
- starts the widget

`installer\READ ME FIRST.txt` walks them through it, including the "Windows protected your PC"
warning that appears because the exe is not code-signed.

```powershell
python -m pip install pyinstaller
powershell -ExecutionPolicy Bypass -File build_installer.ps1
```

## Using it

| Action | Strip (taskbar) | Box (top-left) |
| --- | --- | --- |
| Drag | slide along the taskbar (remembered) | move anywhere |
| Double-click | re-centre on the taskbar | snap back to the top-left |
| Hover | reset times and last update | |
| Right-click | Refresh, switch look, Quit | Refresh, switch look, Quit |

It checks usage every 3 minutes. If a check fails, it keeps the last numbers and shows an amber `!`.
Your choice of look and strip position are saved in `%USERPROFILE%\.claude-usage-widget.json`.

## How it works

It asks for the same usage figures Claude Code's `/usage` command shows
(`https://api.anthropic.com/api/oauth/usage`). That endpoint is not publicly documented, so a future
change on Anthropic's side may need an update here; the widget then shows "Usage read failed".

The Claude desktop app's own sign-in is stored encrypted, which is why the CLI sign-in is needed.

## Licence

MIT, see [LICENSE](LICENSE).
