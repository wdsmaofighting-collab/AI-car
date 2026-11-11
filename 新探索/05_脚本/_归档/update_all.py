# -*- coding: utf-8 -*-
"""统一更新入口（闭环接口层）

所有环节都是本地 Python 脚本，不调用任何生成类 API，不消耗对话额度。

用法：
  python update_all.py --check                    # 体检：只看缺什么，不动任何文件
  python update_all.py --images                   # 素材图：缺失的从原图重做换牌（零请求）
  python update_all.py --newbrand "吉利"          # 新增品牌/车系：榜单->筛选->下载->换牌->合并
  python update_all.py --ids                      # 重算汽车之家 ah_id 映射
  python update_all.py --specs                    # 补抓缺失的分档参数（已有的自动跳过）
  python update_all.py --specs --only "吉利豪越L" --force   # 指定车型重抓
  python update_all.py --master                   # 重建总表 + 档位索引 + 索引文档 + 自检
  python update_all.py --rename                   # 图片名同步年款（依赖总表）
  python update_all.py --pairs                    # 重算同级别配对方案
  python update_all.py --all                      # 全链路：ids -> specs -> master -> rename -> pairs

说明：
  - 每个子命令都可单独执行，也可用 --all 串起来；任何一步失败会中断后续并返回非 0。
  - --check 只读，不写文件，可在定时任务里安全高频调用。
"""
import argparse
import csv
import datetime
import os
import subprocess
import sys
import time

BASE = r"D:\work\副业\ai_-car\新探索"
SP = os.path.join(BASE, "05_脚本")
PY = sys.executable

PARAM = os.path.join(BASE, "02_参数库")
RAW = os.path.join(PARAM, "原始")
TRIM_DIR = os.path.join(PARAM, "分档参数")
MASTER = os.path.join(PARAM, "车型配置总表.csv")
TOTAL = os.path.join(PARAM, "车型素材库_合计.csv")
MAP = os.path.join(RAW, "ah_id_map.csv")
IMGS = os.path.join(BASE, "01_素材库", "车图")
RAW_IMGS = os.path.join(BASE, "01_素材库", "车图_原图")
DOC = os.path.join(BASE, "06_文档")

report = []


def log(s):
    print(s, flush=True)
    report.append(s)


def read_csv(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def run(label, args):
    log("\n[RUN] %s" % label)
    log("  " + " ".join(os.path.basename(a) if a.endswith(".py") else a for a in args))
    t0 = time.time()
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout or "").strip().splitlines()
    for line in out[-14:]:
        log("  | " + line)
    if r.returncode != 0:
        err = (r.stderr or "").strip().splitlines()[-6:]
        for line in err:
            log("  ! " + line)
        log("  -> FAIL %.1fs" % (time.time() - t0))
        return False
    log("  -> OK %.1fs" % (time.time() - t0))
    return True


