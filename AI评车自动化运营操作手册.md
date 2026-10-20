# AI 评车・自动化运营全流程操作手册

> **用途**
>
> ：换电脑后，按本手册从零跑通「懂车帝数据 → 榜单图 → 剪映成片 → 视频号自动发布 / 定时发布」全链路。
> ⚠️ **现行指引（2026-10-20）**：本文为 v1.0 早期链路手册，实际运行以 `流水线/README.md` 为入口、`流水线/00_运营策略/运营铁律与规则.md` 为最高规则（三条铁律：top10 / 0.5s 弹入 / <5条不发；早晚全动画；必勾声明原创+含AI、9s配音、合集、定时上限未来7天）。旧脚本目录 `top_series_poc/`、`auto_draft/` 已迁移废弃，命令示例仅供理解链路。
> **数据铁律**
>
> ：所有销量数据必须来自懂车帝接口（逐条可核验），绝不编造。
> **版本**
>
> ：v1.0（2026-10-13，全链路已实测跑通）
> **适用账号**
>
> ：微信视频号「AI 评车」（视频号 ID sphQHuA4Pvb1Swr）



***

## 0. 全链路总览



```
① 懂车帝 API 拉数据     ② 生成榜单图片        ③ 剪映自动成片         ④ 视频号自动发布

────────────────────────────────────────────────────────────────────────────

curl/脚本抓 rank\_data  → gen\_top\_table.py   → make\_draft\_top.py   → 豆包浏览器+脚本

(免登录, 月度更新)      (HTML→Chrome截图)     (草稿→导出成片)       (上传→填表→定时发表)
```

**前置依赖（一次性安装）**：



| 依赖                    | 用途         | 安装        |
| --------------------- | ---------- | --------- |
| Python 3              | 脚本引擎       | 系统自带或官网安装 |
| Chrome 浏览器            | 无头截图生成榜单图  | 官网下载      |
| 剪映专业版（Mac/Windows）    | 视频成片       | 官网下载      |
| 豆包浏览器                 | 视频号发布 / 定时 | 豆包客户端内置   |
| jianying-editor skill | 剪映自动化接口    | 见 3.1 节   |



***

## 1. 数据获取（懂车帝）

### 1.1 核心接口（已验证免登录可用）



```
GET https://www.dongchedi.com/motor/pc/car/rank\_data

&#x20;   ?month={月份} \&count={条数} \&rank\_data\_type=11 \&new\_energy\_type={0|1|2} \&outter\_detail\_type={级别}
```

### 1.2 参数速查



| 参数                   | 取值                                                        | 含义        |
| -------------------- | --------------------------------------------------------- | --------- |
| `month`              | `202609`（当前月）/ `202608`（上月）/ `500`（近半年）/ `1000`（近一年）      | 数据周期      |
| `count`              | `1~30`                                                    | 榜单条数      |
| `rank_data_type`     | `11`                                                      | 零售量口径（固定） |
| `new_energy_type`    | 不带 = 全部 / `0`燃油 / `1`纯电 / `2`插混                           | 能源类型      |
| `outter_detail_type` | `10,11,12,13,14`=SUV / `0,1,2,3,4,5`= 轿车 / `12`= 中型 SUV 等 | 级别筛选      |

### 1.3 数据核验（重要）

