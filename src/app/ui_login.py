"""B 站扫码登录窗口。"""

import io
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
    status_var = tk.StringVar(value="正在获取二维码…")

    ttk.Label(dialog, text="用 B 站手机客户端扫码登录", font=("Microsoft YaHei", 11)).pack(pady=10)
    image_label = ttk.Label(dialog)
    image_label.pack(pady=6)
    ttk.Label(dialog, textvariable=status_var, wraplength=320).pack(pady=6)

    def poll() -> None:
        if not state["key"] or not dialog.winfo_exists():
            return
        try:
            status, _pairs = bili.poll_qr(state["key"])
        except Exception:  # noqa: BLE001 - 网络抖动按未扫码处理
            status = "wait"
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
        dialog.after(2000, poll)

    def refresh() -> None:
        try:
            session = bili.create_qr()
        except Exception as exc:  # noqa: BLE001
            status_var.set("二维码获取失败：%s" % exc)
            return
        state["key"] = session.key
        image = Image.open(io.BytesIO(session.png))
        state["photo"] = ImageTk.PhotoImage(image)
        image_label.configure(image=state["photo"])
        status_var.set("请扫描上方二维码")
        dialog.after(2000, poll)

    ttk.Button(dialog, text="刷新二维码", command=refresh).pack(pady=8)
    refresh()
    parent.wait_window(dialog)
    return state["ok"]
