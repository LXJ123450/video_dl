"""Task 2 测试：路径解析与配置读写。"""

from src.core import config, paths


def test_save_then_load_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "appdata_dir", lambda: tmp_path)
    cfg = config.AppConfig(download_dir=str(tmp_path / "out"), max_height=2160)
    config.save_config(cfg)
    loaded = config.load_config()
    assert loaded.max_height == 2160
    assert loaded.download_dir == str(tmp_path / "out")


def test_load_missing_file_returns_default(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "appdata_dir", lambda: tmp_path)
    cfg = config.load_config()
    assert cfg.max_height == 1080
    assert cfg.concurrent == 1


def test_load_broken_json_returns_default(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "appdata_dir", lambda: tmp_path)
    (tmp_path / "config.json").write_text("{ 这不是 JSON", encoding="utf-8")
    cfg = config.load_config()
    assert cfg.max_height == 1080
    assert cfg.download_dir


def test_paths_resource_and_defaults():
    assert paths.default_download_dir().name == "video_dl"
    assert paths.ffmpeg_dir().name == "ffmpeg"
    assert paths.appdata_dir().name == "video_dl"
