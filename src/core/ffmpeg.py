"""ffmpeg 定位与 mp4 faststart 封装。"""

import os
import subprocess
from pathlib import Path

from . import paths

_CREATE_NO_WINDOW = 0x08000000


def ffmpeg_exe() -> Path:
    return paths.ffmpeg_dir() / "ffmpeg.exe"


def ensure_available() -> Path:
    exe = ffmpeg_exe()
    if not exe.exists():
        raise RuntimeError("未找到 ffmpeg，请先运行 scripts\\fetch_ffmpeg.ps1 下载")
    return exe


def faststart(path: str) -> str:
    """把 moov 挪到文件头，老播放器与投屏盒子更兼容；失败时保留原文件。"""
    source = Path(path)
    if not source.exists():
        return path
    try:
        exe = ensure_available()
    except RuntimeError:
        return path
    tmp = source.with_name(source.stem + ".faststart" + source.suffix)
    command = [
        str(exe), "-y", "-loglevel", "error", "-i", str(source),
        "-c", "copy", "-movflags", "+faststart", str(tmp),
    ]
    try:
        subprocess.run(
            command, check=True, timeout=600, creationflags=_CREATE_NO_WINDOW
        )
    except (subprocess.SubprocessError, OSError):
        if tmp.exists():
            tmp.unlink()
        return path
    os.replace(tmp, source)
    return str(source)
