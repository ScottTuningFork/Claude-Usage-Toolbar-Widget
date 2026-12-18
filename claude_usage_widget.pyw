"""Claude usage widget: shows the plan limits (5-hour, weekly, per-model
weekly such as Fable) with percent used and time to reset.

Two looks, switched from the right-click menu (the choice is remembered):
  * strip - one slim line sitting on the Windows taskbar (default).
            Drag it sideways to move it; double-click to re-centre.
            Hover for reset times.
  * box   - a small panel pinned to the top-left corner of the screen.
            Drag to move; double-click snaps it back.

Data: the same usage endpoint Claude Code's /usage uses, read with the
Claude Code CLI sign-in in %USERPROFILE%\\.claude\\.credentials.json.
Run `claude` once and /login if that file is missing. The token is refreshed
here when it expires and written back, so the CLI keeps working too.
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
from datetime import datetime, timezone

CRED_PATH = os.path.join(os.path.expanduser("~"), ".claude", ".credentials.json")
SETTINGS_PATH = os.path.join(os.path.expanduser("~"), ".claude-usage-widget.json")
USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
TOKEN_URL = "https://console.anthropic.com/v1/oauth/token"
CLIENT_ID = "9d1c250a-e61b-44d9-88ed-5944d1962f5e"
POLL_S = 180          # the endpoint rate-limits; 3 min is plenty

BG, FG, DIM = "#1b1b1f", "#e8e6e3", "#8a8a93"
STRIP_BG = "#1f1f1f"  # close to the Windows 11 dark taskbar
TRACK = "#3a3a42"
WARN = "#d9a03f"

# Crisp text on scaled displays; all sizes below are multiplied by S.
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
try:
    S = ctypes.windll.user32.GetDpiForSystem() / 96
except Exception:
    S = 1.0


def px(v):
    return int(round(v * S))


def bar_colour(p):
    if p >= 85:   # within 15% of the limit
        return "#e5534b"
    if p >= 70:
        return WARN
    return "#5aa9e6"


def fmt_left(iso):
    if not iso:
        return ""
    try:
        t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return ""
    s = int((t - datetime.now(timezone.utc)).total_seconds())
    if s <= 0:
        return "now"
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m = s // 60
    if d:
        return f"{d}d {h}h"
    if h:
        return f"{h}h {m:02d}m"
    return f"{m}m"


def label_for(key):
    if key == "five_hour":
        return "5-hour"
    if key == "seven_day":
        return "Weekly"
    if key.startswith("seven_day_"):
        return "Weekly " + key[len("seven_day_"):].replace("_", " ").title()
    return key.replace("_", " ")


def short_label(name):
    """Label for the taskbar strip, where space is tight."""
    if name == "5-hour":
        return "5h"
    if name == "Weekly":
        return "Week"
    if name.startswith("Weekly "):
        return name[len("Weekly "):]
    return name


def limits_rows(data):
    """Rows from the reply's `limits` list: 5-hour, weekly, and per-model
    weekly limits (e.g. Fable), as the app's usage card shows them."""
    rows = []
    for lim in data.get("limits") or []:
        pct = lim.get("percent_precise", lim.get("percent"))
        if pct is None:
            continue
        kind = lim.get("kind", "")
        if kind == "session":
            name = "5-hour"
        elif kind == "weekly_all":
            name = "Weekly"
        else:
            scope = lim.get("scope") or {}
            who = None
            for part in ("model", "surface"):
                if isinstance(scope.get(part), dict):
                    who = who or scope[part].get("display_name")
            who = who or lim.get("scope_key") or kind
            name = ("Weekly " if lim.get("group") == "weekly" else "") + str(who).title()
        rows.append((name, float(pct), lim.get("resets_at")))
    return rows


# ---------------------------------------------------------------- settings
def load_settings():
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_settings(s):
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(s, f)
    except OSError:
        pass


# ---------------------------------------------------------------- data
def load_creds():
    with open(CRED_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_creds(data):
    tmp = CRED_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, CRED_PATH)


