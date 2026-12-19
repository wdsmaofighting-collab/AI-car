# AI-CAR-VISUAL-COPY-005-R1 独立复验报告

- 任务：视觉素材链路 R1 复验、五项重点变异验证与 Windows 执行器实测
- 分支：`feat/ai-car-visual-copy-upgrade`
- 基线：`6bba4ae69f8b1082978706b715c49a86ff9c785f`（`docs(status): point to VISUAL-COPY-005 R1 retest`）
- 测试角色：豆包（仅独立测试、变异验证、问题复现与报告；未修改源码、测试或任务文件）
- 结论：**定向测试、并发初始化、R1 五项重点变异全部通过；全量回归第 3 轮出现 1 个并发失败，R1 暂不通过。**

## 一、环境与执行器

| 项目 | 值 |
| --- | --- |
| 操作系统 | Windows 10（10.0.19045） |
| Shell | PowerShell 7.6.4 |
| Python | 3.13.18（项目 venv） |
| Pillow | 13.0.0 |
| 代码位置 | 仓库外 detached worktree，HEAD `6bba4ae` |
| 测试前 `git status --porcelain` | 0 行 |
| compileall | 退出码 0，无编译错误 |
| 有效日志目录 | `%TEMP%\AI-CAR-VISUAL-COPY-005-20261219-102824` |

官方执行器为 `新探索/06_文档/豆包执行中心/运行_VISUAL-COPY-005_Windows.ps1`，已实际运行，未使用手工命令替代。

### 执行器启动问题（环境相关，非产品代码失败）

前两次运行均在测试导入阶段失败，报 `ModuleNotFoundError: No module named 'PIL'`。原因是当前 PowerShell 中 `python` 是 Alias，指向豆包 sandbox runtime 的解释器，而不是项目 venv。

处理方式：在同一 PowerShell 会话中移除 `python` 别名，并把项目 venv 的 `Scripts` 目录置于 `PATH` 首位，确认 `Get-Command python` 指向 venv 后重新运行执行器。第三次运行正常启动并完成全部测试步骤。

失败日志目录：

- `%TEMP%\AI-CAR-VISUAL-COPY-005-20261219-102324`
- `%TEMP%\AI-CAR-VISUAL-COPY-005-20261219-102553`

该问题属于本机执行环境解释器选择问题，不是仓库代码缺陷；但说明执行器直接依赖环境中的 `python`，建议后续在脚本内显式使用 venv 解释器或先校验 `PIL` 可用性。

## 二、定向测试

| 测试文件 | 用例数 | 结果 | 耗时 |
| --- | ---: | --- | ---: |
| test_receipt_history_and_move.py | 35 | OK | 15.317s |
| test_editorial_visual_plan.py | 10 | OK | 0.143s |
| test_editorial_visual_assets.py | 10 | OK | 0.134s |
| test_editorial_visual_media.py | 17 | OK | 0.763s |
| test_editorial_visual_storyboard.py | 9 | OK | 0.003s |
| test_editorial_visual_workflow.py | 16 | OK | 0.325s |
| test_photo_composition.py | 10 | OK | 0.212s |
| test_editorial_shot_templates.py | 7 | OK | 0.002s |

合计 **114 项全部通过**。

R1 新增/增强用例已实际被发现并通过：

- `test_plan_declares_manifest_asset_root_as_path_base`：M3 嵌套路径断言；
- `test_photo_shot_uses_its_bound_asset_not_first_package_image`：M11 双照片绑定；
- `test_timeline_router_rejects_wrong_graphic_renderer_size`：N4 错误回调尺寸；
- `test_photo_motion_changes_between_early_and_late_progress`：N6 运镜差异；
- `test_mechanism_marker_initialization_is_multiprocess_safe`：M1 并发临界区。

## 三、并发初始化与全量回归

并发初始化测试连续 10 轮：**10/10 通过，exit=0**。

全量回归：

| 轮次 | 用例数 | 结果 | 耗时 |
| --- | ---: | --- | ---: |
| 第 1 轮 | 339 | OK | 48.176s |
| 第 2 轮 | 339 | OK | 45.346s |
| 第 3 轮 | 339 | **FAILED（failures=1）** | 44.611s |

### P1：第 3 轮并发回执测试失败

失败用例：`test_receipt_history_and_move.ReceiptHistoryTests.test_multiprocess_same_key_no_history_loss`

脱敏后的关键 traceback：

```text
FAIL: test_multiprocess_same_key_no_history_loss
  (test_receipt_history_and_move.ReceiptHistoryTests.test_multiprocess_same_key_no_history_loss)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_receipt_history_and_move.py", line 258, in test_multiprocess_same_key_no_history_loss
    self.assertEqual(codes, [0, 0, 0, 0],
                     "并发写同一 key 必须串行化成功：%r" % (results,))
AssertionError: Lists differ: [0, 3, 0, 0] != [0, 0, 0, 0]

First differing element 1:
3
0
```

