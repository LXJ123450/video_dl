"""Task 9 测试：任务队列与工作线程。"""

import queue

from src.app import runner
from src.dl.engine import VideoInfo


class FakeEngine:
    def probe(self, url, cookie_site=None):
        return VideoInfo("标题", 10, [1080], "BiliBili")

    def download(self, url, outdir, max_height, cookie_site, on_progress):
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


def test_unwritable_dir_reports_chinese_error(monkeypatch, tmp_path):
    monkeypatch.setattr(runner.os, "access", lambda p, m: False)
    q = queue.Queue()
    task_runner = runner.TaskRunner(FakeEngine(), runner.AppConfig(str(tmp_path)), q)
    task_runner.submit("https://www.bilibili.com/video/BV1")
    task_runner.run_once()
    events = [q.get(timeout=1) for _ in range(q.qsize())]
    errors = [e[2] for e in events if e[0] == "error"]
    assert errors and "目录" in errors[0]
