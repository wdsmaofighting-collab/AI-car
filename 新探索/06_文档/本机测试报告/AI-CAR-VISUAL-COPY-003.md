# AI-CAR-VISUAL-COPY-003 独立测试报告

## 结论摘要

- `visual_plan` 新增 5 项测试全部通过。
- 任务要求的 5 项定向变异全部被测试杀死；额外加测 P5b（同时删除字符串与对象两层校验）也被杀死。
- 002 的 10 项素材守卫测试复跑通过，4 项变异仍全部被杀死，compileall 通过。
- 全量回归出现 **1 次无法复现的偶发失败**：9 轮全量中 1 轮报 1 项失败，日志尾部被截断未留下用例名；其后 8 轮连续通过，租约/心跳相关 9 项单独压测 10 轮全过。按现有证据无法归因到 `visual_plan`。
- 测试后 `git status` 为空，未触碰生产素材、成片目录和 009-R2 评审素材。
- 流程说明：执行时任务入口仍指向 002，用户已明确指示按 002→003 顺序推进，本报告按实际执行记录，不擅自修改入口文件。

## 1. 测试对象与环境

| 项 | 值 |
| --- | --- |
| 仓库 | wdsmaofighting-collab/AI-car |
| 分支 | feat/ai-car-visual-copy-upgrade |
| 远端 HEAD | `d3093f43f01d481c1fe69be5037fb89ec25ed8cc`（含 002 报告） |
| 被测代码树 | `d2b3debaa3109c41d699caa85b0645b7155b5313`（与本地 worktree 树一致） |
| 隔离方式 | 仓库外 detached worktree，未使用主工作区 |
| 系统 | Windows 10 19045 / PowerShell 7.6.4 |
| Python | 3.13.18（项目既有虚拟环境，未安装或升级依赖） |

任务写的 `python -m unittest tests.test_editorial_visual_plan -v` 在仓库根目录无法导入 `tests` 包，按「项目实际测试发现方式」改为：

```bash
python -m unittest discover -s 新探索/05_脚本/tests -p test_editorial_visual_plan.py -v
```

## 2. 新增 5 项测试

| 用例 | 验证点 | 结果 |
| --- | --- | --- |
| `test_exact_subject_asset_is_planned` | 精确车型/年款/配置命中，`ready=true`，返回正确 asset_id | 通过 |
| `test_wrong_trim_stays_missing_without_fallback` | 配置不符不兜底，`ready=false`，缺失角色列明，assets 为空 | 通过 |
| `test_duplicate_subject_id_rejected` | 重复主体 ID 报错 | 通过 |
| `test_missing_vehicle_identity_rejected` | 缺 trim 报「缺少明确的 trim」 | 通过 |
| `test_string_subject_list_rejected` | subjects 传字符串被拒绝 | 通过 |

单文件结果：5 项全过，0.072s。

## 3. 五项定向变异

方法：将 `05_脚本` 复制到仓库外临时目录，仅修改副本；每项只跑对应目标用例。

| 变异 | 操作 | 目标用例 | 结果 | 失败表现 |
| --- | --- | --- | --- | --- |
| P1 禁用精确身份匹配 | 身份比较改为只比车型 | `test_wrong_trim_stays_missing_without_fallback` | **KILLED** | `AssertionError: True is not false`（错配置被匹配成功） |
| P2 禁用缺失角色阻断 | 主体 `ready` 强制为 `True` | 同上 | **KILLED** | `AssertionError: True is not false` |
| P3 删除重复主体检查 | 移除 `seen_ids` 判重分支 | `test_duplicate_subject_id_rejected` | **KILLED** | `AssertionError: VisualAssetError not raised` |
| P4 允许缺 trim | 计划层跳过 trim 必填，同时放宽解析层身份非空校验 | `test_missing_vehicle_identity_rejected` | **KILLED** | `AssertionError: VisualAssetError not raised` |
| P5 允许 subjects 字符串 | 删除字符串拒绝分支 | `test_string_subject_list_rejected` | **KILLED** | 后备对象校验抛「subjects[0] 必须是对象」，断言信息不匹配 |
| P5b 额外：删除字符串与对象两层校验 | 同时移除两处 | 同上 | **KILLED** | `AttributeError: 'str' object has no attribute 'get'` |

结论：5 项要求变异全部被杀死；P5 由后备类型校验兜底，属防御纵深，测试仍能捕获。

## 4. 002 回归复验

| 项目 | 结果 |
| --- | --- |
| 素材单测 10 项 | 全过（0.122s） |
| 002 四项变异 | rights、`_inside`、schema bool、media_types 字符串全部 KILLED |
| compileall（4 个文件） | 退出码 0 |

## 5. 全量回归与偶发失败

- 共执行 9 轮全量（274 项），8 轮 `OK`，耗时 43–57 秒。
- 第 1 轮复跑出现 `FAILED (failures=1)`，因只保留了输出尾部，**未记录失败用例名与断言**。
- 随后 8 轮连续通过；另对 `LeaseFencingTests` + `HeartbeatTests` 共 9 项做 10 轮压测，全部通过。
- 现有证据不能证明与 `visual_plan` 相关；`visual_plan` 5 项在每轮全量中均通过。
- 建议后续全量运行保留完整日志或使用 `--failfast`，以便定位；如再次出现，优先检查 task_engine 中依赖 `sleep` 的租约/心跳时序用例。

## 6. 输出与路径泄露检查

- 报告、日志、提交内容均未写入个人绝对路径、用户名或凭据。
- 运行期 `build_visual_plan` 返回的 `assets[role]["path"]` 是素材绝对路径，这是渲染层读取文件所必需，但**一旦被日志、预检报告或前端展示直接打印，就会泄露本机路径**。建议渲染接入时只传递句柄，日志与对外报告统一脱敏为相对逻辑名。
- 测试错误信息未包含 manifest 根路径；路径相关异常仅输出相对路径或字段名。

## 7. 覆盖缺口与建议（不阻塞本次验收）

1. 未直接测试 `subjects` 为生成器、`required_roles` 为空列表/字符串、单个 subject 非 dict 的场景；现有实现会拒绝，但缺少固定用例。
2. 未测试同一 subject 内 `required_roles` 重复项的行为（会被 `resolve_assets` 去重）。
3. `build_visual_plan` 的顶层 `ready` 依赖各主体 `ready`，目前无「部分主体就绪」的显式断言，建议补一条混合就绪用例。
4. 任务入口仍为 002，003 属提前执行；建议负责人完成入口切换后再进入依赖 003 的后续开发。

## 8. 环境与污染检查

- 测试后 `git status --porcelain` 为 0 行。
- 未运行 editorial_lab、samples、`--run`、数据刷新、视频渲染或平台发布。
- 未下载或采集任何车型素材，未写入素材库、成片目录或 009-R2 评审目录。
- 测试夹具全部位于系统临时目录，结束自动清理。

## 9. 测试结论

`visual_plan` 适配层的精确匹配、缺失阻断、重复主体拒绝和输入类型校验均有效，且测试对 5 类守卫删除具备敏感性；002 的素材守卫与变异敏感性保持。建议 003 通过，但需负责人关注一次未复现的全量偶发失败，并在渲染接入前处理绝对路径外泄风险。