其中一个子进程返回：

```text
ERR PermissionError [Errno 13] Permission denied:
'%TEMP%\p8_hist_klrm9q44\runtime\gates\本周_2026-12-21至12-27\2026-12-21_0700.json.lock'
```

失败点在 `.lock` 文件创建，不在回执内容校验。测试随后单独连续运行同一用例 30 轮，**30/30 通过**，说明该失败与全量套件负载、进程时序相关，是低概率并发问题，不是稳定必现。

### 根因判断

`core/publish_gate.py` 的 `_key_lock` 使用：

```python
fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY | ..., 0o666)
```

并且只捕获 `FileExistsError`。Windows 上当同名 `.lock` 已被其他进程打开时，`os.open(..., O_CREAT | O_EXCL)` 可能返回 `PermissionError`（Errno 13），而不是 `FileExistsError`。这与本次失败位置和错误码高度吻合。

影响：合法的并发回执写入可能直接失败，而不是等待锁释放；属于 Windows 并发可靠性缺陷，不只是测试抖动。由于本轮禁止修改代码，未对修复方案做验证。建议将 `PermissionError` 也视为锁竞争并重试至超时，或改用明确的跨进程文件锁机制。

R1 要求“3 轮全量全部通过”未达成，因此本轮不能判定验收通过。

## 四、定向变异验证

方法：把 `新探索/05_脚本`复制到仓库外临时副本，只修改副本源码，再运行对应测试；正式 worktree 未改动。五个重点变异 M1 运行 20 轮，其余各 1 轮；另对上一轮其余 21 个有效变异做回归。

### 五项重点变异

| 编号 | 变异 | 结果 | 触发测试与证据 |
| --- | --- | --- | --- |
| M1 | `enable_mechanism` / `mechanism_state` 去掉跨进程锁 | **KILLED（20/20 失败）** | `test_mechanism_marker_initialization_is_multiprocess_safe`：断言子进程返回码为 `[3,3,3,3,3,3,3,3] != [0,0,0,0,0,0,0,0]`。独立探针在预建 runtime 目录后测得 **8/8 个子进程都写入 marker**，证明锁删除后所有进程都进入临界区。当前测试首先因 marker 父目录不存在而报 `FileNotFoundError`，未走到“marker 数量必须为 1”的断言，但变异体仍被稳定杀死。 |
| M3 | 去掉路径正斜杠归一 | **KILLED** | `test_plan_declares_manifest_asset_root_as_path_base`：实际输出 `sub\wish.jpg`，断言 `'\\' unexpectedly found in 'sub\\wish.jpg'`；期望严格为 `sub/wish.jpg`。 |
| M11 | 绕过 shot_id 到 asset_id 绑定，直接取第一张照片 | **KILLED** | `test_photo_shot_uses_its_bound_asset_not_first_package_image`：第二镜头像素 `(25,90,160) != (0,0,200)`，错误取到了第一张照片而非第二张蓝色照片。 |
| N4 | 接受错误尺寸的 graphic_renderer 回调 | **KILLED** | `test_timeline_router_rejects_wrong_graphic_renderer_size`：`VisualAssetError not raised`，说明错误尺寸 `(10,10)` 被接受。 |
| N6 | 用静态缩放替代 Ken Burns 运镜 | **KILLED** | `test_photo_motion_changes_between_early_and_late_progress`：progress 0.2 与 0.8 的照片区域帧完全相同，断言两帧必须不同失败。 |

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

## 五、结论与后续

### 通过项

- 8 组定向测试 114 项全部通过；
- 并发初始化 10/10 通过；
- R1 五项重点变异 M1、M3、M11、N4、N6 全部 KILLED；
- 其余有效变异回归全部 KILLED；
- compileall 通过，测试前 worktree 清洁；
- 官方 Windows 执行器已实际启动并跑完全部步骤，`$ConcurrencyCode` 修复有效。

### 阻塞项

- **P1：全量第 3 轮 `test_multiprocess_same_key_no_history_loss` 失败**，`[0,3,0,0]`，`.lock` 创建时报 `PermissionError`。R1 要求 3 轮全量全部通过，本项未满足，不能进入真实素材接入与渲染阶段。
- **P2：M1 的测试击杀路径不够直接**。删除锁后，机制标记的父目录没有被创建，8 个子进程先因 `FileNotFoundError` 退出，测试未真正执行“只能有一个 marker writer”的断言。独立探针在预建目录后确认 8/8 进入临界区，说明测试意图成立，但建议后续预建 runtime 目录，让失败直接落在 marker 数量断言上。

### 安全边界

- 未修改源代码、测试代码、任务文件或规范；
- 未下载车型素材，未提交 manifest、图片、视频、音频或凭据；
- 未运行 editorial_lab 真实生产、samples、`--run`、数据刷新、真实渲染或发布；
- 未覆盖 009-R2，未启动 010，未合并 main，未创建 PR；
- 报告不包含本机绝对路径、用户名或凭据。
