# -*- coding: utf-8 -*-
"""review_rank 形态插件：中汽碰撞安全测评榜。

实现 FormPlugin 契约六模块，已在 forms/__init__.py 注册表登记并加入 ROTATION；
新增测评类榜单形态 = 新建子包实现接口 + 注册表加一行 + 轮转表加槽位，core 零改动。
"""
from forms.base import FormPlugin
from forms.review_rank import selector, copy, check as check_mod
from forms.review_rank import render as render_mod
from forms.review_rank import video as video_mod
from forms.review_rank import plan as plan_mod


class Plugin(FormPlugin):
    form_id = "review_rank"
    label = "碰撞安全榜"
    default_spec = {"duration": 8.0, "fps": 30, "cover_at": 6.0, "rows": "5~10"}

    def pick_week(self, ctx, used):
        return selector.pick_week(ctx, used)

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
