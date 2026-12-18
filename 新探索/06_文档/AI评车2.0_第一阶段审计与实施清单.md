# AI评车 2.0 第一阶段审计与实施清单

> 审计日期：2026-12-18  
> 审计基线：GitHub `main`，HEAD `04ed2a17b4d8d8d440ae0f15db2c6176cba230f1`  
> 目标：A——全自动汽车自媒体运营系统；原则：自动化优先，人工只处理例外。  
> 本文是基于远端仓库静态源码与文档检查形成的审计记录，不代表已在用户 Windows 本机执行生产测试。

---

## 1. 产品目标与边界

AI评车 2.0 不重写现有视频生产链，而是在现有生产能力上增加可靠的自动化运营层：

1. 自动汇集允许获取的汽车信息与已授权数据；
2. 自动形成候选选题、评分和排期建议；
3. 自动准备证据、生成内容脚本；
4. 调用现有形态插件、配音、图片和视频能力；
5. 自动执行质量检查、产物归档和异常恢复；
6. 经用户明确确认后发布；
7. 在可合法、稳定获取平台数据的前提下回收表现数据并优化选题策略。

### 现阶段不可越过的项目规则

- 《项目铁律》第 37 条：素材和参数只在用户明确指令下更新，不挂无人值守定时任务。
- 《项目铁律》第 43 条：视频号发布是不可逆动作，必须经用户确认后执行。
- 《项目铁律》第 44 条：版式、口径、配对阈值等地基改动一次只改一项，改后提供样图验收。
- 《项目铁律》第 71 条：引入开源库/模型前先核商用授权；当前阶段不引入付费数据源和新的 Node/React 视频栈。
- 数据缺失、口径冲突、来源不明时必须停止，不得补造数据。
- `流水线/` 是历史链路，不新增功能；`新探索/` 是现行生产体系。
- 不得把 MP4、台账 CSV、预检 JSON 等生产产物加入 Git。

因此，“尽可能自动化”落实为自动研究、编排、创作、生产、检查、重试、归档和复盘；数据更新和最终发布保留明确授权控制点。

---

## 2. 仓库现状审计

### 2.1 已确认的现有能力

| 区域 | 当前能力 | 结论 |
|---|---|---|
| `新探索/05_脚本/forms/` | 17 个形态插件（5 个日更轮转 + 12 个专题） | 保留，不重写 |
| `forms/_kit/` | 通用取数、文案、绘制、质检和视频工具 | 继续复用 |
| `api/` | 图片、视频、配音、封面、单条重做接口 | 作为生产能力入口 |
| `core/` | config、data、gate、media、publish、tts | 已有基础，但不是完整任务平台 |
| `fetchers/` | 数据源注册、抓取、inbox、台账合并和新鲜度状态 | 保留并标准化 |
| `tools/` | 周计划、出图、出片、自检、同质化检查 | 继续作为运维命令 |
| `run_week.py` | 串行执行出图、成片、封面、发布版、清单、自检，失败停止 | 可作为现有流程适配对象 |
| `preflight.py` | 发布前检查文件、视频规格、文案和数据约束 | 保留为发布前质量闸门 |
| `publish_lib.py` | 视频号浏览器自动化发布 | 仅在用户确认后调用 |

### 2.2 主要差距

