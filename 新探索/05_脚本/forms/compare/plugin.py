# -*- coding: utf-8 -*-
"""compare 形态插件：两车 / 越级 / 高端 / 三车横评。

现役实现仍在 `gen_schedule_images.py` / `make_vs_modes.py` / `make_week_videos.py`，
本插件做注册表适配层；P1 纯重构行为不变，物理代码后续渐进迁入。
"""
from forms.base import FormPlugin
import gen_schedule_images as _G
import make_week_videos as _V


class Plugin(FormPlugin):
    form_id = "compare"
    label = "对比族"
    default_spec = {"duration": 8.0, "fps": 30, "cover_at": 6.0, "modes": ["A", "C", "G", "E"]}

    def pick_week(self, ctx, used):
        """对比选题：复用编排层传入的成熟台账行/池行（ctx["pairs"]）。

        现役对比选题与文案仍由 gen_next_schedule 老链路生成，插件不重算。
        """
        return list(ctx.get("pairs") or [])

    def compose_copy(self, rec, idx):
        """对比文案沿用选题期已生成的标题/短标题/配音/描述，不覆盖。"""
        return {}

    def render(self, rec, idx):
        mode = (rec.get("对比方式") or "").strip().upper()
        if mode == "D":
            res = _G.draw_D(rec)
        elif mode == "E":
            res = _G.draw_E(rec, idx)
        else:
            res = _G.draw_pair(rec, mode, idx)
        return res[0] if isinstance(res, (tuple, list)) else res

    def compose_video(self, rec, idx, force=False, bgm=None, mode=None):
        return _V.compose_one(rec, idx, bgm=bgm, force=force, mode=mode)

    def check(self, rec, prof):
        # 对比专属自检（能耗齐全 / 两侧空值 / 胜负口径）现由 preflight 覆盖；
        # 形态专属钩子留在此处，后续从 preflight 拆入。
        return []
