"""Task 4 测试：本地 Cookie 存取。"""

from src.core import cookies, paths


def test_save_and_load_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "appdata_dir", lambda: tmp_path)
    cookies.save_cookies("bilibili", {"SESSDATA": "abc", "bili_jct": "def"})
    assert cookies.load_cookies("bilibili") == {"SESSDATA": "abc", "bili_jct": "def"}
    assert cookies.has_cookies("bilibili") is True


def test_missing_returns_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "appdata_dir", lambda: tmp_path)
    assert cookies.load_cookies("bilibili") == {}
    assert cookies.has_cookies("bilibili") is False


def test_file_is_netscape_format(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "appdata_dir", lambda: tmp_path)
    cookies.save_cookies("bilibili", {"SESSDATA": "abc"})
    text = cookies.cookie_file("bilibili").read_text(encoding="utf-8")
    assert "Netscape HTTP Cookie File" in text
    assert "\tSESSDATA\tabc" in text


def test_parse_cookie_header_from_browser_paste():
    """浏览器复制的 Cookie 是一整行，也允许换行粘贴，都要能拆成键值对。"""
    text = " wxuin=123; wwrt=abc=def;\n  ticket=xyz \n"
    assert cookies.parse_cookie_header(text) == {
        "wxuin": "123",
        "wwrt": "abc=def",
        "ticket": "xyz",
    }


def test_parse_cookie_header_ignores_garbage():
    assert cookies.parse_cookie_header("") == {}
    assert cookies.parse_cookie_header("没有等号的垃圾内容") == {}
