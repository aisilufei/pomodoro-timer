#!/usr/bin/env python3
"""
Pomodoro Timer - 桌面番茄钟
纯 Python + tkinter 实现，零外部依赖
"""

import tkinter as tk
from tkinter import ttk, messagebox
import math
import time
import json
import os
import sys
import threading
import winsound
from datetime import datetime, date

# ── Constants ──
RING_RADIUS = 105
RING_WIDTH = 8
RING_CIRCUMFERENCE = 2 * math.pi * RING_RADIUS

# Color scheme — warm cream + terracotta rose
BG = "#f6f0ec"              # warm cream background
CARD_BG = "#ffffff"          # white cards
TEXT = "#4a3330"             # dark warm brown
TEXT_SEC = "#b8a09b"         # muted rose
ACCENT_WORK = "#a46d67"      # terracotta rose (focus)
ACCENT_SHORT = "#8aaa94"     # sage green (short break)
ACCENT_LONG = "#8a9aaa"      # dusty blue (long break)
RING_BG = "#e8e0db"          # ring track
BTN_BG = "#ede7e3"           # button background
BTN_HOVER = "#e2d9d4"        # button hover
BORDER = "#e0d8d3"           # border

DEFAULT_SETTINGS = {
    "work_duration": 25,
    "short_break_duration": 5,
    "long_break_duration": 15,
    "long_break_interval": 4,
}

DATA_DIR = os.path.join(os.path.expanduser("~"), ".pomodoro")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
STATS_FILE = os.path.join(DATA_DIR, "stats.json")


def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path, data):
    ensure_data_dir()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# ── Circular Progress Canvas ──
