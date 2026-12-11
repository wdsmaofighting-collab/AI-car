# -*- coding: utf-8 -*-
"""review_rank 文案：榜题 / 口播（点冠亚军 + 对应切面指标）/ 话题标签。

只基于清单客观成绩生成；不编分数、不夸大成五星好评。
切面：综合（综合得分率）/ 乘员（乘员保护）/ VRU（行人保护）/ 主动安全。
"""
from forms._kit import voice as V
from forms.review_rank import snapshot, selector

TITLE = "中汽碰撞安全测评榜"
# 配音超 30 字上限时缩成只点冠军的短句，避免 8 秒念不完
VOICE_MAX = 30

# 各切面口语指标名
PART_LABEL = {"综合": "综合得分率", "乘员": "乘员保护",
              "VRU": "VRU行人", "主动安全": "主动安全"}
# 各切面话题标签
MODE_TAG = {"综合": "安全测评", "乘员": "乘员保护",
            "VRU": "行人保护", "主动安全": "主动安全"}

# 综合榜口播模板（idx 轮换，避免同周扎堆同一句式）
VOICE_OVERALL = [
    "{label}，{a}{part}{rate}领跑，{b}紧随其后。",
    "安全测评前两名：{a}第一，{b}第二。",
    "看碰撞安全榜，{a}拿头名，{b}排第二。",
    "本期碰撞安全榜，{a}居首，{b}次之。",
]
# 单项榜口播模板
VOICE_PART = [
    "{label}，{a}{part}{rate}第一，{b}第二。",
    "{part}榜前两名：{a}领跑，{b}紧随其后。",
    "看{part}排行，{a}居首，{b}排第二。",
]


def _part_value(row, mode):
    if mode == "综合":
        return row.get("score_rate")
    return row.get(selector.PART_FIELD.get(mode, ""))


def _fmt(v):
    return "%.1f%%" % v if v is not None else ""


def compose_copy(rec, idx):
    """返回 标题 / 短标题 / 配音 / 描述。

    rec 需含：维度标签 label、切面 mode、榜单行 rows（前两名用于口播）。
    """
    rows = snapshot.resolve_rows(rec)
    label = rec.get("维度标签") or TITLE
    mode = rec.get("切面") or "综合"
    if mode not in selector.MODES:
        mode = "综合"
    part = PART_LABEL[mode]

    if len(rows) >= 2:
        a, b = rows[0]["series"], rows[1]["series"]
        rate = _fmt(_part_value(rows[0], mode))
        tpls = VOICE_OVERALL if mode == "综合" else VOICE_PART
        vo = [t.format(label=label, a=a, b=b, part=part, rate=rate) for t in tpls]
        legacy = vo[idx % len(vo)]
    elif rows:
        a = rows[0]["series"]
        rate = _fmt(_part_value(rows[0], mode))
        legacy = "{label}，{a}上榜，{part}{rate}。".format(
            label=label, a=a, part=part, rate=(" " + rate if rate else ""))
    else:
        legacy = "%s，本期上榜车型见画面。" % label

    # 新文案由 _kit.voice 的 review_rank 钩子生成（报得分率差，不念榜单句式）
    voice = V.speak("review_rank", rec, legacy=legacy)

    title = TITLE
    short = label.split("·")[0].replace("·", "")
    tags = ["中汽碰撞测评", MODE_TAG[mode]]
    if rows:
        tags.append(rows[0]["series"])
    tags = [t.strip().replace("·", "") for t in tags if t and t.strip()]
    desc = V.caption(voice, tags, "中汽测评口径 · %s" % part)
    return {"标题": title, "短标题": short, "配音": voice, "描述": desc}
