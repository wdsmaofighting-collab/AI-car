# AI-CAR-VISUAL-COPY-005-R2 独立复验报告

- 任务：Windows 并发锁修复复验、30 轮同 key 压力、机制初始化 10 轮、全量回归 3 轮与变异复验
- 分支：`feat/ai-car-visual-copy-upgrade`
- 基线：`54d2629e089cb0efe4fd1ed294c2b5ef275c0e65`（`docs(status): point to VISUAL-COPY-005 R2 retest`）
- 测试角色：豆包（仅独立测试、变异验证、问题复现与报告；未修改源码、测试或任务文件）
- 结论：**R2 不通过。并发锁修复未覆盖 `FileExistsError` 的“锁已释放”窗口，同 key 压力第 8 轮、机制初始化第 2 轮、全量第 1 轮均出现同一类并发失败。**

## 一、环境与执行方式

| 项目 | 值 |
| --- | --- |
| 操作系统 | Windows 10（10.0.19045） |
| Shell | PowerShell 7.6.4 |
| Python | 3.13.18（项目 venv） |
| Pillow | 13.0.0 |
| 代码位置 | 仓库外 detached worktree，HEAD `54d2629` |
| 测试前 `git status --porcelain` | 0 行 |
| 测试后、写报告前 `git status --porcelain` | 0 行 |
| compileall | 退出码 0，无编译错误 |
| 执行器日志目录 | `%TEMP%\AI-CAR-VISUAL-COPY-005-20261219-111000` |

已按要求先运行更新后的官方执行器：

`新探索/06_文档/豆包执行中心/运行_VISUAL-COPY-005_Windows.ps1`

执行器正常启动并完成全部步骤；由于存在失败步骤，整体退出码为 1。未使用手工命令替代执行器。

## 二、执行结果总览

| 步骤 | 结果 |
| --- | --- |
| 8 组定向测试 | 7 组通过，`test_receipt_history_and_move` 失败 |
| compileall | 通过 |
| 同 key 并发写入 30 轮 | 第 8 轮失败，未完成 30 轮 |
| 机制初始化 10 轮 | 第 2 轮失败，未完成 10 轮 |
| 全量回归 3 轮 | 第 1 轮失败；第 2、3 轮通过 |
| 变异复验 | 26 个变异体均被杀死；M1 已由 writer 数量断言击杀 |
| R2 验收 | **不通过** |

## 三、定向测试

| 测试文件 | 用例数 | 结果 | 耗时 |
| --- | ---: | --- | ---: |
| test_receipt_history_and_move.py | 37 | **FAILED（1 failure）** | 15.789s |
| test_editorial_visual_plan.py | 10 | OK | 0.251s |
| test_editorial_visual_assets.py | 10 | OK | 0.159s |
| test_editorial_visual_media.py | 17 | OK | 1.092s |
| test_editorial_visual_storyboard.py | 9 | OK | 0.003s |
| test_editorial_visual_workflow.py | 16 | OK | 0.600s |
| test_photo_composition.py | 10 | OK | 0.311s |
| test_editorial_shot_templates.py | 7 | OK | 0.002s |

合计 116 项，其中 115 项通过、1 项失败。

两个新增 PermissionError 测试已被实际发现并通过：

- `test_key_lock_retries_windows_permission_error_during_contention`：通过；
- `test_key_lock_permission_error_without_lock_path_fails_closed`：通过。

但这两个测试只模拟了 `PermissionError` 路径，没有覆盖本次实际发生的 `FileExistsError` 逃逸路径。

### 定向失败：机制初始化并发测试

失败用例：`test_mechanism_marker_initialization_is_multiprocess_safe`

脱敏后的 traceback：

```text
FAIL: test_mechanism_marker_initialization_is_multiprocess_safe
  (test_receipt_history_and_move.ReceiptHistoryTests.test_mechanism_marker_initialization_is_multiprocess_safe)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_receipt_history_and_move.py", line 130, in test_mechanism_marker_initialization_is_multiprocess_safe
    self.assertEqual(codes, [0] * len(processes), results)
AssertionError: Lists differ: [0, 0, 0, 0, 0, 0, 0, 3] != [0, 0, 0, 0, 0, 0, 0, 0]

First differing element 7:
3
0
```

子进程输出：

```text
ERR FileExistsError [Errno 17] File exists:
'%TEMP%\p8_hist_53l5dfo4\runtime\gates\_mechanism.json.lock'
```

## 四、同 key 并发写入 30 轮

执行器运行结果：**第 1–7 轮通过，第 8 轮失败，随后停止**，未完成 30 轮。

脱敏后的完整失败 traceback：

