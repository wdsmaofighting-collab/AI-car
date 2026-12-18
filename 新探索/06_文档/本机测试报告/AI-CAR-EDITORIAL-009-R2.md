# AI-CAR-EDITORIAL-009-R2 本机测试报告

- 任务：AI-CAR-EDITORIAL-009-R2（009 工程验收二次修订）
- 分支：`feat/ai-car-2.0-phase1-audit`
- 基线：`9c15077b9e3caac1480136f54fb9aaa4cb176697`
- 工作区：`D:\work\wt\009r2`（仓库外 detached worktree）
- 产物根：`D:\work\wt_out\009r2\run2`、`D:\work\wt_out\009r2\review2`、`D:\work\wt_out\009r2_selfcheck\20261218_205011`
- 环境：Windows 10.0.19045 / PowerShell 7.6.4 / Python 3.13.18 / Pillow 13.0.0 / NumPy 2.5.4 / psutil 7.2.2 / ffmpeg 6.1.1 / ffprobe 4.0.2
- 结论：**R2 七组修订全部落地并通过本机回归；按指令不宣布 009 验收完成，不启动 010，等 ChatGPT 审查。**

## 一、七组修订逐条

### 1. 采样线程：`_stop` → `_stop_event`，四条路径都收线程

- 问题：`_Sampler.__init__` 用 `self._stop = threading.Event()`，与 CPython 3.10–3.12
  `threading.Thread._stop()` 同名，`join()` 时会与内部实现互踩；且原实现只在成功路径
  `sampler.stop()`，写帧失败、ffmpeg 非 0、最终定名失败都不收线程。
- 改法：属性改名 `_stop_event`，等待用 `_stop_event.wait(interval)`；`render_video`
  把「写帧 + 等 ffmpeg」包进 `try/finally`，`finally` 里取 `summary()` 并 `stop()`；
  定名失败单独 `try/except`，先删临时 mp4 再抛出。
- 证据：`test_stop_event_not_shadow_thread_stop`、`test_sampler_stopped_after_success`、
  `test_sampler_stopped_on_failure`、`test_failure_after_frame_180_leaves_nothing`、
  `test_rename_failure_cleans_temp`。

### 2. 匹配与精度

| 问题 | 改法 | 测试 |
|---|---|---|
| `_find(rows, car, year, needle)` 位置参数把档位当子串 | 只保留 `trim` 全等匹配 | `test_special_edition_not_matched` |
| 重复档位保留第一条参与扫描 | 整组隔离，`excluded['重复档位']` 计数 | `test_duplicate_trims_fully_isolated`、`test_duplicate_config_counted_not_kept` |
| 同价按「万」Decimal 比较 | 统一 `price_yuan()` 元级整数比较 | `test_same_price_compares_yuan_not_wan` |
| 油号只判空，`-`/`待定` 能配对 | `fuel_grade_ok()`：非占位符且含标号数字 | `test_placeholder_fuel_not_paired`、`test_build_data_rejects_placeholder_fuel` |

真实总表复算未受影响：3212 行 → 保留 3083 行（基本型 27、价格缺失 53、租电/订阅 1、
禁用车型 48、重复档位 0），选题 **同价纯电 29 组 / 油混回本 162 组 / 合计 191 组 /
52 车系（纯电 25、油混 27）**，与 ChatGPT 基准逐项一致。

### 3. `--ledger-only` 改接口并补伪造检测

- 旧：复用同目录 `samples_metrics.json`，会与旧产物混在一起。
- 新：`samples --ledger-only --from-run <旧目录> --out <全新空目录>`；源目录只读。
- 逐项核对后才复用：`ok/status`、视频存在、`render_version`、配音文本、分镜文本、
  公式条目、逐档位来源行、`storyboard_sha256`、`source_sha256`、`video_sha256`，
  再用 ffprobe 复核分辨率/帧数/编码/时长、配音文件存在。
- 证据：`test_reuse_ok_leaves_source_untouched`、`test_rejects_tampered_video`、
  `test_rejects_changed_voice_text`、`test_rejects_changed_formula`、
  `test_rejects_unknown_sample`、`test_rejects_failed_status`；
  真实目录验证：`run2` → `run2_ledger`，3/3 复用成功，源目录 mtime 零变化。

