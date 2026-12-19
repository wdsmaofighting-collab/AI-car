# AI-CAR-VISUAL-COPY-005-R4 Windows 独立验收报告

## 结论

**通过。**

R4 在最新 HEAD `f84ecc9d1723bda1681ac267231f296b1e892f83` 上完成官方 Windows 一键验收：

- 8 组定向测试全绿，共 123 项。
- 新增时间线测试不再出现 `IndexError`，连续性与照片缺失断言均实际执行并通过。
- 三个锁测试全部被发现并通过，包括新增的 `FileExistsError` 锁释放竞态测试。
- 同 key 并发 30/30。
- 机制初始化 10/10。
- 全量回归连续 3/3，每轮 348 项。
- compileall 通过。
- 31 个有效变异全部被行为断言或行为探针击杀。
- 测试前后 worktree 均 clean。

R3 的两个阻塞缺陷均已关闭。本轮未修改源码、测试代码或任务文件，未运行真实素材渲染或发布。

## 执行基线

| 项目 | 值 |
| --- | --- |
| 仓库 | `wdsmaofighting-collab/AI-car` |
| 分支 | `feat/ai-car-visual-copy-upgrade` |
| 基线 HEAD | `f84ecc9d1723bda1681ac267231f296b1e892f83` |
| 基线提交说明 | `Set R4 as current consolidated Windows retest task` |
| 执行方式 | 仓库外 detached worktree |
| 操作系统 | Windows 10.0.19045 |
| PowerShell | 7.6.4 |
| Python | 3.13.18 |
| Pillow | 13.0.0 |
| 执行器 | `新探索/06_文档/豆包执行中心/运行_VISUAL-COPY-005_Windows.ps1` |
| 执行器退出码 | `0` |
| 测试前 worktree | clean（0 行） |
| 写报告前 worktree | clean（0 行） |

日志目录：`%TEMP%\AI-CAR-VISUAL-COPY-005-20261219-120832`

## 官方执行器结果

| 步骤 | 结果 | 明细 |
| --- | --- | --- |
| `test_receipt_history_and_move` | PASS | 38 项，15.651s |
| `test_editorial_visual_plan` | PASS | 10 项 |
| `test_editorial_visual_assets` | PASS | 10 项 |
| `test_editorial_visual_media` | PASS | 17 项 |
| `test_editorial_visual_storyboard` | PASS | 10 项 |
| `test_editorial_visual_workflow` | PASS | 19 项 |
| `test_photo_composition` | PASS | 10 项 |
| `test_editorial_shot_templates` | PASS | 9 项 |
| `compileall` | PASS | 退出码 0 |
| 同 key 并发 30 轮 | PASS | 30/30 |
| 机制初始化 10 轮 | PASS | 10/10 |
| 全量回归第 1 轮 | PASS | 348 项，49.131s |
| 全量回归第 2 轮 | PASS | 348 项，46.360s |
| 全量回归第 3 轮 | PASS | 348 项，44.441s |

定向合计 123 项，全部通过。

## 时间线测试修复确认

R3 的失败用例：

```text
test_editorial_scene_adapter_validates_timeline_and_photo_assets_up_front
```

R4 已改为直接修改唯一镜头的 `start_ms`：

```python
broken_shots[0]["start_ms"] = 1
```

本轮实际结果：

- 该用例 PASS，未再出现 `IndexError`；
- “时间线不连续”断言实际执行；
- 清空 `images` 后的“照片素材未解码”断言也实际执行；
- `test_editorial_visual_workflow` 19 项全部通过。

变异 S1 关闭连续性检查后，该测试以 `AssertionError: VisualAssetError not raised` 失败，说明断言已真正形成有效覆盖。

## 三个锁测试

| 测试 | 结果 |
| --- | --- |
| `test_key_lock_retries_windows_permission_error_during_contention` | PASS |
| `test_key_lock_permission_error_without_lock_path_fails_closed` | PASS |
| `test_key_lock_retries_file_exists_even_if_lock_disappears` | PASS |

