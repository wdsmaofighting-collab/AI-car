# AI-CAR-VISUAL-COPY-005 独立测试报告

- 任务：视觉素材、分镜工作流、照片合成与并发安全复验
- 分支：`feat/ai-car-visual-copy-upgrade`
- 基线：`2c371152df60b5f227cbca67c558dd299b4cbf96`（提交信息 `docs(status): finalize Windows test entry and concurrency loop`）
- 测试角色：豆包（仅独立测试、变异验证、问题复现与报告）
- 结论：**功能测试通过；变异验证未全部达标；官方 Windows 执行器存在语法错误，无法直接运行。**

## 一、环境与执行方式

| 项目 | 值 |
| --- | --- |
| 操作系统 | Windows 10（10.0.19045） |
| Shell | PowerShell 7.6.4 |
| Python | 3.13.18 |
| Pillow | 13.0.0 |
| 代码位置 | 仓库外 detached worktree，HEAD `2c37115` |
| 测试后 worktree | `git status --porcelain` 为 0 行 |
| compileall | 退出码 0 |

### P1：官方执行器无法启动

优先执行 `新探索/06_文档/豆包执行中心/运行_VISUAL-COPY-005_Windows.ps1` 时，PowerShell 在解析阶段直接失败：

```text
ParserError:
Line 49: Unexpected token 'concurrency-init-10-rounds" -Arguments @("-c", $Concurren …
Line 64: The string is missing the terminator: ".
```

定位到第 48 行：`$ConcurrencyCode = "... sys.exit(1)')` 末尾缺少闭合双引号，导致第 49 行字符串被吞并。脚本在执行任何测试前即终止，未产生执行器日志。

为继续完成复验，按执行器与任务文件定义的相同命令手工执行了：8 组定向 unittest、compileall、并发初始化 10 轮、全量 3 轮。完整日志与变异脚本归档在系统 `%TEMP%\AI-CAR-VISUAL-COPY-005-manual-*`，未复制进仓库。

## 二、定向测试

| 测试文件 | 用例数 | 结果 | 耗时 |
| --- | ---: | --- | ---: |
| test_receipt_history_and_move.py | 35 | OK | 15.23s |
| test_editorial_visual_plan.py | 10 | OK | 0.14s |
| test_editorial_visual_assets.py | 10 | OK | 0.11s |
| test_editorial_visual_media.py | 17 | OK | 1.10s |
| test_editorial_visual_storyboard.py | 9 | OK | 0.002s |
| test_editorial_visual_workflow.py | 14 | OK | 0.31s |
| test_photo_composition.py | 9 | OK | 0.07s |
| test_editorial_shot_templates.py | 7 | OK | 0.002s |

合计 111 项定向用例全部通过。

上一轮阻塞缺陷已修复并验证：

- `visual_workflow.py` 已补充 `from PIL import Image`；
- `test_renders_frame_from_photo_shot_motion_preset` 不再报 `NameError`；
- 新增的 `render_storyboard_frame`、`EditorialStoryboardScene`、照片合成与三类选题模板测试均通过。

## 三、并发初始化与全量回归

并发初始化测试连续 10 轮：**10/10 通过，exit=0**，未出现 `_mechanism.json` 的 `PermissionError` / `WinError 5`。

全量回归：

| 轮次 | 用例数 | 结果 | 耗时 |
| --- | ---: | --- | ---: |
| 第 1 轮 | 336 | OK | 44.74s |
| 第 2 轮 | 336 | OK | 42.99s |
| 第 3 轮 | 336 | OK | 41.97s |

合计 1008 次用例执行，无失败、无错误、无跳过异常。

## 四、定向变异

方法：把 `新探索/05_脚本` 复制到仓库外临时目录，修改副本源码后运行对应测试；正式 worktree 不动。M1 运行 20 轮，其余各 1 轮。

### 既有守卫

| 编号 | 变异 | 结果 |
| --- | --- | --- |
| M1 | 机制标记读写去掉跨进程锁 | **SURVIVED（0/20 失败）** |
| M2 | 删除 `asset_root_ref` | KILLED（KeyError） |
| M3 | 去掉 path 正斜杠归一 | **SURVIVED** |
| M4 | 跳过车型身份复核 | KILLED |
| M5 | 跳过 rights 元数据复核 | KILLED |
| M6 | 删除像素上限 | KILLED |
| M7 | 放宽时间线连续性 | KILLED（gap、overlap 均失败） |
| M8 | 移除照片角色绑定校验 | KILLED |
| M9 | 允许 video 进入 photo 镜头 | KILLED |
| M10 | workflow 跳过图片解码 | KILLED |
| M11 | 绕过 shot_id → asset_id，直接取任意照片 | **SURVIVED** |
| M12 | 删除 motion progress 边界 | KILLED |
| M13 | 允许未知 motion preset | KILLED |

### 本轮新增模块

