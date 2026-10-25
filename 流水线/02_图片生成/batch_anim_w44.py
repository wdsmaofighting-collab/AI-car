# -*- coding: utf-8 -*-
"""动画成片批量渲染 + 配音 + 三路混音 + 封面定格（W45+ 标准链路模板，铁律 8）
链路（唯一成片链路）：rank_anim_video.py 渲染 v11.mp4（8.5s/30fps/1080x1920/top10/0.5s弹入/配色随机）
  → edge-tts 配音（zh-CN-YunxiNeural +15%）
  → ffmpeg 三路混音（视频+配音延迟0.3s+音量1.3，BGM截8.5s音量0.22）→ *_v11_vo.mp4（8.5s）
  → extract_cover.py 提取 50% 时长帧（4.25s）= 封面 JPG（中间视频帧作为封面）
  → add_cover_lead.py 0.5s 封面定格前置拼接 → *_9s配音.mov（9s = 0.5s 中间帧定格 + 8.5s 动画）
用法: python3 batch_anim_w44.py
"""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "anim_demo", "data")
WORK = os.path.join(ROOT, "anim_demo")
OUT = os.path.join(os.path.dirname(ROOT), "周交付物/2026-W44_汇总/3_视频/直接发布版")
os.makedirs(OUT, exist_ok=True)

# 剪映收藏 BGM（30s m4a，截 9s）
BGM = "/Users/peace/Movies/JianyingPro/User Data/Projects/com.lveditor.draft/W42_D05_纯电轿车10-15万榜/materials/12189956b1f646a2aba2592a12a5d897.m4a"
if not os.path.exists(BGM):
    BGM = os.path.join(ROOT, "../../jianying-editor/assets/audio.mp3")

TTS_VOICE = "zh-CN-YunxiNeural"

# 16 条：文件名 -> (短标题, 副标题, 配音文案)
SLOTS = {
    "W44_D01_增程SUV榜": ("增程SUV销量榜", "2026年9月 · 全国零售量",
        "9月增程SUV销量榜来了，理想L6卖了1.1万台，断层领跑。想买增程SUV，照着榜单选就对了。"),
    "W44_D01_纯电轿车5-10万榜": ("5到10万纯电轿车销量榜", "2026年9月 · 全国零售量",
        "预算5到10万，9月纯电轿车榜出炉，吉利银河星愿卖了4.4万台，闭眼入基本不踩坑。"),
    "W44_D02_零跑榜": ("零跑9月销量榜", "2026年9月 · 全国零售量",
        "零跑9月战报，A10卖了2.2万台领跑全系。想买零跑，看这份榜单就够了。"),
    "W44_D02_燃油轿车10-15万榜": ("10到15万燃油轿车销量榜", "2026年9月 · 全国零售量",
        "预算10到15万，9月燃油轿车榜出炉，丰田凯美瑞卖了1.3万台。家用车，跟着榜单买最稳。"),
    "W44_D03_30万以上SUV榜": ("30万以上SUV销量榜", "2026年9月 · 全国零售量",
        "30万以上的SUV，蔚来ES8卖了1.1万台夺冠，问界M9紧随其后。豪华SUV，看榜选不纠结。"),
    "W44_D03_纯电轿车15-20万榜": ("15到20万纯电轿车销量榜", "2026年9月 · 全国零售量",
        "预算15到20万，9月纯电轿车榜出炉，比亚迪海豹08EV拿了冠军。这个价位竞争最激烈，看榜选。"),
    "W44_D04_丰田榜": ("丰田9月销量榜", "2026年9月 · 全国零售量",
        "丰田9月战报，卡罗拉锐放和RAV4荣放都卖了1.7万台。想买丰田，看这份榜单就够了。"),
    "W44_D04_近半年销量总榜": ("近半年销量总榜", "近半年 · 全国零售量",
        "近半年销量总榜，吉利银河星愿卖了22万台断层领先。拉长周期看，大部队的方向更值得参考。"),
    "W44_D05_纯电轿车20-30万榜": ("20到30万纯电轿车销量榜", "2026年9月 · 全国零售量",
        "预算20到30万，9月纯电轿车榜出炉，小米SU7卖了1.6万台。高端电车，看榜不踩坑。"),
    "W44_D05_燃油SUV20-30万榜": ("20到30万燃油SUV销量榜", "2026年9月 · 全国零售量",
        "预算20到30万，9月燃油SUV榜出炉，奔驰GLC卖了7千9夺冠。豪华SUV，跟着榜单选。"),
    "W44_D06_插混轿车15-20万榜": ("15到20万插混轿车销量榜", "2026年9月 · 全国零售量",
        "预算15到20万，9月插混轿车榜出炉，领克10 EM-P拿了冠军。插混想省油，看榜选准没错。"),
    "W44_D06_纯电轿车5万以下榜": ("5万以下纯电轿车销量榜", "2026年9月 · 全国零售量",
        "5万以内的纯电轿车，五菱宏光MINIEV卖了1.4万台，代步首选。预算紧张，照着榜单买。"),
    "W44_D07_燃油轿车20-30万榜": ("20到30万燃油轿车销量榜", "2026年9月 · 全国零售量",
        "预算20到30万，9月燃油轿车榜出炉，宝马3系卖了近万台。豪华轿车，看榜选最稳。"),
    "W44_D07_吉利榜": ("吉利9月销量榜", "2026年9月 · 全国零售量",
        "吉利9月战报，星愿卖了4.4万台领跑全系。想买吉利，看这份榜单就够了。"),
    "W44_D08_奥迪榜": ("奥迪9月销量榜", "2026年9月 · 全国零售量",
        "奥迪9月战报，A6L卖了8千台领跑全系。想买奥迪，看这份榜单就够了。"),
    "W44_D08_燃油SUV10-15万榜": ("10到15万燃油SUV销量榜", "2026年9月 · 全国零售量",
        "预算10到15万，9月燃油SUV榜出炉，丰田RAV4荣放卖了1.7万台。家用SUV，跟着榜单买。"),
}

