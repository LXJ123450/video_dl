# 网页视频下载器（video_dl）设计文档

- 日期：2026-12-31
- 状态：待审核
- 位置：`E:\Project\video_dl`（独立仓库 `LXJ123450/video_dl`，私有，首期仅本地）

---

## 1. 意图与背景

内网电脑不能上网，但需要它投屏。联网 PC 上要看的视频分散在 B 站、微信公众号图文、央视等站点，这些页面大多没有下载按钮。现有的做法只能是录屏或找第三方站点解析，画质损失、水印、广告都有。

这个工具要做的事只有一件：**在联网 PC 上粘一个链接，得到内网老机器能直接双击播放的 mp4**，然后用 U 盘拷过去。它不是一个"全站爬虫"，是"一次一个、投屏前临时取片"的小工具。

成功的样子：双击 exe，粘 B 站链接，选 1080P+，点下载，进度条走完，`D:\视频\video_dl\` 里出现一个能直接播的 mp4。

## 2. 目标

| 编号 | 目标 |
|---|---|
| G1 | 单文件 `video_dl.exe`，双击即用，不需要装 Python、ffmpeg，不需要改 PATH |
| G2 | B 站：内置二维码扫码登录，按账号权限取 1080P / 1080P+ / 1080P60 / 4K（大会员） |
| G3 | 微信公众号图文正文里的视频可下载，不需要登录 |
| G4 | 央视及其他主流站点由通用引擎覆盖，不额外开发 |
| G5 | 输出统一 mp4（H.264 + AAC，`+faststart`），内网老播放器/投屏盒子能直接读 |

## 3. 非目标

- 不做视频号（channels）、不做直播录制与回放抓取
- 不做批量订阅、自动追更、多 P 合集整季下载
- 不碰任何 DRM 解密、不绕过付费墙
- 不做转码压缩、剪辑、字幕烧录
- 不做内网传输（拷盘由用户手动完成）

## 4. 反目标（技术上跑通也算失败）

- Defender 常态化误杀，用户必须加白名单才能用
- 用户需要手工装依赖或改环境变量
- 下载完得到一堆 `.ts` / `.m4s` 分片或 `.webm`，内网机器打不开
- 为了跑通而关掉 TLS 校验，或把 Cookie 明文写进仓库和日志

## 5. 约束

- Windows 10/11 x64，Python 3.12.10（本机已有）
- 本机 PATH 无 ffmpeg、无 dotnet、无 gh CLI
- 首期只建本地 Git 仓库，远程仓库稍后由用户创建后补
- 所有网络请求必须设超时，TLS 校验必须开启
- 任何 Cookie / 凭据只存本机 `%APPDATA%\video_dl\`，不入库、不落日志
- 界面文案与代码注释用中文

## 6. 方案对比（已在对话中确认）

| 方案 | 说明 | 结论 |
|---|---|---|
| ① Python + yt-dlp 内核 + Tkinter 界面 + PyInstaller 单文件 | 引擎成熟，B 站/CCTV 直接复用；公众号自研解析；exe 70–90 MB | **采用** |
| ② Python + yt-dlp + PySide6 | 界面更好看，exe 150 MB+，打包与启动更重 | 否 |
| ③ Electron/Node + yt-dlp.exe 子进程 | 界面自由度最高，200 MB+，启动慢、误报多 | 否 |

选 ①：工具的核心价值在"粘链接出文件"，界面层将来可替换，内核不动。

## 7. 架构

```
video_dl/
├── .gitignore                  # 忽略自身 + 隐私/构建产物
├── README.md                   # 使用说明（用户视角）
├── requirements.txt
├── src/
│   ├── main.py                 # 入口：装配配置、启动窗口
│   ├── core/
│   │   ├── paths.py            # 打包/源码两种形态下的路径解析
│   │   ├── config.py           # 配置读写（JSON）
│   │   ├── naming.py           # 文件名清洗与 yt-dlp 模板
│   │   ├── cookies.py          # Netscape cookie 文件读写
│   │   └── ffmpeg.py           # ffmpeg 定位与合并校验
│   ├── dl/
│   │   ├── engine.py           # yt-dlp 封装：探测 + 下载 + 进度
│   │   ├── bili.py             # B 站扫码登录、画质表达式
│   │   ├── wechat.py           # 公众号视频解析
│   │   └── sniffer.py          # 通用直链嗅探（兜底）
│   └── app/
│       ├── runner.py           # 任务队列 + 工作线程 + 事件队列
│       ├── ui_main.py          # 主窗口
│       └── ui_login.py         # 扫码登录窗口
├── tests/
│   ├── fixtures/               # 静态 HTML 样本
│   └── test_*.py
├── scripts/
│   ├── bootstrap.ps1           # 建 venv、装依赖
│   ├── fetch_ffmpeg.ps1        # 下载 ffmpeg 到 vendor/ffmpeg
│   └── build.ps1               # PyInstaller 打包
├── vendor/ffmpeg/              # ffmpeg.exe / ffprobe.exe（忽略）
└── docs/                       # 本设计与计划
```

**数据流**

```
粘贴 URL → 判定站点 →（公众号）wechat.resolve 取直链
                     →（其他）engine.probe 取标题与可选画质
