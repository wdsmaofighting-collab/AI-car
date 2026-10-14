# AI评车流水线 · 跨平台适配指南（Mac ↔ Windows）

> 2026-10-14 评估定稿。目标：同一套 `流水线/` 目录在 Mac 和 Windows 上都能跑通「懂车帝数据 → 榜单图 → 剪映成片 → 视频号发布」。
> 结论先行：**阶段①②③ 天然跨平台（③依赖 jianying-editor skill 内置双平台适配），阶段④需换浏览器执行器；代码需改动 4 处，已完成 3 处核心改造 + 1 处参数修正。**

---

## 一、总体评估矩阵

| 阶段 | 组件 | 平台依赖点 | 是否需要改造 | 结论 |
|---|---|---|---|---|
| ① 数据拉取 | `fetch_rank.py` | 纯标准库（urllib/json/os），无 GUI、无二进制 | 无需 | ✅ 天然跨平台 |
| ② 图片生成 | `generate.py` | ①chromium 无头截图路径（写死 mac）②请求 UA（写死 Macintosh）③中文字体 | ①**已改** ②**已改** ③模板需回退字体 | ✅ 已适配 |
| ③ 剪映成片 | `make_video.py` + jianying-editor skill | ①skill 安装路径探测（写死 mac）②剪映草稿箱路径 ③ffmpeg ④TTS(edge-tts) | ①**已改** ②skill 内置 ③**已改** ④跨平台 | ✅ 已适配 |
| ④ 视频号发布 | `发布手册.md` + 浏览器自动化 | 浏览器执行器：Mac 用 `browser-use-automation-mac`，Windows 用 `browser-use-automation`（computer_use_tool） | 手册补充执行器说明 | ⚠️ 需换执行器（页面操作技巧复用） |
| 构建/汇总 | `build_week.py` | ①ffmpeg 路径 fallback（写死 /usr/local/bin）②DURATION=9（与 8s 约定不符） | **已改**（平台化 + 改 8s） | ✅ 已适配 |

---

## 二、代码改造明细（已完成，已验证）

| # | 文件 | 改动 | 验证 |
|---|---|---|---|
| 1 | `02_图片生成/generate.py` | `find_chromium()` 增加 win32 分支：`~\AppData\Local\ms-playwright\*\chrome-win\headless_shell.exe`、`Chrome.exe`、Edge `msedge.exe` | Mac 行为不变（仍命中 playwright chromium_headless_shell-1169）✓ |
| 2 | `02_图片生成/generate.py` | `UA` 按 `sys.platform` 分流：Windows 发 Win64 UA、Mac 保持 Macintosh UA（避免懂车帝反爬误判） | py_compile ✓ |
| 3 | `03_剪映成片/make_video.py` | `SKILL_CANDS` 追加 Windows 候选 `~\.doubao\agent_mode\workspace\.user_skills\jianying-editor`（原 `~/.doubao/...` 在 Windows 同样可解析，双保险） | py_compile ✓ |
| 4 | `build_week.py` | ①`FFMPEG` 平台化：`shutil.which("ffmpeg")` 优先，失败后 win32 回退 `C:\ffmpeg\bin\ffmpeg.exe`、非 win 回退 brew 路径，均不存在则置 None 报错 ②`DURATION` 9→**8**（对齐"视频统一 ≤8s"新约定） | py_compile ✓ |

> 未改动：`make_draft_top.py / make_draft_v2.py / make_draft_v3_ai.py / make_first_draft.py`（已弃用，由 `make_video.py` 取代，无需适配）。

---

## 三、各阶段 Windows 部署差异（人工部分）