1. **文档入口冲突。** 根目录 `README.md` 把现行体系指向 `流水线/`，而 `AGENTS.md` 明确 `新探索/` 是唯一活跃生产目录。根 README 还包含旧的模板、依赖和发布规则。
2. **项目文档有多个时间截面。** `新探索/05_脚本/README.md` 仍写 12 个形态；`新探索/06_文档/项目总览_架构与形态.md` 是 2026-12-07 快照，记录 5 个顶层形态；当前 `forms/_kit/catalog.py` 和插件目录已包含 17 个形态。
3. **缺少统一持久化任务中心。** `run_week.py` 能串行运行子脚本，但尚未发现跨步骤任务 ID、任务状态持久化、产物索引、幂等执行和通用断点恢复组成的统一任务层。
4. **选题自动决策尚未闭环。** `forms/week_plan.py` 能按固定规则分配 21 个槽位；`gen_week_plan.py` 复用 `gen_next_schedule.py` 的成熟对比池。尚未形成跨热点、用户需求、数据可靠性、账号表现和制作成本的统一评分决策中心。
5. **数据采集自动化不均衡。** `fetchers/registry.py` 区分 auto/inbox/static/derive；只有部分数据源有自动适配器，多个源依赖用户投递文件或静态维护。自动化升级必须先逐源验证可访问性、口径、授权与稳定性。
6. **视频能力存在多条调用路径。** `core/tts.py` 是 TTS 封装，但 `make_week_videos.py` 仍直接导入外部 `universal_tts`；`core/media.py` 委托旧合成脚本，`forms/_kit/video_kit.py` 又有独立成片链。需要先梳理真实调用关系，不能贸然合并。
7. **日期默认值存在陈旧风险。** `week_config.py` 的 WEEK/NEXT_WEEK 默认值和 `gen_next_schedule.py` 的默认排期日期仍是 2026-11 月；交接文档的下一周是 2026-12-21 至 12-27。应统一为显式期次参数或可靠的日期推导，不能只改一个默认常量。
8. **缺少运营效果数据闭环。** 已有生产自检与同质化检查，但尚未看到统一的发布后播放、完播、互动、涨粉、制作成本数据模型及反馈策略。

### 2.3 静态审计未能确认的事项

- 本次通过 GitHub 读取源码，未在用户本机 Windows 10 / PowerShell 7 / 项目虚拟环境运行脚本。
- 未验证 SAMI、edge-tts、FFmpeg、素材目录、浏览器发布 Skill 在当前用户机器上是否可用。
- 未执行 `tools/selfcheck.py`、`tools/homogeneity_check.py` 或真实周排期预检。
- 未确认平台数据回收接口是否可用、是否获得授权。
- 未检查每个数据源的最新可达性，也未尝试绕过登录、反爬或访问控制。

---

## 3. 第一阶段目标：稳定的自动生产引擎

第一阶段不追求完整 Web 控制台，不引入微服务。目标是让系统通过一个稳定入口完成：

`任务创建 → 选题/台账输入 → 数据证据检查 → 脚本 → 图片/配音/视频 → 质量闸门 → 产物归档 → 状态报告`

发布动作只生成“待用户确认”的发布任务，不自动点击最终发表。

### 验收标准

- 同一任务有唯一 ID，所有步骤、输入、输出、错误和重试次数均可追踪。
- 失败步骤可重试；已成功步骤不会无故重复执行。
- 程序重启后能恢复未完成任务，不产生重复或错配产物。
- 每条视频能追溯到选题、数据来源、脚本、视频、封面和质检结果。
- 所有质量闸门通过后才进入“待发布确认”。
- 原有周生产链和 17 个形态继续可用，不改变现有内容口径与模板效果。
- 生产产物仍按现有 `.gitignore` 规则排除在 Git 之外。

---

## 4. 第一阶段模块设计

先采用 Python 标准库 SQLite + 文件系统作为本地持久化方案，避免在 Windows 本地生产机上过早引入 PostgreSQL/Redis/Celery。达到并发或多机需求后再评估升级。

建议新增：

### 4.1 `core/tasks/`

- `models.py`：Task、TaskStep、Artifact、Evidence 的数据结构。
- `store.py`：SQLite 建表、任务/步骤/产物状态持久化。
- `state.py`：状态机与合法状态迁移。
- `idempotency.py`：步骤幂等键、重复运行保护。

### 4.2 `core/workflow/`

- `runner.py`：按 DAG/步骤序列执行任务。
- `retry.py`：按错误类型区分可重试与不可重试错误。
- `resume.py`：恢复中断任务。
- `events.py`：统一记录步骤开始、结束、失败、耗时。

### 4.3 `core/evidence/`

- `models.py`：统一证据记录，含来源 URL/文件、采集时间、统计周期、口径、字段和可信状态。
- `validate.py`：必需字段、来源与口径检查。
- `manifest.py`：为每条内容生成证据清单。

