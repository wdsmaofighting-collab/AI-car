# AI-CAR-VISUAL-RENDER-CONTRACT-003 Windows 独立验收报告

## 结论

**通过。**

在任务指定最新 HEAD `b1f15f1d62e1cdc062a1b50e8fd5d2f58972b237` 上完成：

- 新增输出契约测试 14/14 通过。
- 既有视觉回归 104/104 通过。
- 合计 118/118 通过，无失败、无错误、无 traceback。
- `compileall` 退出码 0。
- 输出契约独立行为探针 18/18 通过。
- 使用当前 Windows checkout 的视觉框架真实 API，生成 4 个不同时间点的实际输出帧，并拼成 1 张 PNG 联系表。
- 测试前后 worktree clean；生成预览前仅有预期新增的预览 PNG。
- 未启动 FFmpeg，未调用 `render_video`，未生成视频或音频，未使用 ImageGen、网页图片或真实车辆素材。

## 环境与基线

| 项目 | 值 |
|---|---|
| 操作系统 | Microsoft Windows 10 教育版，10.0.19045 |
| PowerShell | 7.6.4 |
| Python | 3.13.18 |
| Pillow | 13.0.0 |
| 分支 | `feat/ai-car-visual-copy-upgrade` |
| 完整 HEAD SHA | `b1f15f1d62e1cdc062a1b50e8fd5d2f58972b237` |
| 主工作区 | `main`，7 项未提交修改；保持原样，未 stash/reset/clean、未切换 |
| 执行方式 | 仓库外 detached worktree |
| 日志位置 | `%TEMP%\AI-CAR-VISUAL-RENDER-CONTRACT-003-20261219-133602` |

拉取后已核对 `FETCH_HEAD`、worktree HEAD 与任务指定最新 HEAD 完全一致。

## 正式测试

以下命令均在 `新探索/05_脚本` 目录执行。

| # | 命令 | 退出码 | 结果 |
|---|---|---|---|
| 1 | `python -m unittest discover -s tests -p "test_editorial_visual_render_contract.py" -v` | 0 | Ran 14 tests，OK |
| 2 | `python -m unittest discover -s tests -p "test_editorial_visual_review_gate.py" -v` | 0 | Ran 21 tests，OK |
| 3 | `python -m unittest discover -s tests -p "test_editorial_visual_intake.py" -v` | 0 | Ran 8 tests，OK |
| 4 | `python -m unittest discover -s tests -p "test_editorial_visual_assets.py" -v` | 0 | Ran 10 tests，OK |
| 5 | `python -m unittest discover -s tests -p "test_editorial_visual_plan.py" -v` | 0 | Ran 10 tests，OK |
| 6 | `python -m unittest discover -s tests -p "test_editorial_visual_media.py" -v` | 0 | Ran 17 tests，OK |
| 7 | `python -m unittest discover -s tests -p "test_editorial_visual_storyboard.py" -v` | 0 | Ran 10 tests，OK |
| 8 | `python -m unittest discover -s tests -p "test_editorial_visual_workflow.py" -v` | 0 | Ran 19 tests，OK |
| 9 | `python -m unittest discover -s tests -p "test_editorial_shot_templates.py" -v` | 0 | Ran 9 tests，OK |
| 10 | `python -m compileall -q core tests tools` | 0 | 通过 |

任务文件写“新增 13 项”，当前 HEAD 实际发现并运行 14 项，按实际结果记录。日志中 FAIL/ERROR/traceback 标记数为 0。

## 输出契约独立探针

在仓库外编写独立探针，仅调用 `validate_render_contract`，结果 18/18 通过：

- 合法竖屏与横屏规格通过，且 `render_authorized=false`、`legal_authorization_verified=false`、`rendered=false`、`files_modified=false`。
- review gate 未就绪拒绝。
- `legal_authorization_verified=true`、`rendered=true`、`files_modified=true` 均拒绝。
- 奇数尺寸、不支持尺寸、非法 fps、非法 codec、非法 pixel format、非法音频采样率均拒绝。
- 分镜时长超过上限拒绝。
- safe area 挤压可用区拒绝。
- 布尔值冒充宽度或 fps 均拒绝。
- 缺 profile 字段、非法 storyboard 均拒绝。

