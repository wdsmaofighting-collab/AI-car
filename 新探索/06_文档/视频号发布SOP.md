# 视频号发布 SOP · 已验证可自动化的完整流程

> 2026-11-12 首次跑通 ｜ 第一条《8万 一台朗逸一台轩逸》已定时 2026-11-13 07:00 发表成功。
> 本文件是「怎么发」的唯一口径，与《项目铁律》第 24–34 条配套。

---

## 一、环境前提

| 项 | 值 |
|---|---|
| 浏览器 | 豆包 App 内浏览器（`computer_use_tool` 的 `bu` 平面，`aha_browser_use`） |
| 账号 | 已登录「Ai评车」，`channels.weixin.qq.com/platform` 可直开 |
| 发布页 | `https://channels.weixin.qq.com/platform/post/create` |
| 视口 | 实测 399~562 × 931（窄），**表单横向渲染在 x≈664 之外，必须横向滚动才能看到** |
| 输入文件 | 从 `02_参数库\发布清单_本周.csv` 逐条取「视频路径 / 封面路径 / 标题 / 短标题 / 描述」 |

---

## 二、流程（按顺序，每步都要观察结果）

### 1. 打开出版页
```python
bu.navigate("https://channels.weixin.qq.com/platform/post/create")
bu.wait_for_load(timeout=20)   # 加载慢，等 3s 再看
```

### 2. 上传视频 —— **关键突破，别走弯路**
页面用的是微信自研组件，**`input[type=file]` 在 shadow DOM 里**，`bu.upload_file('input[type="file"]')` 匹配不到；
点上传按钮也不会在 DOM 里生成 input，main 桌面上也不弹系统文件框（试过 cu 截屏确认）。
正解：遍历 shadow root 拿到那个 input，再用 CDP 直接灌文件。

```python
V = r"D:\work\副业\ai_-car\新探索\04_成片\本周_2026-11-13至11-15\2026-11-13_0700_A_大众朗逸对日产轩逸_8s.mp4"
expr = ("(()=>{let el=null;const walk=r=>{for(const e of r.querySelectorAll('*')){"
        "if(e.tagName==='INPUT'&&e.type==='file')el=e;if(e.shadowRoot)walk(e.shadowRoot);}};"
        "walk(document);return el;})()")
r  = bu.cdp("Runtime.evaluate", expression=expr, returnByValue=False)
oid = r["result"]["objectId"]                     # 注意：objectId 在 r["result"]，不是 r["result"]["result"]
bu.cdp("DOM.setFileInputFiles", files=[V], objectId=oid)
```
成功标志：页面出现视频缩略图 + 播放进度条 + 「删除」按钮。

### 3. 填描述（contenteditable，不是 textarea）
```python
# 聚焦 input-editor 后必须走 CDP 输入，直接赋 innerText 不触发 Vue 的 input 事件
bu.js("...el.focus()...")                          # 遍历 shadow 找 isContentEditable 元素
bu.cdp("Input.insertText", text=描述)               # 支持 \n 换行
```
描述填进去后，话题会被自动识别成独立 chip（`#大众` `#日产` …），不用另加。

### 4. 填短标题
```python
bu.type("n135", 短标题)     # ref 每次重新 snapshot 取，别复用旧 ref
```

### 5. 勾原创声明 —— **有二级弹层**
点原创 checkbox → 弹出「原创权益」浮层 → **必须先勾「我已阅读并同意《原创声明须知》和《使用条款》」**，
否则右侧「声明原创」按钮是灰的，点了不生效。
```python
bu.click(原创checkbox_ref)      # 或坐标
bu.click_xy(149, 536)           # 勾同意（562 宽视口下的实测坐标）
bu.click_xy(938, 622)           # 「声明原创」
```
成功标志：浮层关闭，checkbox 保持 `[checked]`。

### 6. 选视频标注（含 AI 生成）
点「选择视频标注」→ 浮层选项：无需标注 / **含AI生成内容** / 虚构剧情 / 个人观点 / 营销广告 / 自行拍摄。
```python
bu.click("n205")     # 打开
bu.click("n276")     # 含AI生成内容
```
成功标志：该字段显示「含AI生成内容」。

