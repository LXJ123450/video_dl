# 验收记录（2026-12-31）

对照设计文档第 10 节 A1–A8 逐条验证。

| 编号 | 验收项 | 结果 | 证据 |
|---|---|---|---|
| A1 | 双击 exe 能开窗，无需安装 | **通过** | `dist\video_dl.exe`（52.4 MB）启动后进程存活 9 秒；源码级界面冒烟 `MainWindow` 创建 + `update()` 通过（输出 `gui-ok`） |
| A2 | 未登录下 B 站视频可下载并播放 | **通过** | 真实下载 `https://www.bilibili.com/video/BV1GJ411x7h7`（480P），产出 `【官方 MV】... [BV1GJ411x7h7].mp4` 10.3 MB，ffmpeg faststart 成功 |
| A3 | 扫码登录后能拿到 1080P 及以上 | **待人工验证** | 探测接口在未登录状态下已列出 `[1080, 720, 480, 360]`；实际高位下载需扫码，留给使用者操作 |
| A4 | 公众号图文视频可下载 | **部分通过，待 Cookie 复测** | 真实链接被微信按 IP 风控（返回 `secitptpage/verify.html` 验证码页）。已实现「微信 Cookie」导入入口与请求头注入，缺少可用 Cookie 无法完成实网验证 |
| A5 | 央视节目页可下载 | **通过** | 6 个节目页（tv/v.cctv.com）全部解析出 720P 档；实下载 `[视频]国家主席习近平发表二〇二七年新年贺词.mp4` 183.9 MB / 11:47 / 1280x720 + AAC |
| A6 | 无效链接给出人话提示，不崩溃 | **通过** | 界面层拦截非 http(s) 输入并弹提示；引擎层 `friendly_error` 覆盖登录失效/403/私密三类，单测通过 |
| A7 | 下载目录无 `.ts`/`.m4s`/`.webm` 残留 | **通过** | `.tmp\dl` 实测仅剩合并后的 `.mp4`，中间音轨 `f30280.m4a` 已被清理 |
| A8 | 仓库不含 Cookie、日志、exe、venv | **通过** | `git ls-files` 无 `*.txt` 凭据、`*.log`、`dist/`、`vendor/`、`.venv` 条目 |

## 单元测试

```
.\.venv\Scripts\python.exe -m pytest tests -q
56 passed
```

## 代码审查修复（第二轮）

独立审查者发现的问题已修，每条都先写失败测试再改实现：

| # | 问题 | 修复 | 回归测试 |
|---|---|---|---|
| 1 | `noplaylist` 对纯 playlist 提取器无效，粘合集/UP 主空间会整列表下载 | 加 `playlist_items=1`；`probe` 遇 `_type=playlist` 只取第一条 | `test_download_opts_limit_playlist_items`、`test_probe_takes_first_entry_of_playlist` |
| 2 | Cookie 文件存在即视为已登录，过期后静默给 480P，界面也不显示登录状态 | 新增 `bili.verify_login()` 走 nav 接口校验；界面常驻显示「B 站：未登录/校验中/已登录/登录态已失效」 | `test_verify_login_false_when_cookie_expired` 等 3 条 |
| 3 | 进度用的是不存在的 `total_estimate` 键，HLS/公众号永远 0% | 改为 `total_bytes → total_bytes_estimate → total_estimate` 依次回退 | `test_progress_uses_total_bytes_estimate` |
| 4 | Windows 上 `os.access(W_OK)` 对只读目录返回 True，预检形同虚设 | 改为真实写一个探测文件再删除，失败抛中文错误 | `test_unwritable_dir_reports_chinese_error`（用同名文件占位目录） |
| 5 | 加密流判断排在嗅探兜底之后，页面混有直链时会下错内容 | 把 `wxv_` 判定提到兜底之前 | `test_encrypted_stream_wins_over_sniffer` |
| 6 | 扫码轮询在 Tk 主线程同步发请求，弱网时窗口假死 | 轮询与取二维码都挪到工作线程，结果经 queue 回主线程 | 手工冒烟 `gui-ok` |
| 7 | 下载失败后残留 `.part` / 音轨分片，用户会拷走坏文件 | 失败时按「下载前快照」清理本次新增的中间文件 | `test_failed_download_cleans_fragments` |

**Deferred（记录在案，未改）**：`naming.sanitize_filename` 目前无调用方（落盘名由 yt-dlp 清洗）；配置里的 `concurrent`/`retries` 尚未接线；关窗时只置停止位、未 `join` 工作线程。

## 本次发现的 BUG

| # | 现象 | 根因 | 修复 |
|---|---|---|---|
| 1 | 真实下载返回的保存路径指向音轨分片 `标题 [id].f30280.m4a`，而磁盘上实际产出的是合并后的 `.mp4` | yt-dlp 最后一次 `finished` 回调上报的是最后完成的音轨，不是合并结果 | `engine.download` 增加分片后缀剥离与同名 `.mp4` 回查，并补回归测试 `test_download_returns_merged_mp4_when_hook_reports_stream_fragment`（先 RED 后 GREEN） |

## 第三轮：央视高清与公众号 Cookie

| # | 问题 | 处理 | 证据 |
|---|---|---|---|
| 1 | 央视视频只有 270P | 新增 `src/dl/cctv.py`：页面取 `guid` → 官方 `vdn` 接口 → `hls_h5e_url` 主播放列表按 `RESOLUTION` 选最高档（≤ 界面画质上限）→ 直链交给引擎 | 6 个节目页全为 720P；主播放列表只有 `480x270 / 640x360 / 1280x720` 三档，央视源最高即 720P |
| 2 | 央视直链被 yt-dlp 的 CCTV 解析器抢走并报 `Unable to extract video id` | 引擎新增 `force_generic=True`（直链强制走通用解析器）与 `title_hint`（用节目标题命名落盘文件） | `test_download_direct_stream_uses_generic_and_title_hint` |
| 3 | 公众号文章报「未能取到文章正文」 | 识别微信风控页（`secitptpage` / `TCaptcha` / 环境异常），提示导入 Cookie；`_fetch` 带 `Cookie` + `Referer` | 真实链接现提示「微信要求完成人机验证…点「微信 Cookie」导入」 |
| 4 | 无法让工具带上浏览器登录态 | 新增「微信 Cookie」导入窗口：粘贴整段 Cookie → 解析成键值对 → 存 `%APPDATA%\video_dl\cookies\wechat.txt` | `test_parse_cookie_header_from_browser_paste`、`test_fetch_sends_imported_cookie` |

## 待使用者补测（需要登录态与真实链接）

1. A3：点「B 站登录」扫码 → 下载同一视频 → 确认清晰度 ≥1080P
2. A4：在浏览器打开被风控的公众号文章完成验证 → 复制请求头 Cookie → 点「微信 Cookie」粘贴保存 → 重新下载
3. 央视已实测通过；如需 1080P 请确认具体节目本身是否有 1080 源（新闻类节目最高 720P）
