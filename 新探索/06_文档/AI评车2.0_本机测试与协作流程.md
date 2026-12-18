# AI评车 2.0 本机测试与协作流程

本文用于在 Windows 本机验证开发分支。当前阶段只测试任务引擎和生产编排，不自动刷新数据、不修改排期、不发布视频号。

## 1. 更新开发分支

在 PowerShell 7 中执行：

```powershell
Set-Location 'D:\work\副业\ai_-car'
git status --short
git fetch origin
git switch feat/ai-car-2.0-phase1-audit
git pull --ff-only origin feat/ai-car-2.0-phase1-audit
```

如果 `git status --short` 显示有本地修改，先自行提交或备份，不要直接覆盖。

## 2. 确认 Python 环境

当前机器的 Python 3.13.18 位于项目 `.venv`，其基础解释器曾指向豆包沙箱目录。先检查：

```powershell
$py = (Resolve-Path '.\.venv\Scripts\python.exe').Path
& $py --version
Get-Content '.\.venv\pyvenv.cfg'
& $py -m pip --version
```

如果 Python 无法启动，先停止，不要反复安装包或删除旧环境。应先安装独立的 Python 3.13.x，再重建 venv。重建前保留旧环境目录作为备份。

## 3. 第一轮：不生成素材的代码测试

```powershell
Set-Location 'D:\work\副业\ai_-car\新探索\05_脚本'
$py = 'D:\work\副业\ai_-car\.venv\Scripts\python.exe'

& $py -m compileall -q core\tasks core\workflow core\evidence tools\taskctl.py tools\run_content_task.py tools\run_week_task.py
if ($LASTEXITCODE -ne 0) { throw 'compileall 失败' }

& $py -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw 'unittest 失败' }
```

记录 Python 版本、失败测试名称和完整 traceback。测试失败时不要继续真实生产。

## 4. 第二轮：单条 dry-run

必须使用已经批准、且确实存在的排期 CSV 和其中真实存在的 key。不要为了测试而临时改写正式排期。

```powershell
& $py tools\run_content_task.py --week '实际台账对应的周标签' --key '台账中的真实key'
```

此命令默认只检查，不生成图片或视频。确认输出中的形态、台账路径、素材路径和检查问题符合预期。

## 5. 第三轮：单条真实生产（需人工决定）

只有在前两轮通过、确认目标条目和输出目录正确、并确认不会覆盖不应复用的历史素材后，才执行：

```powershell
& $py tools\run_content_task.py --week '实际台账对应的周标签' --key '台账中的真实key' --run
```

先观察一条的成图、配音、视频和预检结果。不要并行运行多个生产任务；本机只有 8 GB 内存。

## 6. 第四轮：整周 dry-run，再决定是否整周生产

```powershell
& $py tools\run_week_task.py --week '实际台账对应的周标签'
```

必须先确认 21 条、7 天、每天 3 个时点、文件名和路径检查均符合台账。整周真实生产需要另行确认，不能把 dry-run 通过等同于生产验收。

## 7. 测试报告提交规则

建议每次测试新增一份报告：

`新探索/06_文档/本机测试报告/本机回归_YYYY-MM-DD_HH-mm.md`

报告至少包含：

- 测试分支、commit SHA、测试日期和 Windows 版本
- Python 版本、ffmpeg/ffprobe 版本
- 执行的命令及每条命令的退出码
- compileall / unittest 的通过数、失败数
- dry-run 使用的台账文件名和 key（不需要复制台账内容）
- 如执行真实生产：生成的产物相对路径、预检结果、人工观察到的问题
- 完整错误摘要和 traceback（先脱敏）

不要提交以下内容：账号密码、Cookie、token、剪映/豆包登录配置、设备标识、个人目录中的敏感文件、原始浏览器日志、完整环境变量转储、未获授权的个人数据。测试报告不要包含任何凭据；必要时用 `[已脱敏]` 替代。

## 8. 豆包 / DeepSeek 辅助测试的边界

可以让它们解释报错、检查测试报告、提出复现步骤；但应要求它们：
- 不修改正式排期、参数库和素材库；
- 不自动删除或覆盖已有成图/视频；
- 不执行发布；
- 不绕过 preflight、人工闸门或任务租约；
- 只把建议和测试结果写入本机测试报告，由项目维护者审查后再改代码。

## 9. 问题归因

- Python 无法启动、缺包、路径不存在、字体/BGM/ffmpeg 缺失：优先归为环境问题。
- 同一环境下稳定复现的异常、断言失败、任务状态错误、错误覆盖文件：优先归为代码问题。
- 数据源不可达、登录失效、接口限流：归为外部服务或账号状态问题。
- 无法确定时，保留原始错误信息，不要先改代码“试到能跑”。

## 10. 当前安全边界

本阶段工作流只生产并预检，不自动刷新数据、不修改排期、不发布。发布仍走项目既有授权与预检流程。任何真实生产前，先确认期次、台账和输出目录。
