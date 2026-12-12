# -*- coding: utf-8 -*-
"""rank 形态插件：销量榜（整合老流水线）。"""
from forms.base import FormPlugin
from forms.rank import selector, copy, check as check_mod
from forms.rank import render as render_mod
from forms.rank import video as video_mod
from forms.rank import plan as plan_mod


class Plugin(FormPlugin):
    form_id = "rank"
    label = "销量榜"
    default_spec = {"duration": 8.0, "fps": 30, "cover_at": 6.0, "rows": "5~10"}

    def pick_week(self, ctx, used):
        month = ctx.get("month", "202610")
        idx = ctx.get("sub_idx", 0)
        mode = ctx.get("mode", "band")
        if mode == "brand":
            label, rows, _added = selector.pick_brand(idx, month=month, count=5, used=used)
        elif mode == "level":
            # 级别维度：sub_idx 0/1/2 → SUV / 轿车 / MPV（价位×能源那 7 组上周已用满）
            label, rows = selector.pick_rank(0, month=month, sub_idx=idx, count=8)
        else:
            label, rows, _added = selector.pick_band(idx, month=month, count=5, used=used)
        return label, rows

    def compose_copy(self, rec, idx):
        return copy.compose_copy(rec, idx)

    def render(self, rec, idx):
        return render_mod.render_card(rec, idx)

    def compose_video(self, rec, idx, force=False, bgm=None, mode=None):
        return video_mod.compose_video(rec, idx, force=force, bgm=bgm, mode=mode)

    def check(self, rec, prof=None):
        return check_mod.check(rec, prof)

    def fill_rows(self, rows, slots, ctx, used):
        return plan_mod.fill_rows(rows, slots, ctx, used)
