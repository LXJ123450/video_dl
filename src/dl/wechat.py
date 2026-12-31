"""微信公众号图文视频解析。

按四级顺序尝试：页面 <video src> → video_iframe 播放器页 → 腾讯视频内嵌 → 通用直链嗅探。
"""

import html as html_lib
import re
from urllib.parse import urlparse

import requests

from ..core import cookies
from . import sniffer

GA_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.40 NetType/WIFI Language/zh_CN"
)
REFERER = "https://mp.weixin.qq.com/"
# 微信按 IP 风控时返回的拦截页（secitptpage/verify.html + 腾讯验证码）特征
_BLOCKED = re.compile(r"环境异常|完成验证后即可继续访问|secitptpage|TCaptcha")

_TITLE = re.compile(
    r'<h1[^>]*class="[^"]*rich_media_title[^"]*"[^>]*>(.*?)</h1>', re.S | re.I
)
_VIDEO_TAG = re.compile(r"<video[^>]+src=[\"']([^\"']+)[\"']", re.I)
_IFRAME = re.compile(r"<iframe[^>]+data-src=[\"']([^\"']+)[\"']", re.I)
_MPVIDEO = re.compile(r"(https?://mpvideo\.qpic\.cn/[^\"'\s\\]+)")
_JSON_URL = re.compile(r'"url"\s*:\s*"([^"]+)"')
_TENCENT = re.compile(r"https?://v\.qq\.com/[^\"'\s]+")


class ResolveError(Exception):
    """公众号视频解析失败，message 已是中文人话。"""


def is_wechat_url(url: str) -> bool:
    parsed = urlparse(url or "")
    return parsed.netloc.endswith("mp.weixin.qq.com") and parsed.path.startswith("/s")


def _headers() -> dict:
    """带上用户导入的 Cookie：微信对陌生 IP 会先弹人机验证，有登录态才放行。"""
    headers = {"User-Agent": GA_UA, "Referer": REFERER}
    pairs = cookies.load_cookies(cookies.SITE_WECHAT)
    if pairs:
        headers["Cookie"] = "; ".join("%s=%s" % (name, value) for name, value in pairs.items())
    return headers


def _fetch(url: str, timeout: int = 20) -> str:
    try:
        resp = requests.get(url, timeout=(5, timeout), headers=_headers())
    except requests.RequestException as exc:
        raise ResolveError("打开公众号文章失败，请检查网络后重试") from exc
    if resp.status_code != 200:
        raise ResolveError("打开公众号文章失败（HTTP %s）" % resp.status_code)
    return resp.text


def _title_of(page: str) -> str:
    hit = _TITLE.search(page)
    if not hit:
        return "wechat_video"
    text = re.sub(r"<[^>]+>", "", hit.group(1)).strip()
    return text or "wechat_video"


def resolve(url: str, timeout: int = 20) -> tuple:
    """返回 (可下载直链, 标题)；解析不出来抛 ResolveError。"""
    page = _fetch(url, timeout)
    title = _title_of(page)

    # ① 页面里直接挂载的 <video src>
    hit = _VIDEO_TAG.search(page)
    if hit:
        return html_lib.unescape(hit.group(1)), title

    # ② video_iframe 的 data-src 指向播放器页，直链在播放器页里
    player_page = ""
    hit = _IFRAME.search(page)
    if hit:
        player_url = html_lib.unescape(hit.group(1))
        player_page = _fetch(player_url, timeout).replace("\\/", "/")
        for pattern in (_MPVIDEO, _JSON_URL):
            found = pattern.search(player_page)
            if found:
                return html_lib.unescape(found.group(1)), title

    # ③ 腾讯视频内嵌，交给下载引擎处理
    hit = _TENCENT.search(page)
    if hit:
        return hit.group(0), title

    # ④ 通用直链嗅探兜底
    # 加密流要排在兜底之前：页面里若混有别的直链，先下错内容比报错更糟
    if "wxv_" in page:
        raise ResolveError("该视频为加密流（wxv_），暂不支持")
    for candidate in (page, player_page):
        found = sniffer.find_media_url(candidate, url)
        if found:
            return found, title

    if "wxv_" in page or "wxv_" in player_page:
        raise ResolveError("该视频为加密流（wxv_），暂不支持")
    blocked = _BLOCKED.search(page) or _BLOCKED.search(player_page)
    if blocked and "js_content" not in page and "rich_media_content" not in page:
        raise ResolveError(
            "未能取到文章正文：微信要求完成人机验证，请在浏览器打开该文章后点「微信 Cookie」导入再试"
        )
    if "rich_media_content" not in page and "js_content" not in page:
        raise ResolveError(
            "未能取到文章正文（文章可能已删除，或需要人机验证），请导入微信 Cookie 后重试"
        )
    raise ResolveError("未在文章中找到可下载的视频")
