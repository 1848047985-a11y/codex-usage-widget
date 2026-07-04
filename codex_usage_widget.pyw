#!/usr/bin/env python3
"""
Codex 用量桌面小工具(透明背景版)
--------------------
在屏幕角落显示一个常驻小窗口,展示 OpenAI Codex 的:
  - 5小时滚动额度剩余百分比
  - 每周额度剩余百分比
  - 下次重置时间

数据来源:
  读取本地 Codex CLI 的登录凭证文件 ~/.codex/auth.json(里面存有你登录
  ChatGPT 账号后的 access_token 和 account_id),然后用它请求
  ChatGPT 内部的用量接口 /backend-api/wham/usage。

⚠️ 重要说明:
  1. 这个接口是非官方的、未公开文档化的内部接口,OpenAI 随时可能修改或
     下线它,导致脚本失效。如果失效,请重新查看 Codex CLI 的 /status
     命令输出作为备用手段。
  2. 脚本只会读取你自己电脑上已经登录过的 Codex CLI 凭证,不会上传/
     泄露任何信息到第三方,所有请求都是从你的电脑直接发给 chatgpt.com。
  3. 使用前提:你已经在本机安装并登录过 Codex CLI(运行过 `codex login`
     或类似流程),即 ~/.codex/auth.json 文件已存在。
  4. 透明背景效果依赖 Windows 特有的 transparentcolor 属性,仅在
     Windows 上生效,Mac/Linux 会自动退回成不透明深色背景。

依赖安装:
    pip install requests

运行:
    双击 codex_usage_widget.pyw(不会弹出黑色命令行窗口)
"""

import json
import sys
import threading
import tkinter as tk
from datetime import datetime, timezone
from pathlib import Path

import requests

AUTH_PATH = Path.home() / ".codex" / "auth.json"
USAGE_URL = "https://chatgpt.com/backend-api/wham/usage"
REFRESH_SECONDS = 300  # 5分钟刷新一次


def load_credentials():
    if not AUTH_PATH.exists():
        raise FileNotFoundError(
            f"找不到凭证文件: {AUTH_PATH}\n"
            "请先安装并登录 Codex CLI (运行一次 `codex` 并完成登录)"
        )
    data = json.loads(AUTH_PATH.read_text(encoding="utf-8"))
    tokens = data.get("tokens", {})
    access_token = tokens.get("access_token")
    account_id = tokens.get("account_id")
    if not access_token or not account_id:
        raise ValueError("auth.json 里缺少 access_token 或 account_id 字段")
    return access_token, account_id


def epoch_to_local_str(value):
    if value is None:
        return "未知"
    try:
        raw = int(value)
    except (TypeError, ValueError):
        return "未知"
    ts = raw / 1000 if raw > 10**11 else raw
    dt = datetime.fromtimestamp(ts, tz=timezone.utc).astimezone()
    return dt.strftime("%m-%d %H:%M")


def extract_percent_left(window: dict):
    if not isinstance(window, dict):
        return None
    if "percent_left" in window and window["percent_left"] is not None:
        return float(window["percent_left"])
    if "remaining_percent" in window and window["remaining_percent"] is not None:
        return float(window["remaining_percent"])
    if "used_percent" in window and window["used_percent"] is not None:
        try:
            return max(0.0, 100 - float(window["used_percent"]))
        except (TypeError, ValueError):
            return None
    return None


def fetch_usage():
    access_token, account_id = load_credentials()
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
        "ChatGPT-Account-Id": account_id,
        "Origin": "https://chatgpt.com",
        "Referer": "https://chatgpt.com/",
        "User-Agent": "Mozilla/5.0",
    }
    resp = requests.get(USAGE_URL, headers=headers, timeout=20)

    if resp.status_code == 401:
        raise RuntimeError("登录已过期,请重新运行 codex CLI 登录一次")
    if resp.status_code == 403:
        raise RuntimeError("账号无权访问该用量接口")
    resp.raise_for_status()

    data = resp.json()
    rate_limits = data.get("rate_limit") or data.get("rate_limits") or {}

    five_hour_raw = (
        rate_limits.get("five_hour")
        or rate_limits.get("primary_window")
        or rate_limits.get("primary")
    )
    weekly_raw = (
        rate_limits.get("weekly")
        or rate_limits.get("secondary_window")
        or rate_limits.get("secondary")
    )

    five_hour_pct = extract_percent_left(five_hour_raw) if five_hour_raw else None
    weekly_pct = extract_percent_left(weekly_raw) if weekly_raw else None

    reset_raw = None
    if isinstance(weekly_raw, dict):
        reset_raw = weekly_raw.get("reset_time_ms") or weekly_raw.get("reset_at")
    weekly_reset_str = epoch_to_local_str(reset_raw)

    return five_hour_pct, weekly_pct, weekly_reset_str


