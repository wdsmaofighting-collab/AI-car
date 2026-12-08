# -*- coding: utf-8 -*-
"""形态插件注册表与轮转顺序（铁律 68）。

排期层一天三槽按 ROTATION 轮转；新增形态在此登记即可，不改 core。
"""
from forms.base import FormPlugin  # noqa: F401

_REGISTRY = {}
_LOADED = False

# 周内形态轮转顺序（可配置）；新增形态在此登记即可，不改 core
ROTATION = ["compare", "single", "rank", "review_rank", "corp_rank"]


def register(plugin):
    """登记一个形态插件实例。"""
    _REGISTRY[plugin.form_id] = plugin


def get_form(form_id):
    """按 form_id 取插件；未注册抛 KeyError。"""
    _ensure_loaded()
    if form_id not in _REGISTRY:
        raise KeyError("未注册形态：%r" % form_id)
    return _REGISTRY[form_id]


def all_forms():
    """按轮转顺序返回已注册插件列表。"""
    _ensure_loaded()
    return [_REGISTRY[f] for f in ROTATION if f in _REGISTRY]


def _ensure_loaded():
    global _LOADED
    if _LOADED:
        return
    _LOADED = True
    # 内置插件惰性导入注册，避免包导入期循环依赖
    try:
        from forms.compare import plugin as _cp
        register(_cp.Plugin())
    except Exception as e:  # noqa: BLE001
        print("[forms] compare 插件加载失败：%s" % e)
    try:
        from forms.single import plugin as _sp
        register(_sp.Plugin())
    except Exception as e:  # noqa: BLE001
        print("[forms] single 插件加载失败：%s" % e)
    try:
        from forms.rank import plugin as _rp
        register(_rp.Plugin())
    except Exception as e:  # noqa: BLE001
        print("[forms] rank 插件加载失败：%s" % e)
    try:
        from forms.review_rank import plugin as _rrp
        register(_rrp.Plugin())
    except Exception as e:  # noqa: BLE001
        print("[forms] review_rank 插件加载失败：%s" % e)
    try:
        from forms.corp_rank import plugin as _cp
        register(_cp.Plugin())
    except Exception as e:  # noqa: BLE001
        print("[forms] corp_rank 插件加载失败：%s" % e)
