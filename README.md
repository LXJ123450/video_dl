# 视频下载器（video_dl）

给内网投屏用的桌面小工具：在联网的 Windows PC 上粘一个视频链接，下载成本地 mp4，再用 U 盘拷到不能上网的内网电脑播放。

## 支持的站点

- **B 站**：支持二维码扫码登录，按账号权限下载 1080P / 1080P+ / 1080P60 / 4K（大会员）
- **微信公众号**：图文正文里的视频（无需登录）
- **央视网及其他站点**：由 yt-dlp 内核覆盖

## 使用

1. 双击 `video_dl.exe`
2. 粘贴视频链接 → 选择画质 → 点「下载」
3. 到下载目录取 mp4 文件，拷到 U 盘

## 开发者

```powershell
powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1      # 建 venv 装依赖
powershell -ExecutionPolicy Bypass -File scripts\fetch_ffmpeg.ps1   # 下载 ffmpeg 到 vendor\ffmpeg
powershell -ExecutionPolicy Bypass -File scripts\build.ps1          # 打包成 dist\video_dl.exe
.\.venv\Scripts\python -m pytest tests -v                           # 跑单元测试
.\.venv\Scripts\python -m src.main                                  # 源码方式启动界面
```

设计与实现计划见 `docs/specs/` 与 `docs/plans/`。
