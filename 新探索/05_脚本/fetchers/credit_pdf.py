# -*- coding: utf-8 -*-
"""B5 双积分数据管道。

工信部每年发一次 PDF 核算结果，表头两行、合并单元格。
用法：把 PDF 丢进 inbox/credit/，跑一次即入库（解析完自动移到 inbox/_done/）。
"""
import os
import re

import base as B

SUB = "credit"
LEDGER = "台账_双积分_2025年度.csv"
FIELDS = ["序号", "企业名称", "企业类型", "产量", "新能源产量", "整备质量",
          "油耗实际值", "油耗达标值", "达标率", "油耗积分", "新能源积分",
          "可交易积分", "CO2"]

# 表头关键字 → 台账字段（按列顺位对齐后取值）
HEAD_MAP = {
    "企业名称": "企业名称", "企业": "企业名称", "序号": "序号",
    "企业类型": "企业类型",
    "乘用车产量": "产量", "产量": "产量",
    "新能源乘用车产量": "新能源产量", "新能源产量": "新能源产量",
    "整备质量": "整备质量",
    "油耗实际值": "油耗实际值", "实际值": "油耗实际值",
    "油耗达标值": "油耗达标值", "达标值": "油耗达标值",
    "达标率": "达标率",
    "油耗积分": "油耗积分", "燃料消耗量积分": "油耗积分",
    "新能源积分": "新能源积分", "新能源汽车积分": "新能源积分",
    "可交易积分": "可交易积分",
    "二氧化碳": "CO2", "CO2": "CO2", "二氧化碳排放": "CO2",
}


def _to_num(s):
    if s is None:
        return ""
    t = str(s).replace(",", "").replace("，", "").strip()
    if not t or t in ("-", "—", "/"):
        return ""
    m = re.search(r"-?\d+(?:\.\d+)?", t)
    return float(m.group()) if m else ""


def _map_header(cells):
    """两行表头合并成一列名，返回 [(列号, 台账字段)]。"""
    out = []
    clean = [re.sub(r"\s+", "", str(c or "")) for c in cells]
    for i, c in enumerate(clean):
        if not c:
            continue
        for k, v in HEAD_MAP.items():
            if k in c:
                out.append((i, v))
                break
    # 同名字段只保留第一个
    seen, res = set(), []
    for i, v in out:
        if v not in seen:
            seen.add(v)
            res.append((i, v))
    return res


def parse_pdf(path):
    import pdfplumber

    rows = []
    with pdfplumber.open(path) as pdf:
        hdr = None
        for page in pdf.pages:
            for table in (page.extract_tables() or []):
                for cells in table:
                    if not cells or not any(cells):
                        continue
                    joined = "".join(str(c or "") for c in cells)
                    if hdr is None and ("企业名称" in joined or "序号" in joined):
                        hdr = _map_header(cells)
                        continue
                    if hdr is None:
                        continue
                    rec = {}
                    for i, field in hdr:
                        if i < len(cells):
                            v = cells[i]
                            rec[field] = (_to_num(v) if field not in ("企业名称", "企业类型") else
                                          re.sub(r"\s+", "", str(v or "")))
                    if rec.get("企业名称"):
                        rows.append(rec)
    return rows


def run():
    files = [f for f in B.inbox_files(SUB) if f.lower().endswith(".pdf")]
    if not files:
        B.mark("credit_pdf", False, 0, "inbox/credit/ 无 PDF")
        return {"ok": False, "msg": "把双积分 PDF 放进 inbox/credit/", "added": 0}

    all_rows, err = [], []
    for f in files:
        try:
            rs = parse_pdf(f)
            if rs:
                all_rows += rs
                B.done_with(f)
            else:
                err.append(os.path.basename(f))
        except Exception as e:  # noqa: BLE001
            err.append("%s(%s)" % (os.path.basename(f), type(e).__name__))

    if not all_rows:
        B.mark("credit_pdf", False, 0, "解析 0 行：%s" % (err[:1] or [""])[0])
        return {"ok": False, "msg": "解析失败 %s" % err[:1], "added": 0}

    added, updated, total = B.upsert_ledger(LEDGER, all_rows, ["企业名称"], FIELDS)
    msg = "解析 %d 家，新增 %d 更新 %d，台账共 %d" % (len(all_rows), added, updated, total)
    B.mark("credit_pdf", True, total, msg)
    return {"ok": True, "msg": msg, "added": added, "total": total}


if __name__ == "__main__":
    print(run())