"""央视视频解析测试：走官方接口取最高码率，不联网。"""

from src.dl import cctv

PAGE = (
    "<html><head><title>《新闻联播》 20261231 19:00_央视网(cctv.com)</title></head>"
    '<body><script>var guid = "1b50d6aef2a5401a990c93008c2f7594";</script></body></html>'
)
MASTER = """#EXTM3U
#EXT-X-STREAM-INF:PROGRAM-ID=1, BANDWIDTH=460800, RESOLUTION=480x270
/asp/h5e/hls/450/0303000a/3/default/abc/450.m3u8
#EXT-X-STREAM-INF:PROGRAM-ID=1, BANDWIDTH=870400, RESOLUTION=640x360
/asp/h5e/hls/850/0303000a/3/default/abc/850.m3u8
#EXT-X-STREAM-INF:PROGRAM-ID=1, BANDWIDTH=2048000, RESOLUTION=1280x720
/asp/h5e/hls/2000/0303000a/3/default/abc/2000.m3u8
"""
API_JSON = {
    "title": "《新闻联播》 20261231 19:00",
    "manifest": {
        "hls_h5e_url": (
            "https://dh5ws01.v.cntv.cn/asp/h5e/hls/main/0303000a/3/default/abc/main.m3u8"
            "?maxbr=2048"
        )
    },
    "video": {},
}


def _stub(monkeypatch, api=None, page=PAGE, master=MASTER):
    monkeypatch.setattr(cctv, "_fetch", lambda url, timeout=20: page if "shtml" in url else master)
    monkeypatch.setattr(cctv, "_api", lambda guid, timeout=20: api or API_JSON)


def test_is_cctv_url():
    assert cctv.is_cctv_url("https://tv.cctv.com/2026/12/31/VIDExxx.shtml")
    assert cctv.is_cctv_url("https://v.cctv.com/2026/12/31/VIDExxx.shtml")
    assert not cctv.is_cctv_url("https://www.bilibili.com/video/BV1")


def test_resolve_picks_highest_quality(monkeypatch):
    _stub(monkeypatch)
    url, title, height = cctv.resolve("https://tv.cctv.com/2026/12/31/VIDExxx.shtml", 1080)
    assert url == "https://dh5ws01.v.cntv.cn/asp/h5e/hls/2000/0303000a/3/default/abc/2000.m3u8"
    assert height == 720
    assert title == "《新闻联播》 20261231 19:00"


def test_resolve_respects_quality_limit(monkeypatch):
    _stub(monkeypatch)
    url, _title, height = cctv.resolve("https://tv.cctv.com/2026/12/31/VIDExxx.shtml", 360)
    assert height == 360
    assert url.endswith("/850.m3u8")


def test_resolve_without_guid_reports_readable_error(monkeypatch):
    _stub(monkeypatch, page="<html><title>没有视频</title></html>")
    try:
        cctv.resolve("https://news.cctv.com/2026/12/31/ARTIxxx.shtml")
        raise AssertionError("应抛 ResolveError")
    except cctv.ResolveError as exc:
        assert "视频页" in str(exc) or "节目" in str(exc)


def test_live_page_reports_unsupported(monkeypatch):
    _stub(monkeypatch, page="<html>直播</html>")
    try:
        cctv.resolve("https://tv.cctv.com/live/CCTV1/index.shtml")
        raise AssertionError("应抛 ResolveError")
    except cctv.ResolveError as exc:
        assert "直播" in str(exc)


def test_missing_manifest_reports_offline(monkeypatch):
    _stub(monkeypatch, api={"title": "标题", "manifest": {}, "video": {}})
    try:
        cctv.resolve("https://tv.cctv.com/2026/12/31/VIDExxx.shtml")
        raise AssertionError("应抛 ResolveError")
    except cctv.ResolveError as exc:
        assert "播放地址" in str(exc) or "下架" in str(exc)
