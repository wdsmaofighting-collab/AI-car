# AI评车 · 自动化流水线（5 段 + 周交付物）

> ⚠️ **归档状态（2026-12-05）**：本目录为**只读存档**，不再参与新排期与成片。
> 销量榜形态已迁入 `新探索\05_脚本\forms\rank\` 插件（8s / 5~10 行 / 维度轮转）；
> 对比线在 `新探索\05_脚本\forms\compare\`，单车速览在 `forms\single\`。
> 本目录的历史脚本、数据快照、成片样例仅作资产留存与溯源，改动请落到 `新探索\` 对应插件。

> 一键跑通：**懂车帝数据 → 榜单图片 → 动画成片 → 视频号发布**（主流水线）
> 数据铁律：全部来自懂车帝（接口，免登录），**绝不编造**。

---

## 1. 目录结构（每个目录的职责）

```
流水线/
├── 00_运营策略/                # 运营规则与选题标准（文档，无脚本）
│   └── 运营铁律与规则.md         ← 最高优先级规则总表（五条铁律 + 发布规格）
├── 01_数据拉取/                # 阶段1：拉数据（Python 标准库 urllib，免登录）
│   ├── fetch_rank.py           #  懂车帝销量排行接口 → data/<月份>_*.json
│   └── data/                   #  所有数据 JSON 快照（可审计、可溯源）
├── 02_图片生成/                # 阶段2：出图（本地 Chromium 无头截图）
│   ├── rank_anim_video.py      #  ⭐动画成片（唯一成片链路：9s/top10/0.5s弹入/配色随机）
│   ├── generate.py             #  静态榜单图（仅周计划/文案用途，不用于成片）
│   ├── planner.py              #  周计划生成器（weeks/<周ID>/plan.json）
│   ├── config/ body_type.json  #  车型分类（SUV/轿车/MPV，静态；销量仍来自懂车帝）
│   ├── weeks/<周ID>/           #  每周围绕周计划的 plan.json + images/ + posts/文案
│   └── output/                 #  单张出图产物
├── 03_剪映成片/                # 阶段3：图片→成片
│   ├── make_video.py           #  剪映草稿（已废弃成片用途，仅供早期存档）
│   └── （jianying-editor skill 在 skill 库，不在此目录）
├── 04_视频号发布/              # 阶段4：视频号自动发布
│   ├── 发布手册.md             #  浏览器自动上传/填表/声明原创/标注/定时（wujie 套路）
│   └── publish_batch.py        #  批量发布调度器（声明原创必勾 + 含AI必勾 + 合集 + 定时）
├── build_week.py               # 周交付物汇总器（一键打包一周成品）
├── 周交付物/                   # build_week.py 输出（<周ID>_汇总/：数据/图/视频/物料）
├── 平台适配指南_Windows.md     # Mac ↔ Windows 改造明细与部署清单
└── README.md
```

---

## 2. 快速跑通主流水线（4 阶段）

> ⭐ **唯一成片链路（2026-10-24 铁律）**：早晚视频一律走动画链路 `rank_anim_video.py` → ffmpeg 三路混音；静态图 generate.py 旧版式仅保留周计划/文案用途，不再用于成片。

```bash
# 阶段1：拉数据（9月燃油SUV TOP10，铁律：榜单最多 top10）
cd 01_数据拉取 && python3 fetch_rank.py --month 202609 --count 10 --energy fuel --level suv

# 阶段2a：生成动画成片（主链路：9s / 30fps / 竖屏1080x1920 / top10 / 0.5s弹入 / 配色随机）
cd ../02_图片生成 && python3 rank_anim_video.py --json <数据JSON绝对路径> --title "标题" \
    --subtitle "2026年9月 · 全国零售量" --rows 10 --seconds 9 --fps 30 --theme random --out <纯文件名>_v11.mp4
#  → ffmpeg 三路混音（视频+配音延迟0.3s+音量1.3，BGM截9s音量0.22）→ *_v11_vo.mp4
#  铁律：top10 / 0.5s 弹入 / <5条不发 / 品牌logo必带 / 配色随机，见 00_运营策略/运营铁律与规则.md

# 阶段2b：（可选，仅周计划/文案用途）静态榜单图 generate.py
cd ../02_图片生成 && python3 generate.py --template T01 --month 202609

# 阶段4：视频号发布（见 04_视频号发布/发布手册.md，浏览器自动操作：上传/短标题/描述/
#        声明原创必勾/含AI生成内容必勾/合集/定时 全链路，已踩平 wujie shadow DOM 的坑）
```

---

## 3. 每周交付物工作流（推荐主节奏）

一周内容（8 天 × 早晚 = 16 条）一次跑完，产物按阶段归集：

```bash
# ⓪ 查重（强制）：先通读当月发布台账，确保新选题与已发主题不重复
#    台账：00_运营策略/视频发布记录.md（含「本月已用主题清单」）
#    规则：同一数据月份内，同一主题/近似主题（如 纯电轿车 vs 新能源轿车、带价位 vs 不带价位）不得重发

# ① 规划下周（自动选数据月份/周类型/品牌轮换）
cd 02_图片生成 && python3 planner.py && python3 planner.py --apply

