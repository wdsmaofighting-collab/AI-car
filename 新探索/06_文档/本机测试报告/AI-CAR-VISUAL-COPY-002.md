# AI-CAR-VISUAL-COPY-002 独立测试报告

## 结论摘要

- 002 要求的三条命令全部通过：单文件 10 项、全量 274 项、compileall 0 错误。
- 四项定向变异 **全部被测试杀死**（M1 rights 白名单、M2 `_inside` 越界、M3 schema bool、M4 media_types 字符串）。
- 001 报告中指出的「两项侥幸通过」已确认修复：测试改用非空 `rights_evidence`，并在素材根目录外真实创建 `outside.jpg`。
- 测试后 worktree `git status` 为空，未触碰生产素材、成片目录和 009-R2 评审素材。
- **需注意的范围偏差**：本轮实际 HEAD `b09c5df` 比任务写的基线 `f14d730` 多 6 个提交，包含 `visual_plan` 新模块、任务 003 文档和 CI 改动，已超出 002 授权范围（详见第 6 节）。

## 1. 测试对象与环境

| 项 | 值 |
| --- | --- |
| 仓库 | wdsmaofighting-collab/AI-car |
| 分支 | feat/ai-car-visual-copy-upgrade |
| 实测 HEAD | `b09c5dfdbf1ed418658c46712d4a7d3d7410d1ce` |
| 任务基线 | `f14d730831cacce4c114bfefa7e32253b2cf8074` |
| 测试时远端 HEAD | 与实测 HEAD 一致（GitHub API 查询确认） |
| 隔离方式 | 仓库外 detached worktree，未使用主工作区 |
| 系统 | Windows 10 19045 / PowerShell 7.6.4 |
| Python | 3.13.18（项目既有虚拟环境，未安装或升级任何依赖） |

## 2. 测试结果

| 命令 | 结果 | 耗时 |
| --- | --- | --- |
| `python -m unittest 新探索/05_脚本/tests/test_editorial_visual_assets.py -v` | 10 项全部 OK | 0.119s |
| `python -m unittest discover -s 新探索/05_脚本/tests -v` | 274 项全部 OK | 47.034s |
| `python -m compileall -q`（visual_assets、test_visual_assets、visual_plan、test_visual_plan） | 退出码 0 | — |

数量变化说明：001 时为 266 项；本轮素材测试由 7 项增至 10 项（+3），另含 `visual_plan` 测试 5 项，共 274 项。

## 3. 六项修复验证

| # | 要求 | 测试用例 | 结果 |
| --- | --- | --- | --- |
| 1 | 未授权 rights 且证据非空 | `test_unapproved_rights_rejected`，断言「权利状态未获批准」 | 通过 |
| 2 | 路径穿越，根目录外真实文件存在 | `test_path_traversal_rejected`，先创建 `outside.jpg`，断言「越出素材根目录」 | 通过 |
| 3 | schema_version 布尔值拒绝 | `test_boolean_schema_version_rejected`，`True` 被拒绝 | 通过 |
| 4 | media_types 传字符串显式报错 | `test_media_types_string_rejected`，断言「media_types 必须是列表」 | 通过 |
| 5 | public_domain 可空证据、source 必填 | `test_public_domain_may_omit_evidence`；补充探针验证 source 为空仍报错 | 通过 |
| 6 | 原有守卫（精确配置、重复角色、SHA256、缺失文件） | 对应 4 项用例 | 通过 |

补充边界探针（临时目录造素材，不触碰仓库）：

| 场景 | 实际行为 | 判断 |
| --- | --- | --- |
| `asset_root` 传绝对路径 | 接受并正常解析 | 符合 2c20344 文档「仅本机清单」语义 |
| `public_domain` 证据为空白字符 | 接受 | 符合「可不填证明」语义 |
| `public_domain` 缺 `source` | 报「缺少必填字段 source」 | 符合要求 |
| `schema_version` 传字符串 `"1"` | 报错 | 正确 |
| `roles` 传单个字符串 | 报「roles 必须是角色列表」 | 正确 |
| `media_types=[]` | 报「不能为空」 | 正确 |
| `media_types=["Image"]` | 报错（大小写敏感） | 可接受，需调用方使用小写 |
| `media_types="image"` | 报「必须是列表」 | 正确 |
| `media_types=["image"]` | 正常返回 1 条 | 正确 |

