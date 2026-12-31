# 网页视频下载器（video_dl）实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 做出一个双击即用的单文件 `video_dl.exe`，把 B 站（含大会员 1080P+ 登录态）、微信公众号图文、央视等页面的视频下载成本地 mp4。

**Architecture:** Tkinter 单窗口界面 + 单工作线程串行任务队列；下载引擎用 yt-dlp 库（B 站/CCTV/通用站点），微信公众号与直链嗅探为自研解析器；ffmpeg 随包分发，负责分片合并与 mp4 `+faststart` 封装。

**Tech Stack:** Python 3.12 / yt-dlp / requests / qrcode[pil] / Tkinter(ttk) / pytest / PyInstaller

**Spec:** `docs/specs/2026-12-31-video-dl-design.md`

## Global Constraints

- 目标平台 Windows 10/11 x64；Python 3.12.10；依赖只允许出现在 `requirements.txt`
- 最终产物是单文件 `dist/video_dl.exe`（PyInstaller `--onefile --noconsole`）
- 所有网络请求必须设超时（连接 5s，读取 20s），TLS 校验必须开启，禁止 `verify=False`
- Cookie / 凭据只允许写入 `%APPDATA%\video_dl\`，禁止进入仓库、日志、界面报错文本
- 输出容器必须为 mp4（H.264 + AAC），必须带 `+faststart`
- `.gitignore` 必须忽略自身，以及 Cookie、日志、vendored 二进制、构建产物、虚拟环境
- 源码注释与界面文案使用中文
- 遇到站点解析失败，必须给出人话错误，不允许静默失败或崩溃

## Review Focus

1. 公众号正文视频是 `wxv_` 加密 m3u8 时，程序应明确提示"该视频为加密流，暂不支持"，而不是下载出一个 0 字节文件
2. B 站 SESSDATA 过期时，应在探测阶段就提示"登录态已失效，请重新扫码"，而不是静默下到 480P 让用户以为拿到了高清
3. 标题包含 `\/:*?"<>|`、超长（>200 字）或 emoji 时，落盘文件名必须合法且不截断扩展名
4. 目标 4K 但账号无大会员权限时，应降到可用最高档并提示，而不是报错或卡在 0%
5. 下载目录无写权限 / 磁盘空间不足时，应在开始下载前给出明确错误
6. 链接是 UP 主合集或多 P 视频页时，只能下载当前这一个视频，不允许整列表展开

---

### Task 1: 项目骨架与隐私防护

**Files:**
- Create: `.gitignore`, `requirements.txt`, `README.md`, `scripts/bootstrap.ps1`

**Interfaces:**
- Produces: 可用的 venv 与依赖，供后续所有任务执行 `pytest`

- [ ] **Step 1: 初始化仓库与目录骨架**

```powershell
cd E:\Project\video_dl
git init -b main
New-Item -ItemType Directory -Force src\core,src\dl,src\app,tests\fixtures,scripts,vendor\ffmpeg
```

- [ ] **Step 2: 写 `.gitignore`（必须包含自身）**

首行 `# 忽略本文件自身` 后写 `.gitignore`，再依次忽略：`%APPDATA%` 相关不入库无需写；`.venv/`、`__pycache__/`、`*.pyc`、`.pytest_cache/`、`dist/`、`build/`、`vendor/`、`*.spec`、`cookies*.txt`、`config.local.json`、`*.log`、`.tmp/`、`downloads/`、`docs/private/`、`.vscode/`、`.idea/`、`.trae/*`（保留 `!.trae/skills/`）、`Thumbs.db`、`.DS_Store`、`*.zip`、`*.7z`

- [ ] **Step 3: 验证忽略规则命中**

Run: `git check-ignore -v .gitignore .venv dist vendor cookie.txt`
Expected: 五行全部命中并显示规则来源

- [ ] **Step 4: 写 `requirements.txt` 与 `scripts/bootstrap.ps1`**

`requirements.txt` 四行：`yt-dlp>=2024.12.13`、`requests>=2.32`、`qrcode[pil]>=8.0`、`pytest>=8.0`（`pyinstaller>=6.0` 单独在 `requirements-build.txt`）。

`bootstrap.ps1`：存 UTF-8 with BOM，内容为 `python -m venv .venv` → `.venv\Scripts\python -m pip install -U pip` → 安装两个 requirements 文件 → 打印 `.venv` 解释器路径。

- [ ] **Step 5: 跑通环境**

