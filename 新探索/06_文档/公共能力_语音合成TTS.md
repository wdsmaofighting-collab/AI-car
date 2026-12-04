# 公共能力：语音合成（TTS）复用说明

> 一句话：**一段文字 → 一个音频文件**。本项目不自研 TTS，复用 `jianying-editor`（剪映自动化技能）里的 `universal_tts.py`，SAMI 智能配音为主、edge-tts 兜底。其它项目照本文档可直接搬用。

最后核对：2026-12-04。

---

## 一、本地位置

技能根目录（Windows，`%LOCALAPPDATA%` 即 `C:\Users\<用户>\AppData\Local`）：

```
%LOCALAPPDATA%\Doubao\User Data\Default\.doubao\agent_mode\workspace\.user_skills\jianying-editor
```

| 用途 | 相对路径 |
|---|---|
| TTS 实现本体 | `scripts\universal_tts.py` |
| 运行配置（环境变量开关） | `scripts\utils\config.py` |
| 可选音色清单（166 条） | `data\tts_speakers.csv` |
| 依赖版本参考 | `requirements.txt` |

本项目侧的薄封装：`新探索\05_脚本\api\voice.py`（挂 sys.path → 调底层 → 判成功）。

---

## 二、两层调用方式

### 1. 项目内封装（本项目推荐）

`api/voice.py`：

```python
from api import voice

path, backend = voice.speak(
    "十万块 两台车怎么选",          # text  配音稿
    "out.mp3",                      # out   输出路径（目录自动创建）
    speaker="zh_male_huoli",        # speaker 音色；None 取清单第一个
    backend=None,                   # backend "sami" / "edge" / None(自动)
    allow_fallback=True,            # sami 失败是否允许退到 edge
)
# 成功：path=音频绝对路径，backend="sami" | "edge"
# 两路都失败：(None, None)
```

### 2. 底层接口（跨项目直接调）

`universal_tts.py` 对外两个函数：

```python
import asyncio, os, sys

SKILL = r"C:\Users\peace\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.user_skills\jianying-editor"
sys.path.insert(0, os.path.join(SKILL, "scripts"))

from universal_tts import generate_voice, generate_voice_with_meta

# 只拿路径
path = asyncio.run(generate_voice("测试配音", "out.mp3", speaker="zh_male_huoli"))

# 拿路径 + 实际后端（推荐，便于判断是否被降级到 edge）
path, backend = asyncio.run(generate_voice_with_meta(
    "测试配音", "out.mp3",
    speaker="zh_male_huoli",
    backend=None,            # None 自动 | "sami" 强制 | "edge" 强制
    allow_fallback=True,
    sami_retries=2,
))
```

| 参数 | 含义 | 默认 |
|---|---|---|
| `text` | 配音稿 | — |
| `output_path` | 输出文件路径 | — |
| `speaker` | 音色 id | `zh_male_huoli` |
| `backend` | `None` 先 SAMI 后 edge；`"sami"` 只走 SAMI；`"edge"` 只走 edge | `None` |
| `allow_fallback` | SAMI 失败是否回退 edge | `True` |
| `sami_retries` | SAMI 重试次数 | `2` |

**成功判定**：文件存在且体积 > 1000 字节才算成功；否则返回 `None` / `(None, None)`。

---

## 三、后端机制

### 主：SAMI 智能配音

- 走 WebSocket：`wss://sami.bytedance.com/internal/api/v2/ws`，`app_id=3704`、`appkey=IZjhUeAYwP` 已内置在脚本里。
- **鉴权**：`device_id` / `iid` 从本机剪映专业版（JianyingPro）本地数据读取，读不到用脚本内置默认值：
  - Windows：`%LOCALAPPDATA%\JianyingPro\User Data\TTNet\tt_net_config.config` 正则取 `device_id`；`User Data\Log\*.log` 最近 5 个日志里取 `iid`。
  - macOS：`~/Library/Containers/com.lemon.lvpro/...` 或 `~/Library/Application Support/JianyingPro/User Data`。
- 产出：**Ogg Opus**（实测 48kHz、单声道）。脚本里音频配置写的是 `ogg_opus / 24000 / 64000`，实际采样率以服务端返回为准。

### 兜底：edge-tts

- SAMI 失败（或强制 edge）时走 `edge_tts`，输出 mp3。
- 音色按 speaker 名映射：含 `male` → `zh-CN-YunxiNeural`（云希），否则 → `zh-CN-XiaoxiaoNeural`（晓晓）。

### 依赖

```
websockets==16.0    # SAMI 用
edge-tts==7.2.3     # 回退用
```

其它剪映自动化依赖（playwright / uiautomation / opencv 等）与 TTS 无关，移植时不用装。

### 环境变量

| 变量 | 作用 | 默认 |
|---|---|---|
| `JY_TTS_INSECURE_SSL=1` | 关闭 SAMI 的 TLS 证书校验（连不上、证书报错时再用，一般不开） | 校验开启 |

---

## 四、音色

- 默认 `zh_male_huoli`（活力男声，剪映内置，不在热门 CSV 清单内）。
- 可选 id 见 `data\tts_speakers.csv`，列：`speaker_id, name_hint, categories`（如 `BV701_streaming` 沉稳解说、`ICL_zh_male_jilupianjmh` 激昂旁白、`zh_female_inspirational` 温柔姐姐）。
- **换新音色先单条试音**，确认 SAMI 能出、音色符合预期，再批量用；未验证的音色不要直接进生产清单（本项目 `week_config.SPEAKERS` 只放已验证的）。

---

## 五、时长与文案口径（跨项目参考）

- SAMI 语速偏慢：本项目实测约 **38 字 ≈ 9.0s**；8 秒成片配音上限 7.3s，超时由合成层 `atempo` 加速（上限 1.5 倍），再长会被 8s 片长截断。
- 经验：口播稿控制在 **30 字以内**最稳；需要多长音频，先按目标时长反推字数。
- 本项目配音稿另有业务口径：禁小数价格、结尾不加句号（见《项目铁律》/《功能API说明》），跨项目按需自定。

---

## 六、移植到其它项目的步骤

1. 拷贝两个文件到新项目：
   - `scripts\universal_tts.py`
   - `scripts\utils\config.py`（只提供 `tts_insecure_ssl` 开关；想精简可把该开关内联成常量）
2. 装依赖：`pip install websockets edge-tts`。
3. 把脚本目录挂上 `sys.path`，调 `generate_voice_with_meta`（示例见第二节）。
4. **鉴权前提**：SAMI 稳定出音需要本机登录过剪映专业版（能读到 device_id/iid）。没装/没登录的机器，SAMI 会失败，自动回退 edge（音色与音质降级）；这是环境限制，不是代码问题。

---

## 七、边界与不要做的事

- TTS 模块**只出音频**；图 + 配音 + BGM 合成成片在本项目 `api.video.compose`，不要在 TTS 脚本里塞剪辑逻辑。
- 不要把 `device_id` / `iid` / `appkey` 硬编码进新项目业务代码，沿用脚本内读取逻辑。
- SAMI 产出虽是 Ogg Opus，项目里常沿用 `.mp3` 后缀；ffmpeg / ffprobe 按内容探测可正常解码，但若某个工具严格按扩展名判格式，需先转码成标准 mp3（`ffmpeg -i in.ogg -codec:a libmp3lame out.mp3`）。
- 两路都失败时必须当失败处理（返回 `None`），不许用静音文件冒充配音（铁律 62：哑片比空白封面更丢人）。
