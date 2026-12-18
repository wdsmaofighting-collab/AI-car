# -*- coding: utf-8 -*-
"""AI-CAR-EDITORIAL-009 实验台（Windows 入口）。

子命令
    scan     从车型配置总表扫两类选题，落 topics.json / topics.csv（全部 provisional）
    samples  渲染三支代码动画样片，写隔离台账与单条指标 json
    env      环境探针：打印/落盘本机渲染链路实际可用性

约定
- 所有产物写到 --out 指定的仓库外目录，脚本启动时先断言「不在仓库内」；
- 样片参数一律从总表精确匹配，任一字段与核验基准不符 → 该条停做并报错；
- 不 contact 任何发布链路，不写生产台账。
"""
import argparse
import csv
import json
import os
import platform
import subprocess
import sys
import time
import traceback
from decimal import Decimal

_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = os.path.dirname(_HERE)
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

from core.editorial import audit, export, loader, scan as scan_topics  # noqa: E402
from core.motion import render as R  # noqa: E402
from core.motion import scenes as S  # noqa: E402
from core.motion import theme as T  # noqa: E402

REPO_ROOT = os.path.abspath(os.path.join(_SCRIPTS, "..", ".."))
MASTER = os.path.join(_SCRIPTS, "..", "02_参数库", "车型配置总表.csv")

# 三支样片的核验基准：数值全部来自 009 前置勘察时从总表读到的原值。
# 这里只做「再确认」——对不上就停，绝不用旧台词硬配新数据。
SPECS = [
    {
        "id": "wish",
        "ledger": {"日期": "2026-12-19", "时点": "07:00", "编号": "E009-1",
                   "车A": "吉利银河星愿", "车B": "",
                   "标题": "同样七万一千八 星愿选影像还是续航",
                   "短标题": "星愿同价怎么选",
                   "配音": "同样七万一千八，要全景影像还是要多一百公里续航。",
                   "描述": "#吉利银河星愿 #纯电 #购车选择",
                   "视频文件名": "2026-12-19_0700_星愿同价选择_8s.mp4",
                   "形态": "editorial_lab"},
        "kind": "same_price_ev",
        "car": "吉利银河星愿", "year": "2026款",
        "a": {"trim": "310km 乘风版",
              "expect": {"price_wan": "7.18", "cltc_ev_km": "310"}},
        "b": {"trim": "410km 向往版",
              "expect": {"price_wan": "7.18", "cltc_ev_km": "410"}},
    },
    {
        "id": "xingrui",
        "ledger": {"日期": "2026-12-19", "时点": "11:00", "编号": "E009-2",
                   "车A": "吉利星瑞", "车B": "",
                   "标题": "星瑞混动贵六千 三万六千公里省回油钱",
                   "短标题": "星瑞混动回本",
                   "配音": "混动贵六千，每百公里省十六块六，三万六千公里回本。",
                   "描述": "#吉利星瑞 #混动 #用车成本",
                   "视频文件名": "2026-12-19_1100_星瑞混动回本_8s.mp4",
                   "形态": "editorial_lab"},
        "kind": "payback_hev",
        "car": "吉利星瑞", "year": "2026款",
        "a": {"trim": "东方曜 1.5TD 惊鸿版",
              "expect": {"price_wan": "9.87", "wltc_l_per_100km": "6.2", "energy": "汽油"}},
        "b": {"trim": "i-HEV智擎混动 凌云版",
              "expect": {"price_wan": "10.47", "wltc_l_per_100km": "3.98",
                         "energy": "油电混合"}},
        "oil_price": 7.50,
    },
    {
        "id": "h9",
        "ledger": {"日期": "2026-12-19", "时点": "19:00", "编号": "E009-3",
                   "车A": "哈弗H9", "车B": "",
                   "标题": "哈弗H9停两米四车位 每边二十一厘米",
                   "短标题": "车位实验室H9",
                   "配音": "车宽一米九七六，车位两米四，每边只剩二十一厘米。",
                   "描述": "#哈弗H9 #停车位 #SUV",
                   "视频文件名": "2026-12-19_1900_车位实验室H9_8s.mp4",
                   "形态": "editorial_lab"},
        "kind": "parking_fit",
        "car": "哈弗H9", "year": "2026款",
        "a": {"trim": "2.0T 汽油四驱探境版",
              "expect": {"price_wan": "19.99", "length_mm": "5070", "width_mm": "1976"}},
        "slot_min_m": 2.4, "slot_max_m": 2.6,
    },
]


def _ensure_out(out):
    audit.assert_outside_repo(out, REPO_ROOT)
    os.makedirs(out, exist_ok=True)
    return os.path.abspath(out)