def post_json(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"},
                                 method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def refresh_token(creds):
    oa = creds["claudeAiOauth"]
    r = post_json(TOKEN_URL, {"grant_type": "refresh_token",
                              "refresh_token": oa["refreshToken"],
                              "client_id": CLIENT_ID})
    oa["accessToken"] = r["access_token"]
    if r.get("refresh_token"):
        oa["refreshToken"] = r["refresh_token"]
    oa["expiresAt"] = int((time.time() + r.get("expires_in", 3600)) * 1000)
    save_creds(creds)
    return oa["accessToken"]


def get_usage():
    creds = load_creds()
    oa = creds["claudeAiOauth"]
    token = oa["accessToken"]
    if oa.get("expiresAt", 0) / 1000 < time.time() + 60:
        token = refresh_token(creds)
    for attempt in (0, 1):
        req = urllib.request.Request(USAGE_URL, headers={
            "Authorization": f"Bearer {token}",
            "anthropic-beta": "oauth-2025-04-20",
            "User-Agent": "claude-usage-widget",
        })
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 401 and attempt == 0:
                token = refresh_token(load_creds())
                continue
            raise


# ---------------------------------------------------------------- Windows
class APPBARDATA(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("hWnd", wt.HWND),
                ("uCallbackMessage", wt.UINT), ("uEdge", wt.UINT),
                ("rc", wt.RECT), ("lParam", wt.LPARAM)]


def taskbar_rect():
    """(left, top, right, bottom, edge) of the primary taskbar, or None.
    edge: 0 left, 1 top, 2 right, 3 bottom."""
    try:
        d = APPBARDATA()
        d.cbSize = ctypes.sizeof(d)
        if not ctypes.windll.shell32.SHAppBarMessage(5, ctypes.byref(d)):
            return None
        r = d.rc
        return r.left, r.top, r.right, r.bottom, d.uEdge
    except Exception:
        return None


_u32 = ctypes.windll.user32
_u32.GetAncestor.restype = wt.HWND
_u32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
_u32.GetWindow.restype = wt.HWND
_u32.GetWindow.argtypes = [wt.HWND, wt.UINT]
_u32.FindWindowW.restype = wt.HWND
_u32.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]


