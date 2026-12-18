# AGENTS.md · AI评车 生产线交接说明

> 给 Codex 及后续接手的人/Agent 的**唯一入口文档**。
> 读完这一份就能上手改代码、跑周更、发视频号，不必先读历史方案。
> 最后更新：2026-12-17（周次 2026-12-21 至 12-27 待开工）。

---

## 一、这个项目是什么

微信视频号「AI评车」的**周更短视频生产线**。核心不是"做内容"，而是**把内容做成可复现的工业流程**：

```
数据 → 台账 → 成图 PNG → 配音 → 竖屏成片 mp4 → 预检 → 视频号定时发布
```

- 一天 3 槽（07:00 / 11:00 / 19:00），一周 21 条。
- 成片规格：1080×1920 竖屏、30fps、时长 8.4~9.8 秒（硬顶 9.8，闸门 9.9）、封面取第 6.0 秒帧。
- 除文案精修与异常排查外，**出图/配音/合成全部本地完成，不消耗任何图片或视频模型额度**。
- 数据只认权威源：工信部、中汽协、乘联分会、海关、央视网、总局召回公告、巨潮/交易所公告。**懂车帝只用于销量零售口径的接口取数，且对外文案一律不提来源。**

### 当前状态（2026-12-17）

- 17 个形态已全部合入主干（5 个日更 + 12 个专题），可插拔。
- 2026-12-14 至 12-20 周次：21 条成图 + 21 条成片全部产出、预检 21/21 通过、21 条已定时发布到视频号并逐条核到「将于…发表」。
- 下一个待开工周次：2026-12-21 至 12-27。

---

## 二、运行环境（换机器只有这几处会变）

| 项 | 值 |
|---|---|
| 仓库根 | `D:\work\副业\ai_-car` |
| 生产线主体 | `新探索\`（周更数据与产物） |
| Python | `D:\work\副业\ai_-car\.venv\Scripts\python.exe`（**必须用这个，系统 python 缺 PIL/依赖**） |
| ffmpeg / ffprobe | `C:\ffmpeg\bin\ffmpeg.exe`、`ffprobe.exe` |
| BGM 库 | `D:\work\副业\配音`（12 首） |
| 平台 | Windows 10，**PowerShell 7**（不是 5.1） |
| 远端 | `https://gitee.com/welldoneboy/ai_-car.git`，分支 `main` |

### 环境坑（踩过，别再踩）

1. **Bash 不可用**，只有 PowerShell。用 `$env:NAME='x'`，不要写 `export NAME=x`。
2. **不支持 heredoc**。多行 Python 必须先落盘再执行：
   ```powershell
   @'
   import csv
   print("ok")
   '@ | Set-Content -Path _tmp.py -Encoding UTF8
   & $py _tmp.py
   ```
3. 跑 `tools\grab_frame.py` 等直接 import 项目模块的脚本，必须先设：
   ```powershell
   $env:PYTHONPATH='D:\work\副业\ai_-car\新探索\05_脚本'
   ```
4. CSV 一律 `utf-8-sig` 读写，否则 Excel 打开乱码、中文键匹配失败。
5. 抽帧**不要用 `ffmpeg -ss`**（会落到关键帧，误判首帧为空），用 `tools\grab_frame.py <mp4> <帧号> <out.png>`。

---

## 三、目录结构与入库口径

```
ai_-car/
├── AGENTS.md                 ← 本文档
├── 新探索/                    ← 现行生产体系（唯一活跃目录）
│   ├── 01_素材库/            车图（换牌后）、logo、国旗。不入库
│   ├── 02_参数库/            车型配置总表、集团映射表、可对比车型池、
│   │                        测评清单、各形态台账 CSV、形态清单、周排期台账 CSV
│   ├── 03_对比方案/<周次>/    成图 PNG（入库）+ 同名 .rows.json 行坐标（不入库）
│   ├── 04_成片/<周次>/新形态/ 成片 mp4、_cover/ 封面、audio/ 配音。全部不入库
│   ├── 05_脚本/              ← 代码本体，见第四节
│   ├── 06_文档/              铁律、SOP、排期、总览、数据源台账
│   └── 07_原型_新形态/        隔离期原型，**不要合入**（gitignore）
├── 流水线/                    早期 v1 链路，历史留存，**不要在此新增功能**
├── jianying-editor/           剪映自动化封装（独立能力，非周更链路必需）
└── .venv/
```

