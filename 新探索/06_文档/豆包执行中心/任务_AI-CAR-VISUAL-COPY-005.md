# AI-CAR-VISUAL-COPY-005：视觉素材、分镜工作流与并发安全复验

## 任务状态
当前任务。执行前拉取本分支最新 HEAD，并记录完整 SHA。

## 分工
- ChatGPT：负责实现代码、补充测试、修复缺陷和维护任务入口。
- 豆包：只负责独立测试、变异验证、问题复现和报告；不得修改源代码或测试代码。
- 用户：只需通知豆包拉取最新分支并执行本任务。

## 本轮变更与目标
1. `publish_gate.enable_mechanism` 与 `mechanism_state` 使用同一跨进程锁，串行化机制标记读取/初始化，避免 Windows 下并发读写 `_mechanism.json` 时 `os.replace` 触发 WinError 5。
2. `build_visual_plan` 明确声明 `asset_root_ref=manifest.asset_root`、`asset_path_base=manifest_asset_root`；素材 path 相对 manifest asset_root，统一使用正斜杠，不输出根目录绝对路径。
3. 新增并发机制初始化测试和路径契约测试。
4. 新增 `visual_media.py`：plan 按 asset_id 回查 manifest，复核车型身份、角色、媒体类型、路径及权利元数据；图片实际解码、EXIF 方向归一、RGB 输出和像素上限；支持等比例 cover 裁切与圆角照片面板合成。
5. 分镜计划拒绝空主体和重复/非法角色；新增对应测试。
6. 新增 `visual_storyboard.py`：把照片镜头与图形镜头编译为连续时间线；照片镜头必须引用已就绪 plan 中精确主体/角色的 image asset_id；拒绝时间空档、重叠、重复镜头 ID、视频误入照片入口及图形镜头伪绑定照片。输出仅含稳定 asset_id，不输出本机路径。
7. 新增 `visual_workflow.py`：串联 build_visual_plan、resolve_plan_assets、build_visual_storyboard 和 open_image_asset，统一构建渲染前 package；缺图/配置不匹配/镜头绑定错误/图片解码失败均 fail closed，不写文件、不渲染。
8. `visual_media.py` 新增 `photo_motion_frame`：提供 static/push_in/pull_out/pan_left/pan_right/drift_up 六种确定性 Ken Burns 单帧生成；校验进度、尺寸和运动预设，不拉伸图像、不改写照片内容。照片镜头可声明 motion，默认 push_in；`render_photo_shot_frame` 按 shot_id、progress 和输出尺寸直接生成指定镜头帧。
9. 修复 `visual_workflow.py` 照片帧入口缺少 `PIL.Image` 导入的问题；新增 `render_storyboard_frame(package, time_ms, size, graphic_renderer=...)`，按绝对时间定位唯一镜头，照片镜头走真实照片运镜，图形镜头走显式回调；拒绝越界时间、布尔时间、缺失图形回调及回调输出尺寸错误。新增对应集成测试并从 `core.editorial` 导出。
10. 新增 `core/motion/photo_composition.py`：`compose_scene_with_photo` 将真实照片按显式画面区域合成到既有 `Scene.frame()` 输出，照片使用 Ken Burns 动态裁切并保留圆角/描边；`PhotoCompositeScene` 提供与现有 `render_video(scene, ...)` 一致的 `frame(progress)` 接口，使照片主视觉层可直接接入现有逐帧 FFmpeg 编码管线，不改变原有安全落盘逻辑。新增合成、尺寸/类型校验、原图不变性和 render-compatible adapter 测试。
11. 新增 `core/editorial/shot_templates.py`：为 `same_price_ev`、`payback_hev`、`parking_fit` 三类选题提供照片优先、图形解释交替的 6 镜头模板；模板不硬编码车型参数，实拍角色必须由 manifest role 映射显式提供，每镜必须关联 evidence_ids、voiceover 和 overlay。
12. `visual_storyboard.py` 保留每镜 `voiceover`、`overlay`、`evidence_ids`，并校验其类型与 evidence ID 唯一性；`core.editorial` 导出 `build_topic_shots`。新增模板连续时间线、照片/图形比例、素材角色缺失、证据缺失、口播缺失及 storyboard 字段保留测试。
13. 新增 `EditorialStoryboardScene`：将整条 storyboard 封装为 `frame(progress)`，与现有 `core.motion.render.render_video(scene, ...)` 的 Scene 接口一致；按总时长映射照片/图形镜头，图形镜头缺少 renderer 时在构造阶段拒绝。未修改 FFmpeg 编码、原子临时文件和 no-overwrite 定稿逻辑。
14. 新增 `运行_VISUAL-COPY-005_Windows.ps1`：在仓库外 detached worktree 中自动执行 8 组定向测试、compileall、并发机制初始化测试连续 10 轮和 3 轮全量 unittest；日志写入 `%TEMP%`，不污染仓库。新增 storyboard Scene adapter 的集成测试。

