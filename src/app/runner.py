"""任务队列与工作线程：串行执行下载任务，通过事件队列回传界面。"""

import os
import queue
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path

from ..core.config import AppConfig
from ..dl import cctv, wechat

MIN_FREE_BYTES = 200 * 1024 * 1024
COOKIE_SITE = "bilibili"
# 失败任务需要清理的中间文件后缀
FRAGMENT_SUFFIXES = (".part", ".m4a", ".m4s", ".webm", ".ts", ".ytdl")


def _ensure_dir_writable(directory: str) -> None:
    """真实写一次探测文件：Windows 上 os.access 对只读目录并不可靠。"""
    try:
        os.makedirs(directory, exist_ok=True)
        probe = Path(directory) / (".video_dl_probe_%d" % os.getpid())
        probe.write_bytes(b"")
        probe.unlink()
    except OSError as exc:
        raise RuntimeError("下载目录不可写，请更换目录") from exc


@dataclass
class TaskItem:
    url: str
    title: str = ""
    status: str = "queued"
    progress: float = 0.0
    saved_path: str = ""
    error: str = ""


class TaskRunner:
    def __init__(self, engine, config: AppConfig, events: "queue.Queue"):
        self.engine = engine
        self.config = config
        self.events = events
        self.tasks = []
        self._queue = queue.Queue()
        self._next_id = 1
        self._thread = None
        self._stop = threading.Event()

    def submit(self, url: str) -> int:
        tid = self._next_id
        self._next_id += 1
        item = TaskItem(url=url)
        self.tasks.append(item)
        self._queue.put((tid, item))
        return tid

    def run_once(self) -> bool:
        """同步执行一个任务（供测试与线程循环共用）。"""
        try:
            tid, item = self._queue.get_nowait()
        except queue.Empty:
            return False
        self._execute(tid, item)
        return True

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            if not self.run_once():
                self.events.put(("idle", 0, ""))
                self._stop.wait(0.3)

    def _execute(self, tid: int, item: TaskItem) -> None:
        outdir = self.config.download_dir
        try:
            item.status = "probing"
            extra = {}
            if wechat.is_wechat_url(item.url):
                target_url, title = wechat.resolve(item.url)
                item.title = title
                extra = {"title_hint": title}
            elif cctv.is_cctv_url(item.url):
                # 央视页面自带画质只有 270P，走官方接口取最高码率直链
                target_url, title, _height = cctv.resolve(item.url, self.config.max_height)
                item.title = title
                extra = {"force_generic": True, "title_hint": title}
            else:
                info = self.engine.probe(item.url, COOKIE_SITE)
                item.title = info.title
                target_url = item.url
            self.events.put(("title", tid, item.title))

            _ensure_dir_writable(outdir)
            if shutil.disk_usage(outdir).free < MIN_FREE_BYTES:
                raise RuntimeError("磁盘剩余空间不足 200MB，请清理后重试")

            item.status = "running"
            before = set(os.listdir(outdir))
            try:
                saved = self.engine.download(
                    target_url,
                    outdir,
                    self.config.max_height,
                    COOKIE_SITE,
                    lambda pct: self._on_progress(tid, item, pct),
                    **extra,
                )
            except Exception:
                self._cleanup(outdir, before)
                raise
            item.saved_path = saved or ""
            item.progress = 1.0
            item.status = "done"
            self.events.put(("done", tid, item.saved_path))
        except Exception as exc:  # noqa: BLE001 - 单任务失败不中断队列
            item.status = "failed"
            item.error = str(exc) or "下载失败"
            self.events.put(("error", tid, item.error))

    def _on_progress(self, tid: int, item: TaskItem, pct: float) -> None:
        item.progress = float(pct)
        self.events.put(("progress", tid, item.progress))

    @staticmethod
    def _cleanup(outdir: str, before: set) -> None:
        """清掉本次失败任务新产生的中间文件，避免用户拷走无法播放的碎片。"""
        try:
            for name in set(os.listdir(outdir)) - before:
                if name.lower().endswith(FRAGMENT_SUFFIXES):
                    try:
                        os.remove(os.path.join(outdir, name))
                    except OSError:
                        pass
        except OSError:
            pass