## 4. 定向变异测试

方法：将 `05_脚本` 整体复制到仓库外临时目录，只修改副本，逐项运行目标任务用例；未改动 worktree 源文件。

| 变异 | 操作 | 目标用例 | 结果 | 失败表现 |
| --- | --- | --- | --- | --- |
| M1 rights 白名单 | `if fields["rights"] not in APPROVED_RIGHTS` 前加 `False and` | `test_unapproved_rights_rejected` | **KILLED** | `AssertionError: VisualAssetError not raised` |
| M2 `_inside` 越界 | `if not _inside(root, full)` 前加 `False and` | `test_path_traversal_rejected` | **KILLED** | `AssertionError: VisualAssetError not raised`（越界文件被当作合法素材读入） |
| M3 schema bool | 删除 `type(...) is not int`，仅保留 `!= SCHEMA_VERSION` | `test_boolean_schema_version_rejected` | **KILLED** | `AssertionError: VisualAssetError not raised`（`True == 1` 通过） |
| M4 media_types 字符串 | 删除 `isinstance(media_types, str)` 拒绝分支 | `test_media_types_string_rejected` | **KILLED** | 断言信息不匹配：期望「必须是列表」，实际由后备校验抛出「只能包含 image/video，且不能为空」 |

补充 M4b：同时删除字符串拒绝与 `issubset` 后备校验后，`set("image")` 被拆成字符集，匹配结果为空字典；用例以 `VisualAssetError not raised` 失败。说明即使两层防线都被移除，测试仍能捕获「静默返回空结果」，不会逃逸。

结论：四项变异全部被杀死，测试对守卫删除具备敏感性。M4 由后备校验兜底，属防御纵深，不是测试漏洞。

## 5. 污染与安全检查

- 测试后 `git status --porcelain` 输出 0 行，无新增、修改或未跟踪文件。
- 未执行 editorial_lab、samples、`--run`、数据刷新或任何发布动作。
- 未下载网络车型图片，未写入素材库、成片目录或 009-R2 评审目录。
- 测试素材全部位于系统临时目录，结束自动清理。
- 本报告不含本机绝对路径、用户名、凭据或素材内容。

## 6. 基线偏差与风险提示

1. **HEAD 超出 002 范围**：`f14d730..b09c5df` 共 6 个提交，除 002 文档外还包含：
   - `87bbbb2` / `bd1c815`：新增 `core/editorial/visual_plan.py` 与 5 项测试；
   - `0925e3b`：visual plan preflight 接入；
   - `59ef472` / `fcc6882`：任务 003 文档与排队；
   - `b09c5df`：CI 在 visual copy 分支运行 Linux 矩阵。
   全量回归因此连带执行了 visual_plan 用例。本报告只对 002 的素材守卫负责，**不构成对 visual_plan 或任务 003 的验收**。
2. 当前任务入口仍指向 002，003 仅排队未切换，符合「不启动 010、不提前做 003」的边界；但分支已含 003 代码，建议 003 正式启动时单独验收其语义与 preflight 行为。
3. 未覆盖项：真实图片/视频解码与内容一致性、符号链接越界、Windows 大小写与短路径绕过、跨平台路径差异；这些属于后续素材库落地时的测试范围。
4. 本轮未核验 CI 运行结果，仅验证本机测试；CI 配置改动（1 行）未做行为验证。

## 7. 复现命令

```bash
python -m unittest 新探索/05_脚本/tests/test_editorial_visual_assets.py -v
python -m unittest discover -s 新探索/05_脚本/tests -v
python -m compileall -q 新探索/05_脚本/core/editorial/visual_assets.py 新探索/05_脚本/tests/test_editorial_visual_assets.py
```

变异复现：复制 `05_脚本` 到仓库外目录，按第 4 节逐项破坏副本中的守卫，运行对应单测，预期均失败。

## 8. 测试结论

002 修复有效，原有可靠性守卫未被破坏，测试对四项关键守卫的删除均已具备敏感性。建议 002 通过；`visual_plan` 相关代码留待 003 单独验收。
