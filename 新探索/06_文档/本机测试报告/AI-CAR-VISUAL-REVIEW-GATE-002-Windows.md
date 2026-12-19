# AI-CAR-VISUAL-REVIEW-GATE-002 Windows 独立验收报告

## 结论

**通过。**

在任务指定 HEAD `d693b819f7edbd98a77f9cab7506529916d119e3` 上完成只读独立验收：

- 新增复核门测试 21/21 通过。
- 既有视觉回归 83/83 通过。
- 合计 104/104 通过，无失败、无错误、无 traceback。
- `compileall` 退出码 0。
- 独立行为探针 34/34 通过，覆盖任务要求的 8 类验收点。
- 测试前后 worktree 均为 clean；manifest 与合成素材 SHA 未变化；无媒体输出。
- 仅使用程序生成的合成图片，未接入真实车型素材，未生成静态帧、contact sheet、视频或音频，未启动 FFmpeg，未运行真实生产或发布。

## 环境与基线

| 项目 | 值 |
|---|---|
| 操作系统 | Microsoft Windows 10 教育版，10.0.19045 |
| PowerShell | 7.6.4 |
| Python | 3.13.18 |
| Pillow | 13.0.0 |
| 分支 | `feat/ai-car-visual-copy-upgrade` |
| 完整 HEAD SHA | `d693b819f7edbd98a77f9cab7506529916d119e3` |
| 主工作区状态 | 8 项未提交修改；保持原样，未 stash/reset/clean、未切换分支 |
| 执行位置 | 仓库外 detached worktree |
| 日志位置 | `%TEMP%\AI-CAR-VISUAL-REVIEW-GATE-002-20261219-132331` |

开始前已读取 `新探索/06_文档/豆包执行中心/README.md`、`当前任务.md` 与 `任务_AI-CAR-VISUAL-REVIEW-GATE-002.md`，并核对 `FETCH_HEAD` 与工作树 HEAD 均为上述完整 SHA。

## 正式测试命令与结果

以下命令均在 `新探索/05_脚本` 目录执行。

| # | 命令 | 退出码 | 结果 |
|---|---|---|---|
| 1 | `python tools/visual_review_preflight.py --help` | 0 | 帮助信息正常，明确“只读验证、不生成媒体、不执行渲染” |
| 2 | `python -m unittest discover -s tests -p "test_editorial_visual_review_gate.py" -v` | 0 | Ran 21 tests，OK |
| 3 | `python -m unittest discover -s tests -p "test_editorial_visual_intake.py" -v` | 0 | Ran 8 tests，OK |
| 4 | `python -m unittest discover -s tests -p "test_editorial_visual_assets.py" -v` | 0 | Ran 10 tests，OK |
| 5 | `python -m unittest discover -s tests -p "test_editorial_visual_plan.py" -v` | 0 | Ran 10 tests，OK |
| 6 | `python -m unittest discover -s tests -p "test_editorial_visual_media.py" -v` | 0 | Ran 17 tests，OK |
| 7 | `python -m unittest discover -s tests -p "test_editorial_visual_storyboard.py" -v` | 0 | Ran 10 tests，OK |
| 8 | `python -m unittest discover -s tests -p "test_editorial_visual_workflow.py" -v` | 0 | Ran 19 tests，OK |
| 9 | `python -m unittest discover -s tests -p "test_editorial_shot_templates.py" -v` | 0 | Ran 9 tests，OK |
| 10 | `python -m compileall -q core tests tools` | 0 | 通过，无语法错误 |

新增 21 项加既有 83 项，共 104 项全部通过。日志中不存在 FAIL、ERROR 或 traceback。

## 八项独立验收

独立探针位于仓库外，只读取被测模块并生成临时合成素材；未修改源码或测试。结果 34/34 通过。

### 1. 合法收据与只读声明