### 7. 设定时发表（07:00 / 11:00 / 19:00）
先点「定时」radio → 出现「发表时间」（默认当前+若干，实测给的是 02:00）→ 点它开日历 → 选中日期 →
点底部「时间」输入框 → `ctrl+a` + `Input.insertText("07:00")` + Enter → **点面板外空白处**让值回写。

```python
bu.click(定时radio_ref)
bu.click_xy(623, 579)                    # 点「发表时间」显示框，弹出日历
bu.click_xy(561, 954)                    # 点底部时间输入框
bu.hotkey("ctrl", "a")
bu.cdp("Input.insertText", text="07:00")
bu.press_key("Enter")
bu.click_xy(200, 60)                     # 点面板外，值回写为 2026-11-13 07:00
```
坑：点 (500,200) 会误开「添加到合集」下拉（里面有历史合集），**关掉即可，绝不能选**。

### 8. 逐项核对再发
| 字段 | 期望 |
|---|---|
| 短标题 | 6~16 字，无标点 |
| 位置 | 北京市（默认，可不改） |
| 添加到合集 | **空**（铁律 30） |
| 链接 / 活动 | 空 / 不参与活动 |
| 定时发表 | 已选，时间 = 目标时点 |
| 声明原创 | `[checked]` |
| 视频标注 | 含AI生成内容 |

### 9. 怀疑布局错乱时 —— 横向滚动定位
窄视口下表单在 x≈664~980，看不到右侧字段。用滚动容器摆位：
```python
js = """(()=>{let sc=null;const walk=r=>{for(const e of r.querySelectorAll('*')){let s;
try{s=getComputedStyle(e);}catch(_){s=null;}
if(s&&(s.overflowY==='auto'||s.overflowY==='scroll')&&e.scrollHeight>e.clientHeight+30)sc=e;
if(e.shadowRoot)walk(e.shadowRoot);}};walk(document);
sc.scrollLeft=470; sc.scrollTop=620; return 'ok';})()"""
bu.js(js)
```
`app-body` 容器实测 `scrollWidth 1169 / clientWidth 554 / scrollHeight 1641`。
别用 `Emulation.setDeviceMetricsOverride` 放大视口——页面会按新宽度重排但截图仍是物理视口，反而更乱。

### 10. 提交
```python
bu.click_xy(815, 891)   # 「发表」按钮
```
成功标志：URL 跳到 `/platform/post/list`，右上角 toast「已发表」，
列表首条显示「将于 2026年11月13日 07:00 发表」。

---

## 三、实测耗时

| 阶段 | 首次（边试边摸路） | 已知路径预估 |
|---|---|---|
| 传视频 → 预览出现 | ~20 s | ~20 s |
| 描述 + 短标题 | ~15 s | ~10 s |
| 原创（含二级弹层） | ~40 s | ~15 s |
| 视频标注 | ~10 s | ~8 s |
| 定时 | ~90 s（坐标试错） | ~15 s |
| 提交 → 已发表 | ~10 s | ~10 s |
| **合计** | **约 12 分钟**（含反复截图定位） | **约 2 分钟/条** |

9 条按已知路径跑，预计 20 分钟内可全部排完。

---

## 四、失败路径（已证实走不通，别再试）

- `bu.upload_file('input[type="file"]', path)` → `file input selector did not match`
- 点上传按钮（ref 或坐标）→ 只拿到焦点，DOM 不生成 input，main 桌面也无系统文件框
- `document.querySelectorAll('input')` → 0（全在 shadow DOM）
- 直接给 `input.value` 赋值 → Vue 不认，时间框仍是旧值
- `Emulation.setDeviceMetricsOverride` 放大视口 → 截图不跟随，操作坐标失准

## 五、待补

- 封面：发布页默认取视频首帧生成 3:4 预览图，**本次未单独上传「中间帧封面」**。
  若要在信息流用 4.0s 中间帧封面，需在「封面预览 → 编辑」里上传 `_封面\*.png`。
  注意视频号封面展示比例是 **3:4**，直接传 1080×1920 会上下被裁，标题与右下水印有被切风险。
- 一次跑多条时的批量脚本：目前仍是逐条 GUI 操作，未封成一次性脚本（受限于 `bu` 只能在 `computer_use_tool` 内调用）。
