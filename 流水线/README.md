# AI评车 · 自动化流水线（4 阶段 + 周交付物）

> 一键跑通：**懂车帝数据 → 榜单图片 → 剪映成片 → 视频号发布**
> 数据铁律：全部来自懂车帝接口（免登录），绝不编造。

## 目录

```
流水线/
├── 01_数据拉取/          fetch_rank.py  ← 懂车帝接口拉数据 → JSON
├── 02_图片生成/          generate.py / planner.py ← 榜单图（1080x1920）
├── 03_剪映成片/          make_video.py ← 图片→成片（草稿/直出mov）
├── 04_视频号发布/        发布手册 ← 浏览器自动上传/填表/定时
├── build_week.py         周交付物汇总器（一键打包一周成品，见下）
├── 周交付物/             build_week.py 的输出（<周ID>_汇总/）
└── README.md
```

## 快速跑通（4 个阶段）

```bash
# 阶段1：拉数据（9月燃油SUV TOP15）
cd 01_数据拉取 && python3 fetch_rank.py --month 202609 --count 15 --energy fuel --level suv

# 阶段2：生成榜单图（复用阶段1同维度）
cd ../02_图片生成 && python3 generate.py --template T01 --month 202609

# 阶段3：剪映成片（生成草稿/直出mov）
# 成片参数约定（2026-10-14 用户定稿）：①时长统一 ≤8s ②暂时不配音（--narration 留空）
#   ③BGM 直接用剪映里抖音收藏的免费音乐（--bgm-id <music_id>，查 02_图片生成/../jianying-editor/data/cloud_music_library.csv 中 douyin_collect 分类）
cd ../03_剪映成片 && python3 make_video.py --image ../02_图片生成/output/T01_202609.png \
    --name "AI评车_9月纯电榜" --title "9月纯电车型销量榜" --duration 8s --bgm-id 7086058997194689311

# 阶段4：视频号发布（见 04_视频号发布/发布手册.md，豆包浏览器自动操作）
```

## 每周交付物工作流（推荐，吸收自 2026-W42_汇总）

一周内容（如 8 天 × 早晚 = 16 条）一次跑完，产物按阶段归集：

```bash
# ① 规划下周（生成 weeks/2026-Wxx/plan.json，自动选数据月份/周类型/品牌轮换）
cd 02_图片生成 && python3 planner.py && python3 planner.py --apply   # 生成计划并批量出图+写文案

# ② 一键打包周交付物（数据计划/榜单图/直接发布mov/剪映草稿软链/文案+物料包）
cd .. && python3 build_week.py --week-dir ../榜单图生成器/weeks/2026-Wxx --reuse-videos --drafts
```

输出 `周交付物/2026-Wxx_汇总/`：

```
2026-Wxx_汇总/
├── 1_数据计划/      plan.json（周计划+数据快照，可审计）
├── 2_榜单图片/      N 张榜单图 PNG（数据真相源）
├── 3_视频/
│   ├── 直接发布版/   N 个 .mov（ffmpeg 合成，立即可发，推荐）
│   └── 剪映草稿/     N 个软链 → 剪映草稿箱（需手动导出，可选）
└── 4_发布物料/
    ├── <周ID>_发布文案.md    母版：标题/描述(含话题)/视频标题(≤16字)
    └── <周ID>_发布物料包.md  可执行清单：按天排列+勾选框+每条视频全路径
```

**build_week.py 常用参数**：
| 参数 | 说明 |
|---|---|
| `--week-dir` | 源周目录（含 plan.json / images / 可选 .mov） |
| `--reuse-videos` | 周目录已有 .mov 则直接复用，不重新合成 |
| `--bgm xxx.mp3` | 合成视频时混入配乐 |
| `--drafts` | 额外生成剪映草稿软链 |
| `--list` | 列出已有周目录 |

## 依赖

| 阶段 | 依赖 |
|---|---|
| 1 | Python3 标准库（urllib） |
| 2 | Python3 + 本地 Chromium（无头截图） |
| 3 | 剪映专业版 + jianying-editor skill（见 make_video.py 头部探测路径）；或仅 ffmpeg 直出 mov |
| 4 | 豆包浏览器（登录视频号） |

## 说明

- 阶段2 的 `generate.py --plan` 已内置：批量出图 + 按周写发布文案母版（posts/<周ID>_发布文案.md）。
- `fetch_rank.py` 用于独立验数/留证；数据 JSON 在 `01_数据拉取/data/`。
- 发布物料包里的「视频全路径」直接指向 `3_视频/直接发布版/`，网页上传时可自动取用。
- 换电脑：整个 `流水线/` 目录拷走 + 装 Python3/Chromium/剪映/豆包 即可。

## 跨平台（Mac ↔ Windows）

- 项目已做双平台适配（阶段①②③代码层已改，阶段④换浏览器执行器），详见 **[平台适配指南_Windows.md](平台适配指南_Windows.md)**：改造明细、Windows 新机部署清单、易踩坑清单。