class CircularProgress(tk.Canvas):
    """Custom circular progress ring widget."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, width=240, height=240,
                         bg=BG, highlightthickness=0, **kwargs)
        self.progress = 1.0        # 0.0 ~ 1.0
        self.accent_color = ACCENT_WORK
        self._draw()

    def _draw(self):
        self.delete("all")
        cx, cy, r = 120, 120, RING_RADIUS

        # Background ring
        self.create_arc(
            cx - r, cy - r, cx + r, cy + r,
            outline=RING_BG, width=RING_WIDTH, style="arc",
            start=90, extent=359.99
        )

        # Progress arc
        if self.progress > 0.001:
            extent = -359.99 * self.progress
            self.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                outline=self.accent_color, width=RING_WIDTH, style="arc",
                start=90, extent=extent
            )

    def set_progress(self, value, color=None):
        self.progress = max(0.0, min(1.0, value))
        if color:
            self.accent_color = color
        self._draw()

    def set_color(self, color):
        self.accent_color = color
        self._draw()


# ── Custom Rounded Button (Canvas-based) ──
class RoundedButton(tk.Canvas):
    """A clickable rounded button drawn on canvas."""

    def __init__(self, parent, text, command=None, width=100, height=38,
                 bg=BTN_BG, fg=TEXT, hover_bg=BTN_HOVER, font=None,
                 accent=False, **kwargs):
        super().__init__(parent, width=width, height=height,
                         bg=BG, highlightthickness=0, **kwargs)
        self.btn_text = text
        self.command = command
        self.btn_w = width
        self.btn_h = height
        self.btn_bg = bg
        self.btn_fg = fg
        self.hover_bg = hover_bg
        self.accent = accent
        self.is_hover = False
        self._font = font or ("Microsoft YaHei UI", 10)

        self._draw()
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _draw(self):
        self.delete("all")
        r = min(self.btn_w, self.btn_h) // 2 - 1
        bg = self.hover_bg if self.is_hover else self.btn_bg

        # Shadow for accent buttons
        if self.accent:
            self._draw_rounded_rect(2, 2, self.btn_w - 2, self.btn_h + 2,
                                    r + 2, "#d4c4be")

        self._draw_rounded_rect(1, 1, self.btn_w - 1, self.btn_h - 1, r, bg)
        self.create_text(
            self.btn_w / 2, self.btn_h / 2,
            text=self.btn_text, fill=self.btn_fg,
            font=self._font
        )

    def _draw_rounded_rect(self, x1, y1, x2, y2, r, color):
        self.create_oval(x1, y1, x1 + 2 * r, y1 + 2 * r, fill=color, outline="")
        self.create_oval(x2 - 2 * r, y1, x2, y1 + 2 * r, fill=color, outline="")
        self.create_oval(x1, y2 - 2 * r, x1 + 2 * r, y2, fill=color, outline="")
        self.create_oval(x2 - 2 * r, y2 - 2 * r, x2, y2, fill=color, outline="")
        self.create_rectangle(x1 + r, y1, x2 - r, y2, fill=color, outline="")
        self.create_rectangle(x1, y1 + r, x2, y2 - r, fill=color, outline="")

    def _on_enter(self, e):
        self.is_hover = True
        self._draw()

    def _on_leave(self, e):
        self.is_hover = False
        self._draw()

    def _on_click(self, e):
        if self.command:
            self.command()

    def update_text(self, text):
        self.btn_text = text
        self._draw()


# ── Settings Dialog ──
class SettingsDialog(tk.Toplevel):
    def __init__(self, parent, settings, on_save):
        super().__init__(parent)
        self.settings = settings.copy()
        self.on_save = on_save

        self.title("设置")
        self.geometry("340x320")
        self.resizable(False, False)
        self.configure(bg=CARD_BG)
        self.transient(parent)
        self.grab_set()

        # Center on parent
        self.update_idletasks()
        px, py = parent.winfo_x(), parent.winfo_y()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        w, h = 340, 320
        x = px + (pw - w) // 2
        y = py + (ph - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

        self._build_ui()

    def _build_ui(self):
        # Title
        title_lbl = tk.Label(self, text="⚙ 设置", font=("Microsoft YaHei UI", 14, "bold"),
                             fg=TEXT, bg=CARD_BG)
        title_lbl.pack(pady=(16, 12))

        # Form fields
        self.fields = {}
        labels = [
            ("专注时长（分钟）", "work_duration", 1, 120),
            ("短休息时长（分钟）", "short_break_duration", 1, 60),
            ("长休息时长（分钟）", "long_break_duration", 1, 60),
            ("长休息间隔（几个番茄后）", "long_break_interval", 1, 10),
        ]

        form_frame = tk.Frame(self, bg=CARD_BG)
        form_frame.pack(fill="x", padx=20, pady=6)

        for label_text, key, min_v, max_v in labels:
            row = tk.Frame(form_frame, bg=CARD_BG)
            row.pack(fill="x", pady=4)

            lbl = tk.Label(row, text=label_text, font=("Microsoft YaHei UI", 9),
                           fg=TEXT_SEC, bg=CARD_BG, anchor="w")
            lbl.pack(side="left")

            var = tk.StringVar(value=str(self.settings[key]))
            self.fields[key] = var

            spin = tk.Spinbox(row, from_=min_v, to=max_v, textvariable=var,
                              width=6, font=("Microsoft YaHei UI", 10),
                              bg=BTN_BG, fg=TEXT, buttonbackground=BTN_BG,
                              relief="flat", justify="center",
                              readonlybackground=BTN_BG)
            spin.pack(side="right")

        # Buttons
        btn_frame = tk.Frame(self, bg=CARD_BG)
        btn_frame.pack(pady=16)

        cancel = RoundedButton(btn_frame, "取消", command=self.destroy,
                               width=120, height=36, fg=TEXT_SEC)
        cancel.pack(side="left", padx=6)

        save = RoundedButton(btn_frame, "保存", command=self._save,
                             width=120, height=36, accent=True,
                             bg=ACCENT_WORK, hover_bg="#97605b", fg="#fff")
        save.pack(side="left", padx=6)

    def _save(self):
        for key, var in self.fields.items():
            try:
                self.settings[key] = int(var.get())
            except ValueError:
                pass
        self.on_save(self.settings)
        self.destroy()


# ── Main Application ──
class PomodoroApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("🍅 番茄钟")
        self.root.geometry("420x680")
        self.root.resizable(False, False)
        self.root.configure(bg=BG)

        # Window icon (emoji as title - no icon file needed)
        try:
            self.root.iconbitmap(default="")
        except Exception:
            pass

        # Center window
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w, h = 420, 680
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

        # ── Load data ──
        ensure_data_dir()
        self.settings = load_json(SETTINGS_FILE, DEFAULT_SETTINGS)
        # Normalize settings keys (support both camelCase and snake_case)
        if "workDuration" in self.settings:
            self.settings = {
                "work_duration": self.settings.get("workDuration", 25),
                "short_break_duration": self.settings.get("shortBreakDuration", 5),
                "long_break_duration": self.settings.get("longBreakDuration", 15),
                "long_break_interval": self.settings.get("longBreakInterval", 4),
            }
        raw_stats = load_json(STATS_FILE, {})
        self.stats = {
            "today_date": raw_stats.get("today_date") or raw_stats.get("todayDate") or str(date.today()),
            "today_sessions": raw_stats.get("today_sessions") or raw_stats.get("todaySessions") or 0,
            "today_minutes": raw_stats.get("today_minutes") or raw_stats.get("todayMinutes") or 0,
            "streak": raw_stats.get("streak") or 0,
            "last_active_date": raw_stats.get("last_active_date") or raw_stats.get("lastActiveDate") or "",
        }

        # ── Timer state ──
        self.mode = "work"  # work | short_break | long_break
        self.running = False
        self.time_left = self.settings["work_duration"] * 60
        self.total_time = self.time_left
        self.session_in_cycle = 0
        self.current_task = ""
        self.timer_id = None

        # ── Build UI ──
        self._build_ui()
        self._update_streak()
        self._update_all()

        # ── Bind close event ──
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # ── Keyboard shortcuts ──
        self.root.bind("<space>", lambda e: self.toggle_timer())
        self.root.bind("1", lambda e: self.set_mode("work"))
        self.root.bind("2", lambda e: self.set_mode("short_break"))
        self.root.bind("3", lambda e: self.set_mode("long_break"))
        self.root.bind("r", lambda e: self.reset_timer())
        self.root.bind("s", lambda e: self.skip_session())
        self.root.bind("<Escape>", lambda e: self._on_close())

    # ── UI Construction ──
    def _build_ui(self):
        main = tk.Frame(self.root, bg=BG)
        main.pack(fill="both", expand=True, padx=20, pady=14)

        # ── Header ──
        header = tk.Frame(main, bg=BG)
        header.pack(pady=(6, 12))

        title = tk.Label(header, text="🍅 番茄钟",
                         font=("Microsoft YaHei UI", 20, "bold"),
                         fg=ACCENT_WORK, bg=BG)
        title.pack()

        subtitle = tk.Label(header, text="专注当下，高效工作",
                            font=("Microsoft YaHei UI", 9),
                            fg=TEXT_SEC, bg=BG)
        subtitle.pack()

        # ── Mode Tabs ──
        tab_frame = tk.Frame(main, bg=CARD_BG)
        tab_frame.pack(fill="x", pady=(0, 14))
        # Round the tab frame using a border
        tab_inner = tk.Frame(tab_frame, bg=CARD_BG)
        tab_inner.pack(fill="x", padx=2, pady=4)

        self.mode_tabs = {}
        modes = [
            ("work", "🍅 专注"),
            ("short_break", "☕ 短休息"),
            ("long_break", "🌿 长休息"),
        ]
        for key, label in modes:
            btn = tk.Label(
                tab_inner, text=label,
                font=("Microsoft YaHei UI", 10),
                fg=TEXT_SEC, bg=CARD_BG,
                padx=12, pady=8,
                cursor="hand2"
            )
            btn.pack(side="left", expand=True, fill="x")
            btn.bind("<Button-1>", lambda e, k=key: self.set_mode(k))
            self.mode_tabs[key] = btn

        # ── Timer Ring ──
        ring_frame = tk.Frame(main, bg=BG)
        ring_frame.pack(pady=(0, 10))

        self.circle = CircularProgress(ring_frame)
        self.circle.pack()

        # Time display overlay (place on top of the canvas)
        # We use place geometry on a frame that overlays the canvas
        time_overlay = tk.Frame(ring_frame, bg=BG)
        time_overlay.place(relx=0.5, rely=0.5, anchor="center",
                           width=160, height=60)

        self.time_label = tk.Label(
            time_overlay,
            text="25:00",
            font=("Consolas", 36, "bold"),
            fg=TEXT, bg=BG
        )
        self.time_label.pack()

        self.status_label = tk.Label(
            time_overlay,
            text="准备开始",
            font=("Microsoft YaHei UI", 9),
            fg=TEXT_SEC, bg=BG
        )
        self.status_label.pack()

        # ── Controls ──
        ctrl_frame = tk.Frame(main, bg=BG)
        ctrl_frame.pack(pady=(4, 12))

        self.btn_reset = RoundedButton(ctrl_frame, "↺", command=self.reset_timer,
                                       width=44, height=44, font=("", 14), fg=TEXT_SEC)
        self.btn_reset.pack(side="left", padx=10)

        self.btn_play = RoundedButton(ctrl_frame, "▶", command=self.toggle_timer,
                                      width=62, height=62, font=("", 18),
                                      accent=True, bg=ACCENT_WORK,
                                      hover_bg="#97605b", fg="#fff")
        self.btn_play.pack(side="left", padx=10)

        self.btn_skip = RoundedButton(ctrl_frame, "⏭", command=self.skip_session,
                                      width=44, height=44, font=("", 14), fg=TEXT_SEC)
        self.btn_skip.pack(side="left", padx=10)

        # ── Session Dots ──
        self.dots_frame = tk.Frame(main, bg=BG)
        self.dots_frame.pack(pady=(0, 14))
        self._rebuild_dots()

        # ── Task Section ──
        task_card = tk.Frame(main, bg=CARD_BG)
        task_card.pack(fill="x", pady=(0, 10))

        task_header = tk.Label(task_card, text="📌 当前任务",
                               font=("Microsoft YaHei UI", 9, "bold"),
                               fg=TEXT_SEC, bg=CARD_BG, anchor="w")
        task_header.pack(fill="x", padx=14, pady=(10, 6))

        input_row = tk.Frame(task_card, bg=CARD_BG)
        input_row.pack(fill="x", padx=14, pady=(0, 10))

        self.task_var = tk.StringVar()
        self.task_entry = tk.Entry(
            input_row, textvariable=self.task_var,
            font=("Microsoft YaHei UI", 10),
            bg=BTN_BG, fg=TEXT, insertbackground=TEXT,
            relief="flat",
        )
        self.task_entry.pack(side="left", fill="x", expand=True,
                             ipady=6, padx=(0, 8))
        self.task_entry.bind("<Return>", lambda e: self._add_task())

        self.btn_add = RoundedButton(input_row, "添加", command=self._add_task,
                                     width=60, height=32, font=("Microsoft YaHei UI", 9),
                                     accent=True, bg=ACCENT_WORK, hover_bg="#97605b",
                                     fg="#fff")
        self.btn_add.pack(side="right")

        self.task_display = tk.Frame(task_card, bg=CARD_BG)

        self.task_name_label = tk.Label(self.task_display, text="",
                                        font=("Microsoft YaHei UI", 10),
                                        fg=TEXT, bg=CARD_BG, anchor="w")

        self.btn_done = RoundedButton(self.task_display, "✓ 完成",
                                      command=self._complete_task,
                                      width=70, height=28,
                                      font=("Microsoft YaHei UI", 8),
                                      accent=True, bg=ACCENT_SHORT,
                                      hover_bg="#7a9a84", fg="#fff")

        # ── Stats ──
        stats_card = tk.Frame(main, bg=CARD_BG)
        stats_card.pack(fill="x")

        stats_label = tk.Label(stats_card, text="📊 今日统计",
                               font=("Microsoft YaHei UI", 9, "bold"),
                               fg=TEXT_SEC, bg=CARD_BG, anchor="w")
        stats_label.pack(fill="x", padx=14, pady=(10, 8))

        stats_row = tk.Frame(stats_card, bg=CARD_BG)
        stats_row.pack(fill="x", padx=14, pady=(0, 12))

        self.stat_labels = {}
        items = [
            ("sessions", "今日番茄", "0"),
            ("minutes", "专注分钟", "0"),
            ("streak", "连续天数", "0"),
        ]
        for key, desc, default in items:
            col = tk.Frame(stats_row, bg=CARD_BG)
            col.pack(side="left", expand=True)

            val = tk.Label(col, text=default,
                           font=("Consolas", 16, "bold"),
                           fg=TEXT, bg=CARD_BG)
            val.pack()

            lbl = tk.Label(col, text=desc,
                           font=("Microsoft YaHei UI", 8),
                           fg=TEXT_SEC, bg=CARD_BG)
            lbl.pack()

            self.stat_labels[key] = val

        # ── Settings button (bottom right) ──
        set_btn = RoundedButton(main, "⚙ 设置", command=self._open_settings,
                                width=80, height=32, font=("Microsoft YaHei UI", 9))
        set_btn.pack(pady=(10, 0))

    def _rebuild_dots(self):
        for w in self.dots_frame.winfo_children():
            w.destroy()
        total = self.settings["long_break_interval"]
        self.dot_labels = []
        for i in range(total):
            dot = tk.Label(self.dots_frame, text="●",
                           font=("", 12),
                           fg=RING_BG, bg=BG)
            dot.pack(side="left", padx=4)
            self.dot_labels.append(dot)

    # ── State management ──
    def get_duration(self):
        key = {
            "work": "work_duration",
            "short_break": "short_break_duration",
            "long_break": "long_break_duration",
        }[self.mode]
        return self.settings[key]

    def get_accent_color(self):
        return {
            "work": ACCENT_WORK,
            "short_break": ACCENT_SHORT,
            "long_break": ACCENT_LONG,
        }[self.mode]

    def _update_streak(self):
        today_str = str(date.today())

        if self.stats["today_date"] != today_str:
            self.stats["today_date"] = today_str
            self.stats["today_sessions"] = 0
            self.stats["today_minutes"] = 0

        last = self.stats.get("last_active_date", "")
        if last and last != today_str:
            last_d = datetime.strptime(last, "%Y-%m-%d")
            today_d = datetime.strptime(today_str, "%Y-%m-%d")
            diff = (today_d - last_d).days
            if diff == 1:
                self.stats["streak"] += 1
            elif diff > 1:
                self.stats["streak"] = 0
        elif not last:
            self.stats["streak"] = 1

        self.stats["last_active_date"] = today_str
        save_json(STATS_FILE, self.stats)

    def _update_all(self):
        self._update_display()
        self._update_ring()
        self._update_status()
        self._update_play_btn()
        self._update_mode_tabs()
        self._update_dots()
        self._update_stats()

    def _update_display(self):
        m, s = divmod(self.time_left, 60)
        self.time_label.config(text=f"{m:02d}:{s:02d}")

    def _update_ring(self):
        progress = self.time_left / self.total_time if self.total_time > 0 else 0
        color = self.get_accent_color()
        self.circle.set_progress(progress, color)

    def _update_status(self):
        if not self.running and self.time_left == self.total_time:
            self.status_label.config(text="准备开始")
        elif self.running:
            m = {"work": "专注中...", "short_break": "休息中...",
                 "long_break": "舒展一下..."}
            self.status_label.config(text=m.get(self.mode, ""))
        else:
            self.status_label.config(text="已暂停")

    def _update_play_btn(self):
        icon = "⏸" if self.running else "▶"
        self.btn_play.update_text(icon)
        if not self.running:
            self.btn_play.configure(bg=BTN_BG)
            self.btn_play.btn_bg = BTN_BG
        else:
            color = self.get_accent_color()
            self.btn_play.configure(bg=color)
            self.btn_play.btn_bg = color
        self.btn_play._draw()

    def _update_mode_tabs(self):
        for key, lbl in self.mode_tabs.items():
            if key == self.mode:
                color = self.get_accent_color()
                lbl.config(fg=color, font=("Microsoft YaHei UI", 10, "bold"))
            else:
                lbl.config(fg=TEXT_SEC, font=("Microsoft YaHei UI", 10))

    def _update_dots(self):
        for i, lbl in enumerate(self.dot_labels):
            if i < self.session_in_cycle:
                lbl.config(fg=ACCENT_WORK)
            elif i == self.session_in_cycle and self.mode == "work":
                lbl.config(fg=TEXT)
            else:
                lbl.config(fg=RING_BG)

    def _update_stats(self):
        self.stat_labels["sessions"].config(text=str(self.stats["today_sessions"]))
        self.stat_labels["minutes"].config(text=str(self.stats["today_minutes"]))
        self.stat_labels["streak"].config(text=str(self.stats["streak"]))

    # ── Timer logic ──
    def toggle_timer(self):
        if self.running:
            self._pause()
        else:
            self._start()

    def _start(self):
        if self.time_left <= 0:
            self._reset_values()
        self.running = True
        self._tick()
        self._update_all()
        self.task_entry.config(state="disabled")

    def _pause(self):
        self.running = False
        if self.timer_id:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None
        self._update_all()
        self.task_entry.config(state="normal")

    def _tick(self):
        if not self.running:
            return

        if self.time_left > 0:
            self.time_left -= 1
            self._update_display()

            # Update ring every 2 seconds to reduce CPU usage
            if self.time_left % 2 == 0:
                self._update_ring()

        if self.time_left <= 0:
            self._finish_session()
            return

        self.timer_id = self.root.after(1000, self._tick)

    def _reset_values(self):
        self.time_left = self.get_duration() * 60
        self.total_time = self.time_left

    def reset_timer(self):
        self._pause()
        self._reset_values()
        self._update_all()

    def set_mode(self, mode):
        self._pause()
        self.mode = mode
        self._reset_values()
        self._rebuild_dots()
        self._update_all()

    def skip_session(self):
        """Skip to the next session."""
        self._pause()
        self._finish_session()

    def _finish_session(self):
        self._pause()

        if self.mode == "work":
            self.session_in_cycle += 1
            self.stats["today_sessions"] += 1
            self.stats["today_minutes"] += self.settings["work_duration"]
            self._update_streak()
            save_json(STATS_FILE, self.stats)

        # Play sound
        self._play_sound()

        # Find next mode and show message
        if self.mode == "work":
            if self.session_in_cycle >= self.settings["long_break_interval"]:
                next_mode = "long_break"
                self.session_in_cycle = 0
                msg = f"🎉 完成了 {self.settings['long_break_interval']} 个番茄！\n享受长休息吧～"
            else:
                next_mode = "short_break"
                msg = "✅ 一个番茄完成！\n休息一下，马上回来～"
        else:
            next_mode = "work"
            msg = "⏰ 休息结束！\n准备好开始下一个番茄了吗？"

        # Show notification
        self._show_notification(msg)

        self.mode = next_mode
        self._reset_values()
        self._update_all()

    # ── Sound ──
    def _play_sound(self):
        """Play a pleasant chime using winsound."""
        def _play():
            try:
                # 3-note ascending chime
                winsound.Beep(523, 150)   # C5
                winsound.Beep(659, 150)   # E5
                winsound.Beep(784, 300)   # G5
            except Exception:
                pass

        threading.Thread(target=_play, daemon=True).start()

    # ── Notification ──
    def _show_notification(self, msg):
        """Flash window and show a top-level popup."""
        # Flash the window
        try:
            self.root.attributes("-topmost", True)
            self.root.update()
            self.root.after(300, lambda: self.root.attributes("-topmost", False))
        except Exception:
            pass

        # Popup notification at bottom-right
        popup = tk.Toplevel(self.root)
        popup.overrideredirect(True)
        popup.configure(bg=CARD_BG)
        popup.attributes("-topmost", True)

        # Border effect
        border = tk.Frame(popup, bg=BORDER)
        border.pack(fill="both", expand=True, padx=1, pady=1)

        inner = tk.Frame(border, bg=CARD_BG)
        inner.pack(fill="both", expand=True, padx=14, pady=12)

        tk.Label(inner, text=msg.split("\n")[0] if "\n" in msg else msg,
                 font=("Microsoft YaHei UI", 12, "bold"),
                 fg=TEXT, bg=CARD_BG, justify="center").pack()

        if "\n" in msg:
            tk.Label(inner, text=msg.split("\n")[1],
                     font=("Microsoft YaHei UI", 9),
                     fg=TEXT_SEC, bg=CARD_BG).pack()

        # Position at bottom-right
        popup.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        pw = popup.winfo_width()
        ph = popup.winfo_height()
        popup.geometry(f"+{sw - pw - 30}+{sh - ph - 50}")

        # Auto-close after 4 seconds
        popup.after(4000, popup.destroy)

    # ── Task ──
    def _add_task(self):
        task = self.task_var.get().strip()
        if not task:
            return

        self.current_task = task
        self.task_display.pack(fill="x", padx=14, pady=(0, 10))
        self.task_name_label.pack(side="left", fill="x", expand=True)
        self.task_name_label.config(text=f"📌 {task}")
        self.btn_done.pack(side="right")
        self.task_var.set("")

    def _complete_task(self):
        self.current_task = ""
        self.task_display.pack_forget()
        self.task_name_label.pack_forget()
        self.btn_done.pack_forget()
        self.task_name_label.config(text="")

    # ── Settings ──
    def _open_settings(self):
        SettingsDialog(self.root, self.settings, self._on_settings_save)

    def _on_settings_save(self, new_settings):
        self.settings = new_settings
        save_json(SETTINGS_FILE, self.settings)
        self._rebuild_dots()

        # Reset timer if idle
        if not self.running:
            self._reset_values()
            self._update_all()

    # ── Close ──
    def _on_close(self):
        save_json(STATS_FILE, self.stats)
        self.root.destroy()

    # ── Run ──
    def run(self):
        self.root.mainloop()


# ── Entry Point ──
def main():
    app = PomodoroApp()
    app.run()


if __name__ == "__main__":
    main()
