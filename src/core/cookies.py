"""本地 Cookie 存取：Netscape 格式，yt-dlp 可直接作为 cookiefile 使用。"""

import re
import time
from pathlib import Path

from . import paths

SITE_BILIBILI = "bilibili"
SITE_WECHAT = "wechat"
DEFAULT_DOMAIN = ".bilibili.com"
_EXPIRE_SECONDS = 180 * 86400
_SPLIT = re.compile(r"[;\r\n]+")


def cookie_file(site: str) -> Path:
    return paths.appdata_dir() / "cookies" / ("%s.txt" % site)


def save_cookies(site: str, pairs: dict, domain: str = DEFAULT_DOMAIN) -> None:
    """写入 Cookie 文件；内容只落本机，禁止写日志或打印。"""
    target = cookie_file(site)
    target.parent.mkdir(parents=True, exist_ok=True)
    expires = int(time.time()) + _EXPIRE_SECONDS
    lines = ["# Netscape HTTP Cookie File"]
    for name, value in pairs.items():
        if not value:
            continue
        lines.append("\t".join([domain, "TRUE", "/", "TRUE", str(expires), name, str(value)]))
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")


def load_cookies(site: str) -> dict:
    target = cookie_file(site)
    if not target.exists():
        return {}
    result = {}
    for line in target.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 7:
            result[parts[5]] = parts[6]
    return result


def has_cookies(site: str) -> bool:
    return bool(load_cookies(site))


def parse_cookie_header(text: str) -> dict:
    """把浏览器里复制的 Cookie 头拆成键值对，容忍换行、空格与末尾分号。"""
    pairs = {}
    for chunk in _SPLIT.split(text or ""):
        chunk = chunk.strip()
        if not chunk or chunk.startswith("#") or "=" not in chunk:
            continue
        name, _, value = chunk.partition("=")
        name = name.strip()
        if name:
            pairs[name] = value.strip()
    return pairs