def _find(rows, car, year, needle, trim=None):
    """按车系+年款+档位精确定位；给了 trim 就走全等，否则退子串并必须唯一。"""
    if trim:
        hits = [r for r in rows if r.car == car and r.year == year and r.trim == trim]
    else:
        hits = [r for r in rows if r.car == car and r.year == year and needle in r.trim]
    if len(hits) != 1:
        raise audit.DataDriftError("%s %s 档位『%s』匹配到 %d 条（应恰好 1 条），"
                                   "停止该样片并报告"
                                   % (car, year, trim or needle, len(hits)))
    return hits[0]


def _check(row, expect):
    bad = []
    for k, want in expect.items():
        got = getattr(row, k, None)
        if str(got) != str(want):
            bad.append("%s.%s 期望 %s 实际 %s" % (row.trim, k, want, got))
    if bad:
        raise audit.DataDriftError("；".join(bad))


# ---------------------------------------------------------------- scan
def cmd_scan(args):
    out = _ensure_out(args.out)
    rows, st = loader.load_configs(args.master)
    res = scan_topics(rows, oil_price=Decimal(str(args.oil_price)),
                      stats={"source": st.path, "source_sha256": st.sha256,
                             "load": st.to_dict(),
                             "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S")})
    jp = export.export_json(res, os.path.join(out, "topics.json"))
    cp = export.export_csv(res, os.path.join(out, "topics.csv"))
    with open(os.path.join(out, "topics_摘要.md"), "w", encoding="utf-8") as f:
        f.write(export.summary_markdown(res))
    print("总表 %s 行 → 清洗保留 %d 行（剔除 %s）" % (st.total_rows, st.kept_rows,
                                                    st.excluded))
    print("选题：同价纯电 %d 组 / 油混回本 %d 组；车系 %d（纯电 %d / 油混 %d）"
          % (res.ev_count, res.hev_count, res.series_total, res.ev_series, res.hev_series))
    print("写出：%s\n      %s" % (jp, cp))
    return 0


# ---------------------------------------------------------------- env
def _run(cmd, timeout=25):
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return r.returncode, (r.stdout or b"").decode("utf-8", "ignore").strip()
    except Exception as e:  # noqa: BLE001
        return -1, str(e)


