# AI-CAR-VISUAL-COPY-005-R3 Windows 独立验收报告

## 结论

**不通过。** R3 最新 HEAD 上，官方 Windows 一键执行器仍有 6 个步骤失败，不能进入真实素材接入与渲染设计。

本轮判定为不通过的直接原因有两类：

1. **R3 新增测试自身存在夹具缺陷**：`test_editorial_scene_adapter_validates_timeline_and_photo_assets_up_front` 在构造损坏数据时访问 `broken_shots[1]`，但夹具只有 1 个镜头，测试在进入被测代码前就以 `IndexError` 报错。该错误在 3 轮全量回归中稳定复现。
2. **并发锁的 `FileExistsError` 逃逸仍未修复**：同 key 30 轮压力在第 10 轮失败；机制初始化 10 轮在第 1 轮失败；全量第 1、2 轮也各出现一次相同错误。

独立探针确认：新增的“时间线不连续”和“照片素材未解码”两项产品校验本身工作正常。问题在于测试没有真正覆盖它们，而不是产品校验缺失。但测试红、并发红，验收仍必须判为不通过。

## 执行基线

| 项目 | 值 |
| --- | --- |
| 仓库 | `wdsmaofighting-collab/AI-car` |
| 分支 | `feat/ai-car-visual-copy-upgrade` |
| 基线 HEAD | `2beaee21c3bbdf57fdfdaad72e86649e981462a8` |
| 基线提交说明 | `docs(test): add VISUAL-COPY-005 R2 retest report` |
| 执行方式 | 仓库外 detached worktree |
| 操作系统 | Windows 10.0.19045 |
| PowerShell | 7.6.4 |
| Python | 3.13.18 |
| Pillow | 13.0.0 |
| 执行器 | `新探索/06_文档/豆包执行中心/运行_VISUAL-COPY-005_Windows.ps1` |
| 执行器退出码 | `1` |
| 测试前 worktree | clean（0 行） |
| 写报告前 worktree | clean（0 行） |

日志目录：`%TEMP%\AI-CAR-VISUAL-COPY-005-20261219-111845`

## 官方执行器汇总

| 步骤 | 结果 | 明细 |
| --- | --- | --- |
| `test_receipt_history_and_move` | PASS | 37 项，15.489s |
| `test_editorial_visual_plan` | PASS | 10 项 |
| `test_editorial_visual_assets` | PASS | 10 项 |
| `test_editorial_visual_media` | PASS | 17 项 |
| `test_editorial_visual_storyboard` | PASS | 10 项 |
| `test_editorial_visual_workflow` | **FAIL** | 19 项，1 error |
| `test_photo_composition` | PASS | 10 项 |
| `test_editorial_shot_templates` | PASS | 9 项 |
| `compileall` | PASS | 退出码 0 |
| 同 key 并发 30 轮 | **FAIL** | 第 10 轮失败，实际完成 9 轮 |
| 机制初始化 10 轮 | **FAIL** | 第 1 轮失败，实际完成 0 轮 |
| 全量回归第 1 轮 | **FAIL** | 347 项，`failures=1, errors=1`，49.995s |
| 全量回归第 2 轮 | **FAIL** | 347 项，`failures=1, errors=1`，48.152s |
| 全量回归第 3 轮 | **FAIL** | 347 项，`errors=1`，45.742s |

定向合计 122 项，121 项通过，1 项因测试夹具错误报错。

## 失败一：新增时间线校验测试自身报错

失败用例：

```text
test_editorial_visual_workflow.VisualWorkflowTests
  .test_editorial_scene_adapter_validates_timeline_and_photo_assets_up_front
```

完整错误（已脱敏）：

```text
Traceback (most recent call last):
  File "tests/test_editorial_visual_workflow.py", line 191, in
    test_editorial_scene_adapter_validates_timeline_and_photo_assets_up_front
    broken_shots[1]["start_ms"] += 1
    ~~~~~~~~~~~~^^^
IndexError: list index out of range
```

