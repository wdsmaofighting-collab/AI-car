# 本机回归测试报告目录

每次本机测试新增一份 Markdown 报告，文件名建议：

`本机回归_YYYY-MM-DD_HH-mm.md`

复制以下模板填写。不要把账号凭据、Cookie、token、剪映/豆包配置、设备标识或未经脱敏的原始日志写入 Git。

---

## 测试基本信息

- 测试时间：
- Git 分支：
- Git commit SHA：
- Windows 版本：
- PowerShell 版本：
- Python 版本：
- FFmpeg 版本：
- FFprobe 版本：

## 测试环境检查

| 检查项 | 结果 | 备注 |
|---|---|---|
| Python 虚拟环境可启动 | PASS / FAIL | |
| Pillow / numpy / requests / websockets | PASS / FAIL | |
| FFmpeg / FFprobe | PASS / FAIL | |
| 中文字体 | PASS / FAIL | |
| BGM 路径 | PASS / FAIL / N/A | |
| 剪映/SAMI 环境 | PASS / FAIL / N/A | |

## 自动测试

| 命令/测试 | 退出码 | 结果 | 备注 |
|---|---:|---|---|
| compileall | | PASS / FAIL | |
| unittest | | PASS / FAIL | 通过数：；失败数： |

失败时粘贴脱敏后的完整 traceback。

## 单条 dry-run

- 使用台账文件名：
- 内容 key：
- 退出码：
- 检查结果：
- 是否发现异常：

## 单条真实生产（如执行）

- 是否执行：
- 产物相对路径：
- 成图检查：
- 配音检查：
- 视频检查：
- preflight 结果：
- 人工观察问题：

## 整周 dry-run（如执行）

- 是否执行：
- 台账 21 条校验：
- 日期与时点校验：
- 文件名与路径校验：
- 插件检查：
- 其他异常：

## 问题归类

- [ ] 代码问题
- [ ] 本机环境问题
- [ ] 外部数据源/网络问题
- [ ] 登录态/账号问题
- [ ] 尚无法判断

## 复现步骤与脱敏日志

（写清楚执行命令、实际现象、预期现象；不要粘贴密钥、Cookie 或完整个人环境变量。）

## 测试结论

- [ ] 通过
- [ ] 有条件通过
- [ ] 不通过
- [ ] 因环境问题无法完成

补充说明：