> 发布前必须重跑最新月份并抽查核验：懂车帝每月 10 号左右更新上月数据。
> 核验方法：打开 
>
> [https://www.dongchedi.com/sales/score-xxx](https://www.dongchedi.com/sales/score-xxx)
>
>  对应榜单页，逐条比对车名 + 销量。

**已验证口径**：`rank_data_type=11` 为零售量口径；字段含 `series_name`(车名)、`brand_name`(品牌)、`count`(销量)、`rank`(排名)、`last_rank`(上期排名，算升降)、`min_price/max_price`(价格)、`image`(车型图)。

### 1.4 榜单维度体系（14 模板）

完整维度地图见《懂车帝榜单维度体系与模板设计.md》。快速索引：



| 类别  | 模板       | 说明                                                     |
| --- | -------- | ------------------------------------------------------ |
| 销量系 | T01\~T10 | 燃油 SUV / 轿车 / MPV / 新能源 / 级别 / 价格段 / 厂商 / 品牌 / 累计 / 城市 |
| 评分系 | S01      | 懂车分榜（接口待验证）                                            |
| 热度系 | H01/H02  | 热门车 / 降价车（接口待验证）                                       |
| 对比系 | C01      | 双车参数对比（豪越 L vs 瑞虎 8 PRO）                               |



***

## 2. 生成榜单图片

### 2.1 一条命令出图



```
cd top\_series\_poc

\# 按模板出图（推荐）

python3 gen\_top\_table.py --template T01 --month 202609   # 9月燃油SUV TOP15

python3 gen\_top\_table.py --template T06                  # 8-12万 SUV TOP10（自动本月）

python3 gen\_top\_table.py --template T09                  # 近一年累计榜

\# 手动指定全参数

python3 gen\_top\_table.py --month 202609 --count 15 --level suv --energy 0

\# 横条风格（近一年累计）

python3 gen\_top\_chart.py
```



* 输出：`top_series_poc/out/` 下 `1080x1920` 竖版 JPG

* 依赖：`pip install -r requirements.txt`（标准库 urllib + 系统 Chrome 截图）

### 2.2 双车对比图



```
cd auto\_draft && python3 make\_draft\_v3\_ai.py   # 生成「豪越L vs 瑞虎8PRO」对比视频草稿
```



***

## 3. 剪映自动成片

### 3.1 jianying-editor skill 安装位置

Mac 本机已装：



```
/Users/peace/Library/Application Support/Doubao/Profile 1/.doubao/agent\_mode/workspace/.user\_skills/jianying-editor/
```

**换电脑时**：把该 skill 目录整体复制到新电脑相同位置（或任何 `.user_skills/` 下），

并确保剪映专业版已安装（v5.9+ 支持 `draft_info.json` 架构）。

### 3.2 成片脚本



```
cd auto\_draft

python3 make\_draft\_top.py              # top榜图 → 剪映草稿（10s内竖屏）

python3 make\_draft\_v3\_ai.py            # 双车对比 → 剪映草稿
```

### 3.3 导出成片



* **Windows**：可无头导出 `python3 scripts/auto_exporter.py "草稿名" out.mp4 --res 1080 --fps 60`

* **Mac**：生成草稿后打开剪映专业版 → 手动导出（或用豆包自动化操作剪映 GUI）

导出要求（视频号上传硬性标准）：



* 时长 8 小时内、≤20GB、720p 及以上、码率 ≤10Mbps、MP4/H.264 格式

* 竖屏 1080x1920（短视频最优）

### 3.4 样片参考



```
榜单图生成器/weeks/2026-W42/W42\_D01\_全车型榜.mov   （9s/2.5MB/1080x1920/H.264+AAC，已验证可上传）
```



***

## 4. 视频号自动发布 + 定时发布（核心链路）

> 以下全部基于豆包浏览器（内置浏览器）操作，
>
> **已实测跑通**
>
> （2026-10-13 真实发布成功）。

### 4.1 打开发布页



```
https://channels.weixin.qq.com/platform/post/create
```

> ⚠️ 死路勿试：
>
> `/platform/post/video`
>
> 、
>
> `/platform/content/video`
>
> （空白或「暂时无法使用该功能」）。
> 正确入口：视频号首页右侧橙色「发表视频」按钮 → 表单 URL 就是 
>
> `/platform/post/create`
>
> 。

### 4.2 ⚠️ 关键技术点：wujie 微前端 shadow DOM

视频号后台是 wujie iframe 微前端，**所有表单控件藏在&#x20;**`WUJIE-APP`**&#x20;的 shadowRoot 里**，

普通 DOM 查询 / 浏览器自动化 snapshot /find 全部找不到。必须：



```
const wujie = document.querySelector('WUJIE-APP');

const root = (wujie && wujie.shadowRoot) || document;

// 之后所有查询用 root.querySelector(...)
```

### 4.3 视频上传

上传控件藏在 shadow DOM 里，需要把它移到主文档再调用自动化上传：



```
// 1. 找到 input\[type=file]

const input = root.querySelector('input\[type=file]');

// 2. 移到 document.body 并设 id

document.body.appendChild(input);

input.id = 'jy-upload-input';
```

然后用浏览器的 `bu.upload_file("#jy-upload-input", "/绝对路径/视频.mov")` 上传。

（自动化的 `bu.upload` 无法直接定位 shadow DOM 内的控件，必须走上面两步。）

### 4.4 填写发布表单（JS 注入，注意 React 受控组件）

**描述**（contenteditable div）：用 `document.execCommand('insertText')`，不能用改 textContent：



```
const editor = root.querySelector('.post-desc-box .input-editor');

editor.focus();

const sel = window.getSelection();

const range = document.createRange();

range.selectNodeContents(editor);

sel.removeAllRanges(); sel.addRange(range);

document.execCommand('insertText', false, '你的描述文案');
```

> ⚠️ 关键教训：直接 
>
> `editor.textContent = ...`
>
>  或 JS 模拟 input 事件 
>
> **不会被 React 保存**
>
> ，
> 发布后描述会为空（已实测踩坑）。必须用 execCommand 真实输入。

**短标题**（React 受控 input，16 字以内）：



```
const input = Array.from(root.querySelectorAll('input\[type=text]'))

&#x20; .find(i => (i.placeholder||'').includes('填写短标题'));

const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;

setter.call(input, '9月全车型销量排行榜');

input.dispatchEvent(new Event('input', {bubbles: true}));

input.dispatchEvent(new Event('change', {bubbles: true}));
```

**定时发表**（选「定时」→ 选日期时间）：



* 点击「定时」radio（`input[type=radio]` val=1）

* 点日期控件选日期 + 关闭面板（实测：点日期后点面板外区域生效）

* 时间控件设为目标时间

**添加到合集**：



* 点击合集区「选择合集」→ 下拉展开后点「添加」→ 选「9 月汽车销售榜单」（或推荐合集直接「添加」）

**视频标注**：



* 点击「选择视频标注」→ 下拉展开 → 选「含 AI 生成内容」（AI 生成内容必须标注）

**声明原创**：



* 点「声明原创」→ 弹窗勾选「我已阅读并同意《原创声明须知》和《使用条款》」复选框 → 点「声明原创」确认

### 4.5 点击发表

底部「发表」按钮 → 弹「声明原创的视频有机会获得广告分成」→ 选「声明原创」或「直接发表」

→ 提交 → 自动跳转 `/platform/post/list`（视频管理页）。

**验证发布成功**：列表页第一条出现你的视频 + 「将于 YYYY 年 MM 月 DD 日 HH:MM 发表」+ 描述文字。



***

## 5. 全自动批处理流程（推荐）



```
\# 一键：拉数据 → 出图 → 成片（每周/每月例行）

cd top\_series\_poc

python3 gen\_top\_table.py --template T01 --month 202609    # 生成本月燃油SUV TOP15

python3 gen\_top\_table.py --template T04 --month 202609    # 新能源 TOP15

python3 gen\_top\_table.py --template T09                   # 近一年累计榜

\# ... 根据需要多模板并行

\# 进剪映成片

cd ../auto\_draft && python3 make\_draft\_top.py

\# 豆包浏览器自动发布（见第4节）
```

### 排期建议（账号节奏）



| 时段       | 内容                                 | 频次         |
| -------- | ---------------------------------- | ---------- |
| 每月 10 日后 | 当月各维度销量榜（燃油 / 新能源 / SUV / 轿车 / 品牌） | 3\~5 条 / 月 |
| 每周       | 累计榜、细分榜（价格段 / 城市 / 厂商）             | 1\~2 条 / 周 |
| 不定期      | 双车对比、黑马车型、战报解读                     | 按热点        |

> 定时发布建议：早 8:00 / 晚 18:00~20:00（汽车类目用户活跃时段）。



***

## 5.1 每日汽车热点（半自动 · 已落地）

每日中午自动抓懂车帝热点 → 出图 → 推送用户确认 → 确认后发布视频号。

### 数据链路（新增脚本，与榜单流水线同目录）

| 步骤 | 命令 | 产出 |
| --- | --- | --- |
| ① 抓热点 | `python3 01_数据拉取/fetch_news.py --top 5` | `data/<日期>_hotnews_top5.json`（懂车帝首页资讯流，免登录） |
| ② 出热点卡 | `python3 02_图片生成/hot_news_card.py <json> --top 5` | `02_图片生成/output/<日期>_热点_top5.png`（1080x1440 深紫金风格） |
| ③ 推送确认 | 把标题列表 + 图片展示给用户，等用户确认 | — |
| ④ 成片 | 复用 `make_video.py`（8 秒、无配音、BGM 收藏四首随机） | `03_剪映成片/热点_成片/*.mov` |
| ⑤ 定时发布 | 复用视频号后台流程（含AI标注 + 声明原创 + 定时） | 中午吃饭时段（约 12:00） |

### 已配置的定时任务

- **每日汽车热点抓取**：每天 11:30 自动执行 ①②，并把热点标题 + 卡片图推送给用户确认；
- 用户确认后 → ④⑤ 自动排期发布（约次日 12:00）；
- 用户未确认 → 保留物料包，不发布。

### 数据来源与核验（铁律）

- 只抓 **https://www.dongchedi.com/** 首页资讯流（编辑精选重磅新车/热点对比/行业动态），
  品牌官微（比亚迪/特斯拉/小米战报）内容会被懂车帝资讯流聚合转发，故以懂车帝聚合流为单一权威源；
- 绝不手工编造标题/数据；JSON 中保留原文链接，发布描述可引用链接。



***

## 6. 换电脑迁移清单



1. **复制目录**：整个 `AI评车/` 目录（含 `top_series_poc/`、`auto_draft/`、`榜单图生成器/`、各 .md 文档）

2. **安装依赖**：Python3 + Chrome + 剪映专业版

3. **复制 skill**：`jianying-editor/` 到新电脑 `.user_skills/` 目录

4. **安装豆包**：登录同一账号（浏览器登录态随账号同步）

5. **验证**：跑通 `python3 gen_top_table.py --template T01` 出图 → 剪映成片 → 视频号发布页能上传

6. **（可选）手机联动**：豆包 App 登录同账号，云端同步项目与对话，手机发需求回电脑执行



***

## 7. 常见问题



| 问题            | 原因                           | 解决                                            |
| ------------- | ---------------------------- | --------------------------------------------- |
| 发布后描述为空       | JS 改 textContent 不被 React 识别 | 用 `document.execCommand('insertText')`（4.4 节） |
| 找不到上传控件       | wujie shadow DOM 隔离          | 按 4.3 节移到主文档                                  |
| 短标题报「超过 16 字」 | 超字数                          | 控制在 16 字以内                                    |
| 视频标注选不上       | 下拉展开后未点中                     | 点击字段展开下拉，再点具体选项                               |
| 定时时间没生效       | 日历面板未关闭                      | 点日期后点面板外区域确认                                  |
| 数据过期          | 懂车帝每月 10 号更新                 | 发布前重跑最新 month                                 |



***

## 8. 迭代记录



* **2026-10-13 v1.0**：全链路跑通。视频号发布实测成功（上传 / 描述 / 短标题 / 定时 / 合集 / 标注 / 声明原创）。

  关键沉淀：wujie shadow DOM 技巧、execCommand 描述注入、16 字短标题限制、定时面板确认方式。