def single_instance():
    """True if no other copy is running (holds a named mutex for life)."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = wt.HANDLE
    single_instance.handle = k32.CreateMutexW(None, False, "Local\\ClaudeUsageWidget")
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def covered_by_taskbar(widget):
    """True when the taskbar sits above this window in the stacking order.
    On Windows 11 the taskbar comes forward whenever it is clicked, and
    SetWindowPos(HWND_TOPMOST) from a background app no longer lifts a window
    back over it."""
    try:
        tray = _u32.FindWindowW("Shell_TrayWnd", None)
        if not tray:
            return False
        h = _u32.GetAncestor(widget.winfo_id(), 2)  # GA_ROOT
        for _ in range(500):                         # walk up towards the top
            h = _u32.GetWindow(h, 3)                 # GW_HWNDPREV
            if not h:
                return False
            if h == tray:
                return True
    except Exception:
        pass
    return False


def lift_over_taskbar(widget):
    """Re-show the window: a freshly shown topmost window goes on top of
    everything, taskbar included, without taking keyboard focus."""
    if covered_by_taskbar(widget):
        widget.withdraw()
        widget.update_idletasks()
        widget.deiconify()
        widget.attributes("-topmost", True)


# ---------------------------------------------------------------- UI
class Widget:
    BOX_W = 230

    def __init__(self):
        self.settings = load_settings()
        self.mode = self.settings.get("mode", "strip")
        self.root = root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        self.canvas = tk.Canvas(root, highlightthickness=0, bd=0)
        self.canvas.pack()
        self.rows, self.status, self.updated = [], "Loading…", None
        self._last_try = 0
        self.moved = False
        self.tip = None

        self.menu = tk.Menu(root, tearoff=0)
        self.canvas.bind("<Button-3>", self._menu)
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<Double-Button-1>", lambda e: self.snap())
        self.canvas.bind("<Enter>", lambda e: self._show_tip())
        self.canvas.bind("<Leave>", lambda e: self._hide_tip())

        self.apply_mode()
        self.fetch()
        self._tick()
        self._keep_on_top()

    # ---- menu / mode
    def _menu(self, e):
        m = self.menu
        m.delete(0, "end")
        m.add_command(label="Refresh", command=self.fetch)
        if self.mode == "strip":
            m.add_command(label="Show as box (top-left)", command=lambda: self.set_mode("box"))
            m.add_command(label="Centre on taskbar", command=self.snap)
        else:
            m.add_command(label="Show on taskbar", command=lambda: self.set_mode("strip"))
            m.add_command(label="Back to top-left", command=self.snap)
        m.add_separator()
        m.add_command(label="Quit", command=self.root.destroy)
        self._hide_tip()
        m.tk_popup(e.x_root, e.y_root)

    def set_mode(self, mode):
        self.mode = mode
        self.settings["mode"] = mode
        save_settings(self.settings)
        self.apply_mode()

    def apply_mode(self):
        self._hide_tip()
        self.root.attributes("-alpha", 1.0 if self.mode == "strip" else 0.92)
        self.moved = False
        self.draw()
        self.place()

    # ---- placement
    def place(self):
        self.root.update_idletasks()
        w = int(self.canvas.cget("width"))
        h = int(self.canvas.cget("height"))
        if self.mode == "box":
            if not self.moved:
                self.root.geometry(f"+{px(8)}+{px(8)}")
            return
        tb = taskbar_rect()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        if tb and tb[4] in (1, 3):  # taskbar along the top or bottom
            left, top, right, bottom = tb[:4]
            y = top + (bottom - top - h) // 2
        else:                       # side taskbar / none: sit at screen bottom
            left, right = 0, sw
            y = sh - h - px(4)
        x = self.settings.get("strip_x")
        if x is None:
            x = left + (right - left - w) // 2
        x = max(left, min(int(x), right - w))
        self.root.geometry(f"+{x}+{y}")

    def snap(self):
        if self.mode == "strip":
            self.settings.pop("strip_x", None)
            save_settings(self.settings)
        self.moved = False
        self.place()

    def _press(self, e):
        self._hide_tip()
        self._dx, self._dy = e.x, e.y

    def _drag(self, e):
        if self.mode == "strip":   # slide along the taskbar only
            x = e.x_root - self._dx
            self.settings["strip_x"] = x
            self.place()
        else:
            self.moved = True
            self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _release(self, e):
        if self.mode == "strip":
            save_settings(self.settings)

    # ---- data
    def fetch(self):
        self._last_try = time.time()
        threading.Thread(target=self._fetch, daemon=True).start()

    def _fetch(self):
        try:
            data = get_usage()
            rows = limits_rows(data)
            if not rows:  # older reply shape
                for k, v in data.items():
                    if isinstance(v, dict) and v.get("utilization") is not None:
                        rows.append((label_for(k), float(v["utilization"]), v.get("resets_at")))
            order = {"5-hour": 0, "Weekly": 1}
            rows.sort(key=lambda r: order.get(r[0], 2))
            self.rows, self.status, self.updated = rows, None, time.time()
        except FileNotFoundError:
            self.status = "No CLI sign-in: run claude, /login"
        except urllib.error.HTTPError as e:
            self.status = f"Usage read failed: HTTP {e.code}"
        except Exception as e:  # network down etc.
            self.status = f"Usage read failed: {type(e).__name__}"
        self.root.after(0, self._redraw)

    def _redraw(self):
        self.draw()
        self.place()
        if self.tip:
            self._show_tip()

    def _tick(self):
        self._redraw()
        if time.time() - self._last_try >= POLL_S:
            self.fetch()
        self.root.after(15000, self._tick)

    def _keep_on_top(self):
        if self.mode == "strip" and not self.tip:
            lift_over_taskbar(self.root)
        self.root.after(1000, self._keep_on_top)

    # ---- drawing
    def draw(self):
        (self._draw_strip if self.mode == "strip" else self._draw_box)()

    def _draw_box(self):
        c, W = self.canvas, px(self.BOX_W)
        c.delete("all")
        c.config(bg=BG, width=W)
        self.root.configure(bg=BG)
        pad = px(10)
        y = px(8)
        c.create_text(pad, y, anchor="nw", text="Claude usage", fill=FG,
                      font=("Segoe UI Semibold", 9))
        if self.updated:
            c.create_text(W - pad, y + px(1), anchor="ne", fill=DIM,
                          font=("Segoe UI", 8), text=self._age())
        y += px(22)
        for name, pct, reset in self.rows:
            c.create_text(pad, y, anchor="nw", text=name, fill=FG, font=("Segoe UI", 9))
            c.create_text(W - pad, y, anchor="ne", fill=FG,
                          font=("Segoe UI Semibold", 9), text=f"{pct:.0f}%")
            left = fmt_left(reset)
            if left:
                c.create_text(W - px(48), y + px(1), anchor="ne", fill=DIM,
                              font=("Segoe UI", 8), text=f"resets {left}")
            y += px(18)
            self._bar(pad, y, W - pad, px(5), pct)
            y += px(13)
        if self.status:
            c.create_text(pad, y, anchor="nw", text=self.status, fill=WARN,
                          font=("Segoe UI", 8), width=W - 2 * pad)
            y += px(18)
        c.config(height=y + px(4))

    def _draw_strip(self):
        c = self.canvas
        c.delete("all")
        c.config(bg=STRIP_BG)
        self.root.configure(bg=STRIP_BG)
        tb = taskbar_rect()
        tb_h = (tb[3] - tb[1]) if tb and tb[4] in (1, 3) else px(48)
        H = max(px(30), tb_h - px(12))
        pad, col_w, gap = px(10), px(78), px(12)
        mid = H // 2
        if not self.rows:
            msg = self.status or "Loading…"
            tid = c.create_text(pad, mid, anchor="w", text=msg, fill=WARN,
                                font=("Segoe UI", 9))
            x1 = c.bbox(tid)[2]
            c.config(width=x1 + pad, height=H)
            return
        x = pad
        for name, pct, reset in self.rows:
            # 5h and Week columns are wider to hold their reset countdowns;
            # the per-model columns are narrower (Fable resets with Week);
            # a countdown that would touch its percentage is left off
            col_w = {"5-hour": px(90), "Weekly": px(90)}.get(name, px(58))
            ty = mid - px(4)
            lid = c.create_text(x, ty, anchor="sw", text=short_label(name), fill=DIM,
                                font=("Segoe UI", 9))
            pid = c.create_text(x + col_w, ty, anchor="se", text=f"{pct:.0f}%", fill=FG,
                                font=("Segoe UI Semibold", 10))
            if name in ("5-hour", "Weekly"):  # reset countdown, in the same column
                left = fmt_left(reset).replace(" ", "")
                if left:
                    rid = c.create_text(c.bbox(lid)[2] + px(5), ty, anchor="sw",
                                        text=left, fill="#b5b5bd",
                                        font=("Segoe UI", 9))
                    if c.bbox(rid)[2] > c.bbox(pid)[0] - px(3):  # e.g. at 100%
                        c.delete(rid)  # hover still shows it
            self._bar(x, mid + px(2), x + col_w, px(4), pct)
            x += col_w + gap
        x -= gap
        if self.status:  # last read failed: keep old numbers, flag it
            c.create_text(x + px(6), mid, anchor="w", text="!", fill=WARN,
                          font=("Segoe UI Semibold", 11))
            x += px(14)
        c.config(width=x + pad, height=H)

    def _bar(self, x0, y, x1, h, pct):
        c = self.canvas
        c.create_rectangle(x0, y, x1, y + h, fill=TRACK, width=0)
        fill = (x1 - x0) * max(0.0, min(pct, 100.0)) / 100
        if fill > 0:
            c.create_rectangle(x0, y, x0 + fill, y + h, fill=bar_colour(pct), width=0)

    def _age(self):
        if not self.updated:
            return ""
        age = int((time.time() - self.updated) // 60)
        return "updated just now" if age < 1 else f"updated {age} min ago"

    # ---- hover details (strip mode)
    def _show_tip(self):
        if self.mode != "strip":
            return
        lines = [f"{n}: {p:.0f}%" + (f"  ·  resets in {fmt_left(r)}" if fmt_left(r) else "")
                 for n, p, r in self.rows]
        if self.status:
            lines.append(self.status)
        if self.updated:
            lines.append(self._age())
        text = "\n".join(lines) or "Loading…"
        if not self.tip:
            self.tip = tk.Toplevel(self.root)
            self.tip.overrideredirect(True)
            self.tip.attributes("-topmost", True)
            self._tip_label = tk.Label(self.tip, bg=BG, fg=FG, justify="left",
                                       font=("Segoe UI", 9), padx=px(10), pady=px(6))
            self._tip_label.pack()
        self._tip_label.config(text=text)
        self.tip.update_idletasks()
        tw, th = self.tip.winfo_reqwidth(), self.tip.winfo_reqheight()
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        tb = taskbar_rect()
        y = ry + self.root.winfo_height() + px(6) if tb and tb[4] == 1 else ry - th - px(10)
        self.tip.geometry(f"+{rx}+{y}")
        self.tip.lift()

    def _hide_tip(self):
        if self.tip:
            self.tip.destroy()
            self.tip = None

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    if single_instance():   # a second launch quietly does nothing
        Widget().run()
