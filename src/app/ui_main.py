"""主窗口：粘链接、选画质、看进度。"""

import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ..core.config import load_config, save_config
from ..dl import bili
from ..dl.engine import Engine
from . import runner as runner_mod
from .ui_login import open_cookie_dialog, open_login_dialog

QUALITY_CHOICES = [
    ("1080P+（大会员）", 2160),
    ("1080P", 1080),
    ("720P", 720),
    ("最高可用", 4320),
]


class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("视频下载器")
        self.geometry("900x540")
        self.minsize(760, 440)

        self.app_config = load_config()
        self.events = queue.Queue()
        self.task_runner = runner_mod.TaskRunner(Engine(), self.app_config, self.events)
        self._rows = {}

        self._build_widgets()
        self.task_runner.start()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(100, self._drain)

    # ---------- 界面搭建 ----------

    def _build_widgets(self) -> None:
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)

        row1 = ttk.Frame(outer)
        row1.pack(fill="x")
        ttk.Label(row1, text="视频链接").pack(side="left")
        self.url_var = tk.StringVar()
        entry = ttk.Entry(row1, textvariable=self.url_var)
        entry.pack(side="left", fill="x", expand=True, padx=8)
        entry.bind("<Return>", lambda _e: self._on_download())
        ttk.Button(row1, text="粘贴", width=7, command=self._on_paste).pack(side="left")
        ttk.Button(row1, text="下载", width=7, command=self._on_download).pack(side="left", padx=6)

        row2 = ttk.Frame(outer, padding=(0, 8))
        row2.pack(fill="x")
        ttk.Label(row2, text="保存目录").pack(side="left")
        self.dir_var = tk.StringVar(value=self.app_config.download_dir)
        ttk.Entry(row2, textvariable=self.dir_var).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(row2, text="浏览", width=7, command=self._on_browse).pack(side="left")
        ttk.Label(row2, text="画质").pack(side="left", padx=(12, 4))
        self.quality_var = tk.StringVar(value=self._quality_label(self.app_config.max_height))
        combo = ttk.Combobox(
            row2,
            textvariable=self.quality_var,
            values=[label for label, _h in QUALITY_CHOICES],
            state="readonly",
            width=16,
        )
        combo.pack(side="left")
        combo.bind("<<ComboboxSelected>>", lambda _e: self._on_quality_change())

        columns = ("title", "progress", "status", "saved")
        self.tree = ttk.Treeview(outer, columns=columns, show="headings", height=12)
        for key, text, width in (
            ("title", "标题", 380),
            ("progress", "进度", 80),
            ("status", "状态", 90),
            ("saved", "保存位置", 320),
        ):
            self.tree.heading(key, text=text)
            self.tree.column(key, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True, pady=(4, 8))

        bottom = ttk.Frame(outer)
        bottom.pack(fill="x")
        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(bottom, textvariable=self.status_var).pack(side="left")
        self.login_var = tk.StringVar(value="B 站：未登录")
        ttk.Label(bottom, textvariable=self.login_var).pack(side="left", padx=12)
        ttk.Button(bottom, text="打开目录", width=10, command=self._on_open_dir).pack(side="right")
        ttk.Button(bottom, text="微信 Cookie", width=12, command=self._on_import_cookie).pack(
            side="right", padx=6
        )
        ttk.Button(bottom, text="B 站登录", width=10, command=self._on_login).pack(side="right")

        self._refresh_login_state()

    @staticmethod
    def _quality_label(height: int) -> str:
        for label, value in QUALITY_CHOICES:
            if value == height:
                return label
        return QUALITY_CHOICES[1][0]

    def _current_height(self) -> int:
        for label, value in QUALITY_CHOICES:
            if label == self.quality_var.get():
                return value
        return 1080

    # ---------- 交互 ----------

    def _on_paste(self) -> None:
        try:
            self.url_var.set(self.clipboard_get().strip())
        except tk.TclError:
            self.status_var.set("剪贴板里没有可用的文本")

    def _on_browse(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.dir_var.get() or None)
        if chosen:
            self.dir_var.set(chosen)
            self._persist_config()

    def _on_quality_change(self) -> None:
        self._persist_config()

    def _on_download(self) -> None:
        url = self.url_var.get().strip()
        if not url.lower().startswith(("http://", "https://")):
            messagebox.showwarning("链接无效", "请粘贴以 http:// 或 https:// 开头的视频链接")
            return
        self._persist_config()
        tid = self.task_runner.submit(url)
        self._ensure_row(tid, url)
        self.status_var.set("已加入队列：%s" % url)
        self.url_var.set("")

    def _on_open_dir(self) -> None:
        target = self.dir_var.get().strip()
        if target and os.path.isdir(target):
            os.startfile(target)  # noqa: S606 - 打开资源管理器
        else:
            self.status_var.set("下载目录不存在")

    def _on_login(self) -> None:
        if open_login_dialog(self):
            self.status_var.set("B 站登录成功，可下载 1080P 及以上清晰度")
        else:
            self.status_var.set("未完成登录")
        self._refresh_login_state()

    def _on_import_cookie(self) -> None:
        if open_cookie_dialog(self):
            self.status_var.set("微信 Cookie 已保存，公众号文章可以重新解析了")
        else:
            self.status_var.set("未导入微信 Cookie")

    def _refresh_login_state(self) -> None:
        """Cookie 存在不等于有效，后台校验一次，避免用户以为已登录。"""
        if not bili.is_logged_in():
            self.login_var.set("B 站：未登录")
            return
        self.login_var.set("B 站：校验中…")

        def worker() -> None:
            self.events.put(("login", 0, bili.verify_login()))

        threading.Thread(target=worker, daemon=True).start()

    def _persist_config(self) -> None:
        self.app_config.download_dir = self.dir_var.get().strip() or self.app_config.download_dir
        self.app_config.max_height = self._current_height()
        save_config(self.app_config)

    # ---------- 事件循环 ----------

    def _ensure_row(self, tid: int, url: str) -> None:
        if tid in self._rows:
            return
        iid = str(tid)
        self.tree.insert("", "end", iid=iid, values=(url, "0%", "排队中", ""))
        self._rows[tid] = iid

    def _drain(self) -> None:
        try:
            while True:
                kind, tid, payload = self.events.get_nowait()
                self._apply_event(kind, tid, payload)
        except queue.Empty:
            pass
        self.after(100, self._drain)

    def _apply_event(self, kind: str, tid: int, payload) -> None:
        if kind == "idle":
            return
        if kind == "login":
            if payload:
                self.login_var.set("B 站：已登录")
            else:
                self.login_var.set("B 站：登录态已失效")
                self.status_var.set("B 站登录态已失效，请点「B 站登录」重新扫码")
            return
        iid = self._rows.get(tid)
        if iid is None:
            iid = str(tid)
            self.tree.insert("", "end", iid=iid, values=("任务 %s" % tid, "0%", "排队中", ""))
            self._rows[tid] = iid
        values = list(self.tree.item(iid, "values"))
        if kind == "title":
            values[0] = str(payload)
        elif kind == "progress":
            values[1] = "%d%%" % int(float(payload) * 100)
            values[2] = "下载中"
        elif kind == "done":
            values[1] = "100%"
            values[2] = "完成"
            values[3] = str(payload)
            self.status_var.set("下载完成：%s" % payload)
        elif kind == "error":
            values[2] = "失败"
            messagebox.showwarning("下载失败", str(payload))
            self.status_var.set("下载失败：%s" % payload)
        self.tree.item(iid, values=values)

    def _on_close(self) -> None:
        self.task_runner.stop()
        self.destroy()
