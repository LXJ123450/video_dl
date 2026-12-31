"""Task 6 测试：yt-dlp 引擎封装（全部打桩，不联网）。"""

from src.dl import engine


class FakeYDL:
    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def extract_info(self, url, download=False):
        return {
            "title": "测试视频",
            "duration": 61,
            "extractor_key": "BiliBili",
            "formats": [{"height": 480}, {"height": 1080}, {"height": None}],
        }

    def download(self, urls):
        hook = self.opts["progress_hooks"][0]
        hook({"status": "downloading", "downloaded_bytes": 5, "total_bytes": 10})
        hook({"status": "finished", "filename": "C:/x/a.mp4"})
        return 0


def test_probe_returns_heights(monkeypatch):
    monkeypatch.setattr(engine.yt_dlp, "YoutubeDL", FakeYDL)
    info = engine.Engine().probe("https://www.bilibili.com/video/BV1xx")
    assert info.title == "测试视频"
    assert 1080 in info.heights
    assert info.site == "BiliBili"


def test_download_reports_progress_and_returns_path(monkeypatch, tmp_path):
    monkeypatch.setattr(engine.yt_dlp, "YoutubeDL", FakeYDL)
    seen = []
    path = engine.Engine().download("https://x", str(tmp_path), 1080, None, seen.append)
    assert path.endswith("a.mp4")
    assert seen[0] == 0.5 and seen[-1] == 1.0


def test_download_opts_disable_playlist(monkeypatch, tmp_path):
    captured = {}

    class SpyYDL(FakeYDL):
        def __init__(self, opts):
            captured.update(opts)
            super().__init__(opts)

    monkeypatch.setattr(engine.yt_dlp, "YoutubeDL", SpyYDL)
    engine.Engine().download("https://x", str(tmp_path), 1080, None, lambda p: None)
    assert captured["noplaylist"] is True
    assert captured["merge_output_format"] == "mp4"


def test_friendly_error_explains_expired_login():
    exc = Exception("ERROR: [BiliBili] need login / SESSDATA expired")
    assert "重新扫码" in engine.friendly_error(exc)


def test_friendly_error_passthrough_unknown():
    assert "奇怪的错误" in engine.friendly_error(Exception("奇怪的错误"))


def test_download_returns_merged_mp4_when_hook_reports_stream_fragment(monkeypatch, tmp_path):
    merged = tmp_path / "标题 [BV1].mp4"
    merged.write_bytes(b"x")

    class FragmentYDL(FakeYDL):
        def download(self, urls):
            hook = self.opts["progress_hooks"][0]
            hook({"status": "finished", "filename": str(tmp_path / "标题 [BV1].f30280.m4a")})
            return 0

    monkeypatch.setattr(engine.yt_dlp, "YoutubeDL", FragmentYDL)
    path = engine.Engine().download("https://x", str(tmp_path), 480, None, lambda p: None)
    assert path == str(merged)


def test_download_opts_limit_playlist_items(monkeypatch, tmp_path):
    captured = {}

    class SpyYDL(FakeYDL):
        def __init__(self, opts):
            captured.update(opts)
            super().__init__(opts)

    monkeypatch.setattr(engine.yt_dlp, "YoutubeDL", SpyYDL)
    engine.Engine().download("https://x", str(tmp_path), 1080, None, lambda p: None)
    assert captured["playlist_items"] == "1"


def test_probe_takes_first_entry_of_playlist(monkeypatch):
    class PlaylistYDL(FakeYDL):
        def extract_info(self, url, download=False):
            return {
                "_type": "playlist",
                "entries": [
                    {"title": "第一集", "duration": 10, "extractor_key": "BiliBili",
                     "formats": [{"height": 1080}]},
                    {"title": "第二集", "duration": 10, "extractor_key": "BiliBili",
                     "formats": [{"height": 1080}]},
                ],
            }

    monkeypatch.setattr(engine.yt_dlp, "YoutubeDL", PlaylistYDL)
    info = engine.Engine().probe("https://space.bilibili.com/1/video")
    assert info.title == "第一集"


def test_download_direct_stream_uses_generic_and_title_hint(monkeypatch, tmp_path):
    """央视/公众号拿到的是直链，必须强制走通用解析器，并用节目标题命名文件。"""
    captured = {}

    class SpyYDL(FakeYDL):
        def __init__(self, opts):
            captured.update(opts)
            super().__init__(opts)

    monkeypatch.setattr(engine.yt_dlp, "YoutubeDL", SpyYDL)
    engine.Engine().download(
        "https://x/2000.m3u8",
        str(tmp_path),
        1080,
        None,
        lambda p: None,
        force_generic=True,
        title_hint="新闻联播 20261231",
    )
    assert captured["force_generic_extractor"] is True
    assert "新闻联播 20261231" in captured["outtmpl"]
    assert captured["outtmpl"].endswith(".%(ext)s")


def test_download_title_hint_keeps_percent_literal(monkeypatch, tmp_path):
    """标题里带 % 时必须转义，否则 yt-dlp 模板会解析失败。"""
    captured = {}

    class SpyYDL(FakeYDL):
        def __init__(self, opts):
            captured.update(opts)
            super().__init__(opts)

    monkeypatch.setattr(engine.yt_dlp, "YoutubeDL", SpyYDL)
    engine.Engine().download(
        "https://x/a.m3u8", str(tmp_path), 1080, None, lambda p: None, title_hint="涨了100%"
    )
    assert "涨了100%%" in captured["outtmpl"]


def test_progress_uses_total_bytes_estimate(monkeypatch, tmp_path):
    class EstimateYDL(FakeYDL):
        def download(self, urls):
            hook = self.opts["progress_hooks"][0]
            hook({"status": "downloading", "downloaded_bytes": 5, "total_bytes_estimate": 10})
            hook({"status": "finished", "filename": str(tmp_path / "a.mp4")})
            return 0

    monkeypatch.setattr(engine.yt_dlp, "YoutubeDL", EstimateYDL)
    seen = []
    engine.Engine().download("https://x", str(tmp_path), 480, None, seen.append)
    assert seen[0] == 0.5
