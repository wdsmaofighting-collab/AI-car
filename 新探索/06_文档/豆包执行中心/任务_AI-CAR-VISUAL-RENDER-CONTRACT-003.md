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
- 不生成任何媒体，不启动 FFmpeg，不调用 render_video；不接入真实素材。
- 测试前后 worktree clean。

## 报告
只新增 新探索/06_文档/本机测试报告/AI-CAR-VISUAL-RENDER-CONTRACT-003-Windows.md。
记录 OS、PowerShell、Python、完整 HEAD SHA、逐项命令/退出码/测试数、失败 traceback、测试前后 worktree 状态。

## 严格禁止
- 不修改源码、测试、任务规范或其他文件；只新增上述报告。
- 不生成图片、静态帧、contact sheet、视频或音频。
- 不启动 FFmpeg，不运行真实渲染或发布。
- 不触碰 main、009-R2，不启动 010。
- 不 stash、reset、clean、force push；不创建或合并 PR。