**入库**：`05_脚本` 代码、`06_文档` 文档、`03_对比方案` 的 PNG。
**不入库**：所有 mp4、台账/清单 CSV、`*.rows.json`、榜单快照、车图、封面/发布版/配音目录、台账备份 `*旧_*.csv`、预检 `_preflight.json`。规则全在 `.gitignore`，改产物路径前先看它。

---

## 四、代码架构（三层，改之前先判断该改哪层）

```
新探索/05_脚本/
├── forms/                    ← 形态插件层（17 个子包，一个形态一个）
│   ├── __init__.py           注册表：pkgutil 自动扫子包，**新建子包不用改这个文件**
│   ├── base.py               FormPlugin 契约：pick_week / compose_copy / render /
│   │                         compose_video / check + 可选钩子 fill_rows
│   ├── rotation.py           ROTATION（日更 5 类顺序）+ TOPIC_ORDER（专题 12 条）
│   ├── _kit/                 ← 共用基座，所有插件继承它
│   │   ├── catalog.py        **17 形态的唯一清单真源**（数据文件/动效池/BGM池/过期阈值）
│   │   ├── plugin_base.py    KitPlugin：把契约转发到 _kit
│   │   ├── recipes.py        render（5 个版式分支）/ copy / video / check 统一实现
│   │   ├── draw.py           所有画法原语（rank_rows / vs_pair / group_tree / bar_h …）
│   │   ├── theme.py          深色卡主题、页眉页脚、注脚分层
│   │   ├── voice.py          口播钩子（@hook("form_id")）、40 字上限、报价格式化
│   │   ├── video_kit.py      成图+口播 → mp4；动效 MODES_BY_FORM、BGM_BY_FORM
│   │   ├── picks.py          取数：把各形态的数据源变成 rec
│   │   └── source.py / ledger.py / text.py / check.py
│   └── <form_id>/plugin.py   子包本体，通常只有 5~10 行声明
├── api/                      ← 对外能力薄封装（capability surface）
│   ├── image.py              render(rec|key)，按台账「形态」字段分派插件
│   ├── video.py              compose / compose_one / compose_by_key
│   ├── voice.py              speak(text, out, speaker)
│   ├── cover.py              frame(6.0s) / to_3x4 / card / publish
│   └── pipeline.py           rebuild(key, what=img,video,cover,pub,check)
├── core/                     ← 跨形态通用层（配置/取数/配音/合成/发布/闸门）
├── fetchers/                 ← 数据管道：抓取、解析、台账合并、新鲜度
├── tools/                    ← 运维脚本：周排期、全量出图/出片、盘点、自检、抽帧
└── *.py                      ← 顶层 CLI（run_week / preflight / publish_lib / rebuild_one …）
```

### 三条架构不变量

1. **台账是唯一真源**。一条内容一行 CSV，文件名、落位、命名全以台账字段为准；插件产出的临时文件名必须由 `api.pipeline._settle()` 对齐到台账名。
2. **形态只声明，不重写**。新形态 = `forms/<id>/plugin.py` 声明 `form_id/label/topic_freq` + `catalog.py` 加一条 + `picks.py` 登记取数函数。绘制、文案、自检、坐标 sidecar 全部继承 `_kit`，**不要复制另一份渲染代码**。
3. **改渲染改 `_kit/draw.py`，改口播改 `_kit/voice.py`，改编排改 `api/pipeline.py`**。三者互不越界。

### 版式与动效（扩展时先认这两张表）

`rec["版式"]` 取值决定走哪个画法：`rank | rank2 | vs | epair | credit | gpair | gtree | bar | series | brief`。

动效用 `catalog.py` 的 `modes` 声明，`video_kit.py` 按 `MODES_BY_FORM` 分派，共 5 种：
`wipe`（上→下揭）/ `rise`（下→上揭）/ `flush`（左→右擦）/ `cascade`（标题先落+内容右→左）/ `focus`（推镜回落）。
**动效原语只有「整图 copy + 背景色矩形遮罩」和「crop+resize」，禁止用 `img.paste()` 做位移**（长序列会出残帧）。

---

## 五、每周标准作业（AI评车 2.0）

以下流程以**已批准的排期台账**为输入。生成/更新台账属于参数更新，只有用户明确要求时才执行；不允许把数据刷新和排期生成挂成无人值守任务。