### 4. 九宫格从 MP4 解码 + review 核对 preflight

- `review.contact_sheet(mp4, out_png, times, expect_frames)`：全部 9 格由 ffmpeg 解码，
  末格按**帧号** `expect_frames-1`（287）抽取，验证没有丢尾帧；不再接受 scene 对象。
- `review` 新接口：`--from-run`（只读）+ `--out`（必须全新）+ `--preflight`（缺省自动找
  同批 `preflight_*.json`）；逐项校验 mode=new、帧数、分辨率、时长、字节数、音轨、封面差、
  多余样片，缺报告或不一致 → 页面红标 + 退出码 1。
- 证据：`test_grid_pixels_come_from_mp4`（红色成片→九宫格像素仍为红，证明来自视频）、
  `test_check_preflight_missing_and_mismatch`、`test_html_flags_missing_preflight_and_refuses_overwrite`；
  真实反例：`run1 + preflight_run1` → `exit=1`（标题 21 字判红）；
  `run2 + preflight_run1` → `exit=1`（红灯 + 字节数不一致 389988/390364）。

### 5. 输出与配音加固

- 抽帧/封面：删掉残留 `-y`，改为「唯一临时名 + `-n` + `atomic_move_no_overwrite`」；
  首帧、按时间抽帧、新增按帧号抽帧、封面、九宫格、评审页、`samples_metrics.json` 全部存在即失败。
- `_verify_sample` 增加 **1080×1920**、**30fps**（解析 `30/1` 分数串）校验。
- 口播超长容差 0.3s → **0.06s**（只容忍 AAC 帧填充），9.8s 语音对 9.6s 成片必判失败。
- SAPI 去掉 `-ExecutionPolicy Bypass`（本机临时 .ps1 默认策略即可执行，不为 TTS 放宽整机策略）。
- 证据：`test_first_frame_and_time_frame_refuse_overwrite`、`test_cover_refuses_overwrite`、
  `test_html_flags_missing_preflight_and_refuses_overwrite`；`VoiceIntegrityTests` 全部通过。

### 6. 文案改写与帧数重统计

- 星愿：画面统一「全景影像 / 倒车影像」，不再出现「360度」争议度数；总表原值保留在
  `image_raw` 供核验。
- 星瑞口播：`混动贵六千，油价按七块五一升，只算油钱，约三万六千公里抵回差价。`（32 字，6.4s）
- H9 口播：`车宽一米九七六，车位两米四，居中停每边约二十一厘米。`（26 字，5.2s），
  画面保留「未计后视镜与开门空间」。
- 标题按 preflight 20 字上限收紧为「哈弗H9停两米四车位 居中每边约21厘米」。

**从成片逐帧解码统计（不是重绘推算）**：

| 指标 | 结果 |
|---|---|
| 星瑞「回本点：36036 公里」标签可见 | **209 / 288 帧**（与 ChatGPT 基准 209 帧一致；底部三项数字卡全程常显，未混入统计） |
| H9「21.2 厘米」稳定帧 | **151 帧**（最长连续 **114 帧**） |
| H9「31.2 厘米」稳定帧 | **55 帧**（最长连续 55 帧，单段连续） |

方法：ffmpeg 按帧导出 288 张 PNG → 取标签/数值 ROI 模板 → 逐帧 ROI 平均绝对差 <1.0
判为同一状态；对 21.2 分别统计「总命中」和「最长连续命中」，避免把两段停留合并成一段。

### 7. selfcheck 隔离计数与 CI

- `_snapshot` 从「03_对比方案 / 04_成片 两目录 mtime」升级为**全树 (size, mtime_ns)**，
  排除 `.git`/缓存目录；`diff_snapshots` 分别给出新增、修改、删除及**按扩展名计数**。
- 同时输出注册形态数（5 轮播 + 12 专题 = 17）与出图扩展名分布。
- 实测：12/12 OK、WARN 0、FAIL 0，出图 17 个（`.png` 12 + `.json` 5），
  仓库新增/修改/删除 **0/0/0**。
