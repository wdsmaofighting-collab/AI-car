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

`forms/_kit/video_kit.py` 包了 short-video-kit 的 svk：成图 + 口播 → 竖屏 mp4 + 封面。

- **时长跟着配音走，不加速**。svk 默认 total=8s / max_vo=7.3s，会把 18 秒的榜单口播 atempo 压成 7 秒（听着像快进）；这里先出配音、量出真实时长，再造临时 cfg 传下去。实测 13 条落在 10.2~20.8 秒。
- **揭幕占全片 45%**（上限 9 秒），短片段不揭太快、长片段不揭完干等。
- 输出：`04_成片/<期次>/新形态/`，配音在 `audio/`，封面在 `_cover/`。
- 口播文案由 `recipes._voice` 按版式分派：rank/rank2 念前三名（长车型名只念品牌段，数值转"万"），brief 念前三条标题，epair/gpair 念两边关键指标，其余用 footer/tip 当结论。
- 插件不覆盖 `compose_video` 就自动用这套；某个形态要换动效或音色，覆盖该方法即可。

已知限制：svk 只提供 wipe 揭幕和 drop 弹入两种动效，没有推镜/逐行出现；静止段偏长时观感靠配音撑住。

## 已废弃 / 勿用

- `新探索/07_原型_新形态/` 已在 `.gitignore` 里，是隔离期备查原型。
  - `_可合入骨架/` 是早期骨架，主干已实现，**不要再合入**（重复 108 个文件）。
  - `patch_*.py` 是当时的临时补丁，已全部落到主干，**不要重跑**。
  - 唯一有价值的 `smoke_forms.py` / `regress_forms.py` / `inventory.py` 已迁到 `tools/`，原型目录那份可当备份。
- `forms/_kit/video_kit.py` 始终没建，`recipes.video()` 走 try/except 返回 `{"ok": False}`，成片链路未接通。