| 编号 | 变异 | 结果 |
| --- | --- | --- |
| N1 | `render_storyboard_frame` 忽略绝对时间，固定取 0ms | KILLED（progress 由 0.5 变 0.0） |
| N2 | 图形镜头跳过 graphic_renderer 回调 | KILLED（回调调用记录为空） |
| N3 | 接受超出时间线的 time_ms | KILLED |
| N4 | 接受错误尺寸的回调输出 | **SURVIVED** |
| N5 | 绕过底层 Scene.frame，直接生成黑底 | KILLED（scene 调用记录为空） |
| N6 | 绕过照片 Ken Burns 运镜，改为静态 resize | **SURVIVED** |
| N7 | 跳过 photo_box 区域校验 | KILLED |
| N8 | 跳过 border_width 校验 | KILLED |
| N9 | 删除模板 evidence_ids 强制校验 | KILLED |
| N10 | 删除模板 photo role 映射校验 | KILLED |
| N11 | storyboard 丢弃 voiceover/overlay/evidence_ids | KILLED |
| N12 | Scene 适配器放宽 progress 上界 | KILLED |
| N13 | Scene 适配器跳过 graphic_renderer 前置校验 | KILLED（修正变异体后有效） |

统计：26 个有效变异体中 21 个被杀死，5 个存活。

## 五、测试盲区复现

### 1. M11：两张照片时未验证 shot_id 与 asset_id 的绑定

现有 workflow 测试只使用一张照片，因此“直接取 images 中第一张”仍可通过。双照片探针结果：

- 正式实现：`second_pixel=(0, 0, 200)`，正确返回第二张蓝色照片；
- M11 变异：`second_pixel=(200, 0, 0)`，错误返回第一张红色照片。

风险：多车对比成片可能把 A 车照片渲染到 B 车镜头，且测试不会报警。

建议：workflow 集成测试至少放两张不同颜色照片，分别调用 `render_photo_shot_frame(package, "second", ...)`，断言像素颜色与对应 asset_id 一致。

### 2. N4：回调错误尺寸未被测试捕获

任务要求“接受错误尺寸回调输出”必须被 timeline router 测试杀死，但现有 14 项 workflow 测试没有该用例。

探针结果：

- 正式实现：`wrong_size=REJECTED:graphic_renderer 必须返回指定尺寸的 PIL Image`
- N4 变异：`wrong_size=ACCEPTED:(10, 10)`

建议：新增测试，让 graphic_renderer 返回 `(10, 10)`，期望 `VisualAssetError` 且消息包含“指定尺寸”。

### 3. N6：照片运镜被替换为静态缩放未被捕获

现有合成测试只断言单帧尺寸、颜色和原图不变，没有比较不同进度下的画面差异。

探针：同一照片区域分别渲染 progress=0.2 与 0.8，计算帧差：

- 正式实现：`motion_bbox=(20, 20, 180, 180)`，画面发生变化；
- N6 变异：`motion_bbox=None`，两帧完全相同。

建议：新增测试断言两个进度的照片区域不完全相同；同时保留“原图不变”断言。

### 4. M1：机制锁变异仍无法被捕获

将 `enable_mechanism` / `mechanism_state` 的锁替换为 `nullcontext` 后，并发初始化测试连续 20 轮全部通过（0/20 失败）。功能层面 10 轮并发和 3 轮全量均未复现旧错误，但测试仍不能证明“删除锁会被发现”。

建议：用 `multiprocessing.Barrier` 或共享启动事件让子进程同时进入 `enable_mechanism`；并增加“只生成一个合法标记、无临时文件残留、无异常退出”的聚合断言。

### 5. M3：路径分隔符回归仍未被捕获

现有夹具只有单层文件名 `wish.jpg`，Windows 上无分隔符可替换。嵌套目录探针：

- 正式实现：`nested_path=sub/car.jpg`
- M3 变异：`nested_path=sub\car.jpg`

建议：路径夹具增加 `sub/car.jpg`，断言输出必须为 `sub/car.jpg` 且不含反斜杠。

## 六、功能结论

- 素材清单、精确车型匹配、权利元数据、像素上限、真实解码：通过。
- 分镜连续时间线、照片角色绑定、视频误绑拒绝：通过。
- 照片/图形镜头按绝对时间分派、回调契约、越界与布尔时间拒绝：通过。
- 照片合成、原图保护、render_video Scene 适配器：通过。
- 三类选题模板、证据/口播/覆盖层字段保留：通过。
- 并发机制初始化与全量回归：连续多轮稳定通过。

本轮未发现新的功能性代码缺陷。需要修复的是官方执行器语法错误，以及上述 5 个测试强度缺口；在这些缺口补齐前，不能把“变异全部可捕获”作为已达成结论。

## 七、安全边界与脱敏

- 未修改源代码、测试代码、任务文件或规范；
- 未下载车型素材，未提交 manifest、图片、视频、音频或凭据；
- 未运行 editorial_lab 真实生产、samples、`--run`、数据刷新、真实渲染或发布；
- 未覆盖 009-R2，未启动 010，未合并 main，未创建 PR；
- 报告不包含本机绝对路径、用户名或凭据。
