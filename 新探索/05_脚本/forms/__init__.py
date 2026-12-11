# -*- coding: utf-8 -*-
"""形态插件注册表（自动发现）。

扩展方式只有一句：在 forms/ 下新建一个子包，写 plugin.py 声明

    class Plugin(KitPlugin):
        form_id = "xxx"          # 唯一标识，同时是 picks/recipes 的分派键
        label = "中文名"
        topic_freq = "每月"       # 有这一项才算"专题形态"
        topic_per_year = 12

就会被自动注册，**不需要改这个文件**。绘制、文案、自检、侧车全部继承自 _kit。
"""
import importlib
import pkgutil

from forms.base import FormPlugin  # noqa: F401
from forms.rotation import ROTATION, TOPIC_ORDER, TOPIC_IN_ROTATION  # noqa: F401

_REGISTRY = {}
_TOPICS = {}
_LOADED = False

_SKIP = {"base", "rotation", "_kit"}


def register(plugin):
    """登记一个形态插件实例；带 topic_freq 的同时进专题表。"""
    _REGISTRY[plugin.form_id] = plugin
    freq = getattr(plugin, "topic_freq", None)
    if freq:
        _TOPICS[plugin.form_id] = (freq, int(getattr(plugin, "topic_per_year", 0) or 0))
    return plugin


def get_form(form_id):
    """按 form_id 取插件；未注册抛 KeyError。"""
    _ensure_loaded()
    if form_id not in _REGISTRY:
        raise KeyError("未注册形态：%r" % form_id)
    return _REGISTRY[form_id]


def all_forms():
    """按日更轮转顺序返回插件；开了 TOPIC_IN_ROTATION 就把专题排在其后。"""
    _ensure_loaded()
    order = list(ROTATION) + (list(TOPIC_ORDER) if TOPIC_IN_ROTATION else [])
    return [_REGISTRY[f] for f in order if f in _REGISTRY]


def topic_forms():
    """专题形态插件列表（按 TOPIC_ORDER 声明顺序）。"""
    _ensure_loaded()
    return [_REGISTRY[f] for f in TOPIC_ORDER if f in _REGISTRY]


def topics():
    """{form_id: (频率, 年可做期数)}；新增形态自动出现。"""
    _ensure_loaded()
    return {f: _TOPICS[f] for f in TOPIC_ORDER if f in _TOPICS}


def _ensure_loaded():
    global _LOADED
    if _LOADED:
        return
    _LOADED = True
    import forms as _pkg
    for m in pkgutil.iter_modules(_pkg.__path__):
        if not m.ispkg or m.name.startswith("_") or m.name in _SKIP:
            continue
        try:
            mod = importlib.import_module("forms.%s.plugin" % m.name)
            register(getattr(mod, "Plugin")())
        except Exception as e:  # noqa: BLE001
            print("[forms] %s 插件加载失败：%s" % (m.name, e))


def __getattr__(name):
    """兼容 `from forms import TOPICS` 的老写法。"""
    if name == "TOPICS":
        return topics()
    raise AttributeError(name)