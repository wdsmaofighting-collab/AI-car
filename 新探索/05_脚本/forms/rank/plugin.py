# -*- coding: utf-8 -*-
"""rank 形态插件：销量榜（整合老流水线）。"""
from forms.base import FormPlugin
from forms.rank import selector, copy, check as check_mod
from forms.rank import render as render_mod
from forms.rank import video as video_mod


class Plugin(FormPlugin):
    form_id = "rank"
    label = "销量榜"
    default_spec = {"duration": 8.0, "fps": 30, "cover_at": 6.0, "rows": "5~10"}

    def pick_week(self, ctx, used):
        week_idx = ctx.get("week_idx", 0)
        month = ctx.get("month", "500")
        sub_idx = ctx.get("sub_idx", 0)
        label, rows = selector.pick_rank(week_idx, month=month, sub_idx=sub_idx)
        return label, rows

    def compose_copy(self, rec, idx):
        return copy.compose_copy(rec, idx)

    def render(self, rec, idx):
        return render_mod.render_card(rec, idx)

    def compose_video(self, rec, idx, force=False, bgm=None, mode=None):
        return video_mod.compose_video(rec, idx, force=force, bgm=bgm, mode=mode)

    def check(self, rec, prof=None):
        return check_mod.check(rec, prof)
