"""Task 7 测试：通用直链嗅探。"""

from src.dl import sniffer


def test_finds_mp4():
    html = '<script>var s={"url":"https:\\/\\/cdn.x.com\\/a.mp4"}</script>'
    assert sniffer.find_media_url(html, "https://x.com/p") == "https://cdn.x.com/a.mp4"


def test_finds_m3u8_before_mp4_and_resolves_relative():
    html = '<video src="/v/a.mp4"></video><a href="/v/b.m3u8">x</a>'
    assert sniffer.find_media_url(html, "https://x.com/p") == "https://x.com/v/b.m3u8"


def test_returns_none_when_nothing():
    assert sniffer.find_media_url("<html>hi</html>", "https://x.com") is None
