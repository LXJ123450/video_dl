"""央视网（tv.cctv.com / v.cctv.com）节目视频解析。

央视页面本身不给 mp4 直链，yt-dlp 自带解析器只能拿到 450 档（480x270）。
这里改走官方 vdn 接口拿 h5e 主播放列表，取其中最高码率的一档（实测可到 1280x720）。
"""

import re
from urllib.parse import urlparse

import requests

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
API = "https://vdn.apps.cntv.cn/api/getHttpVideoInfo.do"

_GUID = re.compile(r"var\s+guid\s*=\s*[\"']([0-9a-fA-F]{32})[\"']")
_VARIANT = re.compile(
    r"#EXT-X-STREAM-INF:[^\n]*?BANDWIDTH=(\d+)[^\n]*?RESOLUTION=(\d+)x(\d+)\s*\n\s*(\S+)"
)
_PAGE_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
_TITLE_SUFFIX = re.compile(r"[_|]\s*(央视网|cctv\.com).*$", re.I)
# 主播放列表优先用 h5e（档位最全），其次站点默认
_MASTER_KEYS = ("hls_h5e_url", "hls_url")


class ResolveError(Exception):
    """央视视频解析失败，message 已是中文人话。"""


def is_cctv_url(url: str) -> bool:
    parsed = urlparse(url or "")
    return parsed.netloc.endswith("cctv.com")


def _fetch(url: str, timeout: int = 20) -> str:
    try:
        resp = requests.get(url, timeout=(5, timeout), headers={"User-Agent": UA})
    except requests.RequestException as exc:
        raise ResolveError("打开央视页面失败，请检查网络后重试") from exc
    if resp.status_code != 200:
        raise ResolveError("打开央视页面失败（HTTP %s）" % resp.status_code)
    return resp.text


def _api(guid: str, timeout: int = 20) -> dict:
    try:
        resp = requests.get(
            API, params={"pid": guid}, timeout=(5, timeout), headers={"User-Agent": UA}
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise ResolveError("央视接口没有返回可用数据，请稍后重试") from exc
    if not isinstance(data, dict):
        raise ResolveError("央视接口没有返回可用数据，请稍后重试")
    return data


def _variants(master: str, base: str) -> list:
    """从主播放列表里拆出 (高度, 码率, 直链)。"""
    result = []
    for hit in _VARIANT.finditer(master or ""):
        bandwidth, _width, height, path = hit.groups()
        address = path if path.startswith("http") else base + path
        result.append((int(height), int(bandwidth), address))
    return result


def _master_of(data: dict) -> str:
    manifest = data.get("manifest") or {}
    for key in _MASTER_KEYS:
        address = manifest.get(key)
        if address:
            return address
    return ""


def _title_of(data: dict, page: str) -> str:
    title = (data.get("title") or "").strip()
    if not title:
        hit = _PAGE_TITLE.search(page)
        if hit:
            title = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", hit.group(1))).strip()
    return _TITLE_SUFFIX.sub("", title).strip() or "央视视频"


def resolve(url: str, max_height: int = 1080, timeout: int = 20) -> tuple:
    """返回 (最高可用画质直链, 节目标题, 实际高度)；解析不出来抛 ResolveError。"""
    page = _fetch(url, timeout)
    hit = _GUID.search(page)
    if not hit:
        if "/live" in urlparse(url).path:
            raise ResolveError("暂不支持央视直播频道页面，请粘贴具体节目的视频页链接")
        raise ResolveError("这个页面里没有可下载的视频，请粘贴央视网节目视频页（…/VIDE….shtml）")
    data = _api(hit.group(1), timeout)
    master_url = _master_of(data)
    if not master_url:
        raise ResolveError("该视频没有可用的播放地址，可能已下架")
    master = _fetch(master_url, timeout)
    parsed = urlparse(master_url)
    variants = _variants(master, "%s://%s" % (parsed.scheme, parsed.netloc))
    if not variants:
        raise ResolveError("未能解析出可用的清晰度，请稍后重试")
    allowed = [item for item in variants if item[0] <= max_height] or variants
    height, _bandwidth, address = max(allowed, key=lambda item: (item[0], item[1]))
    return address, _title_of(data, page), height
