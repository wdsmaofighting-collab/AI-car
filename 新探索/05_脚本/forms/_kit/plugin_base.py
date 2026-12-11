# -*- coding: utf-8 -*-
"""_kit.plugin_base —— 一行接入的形态插件基类。

新增形态的完整成本：
    1) _kit/picks.py 加一个 pick_ 函数并登记 PICKS
    2) forms/<id>/plugin.py 写 5 行声明 form_id / label / default_spec
    3) forms/__init__.py 注册表加一段 try-import
    4) ROTATION 加槽位
绘制、文案、自检、坐标 sidecar 全部复用，不再重复实现。
"""
from forms.base import FormPlugin

DEFAULT_SPEC = {"duration": 8.0, "fps": 30, "cover_at": 6.0, "rows": "8~10"}


class KitPlugin(FormPlugin):
    default_spec = dict(DEFAULT_SPEC)

    # ---- 契约实现：全部转发到 _kit ----
    def pick_week(self, ctx, used):
        from . import picks
        return picks.pick(self.form_id, ctx, used)

    def compose_copy(self, rec, idx=0):
        from . import recipes
        return recipes.copy(self.form_id, rec, idx)

    def render(self, rec, idx=0):
        from . import recipes
        return recipes.render(self.form_id, rec, idx)

    def compose_video(self, rec, idx, force=False, bgm=None, mode=None):
        from . import recipes
        return recipes.video(self.form_id, rec, idx, force=force, bgm=bgm, mode=mode)

    def check(self, rec, prof=None):
        from . import recipes
        return recipes.check(self.form_id, rec, prof)

    def fill_rows(self, rows, slots, ctx, used):
        """默认不参与排期编排；需要时在子类覆盖。"""
        return []