### 4.4 `services/production.py`（或等价薄编排入口）

把现有 `gen_week_plan.py`、`api.image`、`api.video`、`api.pipeline`、`preflight.py` 组合成统一任务调用；不复制它们内部的绘制、TTS、FFmpeg 逻辑。

### 4.5 运行入口

新增单一 CLI，例如：

- `python -m core.tasks.cli create-week --start YYYY-MM-DD --dry`
- `python -m core.tasks.cli run <task_id>`
- `python -m core.tasks.cli resume <task_id>`
- `python -m core.tasks.cli status <task_id>`

具体命令参数须在实现时与现有 CLI 兼容，不得破坏 `run_week.py` / `rebuild_one.py`。

---

## 5. 第一阶段按优先级实施任务

### P0：审计与稳定性（先做）

| ID | 任务 | 主要文件 | 完成定义 |
|---|---|---|---|
| P0-01 | 修正项目入口文档冲突 | `README.md`、`AGENTS.md` | 新人从根 README 能进入现行体系 |
| P0-02 | 同步形态和架构文档 | `新探索/05_脚本/README.md`、`新探索/06_文档/项目总览_架构与形态.md` | 17 个插件和现行入口一致 |
| P0-03 | 梳理日期配置真源 | `week_config.py`、`gen_week_plan.py`、`gen_next_schedule.py` | 日期只由显式参数/统一配置决定，无陈旧默认周 |
| P0-04 | 生产链调用关系与依赖审计 | `run_week.py`、`api/`、`core/`、`forms/_kit/video_kit.py`、`make_week_videos.py` | 有准确模块图和兼容边界 |
| P0-05 | 既有回归基线 | `tools/selfcheck.py`、`tools/homogeneity_check.py`、`preflight.py` | 在用户机器记录改造前基线，不改阈值 |

### P0：任务引擎最小闭环

| ID | 任务 | 建议文件 | 完成定义 |
|---|---|---|---|
| P0-06 | SQLite 任务存储 | `core/tasks/store.py` | 可创建、查询、更新任务 |
| P0-07 | 任务与步骤状态机 | `core/tasks/models.py`、`state.py` | 状态迁移有校验 |
| P0-08 | 工作流执行器 | `core/workflow/runner.py` | 能调用现有生产能力 |
| P0-09 | 幂等与断点续跑 | `core/tasks/idempotency.py`、`workflow/resume.py` | 重跑不覆盖有效产物、不重复成功步骤 |
| P0-10 | 产物登记与证据清单 | `core/tasks/artifacts.py`、`core/evidence/` | 每条内容有产物和证据索引 |
| P0-11 | 统一质量闸门 | 复用 `preflight.py`、`core/gate.py`、插件 `check()` | 质检失败不能进入待发布 |
| P0-12 | 任务报告 | `core/tasks/report.py` | 输出成功、失败、待确认清单 |

### P1：生产自动化

- 定时触发本地生产任务（不自动刷新受铁律 37 约束的数据）。
- 网络/模型/渲染类瞬时故障退避重试。
- 任务超时、锁、重复执行防护。
- 日报和异常通知。
- 统一日志和运行指标。

### P2：自动运营能力（后续阶段）

- 选题候选池与多维评分。
- 热点监控与来源可信度分级。
- AI 脚本增强，严格结构化输出并通过项目铁律校验。
- 发布后指标采集、内容效果归因和选题策略反馈。
- 多平台发布适配；每个平台单独验证官方接口与权限。

---

## 6. 关键现有文件与调用边界

