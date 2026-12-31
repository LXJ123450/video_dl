"""路径解析：同时兼容源码运行与 PyInstaller 单文件打包两种形态。"""

import os
import sys
from pathlib import Path

APP_NAME = "video_dl"


def appdata_dir() -> Path:
    """用户级数据目录：%APPDATA%\\video_dl，用于存放配置与 Cookie。"""
    base = os.environ.get("APPDATA") or str(Path.home())
    target = Path(base) / APP_NAME
    target.mkdir(parents=True, exist_ok=True)
    return target


def project_root() -> Path:
    """源码根目录（src/core/paths.py 往上两级）。"""
    return Path(__file__).resolve().parents[2]


def resource_path(rel: str) -> Path:
    """资源路径：打包后从 PyInstaller 解压目录取，源码运行时从项目根取。"""
    meipass = getattr(sys, "_MEIPASS", None)
    root = Path(meipass) if meipass else project_root()
    return root / rel


def ffmpeg_dir() -> Path:
    return resource_path("vendor/ffmpeg")


def default_download_dir() -> Path:
    return Path.home() / "Videos" / APP_NAME
