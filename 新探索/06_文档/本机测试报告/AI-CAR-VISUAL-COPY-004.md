# AI-CAR-VISUAL-COPY-004 独立测试报告

## 结论摘要

- **路径泄露修复有效**：7 项 `visual_plan` 测试全过，规划输出中的素材路径均为相对路径，`repr` 与 JSON 序列化均不含临时素材根目录或 manifest 绝对路径。
- **两项定向变异全部被杀死**：恢复绝对路径输出、强制顶层 `ready=true` 都会让新增测试失败。
- **compileall 通过（退出码 0）**，测试后 worktree 干净。
- **全量回归未通过**：连续 3 轮均为 276 项中 1 项失败，失败用例固定为 `test_receipt_history_and_move.ReceiptHistoryTests.test_multiprocess_same_key_no_history_loss`，原因是并发写 `_mechanism.json` 时 Windows 上 `os.replace` 报 `PermissionError [WinError 5]`。该模块自 003 以来未被修改，属既有并发竞态被稳定触发。
- **新发现的设计缺口**：规划输出只给相对素材路径，却不再返回 `asset_root`，调用方仅凭 plan 无法定位文件，渲染接入前必须补上可解析的根路径语义。

## 1. 环境与基线

| 项 | 值 |
| --- | --- |
| 仓库 | wdsmaofighting-collab/AI-car |
| 分支 | feat/ai-car-visual-copy-upgrade |
| 基线 HEAD | `63aa42fb40f3bc76e5ec7db64a166c78e316eac6` |
| 隔离方式 | 仓库外独立 detached worktree |
| 系统 | Windows 10 19045 / PowerShell 7.6.4 |
| Python | 3.13.18（项目既有虚拟环境，未安装或升级依赖） |

本轮相对 003 报告的代码变更只有 `visual_plan.py`、`test_editorial_visual_plan.py`、规范文档和任务文档；`publish_gate.py` 与其测试无改动。

## 2. 指定测试结果

| 命令 | 结果 |
| --- | --- |
| `discover -p test_editorial_visual_plan.py -v` | 7 项全过（0.153s） |
| `discover -p test_editorial_visual_assets.py -v` | 10 项全过（0.131s） |
| compileall（4 个文件） | 退出码 0 |

新增 2 项测试均通过：相对路径且不泄露 manifest 根目录、混合主体就绪状态。

## 3. 路径与混合就绪探针

在系统临时目录构造两个主体（一个素材齐全、一个配置不存在）：

| 检查项 | 结果 |
| --- | --- |
| 返回路径均为相对路径 | 是（示例为单层文件名） |
| `repr(plan)` 含临时素材根目录 | 否 |
| `json.dumps(plan)` 含临时素材根目录 | 否 |
| 单体 ready | `[true, false]` |
| 顶层 ready | `false` |
| 输出是否含绝对路径 | 否 |

## 4. 定向变异

| 变异 | 操作 | 目标用例 | 结果 |
| --- | --- | --- | --- |
| M1 恢复绝对路径 | `os.path.relpath(...)` 改回 `asset.path` | `test_planned_asset_path_is_relative_and_does_not_leak_manifest_root` | **KILLED**（`AssertionError: True is not false`） |
| M2 强制顶层就绪 | 顶层 `ready` 改为 `True` | `test_mixed_subject_readiness_is_false` | **KILLED**（`AssertionError: True is not false`） |

变异均在仓库外临时副本执行，未改 worktree 源文件。

## 5. 全量回归（3 轮完整日志）

每轮均保留完整 stdout/stderr，日志位于仓库外测试目录，命名 `full-run-01.log`、`full-run-02.log`、`full-run-03.log`。

| 轮次 | 用例数 | 结果 | 失败用例 |
| --- | --- | --- | --- |
| 1 | 276 | FAILED (failures=1) | `test_multiprocess_same_key_no_history_loss` |
| 2 | 276 | FAILED (failures=1) | 同上 |
| 3 | 276 | FAILED (failures=1) | 同上 |

脱敏后的失败摘要：

```text
FAIL: test_multiprocess_same_key_no_history_loss
AssertionError: Lists differ: [0, 0, 0, 3] != [0, 0, 0, 0]
 : 并发写同一 key 必须串行化成功：
   ERR PermissionError [WinError 5] 拒绝访问。:
   '<临时目录>\runtime\gates\_mechanism.json.<uuid>.tmp'
   -> '<临时目录>\runtime\gates\_mechanism.json'
```

### 5.1 单独复跑

| 复跑方式 | 结果 |
| --- | --- |
| 仅该用例，连续 5 轮 | 5/5 通过（0.43–0.52s/轮） |
| 整个 `test_receipt_history_and_move.py`，连续 3 轮 | 3/3 通过（34 项，约 16–18s/轮） |
| 旧代码 worktree 全量对照 1 轮 | 274 项通过 |

结论：该失败依赖全量套件的进程调度时序，单独运行难以复现；旧代码对照通过不能证明新代码引入，因为 `publish_gate` 与对应用例自 003 以来零改动，但也不能排除新测试改变了整体时序。

### 5.2 原因分析（只读排查，未改代码）

- 4 个 worker 并发调用 `write_receipt`，每次都会先执行 `enable_mechanism`。
- `enable_mechanism` 是「先读状态、再原子替换」的无锁 check-then-act；多个进程同时判定未启用后都会写临时文件并 `os.replace` 到同一 `_mechanism.json`。
- Windows 下若目标文件正被其他进程读取（`mechanism_state` 读 JSON），`os.replace` 会抛 `PermissionError [WinError 5]`，worker 以退出码 3 结束。
- 该缺陷属于发布闸门机制标记的并发写入，不是 `visual_plan` 路径修复引入。

## 6. 新发现：相对路径无法独立解析

`build_visual_plan` 返回的素材 `path` 已改为相对 `asset_root` 的路径，但返回值中不再包含 `asset_root` 或 manifest 所在目录。调用方仅凭 plan 无法拼出可读文件路径。

建议二选一（供开发侧决策）：

1. 在 plan 顶层返回 `asset_root`（相对 manifest 目录，如 `assets`），渲染层与 manifest 目录拼接；
2. 直接输出相对于 manifest 目录的路径（如 `assets/a.jpg`），plan 自包含。

同时注意 Windows 下 `relpath` 返回反斜杠，跨平台消费时应统一为正斜杠。

## 7. 覆盖与安全检查

- 报告、日志、提交不含个人绝对路径、用户名或凭据；失败 traceback 中的本机路径已替换为 `<临时目录>`。
- 未修改源代码、测试代码、规范或任务文件。
- 未运行生产、samples、`--run`、数据刷新、视频渲染或发布。
- 未下载素材，未触碰 009-R2 评审素材，未启动 010，未动 main。
- 测试后 `git status --porcelain` 为 0 行。

## 8. 验收建议

- **路径修复项：通过**。
- **全量回归项：不通过**，阻塞理由为发布闸门机制标记的并发竞态；建议修复 `enable_mechanism` 的跨进程互斥（例如复用回执锁或改为「创建即赢、失败后复读」），修复后重跑 3 轮全量。
- 渲染接入前补齐 plan 的根路径语义，否则相对路径无法落地。