def tts(text, out_wav):
    """edge-tts 生成配音 mp3，再转 wav（+15% 语速）"""
    mp3 = out_wav.replace(".wav", ".mp3")
    r = subprocess.run(["edge-tts", "--voice", TTS_VOICE, "--rate=+15%", "--text", text,
                        "--write-media", mp3], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(mp3):
        print("  [TTS FAIL]", r.stderr[-300:] if r.stderr else "no stderr")
        return False
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mp3, "-ar", "48000", "-ac", "1", out_wav], check=True)
    return True

def mix(v11, wav, out):
    """ffmpeg 三路混音：视频 + 配音（延迟0.3s 音量1.3）+ BGM（截8.5s 音量0.22）→ 8.5s 中间成片"""
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-i", v11, "-i", wav, "-i", BGM,
           "-filter_complex",
           "[1:a]adelay=300|300,volume=1.3[vo];[2:a]atrim=0:8.5,volume=0.22[bg];"
           "[vo][bg]amix=inputs=2:duration=first:dropout_transition=0[a]",
           "-map", "0:v", "-map", "[a]",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", "8.5", out]
    subprocess.run(cmd, check=True)

def add_cover_lead(v11_vo, name):
    """铁律 8：提取动画中间帧（50% 时长=4.25s）作封面 → 0.5s 定格前置拼接 → 9s 最终成片"""
    from extract_cover import extract_cover
    from add_cover_lead import add_cover_lead
    cover_dir = os.path.join(WORK, "covers")
    os.makedirs(cover_dir, exist_ok=True)
    cover = extract_cover(v11_vo, cover_dir, 0.5)
    if not cover:
        print("  [封面提取 FAIL]")
        return None
    out = os.path.join(OUT, name + "_9s配音.mov")
    if add_cover_lead(v11_vo, cover, out, lead=0.5, total=9.0):
        return out
    return None

def main():
    import glob
    files = sorted(glob.glob(os.path.join(DATA, "2026-W44_*.json")))
    print(f"待生成 {len(files)} 条，BGM={BGM}")
    for jp in files:
        name = os.path.splitext(os.path.basename(jp))[0]
        if name.startswith("2026-W44_"):
            name = name[len("2026-W44_"):]
        name = "W44_" + name
        if name not in SLOTS:
            print(f"[跳过] {name} 未在 SLOTS 定义")
            continue
        title, subtitle, voice = SLOTS[name]
        data = json.load(open(jp, encoding="utf-8"))
        n = len(data)
        v11 = os.path.join(WORK, name + "_v11.mp4")
        vo = os.path.join(OUT, name + "_9s配音.mov")
        if os.path.exists(vo):
            print(f"[已存在] {name} → {vo}")
            continue
        # 1) 渲染动画（未渲染才跑；铁律 8：动画 8.5s）
        if not os.path.exists(v11):
            print(f"[渲染] {name}：{n} 行，冠军 {data[0]['series_name']} {data[0]['count']}")
            r = subprocess.run(["python3", os.path.join(ROOT, "rank_anim_video.py"),
                                "--json", jp, "--title", title, "--subtitle", subtitle,
                                "--rows", str(n), "--seconds", "8.5", "--fps", "30",
                                "--theme", "random", "--out", name + "_v11.mp4"],
                               capture_output=True, text=True)
            if r.returncode != 0:
                print("  [渲染 FAIL]", r.stdout[-300:], r.stderr[-300:])
                continue
            print("  渲染 OK")
        else:
            print(f"[复用动画] {name}")
        # 2) 配音
        wav = os.path.join(WORK, "tts", name + ".wav")
        if not os.path.exists(wav):
            print(f"[配音] {name}")
            if not tts(voice, wav):
                continue
        # 3) 混音（8.5s 中间成片）
        v11_vo = os.path.join(WORK, name + "_v11_vo.mp4")
        print(f"[混音] {name}")
        try:
            mix(v11, wav, v11_vo)
        except Exception as e:
            print("  [混音 FAIL]", e)
            continue
        # 4) 封面定格拼接（0.5s 中间帧定格 + 8.5s 动画 = 9s 成片，铁律 8）
        print(f"[封面定格] {name}")
        vo = add_cover_lead(v11_vo, name)
        if vo:
            print(f"  OK → {vo}")
        else:
            print("  [封面定格 FAIL]")
    print("全部完成，成片在", OUT)

if __name__ == "__main__":
    main()
