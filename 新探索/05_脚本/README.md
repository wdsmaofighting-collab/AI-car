# 05_脚本 · 主干说明

AI 评车的出图主干。所有形态都在这里，加上一个形态不用改注册表。

## 目录职责

| 目录 | 干什么 | 能不能删 |
|---|---|---|
| `forms/` | 12 个形态插件，一个子包一个形态 | 主干 |
| `forms/_kit/` | 共用基座：主题、画法、取数、版式分派、自检 | 主干，改之前先读 |
| `forms/__init__.py` | 注册表，`pkgutil` 自动扫子包 | 主干 |
| `forms/rotation.py` | 排期：`ROTATION` 五类 + `TOPIC_ORDER` 12 条 | 主干 |
| `fetchers/` | 数据管道：抓取、解析、台账合并、新鲜度 | 主干 |
| `tools/` | 运维脚本：全量出图、回归自检、数据盘点 | 主干 |
| `core/` `api/` | 老链路的配置与接口 | 主干（老形态在用） |
| `_归档/` | 历史脚本 | 可删 |

## 四条常用命令

```powershell
$py='D:\work\副业\ai_-car\.venv\Scripts\python.exe'
Set-Location 'D:\work\副业\ai_-car\新探索\05_脚本'

& $py 'tools\render_all.py'                  # 12 形态全出图（13 张）
& $py 'tools\render_all.py' --only=brand     # 只出品牌榜
& $py 'tools\selfcheck.py'                   # 全链路回归，问题项须为 0
& $py 'tools\inventory.py'                   # 数据存量盘点，看还能出几期
& $py 'tools\video_all.py'                   # 12 形态全出片（13 条，约 2 分钟）
& $py 'tools\video_all.py' --only=brand --force   # 只重做品牌榜
& $py 'tools\homogeneity_check.py'            # 同质化自检，退出码 0 才算过
& $py 'tools\grab_frame.py x.mp4 27 out.png'  # 精确抽第 N 帧（-ss 会落到关键帧，这个不会）

Set-Location fetchers
& $py '刷新台账.py'                          # 刷台账 + 报新鲜度
```

## 加一个新形态（4 步，不动注册表）

1. 建目录 `forms/<形态id>/`，放 `plugin.py`，内容照抄任意一个现有插件：

```python
from forms.base import FormPlugin

class Plugin(FormPlugin):
    form_id = "<形态id>"
    label = "<中文名>"
    default_spec = {"版式": "rank"}
    topic_freq = "月更"
    topic_per_year = 12
```

2. 在 `forms/_kit/picks.py` 写取数函数，返回 `rec` 字典（键见下）。
3. 在 `picks.PICKS` 里登记 `<形态id>`。
4. 跑 `tools\selfcheck.py --only=<形态id>` 验证。

注册表靠 `pkgutil.iter_modules` 扫，建好子包就自动认。

### rec 字典常用键

```
标签 标题 副标 版式 cols rows notes 名称列 asset asset_kind asset_w
meter meter_prev_v meter_v sub_size img_h val_fmt max_bar 营收列名
tip footer left right 集团 品牌们 brand head xs series 成图
```

`版式` 取值：`rank | rank2 | vs | epair | credit | gpair | gtree | bar | series | brief`

## 12 形态对照

| 形态 | 插件包 | 主数据 | 年可做期数 |
|---|---|---|---|
| A1 召回避坑榜 | `recall_rank` | `台账_召回.csv` | 24 |
| A2 能耗对比 | `energy_compare` | `energy_compare_清单.csv` | 40 |
| B1 品牌总量榜 | `brand_sales` | `台账_品牌销量.csv` | 12 |
| B2 细分格局 | `segment_rank` | `segment_rank_清单.csv` | 12 |
| B3 出口品牌榜 | `export_brand` | `台账_出口品牌.csv` | 12 |
| B4 集团对拍/拆解 | `group_compare` | 由 B1 + 集团映射表派生 | 12 |
| B5 双积分榜 | `credit_compare` | `台账_双积分_2025年度.csv` | 4 |
| B6 保值率榜 | `used_value` | `台账_保值率.csv` | 4 |
| C1 行业快讯 | `industry_brief` | `industry_brief_清单.csv` | 52 |
| D1 集团营收 | `corp_revenue` | `台账_集团营收.csv` | 4 |
| D2 月度走势 | `group_series` | `台账_月度序列.csv` | 12 |
| D3 出口国别 | `region_export` | `台账_出口国别.csv` | 12 |