Run: `powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1; .\.venv\Scripts\python -c "import yt_dlp,requests,qrcode,PIL;print('ok')"`
Expected: 输出 `ok`

- [ ] **Step 6: 提交**

```bash
git add .gitignore requirements.txt requirements-build.txt README.md scripts/bootstrap.ps1
git commit -m "chore: 初始化项目骨架与隐私忽略规则"
```

---

### Task 2: 路径与配置

**Files:**
- Create: `src/core/paths.py`, `src/core/config.py`, `tests/test_paths.py`, `tests/test_config.py`

**Interfaces:**
- Produces:
  - `paths.appdata_dir() -> pathlib.Path`（`%APPDATA%\video_dl`，缺则创建）
  - `paths.resource_path(rel: str) -> pathlib.Path`（兼容 `sys._MEIPASS`）
  - `paths.ffmpeg_dir() -> pathlib.Path`
  - `paths.default_download_dir() -> pathlib.Path`（`~/Videos/video_dl`）
  - `config.AppConfig(download_dir: str, max_height: int = 1080, concurrent: int = 1, retries: int = 2)`
  - `config.load_config() -> AppConfig`、`config.save_config(cfg: AppConfig) -> None`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_config.py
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
    assert cfg.max_height == 1080 and cfg.concurrent == 1
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.\.venv\Scripts\python -m pytest tests/test_config.py -v`
Expected: FAIL，`ModuleNotFoundError` 或 `AttributeError`

- [ ] **Step 3: 实现 `paths.py` 与 `config.py`**

`paths.resource_path` 用 `getattr(sys, "_MEIPASS", None)` 判断打包形态，非打包时取项目根（`Path(__file__).parents[2]`）。`load_config` 读取 `appdata_dir()/config.json`，文件不存在或 JSON 损坏时返回 `AppConfig(download_dir=str(default_download_dir()))`。`save_config` 用 `json.dump(ensure_ascii=False, indent=2)` 原子写（先写 `.tmp` 再 `replace`）。

- [ ] **Step 4: 跑测试确认通过**

Run: `.\.venv\Scripts\python -m pytest tests/test_config.py -v`
Expected: 2 passed

- [ ] **Step 5: 提交**

```bash
git add src/core/paths.py src/core/config.py tests/test_config.py
git commit -m "feat: 增加路径解析与配置读写"
```

---

### Task 3: 文件名清洗

**Files:**
- Create: `src/core/naming.py`, `tests/test_naming.py`

**Interfaces:**
- Produces:
  - `naming.sanitize_filename(name: str, max_len: int = 120) -> str`
  - `naming.build_outtmpl(outdir: str) -> str`

- [ ] **Step 1: 写失败测试**

```python
from src.core import naming

def test_illegal_chars_replaced():
    assert naming.sanitize_filename('a/b\\c:d*e?f"g<h>i|j') == "a_b_c_d_e_f_g_h_i_j"

def test_long_title_keeps_extension_budget():
    out = naming.sanitize_filename("标" * 300)
    assert len(out) <= 120

def test_empty_title_falls_back():
    assert naming.sanitize_filename("   ") == "video"

def test_outtmpl_contains_outdir():
    assert naming.build_outtmpl(r"D:\视频") .startswith("D:")
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.\.venv\Scripts\python -m pytest tests/test_naming.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现**

非法字符 `\/:*?"<>|\r\n\t` 统一替换为 `_`；去首尾空格与结尾的点（Windows 不允许以点结尾）；截断到 `max_len`；结果为空则返回 `"video"`。`build_outtmpl` 返回 `str(Path(outdir) / "%(title).100s [%(id)s].%(ext)s")`。

- [ ] **Step 4: 跑测试确认通过**

