"""B 站扫码登录窗口。

所有网络请求都在工作线程里做，结果经 queue 交回 Tk 主线程，避免窗口冻结。
"""

import io
import queue
import threading
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from ..dl import bili


def open_login_dialog(parent) -> bool:
    """弹出扫码窗口；登录成功返回 True。"""
    dialog = tk.Toplevel(parent)
    dialog.title("B 站扫码登录")
    dialog.geometry("380x470")
    dialog.transient(parent)
    dialog.grab_set()

    state = {"ok": False, "key": "", "photo": None}
    results = queue.Queue()
    status_var = tk.StringVar(value="正在获取二维码…")

    ttk.Label(dialog, text="用 B 站手机客户端扫码登录", font=("Microsoft YaHei", 11)).pack(pady=10)
    image_label = ttk.Label(dialog)
    image_label.pack(pady=6)
    ttk.Label(dialog, textvariable=status_var, wraplength=320).pack(pady=6)

    def drain() -> None:
        if not dialog.winfo_exists():
            return
        try:
            kind, payload = results.get_nowait()
        except queue.Empty:
            dialog.after(200, drain)
            return
        if kind == "qr":
            state["key"] = payload.key
            state["photo"] = ImageTk.PhotoImage(Image.open(io.BytesIO(payload.png)))
            image_label.configure(image=state["photo"])
            status_var.set("请扫描上方二维码")
            dialog.after(2000, start_poll)
        elif kind == "error":
            status_var.set("二维码获取失败：%s" % payload)
        else:
            status = payload
            if status == "success":
                state["ok"] = True
                dialog.destroy()
                return
            if status == "scanned":
                status_var.set("已扫码，请在手机上确认登录")
            elif status == "expired":
                status_var.set("二维码已过期，正在刷新…")
                refresh()
                return
            dialog.after(2000, start_poll)
        dialog.after(200, drain)

    def start_poll() -> None:
        if not dialog.winfo_exists() or not state["key"]:
            return
        key = state["key"]

        def worker() -> None:
            try:
                status, _pairs = bili.poll_qr(key)
            except Exception:  # noqa: BLE001 - 网络抖动按未扫码处理
                status = "wait"
            results.put(("status", status))

        threading.Thread(target=worker, daemon=True).start()
        dialog.after(300, drain)

    def refresh() -> None:
        if not dialog.winfo_exists():
            return
        status_var.set("正在获取二维码…")

        def worker() -> None:
            try:
                results.put(("qr", bili.create_qr()))
            except Exception as exc:  # noqa: BLE001
                results.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()
        dialog.after(300, drain)

    ttk.Button(dialog, text="刷新二维码", command=refresh).pack(pady=8)
    refresh()
    parent.wait_window(dialog)
    return state["ok"]