# ② 一键打包周交付物（数据计划/榜单图/直接发布mov/剪映草稿/文案+物料包）
cd .. && python3 build_week.py --week-dir 02_图片生成/weeks/2026-Wxx --reuse-videos --drafts
```

输出 `周交付物/<周ID>_汇总/`：

```
<周ID>_汇总/
├── 1_数据计划/      plan.json（周计划+数据快照，可审计）
├── 2_榜单图片/      N 张榜单图 PNG（数据真相源）
├── 3_视频/
│   ├── 直接发布版/   N 个 .mov（ffmpeg 合成，立即可发，推荐）
│   └── 剪映草稿/     N 个软链 → 剪映草稿箱（需手动导出，可选）
└── 4_发布物料/
    ├── <周ID>_发布文案.md    母版：标题/描述(含话题)/视频标题(≤16字)
    └── <周ID>_发布物料包.md  可执行清单：按天排列+勾选框+每条视频全路径
```

**build_week.py 常用参数**：`--week-dir` 源周目录｜`--reuse-videos` 复用已有 mov｜`--bgm xxx.mp3` 混音｜`--drafts` 生成剪映草稿软链｜`--list` 列出周目录。

---

## 5. 需要什么环境（新机器部署清单）

| 阶段 | 依赖 | 版本要求 |
| --- | --- | --- |
| 全部 | Python 3 | ≥3.9（只用标准库 urllib/re/json/subprocess） |
| 1 | 网络可达 www.dongchedi.com | 免登录；若被限流加 UA/Referer（脚本已内置） |
| 2 | 本地 Chromium | 任一路径可：Chrome / Edge / Playwright headless_shell（脚本自动探测 Mac 与 Win 路径） |
| 3 | 剪映专业版 + jianying-editor skill（仅在要剪映草稿时）；ffmpeg（直出 mov 用） | 剪映 v5.9+（draft_info.json）；ffmpeg 任意版本 |
| 4 | 豆包浏览器（登录视频号后台） | 登录态由你扫码；发布套路见发布手册 |
| 定时 | 本机 doubao cron（仅「W44逐日补定时发布」12:00 在跑） | 换机后在新的豆包环境重建即可（见下） |

### 换电脑迁移（Mac / Windows 均可）

1. `git clone git@gitee.com:welldoneboy/ai_-car.git`（仓库含整个 `流水线/`）；
2. 装 Python3 + Chromium（Mac：`brew install --cask google-chrome`；Windows：装 Chrome/Edge）；
3. （可选）装剪映专业版 + 注册 jianying-editor skill；装 ffmpeg（Mac `brew install ffmpeg`，Win `winget install ffmpeg`）；
4. 首次跑阶段4 前：豆包浏览器打开视频号后台扫码登录（登录态保存后定时发布即可复用）；
5. 重建定时任务：照 `doubao-cron-scheduler` skill 重建（W44 补定时任务 query 见 `03_剪映成片/publish_batch.py` 的 QUEUE_W44）。

> Windows 专属改造明细见 `平台适配指南_Windows.md`（UA/chromium 路径/make_video skill 探测/ffmpeg fallback 均已适配）。

---

## 6. 数据核验（铁律）

- 榜单：`fetch_rank.py` 请求 `https://www.dongchedi.com/motor/pc/car/rank_data?...`，返回 JSON 直接落盘 `01_数据拉取/data/`，生成图用同一份 JSON；
- 车型分类：以接口 `outter_detail_type` 权威字段过滤（0~6 轿车 / 10~14 SUV / 21~24 MPV），静态表仅兜底；
- 发布配置：「声明原创 + 含AI生成内容」必勾，合集归入对应月份榜单。

---

## 7. 迭代记录

| 日期 | 变更 |
| --- | --- |
| 2026-10-24 | 全链路冲突复核：发布脚本改为声明原创必勾（publish_batch.py 新增 select_original）；make_video 默认 8s→9s；README 阶段3 示例更新为动画主链路（9s/top10/配色随机）；热点子流水线停用（fetch_news.py/hot_news_card.py/热点标准文档已清理，定时任务已删） |
| 2026-10-20 | 运营规则总纲（`00_运营策略/运营铁律与规则.md`）：三条铁律（top10 / 0.5s / <5条不发）、早晚全动画、发布规格（必勾声明原创+含AI、9s配音、合集、定时上限未来7天）；旧文档冲突已按用户裁决统一 |
| 2026-10-19 | 早晚全部动画版（rank_anim_video.py 动画管线取代静态图+剪映链路）；12 条（20-25号）定时发布，特斯拉榜（<5条）撤下由插混SUV顶替 |
| 2026-10-17 | 成片参数更新：≤9s / **带配音**（内容简单有钩子）/ BGM=剪映收藏四首随机；W44 方案+配音沉淀至周 md |
| 2026-10-15 | 新增子流水线：fetch_news.py（评分Top10）+ hot_news_card.py + 00_运营策略选题标准 + 每日11:30定时任务（10候选→选1→出图→确认→定时发布）【2026-10-24 已停用清理】 |
| 2026-10-14 | 成片参数定稿：≤8s / 无配音 / BGM=剪映收藏四首随机；声明原创+标注路径固化 |
| 2026-10-14 | 推送 gitee（main 分支），跨平台 Mac/Windows 适配完成 |