## 实际效果预览

### 生成方式

预览不是概念图，也不是用 PIL 直接绘制最终画面。流程为：

1. 用程序生成两张 720×1280 的合成测试 PNG，画面明确标注“SYNTHETIC FIXTURE / 合成测试素材 / 非真实车型”。
2. 写入临时 manifest，执行 `validate_visual_review`，人工复核门返回 `ready=true`。
3. 调用 `build_visual_package`，完成素材计划、分镜、素材解析与照片解码。
4. 调用 `validate_render_contract`，使用 720×1280、30fps、h264、yuv420p、48kHz 的竖屏 profile；合同返回 `ready=true`，但 `render_authorized=false`。
5. 调用 `render_storyboard_frame` 按绝对毫秒取帧：
   - photo 镜头经框架路由进入 `render_photo_shot_frame` / `photo_motion_frame`，执行 push-in、pan-right 运镜。
   - graphic 镜头通过框架约定的 `graphic_renderer` 回调合成；回调内调用 `paste_photo_panel` 完成圆角照片面板，并绘制标题、规格条和进度强调线。
6. 用 PIL 仅做四帧缩放、拼贴和文字标注，输出联系表；没有重绘帧内容。

实际调用 API：

- `core.editorial.visual_review_gate.validate_visual_review`
- `core.editorial.visual_render_contract.validate_render_contract`
- `core.editorial.visual_workflow.build_visual_package`
- `core.editorial.visual_workflow.render_storyboard_frame`
- `core.editorial.visual_workflow.render_photo_shot_frame`（由时间线路由调用）
- `core.editorial.visual_media.photo_motion_frame`（由照片镜头调用）
- `core.editorial.visual_media.paste_photo_panel`（图形镜头内的框架合成能力）

未启动 FFmpeg，未调用 `render_video`，未写视频、音频或单帧媒体文件；四帧仅保存在内存中用于拼表和 SHA 计算。

### 帧时间线与指纹

| 时间点 | 镜头 | 模式 | 帧尺寸 | 帧 SHA256 |
|---|---|---|---|---|
| 240 ms | `hero` | photo / push_in | 720×1280 | `571f219b9b1c34c60b76bf11783cba04b59cec8035085634ff708e96b274ea8b` |
| 1640 ms | `title` | graphic | 720×1280 | `e3102a3acd1944f7ab8a2f2b413b958e6376cd09dd73b38722ff43839aeb8088` |
| 2570 ms | `detail` | photo / pan_right | 720×1280 | `4bc6aa7eaf350a1acf1176f9b32df397fc14da4eff2478d6b4c3960c0acfabf2` |
| 3930 ms | `spec` | graphic | 720×1280 | `dd9e33da16fbcf3d7bebf422f36ff4d9b2e7d8cd23f98de3a2814a79a63c35d4` |

联系表：

- 路径：`新探索/06_文档/本机测试报告/AI-CAR-VISUAL-RENDER-CONTRACT-003-Preview.png`
- 输出尺寸：1560×2820，RGB PNG
- SHA256：`e50282b45953a727372eeeaab6fbde9277f4fd75887adc189a347db43d5097c8`
- 文件大小：398524 字节
- 画面标注：合成测试素材｜非真实车型｜非最终成片

## worktree 与只读证据

- 创建 worktree 后：HEAD 正确，`git status --porcelain` 为 0 项。
- 全部 118 项测试、compileall 与独立探针完成后：仍为 0 项，无源码/测试改动。
- 生成预览后：仅有预期的 `?? AI-CAR-VISUAL-RENDER-CONTRACT-003-Preview.png`，没有其他新增或修改。
- 写入报告后：仅报告与预览 PNG 两项新增。
- 未执行 stash、reset、clean、force push；未触碰 `main`、009-R2 或 010。
- 未接入真实车辆素材，未生成视频或音频，未发布。

## 交付范围

新增：

1. `新探索/06_文档/本机测试报告/AI-CAR-VISUAL-RENDER-CONTRACT-003-Windows.md`
2. `新探索/06_文档/本机测试报告/AI-CAR-VISUAL-RENDER-CONTRACT-003-Preview.png`

未修改源码、测试、任务规范或其他文件。
