# 功能 API 说明

> 一句话：**要重做某张图、某条视频、某段配音、某个封面，先看这份文档，照着一行调用。**
> 不需要读任何脚本源码。脚本只是这些函数的外壳。

代码入口：`05_脚本\api\`（能力本体）
命令行入口：`05_脚本\rebuild_one.py`（薄壳，只解析参数）
参数真源：`05_脚本\week_config.py`（路径、时长、帧率、封面帧、种子、音色）

---

## 一、能力清单

| 模块 | 文件 | 负责什么 | 对外函数 |
|---|---|---|---|
| 出图 | `api\image.py` | 对比图（A/C/D/E/G 五种版式） | `render` `render_by_key` `list_keys` |
| 配音 | `api\voice.py` | 文字 → 音频文件 | `speak` `voices` |
| 合成 | `api\video.py` | 图 + 配音 + BGM → 8 秒成片 | `compose` `compose_one` `compose_by_key` `duration` `bgm_tracks` `bgm_for` |
| 封面 | `api\cover.py` | 第 6 秒帧、3:4 版、片头卡、发布版 | `frame` `to_3x4` `card` `publish` `probe` |
| 编排 | `api\pipeline.py` | 按台账一条串起全套 | `rebuild` `find` |

职责边界：**改画面就去 `image`，改剪辑/文案就去 `video`，改封面就去 `cover`，不要在 `pipeline` 里改渲染。**

---

## 二、函数签名

### 出图 `api.image`

| 函数 | 入参 | 返回 | 说明 |
|---|---|---|---|
| `render(rec, mode=None, out_name=None)` | `rec` 台账行；`mode` A/C/D/E/G；`out_name` 落盘名 | 图片绝对路径 | `out_name` 默认取台账「成图」列，自动对齐 |
| `render_by_key(key, sched=None, mode=None)` | `key` 如 `2026-11-15_0700` | 图片绝对路径 | 最常用 |
| `list_keys(sched=None)` | — | key 列表 | 查可选 |

```python
from api import image
image.render_by_key("2026-11-15_0700")           # 重出这一条的图
image.render(image.load_rows()[3], mode="C")     # 用别的版式出第 4 条
```

**版式口径（铁律 60）**：A/C/G 两车对比走 V2 双栏 VS 版式（`make_vs_modes.draw_pair_v2`，墨青/暖赭双栏 + 中部 VS 圆标 + 三列参数表）；E 三车、D 榜单沿用各自旧版式。参数行取总表现有项，缺值行自动隐藏，不编数据。

### 配音 `api.voice`

| 函数 | 入参 | 返回 | 说明 |
|---|---|---|---|
| `speak(text, out, speaker=None, backend=None, allow_fallback=True)` | 文案；输出路径；音色；`"sami"`/`"edge"`/None | `(音频路径, 后端)` | 两路都失败返回 `(None, None)` |
| `voices()` | — | 音色清单 | 来自 `week_config.SPEAKERS` |

```python
from api import voice
path, used = voice.speak("十万块 两台车 你选哪个", "out.mp3", speaker="zh_male_huoli")
```

配音稿铁律：≤30 字、禁小数价格、结尾不加句号。

> 跨项目复用 TTS 的位置、后端机制、依赖与移植步骤，见《公共能力_语音合成TTS.md》。

### 合成 `api.video`

| 函数 | 入参 | 返回 | 说明 |
|---|---|---|---|
| `compose(image, out, voice, *, mode="wipe", is_e=False, bgm=None)` | 图、出片、配音、动效、是否三车、BGM | `(退出码, 错误尾巴)` | 纯合成，不做配音 |
| `compose_one(rec, index=0, bgm=None, force=False, mode=None)` | 台账行、序号、BGM、是否重建 | 结果 dict | **一条完整成片**（含配音与封面帧） |
| `compose_by_key(key, force=False, mode=None)` | key | 结果 dict | 最常用 |
| `duration(path)` | 音/视频 | 秒 | 探时长 |
| `bgm_tracks()` / `bgm_for(i, name=None)` | — / 曲目名 | 曲库 / 第 i 条用的那首 | `name` 非空时按曲目名指定；固定种子，重跑同一条得同一首 |

**BGM 按条指定（铁律 49）**：`compose_one` 会读台账行的 `BGM` 列，非空就用该曲目，空才走随机轮询。高端条（任一台入门价 ≥35 万）在台账里 `高端=是`、`BGM=无人扶我青云志`，出片时自动带上，不用手工指定。

```python
from api import video
video.compose_by_key("2026-11-16_1100")                    # 按台账 BGM 列（高端条=无人扶我青云志）
video.bgm_for(3, "无人扶我青云志")                          # 直接指定某首，返回绝对路径
video.compose_one(rec, index=3, bgm=r"D:\work\副业\配音\无人扶我青云志.mp3")   # 临时覆盖
```

`compose_one` 返回 dict：

```python
{"ok": True, "out": "...", "cover": "...", "mode": "wipe",
 "voice_dur": 6.2, "backend": "sami", "chars": 27, "size": 328000,
 "bgm": "...", "skipped": False}