# ---------- 体检 ----------
def check():
    m = read_csv(MAP)
    total = read_csv(TOTAL)
    log("=== 体检 %s ===" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    log("映射表 ah_id_map.csv：%d 行" % len(m))
    log("素材总库 车型素材库_合计.csv：%d 行" % len(total))

    no_img, no_raw, no_spec = [], [], []
    for r in total:
        f = r.get("file") or ""
        if f and not os.path.exists(os.path.join(IMGS, f)):
            no_img.append(r.get("display_name"))
        if f and not os.path.exists(os.path.join(RAW_IMGS, f)):
            no_raw.append(r.get("display_name"))
    for r in m:
        p = os.path.join(TRIM_DIR, "ah_trims_%s.csv" % r["ah_id"])
        if not (os.path.exists(p) and os.path.getsize(p) > 5000):
            no_spec.append("%s(%s)" % (r["display_name"], r["ah_id"]))

    log("\n[图片] 成品缺失 %d 款 %s" % (len(no_img), no_img[:10]))
    log("[原图] 缺失 %d 款 %s" % (len(no_raw), no_raw[:10]))
    log("[参数] 缺分档缓存 %d 款 %s" % (len(no_spec), no_spec[:10]))

    rows_n = 0
    if os.path.exists(MASTER):
        rows_n = len(read_csv(MASTER))
    log("[总表] %d 行" % rows_n)

    stale = 0
    for r in total:
        f = r.get("file") or ""
        if f and os.path.exists(os.path.join(IMGS, f)):
            mt = os.path.getmtime(os.path.join(IMGS, f))
            if time.time() - mt > 90 * 86400:
                stale += 1
    log("[时效] 图片超过 90 天 %d 款" % stale)

    bad = len(no_img) + len(no_raw) + len(no_spec)
    log("\n结论：%s" % ("全部齐备" if bad == 0 else "有 %d 项待补" % bad))
    return bad


# ---------- 各环节 ----------
def do_images(from_raw=True):
    """成品缺失时，用 车图_原图 里的同名原图重新贴牌（零请求）"""
    total = read_csv(TOTAL)
    missing = []
    for r in total:
        f = (r.get("file") or "").strip()
        if not f or os.path.exists(os.path.join(IMGS, f)):
            continue
        missing.append((r, f))

    if not missing:
        log("  成品图无缺失，跳过")
        return True

    fixed, need_dl = 0, []
    for r, f in missing:
        src = os.path.join(RAW_IMGS, f)
        if not os.path.exists(src):
            need_dl.append(f)
            log("  ! 原图缺失，需重新下载：%s" % f)
            continue
        plate = r.get("display_name") or ""
        ok = run("补做 %s" % f, [PY, os.path.join(SP, "relabel_plate.py"),
                                "--src", src, "--out", os.path.join(IMGS, f),
                                "--plate", plate])
        fixed += 1 if ok else 0

    log("\n  补做成功 %d / 缺失 %d / 需下载 %d" % (fixed, len(missing), len(need_dl)))
    return fixed == len(missing)


def do_newbrand(brand, month):
    month = month or datetime.datetime.now().strftime("%Y%m")
    cand = os.path.join(RAW, "brand_candidates_%s_%s.json" % (brand, month))
    picked = os.path.join(RAW, "candidates_%s_%s.json" % (brand, month))

    if not run("① 拉榜单候选（%s / %s）" % (brand, month),
               [PY, os.path.join(SP, "collect_brand_candidates.py"),
                "--brand", brand, "--month", month]):
        return False
    if not os.path.exists(cand):
        log("  ! 候选文件未生成：%s" % cand)
        return False
    if not run("② 从落盘全集筛品牌（零新增请求）",
               [PY, os.path.join(SP, "filter_from_fetched.py"),
                "--from", cand, "--brands", brand, "--out", picked]):
        return False
    if not run("③ 下载 + 换牌",
               [PY, os.path.join(SP, "fetch_and_replate.py"),
                "--candidates", picked, "--delay", "1.2"]):
        return False
    if not run("④ 合并进素材总库", [PY, os.path.join(SP, "merge_materials.py")]):
        return False
    return True


def do_ids():
    if not run("ah_id 映射（读 ah_tree.json 匹配）",
               [PY, os.path.join(SP, "match_ah_id_v3.py")]):
        return False
    return run("回写 ah_id 到总库",
               [PY, os.path.join(SP, "write_back_ahid.py")])


def do_specs(only, force):
    m = read_csv(MAP)
    names = [x.strip() for x in only.split(",") if x.strip()] if only else []
    target = [r for r in m if not names or r["display_name"] in names]
    removed = 0
    for r in target:
        p = os.path.join(TRIM_DIR, "ah_trims_%s.csv" % r["ah_id"])
        if force and os.path.exists(p):
            os.remove(p)
            j = os.path.join(TRIM_DIR, "ah_trims_%s.json" % r["ah_id"])
            if os.path.exists(j):
                os.remove(j)
            removed += 1
    log("  清缓存 %d 个（--force 生效时）" % removed)
    return run("批量抓分档参数（已有缓存自动跳过）",
               [PY, os.path.join(SP, "batch_spec_trim.py")])


def do_master():
    if not run("① 合并总表", [PY, os.path.join(SP, "merge_master.py")]):
        return False
    if not run("② 生成索引文档", [PY, os.path.join(SP, "gen_master_doc.py")]):
        return False
    return run("③ 交付自检", [PY, os.path.join(SP, "verify_master.py")])


def do_rename():
    return run("图片名同步年款", [PY, os.path.join(SP, "rename_with_year.py")])


def do_pairs():
    return run("重算同级别配对", [PY, os.path.join(SP, "build_pairs.py")])


def dump_report():
    os.makedirs(DOC, exist_ok=True)
    p = os.path.join(DOC, "更新报告_%s.md" % datetime.datetime.now().strftime("%Y%m%d_%H%M"))
    with open(p, "w", encoding="utf-8") as f:
        f.write("# 素材/参数更新报告\n\n```\n")
        f.write("\n".join(report))
        f.write("\n```\n")
    print("\n报告已写入:", p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--images", action="store_true")
    ap.add_argument("--newbrand", default="")
    ap.add_argument("--month", default="")
    ap.add_argument("--ids", action="store_true")
    ap.add_argument("--specs", action="store_true")
    ap.add_argument("--master", action="store_true")
    ap.add_argument("--rename", action="store_true")
    ap.add_argument("--pairs", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--from-raw", action="store_true")
    ap.add_argument("--no-report", action="store_true")
    a = ap.parse_args()

    if a.check or not any([a.images, a.newbrand, a.ids, a.specs, a.master, a.rename, a.pairs, a.all]):
        return check()

    ok = True
    if a.all:
        ok = do_ids() and do_specs("", False) and do_master() and do_rename() and do_pairs()
    else:
        if a.ids:
            ok = do_ids() and ok
        if a.specs:
            ok = do_specs(a.only, a.force) and ok
        if a.master:
            ok = do_master() and ok
        if a.rename:
            ok = do_rename() and ok
        if a.pairs:
            ok = do_pairs() and ok
        if a.images:
            ok = do_images(a.from_raw) and ok
        if a.newbrand:
            ok = do_newbrand(a.newbrand, a.month) and ok

    if not a.no_report:
        dump_report()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