## 测试步骤
1. 仓库外 detached worktree，记录 OS、Python、HEAD。
2. 定向运行：
   - `python -m unittest discover -s "新探索/05_脚本/tests" -p "test_receipt_history_and_move.py" -v`
   - `python -m unittest discover -s "新探索/05_脚本/tests" -p "test_editorial_visual_plan.py" -v`
   - `python -m unittest discover -s "新探索/05_脚本/tests" -p "test_editorial_visual_assets.py" -v`
   - `python -m unittest discover -s "新探索/05_脚本/tests" -p "test_editorial_visual_media.py" -v`
   - `python -m unittest discover -s "新探索/05_脚本/tests" -p "test_editorial_visual_storyboard.py" -v`
   - `python -m unittest discover -s "新探索/05_脚本/tests" -p "test_editorial_visual_workflow.py" -v`（含照片/图形镜头按绝对时间分派、回调契约、越界与布尔时间拒绝）
   - `python -m unittest discover -s "新探索/05_脚本/tests" -p "test_photo_composition.py" -v`（含现有 Scene 合成、render_video 兼容适配器、照片不变性）
   - `python -m unittest discover -s "新探索/05_脚本/tests" -p "test_editorial_shot_templates.py" -v`（含三类选题模板、时间线、证据/口播/覆盖层字段与素材角色绑定）
   - `python -m unittest discover -s "新探索/05_脚本/tests" -p "test_editorial_visual_workflow.py" -v` 新增 `EditorialStoryboardScene` 的整条 timeline `frame(progress)` 测试；也可运行 PowerShell 执行器 `运行_VISUAL-COPY-005_Windows.ps1` 一键执行上述 8 组定向测试、compileall 和 3 轮全量回归。
3. 并发初始化测试单独连续运行 10 轮；每轮记录退出码。PowerShell 执行器已自动重复该测试 10 轮。另对全量套件连续运行至少 3 轮，保留完整日志、失败用例名和 traceback。
4. 做定向变异：
   - 移除 `enable_mechanism` 的机制锁/恢复旧 check-then-act 行为，并发初始化测试必须失败或稳定触发竞争；
   - 删除 plan 的 `asset_root_ref` 或把 path 改为反斜杠时，路径契约测试必须失败；
   - 将 plan 中素材的车型身份、rights 元数据篡改，media resolver 测试必须失败；
   - 删除图片像素上限或跳过真实解码，图片安全测试必须失败；
   - 放宽 storyboard 连续时间校验、移除照片角色绑定或允许 video 进入 photo 镜头，storyboard 对应测试必须失败；
   - 在 workflow 中绕过 manifest 回查/图片解码，或在缺少必需照片时仍返回 ready，workflow 对应测试必须失败；
   - 绕过 shot_id 到 asset_id 的照片帧解析，或允许 graphic 镜头进入照片帧渲染入口，workflow 对应测试必须失败；
   - 删除 render_storyboard_frame 的绝对时间定位、将 graphic 镜头跳过回调、允许越界时间或接受错误尺寸回调输出，新增 timeline router 测试必须失败；
   - 绕过 `PhotoCompositeScene.frame(progress)` 的底层场景渲染、照片运镜、照片区域校验或原图保护，`test_photo_composition.py` 对应测试必须失败；
   - 删除 photo motion 的 progress 边界或允许未知 motion preset，媒体测试必须失败；
   - 删除模板的 evidence_ids 强制校验、移除 photo role 映射校验或让 storyboard 丢弃 voiceover/overlay/evidence_ids，`test_editorial_shot_templates.py` 必须失败；
   - 任一变异均在临时副本执行，不改正式 worktree。
