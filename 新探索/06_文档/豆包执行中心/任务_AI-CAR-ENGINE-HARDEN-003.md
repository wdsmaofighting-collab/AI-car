# 当前任务：F2–F6 任务引擎可靠性修复

- 任务编号：AI-CAR-ENGINE-HARDEN-003
- 状态：READY
- 目标分支：feat/ai-car-2.0-phase1-audit
- 执行基线：执行时读取 GitHub 远端分支最新 HEAD SHA，并固定该 SHA
- 本机项目目录：D:\work\副业\ai_-car
- 任务类型：代码审查、可靠性修复、自动化测试、Windows 回归
- 代码修改授权：已授权，仅限本任务列出的 F2–F6 风险及必要测试
- GitHub 推送授权：允许推送本任务修改的代码/测试文件和一份报告；只推送目标开发分支
- 真实生产授权：无
- 数据刷新/排期修改/素材覆盖授权：无
- 平台发布授权：无
- PR 合并 / main 修改授权：无

## 背景

F1/F8 已通过 Windows 验证（15/15 unittest，compileall 和 CLI help 全部退出码 0）。本任务处理此前报告指出的 F2–F6。当前主工作区 main 有用户本地改动，严禁触碰主工作区。

## 执行隔离

1. 先记录主工作区 git status、当前分支、remote；不得在主工作区执行 pull/checkout/reset/clean/stash。
2. 核实 GitHub remote（已知 remote 名 github，origin 指向 Gitee，必须现场确认）。
3. 使用仓库外全新路径创建 detached worktree，固定到执行时远端 HEAD。路径已存在则换新路径，绝不覆盖。
4. 不运行真实生产入口的 --run，不刷新数据，不改排期，不覆盖或删除生产素材。
5. 仅允许修改下述代码文件和测试文件。发现其他必要修改先记录原因，暂不扩展范围。
6. 若遇到不能安全解决的竞态，fail closed，写入报告，不得用猜测性修补掩盖。

## 风险定义与修复目标

### F2：进程中断恢复错误复用历史产物（最高优先级）

现状疑点：content.py 将 recovered_from_running 直接视为复用授权。任务步骤处于 running 只证明进程曾启动，不证明磁盘上同名文件由该任务生成。

要求：
- 删除“仅凭 recovered_from_running 即允许复用已有 image/video/intermediate”的逻辑。
- 复用必须有明确人工授权，或有可验证的任务产物归属证据（同一 task_id + step_name + 产物路径 + 内容 SHA256）。
- 推荐在生成后尽早登记 artifact 的 SHA256，并在恢复时校验文件仍存在且 hash 匹配。
- 如果存在“文件写完但尚未登记 artifact”的崩溃窗口，必须转 needs_human，不得自动认领该文件。
- 不覆盖任何已存在目标文件。
- 为“任务启动前遗留同名文件”“生成后、登记前中断”“登记后、步骤完成前中断”“文件被外部替换”分别增加测试。

### F3：任务状态迁移缺少原子 CAS

现状疑点：set_task_status 先 SELECT 后 UPDATE，检查与写入不是原子条件更新。

要求：
- 实现原子状态迁移：UPDATE 必须带 WHERE task_id=? AND status=?，检查 rowcount；或在 BEGIN IMMEDIATE 事务中完成读、校验、写和事件写入。
- 并发竞争时仅允许一个迁移成功，另一个明确得到状态冲突，不得覆盖对方状态或写错误事件。
- 保持现有调用兼容；必要时新增 expected_status 参数。
- 增加多线程/多连接竞争测试，验证不会出现丢失更新或非法迁移。

### F4：租约缺少 fencing，过期旧持有者可能继续写入

要求：
- 为租约增加单调递增 fencing token / generation（需考虑现有 SQLite user_version=1 数据库升级，采用安全幂等迁移）。
- 每次成功 acquire 生成更大的 generation；renew/release 必须匹配 owner + generation。
- 关键任务状态、步骤状态和 artifact 写入必须验证当前 fencing token，拒绝过期持有者写入。
- runner 将 token/generation 注入 handler context，并在 finish/fail/任务终态提交前校验。
- 测试：A 获租约 -> 过期 -> B 获新租约 -> A 续租/写步骤/写 artifact 均失败，B 可正常完成。
- 不要声称 fencing 可阻止已经启动的外部程序写磁盘；如无法安全取消外部副作用，明确标注边界并确保后续数据库登记被拒绝、任务进入人工检查。

### F5：父周任务租约续租粒度不足

要求：
- 审查父任务在等待长时间子任务时的租约续期。当前仅在 child runner 返回后续租，长子任务可能超过父租约。
- 实现可验证的父租约续租策略。优先使用子任务执行期间的 heartbeat callback/后台安全续租机制；不得让线程在任务结束后继续运行。
- 若续租失败，父任务不得继续启动下一个子任务或写入成功终态。
- 测试模拟长时间子任务、父租约接近过期、续租失败和中断清理。
- 8GB 机械硬盘环境避免引入高并发生产；心跳只做轻量 SQLite 操作。

### F6：子任务 needs_human 被父任务错误归类为 failed

要求：
- weekly.py 调用 child_runner.run 后，若 result.status == needs_human，必须把父工作流也转换为 needs_human，而非 RuntimeError/failed。
- 父任务错误信息应包含 child_task_id、key 和子任务人工闸门原因。
- 人工处理子任务并显式解锁后，父任务可恢复并继续剩余条目，不重复已成功子任务。
- 增加父子任务集成测试：第 N 个子任务触发 HumanInterventionRequired -> 父子均 needs_human -> 解锁子任务 -> 恢复父任务 -> 完成；之前成功的子任务不重复执行。

## 必须覆盖的测试

- F2 的四种文件归属/崩溃窗口场景。
- F3 两个并发状态迁移的竞争。
- F4 fencing token 单调性和旧持有者失效。
- F5 heartbeat 正常续租、丢失租约停止和资源清理。
- F6 父子人工闸门恢复。
- 既有 15 个测试全部继续通过。
- 不使用 monkey patch 掩盖失败，不跳过测试，不降低断言。

## 验证命令

在隔离 worktree 的 新探索/05_脚本 目录：
- python -m compileall -q core/tasks core/workflow core/evidence tools/taskctl.py tools/run_content_task.py tools/run_week_task.py
- python -m unittest discover -s tests -v
- python tools/taskctl.py --help
- python tools/run_content_task.py --help
- python tools/run_week_task.py --help

记录每条命令真实退出码。尽可能在 Windows 本机验证；如果环境/时间不允许，明确区分已运行和未运行，不得编造。

## 提交策略

1. 代码与测试可分一个或多个逻辑清晰的 commit，禁止混入报告和无关文件。
2. 推送到 feat/ai-car-2.0-phase1-audit，不合并 main、不改 PR 状态。
3. 生成报告：新探索/06_文档/本机测试报告/F2-F6可靠性修复_YYYY-MM-DD_HH-mm.md
4. 报告写明基线 SHA、修改文件、关键设计、迁移兼容、测试退出码、未解决风险、提交 SHA。
5. 报告单独提交；只暂存本任务代码/测试/报告文件，逐项检查 git diff --cached。
6. 若推送被拒绝或远端前进，先 fetch 并安全 rebase/重建 worktree；禁止 force push。
7. 不删除任何用户文件、工作区或生产产物。

## 完成标准

F2–F6 每项都有代码级修复或明确的阻塞说明；所有新增测试和既有测试通过；工作区干净；代码和报告推送远端；最终汇报实际 commit SHA 与报告路径。
