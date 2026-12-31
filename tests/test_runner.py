"""Task 9 测试：任务队列与工作线程。"""

import queue
from pathlib import Path

from src.app import runner
from src.dl.engine import VideoInfo


class FakeEngine:
    def __init__(self):
        self.calls = []

    def probe(self, url, cookie_site=None):
        return VideoInfo("标题", 10, [1080], "BiliBili")

    def download(self, url, outdir, max_height, cookie_site, on_progress, **kwargs):
        self.calls.append((url, kwargs))
        on_progress(0.5)
        on_progress(1.0)
        return outdir + r"\a.mp4"


def test_submit_runs_task_and_emits_done(tmp_path):
    q = queue.Queue()
    cfg = runner.AppConfig(download_dir=str(tmp_path))
    task_runner = runner.TaskRunner(FakeEngine(), cfg, q)
    tid = task_runner.submit("https://www.bilibili.com/video/BV1")
    task_runner.run_once()
    kinds = [q.get(timeout=1)[0] for _ in range(q.qsize())]
    assert tid == 1
    assert "done" in kinds


def test_wechat_url_uses_resolver(monkeypatch, tmp_path):
    monkeypatch.setattr(
        runner.wechat,
        "resolve",
        lambda url, timeout=20: ("https://mpvideo.qpic.cn/a.mp4", "公众号标题"),
    )
    q = queue.Queue()
    task_runner = runner.TaskRunner(FakeEngine(), runner.AppConfig(str(tmp_path)), q)
    task_runner.submit("https://mp.weixin.qq.com/s/x")
    task_runner.run_once()
    assert task_runner.tasks[0].title == "公众号标题"


def test_cctv_url_uses_high_quality_stream(monkeypatch, tmp_path):
    """央视页面要走官方接口拿高码率直链，并按节目标题命名文件。"""
    seen = {}

    def fake_resolve(url, max_height=1080, timeout=20):
        seen["max_height"] = max_height
        return "https://dh5ws01.v.cntv.cn/2000.m3u8", "《新闻联播》 20261231 19:00", 720

    monkeypatch.setattr(runner.cctv, "resolve", fake_resolve)
    engine = FakeEngine()
    cfg = runner.AppConfig(str(tmp_path), max_height=1080)
    task_runner = runner.TaskRunner(engine, cfg, queue.Queue())
    task_runner.submit("https://tv.cctv.com/2026/12/31/VIDExxx.shtml")
    task_runner.run_once()
    target, kwargs = engine.calls[0]
    assert target.endswith("2000.m3u8")
    assert kwargs["force_generic"] is True
    assert kwargs["title_hint"] == "《新闻联播》 20261231 19:00"
    assert seen["max_height"] == 1080
    assert task_runner.tasks[0].title == "《新闻联播》 20261231 19:00"


def test_unwritable_dir_reports_chinese_error(tmp_path):
    """下载目录被一个同名文件占位时，必须给出中文错误而不是 WinError。"""
    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    q = queue.Queue()
    task_runner = runner.TaskRunner(FakeEngine(), runner.AppConfig(str(blocker / "sub")), q)
    task_runner.submit("https://www.bilibili.com/video/BV1")
    task_runner.run_once()
    events = [q.get(timeout=1) for _ in range(q.qsize())]
    errors = [e[2] for e in events if e[0] == "error"]
    assert errors and "目录" in errors[0]


def test_failed_download_cleans_fragments(tmp_path):
    """下载失败后不能残留 .part / 音轨分片，否则用户拷走的是坏文件。"""

    class FailingEngine(FakeEngine):
        def download(self, url, outdir, max_height, cookie_site, on_progress, **kwargs):
            (Path(outdir) / "v [BV1].f30280.m4a").write_bytes(b"x")
            (Path(outdir) / "v [BV1].mp4.part").write_bytes(b"x")
            raise RuntimeError("网络中断")

    q = queue.Queue()
    task_runner = runner.TaskRunner(FailingEngine(), runner.AppConfig(str(tmp_path)), q)
    task_runner.submit("https://www.bilibili.com/video/BV1")
    task_runner.run_once()
    leftover = [p.name for p in tmp_path.iterdir()]
    assert leftover == []
