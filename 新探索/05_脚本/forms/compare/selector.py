# -*- coding: utf-8 -*-
"""对比族选题：复用编排层传入的成熟台账行池（老选题链路产物），插件不重算。"""


def pick_week(ctx, used):
    return list(ctx.get("pairs") or [])
