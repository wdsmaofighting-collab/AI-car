# -*- coding: utf-8 -*-
"""形态数据盘点：17 个形态 × 需要哪些本地文件 → 是否在、多少行、多久没更新。

    python tools/form_inventory.py            # 盘点 + 写 _盘点.md
    python tools/form_inventory.py --json     # 只输出 json
    python tools/form_inventory.py --check    # 只校验清单与代码是否对得上

退出码：0 全绿 / 1 有文件缺失 / 2 只有过期（不阻塞出图）
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)

from forms._kit import catalog  # noqa: E402


def _rows(path):
    try:
        with open(path, "rb") as f:
            raw = f.read()
        return raw.count(b"\n") + (0 if raw.endswith(b"\n") else 1)
    except OSError:
        return 0


def _age_days(path):
    try:
        return (time.time() - os.path.getmtime(path)) / 86400.0
    except OSError:
        return None


def inventory():
    """[{id,label,slot,mode,every_days,files:[{path,role,ok,rows,age,stale}],online}]"""
    out = []
    for f in catalog.FORMS:
        files = []
        for d in f.get("data") or []:
            p = d["path"]
            ok = os.path.exists(p)
            age = _age_days(p) if ok else None
            every = f.get("every_days") or 0
            stale = bool(ok and every and age is not None and age > every)
            files.append({
                "role": d.get("role", ""),
                "name": os.path.basename(p),
                "path": os.path.relpath(p, catalog.BASE),
                "ok": ok, "rows": _rows(p) if ok else 0,
                "age": round(age, 1) if age is not None else None,
                "stale": stale,
            })
        out.append({
            "id": f["id"], "label": f["label"], "tier": f.get("tier", ""),
            "slot": f["slot"], "mode": f.get("mode", ""),
            "every_days": f.get("every_days") or 0,
            "files": files,
            "online": f.get("online"),
            "note": f.get("note", ""),
        })
    return out


def consistency():
    """清单与代码是否对得上：表单 id 集合 / voice hook / 动效池 / BGM 池。"""
    import forms
    from forms import rotation
    from forms._kit import voice, video_kit

    probs = []
    topics = {f.form_id for f in forms.topic_forms()}
    daily = set(rotation.ROTATION)
    cat_topic = set(catalog.topic_ids())
    cat_daily = set(catalog.daily_ids())
    if topics != cat_topic:
        probs.append("专题 id 不一致：代码多 %s / 清单多 %s"
                     % (sorted(topics - cat_topic), sorted(cat_topic - topics)))
    if daily != cat_daily:
        probs.append("日更 id 不一致：代码多 %s / 清单多 %s"
                     % (sorted(daily - cat_daily), sorted(cat_daily - daily)))
    for f in catalog.FORMS:
        if f.get("hook") and f["hook"] not in voice.HOOKS:
            probs.append("%s 的 hook=%r 在 voice.HOOKS 里没有" % (f["id"], f["hook"]))
        if f["id"] not in voice.TAGS:
            probs.append("%s 在 voice.TAGS 里没有" % f["id"])
        for m in f.get("modes") or ():
            if m not in video_kit.MODES:
                probs.append("%s 的动效 %r 不在 video_kit.MODES" % (f["id"], m))
        # catalog 是真源：video_kit 的派生结果必须和它逐条一致，否则一改就悄悄换了动效
        got = video_kit.MODES_BY_FORM.get(f["id"])
        want = f["modes"][0] if len(f.get("modes") or ()) == 1 else tuple(f.get("modes") or ())
        if got != want:
            probs.append("%s 动效漂移：catalog=%r / video_kit=%r" % (f["id"], want, got))
        gotb = video_kit.BGM_BY_FORM.get(f["id"])
        wantb = f["bgm"][0] if len(f.get("bgm") or ()) == 1 else tuple(f.get("bgm") or ())
        if gotb != wantb:
            probs.append("%s BGM 漂移：catalog=%r / video_kit=%r" % (f["id"], wantb, gotb))
    return probs


def main(argv):
    as_json = "--json" in argv
    only_check = "--check" in argv

    probs = consistency()

    if only_check:
        if probs:
            print("清单与代码不一致：")
            for p in probs:
                print("  ! " + p)
            return 1
        print("清单与 17 个形态一一对应：专题 %d / 日更 %d"
              % (len(catalog.topic_ids()), len(catalog.daily_ids())))
        return 0

    rows = inventory()
    if as_json:
        print(json.dumps({"forms": rows, "problems": probs}, ensure_ascii=False, indent=2))
        return 0

    miss = sum(1 for r in rows for x in r["files"] if not x["ok"])
    stale = sum(1 for r in rows for x in r["files"] if x["stale"])

    lines = []
    lines.append("# 17 形态 · 数据清单盘点\n")
    lines.append("生成时间：%s　｜　文件缺失 %d / 过期 %d / 清单与代码差异 %d\n"
                 % (time.strftime("%Y-%m-%d %H:%M"), miss, stale, len(probs)))
    lines.append("\n## 一、逐形态\n")
    lines.append("| 形态 | 组 | 频次 | 落地方式 | 本地文件 | 行数 | 更新于 | 状态 |")
    lines.append("|---|---|---|---|---|---:|---|---|")
    for r in rows:
        if not r["files"]:
            o = r.get("online") or {}
            lines.append("| %s | %s | %s | %s | 直连 %s | — | — | 在线 |"
                         % (("%s %s" % (r["tier"], r["label"])).strip(), "专题" if r["slot"] == "topic" else "日更",
                            r["tier"], r["mode"], o.get("name", "")))
            continue
        for i, x in enumerate(r["files"]):
            st = "缺失" if not x["ok"] else ("过期" if x["stale"] else "OK")
            age = "—" if x["age"] is None else ("%.0f 天前" % x["age"])
            if i == 0:
                slot = "专题" if r["slot"] == "topic" else "日更"
                grp = ("%s %s" % (r["tier"], slot)) if r["tier"] else slot
            else:
                grp = ""
            lines.append("| %s | %s | %s | %s | `%s` | %d | %s | %s |"
                         % (r["label"] if i == 0 else "",
                            grp,
                            ("%s天" % r["every_days"]) if i == 0 and r["every_days"] else "",
                            r["mode"] if i == 0 else "",
                            os.path.basename(x["path"]), x["rows"], age, st))
    if probs:
        lines.append("\n## 二、清单与代码的差异\n")
        for p in probs:
            lines.append("- " + p)
    lines.append("\n## 三、不在本地、只能现场取的\n")
    for r in rows:
        o = r.get("online")
        if o:
            lines.append("**%s %s**：%s  \n`%s`  \n%s\n"
                         % (r["tier"], r["label"], o.get("name"), o.get("url"), o.get("how")))

    text = "\n".join(lines)
    out = os.path.join(catalog.LIST, "_盘点.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    print(text[:2000])
    print("\n写入 %s" % out)
    print("缺失 %d / 过期 %d / 差异 %d" % (miss, stale, len(probs)))
    if miss:
        return 1
    return 2 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
