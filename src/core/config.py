"""应用配置读写：JSON 文件，位于 %APPDATA%\\video_dl\\config.json。"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from . import paths


@dataclass
class AppConfig:
    download_dir: str
    max_height: int = 1080
    concurrent: int = 1
    retries: int = 2


def config_file() -> Path:
    return paths.appdata_dir() / "config.json"


def _default() -> AppConfig:
    return AppConfig(download_dir=str(paths.default_download_dir()))


def load_config() -> AppConfig:
    """读取配置；文件缺失或损坏时返回默认配置，不抛异常。"""
    target = config_file()
    if not target.exists():
        return _default()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _default()
    if not isinstance(raw, dict):
        return _default()
    fallback = _default()
    try:
        return AppConfig(
            download_dir=str(raw.get("download_dir") or fallback.download_dir),
            max_height=int(raw.get("max_height", fallback.max_height)),
            concurrent=int(raw.get("concurrent", fallback.concurrent)),
            retries=int(raw.get("retries", fallback.retries)),
        )
    except (TypeError, ValueError):
        return fallback


def save_config(cfg: AppConfig) -> None:
    """原子写入：先写临时文件再替换，避免写一半损坏原配置。"""
    target = config_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(json.dumps(asdict(cfg), ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(target)
