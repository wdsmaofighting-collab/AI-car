# 当前任务：F7、F9–F13 生产安全边界审查与修复

- 任务编号：AI-CAR-PROD-SAFETY-004
- 状态：READY
- 目标分支：feat/ai-car-2.0-phase1-audit
- 执行基线：执行时读取远端最新 HEAD 并固定 SHA
- 本机目录：D:\work\副业\ai_-car
- 任务类型：代码审查、有限范围修复、回归测试、Windows 隔离验证
- 代码修改授权：已授权，仅限本任务列出的 F7、F9–F13 及其必要测试
- GitHub 推送授权：允许推送本任务相关代码/测试及一份报告到目标开发分支
- 真实生产、数据刷新、排期修改、素材覆盖、发布、合并 main：均未授权

## 安全隔离

1. 先记录主工作区 status/branch/remotes；主工作区已知有用户未提交改动。
2. 禁止在主工作区 checkout/pull/reset/clean/stash/覆盖任何文件。
3. 核实 github remote 指向 GitHub、origin 指向 Gitee（不要假定）。
4. 使用仓库外全新 detached worktree，固定远端 HEAD；目录存在则换新路径，不覆盖未知目录。
5. 不运行 --run，不刷新数据，不修改排期，不触碰真实 PNG/MP4/音频素材，不发布。
6. 仅修改本任务风险对应代码和测试；不扩大范围。
7. 所有危险删除行为必须 fail closed；不得以文件大小/文件名作为删除用户素材的充分依据。

## 风险与修复目标

### F7：排期快照变化后缺少安全迁移通道

审查当前 schedule SHA 不匹配时任务如何恢复。不得静默接受新 CSV，也不得把旧步骤产物与新排期混用。
- 明确任务快照的不可变性。
- 如果需要迁移，设计显式人工确认/新任务 ID 的安全路径；旧任务不能原地改变其 schedule snapshot。
- 增加 CSV 执行中变化、恢复时变化、明确新任务重建等测试。

### F9：产物路径依赖 CAR_PERIOD / CAR_WEEK 全局配置

审查任务创建后，路径是否可能因环境变量/配置变化而指向不同目录。
- 任务创建时固定绝对输出根目录/期次/周目录并持久化。
- 执行与恢复均使用任务 payload 的固定路径，不重新读取可变全局配置来决定产物位置。
- 对路径穿越、根目录漂移、环境变量变化增加测试。
- 兼容旧任务：缺少固定路径时必须转人工或提供显式迁移，不可猜测。

### F10：生产可能改写受 Git 跟踪的 _preflight.json

审查 preflight.py 对 _preflight.json 的读写行为及仓库跟踪状态。
- 生产质量报告应写入任务专属 runtime/report 路径，或使用不会污染 Git 工作区的安全路径。
- 禁止覆盖用户现有/已跟踪的报告文件。
- 增加测试证明运行路径不会修改 tracked 文件；不得运行真实预检生产命令来验证。

### F11：失败时按文件名删除小于 1MB 的中间 MP4

这是高风险数据丢失点。
- 删除基于大小/文件名的自动清理逻辑。
- 任何可能属于用户/其他任务的文件一律保留并转 needs_human。
- 如确需清理，只能删除本次执行创建且有明确 task_id + step_id + 唯一临时路径 + 文件身份/哈希登记证明的文件；即便如此，优先保留并报告，不主动清理。
- 测试小文件、旧文件、并发任务文件全部不会被删除。

### F12：ensure_step 忽略 input 变化

审查步骤幂等键目前只基于 task_id/step_name/version，input_json 是否会被忽略。
- 将规范化输入摘要纳入步骤身份或在已有步骤 input 变化时明确拒绝继续。
- 不允许相同 task_id/step_name 静默使用旧 output 处理新 input。
- 对字典 key 顺序、嵌套输入变化、旧数据库兼容、恢复场景增加测试。

### F13：preflight 超时对机械硬盘环境偏紧

审查 300 秒固定 timeout 的合理性。
- 使用可配置超时，默认值结合机械硬盘/低内存环境提供足够余量。
- 超时应转换为明确的可恢复人工闸门/失败状态，保留 stdout/stderr 和任务现场。
- 不得无上限等待；需有上限和清晰诊断。
- 增加 subprocess timeout 模拟测试，不执行真实预检。

## 测试要求

- 新增 F7、F9、F10、F11、F12、F13 针对性回归测试。
- 既有 34 项测试全部保留并通过。
- compileall、unittest 原始命令、三个 CLI --help 退出码逐项记录。
- 至少验证 SQLite 旧库迁移兼容；如需 schema 变更，版本递增且迁移幂等。
- 禁止 monkey patch 掩盖失败、跳过测试、降低断言。

## 验证命令

在隔离 worktree 的 新探索/05_脚本：
- python -m compileall -q core/tasks core/workflow core/evidence tools/taskctl.py tools/run_content_task.py tools/run_week_task.py
- python -m unittest discover -s tests -v
- python tools/taskctl.py --help
- python tools/run_content_task.py --help
- python tools/run_week_task.py --help

报告必须明确区分本机真实执行、CI 执行和静态审查，不得混为一谈。

## 提交与报告

- 代码和测试按逻辑提交；报告单独提交。
- 报告路径：新探索/06_文档/本机测试报告/F7-F13生产安全审查_YYYY-MM-DD_HH-mm.md
- 只暂存本任务相关文件，逐项核查 git diff --cached。
- 推送 feat/ai-car-2.0-phase1-audit，禁止 force push。
- 不合并 PR、不改 main、不修改 PR 状态。
- worktree 仅可在确认本任务创建且干净后移除。

## 完成标准

每个风险均有代码修复 + 回归测试，或明确阻塞原因；全部既有与新增测试通过；报告含基线 SHA、修改文件、迁移策略、命令退出码、遗留风险和提交 SHA；远端分支推送成功。
