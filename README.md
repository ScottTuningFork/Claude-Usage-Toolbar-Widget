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

Only one copy runs at a time: starting it again while it is running does nothing.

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

## Staying running

Starting the widget starts a small **watcher**, which runs the widget itself as a second process
(`--run`). If the widget stops for any reason other than Quit (a crash, or Windows closing it after
it stops responding), the watcher starts it again after 5 seconds. If it stops 3 times within
10 minutes, the watcher waits a minute between tries instead.

Choosing **Quit** from the right-click menu closes the widget and the watcher, and it stays closed
until you start it again or next sign in to Windows.

So in Task Manager you will see two `pythonw.exe` processes (or `ClaudeUsageWidget.exe` for the
installed exe; a one-file PyInstaller exe adds a third, its unpacking stub). That is normal.

### Log

The watcher and widget write a short log to `%USERPROFILE%\.claude-usage-widget.log`:

```
2026-12-20 08:55:28 [33116] started
2026-12-20 08:55:40 [33116] widget stopped (exit code 4294967295) after 12 s; restarting
2026-12-20 08:55:58 [33116] quit
```

It records starts, restarts and Quit, failed usage reads, and any error inside the widget with
its traceback. Sign-in tokens are never written to it. When it passes 200 kB it is cut back to the
last 200 lines.

If the widget misbehaves, this file is the first thing to look at.

## How it works

It asks for the same usage figures Claude Code's `/usage` command shows
(`https://api.anthropic.com/api/oauth/usage`). That endpoint is not publicly documented, so a future
change on Anthropic's side may need an update here; the widget then shows "Usage read failed".

The Claude desktop app's own sign-in is stored encrypted, which is why the CLI sign-in is needed.

The Windows 11 taskbar moves in front of everything whenever it is clicked, and a background app
can no longer push itself back above it with the usual "always on top" call. So once a second the
widget checks whether the taskbar is covering it and, if so, hides and re-shows itself, which puts
it back on top without taking keyboard focus. You may see a brief blink when that happens.

## Licence

MIT, see [LICENSE](LICENSE).
