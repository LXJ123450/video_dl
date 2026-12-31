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


def test_encrypted_stream_wins_over_sniffer(monkeypatch):
    """加密流页面里即便混有直链，也必须先提示不支持，不能下载错的东西。"""
    html = '<script>var v="https://cdn.x.com/a.mp4"; var t="wxv_abc"</script>'
    monkeypatch.setattr(wechat, "_fetch", lambda url, timeout=20: html)
    try:
        wechat.resolve("https://mp.weixin.qq.com/s/AbCdEf")
        raise AssertionError("应抛 ResolveError")
    except wechat.ResolveError as exc:
        assert "加密" in str(exc) or "暂不支持" in str(exc)


def test_blocked_page_reports_body_missing(monkeypatch):
    """微信风控/文章删除时返回的页面没有正文，错误提示要说清是正文没取到。"""
    html = "<html><head><title>微信公众平台</title></head><body>环境异常</body></html>"
    monkeypatch.setattr(wechat, "_fetch", lambda url, timeout=20: html)
    try:
        wechat.resolve("https://mp.weixin.qq.com/s/AbCdEf")
        raise AssertionError("应抛 ResolveError")
    except wechat.ResolveError as exc:
        assert "正文" in str(exc)
        assert "Cookie" in str(exc) or "验证" in str(exc)


def test_verify_captcha_page_asks_for_cookie(monkeypatch):
    """微信风控返回验证码页（secitptpage / TCaptcha）时，要明确提示导入 Cookie。"""
    html = (
        '<html><head><script src="https://captcha.gtimg.com/TCaptcha.js"></script>'
        "</head><body>请完成验证</body></html>"
    )
    monkeypatch.setattr(wechat, "_fetch", lambda url, timeout=20: html)
    try:
        wechat.resolve("https://mp.weixin.qq.com/s/AbCdEf")
        raise AssertionError("应抛 ResolveError")
    except wechat.ResolveError as exc:
        assert "验证" in str(exc)
        assert "Cookie" in str(exc)


def test_fetch_sends_imported_cookie(monkeypatch):
    """导入的 Cookie 要带在请求头上，同时带上公众号 Referer。"""
    seen = {}

    class FakeResp:
        status_code = 200
        text = "<html></html>"

    def fake_get(url, timeout=None, headers=None):
        seen.update(headers or {})
        return FakeResp()

    monkeypatch.setattr(wechat.cookies, "load_cookies", lambda site: {"wxuin": "123"})
    monkeypatch.setattr(wechat.requests, "get", fake_get)
    wechat._fetch("https://mp.weixin.qq.com/s/AbCdEf")
    assert seen["Cookie"] == "wxuin=123"
    assert seen["Referer"].startswith("https://mp.weixin.qq.com")