- CI：`task-engine-tests.yml` 的 push/pull_request `paths` 补
  `tools/editorial_lab.py`、`tools/selfcheck_isolated.py`。

## 二、测试与回归

| 项目 | 结果 |
|---|---|
| 全量 unittest（`discover -s tests -p "test_*.py"`） | **Ran 259 tests, OK**（失败 0，跳过 0，本机 41.6s） |
| 跨平台复核 | Linux 云主机 Python 3.12.11 + psutil，同一命令 **Ran 259 tests, OK** |
| 新增 R2 用例 | `tests/test_editorial_r2.py` 22 条（要求 ≥13） |
| 原 R1 用例 | 已按新语义同步更新（重复档位整组隔离、`_reuse_verified` 新签名、`_verify_sample` 新签名） |
| selfcheck 隔离回归 | 12/12 OK；17 个产物；仓库 0 写入 |
| 同质化检查 | 超额 1 项：`compare·日更 #0 ↔ #6` 口播相似度 0.65 > 0.60（生产文案既有问题，只记录不放宽阈值） |

## 三、三支样片（run2）

| 样片 | 时长/帧 | 体积 | 渲染 | Python 峰值 | ffmpeg 峰值 | 配音 | 封面差 | 预检 |
|---|---|---|---|---|---|---|---|---|
| 星愿同价选择 | 9.6s / 288 | 334,095 B | 24.4s | 81.6 MB | 608.9 MB | sami 4.4s / 24 字 | 1.4 | OK |
| 星瑞混动回本 | 9.6s / 288 | 390,947 B | 18.8s | 84.4 MB | 599.4 MB | sami 6.4s / 32 字 | 1.3 | OK |
| 车位实验室H9 | 9.6s / 288 | 390,364 B | 19.0s | 89.9 MB | 617.5 MB | sami 5.18s / 26 字 | 1.2 | OK |

