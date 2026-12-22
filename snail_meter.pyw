# -*- coding: utf-8 -*-
"""
Snail Meter: a tiny desktop widget that shows how much of your Codex / ChatGPT usage is left.

Default mode (local): reads the usage numbers Codex writes on this computer after each turn, in
~/.codex/sessions/**/*.jsonl. Nothing leaves your machine. It only knows about Codex turns made here.

Live mode (optional, off until you turn it on from the right-click menu): asks ChatGPT once a minute, using the
login Codex keeps in ~/.codex/auth.json. The token is sent only to chatgpt.com, and never shown, logged or saved.
The address it asks is NOT a documented API: it may change, stop working, or not be welcome. Your call.

Drag to move. Each click goes to the next size: numbers only, snail, full card. Right-click for the menu.
It opens in the size you left it.   Option:  --print  print the numbers and exit (no window)

Want another animal? Change draw_critter() below. Colors are right under the imports.
"""
import glob
import json
import os
import sys
import threading
import tkinter as tk
import urllib.request
from datetime import datetime
from tkinter import messagebox

# ---- Look ------------------------------------------------------------------------------------------------------
BG, INK, SOFT, TRACK, EDGE = "#f6f0fb", "#3b2a4d", "#8a7a99", "#e4d8f0", "#cbb8de"
LEVELS = [(50, "#7fb77e"), (80, "#e0a84f"), (float("inf"), "#d0605e")]  # % used: green, amber, red
FONT = "Segoe UI"
SIZES = {"numbers": (58, 38), "snail": (122, 54), "card": (250, 150)}  # a click goes to the next one


def draw_critter(c, color):
    """Draws the animal in the left half of the snail window (about 60 x 54 px). `color` follows your usage."""
    c.create_oval(8, 30, 52, 44, fill="#c9b6dc", outline="")            # body
    c.create_line(44, 32, 50, 18, fill="#a993c0", width=2)              # antennae
    c.create_line(48, 33, 56, 20, fill="#a993c0", width=2)
    c.create_oval(48, 15, 53, 20, fill="#a993c0", outline="")
    c.create_oval(54, 17, 59, 22, fill="#a993c0", outline="")
    c.create_oval(10, 8, 40, 38, fill=color, outline="#7a6390", width=1)  # shell
    c.create_oval(17, 15, 33, 31, outline="#ffffff", width=2)           # spiral
    c.create_oval(22, 20, 28, 26, outline="#ffffff", width=2)


# ---- Data ------------------------------------------------------------------------------------------------------
CODEX = os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")
SETTINGS = os.path.join(os.path.expanduser("~"), ".snail-meter.json")  # remembers the size and whether live mode is on
USAGE_URL = "https://chatgpt.com/backend-api/wham/usage"
REFRESH_MS = 60_000


def window(used, resets_at, minutes):
    return {"used": float(used or 0), "resets_at": resets_at, "minutes": minutes}


