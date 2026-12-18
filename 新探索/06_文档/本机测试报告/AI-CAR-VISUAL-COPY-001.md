# AI-CAR-VISUAL-COPY-001 本机独立测试报告

- 任务：车型视觉素材底座与规范 V1 验证
- 目标分支：`feat/ai-car-visual-copy-upgrade`
- 测试提交：`555e077638b202aecea0875c48bb751def5d3399`
- 代码基线（任务文件）：`95039463c785670f36108b43155025791c57e931`
- 执行方：豆包（仅测试，不改代码）
- 执行时间：2026-12-18

## 一、结论

| 验收项 | 结果 |
|---|---|
| 新增 7 项测试 | **7/7 通过**（0.09s） |
| 全量回归 | **266 项通过，0 失败 0 跳过**（50.5s） |
| `compileall` | 通过（退出码 0） |
| 仓库污染 | 无（测试后 `git status` 干净） |
| 测试有效性（变异验证） | **5 项变异中有 2 项未被测试抓到**，见第四节 |

一句话结论：**被测代码的安全行为在本机复现为「该拒的都拒了」，全量无回归；但 7 项测试里有 2 项属于"通过得侥幸"**——把对应守卫代码整段删掉，测试仍然全绿。功能可以进入下一阶段，测试用例建议先补强。

## 二、基线核对

- 任务文件写的代码基线是 `9503946`，实际检出 HEAD 为 `555e077`。
- `git diff --stat 9503946..HEAD` 只有两个文件：`任务_AI-CAR-VISUAL-COPY-001.md`、`当前任务.md`。
- 结论：**代码与 `9503946` 完全一致**，差异仅为任务文档提交；按 `555e077` 执行测试，并在此记录该差异，未自行挑选基线。

## 三、执行记录

环境：Windows 10 教育版 19045、PowerShell 7.6.4、项目虚拟环境 Python 3.13.18。

以下命令均在独立 detached worktree 内、以仓库根为工作目录执行（`<PY>` 指项目虚拟环境解释器）：

```
<PY> -m unittest 新探索/05_脚本/tests/test_editorial_visual_assets.py -v
<PY> -m unittest discover -s 新探索/05_脚本/tests -v
<PY> -m compileall -q 新探索/05_脚本/core/editorial/visual_assets.py 新探索/05_脚本/tests/test_editorial_visual_assets.py
```

7 项用例逐条结果：

| 用例 | 结果 |
|---|---|
| `test_load_and_exact_resolve` | 通过 |
| `test_wrong_trim_does_not_fallback` | 通过 |
| `test_unapproved_rights_rejected` | 通过 |
| `test_hash_mismatch_rejected` | 通过 |
| `test_path_traversal_rejected` | 通过 |
| `test_duplicate_role_requires_manual_choice` | 通过 |
| `test_missing_file_rejected` | 通过 |

全量回归：`Ran 266 tests ... OK`，无 skip、无 error；相对 009-R2 的 259 项为 +7，未见既有用例行为变化。

污染检查：测试只使用系统临时目录；执行后工作区 `git status --porcelain` 为 0 行，未写入 `01_素材库`、`04_成片` 或生产台账。

## 四、测试有效性（变异验证，重点）

方法：把 `core/editorial/visual_assets.py` 复制到仓库外临时目录，逐条破坏守卫后重跑同一测试文件，看测试是否会红。**未改动仓库内任何代码。**

| 变异 | 预期 | 实际 | 判定 |
|---|---|---|---|
| 放行未授权 `rights`（把白名单判断改成 `if False`） | 测试红 | **全绿** | ❌ 测试未覆盖该守卫 |
| 跨配置回退（匹配时忽略 `trim`） | 测试红 | 红（1 失败） | ✅ |
| 同角色重复不再报错 | 测试红 | 红（1 失败） | ✅ |
| 路径越界不再校验（去掉 `_inside`） | 测试红 | **全绿** | ❌ 测试未覆盖该守卫 |
| SHA 不一致不再报错 | 测试红 | 红（1 失败） | ✅ |

