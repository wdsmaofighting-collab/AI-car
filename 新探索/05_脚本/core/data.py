# -*- coding: utf-8 -*-
"""取数 helper 集中点：供三形态复用。

现役 compare 的实现仍在 `make_vs_modes.py`，这里做统一入口委托；
新形态（single / rank）一律从本模块取数，不再各自实现数值解析。

铁律：缺值跳过、不编数据；不上总表没有的配置列（58/60 条）。
"""
import csv
import os

from core import config as C
import make_vs_modes as _M

# ---- 数值解析（委托现役实现，禁止裸 float，铁律 4）----
num = _M.num
cell = _M._cell
power_str = _M.power_str
energy_cmp = _M.energy_cmp

_MASTER_CACHE = None
_MAT_CACHE = None


def load_master_rows():
    """总表原始行列表（DictReader），进程内缓存。"""
    global _MASTER_CACHE
    if _MASTER_CACHE is None:
        with open(C.MASTER, encoding="utf-8-sig") as f:
            _MASTER_CACHE = list(csv.DictReader(f))
    return _MASTER_CACHE


def rows_for_car(car):
    """按车名（car 列）筛总表行。"""
    car = (car or "").strip()
    return [r for r in load_master_rows() if (r.get("car") or "").strip() == car]


def load_material_rows():
    """素材库原始行列表，进程内缓存。"""
    global _MAT_CACHE
    if _MAT_CACHE is None:
        mat = os.path.join(C.BASE, "02_参数库", "车型素材库_合计.csv")
        if os.path.exists(mat):
            with open(mat, encoding="utf-8-sig") as f:
                _MAT_CACHE = list(csv.DictReader(f))
        else:
            _MAT_CACHE = []
    return _MAT_CACHE


def find_material(file_name):
    """按素材文件名（file 外键）找素材行，找不到返回 None。"""
    file_name = (file_name or "").strip()
    if not file_name:
        return None
    for r in load_material_rows():
        if (r.get("file") or "").strip() == file_name:
            return r
    return None