原因已确认：测试类 `setUp` 中 `self.shots` 只构造了 1 个 `hero` 镜头，而该用例直接取第 2 个镜头。错误发生在构造被测场景之前，因此：

- 该用例并未验证“时间线不连续”；
- 也未执行到后面的“照片素材未解码”断言；
- 该用例在任何实现下都会报错，不能作为有效的产品断言。

### 独立探针

为区分“产品校验缺失”和“测试夹具错误”，使用 2 个连续镜头单独构造 package 进行探针验证，不修改仓库文件：

```text
baseline_two_shot=OK duration=3000
gap_validation=OK (storyboard.shots[1] 时间线不连续或边界无效)
missing_photo_validation=OK (storyboard.shots[0] 照片素材未解码)
```

结论：`EditorialStoryboardScene` 的连续性与照片解码前置校验本身有效；当前红测是测试代码缺陷，不是产品缺陷。但由于官方测试实际为红，本轮不能通过。

## 失败二：`FileExistsError` 仍从锁竞争路径逃逸

### 同 key 并发 30 轮

第 1 至第 9 轮通过，第 10 轮失败：

```text
AssertionError: Lists differ: [0, 0, 0, 3] != [0, 0, 0, 0]
并发写同一 key 必须串行化成功：
(b'OK\r\n', b''), (b'OK\r\n', b''), (b'OK\r\n', b''),
(b"ERR FileExistsError [Errno 17] File exists:
   '<TEMP>\\runtime\\gates\\...\\2026-12-21_0700.json.lock'\r\n", b'')
lock-contention stress failed on round 10
```

### 机制初始化 10 轮

第 1 轮即失败，未完成 10 轮：

```text
AssertionError: Lists differ: [0, 0, 3, 0, 0, 0, 0, 0] != [0, 0, 0, 0, 0, 0, 0, 0]
ERR FileExistsError [Errno 17] File exists:
  '<TEMP>\\runtime\\gates\\_mechanism.json.lock'
```

### 全量回归中的复现

- 第 1 轮：`[0, 0, 0, 0, 3, 0, 0, 0]`，`_mechanism.json.lock`。
- 第 2 轮：`[0, 0, 0, 0, 0, 0, 3, 0]`，`_mechanism.json.lock`。
- 第 3 轮：该并发用例通过，但新增时间线测试仍报错，整轮仍为红。

### 仍存在的代码路径

最新 HEAD 中 `core/publish_gate.py::_key_lock` 仍为：

```python
except (FileExistsError, PermissionError):
    if not os.path.exists(lock):
        raise
    ...
```

竞争时序仍可触发：

1. 进程 A 创建 lock。
2. 进程 B 的 `O_EXCL` 得到 `FileExistsError`。
3. 进程 A 完成并删除 lock。
4. 进程 B 执行 `os.path.exists(lock)`，结果为假。
5. 进程 B 直接把 `FileExistsError` 抛出。

正确语义应区分两类异常：

- `FileExistsError`：无条件视为锁竞争，继续按截止时间重试，不应检查 lock 是否仍存在。
- `PermissionError`：保留现有 fail-closed 语义，只有 lock 实际存在时才重试，否则重新抛出。

本轮未修改源码。

## 全量回归明细

| 轮次 | 用例数 | 结果 | 失败项 |
| --- | --- | --- | --- |
| 1 | 347 | FAIL | 新增时间线测试 `IndexError`；机制初始化 `FileExistsError` |
| 2 | 347 | FAIL | 新增时间线测试 `IndexError`；机制初始化 `FileExistsError` |
| 3 | 347 | FAIL | 新增时间线测试 `IndexError` |

三轮均未通过。没有用后续通过轮次替代或掩盖失败轮次；按验收规则，必须 3/3 通过，实际为 0/3。

## R3 新增测试核验