5. 运行 compileall，记录退出码。
6. 检查 worktree clean；报告脱敏，不包含本机绝对路径、用户名、素材内容或凭据。

## 报告
PowerShell 执行器日志保存在系统 `%TEMP%` 目录。豆包汇总测试时将完整失败 traceback 和日志位置写入报告；不得把临时日志复制进仓库。
只新增 `新探索/06_文档/本机测试报告/AI-CAR-VISUAL-COPY-005.md`。报告须记录环境、基线 SHA、所有定向结果（含 visual_media、visual_storyboard、visual_workflow）、10 轮并发初始化结果、3 轮全量结果、变异结果、compileall 和 worktree 状态。

## 严格禁止
- 不修改源代码、测试代码、规范或任务文件。
- 不下载或采集车型素材，不提交本机 manifest、图片、视频、音频。
- 不运行 editorial_lab 真实生产、samples、--run、数据刷新、渲染或发布。
- 不覆盖009-R2评审素材，不启动010。
- 不 stash、reset、clean、force push；不合并 main，不创建或合并 PR。

## R1 增量复验（基于 2026-12-19 修复）

上轮独立报告 AI-CAR-VISUAL-COPY-005.md 已归档，不覆盖。ChatGPT 根据该报告完成以下修复/测试增强，豆包本轮只复验，不修改代码：

1. 修复 Windows 执行器 `$ConcurrencyCode` 的 PowerShell 字符串闭合问题，改为单引号 here-string，将完整 Python 多行脚本传给 `python -c`。注意：这只是代码修复，尚未在 PowerShell 上执行成功，必须由本轮 Windows 实测确认。
2. M1：并发初始化测试在每个子进程中包装 `_atomic_write_json`，在机制标记写入前写入独立进程标记并延迟 0.4 秒；所有子进程启动后断言只有一个进程进入标记写入临界区。移除机制锁的变异体必须被该测试杀死。
3. M3：素材计划夹具改为 `sub/<filename>` 嵌套路径，断言输出严格为 `sub/wish.jpg` 且不含任何反斜杠。必须在 Windows 环境验证。
4. M11：workflow 集成测试增加第二辆车型、第二张蓝色照片和独立 shot_id，渲染第二镜头时断言输出像素来自第二张照片，而非 package 中第一张照片。
5. N4：增加 graphic_renderer 返回 `(10, 10)` 错误尺寸图像的测试，必须抛出 `VisualAssetError`。
6. N6：增加有空间纹理的渐变照片，比较 push_in 在 progress 0.2 与 0.8 的照片区域帧，必须不同；同时保留原图不变测试。

### R1 执行要求

- 先确认当前分支 HEAD，记录完整 SHA；必须是本任务修复后的最新 HEAD，不得沿用旧基线 `2c37115`。
- 在仓库外 detached worktree 执行，先运行 `运行_VISUAL-COPY-005_Windows.ps1`。不得再以手工命令替代执行器；如果执行器失败，保留错误并单独定位。
- 8 组定向测试、compileall、并发初始化 10 轮、全量 3 轮全部记录。重点记录新增测试用例是否实际被发现。
- 在临时副本重新执行五个目标变异体 M1、M3、M11、N4、N6，必须全部 KILLED；另对上轮其余有效变异体做回归抽查。不得只写“预计会失败”，必须提供真实变异结果和触发的测试名。
- 对 M1，明确记录移除锁后 marker writer 数量与失败断言；对 M3，记录 Windows 输出分隔符；对 M11，记录第二镜头像素断言；对 N4/N6，记录对应断言。
- 检查 `git status --porcelain` 为 0 行；不运行真实渲染或发布。
- 只新增报告：`新探索/06_文档/本机测试报告/AI-CAR-VISUAL-COPY-005-R1.md`。不得覆盖旧报告，不得修改源码、测试或任务文件。
- 保持所有既有安全边界：不触碰 main、009-R2、010，不 stash/reset/clean/force push，不创建或合并 PR。
## R2 并发锁修复与复验（基于 AI-CAR-VISUAL-COPY-005-R1）

R1 的定向测试与变异测试通过，但全量第 3 轮发生 P1：`test_multiprocess_same_key_no_history_loss` 在 Windows 创建 `.lock` 时收到 `PermissionError [Errno 13]`。不能将其视为可忽略的偶发失败。