→ 用户选画质与目录 → runner 入队 → 工作线程调 engine.download
→ yt-dlp 下载分片 → ffmpeg 合并为 mp4 + faststart → 落盘
→ 事件回传界面（进度 / 完成 / 错误）
```

**线程模型**：主线程只跑 Tk；单个工作线程串行处理任务队列；两者通过 `queue.Queue` 传事件，界面用 `after(100)` 轮询取出。串行是刻意的——并发下载容易触发风控，也会把用户带宽占满。

## 8. 关键技术决策

| # | 决策 | 理由 |
|---|---|---|
| D1 | yt-dlp 以**库**方式调用，不启子进程 | 进度回调、错误类型、格式信息都能拿到结构化数据；单文件打包也不用再塞一个 exe |
| D2 | B 站登录用**官方二维码接口**，扫码后把 Cookie 写成本地 `cookies.txt` | 用户零门槛；比让用户从浏览器导出 Cookie 可靠；Cookie 只存本机 |
| D3 | 画质用 `height` 上限过滤 + 用户可调，默认 1080 | 4K 需要大会员，账号权限不足时自动降到可用最高档并提示，不报错 |
| D4 | 公众号采用三级解析：`<video src>` → `video_iframe[data-src]` 进 videoplayer 页取 mp4 → 腾讯视频内嵌交 yt-dlp | 覆盖图文里最常见的三种挂载方式 |
| D5 | 解析失败一律回落通用嗅探（正则找 m3u8/mp4 直链） | 站点改版时不至于整个工具不可用 |
| D6 | 输出统一 `merge_output_format=mp4` + ffmpeg `-movflags +faststart` | 内网老机器和投屏盒子对 moov 位置敏感 |
| D7 | ffmpeg 二进制随包分发，运行时解压到临时目录 | 本机无 ffmpeg，不能要求用户安装 |
| D8 | PyInstaller `--onefile --noconsole` + `--collect-submodules yt_dlp` | yt-dlp 的 extractor 是懒加载，不收集会在打包后报找不到提取器 |

## 9. 交付物

1. `E:\Project\video_dl\dist\video_dl.exe`（单文件）
2. 源码仓库（本地 Git，含 `.gitignore`、README、脚本）
3. `docs/plans/` 下的实现计划与测试清单

## 10. 验收标准

| 编号 | 验收项 | 判定 |
|---|---|---|
| A1 | 双击 exe 能开窗，无需任何安装 | 冷启动 < 8 秒 |
| A2 | 未登录状态下载 B 站视频，能拿到 480P/720P 并正常播放 | 文件可播 |
| A3 | 扫码登录后下载同一视频，能拿到 1080P 及以上 | ffprobe 报 height ≥ 1080 |
| A4 | 公众号图文视频下载成功 | 文件可播，时长与网页一致 |
| A5 | 央视某节目页可下载 | 文件可播 |
| A6 | 粘贴无效链接 / 已失效文章时给出人话提示，不崩溃 | 界面显示错误原因 |
| A7 | 下载目录里无 `.ts` / `.m4s` / `.webm` 残留 | 只有 mp4 |
| A8 | 仓库中不含 Cookie、日志、exe、venv | `git status` 干净 |

## 11. 留给实现阶段决定的事

- 窗口视觉细节（布局、字号、列宽）
- 是否记住上次选择的画质与目录（默认记住）
- 多任务列表的最大条数（默认不限制，但界面只显示最近 50 条）
- 失败重试次数（默认 2 次）