合计 200 期/年。

## 两条铁律落点（改版式前必看）

1. **中段不许空**：`draw.rank_rows` 的 meter 把名称列定宽后，剩余横向空间全给占比条；`draw.rank_rows2` 先算容量再排 pill，等 N 款收口。
2. **不混口径**：一份图一个口径，规则见 `02_参数库/台账/口径基准.md`。

## 成片链路（已接通）

`forms/_kit/video_kit.py` 负责成图 + 口播 → 竖屏 mp4 + 封面；配音仍用 svk 的 SAMI，
合成这一段自己接管（ffmpeg filter 结构与 `svk.compose` 一致）。

三条硬约束：

1. **片长 ≤ 10 秒**（`HARD_MAX = 9.8`）。先出配音、量真实时长，再 `total = min(9.8, max(8.4, dur+2.6))`，
   配音念完后留 2.6 秒看完整图；只有口播顶到上限时才微加速（最多 1.35 倍）。
   口播硬顶 40 字（`voice.HOOK_MAX`），实测 8.4~9.8 秒。
2. **五种动效轮换**，按 `form_id` 分派（`MODES_BY_FORM`），同一批不重复揭幕方式：
   | 动效 | 做法 | 常用形态 |
   |---|---|---|
   | `wipe` | 上→下揭，吃满总长 72%，跟着口播念 | A1 召回、B3 出口、D3 国别 |
   | `rise` | 下→上揭 | C1 快讯、D1 营收 |
   | `flush` | 左→右擦 | B2 细分、B6 保值率 |
   | `cascade` | 标题先落 + 内容右→左 | B1 品牌榜、B4 集团 |
   | `focus` | 从 1.18 倍推镜回落 | A2 能耗、B5 积分、D2 走势 |

   原语只有"整图 copy + 背景色矩形遮罩"和"crop+resize"，不用 paste 位移（paste 在长序列里出过残帧）。
   遮罩边界只落在标题区下沿的空白带（`hs = 0.20H`）或整幅边，不切文字行。
3. **BGM 按形态分派**（`BGM_BY_FORM`，12 首轮换，同一首最多用 2 条）。
   想回到原来的固定曲《无人扶我青云志》，设环境变量 `AI_CAR_BGM_FIXED=1` 即可。

文案层在 `forms/_kit/voice.py`：一个形态注册一个钩子（`@hook("form_id")`），
开头第一句必须是这个形态独有的叙事角度——反差 / 算钱 / 提问 / 解密 / 损失感，
不再出现"第1，X。第2，Y。完整榜单见图"这种骨架。发布描述第一行也是人话钩子，
标签按形态从池子里取（`voice.TAGS`），不再固定三个 hashtag。

`tools/homogeneity_check.py` 把 13 条放在一起量相似度、开头撞车、动效/BGM 分布、标签重复，
超阈值退出码 1。改完文案或动效先跑它。

- 输出：`04_成片/<期次>/新形态/`，配音在 `audio/`，封面在 `_cover/`。
- 插件不覆盖 `compose_video` 就自动用这套；某个形态要换动效或音色，覆盖该方法即可。

## 已废弃 / 勿用

- `新探索/07_原型_新形态/` 已在 `.gitignore` 里，是隔离期备查原型。
  - `_可合入骨架/` 是早期骨架，主干已实现，**不要再合入**（重复 108 个文件）。
  - `patch_*.py` 是当时的临时补丁，已全部落到主干，**不要重跑**。
  - 唯一有价值的 `smoke_forms.py` / `regress_forms.py` / `inventory.py` 已迁到 `tools/`，原型目录那份可当备份。