def cmd_env(args):
    out = _ensure_out(args.out)
    rep = {"platform": platform.platform(), "python": sys.version.split()[0],
           "python_exe": sys.executable, "cwd": os.getcwd()}
    try:
        import PIL
        rep["pillow"] = PIL.__version__
    except Exception as e:  # noqa: BLE001
        rep["pillow"] = "缺失: %s" % e
    try:
        import numpy
        rep["numpy"] = numpy.__version__
    except Exception as e:  # noqa: BLE001
        rep["numpy"] = "缺失: %s" % e
    code, ver = _run([R.FFMPEG, "-version"])
    rep["ffmpeg"] = code == 0 and ver.splitlines()[0] if code == 0 else "不可用: %s" % ver[:120]
    code, ver = _run([R.FFPROBE, "-version"])
    rep["ffprobe"] = code == 0 and ver.splitlines()[0] if code == 0 else "不可用: %s" % ver[:120]
    try:
        rep.update({"fonts": {"bold": T.font_path("bold"),
                              "regular": T.font_path("regular")}})
    except Exception as e:  # noqa: BLE001
        rep["fonts"] = "不可用: %s" % e
    try:
        from core import tts
        rep["universal_tts_path"] = tts._ensure_tts_path()
        import universal_tts  # noqa: F401
        rep["universal_tts"] = "可导入"
    except Exception as e:  # noqa: BLE001
        rep["universal_tts"] = "不可用: %s" % e
    try:
        sys.path.insert(0, os.path.join(
            os.environ.get("LOCALAPPDATA", ""), "Doubao", "User Data", "Default",
            ".doubao", "agent_mode", "workspace", ".user_skills",
            "short-video-kit", "scripts"))
        import svk  # noqa: F401
        rep["svk"] = "可导入"
    except Exception as e:  # noqa: BLE001
        rep["svk"] = "不可用: %s" % e
    with open(os.path.join(out, "env_probe.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


# ---------------------------------------------------------------- voice
def _sapi_wav(text, wav_path):
    """Windows 中文 SAPI 兜底：走系统自带的 System.Speech。"""
    ps = os.environ.get("SystemRoot", r"C:\Windows") + r"\System32\WindowsPowerShell\v1.0\powershell.exe"
    if not os.path.exists(ps):
        return None
    txt = wav_path + ".txt"
    with open(txt, "w", encoding="utf-8-sig") as f:
        f.write(text)
    script = wav_path + ".ps1"
    with open(script, "w", encoding="utf-8-sig") as f:
        f.write(
            "Add-Type -AssemblyName System.Speech\r\n"
            "$t = Get-Content -LiteralPath '%s' -Raw -Encoding UTF8\r\n"
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer\r\n"
            "$zh = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'zh-*' }\r\n"
            "if ($zh) { $s.SelectVoice($zh[0].VoiceInfo.Name) }\r\n"
            "$s.Rate = 0\r\n"
            "$s.SetOutputToWaveFile('%s')\r\n"
            "$s.Speak($t)\r\n$s.Dispose()\r\n" % (txt, wav_path))
    code, out = _run([ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script], timeout=90)
    for p in (txt, script):
        try:
            os.remove(p)
        except OSError:
            pass
    if code == 0 and os.path.exists(wav_path) and os.path.getsize(wav_path) > 2000:
        return wav_path
    return None


def _make_voice(text, outdir):
    """优先项目既有 TTS，失败退 SAPI；都失败返回 (None, 原因)。"""
    os.makedirs(outdir, exist_ok=True)
    mp3 = os.path.join(outdir, "vo.mp3")
    try:
        from core import tts
        p, backend = tts.speak(text, mp3)
        if p:
            return p, backend or "tts"
    except Exception:  # noqa: BLE001
        pass
    wav = _sapi_wav(text, os.path.join(outdir, "vo.wav"))
    if wav:
        return wav, "sapi"
    return None, "unavailable"


def _rss_mb():
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / 1048576.0, 1)
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------- samples
def _build_data(spec, rows):
    car, year = spec["car"], spec["year"]
    a = _find(rows, car, year, spec["a"].get("match"), spec["a"].get("trim"))
    _check(a, spec["a"]["expect"])
    b = None
    if spec.get("b"):
        b = _find(rows, car, year, spec["b"].get("match"), spec["b"].get("trim"))
        _check(b, spec["b"]["expect"])

    if spec["kind"] == "same_price_ev":
        data = {
            "kind": "same_price_ev",
            "title": "同样七万一千八",
            "subtitle": "同一价位，选全景影像还是多一百公里续航",
            "price_wan": str(a.price_wan),
            "a": {"trim": a.trim, "cltc": a.cltc_ev_km, "image": a.driver_image},
            "b": {"trim": b.trim, "cltc": b.cltc_ev_km, "image": b.driver_image},
            "_rows": [a.provenance(), b.provenance()],
        }
        if a.price_wan != b.price_wan:
            raise audit.DataDriftError("星愿两档指导价不再相同")
        if a.cltc_ev_km == b.cltc_ev_km:
            raise audit.DataDriftError("星愿两档续航不再有差")
        return data

    if spec["kind"] == "payback_hev":
        from decimal import Decimal
        from core.editorial.topics import payback_km
        diff_yuan = (b.price_wan - a.price_wan) * Decimal("10000")
        saving = (a.wltc_l_per_100km - b.wltc_l_per_100km) * Decimal(str(spec["oil_price"]))
        km = payback_km(diff_yuan, a.wltc_l_per_100km, b.wltc_l_per_100km,
                        Decimal(str(spec["oil_price"])))
        if km is None:
            raise audit.DataDriftError("油混已无正向油费交点，停止该样片")
        return {
            "kind": "payback_hev",
            "title": "混动贵六千，多久回本",
            "subtitle": "同样星瑞，汽油和油混的油费账",
            "oil_price": spec["oil_price"],
            "diff_yuan": diff_yuan,
            "saving": saving,
            "payback_km": km,
            "price_gas": str(a.price_wan),
            "price_hev": str(b.price_wan),
            "a": {"trim": a.trim, "wltc": a.wltc_l_per_100km},
            "b": {"trim": b.trim, "wltc": b.wltc_l_per_100km},
            "_rows": [a.provenance(), b.provenance()],
        }

    if spec["kind"] == "parking_fit":
        return {
            "kind": "parking_fit",
            "title": "两米四的车位，H9 停得下吗",
            "subtitle": "等比例车身，逐厘米看余量",
            "car_width_mm": a.width_mm,
            "car_length_mm": a.length_mm,
            "slot_min_m": spec["slot_min_m"],
            "slot_max_m": spec["slot_max_m"],
            "_rows": [a.provenance()],
        }
    raise KeyError(spec["kind"])


def cmd_samples(args):
    out = _ensure_out(args.out)
    rows, st = loader.load_configs(args.master)
    results = []
    ledger_only = bool(getattr(args, "ledger_only", False))
    if ledger_only:
        # 只重写台账，不重渲染（改文案/排期时用，省 40s×3）
        prev = os.path.join(out, "samples_metrics.json")
        if os.path.exists(prev):
            with open(prev, encoding="utf-8") as f:
                results = json.load(f).get("items") or []
    for spec in ([] if ledger_only else SPECS):
        if args.only and spec["id"] not in args.only:
            continue
        rec = {"id": spec["id"], "kind": spec["kind"], "ok": False}
        try:
            data = _build_data(spec, rows)
            t0 = time.time()
            scene = S.build_scene(data)
            vname = spec["ledger"]["视频文件名"]
            vpath = os.path.join(out, vname)
            stem = vname.replace("_8s.mp4", "")
            cover = os.path.join(out, "_封面", stem + "_封面.png")
            vo, backend = (None, "skipped") if args.no_voice else _make_voice(
                spec["ledger"]["配音"], os.path.join(out, "_audio", spec["id"]))
            info = R.render_video(scene, vpath, audio=vo, cover_png=cover)
            first = R.first_frame_png(vpath, os.path.join(out, "_frames", stem + "_first.png"))
            diff = R.cover_diff(first, cover)
            rec.update({
                "ok": True, "video": vpath, "cover": cover, "vo": vo,
                "vo_backend": backend, "voice_chars": len(spec["ledger"]["配音"]),
                "elapsed_s": round(time.time() - t0, 1), "rss_mb": _rss_mb(),
                "cover_diff": round(diff, 2), "probe": info,
                "source_sha256": st.sha256, "rows": data.pop("_rows"),
            })
            print("[OK] %s → %s  时长=%ss 帧=%s 音频=%s 耗时=%.1fs 封面差=%.2f"
                  % (spec["id"], os.path.basename(vpath), info.get("duration"),
                     info.get("frames"), info.get("has_audio"), rec["elapsed_s"], diff))
        except Exception as e:  # noqa: BLE001
            rec.update({"ok": False, "error": "%s: %s" % (type(e).__name__, e),
                        "trace": traceback.format_exc(limit=3)})
            print("[STOP] %s → %s" % (spec["id"], e))
        results.append(rec)

    # 台账（实验专用，不进生产）
    sched = os.path.join(out, "排期台账_实验009.csv")
    cols = ["周次", "日期", "星期", "时点", "编号", "对比方式", "车A", "车B", "车C",
            "品牌A", "品牌B", "级别", "价差", "热度", "标题", "短标题", "配音", "描述",
            "素材A", "素材B", "成图", "视频文件名", "状态", "形态"]
    with open(sched, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for spec in SPECS:
            if args.only and spec["id"] not in args.only:
                continue
            r = dict(spec["ledger"])
            got = next((x for x in results if x["id"] == spec["id"]), None)
            r.update({"周次": "实验009", "星期": "周六", "对比方式": "LAB",
                      "车C": "", "品牌A": "", "品牌B": "", "级别": "", "价差": "",
                      "热度": "", "素材A": "", "素材B": "",
                      "成图": (spec["ledger"]["视频文件名"].replace("_8s.mp4", "") + ".png"),
                      "状态": "待审查" if got and got.get("ok") else "未完成"})
            w.writerow([r.get(c, "") for c in cols])

    with open(os.path.join(out, "samples_metrics.json"), "w", encoding="utf-8") as f:
        json.dump({"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                   "source_sha256": st.sha256, "items": results}, f,
                  ensure_ascii=False, indent=2)
    ok = sum(1 for r in results if r.get("ok"))
    print("样片完成 %d/%d；台账 %s" % (ok, len(results), sched))
    return 0 if ok == len(results) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="AI 评车 009 实验台")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s1 = sub.add_parser("scan", help="扫描选题（不写生产）")
    s1.add_argument("--master", default=MASTER)
    s1.add_argument("--out", required=True)
    s1.add_argument("--oil-price", type=float, default=7.50)
    s1.set_defaults(func=cmd_scan)

    s2 = sub.add_parser("samples", help="渲染三支实验样片")
    s2.add_argument("--master", default=MASTER)
    s2.add_argument("--out", required=True)
    s2.add_argument("--only", nargs="*", default=None)
    s2.add_argument("--no-voice", action="store_true")
    s2.add_argument("--ledger-only", action="store_true",
                    help="只按最新 SPECS 重写实验台账，不重渲染")
    s2.set_defaults(func=cmd_samples)

    s3 = sub.add_parser("env", help="环境探针")
    s3.add_argument("--out", required=True)
    s3.set_defaults(func=cmd_env)

    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