| 测试 | 结果 |
| --- | --- |
| `test_editorial_scene_adapter_rejects_nan_progress` | PASS |
| `test_evidence_ids_are_trimmed_and_normalized_unique` | PASS |
| `test_duplicate_evidence_ids_after_whitespace_normalization_rejected` | PASS |
| `test_editorial_scene_adapter_rejects_duration_mismatch` | PASS |
| `test_editorial_scene_adapter_validates_timeline_and_photo_assets_up_front` | **ERROR（夹具 `IndexError`）** |

R2 两个锁回归测试仍被发现且通过：

- `test_key_lock_retries_windows_permission_error_during_contention`
- `test_key_lock_permission_error_without_lock_path_fails_closed`

但这两个测试只覆盖 `PermissionError`，没有覆盖 `FileExistsError` 在 lock 已被删除后的逃逸路径，因此未能阻止上述并发失败。

## 变异测试

变异只在临时副本中执行，未写入正式 worktree。共执行 26 个既有变异、4 个 R3 新增校验变异，并对 2 个因代码重构失效的旧锚点做了替代复验。

### 重点变异

| 变异 | 结果 | 行为证据 |
| --- | --- | --- |
| M1 移除机制锁 | KILLED 20/20 | 8 个 writer 同时进入临界区，`8 != 1` |
| M3 反斜杠路径 | KILLED | 输出 `sub\wish.jpg` |
| M11 绕过镜头绑定素材 | KILLED | 像素 `(25, 90, 160) != (0, 0, 200)` |
| N4 接受错误回调尺寸 | KILLED | 未抛 `VisualAssetError` |
| N6 绕过照片运镜 | KILLED | 早晚进度帧字节完全相同 |
| N12b 允许越界进度 | KILLED | `scene.frame(1.01)` 未抛异常 |
| N13b 跳过 graphic 前置检查 | KILLED | 未抛 `VisualAssetError` |

### R3 新增校验变异

| 变异 | 结果 | 说明 |
| --- | --- | --- |
| S1 关闭时间线连续性检查 | **无效击杀** | 目标测试在进入构造器前已因夹具 `IndexError` 报错，任何实现都会“失败”，不能视为行为击杀 |
| S2 允许 NaN 进度 | KILLED | NaN 未抛异常，被 NaN 用例击杀 |
| S3 跳过 evidence_id trim 与去重 | KILLED | 输出保留 `' ev-1 '`，被规范化用例击杀 |
| S4 允许模板证据 trim 后重复 | KILLED | 未抛 `VisualAssetError`，被重复证据用例击杀 |

S1 不纳入有效击杀。独立探针已另行证明产品连续性校验有效，但官方测试仍缺少有效断言。

### 其余变异

- M2、M4–M13、N1–N11 全部被行为断言杀死。
- 旧 N12、N13 的锚点因 R3 重构失效，分别由 N12b、N13b 替代并击杀。
- 有效变异击杀合计：29 个。
- 无效变异 1 个（S1）；失效旧锚点 2 个（N12、N13），均已替代复验。

## 边界与合规

- 只在仓库外 detached worktree 执行，未修改源代码、测试代码或任务文件。
- 未执行真实素材渲染、发布、数据刷新。
- 未触碰 main、009-R2、010。
- 未执行 stash、reset、clean、force push，未创建或合并 PR。
- 测试前和写报告前 worktree 均为 clean。

## 必须修复项

1. 修正 `test_editorial_scene_adapter_validates_timeline_and_photo_assets_up_front`：使用至少 2 个连续镜头，或将单镜头用例改为修改 `duration_ms`/`end_ms` 触发不连续，确保进入构造器断言。
2. 修正 `_key_lock` 异常语义：`FileExistsError` 无条件重试；`PermissionError` 才检查 lock 是否存在并 fail closed。
3. 增加能稳定复现 `FileExistsError` 的测试，不能只覆盖 `PermissionError`。
4. 修复后重新执行完整 Windows 验收，至少满足 30/30 并发、10/10 初始化、3/3 全量全绿。

**R3 最终判定：不通过。不得进入真实素材接入与渲染设计。**