ChatGPT 已在本分支实施以下修复与测试增强：
1. `core/publish_gate.py::_key_lock`：将 `PermissionError` 作为潜在锁竞争处理，但只有锁路径确实存在时才重试；若锁路径不存在，立即重新抛出原始权限错误，保持 fail-closed。重试仍受 `LOCK_TIMEOUT_SECONDS` 限制，超时抛出既有锁超时异常。
2. `test_key_lock_retries_windows_permission_error_during_contention`：模拟 Windows 共享冲突，验证竞争锁释放后能够重试并进入临界区，退出后锁文件清理。
3. `test_key_lock_permission_error_without_lock_path_fails_closed`：验证没有竞争锁文件时，真实权限错误不会被吞掉或误进入临界区。
4. M1 测试在启动子进程前预建 runtime 目录。移除机制锁的变异体应真正让多个 writer 进入写入临界区，最终由 writer 数量断言失败，而不是因父目录不存在而提前 `FileNotFoundError`。
5. Windows 执行器增加 `test_multiprocess_same_key_no_history_loss` 连续 30 轮压力测试，单独记录步骤结果。

### R2 豆包复验要求

- 拉取本分支最新 HEAD，在仓库外 detached worktree 运行；记录完整 SHA、Windows、PowerShell、Python、Pillow 版本和测试前后 `git status --porcelain`。
- 必须先运行更新后的 `运行_VISUAL-COPY-005_Windows.ps1`，不得以手工命令替代。执行器应包含 8 组定向测试、compileall、同 key 并发写入 30 轮、机制初始化 10 轮、全量回归 3 轮。
- 确认两个新增 PermissionError 测试被发现并通过；保留 30 轮每轮结果、3 轮全量回归的完整失败 traceback（如有）。
- 在临时副本复验 M1：移除 `enable_mechanism` 的跨进程锁，确认 runtime 目录预建后多个 writer marker 被写入，并且测试因 writer 数量断言失败；不能接受 `FileNotFoundError` 作为击杀证据。
- 复验 M3、M11、N4、N6；继续对其余有效变异做回归抽查。所有变异只在临时副本执行。
- 验收条件：8 组定向测试全过、compileall 通过、同 key 压力 30/30、机制初始化 10/10、全量回归 3/3、目标变异均由行为断言 KILLED、worktree clean。任一全量回归并发失败均不得标记通过。
- 只新增报告 `新探索/06_文档/本机测试报告/AI-CAR-VISUAL-COPY-005-R2.md`；不覆盖 R1，不修改源码/测试/任务文件，不下载素材，不运行真实渲染或发布。
- 继续遵守既有边界：不触碰 main、009-R2、010；不 stash/reset/clean/force push；不创建或合并 PR。

## R3 集中开发批次与统一 Windows 验收（覆盖此前待执行的 R2 基线）

本轮采用集中开发后一次性集成测试。此前 R2 若尚未执行，不再要求豆包对旧 HEAD 单独启动一次 Windows 测试；请以当前分支最新 HEAD 为唯一基线，统一执行 R3。若 R2 已经执行并产生报告，保留 R2 报告作为历史记录，R3 仍须在最新 HEAD 重新完整验收。

### 本批追加代码与防御性校验

1. core/editorial/visual_workflow.py：EditorialStoryboardScene 构造时逐镜校验对象类型、shot_id 唯一性、start/duration/end 类型与连续性、visual_mode 合法性、照片 asset_id 对应的 PIL 图片是否真实存在，并确认最后镜头终点与 duration_ms 一致。损坏 package 在视频渲染开始前即 fail closed。
2. 同文件：frame(progress) 显式拒绝 NaN/Infinity 等非有限浮点值，避免 NaN 绕过普通大小比较后在时间换算阶段触发不透明异常。
3. visual_storyboard.py：evidence_ids 先 trim 再检查唯一性，避免带空格的同一证据 ID 绕过重复检查。
4. shot_templates.py：subject_id 与 evidence_ids 统一去除首尾空白；规范化后重复 evidence ID 直接拒绝，不再静默去重，避免证据关联被悄悄丢弃。
5. 新增回归测试：畸形时间线、缺失照片解码、总时长不匹配、NaN 进度、证据 ID 空白规范化与重复检测。