```powershell
Set-Location 'D:\\work\\副业\\ai_-car\\新探索\\05_脚本'
$py='D:\\work\\副业\\ai_-car\\.venv\\Scripts\\python.exe'
$env:PYTHONPATH='D:\\work\\副业\\ai_-car\\新探索\\05_脚本'
$env:CAR_PERIOD='本周'; $env:CAR_WEEK='2026-12-21至12-27'

# 1) 只有用户明确要求生成/更新排期时才运行；先 dry，确认后再真写
& $py 'tools\\gen_week_forms.py' --start 2026-12-21 --dry
# 经明确授权后：
# & $py 'tools\\gen_week_forms.py' --start 2026-12-21

# 2) AI评车 2.0 整周只读检查：验证 21 条、形态、日期、文件命名和已有产物
& $py 'tools\\run_week_task.py' --week '2026-12-21至12-27'

# 3) 明确执行 21 条生产、单条恢复和最终全周 preflight
& $py 'tools\\run_week_task.py' --week '2026-12-21至12-27' --run

# 只有确认所有已有成图/成片都与当前台账一致时，才加 --reuse-existing
# & $py 'tools\\run_week_task.py' --week '2026-12-21至12-27' --run --reuse-existing

# 4) 单条任务 dry-run / 正式生产
& $py 'tools\\run_content_task.py' --week '2026-12-21至12-27' --key '2026-12-21_0700'
# & $py 'tools\\run_content_task.py' --week '2026-12-21至12-27' --key '2026-12-21_0700' --run

# 5) 任务状态、事件、产物与恢复
& $py 'tools\\taskctl.py' status <task_id>
& $py 'tools\\taskctl.py' events <task_id>
& $py 'tools\\taskctl.py' artifacts <task_id>
& $py 'tools\\run_week_task.py' --resume <parent_task_id>
```

> **旧命令职责说明：** `tools/render_forms.py` 是形态样张工具；`tools/video_all.py` 遍历专题候选池，不是完整 21 条周台账调度器。不要再把二者当作整周生产入口。整周 2.0 工作流会复用现有形态插件和 `video_kit`，并在最后执行一次完整 21 条 `preflight.py --new`。默认不覆盖、不复用历史产物；复用必须明确授权。

> `--new` 是**新形态口径开关**：时长 7.5~9.9、短标题≥4 字、封面从 `_cover\\<成图名>_封面.png` 找、放行「销量榜」等同质化词。旧周次不加 `--new`，两套判据互不污染。**不许为了变绿去改阈值。**

### 发布到视频号

`publish_lib.do_one(rec)` 走七步：上传 → 标题 → 描述 → 定时 → 原创 → AI 标注 → 发表 → 核列表。返回 `OK <日期> <时点> :: upload,title,desc,time=...,original,ai,verified` 才算成功。

```python
import os, csv
import aha_browser_use as bu      # 注意是 aha_ 前缀，不是 seed_browser_use

# 必须设，publish_lib 靠它找 mp4 和 _preflight.json
os.environ["CAR_OUT"] = r"D:\work\副业\ai_-car\新探索\04_成片\本周_2026-12-21至12-27\新形态"

rows = list(csv.DictReader(open(r"...\排期台账_2026-12-21至12-27.csv", encoding="utf-8-sig")))
rec = rows[0]
print(__import__("publish_lib").do_one(rec))   # 一个 cell 只发一条
```

**发布硬约束（每一条都是实际卡过两小时的坑）**

| 约束 | 原因 |
|---|---|
| **发布标题 ≥ 6 个字** | 5 字标题（如「轿车销量榜」）会让整排按钮静默置灰，只给一行红字「标题至少6个字」，不弹窗不报错 |
| **标题禁中文标点** `，。、；！…` | 会导致「发表」按钮整页 disabled，同样无 toast。发布侧 `clean_title()` 自动换空格兜底 |
| **一次只发一条，别批** | 一个 cell 连发 ≥2 条必超时，且旧任务留在后台占页面 → `another page operation is already running` |
| **视频号页面里常驻的「你还不能发表视频…管理员」是模板节点** | 一切正常时也能读到。判断顺序应是：① 看输入框下红字 ② 看 `button.className` 是否含 `weui-desktop-btn_disabled` ③ 再看有无真实弹层 |
| **原创 + 「含AI生成内容」必勾，不加合集** | 平台规则 + 用户明确要求 |
| **列表页核到「将于…发表」才算发完** | 每页 20 条，21 条会跨页，**必须翻第 2 页**复核 |

---