- 路径：`D:\work\wt_out\009r2\run2\` 下三支 mp4 + `_封面/` + `_frames/` + `_九宫格/` + `_audio/<id>/vo.mp3`
- 成片 SHA256 前 12 位：wish `05e47302f7b8`、xingrui `51ac84d85b5e`、h9 `9073ac7b6852`
- `preflight.py --new`：**3 条｜通过 3｜红 0**（`D:\work\wt_out\009r2\preflight_run2.json`）
- 评审页：`D:\work\wt_out\009r2\review2\评审页.html`（九宫格全部由 MP4 解码重建，含 preflight 校验段）
- 画面可读性：星愿同价牌 7.18 万与 310/410 双卡清晰、结论句不截断；星瑞两条累计成本线在
  3.6 万公里处真实相交、交点标签与三张数字卡同屏可读；H9 沿用 R1 修正后的同一比例尺
  （绘制长宽比 2.6038 vs 真实 2.5658，+1.48%，未压扁），21.2/28.7/29.5/31.2 四个数值
  在过渡帧上连续可读，结论面板未遮挡车身。

## 四、数据核验现状（本轮未重做联网核验）

R2 的授权范围是工程修订，未要求重新联网核验数据，因此五个档位、2026 年 10 月出口榜、
小鹏 S2026M0101V 召回公告与视频号运营数据的结论**沿用 009 报告**，本轮只做两项更正/复核：

1. **更正 009 报告的错误表述**：旧文写「旧版禁用名单 73 行」不准确。旧版同样引用 8 款
   禁用车型；73 是**按子串匹配时被剔除的行数**，改为精确匹配后为 48 行，选题结果不变。
2. **本轮亲验的档位原值**（`_build_data` + `_check` 逐字段，任一不符即停）：
   - 星愿 310km 乘风版 7.18 万 / 纯电动 / 360度全景影像 / CLTC 310；410km 向往版
     7.18 万 / 倒车影像 / CLTC 410（画面统一显示「全景影像」）。
   - 星瑞 东方曜 1.5TD 惊鸿版 9.87 万 / 汽油 / 92号 / WLTC 6.2；i-HEV 凌云版 10.47 万 /
     油电混合 / 92号 / WLTC 3.98；差价 6000 元，每百公里省 16.65 元，交点 36,036 km。
   - 哈弗H9 2.0T 汽油四驱探境版 19.99 万 / 5070×1976 mm / WLTC 10.7；
     2.4m 车位居中每侧 21.2cm，2.6m 为 31.2cm。

仍未解决（与 009 报告一致，未擅自补数据）：出口台账份额列（奇瑞 31.2%、列合计 105.7%、
比亚迪 165,184 vs 165,194）、召回台账 11 个编号只有栏目首页、视频号运营数据本机 0 条、
星愿 360°/540° 与星瑞 WLTC 3.98/4.27 的口径冲突、H9 影像度数口径。

## 五、边界遵守

- 主工作区 `D:\work\副业\ai_-car` 全程未 pull / add / commit / 切分支；009 与 R1 worktree 只读。
- 未运行真实生产、未发布、未改排期、未刷新任何生产台账、未覆盖素材。
- 未安装或升级依赖；未安装 ChartReel；未启动 010。
- 未提交 mp4/png/音频/CSV/数据库/凭据/运营数据；产物全部在 `D:\work\wt_out\009r2*`。
- 未改 main、未合并 PR、未强推、未 stash/reset/clean。
- 不宣布 009 验收完成。

## 六、提交与推送

| 分组 | 提交 | 内容 |
|---|---|---|
| 任务文档 | `f040196` | `任务_AI-CAR-EDITORIAL-009-R2.md` 新建 + `当前任务.md` 指针切 R2（R1 移入历史） |
| 代码 | `870623b` | `core/motion/render.py`、`core/motion/review.py`、`core/editorial/{loader,topics}.py`、`tools/editorial_lab.py`、`tools/selfcheck_isolated.py`、CI `paths` |
| 测试 | `36446ad` | `tests/test_editorial_r2.py`（22 条）+ 两个旧用例文件同步 |
| 报告 | `1b6abee` | 本文件初版 |
| CI 修复 | `27ed595` | `.github/workflows/task-engine-tests.yml` 补装 psutil；`_stop` 断言改为实例字典校验 |

推送：`git push github HEAD:feat/ai-car-2.0-phase1-audit`，`9c15077..1b6abee`、`1b6abee..27ed595` 两次均为普通快进。
推送前用 GitHub API 核对远端 HEAD 与预期一致（分别为 `9c15077`、`1b6abee`）。

## 七、GitHub CI 实况

首推 `1b6abee` 时 4 个 Python 版本**全部红**。本次运行日志接口返回
`403 Must have admin rights to Repository`，拿不到原始日志，于是改用两条可复核路径定位：

1. 注解接口显示失败步是 `Run task engine tests`；
2. 在 Linux 云主机按 CI 同样命令（`python -m unittest discover -s tests`，Python 3.12.11）
   复现，得到**同样两条失败**：
   - `test_stop_event_not_shadow_thread_stop`：`hasattr(s, "_stop")` 在 3.10~3.12 恒为真，
     因为 `threading.Thread` 自带 `_stop()` 方法——**断言写错了**，不是代码错了；
   - `test_sampler_stopped_after_success`：采样线程 `run()` 里 `import psutil` 失败直接返回，
     CI 的 `pip install` 只装了 pillow/numpy，**没装 psutil**，样本数为 0。

修复（`27ed595`）：
- CI 依赖补 `psutil`（渲染采样本来就是产品代码的既有依赖，本机为 7.2.2）；
- 断言改为 `"_stop" not in vars(s)` 且实例上的 `_stop` 不可调用，保留「不许覆盖父类方法」的原意。

修复后在 Linux 云主机以同一命令复跑：**Ran 259 tests, OK**；Windows 本机同样
**Ran 259 tests, OK**（41.6s）。

修复后 CI（`27ed595`，push 与 pull_request 两个事件各一轮）：

| 运行 | 事件 | 3.10 | 3.11 | 3.12 | 3.13 | 结论 |
|---|---|---|---|---|---|---|
| 50300694506 | push | success | success | success | success | 绿 |
| 50300701684 | pull_request | success | success | success | success | 绿 |

本报告在 CI 转绿之后补记，补记提交只改 Markdown、不落在 CI `paths` 里，不会触发新运行；
代码与测试的验证结论以 `27ed595` 的这两轮运行为准。