### R3 统一执行要求

- 只在最新分支 HEAD 上执行一次完整 Windows 验收；记录完整 SHA、Windows/PowerShell/Python/Pillow 版本和测试前后 worktree 状态。
- 必须执行 运行_VISUAL-COPY-005_Windows.ps1，保留全部日志；该脚本包括 8 组定向测试、compileall、同 key 并发 30 轮、机制初始化 10 轮、全量 unittest 连续 3 轮。
- 重点确认新增 Scene 时间线/NaN 测试、证据规范化测试均被发现并通过；同时复验 R2 的两个 PermissionError 锁测试和并发压力测试。
- 继续按本任务既有要求执行 M1、M3、M11、N4、N6 及有效变异回归抽查；变异只允许在临时副本执行，必须由行为断言击杀。
- 验收标准不变：定向测试、compileall、30/30 锁竞争、10/10 机制初始化、3/3 全量回归、变异和 clean worktree 全部满足，才可判定通过。
- 只新增报告 新探索/06_文档/本机测试报告/AI-CAR-VISUAL-COPY-005-R3.md；不得覆盖 R1/R2 历史报告。
- 豆包只负责独立验证和报告，不得修改源代码、测试代码或任务规范；不得执行真实素材渲染、发布、数据刷新，不触碰 main、009-R2、010，不 stash/reset/clean/force push，不创建或合并 PR。


## R4：修复 R3 两个阻塞缺陷后的统一 Windows 复验

R3 报告确认两个问题：时间线测试夹具只有一个镜头却访问第二个镜头；_key_lock 将 FileExistsError 与 PermissionError 合并处理，锁文件在异常处理前被释放时会错误抛出 FileExistsError。

ChatGPT 已在本分支修复：
1. 时间线夹具改为直接将唯一镜头的 start_ms 改为 1，使构造器因 start_ms 不等于 cursor=0 而稳定触发“时间线不连续”断言。照片素材缺失断言仍独立执行。
2. _key_lock 将 FileExistsError 与 PermissionError 分开处理。FileExistsError 直接按竞争重试，不再检查 lock 路径是否仍存在，消除异常发生后锁刚好被释放的 TOCTOU 竞态；PermissionError 仍仅在锁路径存在时重试，否则原样 fail closed。
3. 新增 test_key_lock_retries_file_exists_even_if_lock_disappears：模拟 O_EXCL 首次抛 FileExistsError 前竞争进程已删除锁文件，验证当前进程仍继续重试并成功获得锁；退出后锁文件必须清理。
4. 保留原有两个 PermissionError 回归测试，分别验证竞争重试与无锁文件时 fail closed。

### R4 执行要求

- 拉取 feat/ai-car-visual-copy-upgrade 最新 HEAD，在仓库外 detached worktree 执行；报告完整 SHA、Windows/PowerShell/Python/Pillow 版本和测试前后 worktree 状态。
- 必须运行官方运行_VISUAL-COPY-005_Windows.ps1，不得以手工测试替代。
- 先确认 test_editorial_visual_workflow 定向测试全绿；新增时间线夹具必须分别进入时间线连续性断言和照片缺失断言，不得再出现 IndexError。
- 确认 test_receipt_history_and_move 中三个锁相关用例均被发现并通过：PermissionError 竞争重试、PermissionError 无锁文件 fail closed、FileExistsError 锁释放竞态重试。
- 同 key 并发压力必须 30/30；机制初始化必须 10/10；全量 unittest 必须连续 3/3 全绿；compileall 通过。
- R3 变异结果中有效的 M1、M3、M11、N4、N6 及新增边界变异继续在临时副本复验。任何测试自身报错不得计为变异击杀；必须由预期行为断言击杀。
- 任一失败轮次均不得被后续通过轮次抵消；若有失败，停止验收并如实报告，不修改源码/测试/任务文件。
- 只新增报告 新探索/06_文档/本机测试报告/AI-CAR-VISUAL-COPY-005-R4.md，不覆盖 R1/R2/R3。
- 豆包仅负责独立测试和报告，不得修改源码、测试或任务文件；不得执行真实素材渲染、发布或数据刷新；不触碰 main、009-R2、010；不 stash/reset/clean/force push，不创建或合并 PR。
