# -*- coding: utf-8 -*-
"""抓取层公共件：取页、去标签、台账合并、状态记账。

设计原则：
1. 每个数据源一个适配器，适配器只负责「原始 → 台账行」，不碰渲染。
2. 抓得到就自动落盘；抓不到就把原始文件丢进 inbox，由同一个适配器解析。
3. 每次跑完写 `_状态.json`，记录每个源最后成功时间、行数、失败原因。
"""
import csv
import io
import json
import os
import re
import time
from datetime import datetime

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.abspath(os.path.join(HERE, "..", "..", "02_参数库", "台账"))
INBOX = os.path.join(HERE, "inbox")
STATUS = os.path.join(HERE, "_状态.json")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

_session = None


def session():
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update({"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    return _session


def get(url, referer=None, timeout=25, retries=2, encoding=None):
    """取网页；失败重试，最终抛异常由调用方捕获。"""
    last = None
    for i in range(retries + 1):
        try:
            r = session().get(url, timeout=timeout,
                              headers={"Referer": referer} if referer else None)
            r.raise_for_status()
            if encoding:
                r.encoding = encoding
            return r.text
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.2 * (i + 1))
    raise last


def html_text(html):
    """去脚本、去样式、去标签，压成一行纯文本。"""
    s = re.sub(r"(?s)<script.*?</script>", " ", html or "")
    s = re.sub(r"(?s)<style.*?</style>", " ", s)
    s = re.sub(r"(?s)<!--.*?-->", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = (s.replace("&nbsp;", " ").replace("&amp;", "&")
         .replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"'))
    return re.sub(r"\s+", " ", s).strip()


def num(text):
    """从中文串里取第一个数字（支持小数与千分位）。"""
    m = re.search(r"[\d,]+(?:\.\d+)?", str(text or ""))
    return float(m.group().replace(",", "")) if m else None


# ---------------- 台账读写 ----------------
def ledger_path(name):
    return os.path.join(LIB, name)


def read_ledger(name):
    p = ledger_path(name)
    if not os.path.exists(p):
        return [], []
    with io.open(p, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        return list(rd.fieldnames or []), list(rd)


def upsert_ledger(name, rows, key_fields, field_order=None):
    """按主键合并：已存在则覆盖同行，新行追加。返回 (新增, 更新, 总行数)。"""
    fields, old = read_ledger(name)
    order = field_order or fields or list(rows[0].keys())
    for f in order:
        if f not in fields:
            fields.append(f)

    def k(d):
        return tuple(str(d.get(f, "")).strip() for f in key_fields)

    idx = {k(r): i for i, r in enumerate(old)}
    added = updated = 0
    for r in rows:
        kk = k(r)
        if kk in idx:
            merged = dict(old[idx[kk]])
            merged.update({m: v for m, v in r.items() if v not in (None, "")})
            if merged != old[idx[kk]]:
                old[idx[kk]] = merged
                updated += 1
        else:
            idx[kk] = len(old)
            old.append(r)
            added += 1
    os.makedirs(LIB, exist_ok=True)
    tmp = ledger_path(name) + ".tmp"
    with io.open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in old:
            w.writerow({f: r.get(f, "") for f in fields})
    os.replace(tmp, ledger_path(name))
    return added, updated, len(old)


# ---------------- 状态 ----------------
def load_status():
    if not os.path.exists(STATUS):
        return {}
    try:
        with io.open(STATUS, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def save_status(st):
    with io.open(STATUS, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2, sort_keys=True)


def mark(source_id, ok, n=0, msg="", extra=None):
    """记一笔运行结果。"""
    st = load_status()
    rec = st.get(source_id) or {"runs": 0, "ok_runs": 0}
    rec["runs"] = rec.get("runs", 0) + 1
    rec["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    if ok:
        rec["ok_runs"] = rec.get("ok_runs", 0) + 1
        rec["last_ok"] = rec["last_run"]
        rec["rows"] = n
        rec["msg"] = msg
    else:
        rec["last_error"] = msg
    if extra:
        rec.update(extra)
    st[source_id] = rec
    save_status(st)
    return rec


def inbox_files(sub):
    d = os.path.join(INBOX, sub)
    if not os.path.isdir(d):
        return []
    return [os.path.join(d, f) for f in sorted(os.listdir(d))
            if os.path.isfile(os.path.join(d, f))]


def done_with(path):
    """处理完的投递文件移到 inbox/_done/，避免重复解析。"""
    d = os.path.join(INBOX, "_done")
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, os.path.basename(path))
    if os.path.exists(dst):
        dst = dst + "." + datetime.now().strftime("%H%M%S")
    os.replace(path, dst)
    return dst