class UsageWidget:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Codex 用量")
        self.root.attributes("-topmost", True)   # 始终置顶
        self.root.overrideredirect(True)          # 去掉标题栏,更像小组件
        self.root.geometry("+40+40")               # 初始位置:屏幕左上角附近

        # 透明背景:把背景设成一个"魔术色",Windows会把它渲染成透明
        self.transparent_key = "#ff00ff"  # 品红色,基本不会跟界面元素撞色
        self.bg = self.transparent_key
        self.fg = "#e5e5e5"
        self.accent_ok = "#4caf50"
        self.accent_warn = "#ff9800"
        self.accent_bad = "#f44336"

        self.root.configure(bg=self.bg)
        try:
            self.root.wm_attributes("-transparentcolor", self.transparent_key)
        except tk.TclError:
            pass  # 非Windows系统不支持,自动退回不透明

        # 允许拖动窗口
        self.root.bind("<ButtonPress-1>", self._start_move)
        self.root.bind("<B1-Motion>", self._on_move)

        frame = tk.Frame(self.root, bg=self.bg, padx=14, pady=10)
        frame.pack()

        title = tk.Label(frame, text="Codex 用量", fg=self.fg, bg=self.bg,
                          font=("Segoe UI", 11, "bold"))
        title.pack(anchor="w")

        self.five_hour_label = tk.Label(frame, text="5小时额度: 加载中...",
                                         fg=self.fg, bg=self.bg, font=("Segoe UI", 10))
        self.five_hour_label.pack(anchor="w", pady=(8, 0))
        self.five_hour_bar = self._make_bar(frame)

        self.weekly_label = tk.Label(frame, text="每周额度: 加载中...",
                                      fg=self.fg, bg=self.bg, font=("Segoe UI", 10))
        self.weekly_label.pack(anchor="w", pady=(8, 0))
        self.weekly_bar = self._make_bar(frame)

        self.status_label = tk.Label(frame, text="", fg="#888888", bg=self.bg,
                                      font=("Segoe UI", 8))
        self.status_label.pack(anchor="w", pady=(8, 0))

        close_btn = tk.Label(frame, text="✕ 关闭", fg="#888888", bg=self.bg,
                              font=("Segoe UI", 8), cursor="hand2")
        close_btn.pack(anchor="e", pady=(6, 0))
        close_btn.bind("<Button-1>", lambda e: self.root.destroy())

        self._offset_x = 0
        self._offset_y = 0

        self._refresh_loop()

    def _make_bar(self, parent):
        canvas = tk.Canvas(parent, width=220, height=14, bg="#333333",
                            highlightthickness=0)
        canvas.pack(anchor="w", pady=(4, 0))
        return canvas

    def _draw_bar(self, canvas, percent):
        canvas.delete("all")
        percent = 0 if percent is None else max(0, min(100, percent))
        width = int(220 * percent / 100)
        if percent > 50:
            color = self.accent_ok
        elif percent > 20:
            color = self.accent_warn
        else:
            color = self.accent_bad
        canvas.create_rectangle(0, 0, 220, 14, fill="#333333", outline="")
        if width > 0:
            canvas.create_rectangle(0, 0, width, 14, fill=color, outline="")

    def _start_move(self, event):
        self._offset_x = event.x
        self._offset_y = event.y

    def _on_move(self, event):
        x = self.root.winfo_pointerx() - self._offset_x
        y = self.root.winfo_pointery() - self._offset_y
        self.root.geometry(f"+{x}+{y}")

    def _refresh_loop(self):
        threading.Thread(target=self._fetch_and_update, daemon=True).start()
        self.root.after(REFRESH_SECONDS * 1000, self._refresh_loop)

    def _fetch_and_update(self):
        try:
            five_hour_pct, weekly_pct, weekly_reset_str = fetch_usage()
            self.root.after(0, self._update_ui, five_hour_pct, weekly_pct,
                             weekly_reset_str, None)
        except Exception as exc:
            self.root.after(0, self._update_ui, None, None, None, str(exc))

    def _update_ui(self, five_hour_pct, weekly_pct, weekly_reset_str, error):
        if error:
            self.status_label.config(text=f"⚠ {error}", fg=self.accent_bad)
            return

        fh_text = f"{five_hour_pct:.0f}%" if five_hour_pct is not None else "未知"
        wk_text = f"{weekly_pct:.0f}%" if weekly_pct is not None else "未知"

        self.five_hour_label.config(text=f"5小时额度剩余: {fh_text}")
        self.weekly_label.config(text=f"每周额度剩余: {wk_text}(重置于 {weekly_reset_str}）")
        self._draw_bar(self.five_hour_bar, five_hour_pct)
        self._draw_bar(self.weekly_bar, weekly_pct)

        now_str = datetime.now().strftime("%H:%M:%S")
        self.status_label.config(text=f"上次更新: {now_str}", fg="#888888")

    def run(self):
        self.root.mainloop()


def main():
    try:
        load_credentials()
    except Exception as exc:
        print(f"启动失败: {exc}", file=sys.stderr)
        sys.exit(1)

    app = UsageWidget()
    app.run()


if __name__ == "__main__":
    main()