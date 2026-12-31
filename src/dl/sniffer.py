"""通用直链嗅探：从页面 HTML 里找可下载的 m3u8 / mp4 地址。"""

import re
from urllib.parse import urljoin


def _patterns(ext: str):
    absolute = re.compile(r"(https?://[^\s\"'<>\\]+?\.%s[^\s\"'<>\\]*)" % ext)
    relative = re.compile(r"([\"'])(/[^\s\"'<>]+?\.%s[^\s\"'<>]*)" % ext)
    return absolute, relative


def find_media_url(html: str, base_url: str) -> str:
    """优先 m3u8，其次 mp4；相对路径用 base_url 补全。找不到返回 None。"""
    text = (html or "").replace("\\/", "/")
    for ext in ("m3u8", "mp4"):
        absolute, relative = _patterns(ext)
        hit = absolute.search(text)
        if hit:
            return urljoin(base_url, hit.group(1))
        hit = relative.search(text)
        if hit:
            return urljoin(base_url, hit.group(2))
    return None
