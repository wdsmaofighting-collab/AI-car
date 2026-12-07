# -*- coding: utf-8 -*-
"""compare 形态插件：两车 A/C/G、单项榜 D、三车横评 E。

绘制/成片/选题/文案/自检分别落在本包子模块；共享版式复用 make_vs_modes，
通用合成复用 make_week_videos。新增 compare 子模式只改本包 render 子模块。
"""
from forms.base import FormPlugin
from forms.compare import selector, copy, check as check_mod
from forms.compare import render as render_mod
from forms.compare import video as video_mod
from forms.compare import plan as plan_mod


class Plugin(FormPlugin):
    form_id = "compare"
    label = "对比族"
    default_spec = {"duration": 8.0, "fps": 30, "cover_at": 6.0, "modes": ["A", "C", "G", "E"]}

    def pick_week(self, ctx, used):
        """对比选题：复用编排层传入的成熟台账行/池行（ctx["pairs"]）。"""
        return selector.pick_week(ctx, used)

    def compose_copy(self, rec, idx):
        """对比文案沿用选题期已生成的标题/短标题/配音/描述，不覆盖。"""
        return copy.compose_copy(rec, idx)

    def render(self, rec, idx):
        mode = (rec.get("对比方式") or "").strip().upper()
        if mode == "D":
            res = render_mod.draw_D(rec)
        elif mode == "E":
            res = render_mod.draw_E(rec, idx)
        else:
            res = render_mod.draw_pair(rec, mode, idx)
        return res[0] if isinstance(res, (tuple, list)) else res

    def compose_video(self, rec, idx, force=False, bgm=None, mode=None):
        return video_mod.compose_video(rec, idx, force=force, bgm=bgm, mode=mode)

    def check(self, rec, prof=None):
        return check_mod.check(rec, prof)

    def fill_rows(self, rows, slots, ctx, used):
        return plan_mod.fill_rows(rows, slots, ctx, used)
