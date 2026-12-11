# -*- coding: utf-8 -*-
"""刷新台账总入口。

    python 刷新台账.py            跑所有能自动的源，再报新鲜度
    python 刷新台账.py --check    只查新鲜度，不抓
    python 刷新台账.py --init     建 inbox 目录结构和说明文件

跑完输出三类清单：
    [自动已更新]  适配器跑成功，行数和变化
    [待投递]      该更新了但 inbox 里没文件 —— 要人去找原始资料
    [未过期]      还没到更新期限，不用管
"""
import os
import sys
from datetime import datetime

import base as B
import registry as R

HERE = os.path.dirname(os.path.abspath(__file__))
LIBROOT = os.path.abspath(os.path.join(HERE, "..", "..", "02_参数库"))

INBOX_README = """投递说明 / {name}
================================
{how}

文件命名建议：{sub}_YYYYMM.csv（或 .pdf / .html）
处理完的文件会被自动移到 inbox/_done/。
台账落地位置：02_参数库/{where}
"""


def _init_inbox():
    made = []
    for s in R.SOURCES:
        sub = s.get("inbox")
        if not sub:
            continue
        d = os.path.join(B.INBOX, sub)
        if not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
            made.append(sub)
        rp = os.path.join(d, "_说明.txt")
        if not os.path.exists(rp):
            where = (R.LEDGER_DIR + "/" + s["ledger"]) if s["ledger"] else (R.LIST_DIR + "/" + s["list"])
            with open(rp, "w", encoding="utf-8") as f:
                f.write(INBOX_README.format(name=s["name"], how=s["how"],
                                            sub=sub, where=where))
    os.makedirs(os.path.join(B.INBOX, "_done"), exist_ok=True)
    print("inbox 目录已就绪，新建：%s" % (", ".join(made) or "无"))


def _age_days(path):
    if not path or not os.path.exists(path):
        return None
    return (datetime.now() - datetime.fromtimestamp(os.path.getmtime(path))).days


def _target_path(s):
    """这个源的数据落在哪个文件上。"""
    if s["ledger"]:
        return os.path.join(LIBROOT, R.LEDGER_DIR, s["ledger"])
    if s["list"]:
        return os.path.join(LIBROOT, R.LIST_DIR, s["list"])
    return ""


def _rows(path):
    if not path or not path.lower().endswith(".csv") or not os.path.exists(path):
        return -1
    try:
        with open(path, encoding="utf-8-sig") as f:
            return max(0, sum(1 for _ in f) - 1)
    except Exception:  # noqa: BLE001
        return -1


def _pending_inbox(s):
    sub = s.get("inbox")
    if not sub:
        return 0
    return len([f for f in B.inbox_files(sub) if not f.endswith("_说明.txt")])


def run_auto():
    done, failed = [], []
    for s in R.auto_sources():
        mod = __import__(s["adapter"])
        try:
            r = mod.run()
            (done if r.get("ok") else failed).append((s, r))
        except Exception as e:  # noqa: BLE001
            B.mark(s["id"], False, 0, "%s: %s" % (type(e).__name__, e))
            failed.append((s, {"ok": False, "msg": "%s: %s" % (type(e).__name__, e)}))
    return done, failed


def freshness():
    """[{源, 形态, 模式, 文件, 行数, 距今天数, 阈值, 状态}]"""
    out = []
    for s in R.SOURCES:
        p = _target_path(s)
        age = _age_days(p)
        limit = s["every_days"]
        if age is None:
            state = "缺文件"
        elif age > limit:
            state = "过期"
        elif age > limit * 0.8:
            state = "将过期"
        else:
            state = "正常"
        out.append({
            "id": s["id"], "form": s["form"], "form_name": s["form_name"],
            "name": s["name"], "mode": s["mode"], "file": os.path.basename(p) if p else "（无台账）",
            "rows": _rows(p), "age": age, "limit": limit, "state": state,
            "inbox": _pending_inbox(s),
        })
    return out


def report(rows):
    lines = []
    w = lines.append
    w("| 形态 | 数据源 | 模式 | 落地文件 | 行数 | 距今 | 阈值 | 状态 | inbox |")
    w("|---|---|---|---|---|---|---|---|---|")
    mode_cn = {"auto": "自动", "inbox": "投递", "static": "静态", "derive": "派生"}
    for r in rows:
        w("| %s %s | %s | %s | %s | %s | %s | %sd | %s | %s |" % (
            r["form"], r["form_name"], r["name"], mode_cn.get(r["mode"], r["mode"]),
            r["file"], "—" if r["rows"] < 0 else r["rows"],
            "—" if r["age"] is None else r["age"], r["limit"],
            r["state"], r["inbox"] or ""))
    return "\n".join(lines)


def main(argv):
    if "--init" in argv:
        _init_inbox()
        return 0

    lines = []
    w = lines.append
    w("# 台账新鲜度 %s\n" % datetime.now().strftime("%Y-%m-%d %H:%M"))

    if "--check" not in argv:
        done, failed = run_auto()
        w("## 一、自动抓取\n")
        if done:
            for s, r in done:
                w("- ✅ %s %s：%s" % (s["form"], s["name"], r.get("msg", "")))
        if failed:
            for s, r in failed:
                w("- ⚠️ %s %s：%s" % (s["form"], s["name"], r.get("msg", "")))
        if not done and not failed:
            w("- （无自动源）")
        w("")

    rows = freshness()
    w("## 二、全部数据源\n")
    w(report(rows))
    w("")

    todo = [r for r in rows if r["state"] in ("过期", "缺文件", "将过期") and r["mode"] in ("inbox",)]
    w("## 三、需要人工投递（%d 项）\n" % len(todo))
    if todo:
        for r in todo:
            s = R.BY_ID[r["id"]]
            w("- **%s %s**（%s）→ 丢进 `fetchers/inbox/%s/`；%s" % (
                r["form"], r["form_name"], r["state"], s["inbox"], s["how"]))
    else:
        w("- 无，全部在有效期内。")

    txt = "\n".join(lines)
    print(txt)
    outp = os.path.join(HERE, "_新鲜度.md")
    with open(outp, "w", encoding="utf-8") as f:
        f.write(txt + "\n")
    print("\n已写 %s" % outp)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))