| 能力 | 现有入口/实现 | 改造策略 |
|---|---|---|
| 周排期 | `gen_week_plan.py` → `forms/week_plan.py::build_week` | 作为现有选题/排期适配器 |
| 旧对比候选池 | `gen_next_schedule.py` | 暂时复用，后续逐步解耦 |
| 形态注册 | `forms/__init__.py`、`forms/rotation.py` | 保持插件契约 |
| 形态清单 | `forms/_kit/catalog.py` | 当前 17 形态声明真源 |
| 内容/图片 | `forms/_kit/recipes.py`、`api/image.py` | 复用 |
| 视频 | `forms/_kit/video_kit.py`、`api/video.py`、`core/media.py` | 先梳理双路径，再统一调用入口 |
| 配音 | `core/tts.py`、`make_week_videos.py` | 先收敛重复调用，不改变已验证音色 |
| 数据抓取 | `fetchers/registry.py`、`fetchers/base.py`、各 adapter | 保留 auto/inbox/static/derive 模式 |
| 质量检查 | `tools/selfcheck.py`、`tools/homogeneity_check.py`、`preflight.py`、各插件 `check()` | 组合，不降低阈值 |
| 发布 | `publish_lib.py`、`core/publish.py` | 仅创建待确认任务，用户确认后执行 |

---

## 7. 开发顺序与验收门

1. **先同步文档和日期配置**，不碰生产逻辑。
2. **记录用户本机的改造前测试基线**，明确现有 17 形态、周流水线和预检的当前状态。
3. **实现 SQLite 任务存储和状态机**，用模拟任务做单元测试。
4. **接入一个已有且低风险的内容形态**，验证任务执行、产物登记、失败重试和恢复。
5. **再接入整周生产**，先 dry-run，再小批量，再完整周任务。
6. **发布始终停在待确认状态**，不自动执行最终发表。
7. 每次改动按单一主题提交，中文提交说明；先在分支验证，再合并 main。

### 绝不作为“优化”执行的操作

- 不修改数据口径、版式阈值、预检红线来换取通过。
- 不自动抓取或覆盖用户参数总表，除非用户明确发出更新指令。
- 不自动发布到视频号。
- 不新增付费数据源或未经商用许可的模型/库。
- 不把生产产物和本地敏感配置提交进仓库。
- 不把旧 `流水线/` 当作现役主线。

---

## 8. 第一阶段完成的最终验收场景

给定一个明确的周次或一条选题任务：

1. 系统创建任务并记录唯一 ID；
2. 读取已批准的数据台账和证据；
3. 生成/读取内容台账；
4. 调用对应形态插件完成图、音频、视频；
5. 执行形态检查和发布前预检；
6. 归档 MP4、封面、脚本、证据清单、检查报告；
7. 输出“通过 / 失败 / 需要人工处理 / 待用户发布确认”状态；
8. 中途强制终止后，恢复任务且不重复已成功步骤。

满足以上条件，才算第一阶段的自动生产底座完成。


---

## 9. 第一轮代码实施进度（2026-12-18）

已在 `feat/ai-car-2.0-phase1-audit` 分支建立第一版基础设施，尚未合并 main：

| 模块 | 文件 | 当前能力 |
|---|---|---|
| 任务模型 | `core/tasks/models.py` | 任务/步骤状态、状态迁移、工作流步骤定义、人工闸门异常 |
| 任务存储 | `core/tasks/store.py` | SQLite 任务、步骤、事件、产物、证据持久化 |
| 工作流执行 | `core/workflow/runner.py` | 顺序执行、成功步骤跳过、失败重试、失败恢复、人工暂停 |
| 证据校验 | `core/evidence/validate.py` | 来源/采集时间/统计口径/证据状态校验 |
| 运维入口 | `tools/taskctl.py` | 创建任务、查看状态、列出任务 |
| 单元测试 | `tests/test_task_engine.py` | 生命周期、重试、断点恢复、人工闸门、证据追溯、非法状态迁移 |
| CI | `.github/workflows/task-engine-tests.yml` | Python 3.10/3.11/3.12 矩阵测试配置 |

### 本地试用命令

在 `新探索/05_脚本` 目录执行：

```powershell
& $py -m unittest discover -s tests -v
& $py tools\taskctl.py create --kind manual --payload-json '{\"topic\":\"SUV销量观察\"}'
& $py tools\taskctl.py list
& $py tools\taskctl.py status <task_id>
& $py tools\taskctl.py events <task_id>
& $py tools\taskctl.py artifacts <task_id>
& $py tools\taskctl.py evidence <task_id>
```

