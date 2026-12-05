# -*- coding: utf-8 -*-
"""发布封装：后台填表 / 定时 / 原创勾选。与形态无关。

现役发布库为 `publish_lib.py`，这里薄封装对外暴露。
"""
import publish_lib as _PL


def do_one(rec):
    """发布台账一条。返回发布库原始结果。"""
    return _PL.do_one(rec)
