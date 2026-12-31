"""Task 5 测试：B 站扫码登录与画质表达式。"""

from src.core import cookies, paths
from src.dl import bili


def test_format_selector_caps_height():
    sel = bili.format_selector(1080)
    assert "height<=1080" in sel and "bv*" in sel and "ba" in sel


def test_format_selector_keeps_fallback_for_insufficient_privilege():
    assert bili.format_selector(2160).endswith("/bv*+ba/b")


def test_poll_maps_wait_code(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "appdata_dir", lambda: tmp_path)
    monkeypatch.setattr(
        bili, "_get_json", lambda url, params=None, timeout=10: {"data": {"code": 86101}}
    )
    status, pairs = bili.poll_qr("k")
    assert status == "wait" and pairs == {}


def test_poll_maps_success_and_reads_cookies(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "appdata_dir", lambda: tmp_path)
    fake = {"data": {"code": 0, "url": "https://x/?SESSDATA=s1&bili_jct=j1&DedeUserID=42"}}
    monkeypatch.setattr(bili, "_get_json", lambda url, params=None, timeout=10: fake)
    status, pairs = bili.poll_qr("k")
    assert status == "success"
    assert pairs["SESSDATA"] == "s1" and pairs["bili_jct"] == "j1"
    assert cookies.load_cookies("bilibili")["SESSDATA"] == "s1"


def test_verify_login_false_when_cookie_expired(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "appdata_dir", lambda: tmp_path)
    cookies.save_cookies("bilibili", {"SESSDATA": "old"})
    monkeypatch.setattr(
        bili, "_nav_json", lambda header, timeout=10: {"data": {"isLogin": False}}
    )
    assert bili.verify_login() is False


def test_verify_login_true_when_cookie_valid(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "appdata_dir", lambda: tmp_path)
    cookies.save_cookies("bilibili", {"SESSDATA": "new"})
    monkeypatch.setattr(
        bili, "_nav_json", lambda header, timeout=10: {"data": {"isLogin": True}}
    )
    assert bili.verify_login() is True


def test_verify_login_false_without_cookie(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "appdata_dir", lambda: tmp_path)
    assert bili.verify_login() is False
