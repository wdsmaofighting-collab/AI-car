# AI评车 · 自动化运营项目

> 懂车帝真实销量数据 → 自动生成榜单图片 → 剪映自动成片 → 微信视频号自动发布/定时发表
> **数据铁律：全部来自懂车帝接口，绝不编造。**

---

## 📘 完整手册（换电脑必读）

**《AI评车自动化运营操作手册.md》** —— 覆盖全流程：数据获取 → 榜单图 → 剪映成片 → 视频号自动发布/定时发表（含 wujie shadow DOM 等全部踩坑技巧），换电脑照做即可跑通。

---

## 快速开始（换电脑 3 步）

```bash
# 1. 安装依赖
pip install -r top_series_poc/requirements.txt
#   （如无 pip，用系统 python3 即可，引擎只用标准库 urllib + 系统 Chrome）

# 2. 生成榜单图（选一个模板）
cd top_series_poc
python3 gen_top_table.py --template T01 --month 202608   # 8月燃油SUV TOP15
python3 gen_top_table.py --template T06                  # 8-12万 SUV TOP10（自动本月）
python3 gen_top_table.py --month 202608 --count 15 --level suv --energy 0  # 手动指定

# 3. 成片（可选，需本机装剪映专业版）
cd ../auto_draft && python3 make_draft_top.py            # top榜图→剪映草稿
```

## 模板速查

| ID | 模板 | 命令 |
|---|---|---|
| T01 | 燃油SUV销量榜 | `--template T01` |
| T02 | 轿车销量榜 | `--template T02` |
| T03 | MPV销量榜 | `--template T03` |
| T04 | 新能源销量榜(纯电) | `--template T04` |
| T05 | 级别销量榜(中型SUV) | `--template T05` |
| T06 | 价格段销量榜(8-12万) | `--template T06` |
| T07 | 厂商销量榜(自主) | `--template T07` |
| T08 | 品牌销量榜 | `--template T08`（需填 brand_id） |
| T09 | 近一年累计销量榜 | `--template T09` |
| T10 | 城市销量榜 | `--template T10`（需填 city） |
| S01/H01/H02 | 懂车分/热门/降价榜 | 接口待验证后接入 |
| C01 | 双车对比 | `python3 ../auto_draft/make_draft_v3_ai.py` |

## 目录结构

```
AI评车/
├── top_series_poc/          # 榜单生成引擎
│   ├── gen_top_table.py     # 表格型生成器（支持模板+全维度参数）
│   ├── gen_top_chart.py     # 横条型生成器（近一年累计风格）
│   ├── templates.json       # 14个模板的参数配置（改这里即可改模板）
│   ├── requirements.txt     # 依赖清单
│   └── out/                 # 生成的图片
├── auto_draft/              # 剪映成片脚本
│   ├── make_draft_top.py    # top榜 → 视频草稿（10s内）
│   └── make_draft_v3_ai.py  # 双车对比 → 视频草稿
├── 懂车帝榜单维度体系与模板设计.md  # 完整维度地图+模板+运营策略
└── top系列/                 # 参考图（灵感库）
```

## 关键说明

- **数据口径**：`new_energy_type=0`=燃油，`1`=纯电，`2`=插混；不带=全部（含新能源）
- **级别参数**：suv_1~5 / jc_1~6 / mpv_1~5（见维度文档映射表）
- **月份**：`202608`=8月；`500`=近半年；`1000`=近一年；`auto`=当前月
- **数据更新**：懂车帝每月 10 号左右更新上月数据，发布前记得重跑最新月份
- **剪映草稿**：生成后打开剪映专业版即可看到草稿，导出成片

## 与豆包联动（离开电脑也能用）

1. 手机装豆包 App，登录同一账号 → 对话/项目云端同步，手机发需求；
2. 脚本全参数化，手机说「来一期 T06」→ 回电脑一条命令出图；
3. 可设定时任务（豆包 cron）每月自动跑 T01，手机看结果。
