# -*- coding: utf-8 -*-
"""corp_rank 形态插件：集团/品牌车系榜（独立子包，铁律 68）。"""
from forms.base import FormPlugin
from forms.corp_rank import selector, copy, check as check_mod
from forms.corp_rank import render as render_mod
from forms.corp_rank import video as video_mod
from forms.corp_rank import plan as plan_mod


def _cut(ctx):
    cut = ctx.get("cut") or "overview"
    if ":" in cut:
        kind, arg = cut.split(":", 1)
        return kind, arg
    return cut, ""


class Plugin(FormPlugin):
    form_id = "corp_rank"
    label = "集团品牌榜"
    default_spec = {"duration": 8.0, "fps": 30, "cover_at": 6.0, "rows": "5~10"}

    def pick_week(self, ctx, used):
        mp = selector.load_map()
        grp, brand = selector.aggregate(mp)
        kind, arg = _cut(ctx)
        if kind == "branches":
            rows = selector.pick_branches(brand, grp, arg)
        elif kind == "detail":
            rows = []
        else:
            rows = selector.pick_overview(grp, count=10)
        return arg or "集团品牌榜", rows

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
