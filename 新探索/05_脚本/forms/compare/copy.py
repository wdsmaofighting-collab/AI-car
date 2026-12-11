# -*- coding: utf-8 -*-
"""对比族文案：标题/短标题沿用选题期结果；口播改由 _kit.voice 生成。

对比行的配音是选题期就写死的（"同样的钱你选哪台"这种），13 条里全是同一句尾，
平台判同质化。这里只重写口播与描述：标题/短标题是选题期定的，不动。
回退：AI_CAR_LEGACY_VOICE=1 时用选题期原配音。
"""
from forms._kit import voice as V


def compose_copy(rec, idx):
    if not rec.get("车A"):
        return {}
    legacy = (rec.get("配音") or "").strip() or None
    body = V.speak("compare", rec, legacy=legacy)
    tags = [str(rec.get(k) or "").replace(" ", "") for k in ("品牌A", "品牌B", "品牌C")]
    tags = [t for t in tags if t][:3]
    return {
        "标题": rec.get("标题") or "",
        "短标题": rec.get("短标题") or "",
        "配音": body,
        "描述": V.caption(body, tags, "同价位横评 · 逐项参数看图"),
    }
