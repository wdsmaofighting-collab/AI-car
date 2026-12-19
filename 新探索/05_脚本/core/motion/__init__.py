# -*- coding: utf-8 -*-
"""代码动画实验模块（EDITORIAL-009）。

只做「用画面解释一个购车问题」，不接管任何既有生产形态：
- 不写排期台账、不生成发布回执、不调用发布链路；
- 渲染只依赖 Pillow + NumPy + FFmpeg，无前端框架、无浏览器。
"""
from core.motion import draw, render, scenes, theme
from core.motion.photo_composition import compose_scene_with_photo, PhotoCompositeScene

__all__ = ["theme", "draw", "scenes", "render", "compose_scene_with_photo", "PhotoCompositeScene"]