### 问题 1（中）：未授权 rights 用例"提前失败"，没打到白名单

`test_unapproved_rights_rejected` 构造的条目是 `rights="unknown"` **且** `rights_evidence=""`。
`load_manifest` 在权利白名单之前先做必填校验，空 `rights_evidence` 已经抛 `缺少必填字段 rights_evidence`（`visual_assets.py` 第 90-93 行），所以白名单那段（第 105-108 行）根本没被执行。

复现：把第 105 行判断改成 `if False:`，该用例仍通过。

建议（由 ChatGPT 修改）：保留非空 `rights_evidence`（如"用户口头说明"），只让 `rights="unknown"` 违规；断言异常信息包含「权利状态未获批准」。这样守卫被删时用例必红。

### 问题 2（中）：路径穿越用例的"越界文件"根本不存在

`test_path_traversal_rejected` 用 `path="../outside.jpg"` 且没有创建该文件。即使删掉 `_inside()` 校验，代码也会因为"素材文件不存在"抛错，用例照样通过。

复现：把第 114-116 行的 `_inside` 判断改成 `if False:`，该用例仍通过。

建议：在素材根目录之外真实创建一个 `outside.jpg`，再断言拒绝，并校验错误信息指向"越出素材根目录"。

## 五、边界行为探针（只记录，未改代码）

使用独立探针脚本构造清单，观察真实行为：

| 场景 | 实际行为 | 评价 |
|---|---|---|
| 路径用 Windows 反斜杠 `..\outside.jpg` | 拒绝（越出素材根目录） | 符合预期 |
| 盘符相对路径 `C:foo.jpg` | 拒绝（素材文件不存在） | 未逃逸，可接受 |
| 同角色两条不同 `asset_id` | 拒绝，提示必须人工指定唯一素材 | 符合预期 |
| 车型/配置前后空格 | 自动 strip 后匹配成功 | 符合预期 |
| `asset_root` 写绝对路径 | **接受** | 与任务描述"拒绝绝对路径"表述不一致，需在文档明确"清单不入库" |
| `schema_version: true` | **接受**（`True == 1`） | 建议改为 `type(...) is int` |
| `media_types="image"`（传字符串而非列表） | **静默返回空结果 `{}`** | 调用方写错会悄悄丢素材，建议显式报错 |
| `public_domain` 且 `rights_evidence` 为空 | 拒绝（必填字段先拦） | 行为更严，但第 109 行的 public_domain 例外已成死代码，建议对齐语义 |

## 六、未覆盖与风险

1. 本轮只验证清单解析与匹配，**尚未接入 `editorial_lab` 与渲染场景**，真实成片里是否用上素材、是否错配，本轮无法验证（任务下一阶段内容）。
2. 素材文件内容只做 SHA256 完整性校验，不校验图片能否解码、尺寸是否够 1080×1920、是否含第三方水印；这些应在接入渲染时补。
3. `resolve_assets` 只按字符串全等匹配，车型名若存在全角/半角、空格差异会静默不命中；建议后续用总表原值做规范化对照。

## 七、复现方式（供 ChatGPT 复核）

1. 从 `feat/ai-car-visual-copy-upgrade` 检出 `555e077`，在仓库外建 detached worktree。
2. 用项目虚拟环境执行第三节三条命令，预期 7/7、266/266、compileall 0。
3. 把 `core/editorial/visual_assets.py` 复制到仓库外，删掉权利白名单或 `_inside` 判断后重跑测试文件：两次都会全绿，即第四节的两处测试缺口。
4. 探针脚本可按第五节的场景自行构造 JSON 清单验证，不需要任何真实车型素材。

## 八、边界声明

- 未修改任何源代码、测试文件、任务文件或排期。
- 未运行 `editorial_lab` 的 `samples`、未运行真实生产、未刷新数据、未发布。
- 未下载任何网络车型图片，未读写生产素材库。
- 未触碰 `review/editorial-samples` 分支上的 009-R2 评审素材。
- 本报告不含本机绝对路径、用户名、账号或密钥。
