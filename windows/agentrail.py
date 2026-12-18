"""AgentRail for Windows. All Tk operations run on the UI thread."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import locale
import os
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
from tkinter import simpledialog

import win32dock

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import bridge


PREFS = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "AgentRail" / "settings.json"
BG, WHITE, TEXT, MUTED = "#f5f6fa", "#ffffff", "#172036", "#5e687e"
ACCENT, LINE, PALE = "#5044c8", "#dde1ec", "#eceaff"
STATUS = {
    "running": ("Running", "运行中", "#1c57c3"),
    "waiting": ("Waiting", "等待中", "#9a5800"),
    "failed": ("Failed", "失败", "#ba2234"),
    "done": ("Done", "已完成", "#047659"),
    "stopped": ("Stopped", "已停止", MUTED),
    "unknown": ("Unknown", "未知", MUTED),
}
ENGLISH = {
    "终端命令": "Terminal", "编辑文件": "Editing files", "搜索网页": "Web search",
    "调用工具": "Tool call", "查看图片": "Viewing images", "协作通信": "Collaboration",
    "输出消息": "Writing", "压缩上下文": "Compaction", "等待": "Waiting", "分析中": "Analysis",
    "等待中": "Waiting", "执行中": "Running", "未命名任务": "Unnamed task",
    "暂无本地对话": "No local chat", "此对话暂无本地记录": "Local history unavailable",
    "等待打开本地对话": "Waiting for a local chat", "未命名对话": "Untitled chat",
}


def load_settings():
    try:
        data = json.loads(PREFS.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def save_settings(settings):
    """One atomic replacement, even when a user closes on the next frame."""
    PREFS.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=PREFS.parent, delete=False) as tmp:
        path = Path(tmp.name)
        try:
            tmp.write(json.dumps(settings).encode("ascii"))
            tmp.close()
            os.replace(path, PREFS)
        finally:
            path.unlink(missing_ok=True)


def compact(value):
    if value is None:
        return "—"
    for divisor, suffix in ((10**9, "B"), (10**6, "M"), (10**3, "K")):
        if value >= divisor:
            return f"{value / divisor:.2f}{suffix}"
    return str(value)


def duration(seconds):
    hours, rem = divmod(max(0, int(seconds)), 3600)
    return (f"{hours}:" if hours else "") + f"{rem // 60:02d}:{rem % 60:02d}"


def active(agent):
    return agent["status"] in ("running", "waiting")


def clip(text, length):
    return text if len(text) <= length else text[:length-1] + "…"


def position(rect, work, scale, collapsed, desired):
    """All returned coordinates are physical pixels, including negative origins."""
    left, top, right, bottom = work
    x0, y0, x1, y1 = rect or work
    width = min(right - left, round((46 if collapsed else 340) * scale))
    gap = round(8 * scale)
    outside = x1 + width + 2 * gap <= right
    x = x1 + gap if outside else min(right, x1) - width - gap
    y = max(top, y0) + (gap if outside else round(54 * scale))
    room = max(round(306 * scale), min(bottom, y1) - y - (gap if outside else 80 * scale))
    height = int(min(bottom - top, room, (64 if collapsed else desired) * scale))
    return width, height, max(left, x), max(top, min(y, bottom - height))


class Panel:
    def __init__(self, root, settings):
        self.root = root
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96)
        self.zh = settings.get("language", (locale.getlocale()[0] or "").lower()[:2]) in ("zh", "ch")
        self.pin = settings.get("pin") or ""
        self.notes = settings.get("notes") or {}
        self.always = bool(settings.get("always"))
        self.collapsed = self.only_active = self.dialog = self.write_error = False
        self.open_id = self.last_geometry = self.last_request = None
        self.data = {}
        self.future = None
        self.next_read = 0.0
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.root.title("AgentRail")
        self.root.withdraw()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=LINE)
        self.root.protocol("WM_DELETE_WINDOW", root.destroy)
        self.root.bind("<Escape>", lambda _: self.collapse())
        self.root.bind("<Alt-F4>", lambda _: root.destroy())
        self.root.bind("<Button-3>", self.menu)
        self.root.bind("<MouseWheel>", self.scroll)
        self.shell = tk.Frame(root, bg=BG)
        self.shell.pack(fill="both", expand=True, padx=1, pady=1)
        self.draw()

    def t(self, en, zh):
        return zh if self.zh else en

    def local(self, text):
        return text if self.zh else ENGLISH.get(text, text)

    def px(self, n):
        return round(n * self.scale)

    def save(self):
        try:
            save_settings({"pin": self.pin, "notes": self.notes, "always": self.always,
                           "language": self.t("en", "zh")})
            self.write_error = False
        except OSError:
            self.write_error = True
        self.draw()

    def set_pin(self, value):
        self.pin = value
        self.next_read = 0
        self.only_active = False
        self.open_id = None
        self.save()

    def collapse(self):
        self.collapsed = not self.collapsed
        self.draw()

    def toggle(self, key):
        setattr(self, key, not getattr(self, key))
        self.save()

    def edit(self, key):
        self.dialog = True
        try:
            value = simpledialog.askstring(
                "AgentRail", self.t("Local note (leave blank to clear)", "本机备注（留空可清除）"),
                initialvalue=self.notes.get(key, ""), parent=self.root)
            if value is not None:
                if value.strip():
                    self.notes[key] = value.strip()[:160]
                else:
                    self.notes.pop(key, None)
                self.save()
        finally:
            self.dialog = False

    def menu(self, event=None, chats=False):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label=self.t("Follow Codex", "跟随 Codex"), command=lambda: self.set_pin(""))
        if chats:
            for i, item in enumerate(self.data.get("choices", [])):
                if i % 14 == 0:
                    if i:
                        sub = tk.Menu(menu, tearoff=False)
                        page.add_cascade(label=self.t("More…", "更多…"), menu=sub)
                        page = sub
                    else:
                        menu.add_separator()
                        page = menu
                label = clip(self.local(item["title"]), 32) + "   ·   " + item["id"][-5:]
                page.add_command(label=label, command=lambda key=item["id"]: self.set_pin(key))
        else:
            menu.add_command(label=self.t("Expand", "展开") if self.collapsed else self.t("Collapse", "收起"),
                             command=self.collapse)
            menu.add_command(label=("✓  " if self.always else "") + self.t("Show over other apps", "切换应用时仍显示"),
                             command=lambda: self.toggle("always"))
            menu.add_command(label=self.t("简体中文", "English"), command=lambda: self.toggle("zh"))
            menu.add_separator()
            menu.add_command(label=self.t("Quit AgentRail", "退出 AgentRail"), command=self.root.destroy)
        self.dialog = True
        try:
            menu.tk_popup(*self.root.winfo_pointerxy())
        finally:
            self.dialog = False
            if self.root.winfo_exists():
                menu.destroy()

    def frame(self, parent, bg=None, **pack):
        frame = tk.Frame(parent, bg=bg or parent["bg"])
        frame.pack(**pack)
        return frame

    def text(self, parent, value, size=13, color=TEXT, bold=False, wrap=0, **pack):
        opts = dict(text=value, bg=parent["bg"], fg=color, anchor="w", justify="left",
                    font=("Segoe UI", -self.px(size), "bold" if bold else "normal"))
        w = tk.Label(parent, **opts, wraplength=self.px(wrap), padx=0, pady=0)
        w.pack(**pack)
        return w

    def button(self, parent, text, command, selected=False, **pack):
        w = tk.Button(parent, text=text, command=command, relief="flat", bd=0, cursor="hand2",
                      font=("Segoe UI", -self.px(12), "bold"), fg=ACCENT if selected else MUTED,
                      activebackground=PALE, activeforeground=ACCENT, bg=PALE if selected else parent["bg"],
                      padx=self.px(7), pady=self.px(4))
        w.pack(**pack)
        return w

    def scroll(self, event):
        bounds = self.canvas.bbox("all") if self.canvas else None
        if bounds and bounds[3] > self.canvas.winfo_height():
            self.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def card(self, agent):
        key = agent["id"]
        opened = self.open_id == key
        indent = min(3, max(0, agent.get("depth", 1) - 1)) * 11
        box = self.frame(self.rows, WHITE, fill="x", padx=(self.px(indent), 0), pady=self.px(4))
        box.configure(highlightthickness=1, highlightbackground=ACCENT if opened else LINE)
        content = self.frame(box, fill="x", padx=self.px(11), pady=self.px(9))
        head = self.frame(content, fill="x")
        en, zh, color = STATUS.get(agent["status"], STATUS["unknown"])
        self.text(head, "● " + self.t(en, zh), 12, color, True, side="right")
        self.text(head, ("− " if opened else "+ ") + agent["name"], 15, TEXT, True, side="left")
        label = self.notes.get(key) or self.local(agent["task"])
        self.text(content, label if opened else clip(label, 60), 13, TEXT, wrap=277-indent,
                  fill="x", pady=self.px(6))
        metrics = self.frame(content, fill="x")
        self.text(metrics, duration(agent["elapsed"]), 12, MUTED, side="left")
        count = agent.get("tokens")
        usage = f"{count:,}" if opened and count is not None else compact(count)
        self.text(metrics, usage + " tokens", 12, MUTED, side="right")
        if active(agent) and agent.get("activity"):
            self.text(content, self.t("Latest · ", "最近活动 · ") + self.local(agent["activity"]),
                      12, MUTED, fill="x", pady=(self.px(5), 0))

        def expand(event):
            self.open_id = None if opened else key
            self.draw()

        def clickable(widget):
            widget.configure(cursor="hand2")
            widget.bind("<Button-1>", expand)
            for sub in widget.winfo_children():
                clickable(sub)

        clickable(box)
        if opened:
            self.text(content, agent.get("path") or agent["task"], 12, MUTED,
                      wrap=270-indent, fill="x", pady=self.px(5))
            foot = self.frame(content, fill="x")
            self.button(foot, self.t("Edit note", "编辑备注"), lambda: self.edit(key), True, side="right")
            start = time.strftime("%H:%M:%S", time.localtime(agent["started"]))
            end = (time.strftime("%H:%M:%S", time.localtime(agent["ended"])) if agent.get("ended")
                   else self.t("now", "现在") if active(agent) else "—")
            self.text(foot, start + " – " + end, 12, MUTED, side="left")

    def draw(self):
        scroll_to = 0
        if getattr(self, "canvas", None) and self.previous == self.data.get("id"):
            scroll_to = self.canvas.canvasy(0)
        self.previous = self.data.get("id")
        self.canvas = None
        for child in self.shell.winfo_children():
            child.destroy()
        agents = self.data.get("agents", [])
        running = sum(map(active, agents))
        if self.collapsed:
            self.button(self.shell, f"AR\n{running}", self.collapse, True, fill="both", expand=True)
            self.desired = 64
            return

        top = self.frame(self.shell, fill="x", padx=self.px(14), pady=self.px(10))
        self.button(top, "···", self.menu, side="right")
        self.button(top, "›", self.collapse, side="right")
        if self.data.get("waiting"):
            self.text(top, self.t("AgentRail · Open Codex", "AgentRail · 请打开 Codex"),
                      13, ACCENT, True, side="left")
            self.desired = 52
            return
        pin = self.button(top, self.t("Unpin", "取消固定") if self.pin else self.t("Pin", "固定"),
                          lambda: self.set_pin("" if self.pin else self.data.get("id", "")),
                          bool(self.pin), side="right")
        if not self.pin and not self.data.get("id"):
            pin.configure(state="disabled")
        self.text(top, "AgentRail", 17, ACCENT, True, side="left")
        title = self.local(self.data.get("title", self.t("Checking local chats…", "读取本地对话…")))
        if self.data.get("error"):
            title = self.t("Retrying connection…", "正在重试…")
        picker = self.button(self.shell, "⌄   " + clip(title, self.t(36, 19)), lambda: self.menu(chats=True),
                             fill="x", padx=self.px(14))
        picker.configure(anchor="w", bg=WHITE)

        metrics = self.frame(self.shell, fill="x", padx=self.px(17), pady=self.px(10))
        usage = [a["tokens"] for a in agents if a.get("tokens") is not None]
        total = compact(sum(usage))
        if len(usage) < len(agents):
            total = total + "+" if usage else "—"
        for label, value in ((self.t("Agents", "子 Agent"), len(agents)),
                             (self.t("Active", "进行中"), running), ("Tokens", total)):
            column = self.frame(metrics, side="left", expand=True, fill="x")
            self.text(column, label, 12, MUTED, fill="x")
            self.text(column, str(value), 19, TEXT, True, fill="x")
        line = self.frame(self.shell, LINE, fill="x")
        line.configure(height=1)
        toolbar = self.frame(self.shell, fill="x", padx=self.px(14), pady=self.px(5))
        self.button(toolbar, self.t("Active", "进行中"), lambda: self.apply_filter(True),
                    self.only_active, side="right")
        self.button(toolbar, self.t("All", "全部"), lambda: self.apply_filter(False),
                    not self.only_active, side="right")
        self.text(toolbar, self.t("Tasks", "任务"), 13, TEXT, True, side="left")
        controls = self.frame(self.shell, side="bottom", fill="x", padx=self.px(13), pady=self.px(6))
        mode = {"pin": self.t("Pinned", "已固定"), "live": self.t("Following Codex", "跟随 Codex"),
                "recent": self.t("Recent chat", "最近对话")}.get(self.data.get("mode"), "AgentRail")
        if self.write_error:
            mode = self.t("Settings not saved", "无法保存设置")
        self.text(controls, mode, 11, MUTED, side="left")
        self.text(controls, self.t("Read-only · 1s", "本地只读 · 1 秒"), 11, MUTED, side="right")
        shown = [a for a in agents if not self.only_active or active(a)]
        if not shown:
            if self.data.get("error"):
                message = self.t("Can't read local history. Check Codex Desktop.",
                                 "无法读取本地记录，请检查 Codex 桌面端。")
            elif self.only_active:
                message = self.t("No active tasks", "没有正在进行的任务")
            else:
                message = self.t("Delegated tasks will appear here.", "分派任务后，子 Agent 会自动显示在这里。")
            self.text(self.shell, message, 13, MUTED, wrap=260, expand=True)
            self.desired = 330
            return
        self.desired = min(740, 232 + 120 * len(shown) + (110 if self.open_id else 0))
        area = self.frame(self.shell, fill="both", expand=True, padx=(self.px(13), self.px(4)))
        bar = tk.Scrollbar(area, orient="vertical", width=self.px(10))
        bar.pack(side="right", fill="y")
        self.canvas = tk.Canvas(area, bg=BG, highlightthickness=0, yscrollcommand=bar.set,
                                yscrollincrement=self.px(32))
        self.canvas.pack(side="left", fill="both", expand=True)
        bar.configure(command=self.canvas.yview)
        self.rows = tk.Frame(self.canvas, bg=BG)
        child_id = self.canvas.create_window(0, 0, anchor="nw", window=self.rows)
        self.canvas.bind("<Configure>", lambda e: e.widget.itemconfigure(child_id, width=e.width))
        self.rows.bind("<Configure>", lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        for agent in shown:
            self.card(agent)
        self.shell.update_idletasks()
        height = self.rows.winfo_reqheight()
        if height:
            self.canvas.yview_moveto(scroll_to / height)

    def apply_filter(self, value):
        self.only_active = value
        self.draw()

    def tick(self):
        if self.dialog:
            self.root.after(250, self.tick)
            return
        try:
            pid, front, rect, work = win32dock.locate()
        except OSError:
            pid, front, rect = 0, False, None
            work = (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        request = {"pid": pid, "pin": self.pin}
        waiting = rect is None and not self.always
        if waiting and not self.data.get("waiting"):
            # Never display previous chat content over a different foreground app.
            self.data = {"waiting": True}
            self.draw()
        if self.future and self.future.done():
            try:
                result = self.future.result()
            except Exception as exc:
                result = {"error": type(exc).__name__}
            self.future = None
            if not waiting and self.last_request == request and result != self.data:
                if self.data.get("id") != result.get("id"):
                    self.open_id = None
                    self.only_active = False
                self.data = result
                self.draw()
        if not waiting and self.future is None and (
                self.last_request != request or time.monotonic() >= self.next_read):
            self.last_request = request
            self.next_read = time.monotonic() + (1 if front or self.always else 4)
            self.future = self.worker.submit(bridge.read, request)
        if front or self.always or rect is None:
            w, h, x, y = position(rect, work, self.scale, self.collapsed, self.desired)
            geometry = f"{w}x{h}+{x}+{y}"
            if self.last_geometry != geometry:
                self.root.geometry(geometry)
                self.last_geometry = geometry
            if self.root.state() == "withdrawn":
                self.root.deiconify()
        elif self.root.state() != "withdrawn":
            self.root.withdraw()
        self.root.after(250, self.tick)


def self_test(panel):
    """Smoke-test actual Tk widgets and Win32 binding without reading local chats."""
    win32dock.locate()
    assert position((-1300, 20, -500, 950), (-1920, 0, 0, 1080), 1, False, 500)[2] < 0
    assert duration(3723) == "1:02:03" and compact(2300) == "2.30K"
    panel.root.geometry("340x580+10+10")
    panel.root.deiconify()
    panel.root.update()
    panel.data = {"id": "demo", "title": "Preview", "mode": "live", "agents": [
        dict(id=str(i), name="Sample", task="Review", depth=1 + int(i > 0), status=status, elapsed=30,
             tokens=23, started=1700000000, activity="搜索网页") for i, status in enumerate(STATUS)
    ]}
    for panel.zh in (True, False):
        panel.open_id = "0"
        panel.apply_filter(False)
        panel.root.update()
        assert len(panel.rows.winfo_children()) == len(STATUS)
        panel.apply_filter(True)
        assert len(panel.rows.winfo_children()) == 2
        panel.collapse()
        panel.collapse()
    panel.root.destroy()


def main():
    win32dock.enable_dpi_awareness()
    test = "--self-test" in sys.argv
    root = tk.Tk()
    app = Panel(root, {} if test else load_settings())
    try:
        if test:
            self_test(app)
        else:
            app.tick()
            root.mainloop()
    finally:
        app.worker.shutdown(wait=False, cancel_futures=True)


if __name__ == "__main__":
    main()
