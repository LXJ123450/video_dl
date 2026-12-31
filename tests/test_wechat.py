"""Task 8 测试：微信公众号视频解析。"""

from pathlib import Path

from src.dl import wechat

FIX = Path(__file__).parent / "fixtures"


def test_is_wechat_url():
    assert wechat.is_wechat_url("https://mp.weixin.qq.com/s/AbCdEf")
    assert not wechat.is_wechat_url("https://www.bilibili.com/video/BV1xx")


def test_resolve_from_iframe(monkeypatch):
    article = (FIX / "wechat_article.html").read_text(encoding="utf-8")
    player = (FIX / "wechat_player.html").read_text(encoding="utf-8")
    monkeypatch.setattr(
        wechat,
        "_fetch",
        lambda url, timeout=20: article if "videoplayer" not in url else player,
    )
    url, title = wechat.resolve("https://mp.weixin.qq.com/s/AbCdEf")
    assert url.startswith("https://mpvideo.qpic.cn/")
    assert title == "标题"


def test_resolve_raises_on_encrypted_stream(monkeypatch):
    monkeypatch.setattr(wechat, "_fetch", lambda url, timeout=20: "<html>wxv_ 加密</html>")
    try:
        wechat.resolve("https://mp.weixin.qq.com/s/AbCdEf")
        raise AssertionError("应抛 ResolveError")
    except wechat.ResolveError as exc:
        assert "加密" in str(exc) or "暂不支持" in str(exc)


def test_resolve_falls_back_to_sniffer(monkeypatch):
    html = '<div><script>var u={"url":"https://cdn.x.com/a.mp4"}</script></div>'
    monkeypatch.setattr(wechat, "_fetch", lambda url, timeout=20: html)
    url, _ = wechat.resolve("https://mp.weixin.qq.com/s/AbCdEf")
    assert url == "https://cdn.x.com/a.mp4"
