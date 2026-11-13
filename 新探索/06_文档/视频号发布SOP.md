# 视频号发布 SOP（v3 · 2026-11-13 实测版）

> v1 写于 2026-11-12（首条跑通）；v2 是同日批量排 4 条的真实路径；v3 加入封面卡（第九节）。
> 与《项目铁律》第 24–34、45 条配套；**第 45 条（单条 15 分钟熔断）优先于本文件所有「重试、恢复」建议**。
> 实战结论：正常路径 **2 cell / 20~25 秒一条（另加核验约 30 秒）**；故障条不要死磕，按第 45 条停。
> **上传前必读第九节**：只用 `_发布版\` 里带片头封面卡的文件；直接传 `_8s.mp4`，平台会截出空白封面。

---

## 一、环境前提

| 项 | 值 |
|---|---|
| 浏览器 | 豆包 App 内浏览器，`computer_use_tool` 的 `bu` 平面（`aha_browser_use`） |
| 发布页 | `https://channels.weixin.qq.com/platform/post/create` |
| 列表页 | `https://channels.weixin.qq.com/platform/post/list`（**唯一验收口径**） |
| 视口 | 915×931（坐标换算按此，换设备必须重测） |
| 封面 | `_封面\*_封面.png`，第 **6.0** 秒帧，1080×1920；`*_封面3x4.png` 为 1080×1440 |
| 文案来源 | `02_参数库\发布清单_本周.csv`（13 字段，机读）；人读版 `06_文档\发布清单_本周_*.md` |

---

## 二、页面结构（先懂这个，后面全顺）

- 页面是 **wujie 微前端**，所有表单在 `wujie-app.shadowRoot` 里，shadow 深度 1。
- `document.body.innerText` 只有 12 字符，`bu.get_page_text()` / `bu.snapshot()` 拿不到表单内容 —— **只能走 `bu.js()` 递归 shadow + `bu.screenshot()` 看布局**。
- 表单横向落在 `x≈664~980`，纵向内容高 1641、视口 931，**必须先滚到底**才能看到定时/原创/标注/发表。
- 滚动容器：`overflowY:auto|scroll && scrollHeight > clientHeight+30` 的第一个元素。

通用遍历器（下面每段都复用）：

```js
const walk = (r, fn) => { for (const e of r.querySelectorAll('*')) { if (fn(e)) return e;
  if (e.shadowRoot) { const g = walk(e.shadowRoot, fn); if (g) return g; } } return null; };
```

---

## 三、Cell 1：上传

```python
bu.navigate("https://channels.weixin.qq.com/platform/post/create")
bu.wait_for_load(timeout=20)
```

**① 等 file input 出现再动它。** 页面刚 load 完时 input 可能还没渲染，先轮询 `input[type=file]` 计数为 1（最多 12 次 × 1s）。

**② 把 input 移出 shadow 再 upload。**（v2 关键简化，不用 CDP `DOM.setFileInputFiles`）

```js
// 找到 input 后搬进 body 并赋 id
document.body.appendChild(inp); inp.id = 'jy-up';
inp.style.cssText = 'position:fixed;left:0;top:0;width:10px;height:10px;opacity:0';
```

```python
print(bu.js(MOVE))                      # 期望 'MOVED'
bu.upload_file("#jy-up", V)             # V = 04_成片\...\*_8s.mp4 全路径
```

**③ 就绪判据只有一个：`视频描述` + `删除` 同时出现。**

```js
return (t.indexOf('视频描述') >= 0 && t.indexOf('删除') >= 0) ? '1' : '0';
```

> 别用「更换封面」判断 —— 页面上没有这段文字，用了会白等到超时（v1 踩过，白等 112 秒）。

轮询 6s × 10 次即可，命中通常 6~12 秒。

---

## 四、Cell 2：文案 + 定时 + 声明 + 提交（一条一次搞定）

### 4.1 写描述（contenteditable）

```js
const ed = walk(document, e => e.isContentEditable); ed.focus();
document.execCommand('insertText', false, TEXT);
```

`execCommand` 比 `Input.insertText` 更稳（不用管 IME、不用点准光标）。校验 `ed.textContent.length`。

### 4.2 写短标题（input）

`HTMLInputElement.prototype.value` 原型 setter + `input`/`change` 事件，直接赋值 Vue 不认。

