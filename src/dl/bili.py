"""B 站扫码登录与画质表达式。"""

from dataclasses import dataclass
from io import BytesIO
from urllib.parse import parse_qs, urlparse

import qrcode
import requests

from ..core import cookies

QR_GENERATE = "https://passport.bilibili.com/x/passport-login/web/qrcode/generate"
QR_POLL = "https://passport.bilibili.com/x/passport-login/web/qrcode/poll"
NAV_URL = "https://api.bilibili.com/x/web-interface/nav"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
SITE = cookies.SITE_BILIBILI
_WANTED = ("SESSDATA", "bili_jct", "DedeUserID", "DedeUserID__ckMd5", "sid")
_CODE_MAP = {0: "success", 86101: "wait", 86090: "scanned", 86038: "expired"}


@dataclass(frozen=True)
class QRSession:
    key: str
    png: bytes


def _get_json(url: str, params: dict = None, timeout: int = 10) -> dict:
    resp = requests.get(
        url, params=params, timeout=(5, timeout), headers={"User-Agent": UA}
    )
    resp.raise_for_status()
    return resp.json()


def create_qr(timeout: int = 10) -> QRSession:
    data = _get_json(QR_GENERATE, timeout=timeout)
    if data.get("code") != 0:
        raise RuntimeError("二维码生成失败，请检查网络后重试")
    payload = data.get("data") or {}
    qr = qrcode.QRCode(box_size=8, border=2)
    qr.add_data(payload.get("url", ""))
    qr.make(fit=True)
    buffer = BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(buffer, format="PNG")
    return QRSession(key=payload.get("qrcode_key", ""), png=buffer.getvalue())


def poll_qr(key: str, timeout: int = 10) -> tuple:
    """轮询扫码状态，返回 (状态, Cookie 键值对)；成功时同时落盘。"""
    data = _get_json(QR_POLL, params={"qrcode_key": key}, timeout=timeout)
    inner = data.get("data") or {}
    status = _CODE_MAP.get(inner.get("code"), "wait")
    pairs = {}
    if status == "success":
        pairs = _extract_cookies(inner.get("url", ""))
        if pairs:
            cookies.save_cookies(SITE, pairs)
    return status, pairs


def _extract_cookies(url: str) -> dict:
    parsed = parse_qs(urlparse(url or "").query)
    return {name: parsed[name][0] for name in _WANTED if parsed.get(name)}


def format_selector(max_height: int) -> str:
    """画质表达式：先按高度上限取最佳，取不到时回落到站点最高可用。"""
    return "bv*[height<=%d]+ba/b[height<=%d]/bv*+ba/b" % (max_height, max_height)


def is_logged_in() -> bool:
    return cookies.has_cookies(SITE)


def _cookie_header() -> str:
    pairs = cookies.load_cookies(SITE)
    return "; ".join("%s=%s" % (name, value) for name, value in pairs.items())


def _nav_json(header: str, timeout: int = 10) -> dict:
    resp = requests.get(
        NAV_URL,
        timeout=(5, timeout),
        headers={"User-Agent": UA, "Cookie": header},
    )
    resp.raise_for_status()
    return resp.json()


def verify_login(timeout: int = 10) -> bool:
    """校验本地 Cookie 是否仍然有效；网络异常时按已登录处理，避免误报。"""
    if not is_logged_in():
        return False
    try:
        data = _nav_json(_cookie_header(), timeout=timeout)
    except Exception:  # noqa: BLE001 - 网络问题不误判为登录失效
        return True
    return bool((data.get("data") or {}).get("isLogin"))
