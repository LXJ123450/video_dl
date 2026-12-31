# 视频下载器（video_dl）

给内网投屏用的桌面小工具：在联网的 Windows PC 上粘一个视频链接，下载成本地 mp4，再用 U 盘拷到不能上网的内网电脑播放。

## 支持的站点

- **B 站**：支持二维码扫码登录，按账号权限下载 1080P / 1080P+ / 1080P60 / 4K（大会员）
- **微信公众号**：图文正文里的视频；被微信要求人机验证时，点「微信 Cookie」导入浏览器 Cookie 即可
- **央视网**：走央视官方接口取最高码率（实测新闻类节目最高 1280x720），不是页面默认的 270P
- **其他站点**：由 yt-dlp 内核覆盖

## 使用

1. 双击 `video_dl.exe`
2. 粘贴视频链接 → 选择画质 → 点「下载」
3. 到下载目录取 mp4 文件，拷到 U 盘

清晰度受账号权限限制：未登录 B 站最高 480P/720P，点「B 站登录」用手机扫码后可按大会员权限取 1080P / 1080P+ / 4K。登录态保存在 `%APPDATA%\video_dl\cookies\bilibili.txt`，不会上传到任何地方。

## 常见问题

| 现象 | 原因与处理 |
|---|---|
| 提示「B 站登录态已失效，请重新扫码登录」 | Cookie 过期，重新点「B 站登录」扫码即可 |
| 提示「该视频为加密流（wxv_），暂不支持」 | 公众号里个别视频使用加密流，本工具不处理 |
| 提示「未能取到文章正文：微信要求完成人机验证」 | 微信按 IP 风控，先在浏览器打开该文章完成验证，再把请求头里的 Cookie 粘到「微信 Cookie」 |
| 提示「未在文章中找到可下载的视频」 | 文章正文里没有内嵌视频，或页面需要微信内打开 |
| 央视视频只有 720P | 央视源本身最高就 1280x720（页面默认那档只有 270P），已取到最高档 |
| 下载完不是 1080P | 该视频本身没有更高清版本，或账号无权限；画质下拉可选「最高可用」 |
| Defender 报毒 / 拦截 | PyInstaller 单文件包常被启发式误报，添加信任即可；也可用源码运行 |
| 提示未找到 ffmpeg | 源码运行时先执行 `scripts\fetch_ffmpeg.ps1`；打包版已内置 |

不支持：视频号（channels）、直播录制、DRM 破解、合集整季批量下载。

## 开发者

```powershell
powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1      # 建 venv 装依赖
powershell -ExecutionPolicy Bypass -File scripts\fetch_ffmpeg.ps1   # 下载 ffmpeg 到 vendor\ffmpeg
powershell -ExecutionPolicy Bypass -File scripts\build.ps1          # 打包成 dist\video_dl.exe
.\.venv\Scripts\python -m pytest tests -v                           # 跑单元测试
.\.venv\Scripts\python -m src.main                                  # 源码方式启动界面
```

设计与实现计划见 `docs/specs/` 与 `docs/plans/`，验收记录见 `docs/plans/2026-12-31-acceptance.md`。

`vendor/ffmpeg/` 与 `dist/` 均被 `.gitignore` 忽略，换机器后按上面命令重新获取/构建即可。