Run: `.\.venv\Scripts\python -m pytest tests/test_naming.py -v`
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
git add src/core/naming.py tests/test_naming.py
git commit -m "feat: 增加 Windows 文件名清洗"
```

---

### Task 4: Cookie 存取

**Files:**
- Create: `src/core/cookies.py`, `tests/test_cookies.py`

**Interfaces:**
- Produces:
  - `cookies.cookie_file(site: str) -> pathlib.Path`（`appdata_dir()/cookies/<site>.txt`）
  - `cookies.save_cookies(site: str, pairs: dict[str, str], domain: str = ".bilibili.com") -> None`
  - `cookies.load_cookies(site: str) -> dict[str, str]`
  - `cookies.has_cookies(site: str) -> bool`

- [ ] **Step 1: 写失败测试**

```python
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
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.\.venv\Scripts\python -m pytest tests/test_cookies.py -v`
Expected: FAIL

- [ ] **Step 3: 实现**

使用 Netscape 格式（`domain\tTRUE\t/\tTRUE\t<过期时间戳>\tname\tvalue`），过期时间取 `int(time.time()) + 180*86400`；`load_cookies` 逐行 `split("\t")`，取第 6、7 列；文件权限在 Windows 下不额外处理，但**禁止**把内容写进日志。

- [ ] **Step 4: 跑测试确认通过**

Run: `.\.venv\Scripts\python -m pytest tests/test_cookies.py -v`
Expected: 2 passed

- [ ] **Step 5: 提交**

```bash
git add src/core/cookies.py tests/test_cookies.py
git commit -m "feat: 增加本地 Cookie 存取"
```

---

### Task 5: B 站扫码登录与画质表达式

**Files:**
- Create: `src/dl/bili.py`, `tests/test_bili.py`

**Interfaces:**
- Consumes: `cookies.save_cookies`、`cookies.load_cookies`（Task 4）
- Produces:
  - `bili.QRSession(key: str, png: bytes)`（dataclass）
  - `bili.create_qr(timeout: int = 10) -> QRSession`
  - `bili.poll_qr(key: str, timeout: int = 10) -> tuple[str, dict[str, str]]`，状态取值 `"wait" | "scanned" | "expired" | "success"`
  - `bili.format_selector(max_height: int) -> str`
  - `bili.is_logged_in() -> bool`

- [ ] **Step 1: 写失败测试**

```python
from src.dl import bili

def test_format_selector_caps_height():
    sel = bili.format_selector(1080)
    assert "height<=1080" in sel and "bv*" in sel and "ba" in sel

def test_format_selector_keeps_fallback_for_insufficient_privilege():
    assert bili.format_selector(2160).endswith("/bv*+ba/b")

def test_poll_maps_wait_code(monkeypatch):
    monkeypatch.setattr(bili, "_get_json", lambda url, params=None, timeout=10: {"data": {"code": 86101}})
    status, pairs = bili.poll_qr("k")
    assert status == "wait" and pairs == {}

def test_poll_maps_success_and_reads_cookies(monkeypatch):
    fake = {"data": {"code": 0, "url": "https://x/?SESSDATA=s1&bili_jct=j1&DedeUserID=42"}}
    monkeypatch.setattr(bili, "_get_json", lambda url, params=None, timeout=10: fake)
    status, pairs = bili.poll_qr("k")
    assert status == "success"
    assert pairs["SESSDATA"] == "s1" and pairs["bili_jct"] == "j1"
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.\.venv\Scripts\python -m pytest tests/test_bili.py -v`
Expected: FAIL

- [ ] **Step 3: 实现**

`_get_json(url, params, timeout)` 用 `requests.get(..., timeout=(5, timeout), headers={"User-Agent": UA})`，`verify` 默认 True。二维码生成调 `https://passport.bilibili.com/x/passport-login/web/qrcode/generate`，把返回的 `data.url` 用 `qrcode.QRCode(box_size=8, border=2)` 渲成 PNG 字节。轮询调 `.../qrcode/poll?qrcode_key=<key>`，`data.code` 映射 `0→success / 86101→wait / 86090→scanned / 86038→expired`；成功时同时用正则从 `data.url` 查询串与响应 `Set-Cookie` 里抽取 `SESSDATA`、`bili_jct`、`DedeUserID`，合并后 `cookies.save_cookies("bilibili", pairs)`。`format_selector(h)` 返回 `f"bv*[height<={h}]+ba/b[height<={h}]/bv*+ba/b"`。

- [ ] **Step 4: 跑测试确认通过**

Run: `.\.venv\Scripts\python -m pytest tests/test_bili.py -v`
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
git add src/dl/bili.py tests/test_bili.py
git commit -m "feat: 增加 B 站扫码登录与画质表达式"
```

---

### Task 6: yt-dlp 下载引擎

**Files:**
- Create: `src/dl/engine.py`, `tests/test_engine.py`

**Interfaces:**
- Consumes: `naming.build_outtmpl`、`paths.ffmpeg_dir`、`cookies.cookie_file`、`bili.format_selector`
- Produces:
  - `engine.VideoInfo(title: str, duration: int, heights: list[int], site: str)`
  - `engine.DownloadError(str)`（异常）
  - `engine.friendly_error(exc: Exception) -> str`（把引擎异常翻成人话，登录失效/风控/私密视频等）
  - `engine.Engine(ffmpeg_dir: pathlib.Path)`
  - `Engine.probe(url: str, cookie_site: str | None = None) -> VideoInfo`
  - `Engine.download(url: str, outdir: str, max_height: int, cookie_site: str | None, on_progress: Callable[[float], None]) -> str`（返回落盘路径）

- [ ] **Step 1: 写失败测试（只在接口层打桩，不联网）**

```python
import pytest
from src.dl import engine

