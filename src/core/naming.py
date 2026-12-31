"""文件名清洗与 yt-dlp 输出模板。"""

import re
from pathlib import Path

# Windows 不允许出现在文件名中的字符
_ILLEGAL = re.compile(r'[\\/:*?"<>|\r\n\t]')


def sanitize_filename(name: str, max_len: int = 120) -> str:
    """把任意标题转成 Windows 可用的文件名，且不破坏扩展名预算。"""
    cleaned = _ILLEGAL.sub("_", (name or "").strip())
    cleaned = cleaned.strip(" .")
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].strip(" .")
    return cleaned or "video"


def build_outtmpl(outdir: str) -> str:
    """yt-dlp 输出模板：标题限长 100 字符，附视频 id 防重名。"""
    return str(Path(outdir) / "%(title).100s [%(id)s].%(ext)s")