```text
FAIL: test_multiprocess_same_key_no_history_loss
  (test_receipt_history_and_move.ReceiptHistoryTests.test_multiprocess_same_key_no_history_loss)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_receipt_history_and_move.py", line 306, in test_multiprocess_same_key_no_history_loss
    self.assertEqual(codes, [0, 0, 0, 0],
                     "并发写同一 key 必须串行化成功：%r" % (results,))
AssertionError: Lists differ: [0, 3, 0, 0] != [0, 0, 0, 0]

First differing element 1:
3
0
```

失败子进程：

```text
ERR FileExistsError [Errno 17] File exists:
'%TEMP%\p8_hist_ra0dfiw6\runtime\gates\本周_2026-12-21至12-27\2026-12-21_0700.json.lock'
```

## 五、机制初始化 10 轮

执行器运行结果：**第 1 轮通过，第 2 轮失败，随后停止**，未完成 10 轮。

脱敏后的失败信息：

```text
AssertionError: Lists differ: [0, 3, 0, 0, 0, 0, 0, 3] != [0, 0, 0, 0, 0, 0, 0, 0]

First differing element 1:
3
0
```

两个子进程均报：

```text
ERR FileExistsError [Errno 17] File exists:
'%TEMP%\p8_hist_o99eyppz\runtime\gates\_mechanism.json.lock'
```

## 六、全量回归 3 轮

| 轮次 | 用例数 | 结果 | 耗时 |
| --- | ---: | --- | ---: |
| 第 1 轮 | 341 | **FAILED（1 failure）** | 57.278s |
| 第 2 轮 | 341 | OK | 63.294s |
| 第 3 轮 | 341 | OK | 61.346s |

第 1 轮失败用例仍为 `test_multiprocess_same_key_no_history_loss`，结果为 `[0, 0, 0, 3]`，失败子进程报：

```text
ERR FileExistsError [Errno 17] File exists:
'%TEMP%\p8_hist_l6e82fs6\runtime\gates\本周_2026-12-21至12-27\2026-12-21_0700.json.lock'
```

第 2、3 轮通过不能抵消第 1 轮失败。R2 明确要求全量 3/3，且任何全量并发失败不得标记通过，因此本轮不满足验收条件。

## 七、根因分析

R2 当前实现位于 `core/publish_gate.py::_key_lock`：

```python
try:
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY | ..., 0o666)
    break
except (FileExistsError, PermissionError):
    if not os.path.exists(lock):
        raise
    if time.monotonic() >= deadline:
        raise RuntimeError("回执写入锁超时（%s）..." % lock)
    time.sleep(0.02)
```

问题在 `FileExistsError` 与 `PermissionError` 被合并处理后又统一做 `os.path.exists(lock)` 判断：

1. 进程 A 成功创建 `.lock`；
2. 进程 B 的 `os.open(..., O_EXCL)` 得到 `FileExistsError`；
3. 进程 A 在这两个动作之间完成写入并删除 `.lock`；
4. 进程 B 执行 `os.path.exists(lock)` 时锁已不存在，条件为假，执行 `raise`；
5. 原始 `FileExistsError` 被抛到调用方，导致并发写入失败。

本次三处失败全部是同一形态：`FileExistsError` 从 `_key_lock` 逃逸，而不是等待后重试。`os.path.exists` 的存在性检查只适用于 `PermissionError` 的“锁路径不存在则 fail closed”语义；`FileExistsError` 已经证明锁在打开时存在，应直接按竞争重试，不能再依赖随后可能已失效的路径检查。

R1 的 `PermissionError` 已被覆盖，但 R2 修复把原来的 `FileExistsError` 立即重试路径改成了“检查存在再重试”，引入了新的竞态窗口。

## 八、变异复验

方法：把 `新探索/05_脚本` 复制到仓库外临时目录，只修改副本源码后运行对应测试；正式 worktree 未改动。M1 运行 20 轮，其余各 1 轮。

### 五项重点变异

| 编号 | 变异 | 结果 | 证据 |
| --- | --- | --- | --- |
| M1 | 移除机制初始化的跨进程锁 | **KILLED（20/20 失败）** | `test_mechanism_marker_initialization_is_multiprocess_safe`：`8 != 1`，marker 为 8 个独立进程文件；runtime 已预建，未再出现 `FileNotFoundError` |
| M3 | 去掉路径正斜杠归一 | **KILLED** | `test_plan_declares_manifest_asset_root_as_path_base`：输出 `sub\wish.jpg`，断言发现反斜杠 |
| M11 | 绕过 shot_id 到 asset_id 绑定 | **KILLED** | `test_photo_shot_uses_its_bound_asset_not_first_package_image`：第二镜头像素 `(25,90,160) != (0,0,200)` |
| N4 | 接受错误尺寸的 graphic_renderer 回调 | **KILLED** | `test_timeline_router_rejects_wrong_graphic_renderer_size`：`VisualAssetError not raised` |
| N6 | 用静态缩放替代 Ken Burns 运镜 | **KILLED** | `test_photo_motion_changes_between_early_and_late_progress`：两个进度照片区域帧相同，断言必须不同失败 |