### 4.3 滚到底 + 选「定时」

```js
// 滚到底
sc[0].scrollTop = sc[0].scrollHeight;
// radio[0]=不定时 radio[1]=定时
if (!rs[1].checked) rs[1].click();
```

**注意**：滚到底后 `scrollTop` 实测 609 或 718，**不固定**（描述长短不同）→ 后面所有点击一律动态读 rect，禁止硬编码。

### 4.4 设发表时间（两个坑）

**坑 A：硬编码坐标会失效。** 一律读 rect 再点：

```js
const el = walk(document, e => e.tagName === 'INPUT' && (e.placeholder||'').indexOf('请选择发表时间') >= 0);
const r = el.getBoundingClientRect();   // 实测 [664,517,316,20]
```

> 小时/分钟列表是 `<ol><li>`（24/60 项），但本环境 `getBoundingClientRect()` **恒为 0×0 不布局**，v1 手册的 ol/li DOM 派发在这里用不了，别再试。

**坑 B：日历默认挂在「今天」。** 跨天排片（凌晨排明天的）会停在当前日，只改时分 = 把明天内容排到今天。
→ 读回显后**先比对日期**，不对就点目标日期格：

```js
// 只认叶子节点、且在日历区（x>600, 450<y<900, 10<width<80）
if (e.children.length === 0 && t === '14') ...
```

然后点底部「时间」输入框（`placeholder*='请选择时间'`，实测 `[751,860,98,34]`）：

```python
bu.click_xy(...)                 # 点它
bu.hotkey("ctrl", "a")
bu.cdp("Input.insertText", text="07:00")
bu.press_key("Enter")
bu.click_xy(400, 300)            # 点左侧预览区空白关闭面板（安全区）
```

**回显必须读到 `2026-11-14 07:00` 这种完整值才算成。**

### 4.5 原创（三级弹层，全走 DOM）

```js
// ① 主 checkbox：第 0 个 offsetParent!==null 的
// ② 弹窗里同意条款：第 1 个可见 checkbox
// ③ 按钮文本精确为「声明原创」（同层还有 取消/保存草稿/手机预览/发表，点错就是没声明）
```

### 4.6 AI 标注（下拉，不是 checkbox）

- **必须找叶子节点**：`children.length===0 && text==='选择视频标注'`（实测 `[666,700,84,18]`，点中心 `(773,761)`）。
  找父容器会拿到 `DIV.finder-page PostCreate`，rect 是整屏 `[0,0,915,931]`，点了没反应。
- 展开后选项「含AI生成内容」实测 `[666,787,310,20]`，点中心 `(897,856)`。
- 选中后该行文本本身变成「含AI生成内容」→ 以此验证。

### 4.7 提交

```js
const t = btns.find(b => b.offsetParent !== null && b.textContent.trim() === '发表');
t.click();
```

**提交后不要立刻 `navigate`** —— 这是页面卡死的主要触发点（见 §六）。先 `time.sleep(8)` 再读 `current_tab()`，URL 自己变了就走；没变才轻量跳一次。

---

## 五、核验（唯一标准）

```python
bu.navigate("https://channels.weixin.qq.com/platform/post/list")
```

- 读条目自身文本 `/将于20\d\d年\d\d月\d\d日 \d\d:\d\d发表/`，首条即本次；
- 交叉验证「视频(N)」计数：每成功一条 +1（本轮起点 120 → 121）；
- **表单回显不可信**（v1 记过「回显 08:00、实际提交 15:00」）。

---

## 六、故障与熔断（第 45 条铁律）

### 6.1 卡死特征

提交后 `bu.js` / `bu.cdp` / `bu.screenshot` 同时报 `GAC pipe read timed out`，
随后 `another page operation is already running`，`bu.list_tabs()` 仍返回 `status: Ready`（**不能据此判断页面可用**）。

### 6.2 熔断规则（硬性）

| 条件 | 动作 |
|---|---|
| 单条从打开发布页起 ≥ 15 分钟 | 停，等你决策 |
| `GAC pipe read timed out` 连续 2 次 | 停，不试第 3 次 |
| `another page operation is already running` | 停，说明有挂起的页面操作 |
| `page did not become ready` 连续 2 次 | 停 |

