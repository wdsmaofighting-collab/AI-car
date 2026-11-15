r"""本周流水线统一配置（唯一真源）

所有脚本只从这里取路径与参数，不再各自硬编码。
- BASE 由本文件位置自动推导：换机器、换盘符、换目录都不用改代码
- 周目录名由 WEEK 决定：换周只设环境变量 CAR_WEEK，或改下面这一行
- 时长 / 帧率 / 封面帧 / 随机种子 / BGM 目录集中在此

换周示例（PowerShell）：
    $env:CAR_WEEK = "2026-11-16至11-22"
    python 05_脚本\run_week.py

约定：周目录名形如 "2026-11-13至11-15"，脚本里写作 "本周_" + WEEK。
"""
import os

# ---- 仓库根：由本文件位置自动上溯一级，不写死绝对路径 ----
BASE = os.environ.get("CAR_BASE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---- 当前期次与周次 ----
# PERIOD：产物目录前缀。出本周="本周"，出下周="下周"（默认本周，不影响既有调用）
PERIOD = os.environ.get("CAR_PERIOD", "本周")
WEEK = os.environ.get("CAR_WEEK", "2026-11-13至11-15")
# 下一周（排期校验/预生成用；换周时一并设置）
NEXT_WEEK = os.environ.get("CAR_NEXT_WEEK", "2026-11-16至11-22")

# ---- 台账与素材 ----
# 台账文件名随期次走；也可用 CAR_SCHED 直接指定文件名
SCHED = os.path.join(BASE, "02_参数库",
                     os.environ.get("CAR_SCHED") or ("排期台账_%s.csv" % PERIOD))
MASTER = os.path.join(BASE, "02_参数库", "车型配置总表.csv")

# ---- 产物目录 ----
IMGDIR = os.path.join(BASE, "03_对比方案", PERIOD + "_" + WEEK)
OUTDIR = os.path.join(BASE, "04_成片", PERIOD + "_" + WEEK)
AUDDIR = os.path.join(OUTDIR, "audio")
COVDIR = os.path.join(OUTDIR, "_封面")
PUBDIR = os.path.join(OUTDIR, "_发布版")
# 单条重做时旧物料的备份处（不入库）
BAKDIR = os.path.join(BASE, "04_成片", "_重做备份_" + WEEK)

# ---- 外部工具 ----
FF = os.environ.get("FFMPEG") or r"C:\ffmpeg\bin\ffmpeg.exe"
FP = os.environ.get("FFPROBE") or r"C:\ffmpeg\bin\ffprobe.exe"
BGM_DIR = os.environ.get("CAR_BGM") or r"D:\work\副业\配音"
JIANYING_SKILL = os.environ.get("JIY_SKILL") or os.path.join(
    os.environ.get("LOCALAPPDATA", ""),
    "Doubao", "User Data", "Default", ".doubao", "agent_mode", "workspace", ".user_skills", "jianying-editor",
)

# ---- 成片参数（铁律：固定 8 秒、30fps、封面取 6.0s 帧）----
TOTAL = 8.0
FPS = 30
NFRAME = int(TOTAL * FPS)
LEAD = 0.25          # 人声延后，先让画面独立出现
MAXVO = 7.3          # 人声上限，超出则加速
COVER_AT = 6.0       # 封面取第 6 秒帧（铁律）
CARD_LEAD = 0.3      # 发布版片头封面卡时长

# ---- 随机 ----
# 固定种子：分批跑时动效与 BGM 顺序稳定，重跑同一条结果可复现
SEED = 20261113

# ---- 配音音色 ----
# 铁律要求「每条视频随机选一个音色」。目前 SAMI 端只验证过 zh_male_huoli，
# 其余候选需先试音确认可用（失败会回退 edge，音色会变），确认后加入列表即可生效。
SPEAKERS = ["zh_male_huoli"]
SPEAKER_FALLBACK = "zh_male_huoli"
SPEAKER_MODE = os.environ.get("CAR_SPEAKER_MODE", "random")  # random | fixed


def speaker_for(index: int) -> str:
    """按条目序号选配音音色。列表只有一个时恒等，加入多个即自动随机。"""
    if not SPEAKERS:
        return SPEAKER_FALLBACK
    if SPEAKER_MODE == "fixed" or len(SPEAKERS) == 1:
        return SPEAKERS[0]
    import random
    rng = random.Random(SEED + index)
    return rng.choice(SPEAKERS)


def ensure_dirs():
    for d in (IMGDIR, OUTDIR, AUDDIR, COVDIR, PUBDIR):
        os.makedirs(d, exist_ok=True)
