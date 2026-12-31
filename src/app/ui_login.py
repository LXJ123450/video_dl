"""B 站扫码登录窗口与公众号 Cookie 导入窗口。

所有网络请求都在工作线程里做，结果经 queue 交回 Tk 主线程，避免窗口冻结。
"""

import io
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageTk

from ..core import cookies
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


def open_cookie_dialog(parent) -> bool:
    """粘贴浏览器里的公众号 Cookie，保存成功返回 True。"""
    dialog = tk.Toplevel(parent)
    dialog.title("导入微信 Cookie")
    dialog.geometry("600x330")
    dialog.transient(parent)
    dialog.grab_set()

    tip = (
        "公众号文章被微信要求人机验证时，把浏览器里的 Cookie 导进来即可正常解析：\n"
        "① 在浏览器打开该文章并完成验证；② 按 F12 → Network → 刷新页面；\n"
        "③ 点第一个 mp.weixin.qq.com 的请求，复制请求头里 Cookie 的整段内容；\n"
        "④ 粘贴到下面并保存（只存在本机，不会上传）。"
    )
    ttk.Label(dialog, text=tip, justify="left", wraplength=560).pack(pady=10)
    box = tk.Text(dialog, height=8, wrap="char")
    box.pack(fill="both", expand=True, padx=12)
    saved = {"ok": False}

    def save() -> None:
        pairs = cookies.parse_cookie_header(box.get("1.0", "end"))
        if not pairs:
            messagebox.showwarning("内容为空", "请粘贴浏览器请求头里的 Cookie 整段内容", parent=dialog)
            return
        cookies.save_cookies(cookies.SITE_WECHAT, pairs, domain=".weixin.qq.com")
        saved["ok"] = True
        dialog.destroy()

    ttk.Button(dialog, text="保存", width=10, command=save).pack(pady=10)
    parent.wait_window(dialog)
    return saved["ok"]
