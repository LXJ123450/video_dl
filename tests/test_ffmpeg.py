"""Task 11 测试：ffmpeg 定位与 faststart 封装。"""

import pytest

from src.core import ffmpeg, paths


def test_missing_ffmpeg_raises_chinese_error(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "ffmpeg_dir", lambda: tmp_path)
    with pytest.raises(RuntimeError) as excinfo:
        ffmpeg.ensure_available()
    assert "ffmpeg" in str(excinfo.value)


def test_faststart_returns_original_when_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "ffmpeg_dir", lambda: tmp_path / "nope")
    assert ffmpeg.faststart(str(tmp_path / "missing.mp4")) == str(tmp_path / "missing.mp4")