# 失败形态：{"ok": False, "reason": "缺成图" | "TTS失败" | "ffmpeg", ...}
# 存在即复用：{"ok": True, "skipped": True, ...}；要强制重建传 force=True
```

```python
from api import video
r = video.compose_by_key("2026-11-15_0700", force=True)
if not r["ok"]:
    print(r["reason"])
```

### 封面 `api.cover`

| 函数 | 入参 | 返回 | 说明 |
|---|---|---|---|
| `frame(video, out, t=None)` | 成片、输出、秒 | `(ok, 错误)` | `t` 默认 `6.0`（铁律） |
| `to_3x4(src, dst, w=1080, h=1440)` | 来源、输出 | 字节数 | 视频号卡片 |
| `card(png3x4, out)` | 3:4 图、输出 | 卡片路径 | 片头卡 1080×1920 |
| `publish(video, card, out, lead=None)` | 成片、卡、输出、片头秒 | `(路径, 错误)` | `lead` 默认 `0.3` |
| `probe(path)` | 任意媒资 | 一行元信息 | 分辨率/帧数/时长 |

```python
from api import cover
cover.frame("成片.mp4", "封面.png")                     # 6.0s
cover.to_3x4("封面.png", "封面3x4.png")
cover.card("封面3x4.png", "卡片.png")
cover.publish("成片.mp4", "卡片.png", "发布版.mp4")
```

### 编排 `api.pipeline`

| 函数 | 入参 | 返回 | 说明 |
|---|---|---|---|
| `rebuild(key=None, date=None, tm=None, what=STEPS, backup=True, dry=False)` | key 或 日期+时点；步骤子集；是否备份；是否空跑 | 结果 dict | 任一步失败抛 `SystemExit` |
| `find(key=None, date=None, tm=None)` | — | 台账行 | 定位 |

```python
from api import pipeline
pipeline.rebuild("2026-11-15_0700")                          # 全套
pipeline.rebuild("2026-11-15_0700", what=("img", "cover"))   # 只改图和封面
pipeline.rebuild(date="2026-11-15", tm="07:00", dry=True)    # 空跑
```

步骤：`img → video → cover → pub → check`。`backup=True` 时旧物料先移入 `04_成片\_重做备份_<周>`。

---

## 三、常见场景照抄

| 我要做什么 | 一行命令 |
|---|---|
| 看有哪些条可选 | `python 05_脚本\rebuild_one.py --list` |
| 重做某条全套 | `python 05_脚本\rebuild_one.py --key 2026-11-15_0700` |
| 只重出图 | `python 05_脚本\rebuild_one.py --key 2026-11-15_0700 --what img` |
| 只重出成片 | `python 05_脚本\rebuild_one.py --key 2026-11-15_0700 --what video` |
| 只重做封面 | `python 05_脚本\rebuild_one.py --key 2026-11-15_0700 --what cover` |
| 只重做发布版 | `python 05_脚本\rebuild_one.py --key 2026-11-15_0700 --what pub` |
| 只校验不重做 | `python 05_脚本\rebuild_one.py --key 2026-11-15_0700 --what check` |
| 先看计划不动文件 | `python 05_脚本\rebuild_one.py --key 2026-11-15_0700 --dry` |
| 保留旧物料不备份 | 加 `--no-backup` |
| 只改一段配音稿试听 | `from api import voice; voice.speak("文案", "试.mp3")` |
| 重算可对比车型池 | `python 05_脚本\build_candidate_pool.py`（默认 `--exclude all`，扫全部 `排期台账_*.csv`；`--per-level-pairs 30`） |
| 整周出片（图已好） | `python 05_脚本\run_week.py --from 02` 一键跑成片→封面→发布版→清单→自检；先设 `CAR_PERIOD` / `CAR_WEEK` / `CAR_SCHED` 三个环境变量 |
| 只重出发布版 | `python 05_脚本\make_video_cover.py --skip-dates ""`（音频按 lead 裁齐并重编码，不会出哑片） |
| 生成发布清单 | `python 05_脚本\make_publish_sheet.py`，输出 `06_文档\发布清单_<期次>_<周>.md` + `02_参数库\发布清单_<期次>_<周>.csv` |
| 上传前跑闸门 | `python 05_脚本\preflight.py`（`--key` 单条且不覆盖全量、`--no-frame` 跳抽帧但闸门会拒用其结果、`--quiet` 只看红）；退出码 0 全绿 / 1 有红 / 2 目录或台账不存在；红项一律不发 |
| 按下周规则重排 | `python 05_脚本\gen_next_schedule.py --dry` 先看，去掉 `--dry` 才写台账 + 生成 MD |
| 排任意一周（不改代码） | `python 05_脚本\gen_next_schedule.py --start 2026-11-23 --label 下周 --imgdir 下周_2026-11-23至11-29`；`--start` 必须是周一，台账/文档按日期自动命名（`排期台账_<起>至<止>.csv`、`排期_<起>至<止>.md`），不覆盖已有「本周/下周」台账 |
| 文案句式在哪改 | `gen_next_schedule.py` 顶部 `COPY_A/COPY_E/COPY_G/COPY_C` 套池 + `TAG_GROUPS` 大词组，`compose_copy()` 按方式与周内序号轮换；改完必须 `--dry` 跑到「文案问题 0 项」再写台账（铁律 63） |
| 画面变体在哪改 | `gen_schedule_images.py` 的 `THEME_SETS`（两套浅色主题）+ `*_SPEC_ALT`（备用指标集），`make_vs_modes.py` 的 `BAR_SETS`（三组车名色条）；按台账序号轮换，单条重做由 `api.image.render` 自动定位序号；动效 wipe/drop 在 `make_week_videos.compose_one` 按序号交替（铁律 64） |
| 从台账重渲染某周 MD | `python 05_脚本\render_sched_md.py --sched 02_参数库\排期台账_2026-11-23至11-29.csv --md 06_文档\排期_2026-11-23至11-29.md --title "下周排期 2026-11-23 ~ 11-29" --imgdir 下周_2026-11-23至11-29` |
| 某条换 BGM | 台账 `BGM` 列填曲目名（不带 .mp3），空则随机 |
| 查某条该用哪首 BGM | `from api import video; video.bgm_for(3, "无人扶我青云志")` |
| 换周（不改代码） | `set CAR_WEEK=2026-11-16至11-22` + `set CAR_NEXT_WEEK=2026-11-23至11-29` |

---

## 四、参数在哪改

全部在 `05_脚本\week_config.py`，改一处全链路生效：

| 参数 | 含义 | 当前值 |
|---|---|---|
| `WEEK` / `NEXT_WEEK` | 周目录（也可用环境变量 `CAR_WEEK` / `CAR_NEXT_WEEK`） | `2026-11-13至11-15` |
| `TOTAL` / `FPS` / `NFRAME` | 成片时长 / 帧率 / 总帧数 | 8.0 / 30 / 240 |
| `COVER_AT` | 封面取帧秒数（铁律） | 6.0 |
| `CARD_LEAD` | 片头卡时长 | 0.3 |
| `SEED` | 动效与 BGM 随机种子 | 20261113 |
| `SPEAKERS` | 配音音色清单 | `["zh_male_huoli"]` |
| `MAXVO` / `LEAD` | 配音语速上限 / 起始延迟 | 7.3 / 0.25 |
| `BASE` | 项目根（由文件位置自动推导，换机器不用改） | 自动 |

---

## 五、约定与边界

1. **台账是文件名唯一真源**：函数产出名与台账「成图」「视频文件名」不一致时，一律以台账为准改名，不手工改。
2. **禁止静默跳过**：`compose_one` 存在即复用会返回 `skipped=True`，要重建必须显式 `force=True`；脚本侧有 `--force`。
3. **失败即停**：`pipeline.rebuild` 任一步失败抛 `SystemExit`，不产出半套物料。
4. **重跑一致**：动效与 BGM 由 `SEED` 决定，同一条重跑结果可复现。
5. **不要绕过这一层**：新需求先判断能否复用现有函数；不能才加函数，加完同步更新本文档（铁律 47）。
6. **旧脚本已降级为批处理壳**：`gen_schedule_images.py`（整周出图）、`make_week_videos.py`（整周出片）、`make_covers.py`（整批封面）、`make_video_cover.py`（整批发布版）仍在用，逻辑与 API 是同一份（都调 `compose_one` / 同一批底层函数）。