def read_live():
    """([windows], when) from ChatGPT, or None if it can't."""
    try:
        with open(os.path.join(CODEX, "auth.json"), encoding="utf-8") as f:
            tokens = json.load(f)["tokens"]
        req = urllib.request.Request(USAGE_URL, headers={
            "Authorization": "Bearer " + tokens["access_token"],
            "ChatGPT-Account-Id": tokens["account_id"],
            "User-Agent": "snail-meter", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            limits = json.load(r)["rate_limit"]
        found = [limits.get("primary_window"), limits.get("secondary_window")]
        windows = [window(w.get("used_percent"), w.get("reset_at"), (w.get("limit_window_seconds") or 0) / 60)
                   for w in found if w]
        return (windows, datetime.now().astimezone()) if windows else None
    except Exception:  # offline, expired login, changed address: fall back to local
        return None


def find_key(o, key):
    if isinstance(o, dict):
        if isinstance(o.get(key), dict):
            return o[key]
        o = list(o.values())
    if isinstance(o, list):
        for v in o:
            r = find_key(v, key)
            if r:
                return r
    return None


def read_local():
    """([windows], when) from the newest usage note Codex left on this computer, or None."""
    files = glob.glob(os.path.join(CODEX, "sessions", "**", "*.jsonl"), recursive=True)
    for path in sorted(files, key=os.path.getmtime, reverse=True)[:5]:
        try:
            with open(path, "rb") as f:
                f.seek(0, 2)
                f.seek(max(0, f.tell() - 400_000))
                lines = f.read().decode("utf-8", "replace").splitlines()
        except OSError:
            continue
        for line in reversed(lines):
            if '"rate_limits"' not in line:
                continue
            try:
                event = json.loads(line)
            except ValueError:
                continue
            limits = find_key(event, "rate_limits") or {}
            windows = [window(w.get("used_percent"), w.get("resets_at"), w.get("window_minutes") or 0)
                       for w in (limits.get("primary"), limits.get("secondary")) if w]
            if not windows:
                continue
            try:
                when = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00")).astimezone()
            except (KeyError, ValueError, AttributeError):
                when = datetime.fromtimestamp(os.path.getmtime(path)).astimezone()
            return windows, when
    return None


def label(w, position):
    m = w["minutes"]
    if not m:
        return ("5 hours", "Week")[position]
    if m < 1440:
        return f"{m / 60:.0f} hours"
    return "Week" if round(m / 1440) == 7 else f"{m / 1440:.0f} days"


def left_and_reset(w):
    """(% left, text about when it resets). A window whose reset time already passed counts as full."""
    if w["resets_at"]:
        r = datetime.fromtimestamp(w["resets_at"])
        if r <= datetime.now():
            return 100.0, "already reset"
        day = "" if r.date() == datetime.now().date() else f"{r:%a %d} "
        return max(0.0, 100 - w["used"]), f"resets {day}{r:%H:%M}"
    return max(0.0, 100 - w["used"]), ""


def load_settings():
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            saved = json.load(f)
    except (OSError, ValueError):
        saved = {}
    saved = saved if isinstance(saved, dict) else {}
    return {"live": saved.get("live") is True, "size": saved.get("size") if saved.get("size") in list(SIZES) else "snail"}


def save_settings(live, size):
    try:
        with open(SETTINGS, "w", encoding="utf-8") as f:
            json.dump({"live": live, "size": size}, f)
    except OSError:  # it just won't be remembered
        pass


def read(live):
    """(data or None, is_live)"""
    data = read_live() if live else None
    if data:
        return data, True
    try:
        return read_local(), False
    except Exception:
        return None, False


# ---- Window ----------------------------------------------------------------------------------------------------
class Meter:
    def __init__(self):
        saved = load_settings()
        self.size = saved["size"]
        self.data, self.is_live, self.loaded = None, False, False
        self.result, self.busy = None, False
        self.root = tk.Tk()
        self.root.title("Snail Meter")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        w, h = SIZES[self.size]
        self.root.geometry(f"{w}x{h}+{self.root.winfo_screenwidth() - w - 24}+80")
        self.live = tk.BooleanVar(value=saved["live"])
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_checkbutton(label="Live mode", variable=self.live, command=self.toggle_live)
        self.menu.add_command(label="Refresh now", command=self.fetch)
        self.menu.add_separator()
        self.menu.add_command(label="Close", command=self.root.destroy)
        self.c = tk.Canvas(self.root, width=w, height=h, bg=BG, highlightthickness=1, highlightbackground=EDGE)
        self.c.pack()
        # Bound to the canvas only: binding the window too would fire every event twice.
        self.c.bind("<ButtonPress-1>", self.press)
        self.c.bind("<B1-Motion>", self.drag)
        self.c.bind("<ButtonRelease-1>", self.release)
        for button in ("<Button-3>", "<Button-2>"):  # right click is Button-2 on some Macs
            self.c.bind(button, lambda e: self.menu.tk_popup(e.x_root, e.y_root))
        self.draw()
        self.tick()
        self.poll()
        self.root.mainloop()

    def toggle_live(self):
        if self.live.get() and not messagebox.askokcancel("Live mode", (
                "Live mode asks ChatGPT for your usage once a minute, using the login Codex already keeps on this "
                "computer. It also counts what you use outside Codex.\n\n"
                "The token goes only to chatgpt.com, and this widget never shows or saves it. But the address is not a "
                "documented API: it can stop working at any time, and OpenAI may not like it.\n\nTurn it on?")):
            self.live.set(False)
            return
        save_settings(self.live.get(), self.size)
        self.fetch()

    # Reading happens in a thread so the window never freezes; only the main thread touches the window.
    def fetch(self):
        if self.busy:
            return
        self.busy, live = True, self.live.get()

        def work():
            self.result = read(live)
        threading.Thread(target=work, daemon=True).start()

    def tick(self):
        self.fetch()
        self.root.after(REFRESH_MS, self.tick)

    def poll(self):
        if self.result is not None:
            (self.data, self.is_live), self.result = self.result, None
            self.busy, self.loaded = False, True
            self.draw()
        self.root.after(250, self.poll)

    def press(self, e):
        self.dx, self.dy, self.moved = e.x, e.y, False

    def drag(self, e):
        if abs(e.x - self.dx) + abs(e.y - self.dy) > 3:
            self.moved = True
        if self.moved:
            self.root.geometry(f"+{self.root.winfo_x() + e.x - self.dx}+{self.root.winfo_y() + e.y - self.dy}")

    def release(self, e):
        if self.moved:
            return
        names, old_width = list(SIZES), SIZES[self.size][0]
        self.size = names[(names.index(self.size) + 1) % len(names)]
        save_settings(self.live.get(), self.size)
        w, h = SIZES[self.size]
        x = self.root.winfo_x() + old_width - w  # keep the right edge where it was
        self.c.config(width=w, height=h)
        self.root.geometry(f"{w}x{h}+{x}+{self.root.winfo_y()}")
        self.draw()

    def draw(self):
        self.c.delete("all")
        windows = self.data[0] if self.data else []
        (self.draw_card if self.size == "card" else self.draw_small)(windows)

    def draw_small(self, windows):
        left = [left_and_reset(w)[0] for w in windows]
        color = level(left[0]) if left else SOFT
        right, y1, y2, big = 114, 22, 42, 13
        if self.size == "snail":
            draw_critter(self.c, color)
        else:  # numbers only: a thin strip on the left keeps the color
            right, y1, y2, big = 53, 14, 29, 11
            self.c.create_rectangle(1, 1, 5, SIZES["numbers"][1], fill=color, outline="")
        self.c.create_text(right, y1, anchor="e", text=f"{left[0]:.0f}%" if left else "—", fill=INK, font=(FONT, big, "bold"))
        if len(left) > 1:
            name = "wk" if label(windows[1], 1) == "Week" else label(windows[1], 1)
            self.c.create_text(right, y2, anchor="e", text=f"{name} {left[1]:.0f}%", fill=SOFT, font=(FONT, 7))

    def draw_card(self, windows):
        c = self.c
        c.create_text(14, 14, anchor="w", text="Codex usage", fill=INK, font=(FONT, 10, "bold"))
        if not windows:
            text = "No Codex usage found on this computer." if self.loaded else "Looking..."
            c.create_text(14, 70, anchor="w", text=text, fill=SOFT, font=(FONT, 9))
            return
        for i, w in enumerate(windows[:2]):
            y, (left, reset) = 40 + 44 * i, left_and_reset(w)
            c.create_text(14, y, anchor="w", text=label(w, i), fill=INK, font=(FONT, 9, "bold"))
            c.create_text(236, y, anchor="e", text=f"{left:.0f}% left", fill=INK, font=(FONT, 10, "bold"))
            c.create_rectangle(14, y + 10, 236, y + 18, fill=TRACK, outline="")
            c.create_rectangle(14, y + 10, 14 + 222 * (100 - left) / 100, y + 18, fill=level(left), outline="")
            c.create_text(14, y + 28, anchor="w", text=reset, fill=SOFT, font=(FONT, 8))
        c.create_text(14, 138, anchor="w", text=source_text(self.data[1], self.is_live), fill=SOFT, font=(FONT, 7))


def level(left):
    return next(color for top, color in LEVELS if 100 - left < top)


def source_text(when, is_live):
    if is_live:
        return "live, from ChatGPT"
    minutes = int((datetime.now().astimezone() - when).total_seconds() // 60)
    age = "just now" if minutes < 1 else f"{minutes} min ago" if minutes < 120 else f"{minutes // 60} h ago"
    return f"from the last Codex turn here, {age}"


if __name__ == "__main__":
    if "--print" in sys.argv:
        data, is_live = read(load_settings()["live"])
        if not data:
            print("No Codex usage found on this computer.")
        else:
            for i, w in enumerate(data[0]):
                left, reset = left_and_reset(w)
                print(f"{label(w, i)}: {left:.0f}% left, {reset}")
            print(source_text(data[1], is_live))
    else:
        Meter()