- 合法人工收据返回 `ready=true`、`human_attestation_required=true`。
- 输出始终为 `legal_authorization_verified=false`、`rendered=false`、`files_modified=false`。
- 测试前后 manifest 与素材 SHA 完全一致。

### 2. 指纹漂移使旧收据失效

- manifest 追加任意字节后，旧收据触发 `manifest_fingerprint_mismatch`。
- 镜头时长变化、镜头顺序变化均触发 `storyboard_request_fingerprint_mismatch`。

### 3. 素材与车辆身份绑定

- 素材 SHA 不符触发 `review_asset_sha256_mismatch`。
- 配置不符触发 `review_asset_identity_mismatch`；车型、年款、角色使用同一组严格元组比较。

### 4. 人工确认必须严格为布尔 true

- `identity_confirmed` 与 `rights_confirmed` 分别以 `false`、字符串 `"true"`、数字 `1`、`null` 测试，全部被拒绝。
- 对应问题分别为 `vehicle_identity_not_confirmed`、`rights_not_confirmed`。

### 5. 集合精确相等与最小用途

- 重复 `asset_id`、额外 `asset_id`、空素材集合均被拒绝。
- 收据用途附带 `commercial_publish` 被拒绝。
- 单素材用途不等于 `pre_render_validation` 也被拒绝。

### 6. 时间与重复 JSON 键

- 无时区时间触发 `reviewed_at_timezone_required`。
- 重复 JSON 键触发 `review_receipt_unreadable`，按不可读 fail closed。

### 7. 缺失项、错误分镜与并发修改

- manifest 缺 `sha256` 时同时触发 `manifest_technical_preflight_failed` 与 `manifest_asset_sha256_required`。
- 缺少必需照片角色触发 `visual_plan_not_ready`。
- 错误照片角色触发 `storyboard_not_ready`。
- 校验期间追加修改 manifest 触发 `manifest_changed_during_review`。
- 校验期间追加修改素材触发 `asset_changed_during_review`。

### 8. CLI、只读性与无媒体输出

- 合法收据 CLI 退出码 0。
- 复核门失败退出码 3。
- 请求 JSON 错误退出码 2。
- CLI 输出不含临时目录或本机绝对路径。
- 素材目录测试前后均只有 `front.png`，无新增媒体文件。
- manifest 与素材 SHA 测试前后一致。

说明：独立探针首版中“manifest 字节漂移”用例重新序列化后恰好生成相同字节，属探针断言构造缺陷；改为在合法收据生成后追加空格并复跑，结果通过。未修改被测源码或测试。

## 只读指纹与 worktree 状态

关键文件 SHA256：

| 文件 | SHA256 |
|---|---|
| `新探索/05_脚本/core/editorial/visual_review_gate.py` | `439167acab4be9a7e168fe78b60f274b834d1f9ef4582bc275380db6dc094060` |
| `新探索/05_脚本/tools/visual_review_preflight.py` | `faa25dc7c70cf45eeb576f0a52647f154dd6fa05fc584bd9ff7bf0415bd5df40` |
| `新探索/05_脚本/tests/test_editorial_visual_review_gate.py` | `e309fad8aabffe2763210dd96da4b65566a57b10b31c5adc4d48912e3dc59dcd` |

- 创建 worktree 后：HEAD 正确，`git status --porcelain` 为 0 项。
- 全部测试及独立探针完成后、写报告前：`git status --porcelain` 仍为 0 项，`git diff --name-only` 为 0 项，未跟踪文件 0 项。
- 仓库内媒体文件扫描：0 个 `.mp4/.mov/.avi/.wav/.mp3/.m4a/.jpg/.jpeg` 新增文件。
- 未执行 stash、reset、clean、force push；未触碰 `main`、009-R2 或 010。

## 交付范围

仅新增本报告：

`新探索/06_文档/本机测试报告/AI-CAR-VISUAL-REVIEW-GATE-002-Windows.md`

未修改源码、测试、任务规范或其他文件。