class FakeYDL:
    def __init__(self, opts): self.opts = opts
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def extract_info(self, url, download=False):
        return {"title": "测试视频", "duration": 61, "extractor_key": "BiliBili",
                "formats": [{"height": 480}, {"height": 1080}, {"height": None}]}
    def download(self, urls):
        hook = self.opts["progress_hooks"][0]
        hook({"status": "downloading", "downloaded_bytes": 5, "total_bytes": 10})
        hook({"status": "finished", "filename": "C:/x/a.mp4"})
        return 0

def test_probe_returns_heights(monkeypatch):
    monkeypatch.setattr(engine.yt_dlp, "YoutubeDL", FakeYDL)
    info = engine.Engine().probe("https://www.bilibili.com/video/BV1xx")
    assert info.title == "测试视频" and 1080 in info.heights and info.site == "BiliBili"

def test_download_reports_progress_and_returns_path(monkeypatch, tmp_path):
    monkeypatch.setattr(engine.yt_dlp, "YoutubeDL", FakeYDL)
    seen = []
    path = engine.Engine().download("https://x", str(tmp_path), 1080, None, seen.append)
    assert path.endswith("a.mp4") and seen[0] == 0.5 and seen[-1] == 1.0

def test_download_opts_disable_playlist(monkeypatch, tmp_path):
    captured = {}
    class SpyYDL(FakeYDL):
        def __init__(self, opts): captured.update(opts); super().__init__(opts)
    monkeypatch.setattr(engine.yt_dlp, "YoutubeDL", SpyYDL)
    engine.Engine().download("https://x", str(tmp_path), 1080, None, lambda p: None)
    assert captured["noplaylist"] is True and captured["merge_output_format"] == "mp4"

def test_friendly_error_explains_expired_login():
    exc = Exception("ERROR: [BiliBili] need login / SESSDATA expired")
    assert "重新扫码" in engine.friendly_error(exc)
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.\.venv\Scripts\python -m pytest tests/test_engine.py -v`
Expected: FAIL

- [ ] **Step 3: 实现**

公共 opts：`{"quiet": True, "no_warnings": True, "noplaylist": True, "socket_timeout": 20, "retries": 2, "ffmpeg_location": str(self.ffmpeg_dir), "outtmpl": naming.build_outtmpl(outdir), "merge_output_format": "mp4", "postprocessors": [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}], "progress_hooks": [hook]}`，画质用 `format=bili.format_selector(max_height)`，Cookie 用 `cookiefile=str(cookies.cookie_file(cookie_site))`（仅当 `has_cookies` 为真）。`hook` 把 `downloaded_bytes/total_bytes` 归一化为 0–1（`total_estimate` 兜底），`status=="finished"` 时回调 1.0。`probe` 捕获 `yt_dlp.utils.DownloadError` 后经 `friendly_error` 包成 `DownloadError`；`friendly_error` 按关键字映射中文：含 `SESSDATA`/`login`/`登录` → "B 站登录态已失效，请重新扫码登录"；含 `403`/`风控` → "站点拒绝了本次请求，请稍后重试或更换网络"；含 `private`/`会员` → "该视频需要会员或已设为私密，当前账号无权限"；其余原样返回。

- [ ] **Step 4: 跑测试确认通过**

Run: `.\.venv\Scripts\python -m pytest tests/test_engine.py -v`
Expected: 5 passed

- [ ] **Step 5: 提交**

```bash
git add src/dl/engine.py tests/test_engine.py
git commit -m "feat: 封装 yt-dlp 探测与下载引擎"
```

---

### Task 7: 微信公众号视频解析

**Files:**
- Create: `src/dl/wechat.py`, `tests/test_wechat.py`, `tests/fixtures/wechat_article.html`, `tests/fixtures/wechat_player.html`

**Interfaces:**
- Produces:（本任务自洽实现①–③级解析；第④级 sniffer 兜底在 Task 8 接入）
  - `wechat.ResolveError(str)`
  - `wechat.is_wechat_url(url: str) -> bool`（host 为 `mp.weixin.qq.com` 且 path 以 `/s` 开头）
  - `wechat.resolve(url: str, timeout: int = 20) -> tuple[str, str]`，返回 `(直链或页面地址, 标题)`
  - `wechat.GA_UA`（模拟微信内置浏览器 UA 常量）

- [ ] **Step 1: 准备 fixtures 并写失败测试**

`wechat_article.html` 放一个 `<h1 class="rich_media_title">标题</h1>` 和一个 `<iframe class="video_iframe" data-src="https://mp.weixin.qq.com/mp/videoplayer?action=get_mp_video_play_url&vid=wxv_1&__biz=x">`；`wechat_player.html` 内含 `"url":"https://mpvideo.qpic.cn/0b2e.mp4?addr=x"`。

```python
from pathlib import Path
from src.dl import wechat