### 其余变异回归

| 编号 | 结果 | 触发测试 |
| --- | --- | --- |
| M2 删除 `asset_root_ref` | KILLED | `test_plan_declares_manifest_asset_root_as_path_base`（KeyError） |
| M4 跳过车型身份复核 | KILLED | `test_resolve_plan_rejects_tampered_vehicle_identity` |
| M5 跳过 rights 元数据复核 | KILLED | `test_resolve_plan_rejects_tampered_rights_metadata` |
| M6 删除像素上限 | KILLED | `test_open_image_asset_rejects_pixel_limit` |
| M7 放宽时间线连续性 | KILLED | `test_rejects_gap`、`test_rejects_overlap` |
| M8 移除照片角色绑定校验 | KILLED | `test_rejects_photo_role_not_in_plan` |
| M9 允许 video 进入 photo 镜头 | KILLED | `test_rejects_video_asset_in_photo_shot` |
| M10 workflow 跳过图片解码 | KILLED | `test_editorial_scene_adapter_renders_whole_photo_timeline` 等 4 项 |
| M12 删除 motion progress 边界 | KILLED | `test_photo_motion_frame_rejects_invalid_progress` |
| M13 允许未知 motion preset | KILLED | `test_photo_motion_frame_rejects_unknown_motion` |
| N1 忽略绝对时间 | KILLED | `test_editorial_scene_adapter_maps_progress_to_graphic_timeline` 等 |
| N2 跳过 graphic_renderer 回调 | KILLED | `test_timeline_router_dispatches_graphic_renderer` 等 |
| N3 接受越界 time_ms | KILLED | `test_timeline_router_rejects_out_of_range_time` |
| N5 绕过底层 Scene.frame | KILLED | `test_adapter_matches_render_video_scene_frame_contract` 等 |
| N7 跳过 photo_box 校验 | KILLED | `test_rejects_invalid_photo_region` |
| N8 跳过 border_width 校验 | KILLED | `test_rejects_invalid_border_parameters` |
| N9 删除模板 evidence_ids 校验 | KILLED | `test_missing_evidence_fails_closed` |
| N10 删除模板 photo role 映射校验 | KILLED | `test_missing_photo_role_mapping_fails_closed` |
| N11 storyboard 丢弃口播/覆盖层/证据 | KILLED | `test_storyboard_preserves_voiceover_overlay_and_evidence` |
| N12 Scene 适配器放宽 progress 上界 | KILLED | `test_editorial_scene_adapter_rejects_invalid_progress` |
| N13 跳过 graphic_renderer 前置校验 | 原变异体语法损坏，导入失败 | `unittest.loader._FailedTest`，不计为有效行为击杀 |
| N13b 修正缩进后的 N13 | KILLED | `test_editorial_scene_adapter_requires_graphic_renderer_up_front`：`VisualAssetError not raised` |

统计：25 个有效变异体全部被行为断言杀死；N13 原变异体仅因语法损坏导致导入失败，修正版 N13b 已被目标测试杀死。

## 九、结论

### 通过项

- 8 组定向测试中的 7 组全部通过，共 105 项；
- 两个新增 PermissionError 测试被发现并通过；
- compileall 通过；
- 五项重点变异与其余有效变异全部由行为断言杀死；
- M1 已改为 writer 数量断言击杀，不再依赖 `FileNotFoundError`；
- 测试前与写报告前 worktree 均为 clean。

### 阻塞项

- **P1：`_key_lock` 将 `FileExistsError` 与 `PermissionError` 合并后统一做 `os.path.exists` 检查，锁在检查前被释放时会重新抛出 `FileExistsError`。**
- 同 key 30 轮压力在第 8 轮失败；
- 机制初始化 10 轮在第 2 轮失败；
- 全量回归第 1 轮失败，3/3 未达成；
- 定向 `test_receipt_history_and_move` 也因同一问题失败。

**R2 验收不通过，不能进入真实素材接入与渲染阶段。**

修复方向：把 `FileExistsError` 单独处理为无条件竞争重试；只有 `PermissionError` 才检查锁路径是否存在，以保留“无锁路径的真实权限错误立即 fail closed”的语义。补充一个“`FileExistsError` 发生后锁已被释放”的回归测试。

## 十、安全边界

- 未修改源代码、测试代码、任务文件或规范；
- 未下载车型素材，未提交 manifest、图片、视频、音频或凭据；
- 未运行 editorial_lab 真实生产、samples、`--run`、数据刷新、真实渲染或发布；
- 未覆盖 009-R2，未启动 010，未合并 main，未创建 PR；
- 报告不包含本机绝对路径、用户名或凭据。
