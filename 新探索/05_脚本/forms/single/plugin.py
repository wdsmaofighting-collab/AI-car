# -*- coding: utf-8 -*-
"""single 形态插件：单车速览（非对垒对比）。"""
from forms.base import FormPlugin
from forms.single import selector, copy, check as check_mod
from forms.single import render as render_mod
from forms.single import video as video_mod
from forms.single import plan as plan_mod


class Plugin(FormPlugin):
    form_id = "single"
    label = "单车速览"
    default_spec = {"duration": 8.0, "fps": 30, "cover_at": 6.0, "fresh_days": 60}

    def pick_week(self, ctx, used):
        ok, missing = selector.candidates(used=used, today=ctx.get("today"))
        return ok, missing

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
