# AI-CAR-VISUAL-COPY-003：分镜素材预检适配层独立验证

## 任务状态
排队任务。必须先完成并提交 `AI-CAR-VISUAL-COPY-002` 报告，再执行本任务。

## 分工
- ChatGPT：实现代码、修复问题、维护任务文件。
- 豆包：只做独立 worktree 测试、变异验证、问题复现和报告；不得代写或修改实现。
- 用户：只需在当前任务入口指向本任务后，通知豆包拉取最新分支。

## 本轮实现
新增：
- `新探索/05_脚本/core/editorial/visual_plan.py`
- `新探索/05_脚本/tests/test_editorial_visual_plan.py`

并从 `core.editorial` 导出 `build_visual_plan`。

适配层把分镜主体（车型、年款、配置、必需镜头角色）映射到本机素材 manifest：
- 车型/年款/配置必须显式提供并精确匹配；
- 每个主体的必需镜头角色逐项检查；
- 缺素材时返回 `ready=false` 和缺失角色，不允许跨车型、年款或配置兜底；
- 重复主体 ID、身份字段缺失、错误输入类型必须拒绝；
- 不渲染、不复制、不下载素材，不触碰生产输出目录。

## 豆包执行要求
在仓库外独立 detached worktree 中执行：
1. 阅读仓库 `AGENTS.md`、脚本 README 和本任务。
2. 运行新增测试：`python -m unittest tests.test_editorial_visual_plan -v`（按项目实际测试发现方式调整，不得改代码）。
3. 运行 VISUAL-COPY-002 的全部验证（若002尚未完成，先暂停本任务）。
4. 运行全量 unittest 回归、compileall。
5. 做以下变异验证，每项都必须证明对应测试会失败：
   - 禁用精确车型/年款/配置匹配；
   - 禁用缺失角色阻断（强行把 ready 置为 true）；
   - 删除重复主体 ID 检查；
   - 允许缺少 trim；
   - 允许 subjects 使用字符串。
6. 检查输出是否泄露 manifest 中的个人绝对路径；报告不得写入个人绝对路径或凭据。
7. 检查测试后 worktree 干净。

## 报告
只新增：
`新探索/06_文档/本机测试报告/AI-CAR-VISUAL-COPY-003.md`

报告包含环境、基线 SHA、命令、逐项结果、变异测试结果、全量回归、compileall、worktree 状态及问题清单。

## 严格禁止
- 不修改源代码、测试代码、规范或本任务以外文档。
- 不下载、采集或提交任何车型素材。
- 不运行真实生产、samples、--run、数据刷新、视频渲染或平台发布。
- 不覆盖009-R2评审素材，不启动010。
- 不 stash、reset、clean、force push，不合并 main，不创建或合并 PR。