## 六、必须遵守的业务铁律（完整 90 条见 `新探索\06_文档\项目铁律.md`）

只列最容易被改错、改错就废一条片的：

1. **口径不混**：一份图一个口径。集团级走公告批发量，品牌/车系级走零售量，图上必须写明。出口份额一律按「占榜内」自算，不用第三方份额。
2. **榜单级别要搬完整档位**：MPV 必须含 `23,24` 两档，`0-5/10-14/20-24` 这类区间不许截断。
3. **同车系不同动力合并计一款**；车名必须带品牌（「比亚迪元UP」不能只写「元UP」）。
4. **口播像人说话**：不念「级别」，直接说「MPV 销量榜 / SUV 销量榜 / 轿车销量榜」；不念图表术语；价格只取一位小数（9.7 万→可说，9.7299 万→禁止）；级别与能源之间加「版」字过渡。
5. **文案不许出现第三方来源名**（懂车帝等），禁止出现 `c-ncap.org.cn`，对外统一叫「中汽碰撞测评」。
6. **样例/待核验脚注不许进正式发布**；改脚注或标题必须重跑 `gen_week_forms.py` 再生台账，只跑 `rebuild_one` 不生效。
7. **深色卡底部三条文字分层固定**：汇总 1530 / 口径注脚 1566 / CTA 1600，不许叠字。
8. **排期换位走显式 `sub_idx`**，不许依赖「形态出现顺序」，否则三个榜单级别全错位且校验查不出来。
9. **平台处罚车型 8 款禁入**：零跑D19、比亚迪大唐EV、深蓝S09、大众ID.ERA5S、马自达EZ-6、岚图追光S、广汽传祺向往S9、比亚迪海狮08DM。
10. **当月不排上上月内容**；当月 15 号后才可发上月榜单；年/季形态（双积分/营收/保值率）排期前先校验数据时效。
11. **每条成片首帧必须有内容**：`video_kit.compose()` 的 `card_lead` 必须显式传（默认 0.3），否则首帧是纯色底、视频号缩略图全黑。
12. **每次踩坑必须回写铁律**（第 51 条母条）。新条目从 88 起编号，写「现象 / 根因 / 后果」三段。

---

## 七、已知债务与雷区

**不要做**

- 不要往 `流水线/` 加功能，那是 v1 历史链路。
- 不要合入 `新探索\07_原型_新形态\_可合入骨架\`，主干已实现，合进去等于复制 108 个重复文件。
- 不要改 `.gitignore` 把 mp4 / 台账 CSV / `_preflight.json` 放进库，仓库会膨胀到不可用。
- 不要「为了通过预检」放宽 `preflight.py` 的阈值；它红是因为片真有问题。
- `--no-backup` 且目标 mp4 已存在时，`pipeline.rebuild` 会直接 `SystemExit`，这是设计行为。

**已知未闭环**

- `compare` 形态的选题/文案仍依赖老链路 `gen_next_schedule` 的行池，插件不重算选对（选题资产依赖，非代码耦合）。
- 通用成片本体 `make_week_videos.compose_one` 尚未下沉 `core`，仍被各 `video.py` 复用。
- 榜单车图受 CDN 影响，6 秒超时内可能留空，正式出片前需放宽超时或离线预下载。
- 车型配置总表 `扬声器数量` 列混入选装包价格文本，待清洗。
- `新探索\06_文档\项目总览_架构与形态.md` 是 2026-12-07 快照（只写了 5 个形态），**形态清单以 `forms/_kit/catalog.py` 为准**。

---

## 八、给 Codex 的工作约定

1. **改之前先定位层级**：这个是「形态专属」还是「跨形态通用」？通用能力放 `core/` 或 `_kit/`，别塞进某个 `forms/<id>/`。
2. **改完必须自证**：至少跑
   ```powershell
   & $py 'tools\selfcheck.py'                      # 全链路回归，问题项须为 0
   & $py 'tools\homogeneity_check.py'              # 同质化自检，退出码 0 才算过
   & $py 'preflight.py' ... --new                  # 21 条 0 红
   ```
3. **提交信息用中文，写清「改了什么 + 为什么」**，一条提交只做一件事：
   ```
   fix(publish): 视频号标题<6字会静默置灰，preflight+publish_lib 双层拦截
   feat(form): 新增集团族谱形态 group_tree，含型号档位与合资虚线分支
   docs(铁律): 补 88-89 条——xxx / xxx
   ```
4. **新增数据源先落 `06_文档\数据源台账_出处与可获取数据.md`**（记录来源、可获取字段、复用性），再写 fetcher。
5. 不确定口径时**停下来问，不要猜**。这个项目里「差一位小数」和「错一个档位」都会被用户当场抓出来。

---

## 九、常用文档索引

| 文档 | 用途 |
|---|---|
| `新探索\06_文档\项目铁律.md` | **90 条硬规则，改任何东西前先搜一遍** |
| `新探索\06_文档\视频号发布SOP.md` | 发布全流程 + 浏览器自动化细节 |
| `新探索\06_文档\数据源台账_出处与可获取数据.md` | 每个数据从哪来、能取什么字段 |
| `新探索\06_文档\同级别定义与对比配对规则.md` | 什么车能和什么车比 |
| `新探索\05_脚本\README.md` | 主干说明、加新形态的 4 步、成片链路参数 |
| `新探索\06_文档\排期_<周次>.md` | 当周 21 条排期与选题理由 |


---

## 十、AI评车 2.0 任务中心（新增）

AI评车 2.0 在现有 17 形态生产体系上新增任务中心，代码位于：

- `新探索/05_脚本/core/tasks/`：SQLite 任务、步骤、事件、产物和证据存储；
- `新探索/05_脚本/core/workflow/`：工作流执行器与单条内容适配器；
- `新探索/05_脚本/core/evidence/`：数据证据校验；
- `新探索/05_脚本/tools/taskctl.py`：任务查询与人工闸门解锁；
- `新探索/05_脚本/tools/run_content_task.py`：单条内容生产入口。

### 单条生产试点

必须先确认排期 CSV 已存在且已由用户批准。该工具默认 dry-run：

```powershell
Set-Location 'D:\\work\\副业\\ai_-car\\新探索\\05_脚本'
$py='D:\\work\\副业\\ai_-car\\.venv\\Scripts\\python.exe'

