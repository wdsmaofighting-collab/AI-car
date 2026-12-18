# AI-CAR-VISUAL-COPY-004：相对路径输出与全量回归稳定性复验

## 任务状态
当前任务。基线为本任务入口更新后的分支 HEAD。执行前先拉取最新代码并记录 HEAD。

## 目标
复验 003 报告提出的路径泄露风险修复，并对全量测试偶发失败进行可追溯复测。

## 分工
- ChatGPT：实现与修复代码、维护任务入口。
- 豆包：只做独立 detached worktree 测试、变异验证、问题复现和报告；不得修改源代码或测试代码。
- 用户：通知豆包拉取最新分支并执行当前任务。

## 测试步骤
1. 在仓库外创建独立 detached worktree；先阅读 AGENTS.md、脚本 README、本任务。
2. 运行：
   `python -m unittest discover -s "新探索/05_脚本/tests" -p "test_editorial_visual_plan.py" -v`
   `python -m unittest discover -s "新探索/05_脚本/tests" -p "test_editorial_visual_assets.py" -v`
3. 检查 visual_plan 返回的每个素材 path 均为相对路径；检查 plan 的 repr/JSON 序列化结果不包含临时素材根目录或 manifest 绝对路径。
4. 验证混合主体场景：一个主体素材齐全、另一个主体缺素材时，单体 ready 状态正确且顶层 ready=false。
5. 做至少两项变异：恢复绝对路径输出时新增路径测试必须失败；强制顶层 ready=true 时混合主体测试必须失败。每项在临时副本中执行。
6. 运行全量 unittest 至少 3 轮。每轮完整保留 stdout/stderr 到独立日志文件，不得只保留 tail；建议使用 PowerShell：
   `python -m unittest discover -s "新探索/05_脚本/tests" -v *> full-run-01.log`
   后续轮次依次命名 full-run-02.log、full-run-03.log。若失败，立即保留完整日志、记录失败用例名与 traceback，并单独重跑失败用例；不得删除失败记录。
7. 运行 compileall，记录退出码。
8. 检查 worktree 测试后干净；报告不得包含个人绝对路径、用户名或凭据。

## 报告
只新增 `新探索/06_文档/本机测试报告/AI-CAR-VISUAL-COPY-004.md`。
报告记录环境、基线 SHA、命令、每轮全量结果、完整失败用例/traceback（如有，须脱敏）、变异结果、compileall、worktree 状态。

## 严格禁止
- 不修改源代码、测试代码、规范或任务文件。
- 不下载、采集或提交车型素材。
- 不运行 editorial_lab 真实生产、samples、--run、数据刷新、视频渲染或平台发布。
- 不覆盖009-R2评审素材，不启动010。
- 不 stash、reset、clean、force push；不合并 main；不创建或合并 PR。