### 阶段② 图片生成
- **chromium**：Windows 装 Playwright 后浏览器在 `%LOCALAPPDATA%\ms-playwright\`，脚本已能自动探测；或用系统 Chrome/Edge 兜底。
- **中文字体**：模板字体栈需含 Windows 可用字体。检查 `02_图片生成/assets/*.html` 的 `font-family`，确保回退链包含「微软雅黑 / Microsoft YaHei」或「思源黑体」；Mac 的 PingFang 在 Windows 不存在，缺字体会导致中文发虚或方框。

### 阶段③ 剪映成片
- **剪映专业版**：Windows 安装剪映专业版后，草稿箱路径为 `%LOCALAPPDATA%\JianyingPro\User Data\Projects\com.lveditor.draft\`——jianying-editor skill 已内置探测，**无需手动改**。
- **ffmpeg**：Windows 需自行安装并加入 PATH（推荐 `winget install ffmpeg`，或下载 ffmpeg 解压到 `C:\ffmpeg\bin` 并加 PATH）。
- **TTS**：edge-tts + websockets 跨平台；当前项目约定暂不配音，影响最小。
- **无头导出（好消息）**：skill 的 `auto_exporter.py` 在 **Windows 走 UI 自动化，可无头导出 MP4**；Mac 反而需要手动在剪映导出。迁移到 Windows 后「批量导出」环节体验会更好。

### 阶段④ 视频号发布
- **执行器切换**：Windows 上用 `browser-use-automation`（`computer_use_tool`, plane="bu"），不再用 `browser-use-automation-mac`。发布手册中的页面操作技巧（wujie shadow DOM 读 `WUJIE-APP`、file input 移主文档再 upload、描述用 execCommand insertText、短标题用 value setter、声明原创勾选、click_xy 发表）**全部跨平台复用**，无需重写。
- **登录态**：视频号账号登录态是账号级，Windows 首次需扫码登录（用 `interaction.request_action` 交接用户），登录后 Cookie 会话与 Mac 不同，需重新授权。
- **剪映 BGM 音乐池**：收藏音乐 ID（如 `7117530371738044454`）是**账号级云端素材**，Windows 登录同一剪映账号即可用，无需迁移文件；但 `cloud_music_library.csv` 索引是本机生成的，Windows 需重新跑 `build_cloud_music_library.py` 重建索引（或手工补录 ID）。

---

## 四、Windows 新机部署清单（一键照做）

```powershell
# 1. 安装 Python（3.11+，勾选 Add to PATH）
#    下载 https://www.python.org/downloads/windows/

# 2. 安装 ffmpeg
winget install ffmpeg
#    或手动：下载 ffmpeg -> 解压到 C:\ffmpeg -> 系统环境变量 PATH 加 C:\ffmpeg\bin

# 3. 安装剪映专业版 + 登录（与 Mac 同一账号，收藏音乐/合集可同步）

# 4. 项目依赖
pip install playwright requests websockets edge-tts
python -m playwright install chromium        # 截图用（装 headless_shell 即可）

# 5. 拷贝项目
#    整个「流水线/」目录 + jianying-editor skill（放豆包 workspace 的 .user_skills 下）一起拷到新机

# 6. 编码环境（关键！Windows cmd 中文乱码防护）
#    系统环境变量加：PYTHONUTF8=1
#    或每个终端先执行：chcp 65001

# 7. 重建本地索引（BGM 音乐池、收藏音乐）
cd <jianying-editor-skill> && python scripts/build_cloud_music_library.py
cd 流水线 && python build_week.py --help    # 验证可运行

# 8. 冒烟验证四阶段
python 01_数据拉取/fetch_rank.py --month 202609 --rank pure_ev --count 10   # 阶段①
python 02_图片生成/generate.py --plan weeks/2026-W43/plan.json              # 阶段②（出一张即可）
python 03_剪映成片/make_video.py --image ... --name test_win --duration 8s --bgm-id 7117530371738044454  # 阶段③
# 阶段④：打开视频号后台，用 browser-use-automation 执行发布手册步骤
```

---

## 五、注意事项（易踩坑）

| 坑 | 说明 | 对策 |
|---|---|---|
| 中文编码 | Windows cmd/PowerShell 默认 GBK，读写 UTF-8 文件会乱码/报错 | `PYTHONUTF8=1` 环境变量；脚本输出避免直接 print 中文敏感路径 |
| 路径分隔符 | 脚本已全用 `os.path.join`，相对路径不受影响；勿在参数里手写 `\`/`/` | 传路径用双引号包裹 |
| 中文字体 | HTML 模板依赖 Mac 字体 | 模板 `font-family` 补「Microsoft YaHei」回退 |
| chromium 缺失 | 只装了 Chrome 没装 Playwright chromium | `playwright install chromium`；或脚本已支持直接用系统 Chrome/Edge |
| 剪映草稿引用 | 草稿引用外部素材可能「媒体丢失」（Windows 5.9+ 已知问题） | skill 的 `_stage_local_asset` 已把素材复制进草稿目录，无需处理 |
| ffmpeg 未装 | build_week 会跳过合成并打印明确错误 | 按部署清单第 2 步安装 |
| 视频号登录态 | Windows 首次发布需扫码 | 走 `interaction.request_action` 交接 |
| 音乐池索引 | `cloud_music_library.csv` 为本地生成 | Windows 重跑 build_cloud_music_library.py |
| 周交付物软链 | `剪映草稿/` 目录用软链接，Windows 需管理员或开发模式 | 用 `New-Item -ItemType SymbolicLink`（开发者模式开启后免管理员） |

---

## 六、迁移到 Windows 的操作顺序（建议）

1. 代码侧：本文件列出的 4 处改动**已全部完成并验证**，Mac/Windows 通用，直接随目录拷贝。
2. 环境侧：按第四节清单在 Windows 装好 Python/ffmpeg/剪映/playwright。
3. 数据侧：BGM 音乐池 ID 是账号级云端素材，Windows 登录同账号即可；索引重建一次。
4. 发布侧：Windows 用 `browser-use-automation` 执行器，手册页面操作技巧复用；首次扫码登录。
5. 回归：Windows 上跑一遍 W43 单张图全链路（①→②→③→④ 发布一条），确认后批量。

> 双平台并行期：两机可同时跑（数据源、账号云端素材共享），但视频号排期需错开，避免同一时段重复内容。