数据库默认保存在 `~/.ai-car/runtime/tasks.sqlite3`；也可通过 `AI_CAR_TASK_DB` 或 CLI 的 `--db` 指定路径，不会把运行数据库写进仓库。

### 当前验证状态与边界

- 代码已写入 GitHub 分支，并配置了标准库 unittest。
- GitHub Actions workflow 文件已登记为 active，并支持 workflow_dispatch 手动触发；由于当前 GitHub 写入连接产生的提交未返回关联 workflow run，本轮不能宣称 CI 测试已通过。
- 尚未在用户 Windows 本机的项目虚拟环境运行测试。
- 尚未接入真实周生产、TTS、FFmpeg 或视频号发布流程。
- 工作流执行器采用 at-least-once 语义：如果外部副作用完成后、结果落库前进程崩溃，恢复时会再次调用该步骤。接入下载、生成、上传等副作用时，handler 必须按上下文中的稳定 `idempotency_key` 做幂等保护。
- 当前 CLI 只负责任务管理；生产工作流注册和现有脚本适配是下一步，不能把“任务中心已建成”误报成“全自动视频生产已打通”。


## 10. 单条内容生产适配器

在任务中心之上，已增加第一条真实生产链适配器：

- `core/workflow/content.py`：校验现有台账记录 → 复用 17 形态插件出图 → 调用 `video_kit` 成片 → 调用 `preflight.py --new`。
- `tools/run_content_task.py`：单条内容的 dry-run、正式运行和任务恢复入口。
- `tools/taskctl.py resolve-human`：人工处理异常后，显式解锁暂停步骤。
- `.gitignore`：排除 `新探索/04_成片/*/新形态/_preflight.json` 运行产物。

### 运行方式（在本机项目虚拟环境中）

```powershell
Set-Location 'D:\\work\\副业\\ai_-car\\新探索\\05_脚本'
$py='D:\\work\\副业\\ai_-car\\.venv\\Scripts\\python.exe'

# 默认 dry-run：只读已批准台账和形态检查，不创建任务、不写图/视频
& $py tools\\run_content_task.py --week '2026-12-21至12-27' --key '2026-12-21_0700'

# 明确执行：生产成图/成片并跑单条 preflight
& $py tools\\run_content_task.py --week '2026-12-21至12-27' --key '2026-12-21_0700' --run

# 查询与恢复
& $py tools\\taskctl.py status <task_id>
& $py tools\\run_content_task.py --resume <task_id>
# 若状态为 needs_human，先修复问题，再解锁暂停步骤
& $py tools\\taskctl.py resolve-human <task_id> --step quality_gate --resolution-json '{"reviewed":true}'
# 仅当已检查确认要复用历史成图/成片时，才传 reuse_existing=true
& $py tools\\taskctl.py resolve-human <task_id> --step render_image --resolution-json '{"reuse_existing":true}'
& $py tools\\run_content_task.py --resume <task_id>
```

默认排期文件为 `新探索/02_参数库/排期台账_<week>.csv`；也可通过 `--sched` 传入绝对路径。

### 安全行为

- 只读取已有排期台账；不自动抓数、不更新车型参数、不改排期。
- 已有成图/视频不会被静默覆盖或默认复用；首次发现历史产物会暂停，检查后需用 `resolve-human --resolution-json '{"reuse_existing":true}'` 明确授权复用。进程中断留下的本任务中间产物可通过步骤状态恢复。
- 生产复用 `forms/<id>` 插件与 `forms/_kit/video_kit.py`，并尊重 compare/rank/single 等日更形态的专属成片适配器，不另写一套渲染和 TTS。  
- 检测到 `AI_CAR_LEGACY_VIDEO=1` 时会暂停，避免旧视频目录与新形态目录混用。
- 视频文件名以台账「视频文件名」列为准，内部生成的图片 stem 视频会在目标不存在时对齐到台账名。
- 只有单条 preflight 全绿才将任务标为完成；任务结果标记 `awaiting_user_confirmation`，不执行视频号发表。
- 对外部 TTS/FFmpeg 操作按 at-least-once 处理；异常中间产物不会被当作已通过成片。

