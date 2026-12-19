# AI-CAR-VISUAL-INGEST-001：真实素材接入只读预检

## 任务状态
当前开发批次。目标分支：`feat/ai-car-visual-copy-upgrade`。执行前拉取最新 HEAD 并记录完整 SHA。

## 背景
VISUAL-COPY-005-R4 已通过。真实车型素材接入进入下一阶段，但本任务只实现和验证**静态图片 manifest 的只读技术预检**，不进行静态帧生成、视频渲染、音频合成或发布。

设计依据：`新探索/06_文档/视觉素材与渲染/AI-CAR-VISUAL-INGEST-001-设计方案.md`。

## 本批实现
1. 新增 `core/editorial/visual_intake.py`：读取现有 manifest v1，计算素材 SHA-256，要求 manifest 显式提供 SHA；对图片执行实际解码、EXIF 方向归一和像素上限检查；首批拒绝视频作为可用素材；输出不含本机绝对路径和授权正文的技术预检报告。
2. 新增 `tools/visual_assets_preflight.py`：命令行只读预检入口，JSON 输出到 stdout；退出码 0=技术预检通过，3=清单可读但存在未就绪素材，2=manifest/IO/参数错误。
3. 新增 `tests/test_editorial_visual_intake.py`：只使用程序生成的合成图片和假视频字节，不使用任何真实车型素材。
4. 预检结果必须始终标记 `human_rights_review_required=true`；不得将字段白名单或非空 rights_evidence 描述为法律授权已获证明。
5. 不改变现有 manifest schema v1，不改变 `render_video`、FFmpeg、no-overwrite、atomic finalize 或生产路径。

## 豆包 Windows 验收

- 在仓库外 detached worktree 执行，记录 OS、PowerShell、Python、Pillow、完整 HEAD SHA、测试前后 worktree 状态。
- 在 worktree 内先执行 `Set-Location "新探索/05_脚本"`，以下命令均从该目录运行。
- 新增定向测试：
  `python -m unittest discover -s tests -p "test_editorial_visual_intake.py" -v`
- 既有素材/视觉回归，逐项运行：
  ```powershell
  python -m unittest discover -s tests -p "test_editorial_visual_assets.py" -v
  python -m unittest discover -s tests -p "test_editorial_visual_plan.py" -v
  python -m unittest discover -s tests -p "test_editorial_visual_media.py" -v
  python -m unittest discover -s tests -p "test_editorial_visual_storyboard.py" -v
  python -m unittest discover -s tests -p "test_editorial_visual_workflow.py" -v
  python -m unittest discover -s tests -p "test_editorial_shot_templates.py" -v
  python -m compileall -q core tests tools
  ```
- 确认合法合成图片返回技术预检通过，但仍标记需要人工权利审核。
- 确认缺失 SHA、视频素材、超像素图片均 fail closed；CLI 退出码符合约定。新增测试会调用 CLI 的 `main()` 并验证退出码 0/3。
- 确认报告 JSON 不含临时素材根目录绝对路径；预检前后 manifest 和素材 SHA 不变；没有生成图片或视频。
- 不运行完整 `render_video`，不启动 FFmpeg，不执行 editorial_lab samples/--run，不刷新数据，不发布。

## 交付
只新增独立 Windows 报告：
`新探索/06_文档/本机测试报告/AI-CAR-VISUAL-INGEST-001-Windows.md`

报告必须记录逐项命令、退出码、测试数、失败 traceback（如有）、合成素材只读性证据和 clean 状态。任何失败如实报告，不得修改源码、测试或任务文件来“修绿”。

## 分工
- ChatGPT：实现代码、测试和任务文档；根据 Windows 报告修复。
- 豆包：只做独立 Windows 验收和报告，不修改源码/测试/任务规范。
- 用户：通知豆包拉取本分支最新代码，按当前任务入口执行。

## 严格禁止
- 不接入或下载任何真实车型素材；不抓取厂商/媒体网页图片。
- 不修改、复制、移动、删除用户素材或 manifest。
- 不生成静态预览图、contact sheet 或视频；不运行 FFmpeg。
- 不运行真实 editorial_lab、samples、--run、数据刷新或发布。
- 不触碰 main、009-R2，不启动 010。
- 不 stash、reset、clean、force push；不创建或合并 PR。