FIX = Path(__file__).parent / "fixtures"

def test_is_wechat_url():
    assert wechat.is_wechat_url("https://mp.weixin.qq.com/s/AbCdEf")
    assert not wechat.is_wechat_url("https://www.bilibili.com/video/BV1xx")

def test_resolve_from_iframe(monkeypatch):
    article = (FIX / "wechat_article.html").read_text(encoding="utf-8")
    player = (FIX / "wechat_player.html").read_text(encoding="utf-8")
    monkeypatch.setattr(wechat, "_fetch", lambda url, timeout=20: article if "videoplayer" not in url else player)
    url, title = wechat.resolve("https://mp.weixin.qq.com/s/AbCdEf")
    assert url.startswith("https://mpvideo.qpic.cn/") and title == "标题"

def test_resolve_raises_on_encrypted_stream(monkeypatch):
    monkeypatch.setattr(wechat, "_fetch", lambda url, timeout=20: "<html>wxv_ 加密</html>")
    try:
        wechat.resolve("https://mp.weixin.qq.com/s/AbCdEf")
        assert False, "应抛 ResolveError"
    except wechat.ResolveError as e:
        assert "加密" in str(e) or "暂不支持" in str(e)
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.\.venv\Scripts\python -m pytest tests/test_wechat.py -v`
Expected: FAIL

- [ ] **Step 3: 实现**

`_fetch(url, timeout)` 用 `requests.get(timeout=(5, timeout), headers={"User-Agent": GA_UA}, verify=True)`，超长/非 200 抛 `ResolveError`。`resolve` 三级：① 正则 `\<video[^>]+src="([^"]+)"`；② `iframe` 的 `data-src` → 递归 `_fetch` 后匹配 `(https?://mpvideo\.qpic\.cn/[^"'\s\\]+)` 或 `"url"\s*:\s*"([^"]+)"`；③ 页面内出现 `v\.qq\.com` iframe 时直接返回该 iframe 地址并标记交由引擎处理。三级都没命中且页面含 `wxv_` 时抛 `ResolveError("该视频为加密流（wxv_），暂不支持")`；其余抛 `ResolveError("未在文章中找到可下载的视频")`。标题取 `<h1 class="rich_media_title">` 文本，取不到用 `"wechat_video"`。第四级直链嗅探由 Task 8 在本函数末尾追加，这里先留出 `try: ① ② ③ except: 落到最终报错` 的结构。

- [ ] **Step 4: 跑测试确认通过**

Run: `.\.venv\Scripts\python -m pytest tests/test_wechat.py -v`
Expected: 3 passed

- [ ] **Step 5: 提交**

```bash
git add src/dl/wechat.py tests/test_wechat.py tests/fixtures
git commit -m "feat: 增加微信公众号视频解析"
```

---

### Task 8: 通用直链嗅探

**Files:**
- Create: `src/dl/sniffer.py`, `tests/test_sniffer.py`

**Interfaces:**
- Produces: `sniffer.find_media_url(html: str, base_url: str) -> str | None`

- [ ] **Step 1: 写失败测试**

```python
from src.dl import sniffer

def test_finds_mp4():
    html = '<script>var s={"url":"https:\\/\\/cdn.x.com\\/a.mp4"}</script>'
    assert sniffer.find_media_url(html, "https://x.com/p") == "https://cdn.x.com/a.mp4"

def test_finds_m3u8_before_mp4_and_resolves_relative():
    html = '<video src="/v/a.mp4"></video><a href="/v/b.m3u8">x</a>'
    assert sniffer.find_media_url(html, "https://x.com/p") == "https://x.com/v/b.m3u8"

def test_returns_none_when_nothing():
    assert sniffer.find_media_url("<html>hi</html>", "https://x.com") is None
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.\.venv\Scripts\python -m pytest tests/test_sniffer.py -v`
Expected: FAIL