新增第三个测试实际模拟：

1. `O_EXCL` 首次返回 `FileExistsError`；
2. 在异常返回前删除锁文件；
3. 当前进程仍必须重试并成功进入临界区；
4. 退出后锁文件必须清理。

基线实测通过，说明 `FileExistsError` 已不再受锁路径存在性检查影响。

## 并发与全量回归

同 key 30 轮日志中包含 30 次 `Ran 1 test` 和 30 次 `OK`，无失败轮次。

机制初始化 10 轮日志中包含 10 次 `Ran 1 test` 和 10 次 `OK`，无失败轮次。

全量回归：

| 轮次 | 用例数 | 结果 | 耗时 |
| --- | --- | --- | --- |
| 1 | 348 | OK | 49.131s |
| 2 | 348 | OK | 46.360s |
| 3 | 348 | OK | 44.441s |

没有用后续通过轮次抵消失败；三轮本身均全绿。

## 变异测试

变异只在临时副本中执行，未写入正式 worktree。

### 重点变异

| 变异 | 结果 | 行为证据 |
| --- | --- | --- |
| M1 移除机制锁 | KILLED 20/20 | 8 个 writer 同时进入临界区，`8 != 1` |
| M3 反斜杠路径 | KILLED | 输出 `sub\wish.jpg` |
| M11 绕过镜头绑定素材 | KILLED | 像素 `(25, 90, 160) != (0, 0, 200)` |
| N4 接受错误回调尺寸 | KILLED | 未抛 `VisualAssetError` |
| N6 绕过照片运镜 | KILLED | 早晚进度帧字节完全相同 |
| S1 关闭时间线连续性检查 | KILLED | 未抛 `VisualAssetError` |
| L1 恢复 FileExistsError 的存在性检查 | KILLED | 新锁测试进入前直接抛 `FileExistsError` |

### 新增边界变异

| 变异 | 结果 | 行为证据 |
| --- | --- | --- |
| S2 允许 NaN 进度 | KILLED | NaN 用例捕获异常，禁止非有限值失效 |
| S3 跳过 evidence_id trim 与去重 | KILLED | 输出保留 `' ev-1 '` |
| S4 允许模板证据 trim 后重复 | KILLED | 未抛 `VisualAssetError` |
| N12b 允许越界进度 | KILLED | `scene.frame(1.01)` 未抛异常 |
| N13b 跳过 graphic 前置检查 | KILLED | 未抛 `VisualAssetError` |

### L1 的行为探针

为避免把“测试自身报错”误算为击杀，另用独立断言探针复验 L1：

```text
baseline: probe=PASS
L1 mutant: probe=FAIL FileExistsError: [Errno 17] file exists
```

探针在基线中完成“冲突一次 → 重试 → 进入临界区 → 清理锁”，在 L1 变异副本中因 `FileExistsError` 逃逸而失败。该击杀由行为断言确认。

### 其余变异

- M2、M4–M13、N1–N11 全部被行为断言杀死。
- 旧 N12、N13 锚点因 R3 重构失效，分别由 N12b、N13b 替代并击杀。
- 有效变异击杀合计：31 个。
- 失效旧锚点 2 个（N12、N13），均已替代复验。
- 未将任何测试自身缺陷或测试自报错误计为击杀。

## 边界与合规

- 只在仓库外 detached worktree 执行，未修改源代码、测试代码或任务文件。
- 未执行真实素材渲染、发布、数据刷新。
- 未触碰 main、009-R2、010。
- 未执行 stash、reset、clean、force push，未创建或合并 PR。
- 测试前和写报告前 worktree 均为 clean。

## 验收判定

R4 全部验收条件满足：

- 8 组定向测试通过；
- compileall 通过；
- 三个锁测试通过；
- 30/30 并发；
- 10/10 初始化；
- 3/3 全量回归；
- 31 个有效变异被行为击杀；
- worktree clean。

**R4 最终判定：通过。可进入下一阶段的真实素材接入与渲染设计，但真实渲染仍须按后续任务授权执行。**
