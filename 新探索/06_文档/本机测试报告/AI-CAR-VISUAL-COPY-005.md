# AI-CAR-VISUAL-COPY-005 独立测试报告

- 任务：视觉素材、分镜工作流与并发安全复验
- 分支：`feat/ai-car-visual-copy-upgrade`
- 基线：`89073db9d4e6f48b54e80865bdd7150889eaef36`（提交信息 `Normalize task checklist formatting`）
- 测试角色：豆包（仅独立测试、变异验证、问题复现与报告；未修改任何开发代码或测试代码）
- 结论：**不通过。存在 1 个 P0 阻塞缺陷；并发修复功能表现正常，但并发变异无法被现有测试捕获；路径分隔符变异仍逃逸。**

## 一、环境与基线

| 项目 | 值 |
| --- | --- |
| 操作系统 | Windows 10（10.0.19045） |
| Shell | PowerShell 7.6.4 |
| Python | 3.13.18 |
| Pillow | 13.0.0 |
| 测试方式 | 独立 detached 源码快照，仓库外执行 |
| 远端基线 | `89073db9d4e6f48b54e80865bdd7150889eaef36` |

说明：测试期间 `github.com:443` 多次出现 `Recv failure: Connection was reset` / `Could not connect to server`，`git fetch` 连续失败。为锁定任务要求的精确提交，改用官方 codeload 按 SHA 下载源码压缩包并在仓库外解压测试；未使用工作区本地修改，未改动任何源码。因无 `.git` 元数据，本文以“快照内源文件未被修改、测试仅产生并清理 `__pycache__`”作为洁净性核对，而不是 `git status` 结果。

## 二、定向测试

命令统一为：

```powershell
python -m unittest discover -s "新探索/05_脚本/tests" -p "<测试文件>" -v
```

| 测试文件 | 用例数 | 结果 | 耗时 |
| --- | ---: | --- | ---: |
| test_receipt_history_and_move.py | 35 | OK | 14.99s |
| test_editorial_visual_plan.py | 10 | OK | 0.13s |
| test_editorial_visual_assets.py | 10 | OK | 0.19s |
| test_editorial_visual_media.py | 17 | OK | 0.55s |
| test_editorial_visual_storyboard.py | 9 | OK | 0.002s |
| test_editorial_visual_workflow.py | 5 | **FAILED（errors=1）** | 0.11s |

### P0 失败：照片镜头帧渲染抛出 NameError

失败用例：`test_renders_frame_from_photo_shot_motion_preset`

```text
ERROR: test_renders_frame_from_photo_shot_motion_preset
  File ".../tests/test_editorial_visual_workflow.py", line 57, in test_renders_frame_from_photo_shot_motion_preset
    frame = render_photo_shot_frame(package, "hero", 0.5, (360, 640))
  File ".../core/editorial/visual_workflow.py", line 84, in render_photo_shot_frame
    if not isinstance(image, Image.Image):
NameError: name 'Image' is not defined. Did you mean: 'image'?
```

原因定位：`visual_workflow.py` 使用了 `Image.Image` 做类型校验，但文件顶部只从 `visual_media` 导入了 `open_image_asset`、`photo_motion_frame`、`resolve_plan_assets`，没有 `from PIL import Image`。

影响：所有“从 package 按 shot_id 渲染照片帧”的调用都会在参数校验阶段直接崩溃；这是后续真实视频渲染接入的必经入口，属于 P0 阻塞。

复现步骤：

1. 检出基线 `89073db`，进入 `新探索/05_脚本`；
2. 执行 `python -m unittest discover -s tests -p "test_editorial_visual_workflow.py" -v`；
3. 观察 `test_renders_frame_from_photo_shot_motion_preset` 稳定报 `NameError`。

该失败在 3 轮全量回归中 3/3 复现，不是偶发。

## 三、并发初始化（机制标记）

对 `test_mechanism_marker_initialization_is_multiprocess_safe` 连续运行 10 轮：

- 结果：**10/10 通过，exit=0**；
- 单轮约 0.6–0.9s；
- 未再出现 004 阶段的 `_mechanism.json` `PermissionError` / `WinError 5`。

在 3 轮全量回归（每轮 311 项）中，也未出现该并发失败。说明“检查与写入同锁”的修复在功能层面有效。

## 四、全量回归

命令：`python -m unittest discover -s "新探索/05_脚本/tests" -v`

| 轮次 | 用例数 | 结果 | 耗时 | 失败项 |
| --- | ---: | --- | ---: | --- |
| 第 1 轮 | 311 | FAILED（errors=1） | 43.32s | test_renders_frame_from_photo_shot_motion_preset |
| 第 2 轮 | 311 | FAILED（errors=1） | 43.45s | 同上 |
| 第 3 轮 | 311 | FAILED（errors=1） | 43.82s | 同上 |

