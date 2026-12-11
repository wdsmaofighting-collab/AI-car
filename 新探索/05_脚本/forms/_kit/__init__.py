# -*- coding: utf-8 -*-
"""_kit —— 形态插件共用基座。

新增形态的标准姿势：
    from forms._kit import theme, draw, ledger, text, check
    rows = ledger.load("台账_xxx.csv", required=[...], numeric=[...])
    im, d = theme.new_card()
    theme.header(d, im, title, sub, tag)
    draw.rank_rows(im, d, rows, cols)
    theme.note_lines(d, [...])
    theme.save(theme.footer(im), "xxx.png")

只选版式、只传参数，不复制绘制代码。
"""
from . import check, draw, ledger, text, theme  # noqa: F401

__all__ = ["theme", "draw", "ledger", "text", "check"]