"""yt-dlp 下载引擎封装：探测、下载、进度回调与人话错误。"""

import re
from dataclasses import dataclass
from pathlib import Path

import yt_dlp

from ..core import cookies, ffmpeg as ffmpeg_tool, naming, paths
from . import bili

_FRAGMENT_SUFFIX = re.compile(r"\.f\d+\.[a-z0-9]+$", re.I)


@dataclass
class VideoInfo:
    title: str
    duration: int
    heights: list
    site: str


class DownloadError(Exception):
    """引擎层异常，message 已是中文人话。"""


def friendly_error(exc: Exception) -> str:
    """把 yt-dlp 的英文异常翻成用户能看懂的一句话。"""
    text = str(exc) or ""
    low = text.lower()
    if "sessdata" in low or "login" in low or "登录" in text:
        return "B 站登录态已失效，请重新扫码登录"
    if "403" in text or "风控" in text or "risk" in low:
        return "站点拒绝了本次请求，请稍后重试或更换网络"
    if "private" in low or "会员" in text or "premium" in low or "vip" in low:
        return "该视频需要会员或已设为私密，当前账号无权限"
    return text or "下载失败，原因未知"


class Engine:
    def __init__(self, ffmpeg_dir=None):
        self.ffmpeg_dir = Path(ffmpeg_dir) if ffmpeg_dir else paths.ffmpeg_dir()

    def _options(
        self,
        outdir: str,
        max_height: int,
        cookie_site,
        hook,
        force_generic: bool = False,
        title_hint: str = None,
    ) -> dict:
        opts = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "playlist_items": "1",
            "socket_timeout": 20,
            "retries": 2,
            "format": bili.format_selector(max_height),
            "outtmpl": naming.build_outtmpl(outdir),
            "merge_output_format": "mp4",
            "postprocessors": [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}],
            "progress_hooks": [hook],
        }
        if title_hint:
            # 直链下载时 yt-dlp 拿不到标题，用上层解析出的节目标题命名
            safe = naming.sanitize_filename(title_hint).replace("%", "%%")
            opts["outtmpl"] = str(Path(outdir) / ("%s.%%(ext)s" % safe))
        if force_generic:
            # 直链（m3u8/mp4）必须走通用解析器，否则会被站点专用解析器抢走并报错
            opts["force_generic_extractor"] = True
        if self.ffmpeg_dir.exists():
            opts["ffmpeg_location"] = str(self.ffmpeg_dir)
        if cookie_site and cookies.has_cookies(cookie_site):
            opts["cookiefile"] = str(cookies.cookie_file(cookie_site))
        return opts

    def probe(self, url: str, cookie_site: str = None) -> VideoInfo:
        """探测标题与可选画质，不落盘。"""
        opts = self._options(str(paths.default_download_dir()), 2160, cookie_site, lambda _p: None)
        opts.pop("outtmpl", None)
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False) or {}
        except Exception as exc:  # noqa: BLE001 - 统一翻译成中文提示
            raise DownloadError(friendly_error(exc)) from exc
        if info.get("_type") == "playlist":
            # 合集 / 多 P / UP 主空间：只认第一个条目，绝不整列表展开
            entries = [entry for entry in (info.get("entries") or []) if entry]
            info = entries[0] if entries else {}
        heights = sorted(
            {int(f["height"]) for f in (info.get("formats") or []) if f.get("height")},
            reverse=True,
        )
        return VideoInfo(
            title=info.get("title") or "未命名视频",
            duration=int(info.get("duration") or 0),
            heights=heights,
            site=info.get("extractor_key") or "",
        )

    def download(
        self,
        url: str,
        outdir: str,
        max_height: int,
        cookie_site: str,
        on_progress,
        force_generic: bool = False,
        title_hint: str = None,
    ) -> str:
        """下载并合并为 mp4，返回落盘路径；失败抛 DownloadError。"""
        finished = {"path": ""}

        def hook(payload):
            status = payload.get("status")
            if status == "downloading":
                total = (
                    payload.get("total_bytes")
                    or payload.get("total_bytes_estimate")
                    or payload.get("total_estimate")
                    or 0
                )
                done = payload.get("downloaded_bytes") or 0
                if total:
                    on_progress(max(0.0, min(1.0, float(done) / float(total))))
            elif status == "finished":
                finished["path"] = payload.get("filename") or ""
                on_progress(1.0)

        opts = self._options(
            outdir, max_height, cookie_site, hook, force_generic=force_generic, title_hint=title_hint
        )
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
        except Exception as exc:  # noqa: BLE001
            raise DownloadError(friendly_error(exc)) from exc
        path = finished["path"]
        if not path:
            return path
        resolved = Path(path)
        if resolved.suffix.lower() == ".mp4" and resolved.exists():
            return _finalize(resolved)
        # 分 P/音轨中间文件形如「标题 [id].f30280.m4a」，合并结果在同名 .mp4
        base = _FRAGMENT_SUFFIX.sub("", resolved.name)
        for candidate in (resolved.with_name(base + ".mp4"), resolved.with_suffix(".mp4")):
            if candidate.exists():
                return _finalize(candidate)
        return _finalize(resolved)


def _finalize(path: Path) -> str:
    """给成品做 faststart（moov 前置），失败不影响交付。"""
    try:
        return ffmpeg_tool.faststart(str(path))
    except Exception:  # noqa: BLE001 - 兼容性优化，失败不阻断
        return str(path)