结论：除上述 P0 外，其余 310 项连续 3 轮通过；失败是确定性代码缺陷，不是环境抖动。

## 五、定向变异

方法：将 `新探索/05_脚本` 复制到仓库外临时目录，修改副本源码后运行对应测试；正式快照不改动。并发变异运行 20 轮，其余各 1 轮。

| 编号 | 变异 | 预期捕获测试 | 结果 |
| --- | --- | --- | --- |
| M1 | `enable_mechanism` / `mechanism_state` 去掉机制锁（改 `nullcontext`） | 并发初始化测试 | **SURVIVED（0/20 失败）** |
| M2 | 删除 plan 的 `asset_root_ref` | 路径契约测试 | KILLED（KeyError） |
| M3 | 去掉 path 的 `.replace(os.sep, "/")` | 路径契约测试 | **SURVIVED** |
| M4 | 跳过素材车型身份复核 | media 身份篡改测试 | KILLED |
| M5 | 跳过 rights 元数据复核 | media 权利篡改测试 | KILLED |
| M6 | 删除像素上限判断 | 图片安全测试 | KILLED |
| M7 | 放宽时间线连续性（允许空档/重叠） | storyboard 时间测试 | KILLED（gap、overlap 均失败） |
| M8 | 移除照片角色绑定校验 | storyboard 角色测试 | KILLED |
| M9 | 允许 video 进入 photo 镜头 | storyboard 媒体类型测试 | KILLED |
| M10 | workflow 跳过真实图片解码 | workflow 解码测试 | **无法判定**（基线本身已因 NameError 失败） |
| M11 | 绕过 shot_id → asset_id，直接取任意图片 | workflow 帧测试 | **无法判定**（同上） |
| M12 | 删除 progress 边界检查 | motion 参数测试 | KILLED |
| M13 | 允许未知 motion preset | motion preset 测试 | KILLED |

### M1：机制锁变异存活

将两处 `with _key_lock(path, runtime):` 替换为 `with contextlib.nullcontext():`，恢复无锁 check-then-act，连续 20 轮并发初始化测试全部通过（0/20 失败）。说明该测试目前无法证明“锁被删除会被发现”，可能原因：子进程启动与首次 `enable_mechanism` 的时序被自然串行化，竞争窗口未被触发。功能修复本身在 10 轮 + 3 轮全量中未复现旧错误，但**测试强度不足以守护该修复**。

### M3：反斜杠路径变异存活

去掉 `.replace(os.sep, "/")` 后，现有 plan 测试仍全部通过。原因是夹具只使用单层文件名 `wish.jpg`，Windows 上 `os.path.relpath` 返回的单层路径不含分隔符，断言 `path == "wish.jpg"` 与“不含双反斜杠”都无法区分。

嵌套目录探针（`assets/sub/car.jpg`）结果：

- 正式实现：`path=sub/car.jpg`
- M3 变异：`path=sub\car.jpg`

即现有测试无法捕获该回归；真实素材若放在子目录，路径契约会失效并可能影响后续按路径查找。

## 六、compileall 与洁净性

- `compileall` 覆盖 `publish_gate.py`、`visual_plan.py`、`visual_media.py`、`visual_storyboard.py`、`visual_workflow.py` 及三个测试文件：**exit=0**。
- 测试产生的 `__pycache__` 已清理。
- 未修改源码、测试、规范或任务文件；未下载任何车型素材；未运行 editorial_lab 生产、samples、`--run`、数据刷新、真实渲染或发布；未覆盖 009-R2；未启动 010；未合并 main；未创建 PR。

## 七、结论与建议

**验收结论：不通过（P0 阻塞）。**

必须修复：

1. `visual_workflow.py` 补充 `from PIL import Image`，并重跑 workflow 定向测试与全量回归。
2. 修复后重跑 M10、M11；当前这两项因基线崩溃无法判断测试是否有效。

测试强度改进（不阻塞功能，但阻塞“变异可捕获”目标）：

3. 机制锁测试改为确定性并发：让所有子进程在 `multiprocessing.Barrier` 或共享启动事件上同步，再同时进入 `enable_mechanism`；或增加“多次并发初始化 + 校验只产生一个合法标记、无临时文件残留”的断言。当前 0/20 的结果不能作为锁有效的证明。
4. plan 路径夹具增加嵌套目录（如 `sub/car.jpg`），断言输出必须为 `sub/car.jpg` 且不含反斜杠；现有单层夹具无法捕获 M3。

本轮未发现素材身份、权利元数据、像素上限、像素解码、分镜连续性、照片角色绑定、视频误绑、motion 参数边界方面的功能回归；这些守卫的定向变异均被现有测试杀死。

## 八、脱敏声明

本报告未包含本机绝对路径、用户名、凭据、manifest 内容或任何素材文件。
