# -*- coding: utf-8 -*-
"""AI-CAR-EDITORIAL-009 / 009-R1 / 009-R2 实验台（Windows 入口）。

子命令
    scan     从车型配置总表扫两类选题，落 topics.json / topics.csv（全部 provisional）
    samples  渲染三支代码动画样片，写隔离台账、单条指标、九宫格与离线评审页
    review   从已有成片重建九宫格 / 评审页（不重渲染），并核对同批 preflight
    bench    libx264 preset 对照（medium vs veryfast，同 CRF、同分辨率、同画面）
    env      环境探针：打印/落盘本机渲染链路实际可用性

009-R2 的安全约定
- 默认运行根是 `D:\\work\\wt_out\\009r2\\<时间戳>`，每次新建；已存在且非空的目录直接拒绝；
- 不使用 `ffmpeg -y`：成片、封面、首帧、九宫格、评审页、指标 JSON 全部「存在即失败」；
- 样片参数一律从总表**精确档位**匹配（不做子串、不吃「特别版」），任一字段漂移即停；
- `--ledger-only --from-run <旧目录> --out <新目录>`：只有「源数据 + 分镜 + 视频 + 配音文本
  + 渲染版本」全部对得上才复用指标，任一项被改动都拒绝；源目录一个字节都不写。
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
from core.motion import review as RV  # noqa: E402
from core.motion import scenes as S  # noqa: E402
from core.motion import theme as T  # noqa: E402

REPO_ROOT = os.path.abspath(os.path.join(_SCRIPTS, "..", ".."))
MASTER = os.path.join(_SCRIPTS, "..", "02_参数库", "车型配置总表.csv")
RUN_ROOT_DEFAULT = r"D:\work\wt_out\009r2"
MAIN_WORKSPACE = r"D:\work\副业\ai_-car"
PRODUCTION_DIRS = (
    os.path.join(REPO_ROOT, "新探索", "03_对比方案"),
    os.path.join(REPO_ROOT, "新探索", "04_成片"),
    os.path.join(MAIN_WORKSPACE, "新探索", "03_对比方案"),
    os.path.join(MAIN_WORKSPACE, "新探索", "04_成片"),
)

# 渲染/文案版本：任何会改变成片像素或口播的改动都要改这个号，
# `--ledger-only` 复用时版本不一致直接拒绝。
RENDER_VERSION = "009r2"
# AAC 编码器会给语音尾部补 1 帧静音（1024/44100 ≈ 23ms），容忍 60ms；
# 超过就算「有效语音超出成片」，必须停，不能拿 0.3s 的宽容度把 9.8s 放过去。
VOICE_TAIL_TOLERANCE = 0.06

SPECS = [
    {
        "id": "wish",
        "name": "星愿同价选择",
        "ledger": {"日期": "2026-12-19", "时点": "07:00", "编号": "E009R2-1",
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
              "expect": {"price_wan": "7.18", "cltc_ev_km": "310",
                         "energy": "纯电动", "driver_image": "360度全景影像"}},
        "b": {"trim": "410km 向往版",
              "expect": {"price_wan": "7.18", "cltc_ev_km": "410",
                         "energy": "纯电动", "driver_image": "倒车影像"}},
    },
    {
        "id": "xingrui",
        "name": "星瑞混动回本",
        "ledger": {"日期": "2026-12-19", "时点": "11:00", "编号": "E009R2-2",
                   "车A": "吉利星瑞", "车B": "",
                   "标题": "星瑞混动贵六千 三万六千公里省回油钱",
                   "短标题": "星瑞混动回本",
                   "配音": "混动贵六千，油价按七块五一升，只算油钱，约三万六千公里抵回差价。",
                   "描述": "#吉利星瑞 #混动 #用车成本",
                   "视频文件名": "2026-12-19_1100_星瑞混动回本_8s.mp4",
                   "形态": "editorial_lab"},
        "kind": "payback_hev",
        "car": "吉利星瑞", "year": "2026款",
        "a": {"trim": "东方曜 1.5TD 惊鸿版",
              "expect": {"price_wan": "9.87", "wltc_l_per_100km": "6.2",
                         "energy": "汽油", "fuel_grade": "92号"}},
        "b": {"trim": "i-HEV智擎混动 凌云版",
              "expect": {"price_wan": "10.47", "wltc_l_per_100km": "3.98",
                         "energy": "油电混合", "fuel_grade": "92号"}},
        "oil_price": 7.50,
    },
    {
        "id": "h9",
        "name": "车位实验室H9",
        "ledger": {"日期": "2026-12-19", "时点": "19:00", "编号": "E009R2-3",
                   "车A": "哈弗H9", "车B": "",
                   "标题": "哈弗H9停两米四车位 居中每边约21厘米",
                   "短标题": "车位实验室H9",
                   "配音": "车宽一米九七六，车位两米四，居中停每边约二十一厘米。",
                   "描述": "#哈弗H9 #停车位 #SUV",
                   "视频文件名": "2026-12-19_1900_车位实验室H9_8s.mp4",
                   "形态": "editorial_lab"},
        "kind": "parking_fit",
        "car": "哈弗H9", "year": "2026款",
        "a": {"trim": "2.0T 汽油四驱探境版",
              "expect": {"price_wan": "19.99", "length_mm": "5070",
                         "width_mm": "1976", "energy": "汽油"}},
        "slot_min_m": 2.4, "slot_max_m": 2.6,
    },
]


def slot_key(spec):
    """排期键 `YYYY-MM-DD_HHMM`，与 preflight 报告 items 的键同一口径。"""
    return "%s_%s" % (spec["ledger"]["日期"], spec["ledger"]["时点"].replace(":", ""))


# ---------------------------------------------------------------- run dir
def new_run_dir(base=None, explicit=None):
    """建一个全新的仓库外运行目录；已存在且非空直接拒绝。"""
    if explicit:
        audit.assert_safe_run_dir(explicit, REPO_ROOT, PRODUCTION_DIRS)
        audit.assert_fresh_dir(explicit)
        os.makedirs(explicit, exist_ok=True)
        return os.path.abspath(explicit)
    root = base or RUN_ROOT_DEFAULT
    audit.assert_safe_run_dir(root, REPO_ROOT, PRODUCTION_DIRS)
    os.makedirs(root, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    out = os.path.join(root, stamp)
    n = 1
    while os.path.exists(out):
        n += 1
        out = os.path.join(root, "%s_%d" % (stamp, n))
    os.makedirs(out)
    return os.path.abspath(out)


def _find(rows, car, year, trim):
    """按车系+年款+档位**全等**定位；不做子串匹配，避免「普通版」吃掉「特别版」。"""
    if not trim:
        raise audit.DataDriftError("%s %s：档位为空，拒绝匹配" % (car, year))
    hits = [r for r in rows if r.car == car and r.year == year and r.trim == trim]
    if len(hits) != 1:
        raise audit.DataDriftError("%s %s 档位『%s』精确匹配到 %d 条（应恰好 1 条），"
                                   "停止该样片并报告" % (car, year, trim, len(hits)))
    return hits[0]


def _check(row, expect):
    bad = []
    for k, want in expect.items():
        got = getattr(row, k, None)
        if str(got) != str(want):
            bad.append("%s.%s 期望 %s 实际 %s" % (row.trim, k, want, got))
    if bad:
        raise audit.DataDriftError("；".join(bad))


def _display_image(raw):
    """对外只写「全景影像」，不显示度数（总表/易车 360°、官网 540° 口径有争议）。"""
    s = (raw or "").strip()
    if not s or s == "-":
        return "影像配置未标注"
    if "全景" in s:
        return "全景影像"
    return s


# ---------------------------------------------------------------- scan
def cmd_scan(args):
    out = args.out or os.path.join(new_run_dir(args.run_root), "scan")
    audit.assert_safe_run_dir(out, REPO_ROOT, PRODUCTION_DIRS)
    audit.assert_fresh_dir(out)
    os.makedirs(out, exist_ok=True)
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
    print("禁用清单来源：%s（%d 款）" % (loader.BANNED_SOURCE, len(loader.BANNED_MODELS)))
    print("重复档位 %d 条（整组隔离）" % st.duplicates)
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
    out = args.out or new_run_dir(args.run_root)
    audit.assert_safe_run_dir(out, REPO_ROOT, PRODUCTION_DIRS)
    audit.assert_fresh_dir(out)
    os.makedirs(out, exist_ok=True)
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
    try:
        import psutil
        rep["psutil"] = psutil.__version__
    except Exception as e:  # noqa: BLE001
        rep["psutil"] = "缺失: %s" % e
    code, ver = _run([R.FFMPEG, "-version"])
    rep["ffmpeg"] = ver.splitlines()[0] if code == 0 else "不可用: %s" % ver[:120]
    code, ver = _run([R.FFPROBE, "-version"])
    rep["ffprobe"] = ver.splitlines()[0] if code == 0 else "不可用: %s" % ver[:120]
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
    """Windows 中文 SAPI 兜底：走系统自带的 System.Speech（离线、无需联网）。

    不传 `-ExecutionPolicy Bypass`：临时 .ps1 是本机文件，默认策略即可执行；
    为了跑个 TTS 去放宽整台机器的策略没有道理。
    """
    ps = os.environ.get("SystemRoot", r"C:\Windows") + \
        r"\System32\WindowsPowerShell\v1.0\powershell.exe"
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
            "$zh = $s.GetInstalledVoices() | Where-Object "
            "{ $_.VoiceInfo.Culture.Name -like 'zh-*' }\r\n"
            "if ($zh) { $s.SelectVoice($zh[0].VoiceInfo.Name) }\r\n"
            "$s.Rate = 0\r\n"
            "$s.SetOutputToWaveFile('%s')\r\n"
            "$s.Speak($t)\r\n$s.Dispose()\r\n" % (txt, wav_path))
    code, out = _run([ps, "-NoProfile", "-File", script], timeout=90)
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
        if p and os.path.exists(p) and os.path.getsize(p) > 2000:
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


# ---------------------------------------------------------------- data
def _build_data(spec, rows, stats):
    car, year = spec["car"], spec["year"]
    for side in ("a", "b"):
        if spec.get(side):
            loader.assert_unique(stats, car, year, spec[side]["trim"])
    a = _find(rows, car, year, trim=spec["a"]["trim"])
    _check(a, spec["a"]["expect"])
    b = None
    if spec.get("b"):
        b = _find(rows, car, year, trim=spec["b"]["trim"])
        _check(b, spec["b"]["expect"])

    if spec["kind"] == "same_price_ev":
        from core.editorial.prices import price_yuan
        if price_yuan(a.price_wan) != price_yuan(b.price_wan):
            raise audit.DataDriftError("星愿两档指导价不再相同（%s vs %s 万）"
                                       % (a.price_wan, b.price_wan))
        if a.cltc_ev_km == b.cltc_ev_km:
            raise audit.DataDriftError("星愿两档续航不再有差")
        if Decimal(abs(a.cltc_ev_km - b.cltc_ev_km)) < Decimal("50"):
            raise audit.DataDriftError("星愿两档续航差 < 50km，选题前提消失")
        if a.driver_image == b.driver_image:
            raise audit.DataDriftError("两档影像配置变得相同，『影像换续航』不成立")
        if "全景" not in a.driver_image and "全景" not in b.driver_image:
            raise audit.DataDriftError("两档影像都不含全景影像，脚本结论失效")
        return {
            "kind": "same_price_ev",
            "title": "同样七万一千八",
            "subtitle": "同一价位，选全景影像还是多一百公里续航",
            "price_wan": str(a.price_wan),
            "a": {"trim": a.trim, "cltc": a.cltc_ev_km,
                  "image": _display_image(a.driver_image), "image_raw": a.driver_image},
            "b": {"trim": b.trim, "cltc": b.cltc_ev_km,
                  "image": _display_image(b.driver_image), "image_raw": b.driver_image},
            "_rows": [a.provenance(), b.provenance()],
        }

    if spec["kind"] == "payback_hev":
        from core.editorial.topics import payback_km
        if not (loader.fuel_grade_ok(a.fuel_grade) and loader.fuel_grade_ok(b.fuel_grade)):
            raise audit.DataDriftError("燃油标号是占位符（%r vs %r），油费不可比"
                                       % (a.fuel_grade, b.fuel_grade))
        if a.fuel_grade != b.fuel_grade:
            raise audit.DataDriftError("两档燃油标号不一致（%s vs %s），油费不可比"
                                       % (a.fuel_grade, b.fuel_grade))
        diff_yuan = (b.price_wan - a.price_wan) * Decimal("10000")
        if diff_yuan <= 0:
            raise audit.DataDriftError("混动不再比汽油贵，脚本前提消失")
        saving = (a.wltc_l_per_100km - b.wltc_l_per_100km) * Decimal(str(spec["oil_price"]))
        km = payback_km(diff_yuan, a.wltc_l_per_100km, b.wltc_l_per_100km,
                        Decimal(str(spec["oil_price"])))
        if km is None:
            raise audit.DataDriftError("油混已无正向油费交点，停止该样片")
        return {
            "kind": "payback_hev",
            "title": "混动贵六千，多久回本",
            "subtitle": "同样星瑞，汽油和油混的用车成本账",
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
        if float(a.length_mm) <= float(a.width_mm):
            raise audit.DataDriftError("车长不大于车宽，尺寸列疑似错位")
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


STORYBOARD = {
    "wish": [
        {"时间": "0.0~6.0s", "画面": "同价牌 + 两档配置卡（310km 全景影像 / 410km 倒车影像）",
         "口播/结论": "同样七万一千八，要全景影像还是要多一百公里续航"},
    ],
    "xingrui": [
        {"时间": "0.0~6.0s", "画面": "两条累计用车成本曲线，交点标记回本里程",
         "口播/结论": "混动贵六千，油价按七块五一升，只算油钱，约三万六千公里抵回差价"},
    ],
    "h9": [
        {"时间": "0.0~1.2s", "画面": "2.4 米车位，居中每侧 21.2 厘米", "口播/结论": "车位两米四，居中每边约 21.2 厘米"},
        {"时间": "1.2~2.8s", "画面": "车位边界 2.4→2.6 米，车身尺寸不变", "口播/结论": "车位变宽，车没变"},
        {"时间": "2.8~4.6s", "画面": "2.6 米车位，居中每侧 31.2 厘米", "口播/结论": "居中每边约 31.2 厘米"},
        {"时间": "4.6~5.8s", "画面": "恢复 2.4 米", "口播/结论": "回到最常见的老小区车位"},
        {"时间": "5.8~9.6s", "画面": "结论态：21.2 / 31.2 / 每侧多 10 厘米", "口播/结论": "每侧多 10 厘米；未计后视镜与开门空间"},
    ],
}

FORMULAS = {
    "wish": [("同价换配置", "两档指导价相等（7.18 万），CLTC 差 100 km；影像配置取自总表『驾驶辅助影像』"),
             ("续航差", "410 − 310 = 100 km（CLTC 标称，非实测）")],
    "xingrui": [("汽油累计成本", "里程/100 × 6.2 × 7.50 元/升"),
                ("混动累计成本", "6000 元指导价差 + 里程/100 × 3.98 × 7.50"),
                ("回本里程", "6000 ÷ [(6.2 − 3.98) × 7.50] × 100 ≈ 36,036 km")],
    "h9": [("每侧余量", "(车位宽 − 车宽) ÷ 2（居中停放）"),
           ("2.4 米", "(2.400 − 1.976)/2 = 0.212 m = 21.2 cm"),
           ("2.6 米", "(2.600 − 1.976)/2 = 0.312 m = 31.2 cm"),
           ("比例尺", "车长车宽同一 scale：165 像素/米；车长 5.07 m → 836.6 px"),
           ("未计", "后视镜宽度、开门空间、车位线内净宽误差")],
}


# ---------------------------------------------------------------- integrity
def _audio_seconds(path):
    if not path or not os.path.exists(path):
        return -1.0
    info = R.probe(path)
    return float(info.get("duration") or -1.0)


def _fps_num(raw):
    """ffprobe 的 r_frame_rate 是 `30/1` 这种分数串，转成 float。"""
    try:
        s = str(raw or "")
        if "/" in s:
            a, b = s.split("/", 1)
            return float(a) / float(b or 1)
        return float(s or 0)
    except (ValueError, ZeroDivisionError):
        return 0.0


def _verify_sample(spec, probe, audio_sec, voice_ok, cover_diff):
    """样片完整性判定：任何一项不达标都不允许返回完整成功。"""
    problems = []
    expected = T.NFRAME
    if not voice_ok:
        problems.append("无配音（诊断样片，不能当作完整验收）")
    if int(probe.get("width") or 0) != T.W or int(probe.get("height") or 0) != T.H:
        problems.append("分辨率 %sx%s ≠ %dx%d" % (probe.get("width"),
                                                probe.get("height"), T.W, T.H))
    if abs(_fps_num(probe.get("fps")) - T.FPS) > 0.05:
        problems.append("帧率 %s ≠ %s fps" % (probe.get("fps"), T.FPS))
    if probe.get("frames") != expected:
        problems.append("帧数 %s ≠ %s" % (probe.get("frames"), expected))
    if abs(float(probe.get("duration") or 0) - T.SECONDS) > 0.15:
        problems.append("时长 %s 偏离 %.1fs" % (probe.get("duration"), T.SECONDS))
    if voice_ok and not probe.get("has_audio"):
        problems.append("成片没有音频流")
    if voice_ok and audio_sec <= 0.5:
        problems.append("配音文件探测失败（时长 %s）" % audio_sec)
    if voice_ok and audio_sec > T.SECONDS + VOICE_TAIL_TOLERANCE:
        problems.append("有效口播 %.2fs 超过成片 %.1fs（含 %.2fs 编码容差），会被截断"
                        % (audio_sec, T.SECONDS, VOICE_TAIL_TOLERANCE))
    if probe.get("vcodec") != "h264":
        problems.append("视频编码 %s，应为 h264" % probe.get("vcodec"))
    if voice_ok and probe.get("acodec") != "aac":
        problems.append("音频编码 %s，应为 aac" % probe.get("acodec"))
    if cover_diff is None or cover_diff > 10:
        problems.append("封面差 %.2f 超过阈值 10" % (cover_diff or -1))
    if not voice_ok:
        return False, "diagnostic_no_voice", problems
    return (not problems), ("complete" if not problems else "incomplete"), problems


def _sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _storyboard_sha(spec, data):
    payload = {"spec": {k: v for k, v in spec.items() if k != "ledger"},
               "data": {k: v for k, v in data.items() if k != "_rows"},
               "render_version": RENDER_VERSION}
    return _sha256_json(payload)


def _sha256_json(obj):
    import hashlib
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                                     default=str).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- samples
def cmd_samples(args):
    ledger_only = bool(getattr(args, "ledger_only", False))
    if ledger_only:
        if not args.from_run:
            raise audit.IsolationError("--ledger-only 必须指定 --from-run（只读源目录）")
        if not args.out:
            raise audit.IsolationError("--ledger-only 必须指定 --out（新的空目录）")
    out = new_run_dir(args.run_root, args.out)
    rows, st = loader.load_configs(args.master)
    results = []

    if ledger_only:
        results = _reuse_verified(args.from_run, out, st, rows)
    else:
        for spec in SPECS:
            if args.only and spec["id"] not in args.only:
                continue
            rec = {"id": spec["id"], "name": spec["name"], "kind": spec["kind"],
                   "slot_key": slot_key(spec), "ok": False, "status": "failed"}
            try:
                data = _build_data(spec, rows, st)
                story_sha = _storyboard_sha(spec, data)
                scene = S.build_scene(data)
                vname = spec["ledger"]["视频文件名"]
                vpath = os.path.join(out, vname)
                stem = vname.replace("_8s.mp4", "")
                cover = os.path.join(out, "_封面", stem + "_封面.png")
                t0 = time.time()
                vo, backend = (None, "skipped") if args.no_voice else _make_voice(
                    spec["ledger"]["配音"], os.path.join(out, "_audio", spec["id"]))
                audio_sec = _audio_seconds(vo) if vo else -1.0
                voice_ok = bool(vo) and audio_sec > 0.5
                info = R.render_video(scene, vpath, audio=vo, cover_png=cover,
                                      preset=args.preset)
                first = R.first_frame_png(vpath, os.path.join(out, "_frames",
                                                             stem + "_first.png"))
                diff = R.cover_diff(first, cover)
                ok, status, problems = _verify_sample(spec, info, audio_sec,
                                                      voice_ok, diff)
                sheet = RV.contact_sheet(vpath, os.path.join(
                    out, "_九宫格", stem + "_九宫格.png"), expect_frames=info.get("frames"))
                rec.update({
                    "ok": ok, "status": status, "problems": problems,
                    "video": vpath, "cover": cover, "contact_sheet": sheet,
                    "vo": vo, "vo_text": spec["ledger"]["配音"],
                    "vo_backend": backend if vo else "unavailable",
                    "voice_chars": len(spec["ledger"]["配音"]),
                    "audio_seconds": round(audio_sec, 2),
                    "elapsed_s": round(time.time() - t0, 1),
                    "rss_end_mb": _rss_mb(),
                    "rss_peak_mb": (info.get("sampling") or {}).get("py_rss_peak_mb"),
                    "ff_rss_peak_mb": (info.get("sampling") or {}).get("ff_rss_peak_mb"),
                    "cover_diff": round(diff, 2), "probe": info,
                    "render_version": RENDER_VERSION,
                    "source_sha256": st.sha256, "storyboard_sha256": story_sha,
                    "video_sha256": _sha256(vpath),
                    "rows": data.pop("_rows"),
                    "storyboard": STORYBOARD.get(spec["id"], []),
                    "formulas": FORMULAS.get(spec["id"], []),
                })
                print("[%s] %s → %s 状态=%s 时长=%ss 帧=%s 音频=%s 配音=%.1fs "
                      "耗时=%.1fs 峰值内存=%sMB 封面差=%.2f"
                      % ("OK" if ok else "WARN", spec["id"], os.path.basename(vpath),
                         status, info.get("duration"), info.get("frames"),
                         info.get("has_audio"), audio_sec, rec["elapsed_s"],
                         rec["rss_peak_mb"], diff))
                for p in problems:
                    print("      ! " + p)
            except Exception as e:  # noqa: BLE001
                rec.update({"ok": False, "status": "stopped",
                            "error": "%s: %s" % (type(e).__name__, e),
                            "trace": traceback.format_exc(limit=3)})
                print("[STOP] %s → %s" % (spec["id"], e))
            results.append(rec)

    sched = os.path.join(out, "排期台账_实验009R2.csv")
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
            status = "待审查" if got and got.get("ok") else (
                "诊断样片" if got and got.get("status") == "diagnostic_no_voice"
                else "未完成")
            r.update({"周次": "实验009-R2", "星期": "周五", "对比方式": "LAB",
                      "车C": "", "品牌A": "", "品牌B": "", "级别": "", "价差": "",
                      "热度": "", "素材A": "", "素材B": "",
                      "成图": (spec["ledger"]["视频文件名"].replace("_8s.mp4", "") + ".png"),
                      "状态": status})
            w.writerow([r.get(c, "") for c in cols])

    payload = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "run_dir": out, "render_version": RENDER_VERSION,
               "source_sha256": st.sha256,
               "reused_from": os.path.abspath(args.from_run) if ledger_only else None,
               "load": st.to_dict(), "items": results}
    with open(os.path.join(out, "samples_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    page = RV.build_html(out, results, os.path.join(out, "评审页.html"))
    ok = sum(1 for r in results if r.get("ok"))
    print("样片完整 %d/%d；台账 %s；评审页 %s" % (ok, len(results), sched, page))
    return 0 if ok == len([r for r in results if r.get("id")]) else 1


def _reuse_verified(from_run, out, st, rows):
    """--ledger-only：只复用「源数据 / 分镜 / 视频 / 配音文本 / 渲染版本」全对得上的旧指标。"""
    if not from_run or not os.path.isdir(from_run):
        raise audit.IsolationError("--from-run 目录不存在：%s" % from_run)
    src = os.path.join(from_run, "samples_metrics.json")
    if not os.path.exists(src):
        raise audit.IsolationError("源目录缺少 samples_metrics.json：%s" % src)
    with open(src, encoding="utf-8") as f:
        payload = json.load(f)
    items = payload.get("items") or []
    if not items:
        raise audit.IsolationError("源目录指标为空（0 条样片），拒绝复用")
    prev = {it.get("id"): it for it in items}
    unknown = set(prev) - {s["id"] for s in SPECS}
    if unknown:
        raise audit.IsolationError("源目录含未知样片：%s" % "、".join(sorted(unknown)))

    out_items = []
    for spec in SPECS:
        old = prev.get(spec["id"])
        if not old:
            raise audit.IsolationError("拒绝复用 %s：源目录里没有这条样片" % spec["id"])
        if not old.get("ok") or old.get("status") != "complete":
            raise audit.IsolationError("拒绝复用 %s：源记录状态为 %s / ok=%s"
                                       % (spec["id"], old.get("status"), old.get("ok")))
        video = old.get("video")
        if not video or not os.path.exists(video):
            raise audit.IsolationError("拒绝复用 %s：视频不存在" % spec["id"])
        if old.get("render_version") != RENDER_VERSION:
            raise audit.IsolationError(
                "拒绝复用 %s：渲染/文案版本 %s ≠ 当前 %s"
                % (spec["id"], old.get("render_version"), RENDER_VERSION))
        if old.get("vo_text") != spec["ledger"]["配音"]:
            raise audit.IsolationError("拒绝复用 %s：配音文本已变化" % spec["id"])
        if old.get("storyboard") != STORYBOARD.get(spec["id"], []):
            raise audit.IsolationError("拒绝复用 %s：分镜文本已变化" % spec["id"])
        # JSON 落盘会把 tuple 变成 list，比较前统一成 list
        if [list(x) for x in (old.get("formulas") or [])] != \
                [list(x) for x in FORMULAS.get(spec["id"], [])]:
            raise audit.IsolationError("拒绝复用 %s：公式条目已变化" % spec["id"])
        data = _build_data(spec, rows, st)
        if old.get("rows") != data["_rows"]:
            raise audit.IsolationError("拒绝复用 %s：逐档位来源记录与当前总表不一致"
                                       % spec["id"])
        if old.get("storyboard_sha256") != _storyboard_sha(spec, data):
            raise audit.IsolationError("拒绝复用 %s：分镜/参数指纹已变化" % spec["id"])
        if old.get("source_sha256") != st.sha256:
            raise audit.IsolationError("拒绝复用 %s：数据源 SHA 已变化" % spec["id"])
        if old.get("video_sha256") != _sha256(video):
            raise audit.IsolationError("拒绝复用 %s：视频文件已被改动" % spec["id"])

        probe = R.probe(video)
        rec_probe = old.get("probe") or {}
        for k in ("width", "height", "frames", "vcodec"):
            if str(probe.get(k)) != str(rec_probe.get(k)):
                raise audit.IsolationError("拒绝复用 %s：视频 %s 与记录不一致（%s / %s）"
                                           % (spec["id"], k, probe.get(k), rec_probe.get(k)))
        if abs(float(probe.get("duration") or 0) - T.SECONDS) > 0.15:
            raise audit.IsolationError("拒绝复用 %s：视频时长 %s 异常"
                                       % (spec["id"], probe.get("duration")))
        if old.get("vo") and not os.path.exists(old["vo"]):
            raise audit.IsolationError("拒绝复用 %s：配音文件不存在" % spec["id"])

        new = dict(old)
        new["contact_sheet"] = ""
        new["reused_from"] = os.path.abspath(from_run)
        out_items.append(new)

    # 新目录里重建九宫格（从成片解码，不重渲染），并保留旧目录不动
    for it in out_items:
        stem = os.path.basename(it["video"]).replace("_8s.mp4", "")
        it["contact_sheet"] = RV.contact_sheet(
            it["video"], os.path.join(out, "_九宫格", stem + "_九宫格.png"),
            expect_frames=(it.get("probe") or {}).get("frames"))
    return out_items


def cmd_review(args):
    from_run = args.from_run
    if not from_run or not os.path.isdir(from_run):
        raise audit.IsolationError("--from-run 目录不存在：%s" % from_run)
    out = new_run_dir(args.run_root, args.out)
    src = os.path.join(from_run, "samples_metrics.json")
    if not os.path.exists(src):
        raise audit.IsolationError("源目录缺少 samples_metrics.json：%s" % src)
    with open(src, encoding="utf-8") as f:
        payload = json.load(f)
    items = payload.get("items") or []
    if not items:
        raise audit.IsolationError("源目录指标为空，无法重建评审页")

    pre = None
    pre_path = args.preflight or _find_preflight(from_run)
    if pre_path:
        with open(pre_path, encoding="utf-8") as f:
            pre = json.load(f)
        pre["_path"] = pre_path

    problems = []
    for it in items:
        spec = next((s for s in SPECS if s["id"] == it.get("id")), None)
        if not spec:
            problems.append("%s：未知样片" % it.get("id"))
            continue
        it["slot_key"] = slot_key(spec)
        it["storyboard"] = STORYBOARD.get(spec["id"], [])
        it["formulas"] = FORMULAS.get(spec["id"], [])
        video = it.get("video")
        if not video or not os.path.exists(video):
            problems.append("%s：成片不存在，无法抽帧" % spec["id"])
            continue
        it["probe"] = R.probe(video)
        stem = os.path.basename(video).replace("_8s.mp4", "")
        it["contact_sheet"] = RV.contact_sheet(
            video, os.path.join(out, "_九宫格", stem + "_九宫格.png"),
            expect_frames=it["probe"].get("frames"))
    page = RV.build_html(out, items, os.path.join(out, "评审页.html"),
                         preflight=pre)
    check = RV.check_preflight(pre, [
        {"id": it.get("id"), "slot": it.get("slot_key"),
         "probe": it.get("probe") or {}, "cover_diff": it.get("cover_diff")}
        for it in items if it.get("video")])
    print("评审页 %s" % page)
    if problems:
        for p in problems:
            print("  ! " + p)
    if not check["ok"]:
        for p in check["problems"]:
            print("  ! preflight " + p)
    return 0 if (not problems and check["ok"]) else 1


def _find_preflight(from_run):
    """自动找同批 preflight：先看源目录，再看其上级目录里最新的 preflight_*.json。"""
    cands = []
    for name in os.listdir(from_run):
        if name.startswith("preflight") and name.endswith(".json"):
            cands.append(os.path.join(from_run, name))
    parent = os.path.dirname(os.path.abspath(from_run))
    if os.path.isdir(parent):
        for name in os.listdir(parent):
            if name.startswith("preflight") and name.endswith(".json"):
                cands.append(os.path.join(parent, name))
    if not cands:
        return None
    return max(cands, key=lambda p: os.path.getmtime(p))


def cmd_bench(args):
    """libx264 preset 对照：同画面、同 CRF、同分辨率，只改 preset。"""
    out = new_run_dir(args.run_root, args.out)
    rows, st = loader.load_configs(args.master)
    spec = next(s for s in SPECS if s["id"] == args.sample)
    data = _build_data(spec, rows, st)
    rep = []
    for preset in args.presets:
        scene = S.build_scene(data)
        vname = "%s_%s.mp4" % (spec["id"], preset)
        info = R.render_video(scene, os.path.join(out, vname), audio=None,
                              preset=preset)
        rep.append({"preset": preset, "seconds": info["render_seconds"],
                    "bytes": info["bytes"],
                    "mb": round(info["bytes"] / 1048576.0, 2),
                    "rss_peak_mb": (info.get("sampling") or {}).get("py_rss_peak_mb")})
        print("[%s] %.1fs %.2f MB" % (preset, info["render_seconds"],
                                      info["bytes"] / 1048576.0))
    with open(os.path.join(out, "preset_bench.json"), "w", encoding="utf-8") as f:
        json.dump({"sample": args.sample, "crf": 18, "results": rep}, f,
                  ensure_ascii=False, indent=2)
    print("写出 %s" % os.path.join(out, "preset_bench.json"))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="AI 评车 009 / 009-R2 实验台")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s1 = sub.add_parser("scan", help="扫描选题（不写生产）")
    s1.add_argument("--master", default=MASTER)
    s1.add_argument("--run-root", default=None)
    s1.add_argument("--out", default=None)
    s1.add_argument("--oil-price", type=float, default=7.50)
    s1.set_defaults(func=cmd_scan)

    s2 = sub.add_parser("samples", help="渲染三支实验样片")
    s2.add_argument("--master", default=MASTER)
    s2.add_argument("--run-root", default=None, help="运行根目录（默认 D:\\work\\wt_out\\009r2）")
    s2.add_argument("--out", default=None, help="指定本次运行目录（必须为空或不存在）")
    s2.add_argument("--from-run", default=None,
                    help="--ledger-only 的只读源目录")
    s2.add_argument("--only", nargs="*", default=None)
    s2.add_argument("--no-voice", action="store_true")
    s2.add_argument("--preset", default="medium")
    s2.add_argument("--ledger-only", action="store_true",
                    help="只重建实验台账/评审页；指标复用需源数据/分镜/视频/文案全等")
    s2.set_defaults(func=cmd_samples)

    s3 = sub.add_parser("env", help="环境探针")
    s3.add_argument("--run-root", default=None)
    s3.add_argument("--out", default=None)
    s3.set_defaults(func=cmd_env)

    s4 = sub.add_parser("review", help="从成片重建九宫格与评审页，并核对同批 preflight")
    s4.add_argument("--from-run", required=True, help="样片运行目录（只读）")
    s4.add_argument("--out", required=True, help="新的空目录（评审产物落这里）")
    s4.add_argument("--preflight", default=None, help="同批 preflight JSON（默认自动找）")
    s4.add_argument("--run-root", default=None)
    s4.set_defaults(func=cmd_review)

    s5 = sub.add_parser("bench", help="preset 对照")
    s5.add_argument("--run-root", default=None)
    s5.add_argument("--out", default=None)
    s5.add_argument("--master", default=MASTER)
    s5.add_argument("--sample", default="wish")
    s5.add_argument("--presets", nargs="*", default=["medium", "veryfast"])
    s5.set_defaults(func=cmd_bench)

    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
