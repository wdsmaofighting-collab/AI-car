# AI-CAR-VISUAL-REVIEW-GATE-002：人工复核收据与分镜绑定门

## 任务状态
ChatGPT 已推送实现与测试，等待豆包 Windows 独立验收。目标分支：feat/ai-car-visual-copy-upgrade。执行前必须拉取最新分支并记录完整 HEAD SHA。

## 前置结论
- AI-CAR-VISUAL-COPY-005-R4：通过。
- AI-CAR-VISUAL-INGEST-001：Windows 独立验收通过，报告为 新探索/06_文档/本机测试报告/AI-CAR-VISUAL-INGEST-001-Windows.md。
- 本任务只增加人工复核收据验证，不接入真实素材、不生成媒体、不授权渲染。

## 本批实现
- 新增 core/editorial/visual_review_gate.py：验证人工复核收据是否与当前 manifest 原始字节 SHA、每张素材 SHA、车型/年款/配置/角色精确绑定；收据必须完整覆盖 manifest 素材集合；校验审核状态、审核人标识、带时区时间、用途范围、身份确认和权利确认。
- 收据重复 JSON 键、缺项、多项、身份漂移、manifest/素材/分镜请求 SHA 漂移、校验期间并发修改、时间无时区、用途不符均 fail closed。
- 校验完整视觉计划与分镜，保证 required roles 已精确匹配，photo shots 能绑定到当前计划。
- 输出不得包含本机绝对路径、授权正文或素材二进制；始终声明 legal_authorization_verified=false、rendered=false、files_modified=false。
- 新增 tools/visual_review_preflight.py：读取 manifest、review、subjects、shots 四个输入，输出只读 JSON 摘要；退出码 0=ready、3=gate 未通过、2=request JSON 输入错误。
- 新增 tests/test_editorial_visual_review_gate.py，仅使用程序生成合成图片；覆盖 CLI 退出码、manifest/素材/分镜指纹、身份/权利确认、重复键、用途最小权限、校验期间 manifest/素材并发变更等路径。

## Windows 验收
在仓库外 detached worktree 执行。主工作区若有未提交改动，不 stash/reset/clean，不切换主工作区分支。

从 新探索/05_脚本 目录运行：
    python -m unittest discover -s tests -p "test_editorial_visual_review_gate.py" -v
    python tools/visual_review_preflight.py --help
    python -m unittest discover -s tests -p "test_editorial_visual_intake.py" -v
    python -m unittest discover -s tests -p "test_editorial_visual_assets.py" -v
    python -m unittest discover -s tests -p "test_editorial_visual_plan.py" -v
    python -m unittest discover -s tests -p "test_editorial_visual_media.py" -v
    python -m unittest discover -s tests -p "test_editorial_visual_storyboard.py" -v
    python -m unittest discover -s tests -p "test_editorial_visual_workflow.py" -v
    python -m unittest discover -s tests -p "test_editorial_shot_templates.py" -v
    python -m compileall -q core tests tools

必须独立验证：
1. 合法人工收据通过，但 legal_authorization_verified 始终为 false。
2. manifest 任意字节变化使旧收据失效；主体或镜头内容/顺序/时长变化也使旧收据失效。
3. 素材 SHA、车型身份、年款、配置、角色任一不符均失败。
4. 人工身份/权利确认必须严格为布尔 true。
5. 收据素材集合必须与 manifest 精确相等；重复/缺失/额外 asset_id 拒绝。用途必须严格等于 pre_render_validation，不能附带更宽权限。
6. 时间戳必须含时区；重复 JSON 键拒绝。
7. 缺 SHA、缺照片角色、错误分镜均 fail closed；校验期间 manifest 或素材发生并发修改时必须拒绝。
8. 测试前后 manifest 和素材 SHA 不变，无媒体输出，worktree clean。

## 报告
只新增：
新探索/06_文档/本机测试报告/AI-CAR-VISUAL-REVIEW-GATE-002-Windows.md
报告记录 OS、PowerShell、Python、Pillow、完整 HEAD SHA、逐项命令/退出码/测试数、失败 traceback、文件树/SHA 只读证据、测试前后 worktree 状态。

## 严格禁止
- 不修改源码、测试、任务规范或其他文件；只新增上述报告。
- 不接入、下载或复制真实车型素材。
- 不生成静态帧、contact sheet、视频或音频；不启动 FFmpeg。
- 不运行真实 editorial_lab、samples、--run、数据刷新或发布。
- 不触碰 main、009-R2，不启动 010。
- 不 stash、reset、clean、force push；不创建或合并 PR。