# 只读检查
& $py tools\\run_content_task.py --week '2026-12-21至12-27' --key '2026-12-21_0700'

# 明确执行成图、成片和单条预检
& $py tools\\run_content_task.py --week '2026-12-21至12-27' --key '2026-12-21_0700' --run

# 整周 21 条：默认 dry-run，确认后才传 --run
& $py tools\\run_week_task.py --week '2026-12-21至12-27'
& $py tools\\run_week_task.py --week '2026-12-21至12-27' --run

# 查询任务、查看产物/事件、恢复中断任务
& $py tools\\taskctl.py status <task_id>
& $py tools\\taskctl.py artifacts <task_id>
& $py tools\\taskctl.py events <task_id>
& $py tools\\run_content_task.py --resume <task_id>
```

任务数据库默认位于用户目录 `~/.ai-car/runtime/tasks.sqlite3`，可用 `AI_CAR_TASK_DB` 或 `--db` 指定。不要把 SQLite 数据库复制进 Git。同一任务有 SQLite 执行租约，不要并发启动同一任务；进程被强制结束后，确认没有原进程再用 `taskctl.py unlock-lease <task_id> --confirm-no-process` 清理遗留锁。

若任务进入 `needs_human`，必须先人工处理异常，再用 `taskctl.py resolve-human <task_id> --step <step_name>` 显式解锁；不得自动跳过证据冲突或质量闸门。历史成图/成片默认不复用；确认文件确实对应当前台账后，才可在解锁时传 `--resolution-json '{"reuse_existing":true}'`。

### 重要边界

1. 该试点只读取现有排期，不自动抓取或更新素材/参数，不修改台账。
2. 只生产单条内容，不代表整周 21 条生产已打通。
3. 生产复用插件和 `video_kit`，通过 `preflight.py --new` 后任务才完成。
4. 整周入口 `tools/run_week_task.py` 使用父任务 + 21 个子任务，完成前会执行全周预检；任务完成只表示生产和质检通过，视频号最终发布仍必须用户确认。
5. 工作流对外部副作用是 at-least-once，handler 必须使用稳定幂等键，不能假设 exactly-once。
6. `tools/render_forms.py` 是形态样张工具，`tools/video_all.py` 是专题候选池批量出片工具；二者都不是完整 21 条周台账调度器。不要直接将它们拼成周级无人值守流水线。
7. 本机回归仍须按本节后续自测规范执行；GitHub Actions 未显示成功记录前，不得宣称 CI 通过。