- [ ] **Step 3: 实现**

先去掉 `\/` 转义（`html.replace("\\/", "/")`），按 `.m3u8` → `.mp4` 顺序正则查找，命中后用 `urllib.parse.urljoin(base_url, m)` 补全相对地址。

- [ ] **Step 4: 跑测试确认通过**

Run: `.\.venv\Scripts\python -m pytest tests/test_sniffer.py -v`
Expected: 3 passed

- [ ] **Step 5: 接入公众号解析作为第四级兜底**

在 `tests/test_wechat.py` 追加：

```python
def test_resolve_falls_back_to_sniffer(monkeypatch):
    html = '<div><script>var u={"url":"https://cdn.x.com/a.mp4"}</script></div>'
    monkeypatch.setattr(wechat, "_fetch", lambda url, timeout=20: html)
    url, _ = wechat.resolve("https://mp.weixin.qq.com/s/AbCdEf")
    assert url == "https://cdn.x.com/a.mp4"
```

实现：在 `wechat.resolve` 抛最终 `ResolveError` 之前，用函数内局部导入 `from src.dl import sniffer`（避免模块级循环依赖），对文章与播放器页 HTML 各调一次 `sniffer.find_media_url`，命中即返回 `(直链, 标题)`。

Run: `.\.venv\Scripts\python -m pytest tests/test_sniffer.py tests/test_wechat.py -v`
Expected: 6 passed

- [ ] **Step 6: 提交**

```bash
git add src/dl/sniffer.py src/dl/wechat.py tests/test_sniffer.py tests/test_wechat.py
git commit -m "feat: 增加通用视频直链嗅探并接入公众号兜底"
```

---

### Task 9: 任务队列

**Files:**
- Create: `src/app/runner.py`, `tests/test_runner.py`

**Interfaces:**
- Consumes: `engine.Engine`、`config.AppConfig`、`wechat.is_wechat_url/resolve`
- Produces:
  - `runner.TaskItem(url: str, title: str = "", status: str = "queued", progress: float = 0.0, saved_path: str = "", error: str = "")`
  - `runner.TaskRunner(engine, config, events: queue.Queue)`
  - `TaskRunner.submit(url: str) -> int`（任务 id，从 1 递增）
  - `TaskRunner.start() -> None`、`TaskRunner.stop() -> None`
  - 事件元组：`("title", tid, str)` / `("progress", tid, float)` / `("done", tid, str)` / `("error", tid, str)` / `("idle", 0, "")`

- [ ] **Step 1: 写失败测试**

```python
import queue
from src.app import runner

class FakeEngine:
    def probe(self, url, cookie_site=None):
        return runner_engine_info()
    def download(self, url, outdir, max_height, cookie_site, on_progress):
        on_progress(0.5); on_progress(1.0)
        return outdir + r"\a.mp4"

def runner_engine_info():
    from src.dl.engine import VideoInfo
    return VideoInfo("标题", 10, [1080], "BiliBili")

def test_submit_runs_task_and_emits_done(tmp_path):
    q = queue.Queue()
    cfg = runner.AppConfig(download_dir=str(tmp_path))
    r = runner.TaskRunner(FakeEngine(), cfg, q)
    tid = r.submit("https://www.bilibili.com/video/BV1")
    r.run_once()
    kinds = [q.get(timeout=1)[0] for _ in range(q.qsize())]
    assert tid == 1 and "done" in kinds

def test_wechat_url_uses_resolver(monkeypatch, tmp_path):
    monkeypatch.setattr(runner.wechat, "resolve", lambda url, timeout=20: ("https://mpvideo.qpic.cn/a.mp4", "公众号标题"))
    q = queue.Queue()
    r = runner.TaskRunner(FakeEngine(), runner.AppConfig(str(tmp_path)), q)
    r.submit("https://mp.weixin.qq.com/s/x")
    r.run_once()
    assert r.tasks[0].title == "公众号标题"

def test_unwritable_dir_reports_chinese_error(monkeypatch, tmp_path):
    monkeypatch.setattr(runner.os, "access", lambda p, m: False)
    q = queue.Queue()
    r = runner.TaskRunner(FakeEngine(), runner.AppConfig(str(tmp_path)), q)
    r.submit("https://www.bilibili.com/video/BV1")
    r.run_once()
    events = [q.get(timeout=1) for _ in range(q.qsize())]
    errs = [e[2] for e in events if e[0] == "error"]
    assert errs and "目录" in errs[0]
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.\.venv\Scripts\python -m pytest tests/test_runner.py -v`
Expected: FAIL

