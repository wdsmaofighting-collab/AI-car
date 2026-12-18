# AI-CAR-PROD-SAFETY-005：补齐 F13 超时上限并只读核查残余路径

- 任务编号：AI-CAR-PROD-SAFETY-005
- 状态：READY
- 目标分支：feat/ai-car-2.0-phase1-audit
- 执行基线：执行时读取远端最新 HEAD 并固定 SHA
- 任务类型：有限修复、回归测试、Windows 隔离验证、两项残余风险只读追踪
- 代码修改授权：仅限 F13 超时配置实现与对应测试；不得修改发布链路、日更适配器或其他生产模块
- GitHub 推送授权：允许推送本任务相关代码/测试和报告
- 真实生产、刷新数据、改排期、素材覆盖/删除、平台发布、合并 PR：均未授权

## 一、执行隔离
1. 先读同目录 README.md；检查主工作区状态。用户主工作区有 7 项未提交改动，严禁在主工作区 checkout/pull/reset/clean/stash 或覆盖任何文件。
2. 使用仓库外全新 detached worktree，核实 github remote 指向 GitHub；不假设 origin。
3. 只修改本任务明确授权的 F13 文件和测试。不得运行 --run、整周生产、真实预检或发布。
4. 不 force push；只提交本任务文件。结束后仅移除本任务创建且确认干净的 worktree。

## 二、F13 补齐（本轮明确授权）
上一轮 F13 报告称“仍有上限”，但当前代码 core/workflow/content.py 的 preflight_timeout() 只校验 >0，未设置最大值；并使用 int(float(raw))，会静默截断小数。此处必须修复：
1. 定义明确、可审查的最大超时秒数（建议统一上限 7200 秒；如有更合理依据可采用更低值，但必须在代码、错误信息、报告中一致）。
2. 默认值保持单条 900 秒、整周 1800 秒。
3. 环境变量 AI_CAR_PREFLIGHT_TIMEOUT 必须是严格正整数；拒绝小数、科学计数法、空白异常、零、负数和超过上限的值，不得截断或静默修正。
4. 单条与整周共用同一解析逻辑；确保任何传给 subprocess.run 的 timeout 都不超过硬上限。
5. TimeoutExpired 的 stdout/stderr 在 Python 3.13 Windows 下可能是 bytes，即使 text=True。当前实现只保留 str，会丢弃 bytes。请安全解码 bytes（utf-8 errors=replace），保留尾部诊断；不得把敏感环境变量或凭据写入报告。
6. 保留超时转 HumanInterventionRequired 的行为；不得吞异常、无限等待或自动重试超时。
7. 增加测试：默认值、合法整数、边界上限、超上限、负数、0、小数、科学计数法、非数字、stdout/stderr 为 bytes 的 TimeoutExpired、超时错误文本包含输出尾部、单条/整周均走同一上限逻辑。
8. 既有 58 项测试全部保留通过，不得跳过、降断言或 monkey patch 掩盖失败。

## 三、两项残余风险只读核查（禁止修改）
上一轮报告第五节指出：
A. F10：workflow 已把报告写入 runtime/reports/<task_id>/preflight.json，但 publish_lib 等发布链路可能仍读取 <outdir>/_preflight.json。
B. F9：日更形态仍调用 video_api.compose_one()，内部按 CAR_PERIOD/CAR_WEEK 解析目录；CLI 会同步环境变量，但脱离 CLI 直接调用仍可能路径漂移。

本轮只读追踪并在报告中回答：
- publish_lib.do_one() 及其调用者究竟读取哪个预检文件；是否有其他消费者读取旧路径；给出文件路径、函数名、关键代码位置和调用链。
- 单条任务 runtime 报告路径如何传递，是否存在发布链路无法读取的断点。不得自行修改发布代码或调整生产闸门。
- 日更适配器 compose_one() 的定义、路径解析位置、调用链；CLI 覆盖 CAR_PERIOD/CAR_WEEK 的代码位置；脱离 CLI 的调用者有哪些。
- 给出最小安全改造建议与所需测试，但本任务不得实施。
- 不得推测；若代码证据不完整，明确列出未确认点。

## 四、验证
在隔离 worktree 的 新探索/05_脚本：
- python -m compileall -q core/workflow/content.py core/workflow/weekly.py tests
- python -m unittest discover -s tests -v
- python tools/taskctl.py --help
- python tools/run_content_task.py --help
- python tools/run_week_task.py --help
记录每条命令实际退出码；新增测试数、总测试数；Windows 本机与 CI 结果分开写。
必要时跑 F13 针对性测试，不运行真实预检、不运行 --run。

## 五、提交与报告
- 代码和测试按逻辑提交；报告单独提交。
- 报告：新探索/06_文档/本机测试报告/F13上限补齐与残余路径核查_YYYY-MM-DD_HH-mm.md
- 报告包含基线 SHA、修改文件、上限值、异常解码策略、测试退出码、CI 结果、只读调用链证据、未解决风险。
- 推送 feat/ai-car-2.0-phase1-audit，禁止 force push；不合并 PR、不改 main、不改 PR 状态。
- 完成后汇报代码/测试/报告 commit SHA 和 worktree 清理结果。