停止后只输出：卡在哪一步、已确认什么、需要你做什么（通常一句「请刷新页面」），**并改用文字直接告诉你**（`interaction_request_action` 走同一通道，页面卡死时它也会超时，v1 因此没送达）。

### 6.3 已证实走不通（别再试）

- `bu.upload_file('input[type="file"]')` → `file input selector did not match`（input 在 shadow 内）
- 点上传按钮（ref 或坐标）→ 不生成 input，桌面也无系统文件框
- 直接赋 `input.value` → Vue 不认，时间框保持旧值
- `Emulation.setDeviceMetricsOverride` 放大视口 → 截图不跟随、坐标失准
- ol/li DOM 派发小时分钟 → 列表 rect 恒 0×0
- 页面卡死后 `navigate` / `switch_tab` / `cdp Page.navigate` → 全部超时

---

## 七、耗时基准（2026-11-13 实测）

| 条目 | 浏览器调用次数 | 说明 |
|---|---|---|
| 第 2 条（首次走 v2） | 18 | 含 NO_INPUT、PROBE、ol/li 试错 |
| 第 3 条 | 12 | 上传判据写错白等 220s + 坐标硬编码返工 |
| 第 4 条（路径成熟） | **4** | 约 2~3 分钟，正常水位 |
| 第 4 条卡死善后 | 7 次调用 + 73 分钟等待 | **反例，按第 45 条应在第 2 次超时即停** |

目标水位：**2 cell / 条、≤3 分钟 / 条、批量 5 条 ≤15 分钟**。

---

## 八、发布前自检清单

| 字段 | 期望 |
|---|---|
| 视频 | 上传的是 `_发布版\` 里带片头封面卡的文件（见第九节），不是原始 `_8s.mp4` |
| 封面 | 片头 0.3s 为 1080×1440 中央构图卡片；列表缩略图应是完整封面，不是空白/半个车顶 |
| 描述 | 8~10 话题，含前五车品牌 |
| 短标题 | 6~16 字，无标点 |
| 定时发表 | 已选，值 = 目标时点**且日期正确** |
| 声明原创 | `[checked]`，弹层已关 |
| 视频标注 | 含AI生成内容 |
| 添加到合集 | **空**（铁律 30，永久不加） |
| 位置 / 链接 / 活动 | 北京市 / 空 / 不参与活动 |

---

## 九、封面准备与片头封面卡（上传前必做）

**病根**：视频号不读 mp4 内嵌 cover art，它从**片头画面**截 3:4 封面卡。而 8 秒动画从空白起笔（实测第 0 帧纯色 10KB，正常帧 530KB），直接上传 `_8s.mp4` 截出来就是空白或只剩半个车顶。

**三步，缺一步就出问题：**

1. 取第 6.0 秒帧（铁律 28）

```bat
python 05_脚本\make_covers.py --time 6.0 --also-3x4
```

产出 `_封面\<stem>_封面.png`（1080×1920）与 `<stem>_封面3x4.png`（1080×1440，整图缩放居中、两侧象牙底）。

2. 生成片头封面卡 + 发布版

```bat
python 05_脚本\make_video_cover.py                       # 全量
python 05_脚本\make_video_cover.py --only 2026-11-15_1900
```

做法：3:4 版上下各补 240px 象牙底 `#F4F2ED` → 1080×1920 卡片 → 替换成片前 **0.3s**（动画在该区间本就没有信息，替换不损内容）→ 输出到 `<成片目录>\_发布版\` 同名文件。

3. 验收（必须做，两道）

```bat
ffprobe _发布版\x.mp4     →  width=1080  height=1920  nb_frames=240  duration=8.000000
ffmpeg -ss 0 -i _发布版\x.mp4 -vf crop=1080:1440:0:240 -frames:v 1 check.png
```

`check.png` 必须等于 `_封面3x4.png`：标题、双车/三车、参数、胜负、水印全在，没有切边。

**硬约束：**

- 片头卡固定 0.3s（配音 `LEAD=0.25`，卡要在开口前结束）
- 总时长仍 **8.000s / 240 帧**，音频 `-c:a copy` 不重编码
- 卡片所有关键信息必须落在中央 **1440 高度**内，否则平台居中裁切会切掉标题或胜负行
- 上传只用 `_发布版\` 的文件

> 2026-11-13 手动发布验证通过（用户实机确认），列为铁律 28 的组成部分。