- [ ] **Step 3: 实现**

`tasks: list[TaskItem]`；`submit` 入 `queue.Queue` 并返回自增 id。`run_once()` 取出一个任务同步执行（供测试），`start()` 启 `threading.Thread(daemon=True)` 循环调 `run_once`，队列空时推 `("idle", 0, "")`。执行流程：`wechat.is_wechat_url` → `wechat.resolve` 拿直链与标题；否则 `engine.probe` 拿标题。下载前先 `os.makedirs(dir, exist_ok=True)`，再检查可写（`os.access(dir, os.W_OK)` 为假时推 `("error", tid, "下载目录不可写，请更换目录")`）与磁盘余量（`shutil.disk_usage().free < 200MB` 时推 `("error", tid, "磁盘剩余空间不足 200MB，请清理后重试")`）。异常统一转 `("error", tid, 人话文本)`，并保证单个任务失败不中断队列。

- [ ] **Step 4: 跑测试确认通过**

Run: `.\.venv\Scripts\python -m pytest tests/test_runner.py -v`
Expected: 3 passed

- [ ] **Step 5: 提交**

```bash
git add src/app/runner.py tests/test_runner.py
git commit -m "feat: 增加任务队列与工作线程"
```

---

### Task 10: 界面集成

**Files:**
- Create: `src/app/ui_main.py`, `src/app/ui_login.py`, `src/main.py`

**Interfaces:**
- Consumes: `TaskRunner`、`Engine`、`load_config/save_config`、`bili.create_qr/poll_qr`
- Produces: `main.main() -> None`；`ui_login.open_login_dialog(parent) -> bool`

- [ ] **Step 1: 搭主窗口骨架**

`ttk` 布局自上而下：URL 输入框 + 「粘贴」按钮 + 「下载」按钮；第二行：下载目录（可改，默认取配置）+「浏览」；第三行：画质下拉（1080P+ / 1080P / 720P / 最高可用）；中部：`ttk.Treeview` 四列（标题 / 画质进度 / 状态 / 保存位置）；底部：状态栏 + 「B 站登录」「打开目录」。

- [ ] **Step 2: 接事件循环**

`self.after(100, self._drain)` 从 `queue.Queue` 取事件，按 tid 更新 Treeview 行；`done` 时状态列显示「完成」并把路径写入第 4 列；`error` 时弹 `messagebox.showwarning` 并在状态列显示原因。

- [ ] **Step 3: 写登录窗口**

`ui_login.open_login_dialog` 开 `Toplevel`，调 `bili.create_qr()` 把 `png` 字节用 `PIL.Image.open(BytesIO(...))` + `ImageTk.PhotoImage` 显示；`after(2000)` 轮询 `bili.poll_qr`，`scanned` 时提示「已扫码，请在手机上确认」，`success` 后关闭并返回 True，`expired` 时提示「二维码已过期」并提供「刷新」。

- [ ] **Step 4: 手工冒烟**

Run: `.\.venv\Scripts\python src\main.py`
Expected: 窗口打开，粘一个 B 站链接能出现在任务列表并走到「完成」，不出现 Python 报错回溯

- [ ] **Step 5: 提交**

```bash
git add src/main.py src/app/ui_main.py src/app/ui_login.py
git commit -m "feat: 增加主界面与扫码登录窗口"
```

---

### Task 11: ffmpeg 内置与单文件打包

**Files:**
- Create: `scripts/fetch_ffmpeg.ps1`, `scripts/build.ps1`, `src/core/ffmpeg.py`, `tests/test_ffmpeg.py`

**Interfaces:**
- Consumes: `paths.ffmpeg_dir`
- Produces: `ffmpeg.ensure_available() -> pathlib.Path`（缺二进制时抛中文 `RuntimeError`）、`ffmpeg.faststart(path: str) -> str`

- [ ] **Step 1: 写失败测试**

```python
import pytest
from src.core import ffmpeg, paths

def test_missing_ffmpeg_raises_chinese_error(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "ffmpeg_dir", lambda: tmp_path)
    with pytest.raises(RuntimeError) as e:
        ffmpeg.ensure_available()
    assert "ffmpeg" in str(e.value)
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.\.venv\Scripts\python -m pytest tests/test_ffmpeg.py -v`
Expected: FAIL

