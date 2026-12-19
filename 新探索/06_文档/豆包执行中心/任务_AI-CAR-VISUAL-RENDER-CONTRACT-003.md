# AI-CAR-VISUAL-RENDER-CONTRACT-003：Windows 独立验收任务

## 状态
实现与定向测试已推送，等待 Windows 独立验收。目标分支：feat/ai-car-visual-copy-upgrade。执行前核对最新完整 HEAD SHA。

## 前置通过
- VISUAL-COPY-005-R4：Windows 通过。
- VISUAL-INGEST-001：Windows 通过。
- VISUAL-REVIEW-GATE-002：Windows 通过，报告提交 b7149fe5e6a1547ea7abcd1d9ef6adcdfe75cd0b。

## 本批内容
新增 core/editorial/visual_render_contract.py，只读检查 review gate、storyboard 与输出 profile 的兼容性；新增 13 项定向测试。

## 执行要求
使用仓库外 detached worktree。主工作区若有未提交修改，不 stash/reset/clean，不切换主工作区分支。

在 新探索/05_脚本 目录执行：
1. python -m unittest discover -s tests -p "test_editorial_visual_render_contract.py" -v
2. python -m unittest discover -s tests -p "test_editorial_visual_review_gate.py" -v
3. python -m unittest discover -s tests -p "test_editorial_visual_intake.py" -v
4. python -m unittest discover -s tests -p "test_editorial_visual_assets.py" -v
5. python -m unittest discover -s tests -p "test_editorial_visual_plan.py" -v
6. python -m unittest discover -s tests -p "test_editorial_visual_media.py" -v
7. python -m unittest discover -s tests -p "test_editorial_visual_storyboard.py" -v
8. python -m unittest discover -s tests -p "test_editorial_visual_workflow.py" -v
9. python -m unittest discover -s tests -p "test_editorial_shot_templates.py" -v
10. python -m compileall -q core tests tools

## 必须额外验证
- 合法 review gate + 合法 profile 返回 ready。
- review gate 未就绪必须拒绝。
- 不允许将 legal_authorization_verified 改成 true。
- render_authorized、rendered、files_modified 始终 false。
- 竖屏/横屏规格、偶数尺寸、fps、codec、pixel format、audio sample rate、时长上限和 safe area 均按设计拒绝非法输入。
- 布尔值不得冒充整数。
- 不启动 FFmpeg，不调用 render_video；不接入真实车辆素材，不生成视频或音频。
- **必须额外制作一份“当前 Windows 最新框架实际效果预览”**：在 detached worktree 中使用本分支最新代码，调用仓库现有视觉框架 API（优先 visual_workflow / visual_media / photo_composition），以测试专用合成图片/图形 fixture 为输入，生成至少 3 个不同时间点的实际框架输出帧，并拼成一张 PNG 联系表。
- 不得用 ImageGen、网页图片、手工绘图或仅用 PIL 从零绘制来冒充框架输出；PIL 仅可用于拼接框架实际输出帧及添加“合成测试素材｜非真实车型｜非最终成片”标识。
- 预览必须来自 Windows checkout 的代码执行结果，记录调用模块/API、fixture、输出帧尺寸、时间点、SHA256 和命令退出码。若现有 API 无法在不调用 FFmpeg/不触碰真实素材的情况下生成预览，禁止伪造或改用概念图；报告具体阻塞原因并将预览标为未完成。
- PNG 路径：`新探索/06_文档/本机测试报告/AI-CAR-VISUAL-RENDER-CONTRACT-003-Preview.png`。该 PNG 是本任务唯一允许新增的媒体文件，不得放入素材库或覆盖已有文件。
- 测试前后 worktree clean。

## 报告
只新增 Windows 报告和上述预览 PNG；若预览因技术原因无法生成，只新增报告并明确记录原因。
记录 OS、PowerShell、Python、完整 HEAD SHA、逐项命令/退出码/测试数、失败 traceback、测试前后 worktree 状态。

## 严格禁止
- 不修改源码、测试、任务规范或其他文件；只新增上述报告和按规则生成的预览 PNG。
- 不生成视频或音频；图片生成仅限上述基于当前框架真实输出帧制作的测试预览联系表。
- 不启动 FFmpeg，不运行真实渲染或发布。
- 不触碰 main、009-R2，不启动 010。
- 不 stash、reset、clean、force push；不创建或合并 PR。