### 发现的现行 SOP 文档偏差

静态检查发现 `AGENTS.md` 的周生产示例与实际脚本职责并不完全一致：

- `tools/render_forms.py` 是 17 形态样张工具，不是按 21 条周台账批量出图。
- `tools/video_all.py` 遍历 `picks.PICKS` 专题候选池，不是完整周台账 21 条视频的调度器。
- `gen_schedule_images.py` 才是按当前 `week_config.SCHED` 遍历台账出图的批量入口；`make_week_videos.py` 是旧式 8 秒批量成片链路。
- 17 形态通用成片能力在 `forms/_kit/video_kit.py`，日更插件也可能有各自的 `compose_video` 适配器。

因此本轮只开放单条内容适配器作为安全试点，不把这些命令直接拼成无人值守周生产。下一步应基于统一任务引擎实现真正读取 21 条台账的周级编排，并先 dry-run 对齐路径、命名和质检规则，再接整周生产。


## 11. 整周 21 条编排（代码试点）

已增加父子任务式周级编排：

- `core/workflow/weekly.py`：先验证 21 条台账、连续 7 天和每日 3 个时点；再按每条内容创建稳定 ID 的子任务；最后执行一次完整的 21 条 `preflight.py --new`。
- `tools/run_week_task.py`：整周 dry-run、正式执行和恢复入口。
- 父任务记录每条子任务 ID；单条失败/需人工处理时可定位、单独恢复；已完成子任务在周任务恢复时会跳过。  
- 单条与周任务按期次/条目使用稳定 ID；同一周/同一内容不会因重复点运行而生成新的并行任务。
- 排期文件在任务开始时计算 SHA-256；生产期间任何变更都会暂停，避免中途修改台账导致图文错配。
- 周任务完成前必须通过完整周预检，不能仅凭 21 次单条预检就进入发布队列。

### 整周运行命令

```powershell
# 默认只读检查：验证 21 条台账、形态、日期、文件命名和已有产物数量
& $py tools\\run_week_task.py --week '2026-12-21至12-27'

# 实际生产 21 条。默认不复用旧产物；遇到已有成图/成片会暂停。
& $py tools\\run_week_task.py --week '2026-12-21至12-27' --run

# 只有确认现有成图/成片均与当前台账一致时，才显式授权复用
& $py tools\\run_week_task.py --week '2026-12-21至12-27' --run --reuse-existing

# 查询、定位子任务、恢复周任务
& $py tools\\taskctl.py status <parent_task_id>
& $py tools\\taskctl.py events <parent_task_id>
& $py tools\\run_week_task.py --resume <parent_task_id>
```

### 当前限制

- 周级编排代码已建立，但本轮没有用户 Windows 环境和素材库，尚未执行 dry-run 或真实周生产。
- 整周运行仍只消费用户已批准的排期，不自动刷新数据、不改台账、不自动发布。
- 默认对历史文件采取 fail-closed；`--reuse-existing` 是显式复用授权，不代表对旧文件内容正确性的自动证明。最终仍需完整 preflight。
- 父任务遇到某条子任务 `needs_human` 时，先通过父任务事件查到 child task ID；处理并解锁子任务后，再解锁父任务的 `produce_week` 步骤并恢复。


### 执行互斥与进程恢复

任务执行器现已增加 SQLite 原子租约：

- 同一期次同一条内容使用稳定任务 ID，单条入口与周任务子任务共享 ID；重复启动会复用原任务，不会创建并发重复生产。  
- 同一个任务同时只能由一个进程执行，防止重复生成、重复写文件。
- 默认租约 1 小时；工作流在步骤边界和长操作前后续租。
- 正常结束或捕获异常会释放租约；进程被强制结束时，租约到期后可恢复。
- 查看租约：`python tools/taskctl.py lease <task_id>`。
- 确认原进程已经退出后，可用 `python tools/taskctl.py unlock-lease <task_id> --confirm-no-process` 清理遗留租约。不要在原生产进程仍运行时强制解锁。