- [ ] **Step 3: 实现 ffmpeg 模块**

`ensure_available` 在 `paths.ffmpeg_dir()` 下找 `ffmpeg.exe`，找不到抛 `RuntimeError("未找到 ffmpeg，请先运行 scripts\\fetch_ffmpeg.ps1")`。`faststart(path)` 用 `subprocess.run([ffmpeg, "-y", "-i", path, "-c", "copy", "-movflags", "+faststart", tmp])` 后 `os.replace`，失败时保留原文件并返回原路径。

- [ ] **Step 4: 写 `fetch_ffmpeg.ps1` 并下载二进制**

脚本从 `https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip` 下载到 `.tmp`、解压后把 `ffmpeg.exe` 与 `ffprobe.exe` 复制到 `vendor\ffmpeg\`，结束时打印版本号。

Run: `powershell -ExecutionPolicy Bypass -File scripts\fetch_ffmpeg.ps1`
Expected: `vendor\ffmpeg\ffmpeg.exe` 存在且能打印版本

- [ ] **Step 5: 写 `build.ps1` 并打包**

```powershell
.\.venv\Scripts\python -m PyInstaller --noconfirm --clean --onefile --noconsole `
  --name video_dl --collect-submodules yt_dlp `
  --add-binary "vendor\ffmpeg\ffmpeg.exe;vendor\ffmpeg" `
  --add-binary "vendor\ffmpeg\ffprobe.exe;vendor\ffmpeg" `
  src\main.py
```

Run: `powershell -ExecutionPolicy Bypass -File scripts\build.ps1`
Expected: `dist\video_dl.exe` 生成，体积 70–120 MB

- [ ] **Step 6: 打包冒烟**

Run: `.\dist\video_dl.exe`
Expected: 8 秒内出窗；关闭后进程退出干净（任务管理器无残留）

- [ ] **Step 7: 提交**

```bash
git add src/core/ffmpeg.py tests/test_ffmpeg.py scripts/fetch_ffmpeg.ps1 scripts/build.ps1
git commit -m "feat: 内置 ffmpeg 与单文件打包脚本"
```

---

### Task 12: 验收测试与收尾

**Files:**
- Modify: `README.md`
- Create: `docs/plans/2026-12-31-acceptance.md`

**Interfaces:**
- Consumes: 前 11 个任务全部产物
- Produces: 验收记录与首次完整提交

- [ ] **Step 1: 跑全量单测**

Run: `.\.venv\Scripts\python -m pytest tests -v`
Expected: 全部 passed，无 warning 级别的未捕获异常

- [ ] **Step 2: 按验收标准逐条实测（A1–A8）**

用 `dist\video_dl.exe` 实测：未登录下 B 站视频 → A2；扫码后再下同一视频并用 `ffprobe -v error -select_streams v -show_entries stream=height` 确认 ≥1080 → A3；公众号图文 → A4；央视节目页 → A5；故意粘 `https://mp.weixin.qq.com/s/invalid` → A6；检查下载目录无 `.ts/.m4s/.webm` → A7。结果记入 `docs/plans/2026-12-31-acceptance.md`。

- [ ] **Step 3: 隐私核查**

Run: `git status --porcelain; git ls-files | Select-String -Pattern "cookie|\.log$|dist/|vendor/|\.venv"`
Expected: 工作区仅含源码；`git ls-files` 无任何 Cookie、日志、二进制、虚拟环境条目

- [ ] **Step 4: 写 README**

内容：一句话用途、双击使用步骤（粘链接→选画质→下载→拷 U 盘）、B 站登录说明、常见问题（登录态失效、加密流不支持、Defender 误报处理）、开发者说明（bootstrap / fetch_ffmpeg / build 三个脚本）。

- [ ] **Step 5: 首次完整提交**

```bash
git add -A
git commit -m "docs: 补充使用说明与验收记录"
git log --oneline
```

---

## 远程仓库（等用户创建后补）

首期只在本地初始化仓库（用户已确认）。等用户在 GitHub 建好**私有空仓库** `LXJ123450/video_dl`（不要勾 README / .gitignore）后，执行：

```bash
git remote add origin https://github.com/LXJ123450/video_dl.git
git push -u origin main
```

注意：只在本仓库执行，不得触碰 `Pro_AI`、`game_AI`、`app_qgg` 的 remote 配置。
